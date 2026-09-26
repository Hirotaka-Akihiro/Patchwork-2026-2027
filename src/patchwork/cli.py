"""Command-line interface for Patchwork."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from patchwork import __version__
from patchwork.m1_graph import build_graph, build_report


def _add_m1(subparsers: argparse._SubParsersAction) -> None:
    m1 = subparsers.add_parser("m1", help="Module 1: code graph construction")
    m1_sub = m1.add_subparsers(dest="m1_command", required=True)

    build = m1_sub.add_parser("build", help="Build the code graph for a source tree")
    build.add_argument("root", type=Path, help="Source tree to ingest")
    build.add_argument("--out", type=Path, default=None, help="Write graph JSON here")
    build.add_argument("--report", type=Path, default=None, help="Write build report JSON here")

    m1_sub.add_parser("rank", help="Rank graph nodes (not implemented)")


def _add_m2(subparsers: argparse._SubParsersAction) -> None:
    m2 = subparsers.add_parser("m2", help="Module 2: retrieval (not implemented)")
    m2.add_subparsers(dest="m2_command", required=True).add_parser(
        "search", help="Search (not implemented)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="patchwork", description=__doc__)
    parser.add_argument("--version", action="version", version=f"patchwork {__version__}")
    subparsers = parser.add_subparsers(dest="module", required=True)
    _add_m1(subparsers)
    _add_m2(subparsers)
    return parser


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")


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


def app(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.module == "m1":
        if args.m1_command == "build":
            return _cmd_m1_build(args)
        print(f"m1 {args.m1_command}: not implemented")
    elif args.module == "m2":
        print(f"m2 {args.m2_command}: not implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(app())
