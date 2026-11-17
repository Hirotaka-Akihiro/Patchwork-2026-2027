"""Patchwork M1+M3 host-container file-RPC bridge.

Re-exports core primitives from ``benchmarks.bridge`` and provides the standalone CLI runner.
"""

from __future__ import annotations

import argparse
import signal
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from benchmarks.bridge.ast_mutations import (
    _apply_empty_module_insert,
    _error_payload,
    _is_docstring_stmt,
    _is_future_import_stmt,
    _is_import_stmt,
    _normalize_snippet_text,
    _select_module_insert_target,
    _should_upgrade_replace_body,
    _span_from_code_range,
    _strip_leading_decorations,
    apply_m3_invisible_edit,
    apply_m3_mutation,
)
from benchmarks.bridge.container_cli import CONTAINER_CLI_SCRIPT, write_container_cli
from benchmarks.bridge.nodes import (
    _CONTAINER_PREFIXES,
    _stage_and_build_graph,
    list_file_nodes,
    normalize_rel_path,
)
from benchmarks.bridge.worker import PatchworkM3Worker, _atomic_write_json

# Backwards-compatibility alias
_normalize_rel_path = normalize_rel_path

__all__ = [
    "CONTAINER_CLI_SCRIPT",
    "PatchworkM3Worker",
    "_CONTAINER_PREFIXES",
    "_apply_empty_module_insert",
    "_atomic_write_json",
    "_error_payload",
    "_is_docstring_stmt",
    "_is_future_import_stmt",
    "_is_import_stmt",
    "_normalize_rel_path",
    "_normalize_snippet_text",
    "_select_module_insert_target",
    "_should_upgrade_replace_body",
    "_span_from_code_range",
    "_stage_and_build_graph",
    "_strip_leading_decorations",
    "apply_m3_invisible_edit",
    "apply_m3_mutation",
    "build_parser",
    "list_file_nodes",
    "main",
    "normalize_rel_path",
    "write_container_cli",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Run the host M1+M3 file-RPC worker")
    serve.add_argument("--bridge-dir", type=Path, required=True)
    serve.add_argument("--poll-interval", type=float, default=0.005)

    wcli = sub.add_parser("write-cli", help="Write the zero-dependency container patchwork CLI")
    wcli.add_argument("--out", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "write-cli":
        write_container_cli(args.out)
        return 0
    if args.command == "serve":
        worker = PatchworkM3Worker(args.bridge_dir, poll_interval_s=args.poll_interval)

        def _handle_sig(_signum: int, _frame: Any) -> None:
            worker.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, _handle_sig)
            except (ValueError, OSError):
                pass

        worker.serve_forever()
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
