"""Local web server for the Patchwork live demonstration.

Every "live" endpoint calls the real Patchwork modules on a working copy of a
sample repository; nothing is pre-computed:

* M1  ``_Builder.build``                      -> code graph and build report
* M2  ``prepare_retrieval_graph`` / ``map_seeds`` / ``rank``  (same path as ``patchwork m2 rank``)
* M2  ``execute_search_entity`` / ``execute_traverse_graph``  (the agent tools)
* M3  ``read_code`` / ``edit_code``           (the agent's guarded editor)
* M3  ``run_sandbox``                          (tests in Docker, network disabled)

Recorded agent runs and experiment results are read from the committed run logs
and are labelled as recorded in the interface.

Run::

    uv run python -m web.server            # http://127.0.0.1:8765
    PATCHWORK_WEB_HOST=0.0.0.0 uv run python -m web.server   # inside Docker
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from patchwork.m1_graph import Graph, GraphError
from patchwork.m1_graph.builder import BuildReport, _Builder
from patchwork.m1_graph.ingest import ingest
from patchwork.m2_retrieval import (
    EntityIndex,
    RetrievalError,
    execute_search_entity,
    execute_traverse_graph,
    map_seeds,
    prepare_retrieval_graph,
    rank,
)
from patchwork.m3_editing.codestruct import edit_code, read_code
from patchwork.m3_editing.sandbox.image import DEFAULT_SANDBOX_IMAGE, is_docker_available
from patchwork.m3_editing.sandbox.run import run_sandbox

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
RESULTS = ROOT / "benchmarks" / "results"
ANNOTATIONS_FILE = Path(__file__).resolve().parent / "trace_annotations.json"

SAMPLES: dict[str, dict[str, Any]] = {
    "shop": {
        "label": "Demo shop (4 files, with tests)",
        "path": Path(__file__).resolve().parent / "samples" / "shop",
        "issue": (
            "Cart total is wrong when a discount code is used.\n"
            "Adding a notebook for 100 and using the code SAVE10 gives a total of 10 "
            "instead of 90. Without a code the total is 0."
        ),
        "has_tests": True,
    },
    "requests": {
        "label": "Requests library (37 files)",
        "path": ROOT / "benchmarks" / "corpora" / "requests",
        "issue_file": ROOT / "benchmarks" / "e1" / "issue-6628.txt",
        "has_tests": False,
    },
}

ARM_NAMES = {
    "A1_react": "Baseline",
    "A2_context": "Graph Tools",
    "A3_edit": "Guarded Editing",
    "A4_full": "Full System",
}
SEED_DIRS = {
    "42": "trajs_lit4arm_n28",
    "43": "trajs_lit4arm_n28_seed43",
    "44": "trajs_lit4arm_n28_seed44",
}
EXAMPLE_RUNS = [
    ("42", "microsoft__qcodes-8039", "A4_full", "Search, compile gate catch, resolved in 18 steps"),
    ("43", "celestoai__smolvm-172", "A4_full", "Guarded edits applied, task resolved"),
    ("43", "nesquena__hermes-webui-2056", "A3_edit", "Guarded edits applied, fix still wrong"),
    ("43", "agronholm__anyio-1134", "A2_context", "Resolved without calling the graph tools"),
    ("44", "pennylaneai__pennylane-9298", "A1_react", "Only the shell-only baseline resolved"),
]
MAX_GRAPH_NODES = 70
MAX_TEXT = 4000


class DemoError(Exception):
    """An error caused by the request; reported to the user with status 400."""


@dataclass
class Workspace:
    """The working copy of one sample repository and its built graph."""

    key: str
    root: Path
    graph: Graph | None = None
    report: BuildReport | None = None
    index: EntityIndex | None = None
    file_text: dict[str, str] = field(default_factory=dict)


_LOCK = threading.Lock()
_STATE: dict[str, Workspace] = {}


def _clip(text: str, limit: int = MAX_TEXT) -> str:
    return (
        text
        if len(text) <= limit
        else text[:limit] + f"\n... ({len(text) - limit} more characters)"
    )


def _timed(fn: Any, *args: Any, **kwargs: Any) -> tuple[Any, float]:
    t0 = time.perf_counter()
    out = fn(*args, **kwargs)
    return out, round(time.perf_counter() - t0, 4)


def _workspace(key: str | None = None) -> Workspace:
    ws = _STATE.get("current")
    if ws is None or (key is not None and ws.key != key):
        ws = _load_sample(key or "shop")
    return ws


def _load_sample(key: str) -> Workspace:
    if key not in SAMPLES:
        raise DemoError(f"Unknown repository '{key}'. Choose one of: {', '.join(SAMPLES)}.")
    old = _STATE.get("current")
    if old is not None:
        shutil.rmtree(old.root.parent, ignore_errors=True)
    # Inside Docker, PATCHWORK_WORK_DIR is bind-mounted at the same path on the host, so the
    # sandbox container started through the host's Docker daemon can mount the working copy.
    work_dir = os.environ.get("PATCHWORK_WORK_DIR")
    if work_dir:
        Path(work_dir).mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="patchwork-demo-", dir=work_dir or None))
    dest = tmp / key
    shutil.copytree(SAMPLES[key]["path"], dest, ignore=shutil.ignore_patterns("__pycache__"))
    ws = Workspace(key=key, root=dest)
    _STATE["current"] = ws
    return ws


def _node_view(graph: Graph, node_id: str) -> dict[str, Any]:
    node = graph.node(node_id)
    return {
        "id": node.id,
        "kind": node.kind.value,
        "file": node.span.path,
        "start": node.span.start_line,
        "end": node.span.end_line,
    }


def _subgraph(graph: Graph, focus: list[str]) -> dict[str, Any]:
    """Return focus nodes plus their direct neighbours, capped for drawing."""
    keep: list[str] = []
    seen: set[str] = set()

    def add(nid: str) -> None:
        if nid not in seen and len(keep) < MAX_GRAPH_NODES:
            seen.add(nid)
            keep.append(nid)

    edges = [e for e in graph.edges() if e.kind.value != "defines"]
    if len(graph.nodes()) <= MAX_GRAPH_NODES:
        for n in graph.nodes():
            add(n.id)
    else:
        for nid in focus:
            add(nid)
        for e in edges:
            if e.src in focus:
                add(e.dst)
            elif e.dst in focus:
                add(e.src)
    out_edges = [
        {
            "from": e.src,
            "to": e.dst,
            "kind": e.kind.value,
            "resolution": getattr(e.resolution, "value", None),
        }
        for e in edges
        if e.src in seen and e.dst in seen and e.src != e.dst
    ]
    nodes = []
    for nid in keep:
        try:
            nodes.append(_node_view(graph, nid))
        except (KeyError, GraphError):
            continue
    return {"nodes": nodes, "edges": out_edges}


# --------------------------------------------------------------------------- live endpoints


def api_status(_: dict[str, Any]) -> dict[str, Any]:
    ws = _STATE.get("current")
    docker_ok, docker_detail = is_docker_available(timeout_s=5.0)
    return {
        "repository": ws.key if ws else None,
        "built": bool(ws and ws.graph is not None),
        "nodes": len(ws.graph.nodes()) if ws and ws.graph else 0,
        "docker": docker_ok,
        "docker_detail": docker_detail,
        "samples": [
            {
                "key": k,
                "label": v["label"],
                "has_tests": v["has_tests"],
                "issue": v.get("issue") or v["issue_file"].read_text(encoding="utf-8"),
            }
            for k, v in SAMPLES.items()
        ],
    }


def api_build(body: dict[str, Any]) -> dict[str, Any]:
    ws = _load_sample(str(body.get("repository") or "shop"))
    t0 = time.perf_counter()
    result = ingest(ws.root)
    graph, report = _Builder(ws.root).build(result)
    elapsed = round(time.perf_counter() - t0, 4)
    ws.graph, ws.report = graph, report
    ws.file_text = {f.path: f.text for f in result.files}
    ws.index = EntityIndex.from_graph(graph, repo_root=ws.root, file_text=ws.file_text)
    return {
        "repository": ws.key,
        "seconds": elapsed,
        "files_read": report.files_ok,
        "files_skipped": [{"path": p, "reason": r} for p, r in report.files_skipped],
        "nodes": len(graph.nodes()),
        "links": len(graph.edges()),
        "node_counts": report.node_counts,
        "edge_counts": report.edge_counts,
        "resolution": report.resolution,
        "sha256": graph.sha256(),
        "files": sorted(p for p in ws.file_text if p.endswith(".py")),
        "graph": _subgraph(graph, []) if len(graph.nodes()) <= MAX_GRAPH_NODES else None,
    }


def _built() -> Workspace:
    ws = _workspace()
    if ws.graph is None or ws.index is None:
        raise DemoError("Build the code graph first (step 1).")
    return ws


def api_rank(body: dict[str, Any]) -> dict[str, Any]:
    ws = _built()
    assert ws.graph is not None
    issue = str(body.get("issue") or "").strip()
    if not issue:
        raise DemoError("Type an issue description to rank code for.")
    top_k = max(1, min(25, int(body.get("top_k") or 10)))
    t0 = time.perf_counter()
    try:
        filtered = prepare_retrieval_graph(ws.graph)
        seeds = map_seeds(filtered, issue)
        ranked = rank(filtered, seeds, top_k=top_k)
    except RetrievalError as exc:
        raise DemoError(f"Ranking stopped: {exc}") from exc
    elapsed = round(time.perf_counter() - t0, 4)
    results = [
        {**_node_view(ws.graph, r.node_id), "rank": r.rank, "score": round(r.score, 6)}
        for r in ranked
    ]
    return {
        "seconds": elapsed,
        "seed_count": len(seeds.seeds),
        "unmatched_words": seeds.unresolved,
        "mentions": seeds.explicit_mentions,
        "results": results,
        "graph": _subgraph(ws.graph, [r.node_id for r in ranked]),
    }


def api_search(body: dict[str, Any]) -> dict[str, Any]:
    ws = _built()
    assert ws.index is not None
    query = str(body.get("query") or "")
    res, elapsed = _timed(execute_search_entity, ws.index, query, int(body.get("limit") or 10))
    return {"seconds": elapsed, "ok": res.ok, "output": res.output}


def api_traverse(body: dict[str, Any]) -> dict[str, Any]:
    ws = _built()
    assert ws.index is not None
    res, elapsed = _timed(
        execute_traverse_graph,
        ws.index,
        str(body.get("entity") or ""),
        direction=str(body.get("direction") or "both"),
        hops=int(body.get("hops") or 1),
    )
    return {"seconds": elapsed, "ok": res.ok, "output": res.output}


def api_read(body: dict[str, Any]) -> dict[str, Any]:
    ws = _workspace()
    res, elapsed = _timed(
        read_code, ws.root, str(body.get("path") or ""), str(body.get("selector") or "") or None
    )
    return {
        "seconds": elapsed,
        "ok": res.ok,
        "error_kind": res.error_kind,
        "output": _clip(res.output),
    }


def api_edit(body: dict[str, Any]) -> dict[str, Any]:
    ws = _workspace()
    path = str(body.get("path") or "")
    target = (ws.root / path).resolve()
    before = target.read_bytes() if target.is_file() and ws.root in target.parents else None
    res, elapsed = _timed(
        edit_code,
        ws.root,
        path,
        str(body.get("operation") or "replace"),
        str(body.get("selector") or "") or None,
        str(body.get("code") or ""),
    )
    after = target.read_bytes() if target.is_file() and ws.root in target.parents else None
    return {
        "seconds": elapsed,
        "ok": res.ok,
        "applied": res.applied,
        "gate_rejected": res.gate_rejected,
        "error_kind": res.error_kind,
        "output": _clip(res.output),
        "diff": _clip(res.diff),
        "file_unchanged": before is not None and before == after,
    }


def _units(text: str) -> list[dict[str, Any]]:
    """Functions, methods and classes of one file, with their current line ranges."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    found: list[dict[str, Any]] = []

    def walk(body: list[ast.stmt], prefix: str) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{node.name}"
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                if prefix and kind == "function":
                    kind = "method"
                start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                found.append(
                    {"name": name, "kind": kind, "start": start, "end": node.end_lineno or start}
                )
                if isinstance(node, ast.ClassDef):
                    walk(node.body, f"{name}.")

    walk(tree.body, "")
    return found


