#!/usr/bin/env python3
"""Patchwork POC-Lite -- offline-first web front-end (Python stdlib ONLY).

This is the live-demo centerpiece for the FYP defense. It runs on a laptop
with no reliable internet and possibly no pip, so it imports NOTHING beyond
the standard library at module load: no networkx, no tree_sitter, no flask.

What it does
------------
* Serves a zero-build vanilla HTML/CSS/JS front-end from web/ on
  http://127.0.0.1:8000 (override with the PORT env var).
* Runs Personalized PageRank in pure Python (power iteration) over the
  committed graph.json -- no networkx. It is fast (787 nodes rank in a few
  ms) and provably agrees with the networkx results baked into results.json.
* Bridges to the committed diagnosis agent (agent.py) for the LLM triage card.
* --selftest  : offline checks -- PPR-vs-networkx agreement on all 3 issues
               plus a PPR timing measurement. Never touches the network.
* --snapshot  : pre-renders web/snapshot.html, a fully self-contained page
               (results + precomputed top-10s + a pre-rendered diagnosis per
               issue) that works via file:// with ZERO Python as the deepest
               offline fallback.

Endpoints (all stdlib, all no-store)
------------------------------------
  GET  /                 -> web/index.html
  GET  /api/results      -> results.json
  GET  /api/graph        -> graph.json
  GET  /api/rank?issue=  -> live pure-Python PPR for one issue
  GET  /api/agent/modes  -> which agent modes are available right now
  POST /api/agent        -> {issue_id, mode} -> agent.diagnose(...)

Run:  python app.py            (or run.bat / run.sh)
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

POC_DIR = Path(__file__).resolve().parent
WEB_DIR = POC_DIR / "web"
RESULTS_PATH = POC_DIR / "results.json"
GRAPH_PATH = POC_DIR / "graph.json"
SNAPSHOT_PATH = WEB_DIR / "snapshot.html"

# The agent is a same-directory module; importing it is safe (stdlib only).
sys.path.insert(0, str(POC_DIR))
import agent  # noqa: E402  (import after sys.path fix; stdlib-only module)

# --------------------------------------------------------------------------
# Pure-Python Personalized PageRank (power iteration)
# --------------------------------------------------------------------------
# Mirrors networkx.pagerank's power-iteration semantics exactly:
#   * right-stochastic transition (each node distributes its mass evenly over
#     its out-edges),
#   * dangling nodes redistribute their mass according to the personalization
#     vector,
#   * personalization = keyword-seed counts normalized to a distribution,
#   * convergence when the L1 change < N * tol, capped at max_iter.
# This is the whole point of the POC: the same ranking networkx produced,
# computed with nothing but the standard library, in a few milliseconds.

ALPHA = 0.85
TOL = 1.0e-6
MAX_ITER = 100


def load_graph(path: Path):
    """Load graph.json into (nodes, attrs, adj) for fast pure-Python PPR.

    nodes : list of node ids (stable order)
    attrs : {node_id: {kind, file, lineno}}
    adj   : {node_id: [out-neighbor, ...]}
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes = [n["id"] for n in data["nodes"]]
    attrs = {n["id"]: n for n in data["nodes"]}
    adj = {n: [] for n in nodes}
    for e in data["edges"]:
        src, dst = e.get("source"), e.get("target")
        if src in adj and dst in adj:
            adj[src].append(dst)
    return nodes, attrs, adj


def seed_nodes(nodes, attrs, keywords):
    """{node: keyword_hit_count} for every node whose qualified name or file
    path contains at least one keyword (case-insensitive)."""
    seed = {}
    for n in nodes:
        text = (n + " " + attrs[n].get("file", "")).lower()
        hits = sum(1 for kw in keywords if kw in text)
        if hits:
            seed[n] = hits
    return seed


