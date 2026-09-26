#!/usr/bin/env python3
"""Patchwork POC — offline-first diagnosis agent (stdlib only, no pip deps).

Takes one issue record from results.json (issue context + PPR top-10 ranked
context) and produces a triage diagnosis in one of four modes:

  live       one OpenAI-compatible chat completion against GROQ_BASE_URL
  cached     deterministic sha256(prompt) lookup in the committed cache/ dir
  heuristic  deterministic template built ONLY from results.json data
  auto       live (if key present and API reachable) -> cached -> heuristic

The demo laptop has no reliable internet: cache/ files are committed so the
agent answers instantly offline, and the heuristic is the last-resort floor
that never claims an LLM wrote it.

CLI:
  python agent.py --warm       populate cache/ with one live call per issue
  python agent.py --selftest   offline checks only (never calls the network)

Importable API (app.py will use this later):
  from agent import diagnose, load_env
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

POC_DIR = Path(__file__).resolve().parent
RESULTS_PATH = POC_DIR / "results.json"
CACHE_DIR = POC_DIR / "cache"

DEFAULT_MODEL = "openai/gpt-oss-120b"
DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
MODEL_FALLBACKS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
LIVE_TIMEOUT = 20      # connect + read, seconds
PROBE_TIMEOUT = 3      # quick reachability probe, seconds
TEMPERATURE = 0.2
MAX_TOKENS = 1000


# --------------------------------------------------------------------------
# .env handling
# --------------------------------------------------------------------------

def load_env(path=".env") -> dict:
    """Tiny KEY=VALUE .env parser (no python-dotenv).

    Skips blank lines and '#' comments, strips optional single/double quotes,
    and never overrides variables already present in os.environ.
    Returns the dict of keys actually applied.
    """
    p = Path(path)
    applied: dict = {}
    if not p.is_file():
        return applied
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value
            applied[key] = value
    return applied


def _get(name: str, default: str) -> str:
    return (os.environ.get(name) or "").strip() or default


def get_api_key() -> str:
    return (os.environ.get("GROQ_API_KEY") or "").strip()


def get_model() -> str:
    return _get("GROQ_MODEL", DEFAULT_MODEL)


def get_base_url() -> str:
    return _get("GROQ_BASE_URL", DEFAULT_BASE_URL)


def get_mode() -> str:
    return _get("AGENT_MODE", "auto").lower()


# --------------------------------------------------------------------------
# Prompt construction (deterministic)
# --------------------------------------------------------------------------

def _short_path(p: str) -> str:
    """'D:/Work/.../patchwork-poc/requests/src/requests/auth.py' -> 'src/requests/auth.py'."""
    if not p:
        return "?"
    p = p.replace("\\", "/")
    marker = "/requests/"
    i = p.rfind(marker)
    return p[i + len(marker):] if i != -1 else p


def build_prompt(issue: dict, ppr_result: dict) -> list:
    """Deterministic (system, user) message pair for the LLM triage call.

    Same issue + same PPR context always yields the identical message list,
    which is what makes the sha256 cache key stable across machines.
    """
    top10 = ppr_result.get("top10", [])
    lines = []
    for i, e in enumerate(top10, 1):
        flag = "yes" if e.get("is_ground_truth") else "no"
        lines.append(
            f"{i:>2}. {e.get('node', '?')}  [{_short_path(e.get('file', ''))}]  "
            f"score={e.get('score', '?')}  ground_truth={flag}"
        )
    ranked = "\n".join(lines)
    kws = ", ".join(issue.get("keywords", []))

    system = (
        "You are a senior Python maintainer triaging a real issue in psf/requests "
        "(vendored snapshot, version 2.34.2). You are given the issue context and a "
        "ranked list of code locations produced by a structural retrieval engine "
        "(tree-sitter call graph + keyword-seeded Personalized PageRank). Some "
        "entries carry a ground_truth flag for benchmarking; treat it only as a "
        "data point and reason from the issue and the code context — never parrot "
        "the flag. Answer in four numbered parts: (1) the most likely culprit file "
        "and symbol; (2) the mechanism of the bug in 2-3 sentences; (3) a minimal "
        "fix sketch (a few lines of code or a precise description); (4) your "
        "confidence (low/medium/high) and which evidence in the ranked context "
        "supports it. Be concise; the whole answer must fit in about 700 tokens."
    )
    user = (
        f"Issue #{issue.get('id', '?')}\n"
        f"Context: {issue.get('title_or_context', '')}\n"
        f"Keywords: {kws}\n\n"
        f"Ranked context (top {len(top10)} by Personalized PageRank, keyword-seeded; "
        f"score = PPR mass, higher is more implicated):\n{ranked}\n\n"
        f"Token budget: keep the answer under ~700 tokens."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def prompt_hash(model: str, messages: list) -> str:
    """sha256 over the canonical JSON of model + messages (stable across runs)."""
    canonical = json.dumps(
        {"model": model, "messages": messages},
        sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Response cache (committed to the repo so it travels to the demo laptop)
# --------------------------------------------------------------------------

def _cache_path(h: str) -> Path:
    return CACHE_DIR / f"{h}.json"


def cache_read(h: str):
    """Return the cached record for hash h, or None on miss/corruption."""
    p = _cache_path(h)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("prompt_hash") != h:
        return None
    return data


def cache_write(h: str, model: str, response_text: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "prompt_hash": h,
        "model": model,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "response_text": response_text,
    }
    _cache_path(h).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return data


# --------------------------------------------------------------------------
# Live LLM call (urllib only)
# --------------------------------------------------------------------------

def live_call(model: str, messages: list, timeout: int = LIVE_TIMEOUT) -> str:
    """One OpenAI-compatible chat completion. Raises on any failure."""
    key = get_api_key()
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set")
    payload = {
        "model": model,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        # Groq's edge WAF (Cloudflare error 1010) blocks the bare
        # "Python-urllib/x.y" signature; a named client UA passes.
        "User-Agent": "PatchworkPOC/1.0 (FYP proof-of-concept)",
    }
    req = urllib.request.Request(
        get_base_url() + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _reachable(timeout: int = PROBE_TIMEOUT) -> bool:
    """Quick reachability probe: any HTTP response (even 401) means the API is up."""
    headers = {"Authorization": f"Bearer {get_api_key()}"} if get_api_key() else {}
    headers["User-Agent"] = "PatchworkPOC/1.0 (FYP proof-of-concept)"
    req = urllib.request.Request(
        get_base_url() + "/models", headers=headers, method="GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(1)
            return True
    except urllib.error.HTTPError:
        return True  # got an HTTP response: network is fine, auth is the only issue
    except Exception:
        return False


# --------------------------------------------------------------------------
# Heuristic (deterministic, no LLM)
# --------------------------------------------------------------------------

def heuristic_text(issue: dict, ppr_result: dict, total_nodes=None) -> str:
    """Deterministic diagnosis assembled ONLY from results.json data.

    Honest by construction: states it is not an LLM, quotes the actual ranked
    context, and never invents a mechanism beyond what the data says.
    """
    top10 = ppr_result.get("top10", [])
    first = top10[0] if top10 else None
    rank = ppr_result.get("rank_of_true_fix")
    gt = (issue.get("ground_truth", {}).get("symbols") or ["the ground-truth symbol"])[0]
    kws = ", ".join(issue.get("keywords", [])[:6])
    files = []
    for e in top10:
        f = _short_path(e.get("file", ""))
        if f and f not in files:
            files.append(f)
    top3 = files[:3]

    if rank is not None and total_nodes:
        rank_str = f"rank {rank} of {total_nodes}"
    elif rank is not None:
        rank_str = f"rank {rank}"
    else:
        rank_str = "an unranked position"
    first_str = (
        f"{first['node']} first (score {first['score']})" if first else "no ranked nodes"
    )
    mech = (
        f"the issue context ('{issue.get('title_or_context', '')}') and keywords "
        f"({kws}) concentrate in {', '.join(files[:2]) if files else 'the ranked files'}, "
        f"so the defect most plausibly lives where those keyword-bearing call sites "
        f"meet the fix symbol {gt}."
    )
    return (
        f"Structural diagnosis (deterministic, no LLM): Issue #{issue.get('id', '?')} — "
        f"{issue.get('title_or_context', '')}\n"
        f"Ranked context puts {first_str}, with the verified fix {gt} at {rank_str}.\n"
        f"Mechanism: {mech}\n"
        f"Suggested inspection order: " + " > ".join(top3)
    )


# --------------------------------------------------------------------------
# diagnose() — the public API
# --------------------------------------------------------------------------

def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000.0, 1)


def _diagnose_mode(mode: str, issue: dict, ppr_result: dict, total_nodes=None) -> dict:
    """Run exactly one mode. Explicit modes never fall through."""
    t0 = time.perf_counter()
    if mode == "heuristic":
        return {
            "mode_used": "heuristic",
            "latency_ms": _ms(t0),
            "text": heuristic_text(issue, ppr_result, total_nodes),
            "model": None,
            "cached": False,
            "ok": True,
        }

    messages = build_prompt(issue, ppr_result)

    if mode == "cached":
        h = prompt_hash(get_model(), messages)
        data = cache_read(h)
        if data is None:
            return {
                "mode_used": "cached",
                "latency_ms": _ms(t0),
                "text": (
                    f"cache miss: no cached response for prompt hash {h} "
                    f"(run `python agent.py --warm` with network to populate it)"
                ),
                "model": get_model(),
                "cached": False,
                "ok": False,
                "error": "cache_miss",
            }
        return {
            "mode_used": "cached",
            "latency_ms": _ms(t0),
            "text": (
                f"[mode=cached model={data.get('model')} created={data.get('created_utc')}]\n"
                f"{data['response_text']}"
            ),
            "model": data.get("model"),
            "cached": True,
            "ok": True,
        }

    if mode == "live":
        model = get_model()
        try:
            out = live_call(model, messages)
        except Exception as exc:
            return {
                "mode_used": "live",
                "latency_ms": _ms(t0),
                "text": f"live call failed: {exc}",
                "model": model,
                "cached": False,
                "ok": False,
                "error": str(exc),
            }
        return {
            "mode_used": "live",
            "latency_ms": _ms(t0),
            "text": f"[mode=live model={model}]\n{out}",
            "model": model,
            "cached": False,
            "ok": True,
        }

    return {
        "mode_used": mode,
        "latency_ms": _ms(t0),
        "text": f"unknown mode '{mode}' (expected auto|live|cached|heuristic)",
        "ok": False,
        "error": "bad_mode",
    }


def diagnose(issue: dict, ppr_result: dict, mode: str = "auto", total_nodes=None) -> dict:
    """Diagnose one issue.

    Returns {mode_used, latency_ms, text, model?, cached?, ok, error?}.
    The response text always states which mode answered.

    auto chain: live (only if a key is set AND a quick reachability probe
    succeeds) -> cached -> heuristic. Explicit modes do ONLY that mode:
    a cold cache in 'cached' mode returns a clear cache-miss error dict,
    never a silent fallback.
    """
    mode = (mode or "auto").strip().lower()
    if mode != "auto":
        return _diagnose_mode(mode, issue, ppr_result, total_nodes)

    chain = []
    if get_api_key() and _reachable():
        chain.append("live")
    chain += ["cached", "heuristic"]

    result = None
    for m in chain:
        result = _diagnose_mode(m, issue, ppr_result, total_nodes)
        if result.get("ok"):
            return result
    return result  # heuristic is the last link and always succeeds


# --------------------------------------------------------------------------
# --warm: populate the committed cache (one live call per issue, no retries)
# --------------------------------------------------------------------------

def warm(issues: list) -> list:
    """For each issue: build the prompt, make one live call (with a one-shot
    model fallback on 404), and save the response to cache/. Prints a table.
    Never retries a failed call; whatever succeeded stays cached.
    """
    rows = []
    for issue in issues:
        ppr = issue.get("ppr", {})
        messages = build_prompt(issue, ppr)
        configured = get_model()

        h_cfg = prompt_hash(configured, messages)
        if cache_read(h_cfg) is not None:
            rows.append({
                "issue": issue.get("id"), "mode": "cached (already warm)",
                "latency": 0.0, "cache": _cache_path(h_cfg).name,
                "ok": True, "error": None,
            })
            continue

        t0 = time.perf_counter()
        models_to_try = [configured] + [m for m in MODEL_FALLBACKS if m != configured]
        out, model_used, last_err = None, configured, None
        for model in models_to_try:
            try:
                out = live_call(model, messages)
                model_used = model
                break
            except urllib.error.HTTPError as e:
                last_err = f"HTTP {e.code}: {e.read()[:200]!r}"
                if e.code != 404:
                    break  # quota/auth/network: don't burn the other models
            except Exception as e:
                last_err = repr(e)
                break

        if out is not None:
            h = prompt_hash(model_used, messages)
            cache_write(h, model_used, out)
            rows.append({
                "issue": issue.get("id"), "mode": "live",
                "latency": _ms(t0), "cache": _cache_path(h).name,
                "ok": True, "error": None,
            })
        else:
            rows.append({
                "issue": issue.get("id"), "mode": "live FAILED",
                "latency": _ms(t0), "cache": "-",
                "ok": False, "error": last_err,
            })

    print(f"{'issue':>6}  {'mode_used':<20} {'latency_ms':>11}  "
          f"{'cache_file':<68} ok")
    for r in rows:
        print(f"{r['issue']:>6}  {r['mode']:<20} {r['latency']:>11.1f}  "
              f"{r['cache']:<68} {r['ok']}")
        if r["error"]:
            print(f"       error: {r['error']}")
    return rows


# --------------------------------------------------------------------------
# --selftest: offline checks only (never calls the network, never --warm)
# --------------------------------------------------------------------------

def selftest() -> int:
    import tempfile

    global CACHE_DIR
    print("agent.py --selftest (offline checks only)")
    results = []

    def check(name, cond, detail=""):
        results.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}"
              + (f"  -- {detail}" if detail and not cond else ""))

    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    issues = data["issues"]
    issue = issues[0]
    ppr = issue["ppr"]

    # 1. .env parsing
    with tempfile.TemporaryDirectory() as td:
        envp = Path(td) / "test.env"
        envp.write_text(
            "# a comment line\n\n"
            "FOO_TEST_KEY='sk_quoted_123'\n"
            'BAR_TEST_MODEL="llama-3.1-8b-instant"\n'
            "BAZ_TEST_MODE=auto\n",
            encoding="utf-8",
        )
        applied = load_env(str(envp))
        check("env: single quotes stripped", applied.get("FOO_TEST_KEY") == "sk_quoted_123")
        check("env: double quotes stripped", applied.get("BAR_TEST_MODEL") == "llama-3.1-8b-instant")
        check("env: comments/blanks skipped",
              applied.get("BAZ_TEST_MODE") == "auto" and len(applied) == 3)
        os.environ["FOO_TEST_KEY"] = "sentinel_do_not_override"
        applied2 = load_env(str(envp))
        check("env: does not override existing",
              "FOO_TEST_KEY" not in applied2
              and os.environ["FOO_TEST_KEY"] == "sentinel_do_not_override")
        os.environ.pop("FOO_TEST_KEY", None)
        os.environ.pop("BAR_TEST_MODEL", None)
        os.environ.pop("BAZ_TEST_MODE", None)

    # 2. prompt determinism
    h1 = prompt_hash(get_model(), build_prompt(issue, ppr))
    h2 = prompt_hash(get_model(), build_prompt(issue, ppr))
    check("prompt: same issue+context -> identical hash", h1 == h2, f"{h1} vs {h2}")
    h3 = prompt_hash(get_model(), build_prompt(issues[1], issues[1]["ppr"]))
    check("prompt: different issue -> different hash", h1 != h3)
    check("prompt: hash is 64-hex", len(h1) == 64 and all(c in "0123456789abcdef" for c in h1))

    # 3. heuristic sanity
    text = heuristic_text(issue, ppr, total_nodes=data["graph"]["nodes"])
    top1 = ppr["top10"][0]["node"]
    gt = issue["ground_truth"]["symbols"][0]
    check("heuristic: labelled 'no LLM'", "deterministic, no LLM" in text)
    check("heuristic: states issue id", f"Issue #{issue['id']}" in text)
    check("heuristic: quotes rank-1 node", top1 in text)
    check("heuristic: names verified fix", gt in text)
    check("heuristic: rank of true fix",
          f"rank {ppr['rank_of_true_fix']} of {data['graph']['nodes']}" in text)
    check("heuristic: inspection order present", "Suggested inspection order" in text)

    # 4. cache round-trip + 5. auto chain with no key (no network possible)
    old_cache_dir = CACHE_DIR
    saved = {k: os.environ.pop(k, None) for k in
             ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_BASE_URL", "AGENT_MODE")}
    try:
        CACHE_DIR = Path(tempfile.mkdtemp())

        h = hashlib.sha256(b"selftest").hexdigest()
        cache_write(h, "test-model", "hello cached world")
        got = cache_read(h)
        check("cache: write/read round-trip",
              got is not None and got["response_text"] == "hello cached world"
              and got["model"] == "test-model" and got["prompt_hash"] == h)
        check("cache: cold hash -> None", cache_read("f" * 64) is None)

        res = diagnose(issue, ppr, mode="auto")
        check("auto: no key -> falls to heuristic",
              res["ok"] and res["mode_used"] == "heuristic", str(res))
        res_c = diagnose(issue, ppr, mode="cached")
        check("cached: cold -> explicit cache-miss error (no silent fallback)",
              (not res_c["ok"]) and res_c.get("error") == "cache_miss"
              and "cache miss" in res_c["text"], str(res_c))
        res_h = diagnose(issue, ppr, mode="heuristic")
        check("heuristic: explicit mode ok",
              res_h["ok"] and res_h["mode_used"] == "heuristic")
        res_bad = diagnose(issue, ppr, mode="bogus")
        check("unknown mode -> error dict", (not res_bad["ok"]) and res_bad.get("error") == "bad_mode")
    finally:
        CACHE_DIR = old_cache_dir
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v

    passed = sum(results)
    print(f"\nselftest: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    load_env(str(POC_DIR / ".env"))

    if "--selftest" in argv:
        return selftest()

    if "--warm" in argv:
        data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        if not get_api_key():
            print("GROQ_API_KEY is not set in .env — nothing to warm; "
                  "the agent will use cached/heuristic modes.")
            return 1
        warm(data["issues"])
        return 0

    print(__doc__)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