def _file_text(ws: Workspace, path: str) -> str:
    target = (ws.root / path).resolve()
    if ws.root.resolve() not in target.parents or not target.is_file():
        raise DemoError(f"No such file in the repository: {path}")
    return target.read_text(encoding="utf-8")


def api_units(body: dict[str, Any]) -> dict[str, Any]:
    ws = _workspace()
    path = str(body.get("path") or "")
    text = _file_text(ws, path)
    lines = text.splitlines()
    found = _units(text)
    counts: dict[str, int] = {}
    for u in found:
        counts[u["name"]] = counts.get(u["name"], 0) + 1
    # Names defined more than once (e.g. typing overloads) are left out: editCode rightly
    # refuses them as ambiguous, which is not what these examples are meant to show.
    units = [
        {**u, "source": "\n".join(lines[u["start"] - 1 : u["end"]])}
        for u in found
        if counts[u["name"]] == 1
    ]
    return {"path": path, "units": units}


# The correct fix for the demo shop's bug (the issue text describes the expected totals).
SHOP_FIX = {
    ("shop/pricing.py", "apply_discount"): (
        "def apply_discount(amount, code):\n"
        '    """Return the amount to pay after applying a discount code."""\n'
        "    rate = discount_rate(code)\n"
        "    return amount * (1 - rate)"
    ),
}
EXAMPLE_KINDS = ("broken", "wrong_name", "fix")