def run_ppr(nodes, attrs, adj, keywords, alpha=ALPHA, tol=TOL, max_iter=MAX_ITER):
    """Keyword-seeded Personalized PageRank in pure Python.

    Returns (ranked, scores, seed, iters, elapsed_ms) where ranked is the
    list of node ids sorted by descending score.
    """
    t0 = time.perf_counter()
    N = len(nodes)
    seed = seed_nodes(nodes, attrs, keywords)
    s = sum(seed.values())
    p = {n: (seed.get(n, 0.0) / s if s else 0.0) for n in nodes}
    dangling = [n for n in nodes if not adj[n]]
    # Precompute the (node, neighbor, weight) triples once.
    edges = [(n, nbr, 1.0 / len(adj[n])) for n in nodes for nbr in adj[n]]

    x = {n: 1.0 / N for n in nodes}
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        xlast = x
        x = {n: 0.0 for n in nodes}
        danglesum = alpha * sum(xlast[n] for n in dangling)
        for n, nbr, wt in edges:
            x[nbr] += alpha * xlast[n] * wt
        for n in nodes:
            x[n] += danglesum * p[n] + (1.0 - alpha) * p[n]
        err = sum(abs(x[n] - xlast[n]) for n in nodes)
        if err < N * tol:
            break
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    ranked = sorted(nodes, key=lambda n: -x[n])
    return ranked, x, seed, iters, elapsed_ms


def rank_issue(nodes, attrs, adj, issue):
    """Run PPR for one issue and shape the response the front-end expects."""
    keywords = issue.get("keywords", [])
    ranked, scores, seed, iters, elapsed_ms = run_ppr(nodes, attrs, adj, keywords)
    top10 = ranked[:10]

    gt_files = set(issue.get("ground_truth", {}).get("files", []))
    gt_symbols = set(issue.get("ground_truth", {}).get("symbols", []))

    top10_out = []
    file_hits = 0
    func_hits = 0
    rank_of_true_fix = None
    for i, node in enumerate(top10, 1):
        file = attrs[node].get("file", "")
        is_gt_file = file in gt_files
        is_gt_symbol = node in gt_symbols
        if is_gt_file:
            file_hits += 1
        if is_gt_symbol:
            func_hits += 1
            if rank_of_true_fix is None:
                rank_of_true_fix = i
        top10_out.append({
            "node": node,
            "file": file,
            "score": round(scores[node], 5),
            "is_ground_truth": is_gt_file or is_gt_symbol,
        })

    return {
        "issue": issue.get("id"),
        "top10": top10_out,
        "seed_count": len(seed),
        "elapsed_ms": round(elapsed_ms, 1),
        "converge_iters": iters,
        "precision_file_at_10": round(file_hits / 10, 4),
        "precision_func_at_10": round(func_hits / 10, 4),
        "rank_of_true_fix": rank_of_true_fix,
    }


# --------------------------------------------------------------------------
# Agent-mode availability (for the honest UI badge)
# --------------------------------------------------------------------------

def agent_modes():
    """Report which agent modes are actually usable right now."""
    key_present = bool(agent.get_api_key())
    cache_count = 0
    cache_dir = agent.CACHE_DIR
    if cache_dir.is_dir():
        cache_count = sum(1 for f in cache_dir.glob("*.json") if f.is_file())
    return {
        "key_present": key_present,
        "cache_count": cache_count,
        "modes": {
            "auto": True,
            "live": key_present,
            "cached": cache_count > 0,
            "heuristic": True,
        },
    }


