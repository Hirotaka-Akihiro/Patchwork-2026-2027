"""Command-line interface for Patchwork.

Exit-code contract: every failure path exits with a non-zero status and a
single-line ``error: ...`` message — argument validation errors (argparse)
and unparseable/malformed graph files exit 2 via ``SystemExit``; command
body failures (missing inputs, retrieval/precondition errors) return 2.
Errors go to stderr except where an existing test pins stdout; no failure
path produces an uncaught traceback at the API boundary.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from patchwork import __version__
from patchwork.m1_graph import Graph, GraphError, build_graph, build_report


def _add_m1(subparsers: argparse._SubParsersAction) -> None:
    m1 = subparsers.add_parser("m1", help="Module 1: code graph construction")
    m1_sub = m1.add_subparsers(dest="m1_command", required=True)

    build = m1_sub.add_parser("build", help="Build the code graph for a source tree")
    build.add_argument("root", type=Path, help="Source tree to ingest")
    build.add_argument("--out", type=Path, default=None, help="Write graph JSON here")
    build.add_argument("--report", type=Path, default=None, help="Write build report JSON here")


def _positive_int(raw: str) -> int:
    """argparse ``type``: a positive integer (``<= 0`` is rejected at parse time)."""
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: {raw!r}") from None
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be a positive integer, got {value}")
    return value


def _add_m2(subparsers: argparse._SubParsersAction) -> None:
    m2 = subparsers.add_parser("m2", help="Module 2: retrieval (seeded-PPR ranking)")
    m2_sub = m2.add_subparsers(dest="m2_command", required=True)

    rank_cmd = m2_sub.add_parser("rank", help="Rank graph nodes for an issue text file")
    rank_cmd.add_argument("issue_file", type=Path, help="Issue text file (title + body)")
    rank_cmd.add_argument(
        "--graph", type=Path, required=True, help="Graph JSON file (from m1 build --out)"
    )
    rank_cmd.add_argument(
        "--top-k",
        type=_positive_int,
        default=15,
        help="Number of nodes to return (default 15; must be > 0)",
    )

    eval_cmd = m2_sub.add_parser("eval", help="Run the E1 labeled evaluation")
    eval_cmd.add_argument(
        "--graph", type=Path, required=True, help="Graph JSON file (from m1 build --out)"
    )
    eval_cmd.add_argument(
        "--e1",
        type=Path,
        required=True,
        help="E1 labels directory (labels.json + issue text files)",
    )
    eval_cmd.add_argument("--out", type=Path, default=None, help="Write results JSON here")


def _add_m3(subparsers: argparse._SubParsersAction) -> None:
    m3 = subparsers.add_parser("m3", help="Module 3: LibCST editing and compile gate")
    m3_sub = m3.add_subparsers(dest="m3_command", required=True)

    mut = m3_sub.add_parser(
        "mutate",
        help="Rank target symbol from issue text and apply a compile-gated edit",
    )
    mut.add_argument("file", type=Path, help="Target Python source file")
    mut.add_argument("issue_file", type=Path, help="Issue text file (title + body)")
    mut.add_argument(
        "--graph", type=Path, required=True, help="Graph JSON file (from m1 build --out)"
    )
    mut.add_argument("--op", default="replace_body", help="M3 edit op (default: replace_body)")
    mut.add_argument("--source", default=None, help="Replacement or inserted source text")
    mut.add_argument("--old-name", default=None, help="Old identifier name (rebind_attribute)")
    mut.add_argument(
        "--new-name",
        default=None,
        help="New identifier name or parameter spec (rebind_attribute / update_signature)",
    )
    mut.add_argument(
        "--position",
        default=None,
        help="Insert position (before|after|body_start|body_end) or signature part",
    )
    mut.add_argument("--index", type=int, default=None, help="Statement index for remove_statement")
    mut.add_argument(
        "--node-id",
        default=None,
        help="Explicit graph node ID to target instead of M2 ranking",
    )
    mut.add_argument(
        "--top-k",
        type=_positive_int,
        default=15,
        help="Number of ranked nodes to inspect from M2 (default 15; must be > 0)",
    )
    mut.add_argument(
        "--write",
        action="store_true",
        default=False,
        help="Write accepted candidate back to <file>",
    )
    mut.add_argument("--out", type=Path, default=None, help="Write mutated source to path")

    edit_cmd = m3_sub.add_parser(
        "edit",
        help="Apply a structure-backed str_replace_editor command (view|create|str_replace|insert)",
    )
    edit_cmd.add_argument("path", help="Target file or directory path")
    edit_cmd.add_argument(
        "--command",
        required=True,
        choices=("view", "create", "str_replace", "insert"),
        help="Editor subcommand",
    )
    edit_cmd.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Workspace root directory (default: current directory)",
    )
    edit_cmd.add_argument(
        "--mode",
        choices=("structured", "literal"),
        default="structured",
        help="Editing backend mode (default: structured)",
    )
    edit_cmd.add_argument("--old-file", type=Path, default=None, help="File with old_str")
    edit_cmd.add_argument("--new-file", type=Path, default=None, help="File with new_str")
    edit_cmd.add_argument(
        "--file-text-file", type=Path, default=None, help="File with file_text for create"
    )
    edit_cmd.add_argument("--old-str", default=None, help="Literal old_str for str_replace")
    edit_cmd.add_argument("--new-str", default=None, help="Replacement or inserted text")
    edit_cmd.add_argument("--file-text", default=None, help="Initial file contents for create")
    edit_cmd.add_argument("--insert-line", type=int, default=None, help="0-based line for insert")
    edit_cmd.add_argument(
        "--view-range",
        type=int,
        nargs=2,
        default=None,
        metavar=("START", "END"),
        help="1-based inclusive [start, end] line range for view (-1 for EOF)",
    )
    edit_cmd.add_argument(
        "--no-write",
        action="store_true",
        default=False,
        help="Validate and print output without writing to disk",
    )


def _add_visualize(subparsers: argparse._SubParsersAction) -> None:
    vis = subparsers.add_parser(
        "visualize",
        help="Export self-contained interactive graph visualizer HTML",
    )
    vis.add_argument("target", type=Path, help="Source directory or graph JSON file")
    vis.add_argument(
        "--issue",
        type=Path,
        default=None,
        help="Issue text file (runs M2 retrieval & overlays ranking)",
    )
    vis.add_argument(
        "--out",
        type=Path,
        default=Path("graph.html"),
        help="Output HTML file path (default: graph.html)",
    )
    vis.add_argument(
        "--top-k",
        type=_positive_int,
        default=15,
        help="Number of ranked nodes to display (default: 15; must be > 0)",
    )
    vis.add_argument(
        "--max-tokens",
        type=_positive_int,
        default=3500,
        help="Context assembly token limit (default: 3500; must be > 0)",
    )
    vis.add_argument(
        "--open",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Open HTML in default browser (default: True, use --no-open to skip)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="patchwork", description=__doc__)
    parser.add_argument("--version", action="version", version=f"patchwork {__version__}")
    subparsers = parser.add_subparsers(dest="module", required=True)
    _add_m1(subparsers)
    _add_m2(subparsers)
    _add_m3(subparsers)
    _add_visualize(subparsers)
    return parser


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _load_graph(path: Path) -> Graph:
    """Load a graph JSON file; emit diagnostic and exit 2 on failure."""
    if not path.is_file():
        print(f"error: graph file not found: {path}", flush=True)
        raise SystemExit(2)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Graph.from_dict(data)
    except (ValueError, KeyError, GraphError) as exc:
        print(f"error: invalid graph file {path}: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(2) from exc


def _cmd_m1_build(args: argparse.Namespace) -> int:
    root: Path = args.root
    if not root.is_dir():
        print(f"error: not a directory: {root}", flush=True)
        return 2

    t0 = time.perf_counter()
    graph = build_graph(root)
    report = build_report(root)
    wall = time.perf_counter() - t0

    if args.out is not None:
        _write_json(args.out, graph.to_dict())
    if args.report is not None:
        _write_json(args.report, report.to_dict())

    n_nodes = len(graph.nodes())
    n_edges = len(graph.edges())
    res = report.resolution
    total = sum(res.values())
    hist = " ".join(f"{k}={v}" for k, v in sorted(res.items())) or "none"
    print(f"files: {report.files_ok}/{report.files_total} ok, {len(report.files_skipped)} skipped")
    print(f"nodes: {n_nodes}")
    print(f"edges: {n_edges}")
    print(f"resolution: {hist}" + (f" ({total} calls)" if total else ""))
    print(f"wall: {wall:.3f}s")
    return 0


def _cmd_m2_rank(args: argparse.Namespace) -> int:
    """Rank graph nodes for an issue text file."""
    from patchwork.m2_retrieval import RetrievalError, map_seeds, prepare_retrieval_graph, rank

    issue_path: Path = args.issue_file
    if not issue_path.is_file():
        print(f"error: issue file not found: {issue_path}", flush=True)
        return 2

    graph = _load_graph(args.graph)
    issue_text = issue_path.read_text(encoding="utf-8")

    t0 = time.perf_counter()
    try:
        # Same graph preparation as the E1 evaluation: rank/eval share semantics.
        filtered = prepare_retrieval_graph(graph)
        seed_result = map_seeds(filtered, issue_text)
        ranked = rank(filtered, seed_result, top_k=args.top_k)
    except (RetrievalError, GraphError) as exc:
        print(f"error: ranking failed: {exc}", file=sys.stderr, flush=True)
        return 2
    wall = time.perf_counter() - t0

    print(f"issue: {issue_path.name}")
    print(f"seeds: {len(seed_result.seeds)}  unresolved: {seed_result.unresolved}")
    print(f"top-{args.top_k}:")
    for rn in ranked:
        print(f"  {rn.rank:2d}  {rn.node_id:60s}  {rn.score:.6f}")
    print(f"wall: {wall:.3f}s")
    return 0


def _cmd_m2_eval(args: argparse.Namespace) -> int:
    """Run the E1 labeled evaluation."""
    from patchwork.m2_retrieval import RetrievalError, e1_result_to_dict, run_e1

    graph = _load_graph(args.graph)
    e1_dir: Path = args.e1
    if not e1_dir.is_dir():
        print(f"error: E1 directory not found: {e1_dir}", flush=True)
        return 2

    t0 = time.perf_counter()
    try:
        result = run_e1(graph, e1_dir)
    except (FileNotFoundError, ValueError, KeyError, RetrievalError, GraphError) as exc:
        print(f"error: E1 evaluation failed: {exc}", file=sys.stderr, flush=True)
        return 2
    wall = time.perf_counter() - t0

    payload = e1_result_to_dict(result)
    payload["total_wall_s"] = round(wall, 6)
    payload["generated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    if args.out is not None:
        _write_json(args.out, payload)

    # Print metrics JSON to stdout.
    print(json.dumps(payload, sort_keys=True, indent=2))
    return 0


def _single_line(text: object) -> str:
    return " ".join(str(text).splitlines()).strip()


def _node_matches_file(span_path: str, file_path: Path, resolved_posix: str) -> bool:
    rel = span_path.lstrip("./")
    file_posix = file_path.as_posix().lstrip("./")
    return rel == file_posix or resolved_posix.endswith(f"/{rel}")


def _cmd_m3_mutate(args: argparse.Namespace) -> int:
    """Apply a single compile-gated M3 edit to a ranked or selected target node."""
    from patchwork.m2_retrieval import RetrievalError, map_seeds, prepare_retrieval_graph, rank
    from patchwork.m3_editing import EditInstruction, TransformError, mutate

    file_path: Path = args.file
    if not file_path.is_file():
        print(f"error: source file not found: {file_path}", file=sys.stderr, flush=True)
        return 2

    issue_path: Path = args.issue_file
    if not issue_path.is_file():
        print(f"error: issue file not found: {issue_path}", file=sys.stderr, flush=True)
        return 2

    graph_path: Path = args.graph
    if not graph_path.is_file():
        print(f"error: graph file not found: {graph_path}", file=sys.stderr, flush=True)
        return 2

    graph = _load_graph(graph_path)
    resolved_posix = file_path.resolve().as_posix()

    if args.node_id is not None:
        if not graph.has_node(args.node_id):
            print(
                f"error: node not found in graph: {args.node_id}",
                file=sys.stderr,
                flush=True,
            )
            return 2
        target_node = graph.node(args.node_id)
        if not _node_matches_file(target_node.span.path, file_path, resolved_posix):
            print(
                f"error: node {args.node_id} does not belong to {file_path}",
                file=sys.stderr,
                flush=True,
            )
            return 2
    else:
        try:
            issue_text = issue_path.read_text(encoding="utf-8")
            filtered = prepare_retrieval_graph(graph)
            seed_result = map_seeds(filtered, issue_text)
            ranked = rank(filtered, seed_result, top_k=args.top_k)
        except (RetrievalError, GraphError, OSError, UnicodeDecodeError) as exc:
            print(f"error: ranking failed: {_single_line(exc)}", file=sys.stderr, flush=True)
            return 2

        matching = [
            rn
            for rn in ranked
            if _node_matches_file(graph.node(rn.node_id).span.path, file_path, resolved_posix)
        ]
        if not matching:
            print(
                f"error: no ranked node in {file_path} within top-{args.top_k}",
                file=sys.stderr,
                flush=True,
            )
            return 2
        target_node = graph.node(matching[0].node_id)

    instruction = EditInstruction(
        op=args.op,
        source=args.source,
        position=args.position,
        old_name=args.old_name,
        new_name=args.new_name,
        index=args.index,
    )
    try:
        result = mutate(file_path, target_node.span, instruction, write=args.write)
    except (TransformError, OSError, UnicodeDecodeError) as exc:
        print(f"error: mutation failed: {_single_line(exc)}", file=sys.stderr, flush=True)
        return 2

    if result.gate_verdict.rejected:
        reason = _single_line(result.gate_verdict.reason or "compile gate rejected candidate")
        print(f"error: compile gate rejected edit: {reason}", file=sys.stderr, flush=True)
        return 2

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(result.source.encode("utf-8"))

    ps = result.post_span
    post_span_str = (
        f"{ps.path}:{ps.start_line}:{ps.start_col}-{ps.end_line}:{ps.end_col}"
        if ps is not None
        else "none"
    )
    print(f"target: {target_node.id}")
    print("gate: accepted")
    print(f"changed: {str(result.changed).lower()}")
    print(f"post_span: {post_span_str}")
    if args.write:
        print(f"wrote: {file_path}")
    if args.out is not None:
        print(f"out: {args.out}")
    if result.diff:
        print(result.diff, end="" if result.diff.endswith("\n") else "\n")
    return 0


def _cmd_m3_edit(args: argparse.Namespace) -> int:
    """Execute one structure-backed ``str_replace_editor`` command."""
    from patchwork.m3_editing import execute_editor_command

    def _read_opt(inline: str | None, file_arg: Path | None) -> str | None:
        if file_arg is not None:
            return file_arg.read_text(encoding="utf-8")
        return inline

    try:
        old_str = _read_opt(args.old_str, args.old_file)
        new_str = _read_opt(args.new_str, args.new_file)
        file_text = _read_opt(args.file_text, args.file_text_file)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: failed to read input file: {_single_line(exc)}", file=sys.stderr, flush=True)
        return 2

    res = execute_editor_command(
        args.root,
        args.command,
        args.path,
        mode=args.mode,
        view_range=args.view_range,
        file_text=file_text,
        old_str=old_str,
        new_str=new_str,
        insert_line=args.insert_line,
        write=not args.no_write,
    )
    if not res.ok:
        print(res.output, file=sys.stderr, flush=True)
        return 2
    print(res.output)
    return 0


def _cmd_visualize(args: argparse.Namespace) -> int:
    """Export interactive self-contained visualizer HTML."""
    from patchwork.m2_retrieval import RetrievalError
    from patchwork.visualize import export_visualization

    target: Path = args.target
    if not target.exists():
        print(f"error: target not found: {target}", flush=True)
        return 2

    out_path: Path = args.out
    issue_path: Path | None = args.issue
    if issue_path and not issue_path.is_file():
        print(f"error: issue file not found: {issue_path}", flush=True)
        return 2

    t0 = time.perf_counter()
    try:
        out = export_visualization(
            target=target,
            out_file=out_path,
            issue_file=issue_path,
            top_k=args.top_k,
            max_tokens=args.max_tokens,
        )
    except (RetrievalError, GraphError, ValueError) as exc:
        print(f"error: visualization failed: {exc}", file=sys.stderr, flush=True)
        return 2
    wall = time.perf_counter() - t0
    uri = out.resolve().as_uri()
    print(f"visualizer: wrote {out} ({out.stat().st_size:,} bytes) in {wall:.3f}s", flush=True)
    print(f"visualizer: open -> {uri}", flush=True)

    if getattr(args, "open", False):
        try:
            import webbrowser

            webbrowser.open(uri)
        except Exception:
            pass
    return 0


def app(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.module == "m1":
        if args.m1_command == "build":
            return _cmd_m1_build(args)
        print(f"error: m1 {args.m1_command}: not implemented", file=sys.stderr, flush=True)
        return 2
    if args.module == "m2":
        if args.m2_command == "rank":
            return _cmd_m2_rank(args)
        if args.m2_command == "eval":
            return _cmd_m2_eval(args)
        print(f"error: m2 {args.m2_command}: not implemented", file=sys.stderr, flush=True)
        return 2
    if args.module == "m3":
        if args.m3_command == "mutate":
            return _cmd_m3_mutate(args)
        if args.m3_command == "edit":
            return _cmd_m3_edit(args)
        print(f"error: m3 {args.m3_command}: not implemented", file=sys.stderr, flush=True)
        return 2
    if args.module == "visualize":
        return _cmd_visualize(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(app())
