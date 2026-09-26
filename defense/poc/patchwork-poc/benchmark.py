"""
benchmark.py
Single instrumented entry point for the Patchwork FYP POC. Builds the
tree-sitter + networkx call graph of the vendored psf/requests snapshot,
runs a keyword-grep baseline and keyword-seeded Personalized PageRank for
THREE real psf/requests issues, measures the AST / PageRank / compile-gate /
Docker pillars, and emits a machine-readable results.json that is the single
source of truth for both the web UI and the defense slide.

Reproduce with:
    python benchmark.py

All three issues are grounded in the vendored source itself: each fix is
tied to a specific symbol by a verbatim comment/docstring in the code (see
ISSUES below for file:line provenance). No internet lookups, no fabricated
titles -- keywords are derived from the code context around the fix.
"""
import json
import os
import platform
import time

import build_graph
import rank_and_compare
import compile_gate
import bench_docker

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requests")
GRAPH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "graph.json")
RESULTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
TOP_K = 10

# ---------------------------------------------------------------------------
# The three issues. Each entry documents provenance: the file:line of the
# verbatim comment/docstring in the vendored source that ties the ground-truth
# symbol to the issue, plus the exact quoted text.
# ---------------------------------------------------------------------------
ISSUES = [
    {
        "id": "6628",
        "title_or_context": (
            "JSONDecodeError was not picklable (crashed process pools); the fix "
            "adds a __reduce__ method so the JSONDecodeError MRO pickles correctly."
        ),
        "keywords": ["json", "decode", "error", "pickle", "reduce", "deserializ"],
        "ground_truth": {
            "files": ["src/requests/exceptions.py"],
            "symbols": ["src.requests.exceptions.JSONDecodeError.__reduce__"],
            "provenance_quotes": [
                {
                    "file": "src/requests/exceptions.py",
                    "line": 55,
                    "quote": (
                        "def __reduce__(self) -> tuple[Any, ...] | str:  # on class "
                        "JSONDecodeError; docstring: 'The __reduce__ method called "
                        "when pickling the object must be the one from the "
                        "JSONDecodeError (be it json/simplejson) as it expects all "
                        "the arguments for instantiation, not just one like the "
                        "IOError, and the MRO would by default call the __reduce__ "
                        "method from the IOError due to the inheritance order.'"
                    ),
                }
            ],
        },
    },
    {
        "id": "3772",
        "title_or_context": (
            "HTTPDigestAuth.handle_401 must not attempt digest-auth on non-4xx "
            "responses; the guard 'if not 400 <= r.status_code < 500' is the fix."
        ),
        "keywords": ["digest", "401", "auth", "handle_401"],
        "ground_truth": {
            "files": ["src/requests/auth.py"],
            "symbols": ["src.requests.auth.HTTPDigestAuth.handle_401"],
            "provenance_quotes": [
                {
                    "file": "src/requests/auth.py",
                    "line": 281,
                    "quote": (
                        "# If response is not 4xx, do not auth\n"
                        "# See https://github.com/psf/requests/issues/3772\n"
                        "if not 400 <= r.status_code < 500:"
                    ),
                }
            ],
        },
    },
    {
        "id": "1084",
        "title_or_context": (
            "On redirects, requests must purge Content-Length/Content-Type/"
            "Transfer-Encoding headers and clear the body; the purged_headers block "
            "in SessionRedirectMixin.resolve_redirects is the fix."
        ),
        "keywords": ["redirect", "purged", "content-length", "resolve_redirects"],
        "ground_truth": {
            "files": ["src/requests/sessions.py"],
            "symbols": ["src.requests.sessions.SessionRedirectMixin.resolve_redirects"],
            "provenance_quotes": [
                {
                    "file": "src/requests/sessions.py",
                    "line": 249,
                    "quote": (
                        "# https://github.com/psf/requests/issues/1084\n"
                        "if resp.status_code not in (codes.temporary_redirect, "
                        "codes.permanent_redirect):"
                    ),
                },
                {
                    "file": "src/requests/sessions.py",
                    "line": 254,
                    "quote": (
                        "# https://github.com/psf/requests/issues/3490\n"
                        "purged_headers = (\"Content-Length\", \"Content-Type\", "
                        "\"Transfer-Encoding\")"
                    ),
                },
            ],
        },
    },
]


def _norm(path):
    return path.replace("\\", "/")


def _cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _ram_gb():
    # Linux: /proc/meminfo
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return round(int(line.split()[1]) / (1024 * 1024), 2)
    except OSError:
        pass
    # Windows: GlobalMemoryStatusEx
    if platform.system() == "Windows":
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return round(stat.ullTotalPhys / (1024 ** 3), 2)
        except Exception:
            return None
    return None


def env_meta():
    return {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": _cpu_model(),
        "ram_gb": _ram_gb(),
        "machine_note": (
            "Local dev machine. All timings are wall-clock measurements "
            "(time.perf_counter) taken on this host at run time."
        ),
    }