# --------------------------------------------------------------------------
# HTTP server
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "PatchworkPOC/1.0"
    protocol_version = "HTTP/1.1"

    # --- helpers -----------------------------------------------------------
    def _send(self, status, body, content_type, cache_control=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if cache_control:
            self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, obj, cache_control=None):
        self._send(status, json.dumps(obj, ensure_ascii=False),
                   "application/json; charset=utf-8", cache_control)

    def _send_file(self, path: Path, content_type, cache_control=None):
        if not path.is_file():
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        self._send(200, path.read_bytes(), content_type, cache_control)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    # --- routing -------------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/":
            self._send_file(WEB_DIR / "index.html",
                            "text/html; charset=utf-8", "no-store")
        elif path == "/style.css":
            self._send_file(WEB_DIR / "style.css", "text/css; charset=utf-8",
                            "no-store")
        elif path == "/app.js":
            self._send_file(WEB_DIR / "app.js",
                            "text/javascript; charset=utf-8", "no-store")
        elif path == "/snapshot.html":
            self._send_file(SNAPSHOT_PATH, "text/html; charset=utf-8",
                            "no-store")
        elif path == "/api/results":
            self._send_file(RESULTS_PATH, "application/json; charset=utf-8",
                            "no-store")
        elif path == "/api/graph":
            self._send_file(GRAPH_PATH, "application/json; charset=utf-8",
                            "no-store")
        elif path == "/api/agent/modes":
            self._send_json(200, agent_modes(), "no-store")
        elif path == "/api/rank":
            self._handle_rank(parsed.query)
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/agent":
            self._handle_agent()
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def _handle_rank(self, query):
        params = urllib.parse.parse_qs(query)
        issue_id = (params.get("issue", [""])[0] or "").strip()
        data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        issue = next((i for i in data["issues"] if str(i.get("id")) == issue_id), None)
        if issue is None:
            self._send_json(400, {"error": f"unknown issue '{issue_id}'"},
                            "no-store")
            return
        nodes, attrs, adj = _ensure_graph()
        self._send_json(200, rank_issue(nodes, attrs, adj, issue), "no-store")

    def _handle_agent(self):
        body = self._read_json_body()
        if not isinstance(body, dict):
            self._send_json(400, {"error": "expected JSON {issue_id, mode}"},
                            "no-store")
            return
        issue_id = str(body.get("issue_id", "")).strip()
        mode = str(body.get("mode", "auto")).strip().lower()
        data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        issue = next((i for i in data["issues"] if str(i.get("id")) == issue_id), None)
        if issue is None:
            self._send_json(400, {"error": f"unknown issue '{issue_id}'"},
                            "no-store")
            return
        ppr_result = issue.get("ppr", {})
        total_nodes = data.get("graph", {}).get("nodes")
        try:
            result = agent.diagnose(issue, ppr_result, mode=mode,
                                    total_nodes=total_nodes)
        except Exception as exc:  # never crash the demo
            result = {
                "mode_used": mode, "latency_ms": 0.0,
                "text": f"agent error: {exc}", "ok": False, "error": str(exc),
            }
        self._send_json(200, result, "no-store")

    def log_message(self, fmt, *args):
        # Keep the console clean and strictly ASCII (cp1252-safe).
        try:
            msg = fmt % args
        except Exception:
            msg = str(fmt)
        sys.stdout.write("[patchwork] %s\n" % msg.encode("ascii", "replace").decode())
        sys.stdout.flush()


# Module-level graph cache (loaded once, shared by all threads).
_GRAPH = None


def _ensure_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = load_graph(GRAPH_PATH)
    return _GRAPH


# --------------------------------------------------------------------------
# --selftest : PPR-vs-networkx agreement + timing (offline, no network)
# --------------------------------------------------------------------------

def selftest() -> int:
    print("app.py --selftest  (pure-Python PPR vs networkx, offline)")
    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    nodes, attrs, adj = _ensure_graph()
    print("  graph: %d nodes, %d edges"
          % (len(nodes), sum(len(v) for v in adj.values())))

    all_ok = True
    timings = []
    for issue in data["issues"]:
        res = rank_issue(nodes, attrs, adj, issue)
        ref = issue["ppr"]
        my_set = {t["node"] for t in res["top10"]}
        ref_set = {t["node"] for t in ref["top10"]}
        set_match = my_set == ref_set
        rank_match = res["rank_of_true_fix"] == ref["rank_of_true_fix"]
        file_match = abs(res["precision_file_at_10"] -
                         ref["precision_file_at_10"]) < 1e-9
        func_match = abs(res["precision_func_at_10"] -
                         ref["precision_func_at_10"]) < 1e-9
        ok = set_match and rank_match and file_match and func_match
        all_ok = all_ok and ok
        timings.append(res["elapsed_ms"])
        print("  [%s] issue %s: top10-set-match=%s "
              "rank=%s/%s file@10=%s/%s func@10=%s/%s (%s ms, %s iters)"
              % ("PASS" if ok else "FAIL", issue["id"], set_match,
                 res["rank_of_true_fix"], ref["rank_of_true_fix"],
                 res["precision_file_at_10"], ref["precision_file_at_10"],
                 res["precision_func_at_10"], ref["precision_func_at_10"],
                 res["elapsed_ms"], res["converge_iters"]))

    # Timing: run the largest issue a few times and report the best.
    big = data["issues"][0]
    best = min(rank_issue(nodes, attrs, adj, big)["elapsed_ms"]
               for _ in range(5))
    print("  PPR timing (issue %s, best of 5): %s ms" % (big["id"], best))
    print("  PPR timing (all 3, first run): %s"
          % ", ".join("%s ms" % t for t in timings))
    print("\nselftest: %s (%d issues)" % ("PASS" if all_ok else "FAIL",
                                         len(data["issues"])))
    return 0 if all_ok else 1


