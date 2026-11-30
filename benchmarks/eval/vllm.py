"""vLLM client utilities: ``/tokenize``, Prometheus ``/metrics``, and agent CLI builder."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import EvalHarnessError
from patchwork.m2_retrieval.context import estimate_tokens

DEFAULT_VLLM_BASE_URL = os.environ.get("VLLM_BASE_URL", "http://127.0.0.1:18020/v1")
DEFAULT_MODEL_NAME = os.environ.get("VLLM_MODEL_NAME", "qwen3.8-27b")
DEFAULT_METRICS_URL = os.environ.get("VLLM_METRICS_URL", "")

_PROM_LINE_RE = re.compile(
    r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|NaN|[+-]?Inf)$"
)


def vllm_root_url(vllm_base_url: str = DEFAULT_VLLM_BASE_URL) -> str:
    """Return server root URL (e.g. strip trailing ``/v1`` from OpenAI base URL)."""
    stripped = vllm_base_url.rstrip("/")
    if stripped.endswith("/v1"):
        return stripped[:-3]
    return stripped


def resolve_metrics_url(
    metrics_url: str = DEFAULT_METRICS_URL, vllm_base_url: str = DEFAULT_VLLM_BASE_URL
) -> str:
    """Resolve Prometheus ``/metrics`` URL from explicit value or ``vllm_base_url``."""
    if metrics_url.strip():
        return metrics_url.strip()
    return f"{vllm_root_url(vllm_base_url)}/metrics"


def count_vllm_tokens(
    text: str,
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    timeout_s: float = 5.0,
) -> int | None:
    """Count exact tokens via vLLM ``POST /tokenize``, returning ``None`` if unreachable."""
    if not text:
        return 0
    url = f"{vllm_root_url(vllm_base_url)}/tokenize"
    payload = {"model": model_name, "prompt": text, "add_special_tokens": False}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        count = data.get("count")
        if isinstance(count, int) and count >= 0:
            return count
        tokens = data.get("tokens")
        if isinstance(tokens, list):
            return len(tokens)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return None


def make_vllm_token_counter(
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    fallback: Callable[[str], int] = estimate_tokens,
) -> tuple[Callable[[str], int], dict[str, Any]]:
    """Return a memoized ``(counter_fn, stats)`` using vLLM ``/tokenize`` with offline fallback."""
    cache: dict[str, int] = {"": 0}
    stats: dict[str, Any] = {
        "backend": "vllm_tokenize",
        "tokenize_url": f"{vllm_root_url(vllm_base_url)}/tokenize",
        "remote_calls": 0,
        "cache_hits": 0,
        "fallbacks": 0,
    }
    remote_ok = True

    def counter(text: str) -> int:
        nonlocal remote_ok
        if text in cache:
            stats["cache_hits"] += 1
            return cache[text]
        if remote_ok:
            stats["remote_calls"] += 1
            exact = count_vllm_tokens(text, vllm_base_url=vllm_base_url, model_name=model_name)
            if exact is not None:
                cache[text] = exact
                return exact
            remote_ok = False
            stats["backend"] = "heuristic_fallback"
        stats["fallbacks"] += 1
        est = fallback(text)
        cache[text] = est
        return est

    return counter, stats


def parse_prometheus_totals(raw_text: str) -> dict[str, float]:
    """Aggregate numeric Prometheus counters/gauges across label series by metric name."""
    totals: dict[str, float] = {}
    for line in raw_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = _PROM_LINE_RE.match(s)
        if m is None:
            continue
        try:
            val = float(m.group(3))
        except ValueError:
            continue
        name = m.group(1)
        totals[name] = totals.get(name, 0.0) + val
    return totals


def scrape_vllm_metrics(
    metrics_url: str = "",
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    timeout_s: float = 3.0,
) -> dict[str, float] | None:
    """Scrape vLLM Prometheus ``/metrics`` snapshot once, or ``None`` if unreachable."""
    url = resolve_metrics_url(metrics_url, vllm_base_url=vllm_base_url)
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        return parse_prometheus_totals(raw)
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def compute_metrics_delta(
    before: Mapping[str, float] | None,
    after: Mapping[str, float] | None,
) -> dict[str, Any] | None:
    """Compute exact vLLM server token/cache/preemption deltas between two snapshots."""
    if before is None or after is None:
        return None

    def _first(snap: Mapping[str, float], *names: str) -> float:
        for name in names:
            if name in snap:
                return float(snap[name])
        return 0.0

    prompt_tok = max(
        0.0,
        _first(after, "vllm:prompt_tokens_total") - _first(before, "vllm:prompt_tokens_total"),
    )
    gen_tok = max(
        0.0,
        _first(after, "vllm:generation_tokens_total")
        - _first(before, "vllm:generation_tokens_total"),
    )
    cache_hits = max(
        0.0,
        _first(after, "vllm:prefix_cache_hits_total")
        - _first(before, "vllm:prefix_cache_hits_total"),
    )
    cache_queries = max(
        0.0,
        _first(after, "vllm:prefix_cache_queries_total")
        - _first(before, "vllm:prefix_cache_queries_total"),
    )
    preemptions = max(
        0.0,
        _first(after, "vllm:num_preemptions_total") - _first(before, "vllm:num_preemptions_total"),
    )
    kv_usage = _first(after, "vllm:kv_cache_usage_perc", "vllm:gpu_cache_usage_perc")
    return {
        "prompt_tokens": int(round(prompt_tok)),
        "generation_tokens": int(round(gen_tok)),
        "prefix_cache_hits": int(round(cache_hits)),
        "prefix_cache_queries": int(round(cache_queries)),
        "prefix_cache_hit_rate": round(cache_hits / cache_queries, 6)
        if cache_queries > 0
        else None,
        "preemptions": int(round(preemptions)),
        "kv_cache_usage_end": round(kv_usage, 6),
    }


@dataclass(frozen=True)
class VllmChatResult:
    """Raw vLLM ``/v1/chat/completions`` response with exact usage telemetry."""

    content: str
    reasoning: str
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    total_tokens: int
    finish_reason: str | None
    wall_s: float
    request_metrics: dict[str, Any] = field(default_factory=dict)


def call_vllm_chat(
    messages: list[dict[str, str]],
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    temperature: float = 0.0,
    max_tokens: int = 32768,
    reasoning_effort: str = "medium",
    timeout_s: float = 420.0,
) -> VllmChatResult:
    """Call an OpenAI-compatible vLLM ``/chat/completions`` endpoint directly."""
    url = f"{vllm_base_url.rstrip('/')}/chat/completions"
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort and reasoning_effort != "default":
        payload["chat_template_kwargs"] = {"reasoning_effort": reasoning_effort}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise EvalHarnessError(f"vLLM HTTP {exc.code} from {url}: {body[:1000]}") from exc
    wall_s = round(time.monotonic() - t0, 6)

    choices = data.get("choices") or []
    choice0 = choices[0] if choices else {}
    msg = choice0.get("message") or {}
    usage = data.get("usage") or {}
    comp_details = usage.get("completion_tokens_details") or {}
    return VllmChatResult(
        content=str(msg.get("content") or ""),
        reasoning=str(msg.get("reasoning") or msg.get("reasoning_content") or ""),
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        reasoning_tokens=int(comp_details.get("reasoning_tokens") or 0),
        total_tokens=int(usage.get("total_tokens") or 0),
        finish_reason=choice0.get("finish_reason"),
        wall_s=wall_s,
        request_metrics=dict(data.get("metrics") or {}),
    )


def compose_instruction_for_arm(
    base_instruction_md: str,
    *,
    r1_context_block: str | None,
) -> str:
    """Append the ``R=1`` repository context block verbatim when provided."""
    if not r1_context_block:
        return base_instruction_md
    return f"{base_instruction_md}\n\n{r1_context_block}\n"


def build_agent_cmd(
    *,
    python_exe: Path,
    bridge: Path,
    image: str,
    instruction_file: Path,
    out_json: Path,
    vllm_base_url: str,
    model_name: str,
    step_limit: int,
    command_timeout_s: int,
    wall_time_limit_s: int,
    reasoning_effort: str,
    tool_mode: str = "react",
    temperature: float = 1.0,
    top_p: float = 0.95,
    top_k: int = 20,
    seed: int | None = 42,
    trajectory_out: Path | None = None,
    repo_root: Path | None = None,
) -> list[str]:
    """Construct the ``benchmarks/mswea_bridge.py`` CLI command for any factorial arm.

    Every arm receives the *exact identical raw problem statement* (no
    ``<repository_context>`` injection).  The ``--mode`` value selects the
    bridge tool mode (``react``/``context``/``codestruct``/``full``); the
    optional ``--repo-root`` is forwarded only for context arms so the
    bridge can build an M1 graph for M2 tools.

    Sampling parameters default to the Qwen3.8-27B Thinking-Mode
    ``generation_config.json`` values; ``top_k`` is omitted when non-positive
    and ``seed`` when negative (mirroring the bridge's own guards).
    """
    cmd = [
        str(python_exe),
        str(bridge),
        "--mode",
        tool_mode,
        "--image",
        image,
        "--instruction-file",
        str(instruction_file),
        "--out",
        str(out_json),
        "--vllm-base-url",
        vllm_base_url,
        "--model",
        model_name,
        "--step-limit",
        str(step_limit),
        "--command-timeout",
        str(command_timeout_s),
        "--wall-time-limit",
        str(wall_time_limit_s),
        "--reasoning-effort",
        reasoning_effort,
        "--temperature",
        str(temperature),
        "--top-p",
        str(top_p),
    ]
    if top_k is not None and top_k > 0:
        cmd.extend(["--top-k", str(top_k)])
    if seed is not None and seed >= 0:
        cmd.extend(["--seed", str(seed)])
    if trajectory_out is not None:
        cmd.extend(["--trajectory-out", str(trajectory_out)])
    if repo_root is not None:
        cmd.extend(["--repo-root", str(repo_root)])
    return cmd