def grep_baseline(keywords, ground_truth_files):
    """Naive keyword search over every .py file in the repo. Returns a dict
    with files_matched, relevant_matched, file_precision, elapsed_ms."""
    matched = set()
    t0 = time.perf_counter()
    for dirpath, dirnames, filenames in os.walk(REPO):
        dirnames[:] = [d for d in dirnames if d not in (".git", "venv", "__pycache__", "node_modules")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            fp = os.path.join(dirpath, fn)
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read().lower()
            except OSError:
                continue
            if any(kw.lower() in text for kw in keywords):
                rel = _norm(os.path.relpath(fp, REPO))
                matched.add(rel)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    relevant = 0
    for gt in ground_truth_files:
        for m in matched:
            if gt in m:
                relevant += 1
                break
    precision = (relevant / len(matched)) if matched else 0.0
    return {
        "files_matched": len(matched),
        "relevant_matched": relevant,
        "file_precision": round(precision, 4),
        "elapsed_ms": round(elapsed_ms, 1),
    }


def ppr_for_issue(g, issue):
    """Run keyword-seeded PPR for one issue; return a dict with seed count,
    convergence time, top-10, and precision/rank metrics."""
    keywords = issue["keywords"]
    gt_files = [f.lower() for f in issue["ground_truth"]["files"]]
    gt_symbols = set(issue["ground_truth"]["symbols"])

    ranked, seed, converge_ms = rank_and_compare.run_ppr(g, keywords)
    top = sorted(ranked.items(), key=lambda x: -x[1])[:TOP_K]

    top10 = []
    file_hits = 0
    func_hits = 0
    rank_of_true_fix = None
    for i, (node, score) in enumerate(top, 1):
        file = _norm(g.nodes[node].get("file", ""))
        is_file_hit = any(gt in file for gt in gt_files)
        is_func_hit = node in gt_symbols
        if is_file_hit:
            file_hits += 1
        if is_func_hit:
            func_hits += 1
        top10.append({
            "node": node,
            "file": file,
            "score": round(score, 5),
            "is_ground_truth": bool(is_file_hit or is_func_hit),
        })

    # Rank of the true fix symbol across the FULL ranking (not just top-10).
    full_rank = {node: i for i, (node, _) in enumerate(
        sorted(ranked.items(), key=lambda x: -x[1]), 1)}
    for sym in gt_symbols:
        if sym in full_rank:
            rank_of_true_fix = full_rank[sym]
            break

    return {
        "seed_count": len(seed),
        "converge_ms": round(converge_ms, 1),
        "top10": top10,
        "precision_file_at_10": round(file_hits / TOP_K, 4),
        "precision_func_at_10": round(func_hits / TOP_K, 4),
        "rank_of_true_fix": rank_of_true_fix,
    }


def ast_pillar(g, build_seconds):
    return {
        "nodes": g.number_of_nodes(),
        "edges": g.number_of_edges(),
        "build_seconds": round(build_seconds, 3),
        "parser": "tree-sitter (python grammar)",
    }


def pagerank_pillar(issue_results):
    return {
        "algorithm": "networkx.pagerank (personalized, alpha=0.85)",
        "issues_measured": len(issue_results),
        "converge_ms": [r["ppr"]["converge_ms"] for r in issue_results],
        "best_rank_of_true_fix": min(
            (r["ppr"]["rank_of_true_fix"] for r in issue_results
             if r["ppr"]["rank_of_true_fix"] is not None),
            default=None,
        ),
    }


def main():
    meta = env_meta()

    # --- Build the graph (timed) -------------------------------------------
    t0 = time.perf_counter()
    g = build_graph.build_graph(REPO)
    build_seconds = time.perf_counter() - t0
    data = nx_node_link(g)
    with open(GRAPH_PATH, "w", newline="\n") as f:
        json.dump(data, f, indent=2)

    # --- Per-issue measurements --------------------------------------------
    issue_results = []
    for issue in ISSUES:
        grep = grep_baseline(issue["keywords"], issue["ground_truth"]["files"])
        ppr = ppr_for_issue(g, issue)
        issue_results.append({
            "id": issue["id"],
            "title_or_context": issue["title_or_context"],
            "keywords": issue["keywords"],
            "ground_truth": issue["ground_truth"],
            "grep": grep,
            "ppr": ppr,
        })

    # --- Pillars -------------------------------------------------------------
    pillars = {
        "ast": ast_pillar(g, build_seconds),
        "pagerank": pagerank_pillar(issue_results),
        "compile_gate": compile_gate.run_gate(),
        "docker": bench_docker.run_bench(),
    }

    results = {
        "meta": meta,
        "graph": {
            "nodes": g.number_of_nodes(),
            "edges": g.number_of_edges(),
            "build_seconds": round(build_seconds, 3),
            "source": "requests vendored snapshot",
            "version": "2.34.2",
        },
        "issues": issue_results,
        "pillars": pillars,
    }

    with open(RESULTS_PATH, "w", newline="\n") as f:
        json.dump(results, f, indent=2)

    # --- Console summary -----------------------------------------------------
    print(f"Graph: {g.number_of_nodes()} nodes / {g.number_of_edges()} edges "
          f"(built in {build_seconds:.2f}s)")
    print(f"{'issue':>6} | {'grep files':>10} | {'grep prec':>9} | "
          f"{'ppr file@10':>11} | {'ppr func@10':>11} | {'rank':>4}")
    for r in issue_results:
        print(f"#{r['id']:>5} | {r['grep']['files_matched']:>10} | "
              f"{r['grep']['file_precision']:>9.3f} | "
              f"{r['ppr']['precision_file_at_10']:>11.3f} | "
              f"{r['ppr']['precision_func_at_10']:>11.3f} | "
              f"{str(r['ppr']['rank_of_true_fix']):>4}")
    print(f"\nDocker pillar: {pillars['docker']['status']}")
    print(f"Compile gate: {pillars['compile_gate']['malformed_rejected']}/"
          f"{pillars['compile_gate']['total']} rejected, original "
          f"{'accepted' if pillars['compile_gate']['original_accepted'] else 'REJECTED'}")
    print(f"\nWrote {RESULTS_PATH}")


def nx_node_link(g):
    import networkx as nx
    return nx.node_link_data(g, edges="edges")


if __name__ == "__main__":
    main()