# --------------------------------------------------------------------------
# --snapshot : self-contained offline fallback page
# --------------------------------------------------------------------------

def _snapshot_diagnosis(issue):
    """Pre-render a diagnosis for the snapshot: try the committed cache first
    (real LLM answer), else the deterministic heuristic. Never the network."""
    ppr_result = issue.get("ppr", {})
    total_nodes = None
    try:
        total_nodes = json.loads(
            RESULTS_PATH.read_text(encoding="utf-8"))["graph"]["nodes"]
    except Exception:
        pass
    # Prefer a committed cached LLM answer (deterministic prompt hash).
    try:
        msgs = agent.build_prompt(issue, ppr_result)
        h = agent.prompt_hash(agent.get_model(), msgs)
        cached = agent.cache_read(h)
        if cached is not None:
            return {
                "mode_used": "cached",
                "model": cached.get("model"),
                "created": cached.get("created_utc"),
                "text": cached["response_text"],
                "ok": True,
            }
    except Exception:
        pass
    # Deterministic heuristic floor.
    text = agent.heuristic_text(issue, ppr_result, total_nodes)
    return {"mode_used": "heuristic", "model": None, "created": None,
            "text": text, "ok": True}


def build_snapshot() -> Path:
    """Generate web/snapshot.html -- fully self-contained, works via file://."""
    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    nodes, attrs, adj = _ensure_graph()

    issues_out = []
    for issue in data["issues"]:
        rank = rank_issue(nodes, attrs, adj, issue)
        diag = _snapshot_diagnosis(issue)
        issues_out.append({
            "id": issue.get("id"),
            "title_or_context": issue.get("title_or_context", ""),
            "keywords": issue.get("keywords", []),
            "ground_truth": issue.get("ground_truth", {}),
            "grep": issue.get("grep", {}),
            "ppr": rank,
            "diagnosis": diag,
        })

    payload = {
        "meta": data.get("meta", {}),
        "graph": data.get("graph", {}),
        "pillars": data.get("pillars", {}),
        "issues": issues_out,
    }
    # Inline the payload as JSON in a <script> tag. Escape the closing tag.
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = SNAPSHOT_TEMPLATE.replace("__PAYLOAD__", payload_json)
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Write explicit LF bytes (write_text would CRLF-ify on Windows).
    SNAPSHOT_PATH.write_bytes(html.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))
    return SNAPSHOT_PATH


# The snapshot template. It is a compact, self-contained re-implementation of
# the same Executive Light UI, but with NO fetch() and NO server dependency:
# all data is inlined in the __PAYLOAD__ script tag and rendered by inline JS.
SNAPSHOT_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Patchwork POC-Lite — Static Snapshot</title>
<style>
:root{
  --bg:#FFFFFF;--elev:#F8FAFC;--inset:#F1F5F9;
  --ink:#0F172A;--ink2:#334155;--muted:#64748B;
  --indigo:#4F46E5;--electric:#6366F1;
  --emerald:#059669;--ruby:#DC2626;--amber:#D97706;--cyan:#0EA5E9;
  --border:#E2E8F0;--border-card:#CBD5E1;
  --tint-indigo:#EEF2FF;--tint-emerald:#ECFDF5;--tint-ruby:#FEF2F2;
  --tint-amber:#FFFBEB;--tint-cyan:#E0F2FE;
  --shadow:0 4px 20px -2px rgba(15,23,42,.06),0 2px 6px -1px rgba(15,23,42,.03);
  --ease:cubic-bezier(0.22,1,0.36,1);
}
*{box-sizing:border-box}
html{font-size:15px}
body{margin:0;background:var(--bg);color:var(--ink2);
  font-family:-apple-system,"Segoe UI",Inter,system-ui,sans-serif;
  line-height:1.5;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:28px 24px 48px}