def _break_syntax(source: str) -> str:
    """Remove the last closing bracket, as a typing slip would; fall back to the colon."""
    cut = source.rfind(")")
    if cut != -1:
        return source[:cut] + source[cut + 1 :]
    first, _, rest = source.partition("\n")
    return first.rstrip().rstrip(":") + ("\n" + rest if rest else "")


def api_edit_example(body: dict[str, Any]) -> dict[str, Any]:
    """Build one of three example edits for a chosen unit and send it through editCode."""
    ws = _workspace()
    path = str(body.get("path") or "")
    name = str(body.get("unit") or "")
    kind = str(body.get("kind") or "")
    if kind not in EXAMPLE_KINDS:
        raise DemoError(f"Unknown example: {kind}")
    text = _file_text(ws, path)
    unit = next((u for u in _units(text) if u["name"] == name), None)
    if unit is None:
        raise DemoError(f"No function or class named {name} in {path}.")
    source = "\n".join(text.splitlines()[unit["start"] - 1 : unit["end"]])
    if kind == "broken":
        selector, code = name, _break_syntax(source)
    elif kind == "wrong_name":
        # The most common agent mistake in the experiment: a line of code where the name belongs.
        body_lines = [ln.strip() for ln in source.splitlines()[1:] if ln.strip()]
        selector, code = (body_lines[-1] if body_lines else source.strip()), source
    else:
        fix = SHOP_FIX.get((path, name)) if ws.key == "shop" else None
        if fix is None:
            raise DemoError("The correct fix is known only for apply_discount in the demo shop.")
        selector, code = name, fix
    out = api_edit({"path": path, "operation": "replace", "selector": selector, "code": code})
    return {
        **out,
        "sent": {"path": path, "operation": "replace", "selector": selector, "code": code},
    }


