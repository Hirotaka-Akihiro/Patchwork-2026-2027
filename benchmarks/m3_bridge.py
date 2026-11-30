"""CLI entry point for the host-container RPC bridge (4-arm tool contract)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from benchmarks.bridge import (
    DEFAULT_POLL_INTERVAL_S,
    EditWorker,
    write_container_client,
)
from benchmarks.bridge.worker import CANONICAL_MODES, MODE_ALIASES

__all__ = ["EditWorker", "build_parser", "main", "write_container_client"]

_MODE_CHOICES = tuple(CANONICAL_MODES) + tuple(k for k in MODE_ALIASES if k not in CANONICAL_MODES)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="subcmd", required=True)

    serve_p = sub.add_parser("serve", help="Run the host polling RPC worker")
    serve_p.add_argument("--bridge-dir", type=Path, required=True)
    serve_p.add_argument(
        "--mode",
        choices=_MODE_CHOICES,
        default="codestruct",
        help=(
            "Arm: react [bash], context [bash, search_entity, traverse_graph], "
            "codestruct [bash, readCode, editCode], full [all]. Legacy aliases "
            "literal->react, structured/visible->codestruct are accepted."
        ),
    )
    serve_p.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Host-side repository root; required for context/full graph tools.",
    )
    serve_p.add_argument("--poll-interval", type=float, default=DEFAULT_POLL_INTERVAL_S)

    write_p = sub.add_parser("write-client", help="Write the container editor_client.py script")
    write_p.add_argument("--out", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.subcmd == "serve":
        worker = EditWorker(args.bridge_dir, mode=args.mode, repo_root=args.repo_root)
        worker.serve(poll_interval_s=args.poll_interval)
        return 0
    if args.subcmd == "write-client":
        write_container_client(args.out)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