.kicker{font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--indigo)}
h1{font-size:30px;font-weight:700;letter-spacing:-.015em;color:var(--ink);margin:8px 0 0}
.mono{font-family:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.card{background:var(--elev);border:1px solid var(--border);border-radius:14px;
  box-shadow:var(--shadow);padding:18px 20px}
.well{background:var(--inset);border-radius:12px;padding:12px 14px}
.pill{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 12px;
  border-radius:999px;font-size:12px;font-weight:600;letter-spacing:.04em;
  border:1px solid transparent}
.pill.indigo{background:var(--tint-indigo);color:var(--indigo);border-color:rgba(79,70,229,.4)}
.pill.emerald{background:var(--tint-emerald);color:var(--emerald);border-color:rgba(5,150,105,.4)}
.pill.amber{background:var(--tint-amber);color:var(--amber);border-color:rgba(217,119,6,.4)}
.pill.ruby{background:var(--tint-ruby);color:var(--ruby);border-color:rgba(220,38,38,.4)}
.pill.muted{background:var(--inset);color:var(--muted);border-color:var(--border)}
.num{font-weight:800;font-feature-settings:"tnum";color:var(--indigo);
  font-variant-numeric:tabular-nums}
.banner{background:var(--tint-amber);border:1px solid rgba(217,119,6,.4);
  border-radius:12px;padding:10px 14px;font-size:13px;color:var(--amber);
  font-weight:600;margin-bottom:18px}
.grid{display:grid;gap:16px}
.cols3{grid-template-columns:repeat(3,1fr)}
.cols2{grid-template-columns:repeat(2,1fr)}
.issue-row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:18px 0}
.sel{cursor:pointer;user-select:none;transition:all .2s var(--ease)}
.sel.active{background:var(--indigo);color:#fff;border-color:var(--indigo)}
.stage{position:relative;padding-left:34px}
.stage .dot{position:absolute;left:0;top:6px;width:14px;height:14px;border-radius:50%;
  background:var(--border);border:2px solid var(--bg)}
.stage.done .dot{background:var(--emerald)}
.stage h3{margin:0 0 6px;font-size:13px;font-weight:700;letter-spacing:.1em;
  text-transform:uppercase;color:var(--ink2)}
.bar{height:10px;border-radius:5px;background:var(--inset);overflow:hidden;margin:4px 0}
.bar>span{display:block;height:100%;background:var(--electric);border-radius:5px}
.row{display:flex;justify-content:space-between;align-items:center;gap:8px;
  font-size:13px;padding:3px 0}
.row .n{color:var(--ink);font-weight:600}
.row.gt{background:var(--tint-emerald);border-radius:6px;padding:3px 8px;margin:2px -8px}
.diag{white-space:pre-wrap;font-size:14px;color:var(--ink2);
  font-family:"JetBrains Mono",ui-monospace,monospace}
.diag b{color:var(--ink)}
.diag code{background:var(--inset);border-radius:4px;padding:1px 5px;font-size:13px}
.diag pre{background:var(--inset);border-radius:8px;padding:10px;overflow:auto}
footer{margin-top:26px;padding-top:16px;border-top:1px solid var(--border);
  font-size:12px;color:var(--muted)}
@media(max-width:820px){.cols3,.cols2{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
  <div class="banner">STATIC SNAPSHOT — offline fallback. No server, no network.
    All data inlined from the committed artifacts.</div>
  <div class="kicker">PATCHWORK · POC-LITE / FEASIBILITY</div>
  <h1>Structural Retrieval, Measured.</h1>
  <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
    <span class="pill muted" id="gstats"></span>
    <span class="pill amber">OFFLINE</span>
  </div>

  <div class="issue-row" id="issueRow"></div>

  <div id="issueCard" class="card" style="margin-bottom:16px"></div>

  <div class="grid cols3" style="margin-bottom:16px">
    <div class="card stage done" id="sGrep"><div class="dot"></div>
      <h3>1 · grep baseline</h3><div id="gGrep"></div></div>
    <div class="card stage done" id="sGraph"><div class="dot"></div>
      <h3>2 · tree-sitter graph</h3><div id="gGraph"></div></div>
    <div class="card stage done" id="sPPR"><div class="dot"></div>
      <h3>3 · Personalized PageRank</h3><div id="gPPR"></div></div>
  </div>

  <div class="card" style="margin-bottom:16px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
      <h3 style="margin:0;font-size:13px;font-weight:700;letter-spacing:.1em;
        text-transform:uppercase;color:var(--ink2)">4 · Agent diagnosis</h3>
      <span class="pill" id="diagMode"></span>
    </div>
    <div class="well"><div class="diag" id="diagText"></div></div>
  </div>

  <footer id="foot"></footer>
</div>
<script>
const P = __PAYLOAD__;
const $ = id => document.getElementById(id);
let cur = 0;

function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function mdLite(s){
  let h = esc(s);
  h = h.replace(/```([\s\S]*?)```/g, (m,c)=>'<pre>'+c+'</pre>');
  h = h.replace(/`([^`]+)`/g, (m,c)=>'<code>'+c+'</code>');
  h = h.replace(/\*\*([^*]+)\*\*/g, (m,c)=>'<b>'+c+'</b>');
  return h;
}
function pill(cls,txt){return '<span class="pill '+cls+'">'+txt+'</span>';}

function renderIssue(i){
  cur = i;
  const d = P.issues[i];
  // selector row
  $('issueRow').innerHTML = P.issues.map((x,j)=>
    '<span class="pill sel'+(j===i?' active':'')+'" data-i="'+j+'">#'+x.id+'</span>'
  ).join('');
  document.querySelectorAll('.sel').forEach(el=>
    el.onclick=()=>renderIssue(+el.dataset.i));
  // issue card
  const gt = d.ground_truth||{};
  const quote = (gt.provenance_quotes&&gt.provenance_quotes[0])||{};
  $('issueCard').innerHTML =
    '<div style="font-size:15px;color:var(--ink);font-weight:600;margin-bottom:8px">'+
      esc(d.title_or_context)+'</div>'+
    '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">'+
      (d.keywords||[]).map(k=>pill('muted',esc(k))).join('')+'</div>'+
    '<div class="well mono" style="font-size:13px">'+
      '<div style="color:var(--muted);font-size:11px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:4px">Ground truth</div>'+
      '<div>file: <b style="color:var(--ink)">'+esc((gt.files||[]).join(', '))+'</b></div>'+
      '<div>symbol: <b style="color:var(--ink)">'+esc((gt.symbols||[]).join(', '))+'</b></div>'+
      (quote.quote?'<div style="margin-top:6px;color:var(--ink2)">&ldquo;'+esc(quote.quote)+'&rdquo; <span style="color:var(--muted)">— '+esc(quote.file)+':'+quote.line+'</span></div>':'')+
    '</div>';
  // grep
  const g = d.grep||{};
  $('gGrep').innerHTML =
    '<div class="row"><span>files matched</span><span class="num">'+(g.files_matched??'—')+'</span></div>'+
    '<div class="row"><span>relevant</span><span class="num">'+(g.relevant_matched??'—')+'</span></div>'+
    '<div class="row"><span>file precision</span><span class="num">'+(g.file_precision??'—')+'</span></div>'+
    '<div class="row"><span>elapsed</span><span class="num">'+(g.elapsed_ms??'—')+' ms</span></div>'+
    '<div style="margin-top:8px">'+pill('ruby','NOISE')+'</div>';
  // graph
  const gr = P.graph||{};
  $('gGraph').innerHTML =
    '<div class="row"><span>nodes</span><span class="num">'+(gr.nodes??'—')+'</span></div>'+
    '<div class="row"><span>edges</span><span class="num">'+(gr.edges??'—')+'</span></div>'+
    '<div class="row"><span>build</span><span class="num">'+(gr.build_seconds??'—')+' s</span></div>';
  // ppr
  const p = d.ppr||{};
  const max = Math.max.apply(null, (p.top10||[]).map(t=>t.score).concat([1e-9]));
  let bars = (p.top10||[]).map((t,j)=>{
    const w = Math.max(4, Math.round(100*t.score/max));
    return '<div class="row'+(t.is_ground_truth?' gt':'')+'">'+
      '<span class="n">'+(j+1)+'. '+esc(t.node)+'</span>'+
      '<span class="num">'+t.score+'</span></div>'+
      '<div class="bar"><span style="width:'+w+'%;background:'+(t.is_ground_truth?'var(--emerald)':'var(--electric)')+'"></span></div>';
  }).join('');
  $('gPPR').innerHTML =
    '<div class="row"><span>seeds</span><span class="num">'+(p.seed_count??'—')+'</span></div>'+
    '<div class="row"><span>converge</span><span class="num">'+(p.elapsed_ms??'—')+' ms / '+(p.converge_iters??'—')+' it</span></div>'+
    '<div class="row"><span>file@10</span><span class="num">'+(p.precision_file_at_10??'—')+'</span></div>'+
    '<div class="row"><span>func@10</span><span class="num">'+(p.precision_func_at_10??'—')+'</span></div>'+
    '<div class="row"><span>true fix rank</span><span class="num">'+(p.rank_of_true_fix??'—')+'</span></div>'+
    '<div style="margin-top:8px">'+bars+'</div>';
  // diagnosis
  const dg = d.diagnosis||{};
  const m = dg.mode_used||'heuristic';
  const cls = m==='live'?'indigo':(m==='cached'?'emerald':'amber');
  $('diagMode').className = 'pill '+cls;
  $('diagMode').textContent = m.toUpperCase()+(dg.model?' · '+dg.model:'');
  $('diagText').innerHTML = mdLite(dg.text||'(no diagnosis)');
  // header stats
  $('gstats').textContent = (gr.nodes??'—')+' nodes · '+(gr.edges??'—')+' edges';
  // footer
  const pl = P.pillars||{};
  const pg = pl.pagerank||{};
  const cg = pl.compile_gate||{};
  const dk = pl.docker||{};
  const conv = (pg.converge_ms||[]).map(x=>x+'ms').join(' / ');
  $('foot').innerHTML =
    '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:8px">'+
      pill('muted','AST build '+(pl.ast&&pl.ast.build_seconds)+'s')+
      pill('muted','PPR converge '+(conv||'—'))+
      pill('emerald','compile gate '+(cg.malformed_rejected??'—')+'/'+((cg.total??0)-(cg.original_accepted?1:0))+' mutations')+
      pill(dk.status==='ok'?'emerald':'amber','docker: '+(dk.status||'—'))+
    '</div>'+
    '<div>All numbers reproduced by <span class="mono">python benchmark.py</span> on the committed artifacts.</div>'+
    '<div>Live demo: <span class="mono">python app.py</span> &rarr; http://127.0.0.1:8000</div>';
}
renderIssue(0);
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Startup banner (strictly ASCII / cp1252-safe)
# --------------------------------------------------------------------------

def banner(host, port):
    lines = [
        "============================================================",
        "  Patchwork POC-Lite  --  offline-first front-end",
        "  Structural Retrieval, Measured.",
        "------------------------------------------------------------",
        "  URL        : http://%s:%d" % (host, port),
        "  Static     : web/snapshot.html  (file:// fallback)",
        "  Endpoints  : /  /api/results  /api/graph",
        "               /api/rank?issue=  /api/agent  /api/agent/modes",
        "  PPR        : pure-Python power iteration (no networkx)",
        "  Agent      : auto -> live -> cached -> heuristic",
        "  Stop       : Ctrl+C",
        "============================================================",
    ]
    for ln in lines:
        sys.stdout.write(ln + "\n")
    sys.stdout.flush()


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    agent.load_env(str(POC_DIR / ".env"))

    if "--selftest" in argv:
        return selftest()

    if "--snapshot" in argv:
        p = build_snapshot()
        size = p.stat().st_size
        print("snapshot written: %s (%d bytes)" % (p, size))
        return 0

    host = "127.0.0.1"
    port = int(os.environ.get("PORT", "8000"))
    _ensure_graph()
    banner(host, port)
    httpd = ThreadingHTTPServer((host, port), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[patchwork] shutting down")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