def api_reset(_: dict[str, Any]) -> dict[str, Any]:
    ws = _workspace()
    key = ws.key
    built = ws.graph is not None
    _load_sample(key)
    if built:
        return {"restored": key, **api_build({"repository": key})}
    return {"restored": key}


def api_test(_: dict[str, Any]) -> dict[str, Any]:
    ws = _workspace()
    if not SAMPLES[ws.key]["has_tests"]:
        raise DemoError("This repository has no test suite in the demo. Choose the demo shop.")
    outcome, elapsed = _timed(run_sandbox, ws.root, ("pytest", "-q"), timeout_s=300.0)
    return {
        "seconds": elapsed,
        "image": DEFAULT_SANDBOX_IMAGE,
        "status": outcome.status,
        "passed": outcome.pass_count,
        "failed": outcome.fail_count,
        "summary": _clip(outcome.failure_summary, 1500),
        "output": _clip((outcome.stdout or "") + (outcome.stderr or ""), 3000),
    }


# --------------------------------------------------------------------------- recorded data


def _run_dir(seed: str, instance: str) -> Path:
    if seed not in SEED_DIRS:
        raise DemoError("Seed must be 42, 43 or 44.")
    base = RESULTS / SEED_DIRS[seed]
    names = {p.name for p in base.iterdir() if p.is_dir()}
    if instance not in names:
        raise DemoError(f"No recorded task named '{instance}'.")
    return base / instance


def api_runs(_: dict[str, Any]) -> dict[str, Any]:
    tasks = sorted(p.name for p in (RESULTS / SEED_DIRS["42"]).iterdir() if p.is_dir())
    return {
        "tasks": tasks,
        "seeds": list(SEED_DIRS),
        "configurations": [{"key": k, "label": v} for k, v in ARM_NAMES.items()],
        "examples": [
            {"seed": s, "task": t, "configuration": a, "label": ARM_NAMES[a], "note": n}
            for s, t, a, n in EXAMPLE_RUNS
        ],
    }


def _load_trace_annotations() -> dict[str, Any]:
    if not ANNOTATIONS_FILE.is_file():
        return {}
    try:
        data = json.loads(ANNOTATIONS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    runs = data.get("runs")
    return runs if isinstance(runs, dict) else {}


def api_run(body: dict[str, Any]) -> dict[str, Any]:
    seed = str(body.get("seed") or "")
    arm = str(body.get("configuration") or "")
    if arm not in ARM_NAMES:
        raise DemoError("Unknown configuration.")
    folder = _run_dir(seed, str(body.get("task") or ""))
    ev = json.loads((folder / f"{arm}.eval.json").read_text(encoding="utf-8"))
    traj = json.loads((folder / f"{arm}.traj.json").read_text(encoding="utf-8"))
    outputs = {
        m.get("tool_call_id"): m.get("content") or ""
        for m in traj["messages"]
        if m.get("role") == "tool"
    }
    steps: list[dict[str, Any]] = []
    for msg in traj["messages"]:
        if msg.get("role") != "assistant":
            continue
        calls = []
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"raw": tc["function"].get("arguments")}
            out = str(outputs.get(tc.get("id"), ""))
            calls.append({"tool": tc["function"]["name"], "args": args, "output": _clip(out, 1500)})
        steps.append(
            {
                "step": len(steps) + 1,
                "text": _clip(str(msg.get("content") or ""), 600),
                "calls": calls,
            }
        )
    grade = ev.get("grade") or {}
    issue = next((m["content"] for m in traj["messages"] if m.get("role") == "user"), "")
    run_key = f"{seed}/{folder.name}/{arm}"
    annotation = _load_trace_annotations().get(run_key)
    return {
        "seed": seed,
        "task": folder.name,
        "configuration": ARM_NAMES[arm],
        "issue": _clip(str(issue), 2500),
        "resolved": bool(grade.get("resolved")),
        "target_tests": [grade.get("fail_to_pass_passed"), grade.get("fail_to_pass_total")],
        "existing_tests": [grade.get("pass_to_pass_passed"), grade.get("pass_to_pass_total")],
        "exit_status": ev.get("exit_status"),
        "steps_taken": ev.get("steps"),
        "tokens": ev.get("total_tokens"),
        "minutes": round(float(ev.get("wall_time_s") or 0) / 60, 1),
        "patch": _clip(str(ev.get("patch_diff") or ""), 6000),
        "tool_calls_by_name": ev.get("tool_calls_by_name"),
        "annotation": annotation if isinstance(annotation, dict) else None,
        "steps": steps,
    }


def api_results(_: dict[str, Any]) -> dict[str, Any]:
    data = json.loads((RESULTS / "final1_report_numbers.json").read_text(encoding="utf-8"))
    arms = data["arms"]
    return {
        "configurations": [
            {
                "label": ARM_NAMES[k],
                "per_seed": arms[k]["per_seed_resolved"],
                "resolved": arms[k]["pooled_resolved"],
                "rate": arms[k]["pooled_rate_pct"],
                "interval": arms[k]["task_cluster_bootstrap95_pct"],
                "tokens": arms[k]["mean_total_tokens"],
                "token_change": arms[k]["token_change_vs_baseline_pct"],
            }
            for k in ARM_NAMES
        ],
        "factorial": data["factorial"],
        "editor": data["guarded_editor"],
        "termination": data["termination"],
        "runs": data["protocol"]["n_runs"],
        "tasks": data["protocol"]["n_instances"],
    }


ROUTES = {
    ("GET", "/api/status"): api_status,
    ("POST", "/api/build"): api_build,
    ("POST", "/api/rank"): api_rank,
    ("POST", "/api/search"): api_search,
    ("POST", "/api/traverse"): api_traverse,
    ("POST", "/api/read"): api_read,
    ("POST", "/api/edit"): api_edit,
    ("POST", "/api/units"): api_units,
    ("POST", "/api/edit-example"): api_edit_example,
    ("POST", "/api/reset"): api_reset,
    ("POST", "/api/test"): api_test,
    ("GET", "/api/runs"): api_runs,
    ("POST", "/api/run"): api_run,
    ("GET", "/api/results"): api_results,
}

CONTENT_TYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".svg": "image/svg+xml",
}


def _vis_network_js() -> bytes:
    import pyvis

    found = sorted(Path(pyvis.__file__).parent.rglob("vis-network.min.js"))
    return found[-1].read_bytes() if found else b""


class Handler(BaseHTTPRequestHandler):
    server_version = "PatchworkDemo/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[demo] {self.address_string()} {format % args}", flush=True)

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    def _dispatch(self, method: str) -> None:
        path = self.path.split("?", 1)[0]
        fn = ROUTES.get((method, path))
        if fn is not None:
            body: dict[str, Any] = {}
            if method == "POST":
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw or b"{}")
                except json.JSONDecodeError:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": "Request body is not valid JSON."})
                    return
            try:
                with _LOCK:
                    self._json(HTTPStatus.OK, fn(body))
            except DemoError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                # Report unexpected failures to the page instead of dropping the connection.
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(exc).__name__}: {exc}"}
                )
            return
        if method != "GET":
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return
        if path == "/static/vis-network.min.js":
            self._send(HTTPStatus.OK, _vis_network_js(), "text/javascript")
            return
        name = "index.html" if path == "/" else path.removeprefix("/static/")
        target = (STATIC / name).resolve()
        if STATIC not in target.parents or not target.is_file():
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return
        self._send(
            HTTPStatus.OK, target.read_bytes(), CONTENT_TYPES.get(target.suffix, "text/plain")
        )

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")


def main() -> None:
    host = os.environ.get("PATCHWORK_WEB_HOST", "127.0.0.1")
    port = int(os.environ.get("PATCHWORK_WEB_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Patchwork demo running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ws = _STATE.get("current")
        if ws is not None:
            shutil.rmtree(ws.root.parent, ignore_errors=True)


if __name__ == "__main__":
    main()
