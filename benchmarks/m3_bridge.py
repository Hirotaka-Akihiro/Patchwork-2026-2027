"""Host-side Patchwork M1+M3 file-RPC bridge and zero-dependency container CLI.

Inside SWE-bench Pro V2 Docker containers (Python 3.11.13, ``--network none``),
third-party Patchwork dependencies (``tree-sitter``, ``libcst``) are never
installed into the instance environment. Instead, a host worker running inside
the repository ``.venv`` watches a bind-mounted directory (``-v <dir>:/pw``),
executes M1 graph extraction and M3 compile-gated LibCST mutations, and replies
atomically to a stdlib-only ``/usr/local/bin/patchwork`` CLI inside the
container.
"""

from __future__ import annotations

import argparse
import ast
import base64
import difflib
import json
import os
import re
import signal
import tempfile
import textwrap
import threading
import time
import uuid
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

import libcst as cst
from libcst.metadata import CodeRange, MetadataWrapper, PositionProvider

from patchwork.m1_graph import Node, NodeKind, Span, build_graph, col_to_byte
from patchwork.m3_editing import (
    EditInstruction,
    InsertPosition,
    TargetNotFoundError,
    TransformError,
    compile_gate,
    mutate,
)

__all__ = [
    "CONTAINER_CLI_SCRIPT",
    "PatchworkM3Worker",
    "apply_m3_mutation",
    "build_parser",
    "list_file_nodes",
    "main",
    "write_container_cli",
]

_CONTAINER_PREFIXES: tuple[str, ...] = ("/app/", "/testbed/")

CONTAINER_CLI_SCRIPT = r'''#!/usr/bin/env python3
"""Zero-dependency Patchwork M1+M3 container CLI relaying over /pw RPC."""

from __future__ import annotations

import argparse
import base64
import json
import os
import stat
import sys
import time
import uuid
from pathlib import Path
from typing import Any

_POLL_INTERVAL_S = 0.005
_DEFAULT_TIMEOUT_S = 60.0
_SOURCE_REQUIRED_OPS = ("replace_node", "replace_body", "insert_statement")


def _bridge_dir() -> Path:
    return Path(os.environ.get("PATCHWORK_BRIDGE_DIR", "/pw"))


def _repo_root() -> Path:
    return Path(os.environ.get("PATCHWORK_REPO_ROOT", "/app"))


def _rpc_timeout() -> float:
    raw = os.environ.get("PATCHWORK_RPC_TIMEOUT", "")
    if raw.strip():
        try:
            val = float(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return _DEFAULT_TIMEOUT_S


def _resolve_repo_rel(raw_file: str, repo_root: Path) -> tuple[Path, str]:
    file_path = Path(raw_file)
    if not file_path.is_absolute():
        file_path = Path(os.path.abspath(str(Path.cwd() / file_path)))
    else:
        file_path = Path(os.path.abspath(str(file_path)))

    root_abs = Path(os.path.abspath(str(repo_root)))
    rel = os.path.relpath(str(file_path), str(root_abs))
    if rel.startswith("..") or os.path.isabs(rel):
        try:
            rel_resolved = file_path.resolve().relative_to(repo_root.resolve())
            rel = rel_resolved.as_posix()
        except ValueError as exc:
            raise ValueError(
                f"target path {raw_file!r} is outside repo root {str(repo_root)!r}"
            ) from exc
    rel_posix = rel.replace(os.sep, "/").lstrip("./")
    if not rel_posix or rel_posix == "." or rel_posix.startswith(".."):
        raise ValueError(f"invalid repo-relative target path: {raw_file!r}")
    return file_path, rel_posix


def _send_rpc(bridge: Path, payload: dict[str, Any]) -> dict[str, Any]:
    if not bridge.is_dir():
        raise RuntimeError(f"patchwork bridge directory not found: {bridge}")
    req_id = uuid.uuid4().hex
    payload = dict(payload)
    payload["id"] = req_id

    req_tmp = bridge / f"req_{req_id}.json.tmp"
    req_path = bridge / f"req_{req_id}.json"
    resp_path = bridge / f"resp_{req_id}.json"

    req_tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(req_tmp, req_path)

    deadline = time.monotonic() + _rpc_timeout()
    while time.monotonic() < deadline:
        if resp_path.is_file():
            raw = resp_path.read_text(encoding="utf-8")
            try:
                resp_path.unlink()
            except OSError:
                pass
            return dict(json.loads(raw))
        time.sleep(_POLL_INTERVAL_S)

    try:
        req_path.unlink()
    except OSError:
        pass
    raise TimeoutError(f"patchwork RPC timed out after {_rpc_timeout():.1f}s")


def _atomic_write_bytes(target_path: Path, data: bytes) -> None:
    mode = stat.S_IMODE(target_path.stat().st_mode)
    tmp_path = target_path.with_name(f".{target_path.name}.pw.{uuid.uuid4().hex[:8]}.tmp")
    tmp_path.write_bytes(data)
    os.chmod(tmp_path, mode)
    os.replace(tmp_path, target_path)


def _cmd_m1_nodes(args: argparse.Namespace) -> int:
    try:
        file_path, rel_path = _resolve_repo_rel(args.file, _repo_root())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not file_path.is_file():
        print(f"error: file not found: {args.file}", file=sys.stderr)
        return 2

    src_b64 = base64.b64encode(file_path.read_bytes()).decode("ascii")
    try:
        resp = _send_rpc(
            _bridge_dir(),
            {
                "action": "m1_nodes",
                "rel_path": rel_path,
                "source_b64": src_b64,
            },
        )
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not resp.get("ok"):
        print(f"error: {resp.get('error') or 'm1 nodes failed'}", file=sys.stderr)
        return int(resp.get("exit_code") or 2)

    imports = resp.get("imports") or []
    nodes = resp.get("nodes") or []
    print(f"M1 file: {resp.get('rel_path', rel_path)}")
    print(f"Imports ({len(imports)}):")
    if not imports:
        print("  (none)")
    else:
        for imp in imports:
            line = imp.get("line")
            end_line = imp.get("end_line")
            span_lbl = f"L{line}" if line == end_line else f"L{line}-{end_line}"
            snippet = str(imp.get("snippet") or "").splitlines()
            first = snippet[0] if snippet else ""
            suffix = " ..." if len(snippet) > 1 else ""
            print(f"  {span_lbl}: {first}{suffix}")
    print(f"Nodes ({len(nodes)}):")
    if not nodes:
        print("  (none)")
    else:
        for node in nodes:
            nid = node.get("node_id")
            kind = node.get("kind")
            sline = node.get("start_line")
            eline = node.get("end_line")
            print(f"  {nid}  {kind}  L{sline}-{eline}")
    return int(resp.get("exit_code") or 0)


def _resolve_source_arg(raw_source: str | None, op: str) -> str | None:
    if raw_source == "-":
        return sys.stdin.read()
    if raw_source is not None:
        return raw_source
    if not sys.stdin.isatty():
        stdin_text = sys.stdin.read()
        if stdin_text != "" or op in _SOURCE_REQUIRED_OPS:
            return stdin_text
    return None


def _cmd_m3_mutate(args: argparse.Namespace) -> int:
    target = str(args.target)
    if "#" in target:
        raw_file, sym = target.split("#", 1)
    else:
        raw_file, sym = target, None

    try:
        file_path, rel_path = _resolve_repo_rel(raw_file, _repo_root())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not file_path.is_file():
        print(f"error: file not found: {raw_file}", file=sys.stderr)
        return 2

    normalized_target = f"{rel_path}#{sym}" if sym is not None else rel_path
    source_val = _resolve_source_arg(args.source, str(args.op))
    src_b64 = base64.b64encode(file_path.read_bytes()).decode("ascii")

    try:
        resp = _send_rpc(
            _bridge_dir(),
            {
                "action": "m3_mutate",
                "rel_path": rel_path,
                "source_b64": src_b64,
                "target": normalized_target,
                "op": args.op,
                "source": source_val,
                "position": args.position,
                "old_name": args.old_name,
                "new_name": args.new_name,
                "index": args.index,
            },
        )
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    applied = bool(resp.get("applied"))
    changed = bool(resp.get("changed"))
    gate_rejected = bool(resp.get("gate_rejected"))
    mod_b64 = resp.get("modified_b64")

    if applied and changed and not gate_rejected and isinstance(mod_b64, str):
        try:
            _atomic_write_bytes(file_path, base64.b64decode(mod_b64))
        except OSError as exc:
            print(f"error: failed writing mutated file {file_path}: {exc}", file=sys.stderr)
            return 2

    resolved = resp.get("resolved_target") or normalized_target
    eff_op = resp.get("op") or args.op
    if resp.get("ok"):
        parts = [
            "M3_APPLIED",
            f"target={resolved}",
            f"op={eff_op}",
            f"changed={str(changed).lower()}",
        ]
        norm_from = resp.get("normalized_from")
        if norm_from:
            parts.append(f"normalized_from={norm_from}")
        post_span = resp.get("post_span")
        if isinstance(post_span, dict):
            s_l = post_span.get("start_line")
            s_c = post_span.get("start_col")
            e_l = post_span.get("end_line")
            e_c = post_span.get("end_col")
            parts.append(f"post_span={rel_path}:{s_l}:{s_c}-{e_l}:{e_c}")
        # Compact status line only: the full unified diff is intentionally NOT
        # printed to stdout because mini-swe-agent re-sends every observation on
        # each subsequent turn, and the diff dominated the A7 prompt bloat.
        # The agent can inspect the file with standard file viewing if needed.
        print(" ".join(parts))
        return int(resp.get("exit_code") or 0)

    if gate_rejected:
        reason = resp.get("gate_reason") or resp.get("error") or "compile gate rejected edit"
        print(
            f"M3_GATE_REJECTED target={resolved} op={eff_op} reason={reason}",
            file=sys.stderr,
        )
        return int(resp.get("exit_code") or 2)

    err = resp.get("error") or "mutation failed"
    print(f"M3_ERROR target={resolved} op={eff_op} error={err}", file=sys.stderr)
    return int(resp.get("exit_code") or 2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="patchwork",
        description="Patchwork M1+M3 AST inspection and compile-gated editing CLI",
    )
    sub = parser.add_subparsers(dest="module", required=True)

    m1 = sub.add_parser("m1", help="Module 1 AST node inspection")
    m1_sub = m1.add_subparsers(dest="m1_cmd", required=True)
    m1_nodes = m1_sub.add_parser("nodes", help="List imports and class/function node IDs")
    m1_nodes.add_argument("file", help="Python file path")

    m3 = sub.add_parser("m3", help="Module 3 LibCST node editing")
    m3_sub = m3.add_subparsers(dest="m3_cmd", required=True)
    m3_mut = m3_sub.add_parser("mutate", help="Apply an AST-scoped compile-gated mutation")
    m3_mut.add_argument("target", help="Target <file> or <file>#<QualName>")
    m3_mut.add_argument("--op", required=True, help="M3 op name")
    m3_mut.add_argument("--source", default=None, help="Replacement or inserted source ('-'=stdin)")
    m3_mut.add_argument("--position", default=None, help="Insert position or signature part")
    m3_mut.add_argument("--old-name", dest="old_name", default=None, help="Old name")
    m3_mut.add_argument("--new-name", dest="new_name", default=None, help="New name / params")
    m3_mut.add_argument("--index", type=int, default=None, help="Statement index")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.module == "m1" and args.m1_cmd == "nodes":
        return _cmd_m1_nodes(args)
    if args.module == "m3" and args.m3_cmd == "mutate":
        return _cmd_m3_mutate(args)
    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
'''


def write_container_cli(path: Path) -> Path:
    """Write the zero-dependency container CLI script with LF newlines and ``0o755`` mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(CONTAINER_CLI_SCRIPT.encode("utf-8"))
    os.chmod(path, 0o755)
    return path


def _normalize_rel_path(raw_path: str) -> str:
    """Normalize a file or container path to a clean repo-relative POSIX path."""
    s = raw_path.replace("\\", "/").strip()
    for prefix in _CONTAINER_PREFIXES:
        if s.startswith(prefix):
            s = s[len(prefix) :]
            break
    while s.startswith("./"):
        s = s[2:]
    s = s.lstrip("/")
    while s.startswith("./"):
        s = s[2:]
    if not s or s.endswith("/"):
        raise ValueError(f"invalid repo-relative path: {raw_path!r}")
    parts = [part for part in PurePosixPath(s).parts if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise ValueError(f"invalid repo-relative path: {raw_path!r}")
    return "/".join(parts)


def _stage_and_build_graph(norm_rel: str, clean_text: str) -> list[Node]:
    with tempfile.TemporaryDirectory(prefix="pw-m3bridge-") as td:
        stage = Path(td)
        dest = stage / norm_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(clean_text.encode("utf-8"))
        graph = build_graph(stage)
        return graph.nodes()


def list_file_nodes(rel_path: str, source_text: str) -> dict[str, Any]:
    """Return top-level imports and M1 class/function nodes for ``source_text``."""
    try:
        norm_rel = _normalize_rel_path(rel_path)
    except ValueError as exc:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": rel_path,
            "imports": [],
            "nodes": [],
            "error": str(exc),
        }

    clean_text = source_text.removeprefix("\ufeff")
    try:
        tree = ast.parse(clean_text, filename=norm_rel)
    except (SyntaxError, ValueError) as exc:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": norm_rel,
            "imports": [],
            "nodes": [],
            "error": f"syntax error parsing {norm_rel}: {exc}",
        }

    lines = clean_text.splitlines()
    imports: list[dict[str, Any]] = []
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            end_line = stmt.end_lineno if stmt.end_lineno is not None else stmt.lineno
            snippet = "\n".join(lines[stmt.lineno - 1 : end_line])
            imports.append(
                {
                    "line": stmt.lineno,
                    "end_line": end_line,
                    "snippet": snippet,
                }
            )

    graph_nodes = _stage_and_build_graph(norm_rel, clean_text)
    symbol_nodes = [
        n
        for n in graph_nodes
        if n.span.path == norm_rel and n.kind in (NodeKind.CLASS, NodeKind.FUNCTION)
    ]
    symbol_nodes.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))

    return {
        "ok": True,
        "exit_code": 0,
        "rel_path": norm_rel,
        "imports": imports,
        "nodes": [
            {
                "node_id": n.id,
                "kind": n.kind.value,
                "start_line": n.span.start_line,
                "end_line": n.span.end_line,
            }
            for n in symbol_nodes
        ],
    }


def _is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    return (
        isinstance(stmt, cst.SimpleStatementLine)
        and len(stmt.body) == 1
        and isinstance(stmt.body[0], cst.Expr)
        and isinstance(stmt.body[0].value, (cst.SimpleString, cst.ConcatenatedString))
    )


def _is_future_import_stmt(stmt: cst.BaseStatement) -> bool:
    return isinstance(stmt, cst.SimpleStatementLine) and any(
        isinstance(small, cst.ImportFrom)
        and len(small.relative) == 0
        and isinstance(small.module, cst.Name)
        and small.module.value == "__future__"
        for small in stmt.body
    )


def _is_import_stmt(stmt: cst.BaseStatement) -> bool:
    return isinstance(stmt, cst.SimpleStatementLine) and any(
        isinstance(small, (cst.Import, cst.ImportFrom)) for small in stmt.body
    )


def _span_from_code_range(rel_path: str, rng: CodeRange) -> Span:
    return Span(
        path=rel_path,
        start_byte=0,
        end_byte=0,
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


def _normalize_snippet_text(source: str, newline: str) -> str:
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and lines[0].strip() == "":
        lines.pop(0)
    while lines and lines[-1].strip() == "":
        lines.pop()
    if not lines:
        return ""
    dedented = textwrap.dedent("\n".join(lines))
    if newline != "\n":
        dedented = dedented.replace("\n", newline)
    return dedented + newline


def _error_payload(
    *,
    rel_path: str,
    target: str,
    resolved_target: str | None,
    op: str,
    op_requested: str,
    error: str,
    error_kind: str = "transform_error",
    normalized_from: str | None = None,
) -> dict[str, Any]:
    return {
        "ok": False,
        "exit_code": 2,
        "rel_path": rel_path,
        "target": target,
        "resolved_target": resolved_target,
        "op": op,
        "op_requested": op_requested,
        "normalized_from": normalized_from,
        "applied": False,
        "changed": False,
        "gate_rejected": False,
        "gate_reason": None,
        "error": error,
        "error_kind": error_kind,
        "post_span": None,
        "modified_source": None,
        "diff": "",
    }


def _strip_leading_decorations(dedented: str) -> str:
    """Strip leading blank lines, comments, and ``@decorator`` blocks from a snippet."""
    lines = dedented.splitlines()
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped == "" or stripped.startswith("#"):
            idx += 1
            continue
        if stripped.startswith("@"):
            depth = 0
            while idx < len(lines):
                cur = lines[idx]
                for ch in cur:
                    if ch == "#":
                        break
                    if ch in "([{":
                        depth += 1
                    elif ch in ")]}" and depth > 0:
                        depth -= 1
                idx += 1
                if depth == 0:
                    break
            continue
        break
    return "\n".join(lines[idx:])


def _should_upgrade_replace_body(
    kind: NodeKind,
    bare_name: str,
    source: str | None,
) -> bool:
    """Return True if ``replace_body`` source repeats the target def/class signature."""
    if source is None or kind not in (NodeKind.FUNCTION, NodeKind.CLASS):
        return False
    dedented = textwrap.dedent(source).strip()
    if not dedented:
        return False
    try:
        parsed = ast.parse(dedented)
    except SyntaxError:
        parsed = None
    if parsed is not None and len(parsed.body) == 1:
        stmt = parsed.body[0]
        if kind == NodeKind.FUNCTION and isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return stmt.name == bare_name
        if kind == NodeKind.CLASS and isinstance(stmt, ast.ClassDef):
            return stmt.name == bare_name
        return False

    remainder = _strip_leading_decorations(dedented).lstrip()
    escaped = re.escape(bare_name)
    if kind == NodeKind.FUNCTION:
        return bool(re.match(rf"^(?:async\s+)?def\s+{escaped}\s*(?:\(|\[)", remainder))
    return bool(re.match(rf"^class\s+{escaped}(?:\s*[\(:]|\[|\s*$)", remainder))


def _apply_empty_module_insert(
    *,
    norm_rel: str,
    source_text: str,
    target: str,
    op: str,
    source: str,
) -> dict[str, Any]:
    has_bom = source_text.startswith("\ufeff")
    body_text = source_text[1:] if has_bom else source_text
    default_newline = "\r\n" if "\r\n" in body_text else "\n"
    normalized = _normalize_snippet_text(source, default_newline)
    if normalized == "":
        return _error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=norm_rel,
            op=op,
            op_requested=op,
            error="insert_statement requires non-empty `source`",
        )

    if body_text.strip() == "":
        candidate_body = normalized
    else:
        sep = "" if body_text.endswith(("\n", "\r")) else default_newline
        candidate_body = body_text + sep + normalized

    verdict = compile_gate(candidate_body, filename=norm_rel)
    if verdict.rejected:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": norm_rel,
            "target": target,
            "resolved_target": norm_rel,
            "op": op,
            "op_requested": op,
            "normalized_from": None,
            "applied": False,
            "changed": False,
            "gate_rejected": True,
            "gate_reason": verdict.reason,
            "error": verdict.reason,
            "post_span": None,
            "modified_source": None,
            "diff": "",
        }

    post_span_dict: dict[str, Any] | None = None
    try:
        wrapper = MetadataWrapper(cst.parse_module(candidate_body), unsafe_skip_copy=True)
        pos_map = wrapper.resolve(PositionProvider)
        if len(wrapper.module.body) == 1:
            rng = pos_map.get(wrapper.module.body[0])
            if rng is not None:
                post_span = Span(
                    path=norm_rel,
                    start_byte=col_to_byte(candidate_body, rng.start.line, rng.start.column),
                    end_byte=col_to_byte(candidate_body, rng.end.line, rng.end.column),
                    start_line=rng.start.line,
                    start_col=rng.start.column,
                    end_line=rng.end.line,
                    end_col=rng.end.column,
                )
                post_span_dict = post_span.to_dict()
    except (cst.ParserSyntaxError, ValueError):
        post_span_dict = None

    candidate_text = f"\ufeff{candidate_body}" if has_bom else candidate_body
    changed = candidate_body != body_text
    diff = (
        "".join(
            difflib.unified_diff(
                body_text.splitlines(keepends=True),
                candidate_body.splitlines(keepends=True),
                fromfile=f"a/{norm_rel}",
                tofile=f"b/{norm_rel}",
            )
        )
        if changed
        else ""
    )
    return {
        "ok": True,
        "exit_code": 0,
        "rel_path": norm_rel,
        "target": target,
        "resolved_target": norm_rel,
        "op": op,
        "op_requested": op,
        "normalized_from": None,
        "applied": True,
        "changed": changed,
        "gate_rejected": False,
        "gate_reason": None,
        "error": None,
        "post_span": post_span_dict,
        "modified_source": candidate_text if changed else None,
        "diff": diff,
    }


def _select_module_insert_target(
    tree: cst.Module,
    pos_map: Any,
    rel_path: str,
    position: str,
) -> tuple[Span, InsertPosition]:
    """Select the anchor ``Span`` and ``InsertPosition`` for a non-empty module."""
    if position in ("body_end", "after"):
        last_stmt = tree.body[-1]
        rng = pos_map[last_stmt]
        return _span_from_code_range(rel_path, rng), InsertPosition.AFTER

    idx = 0
    if _is_docstring_stmt(tree.body[0]):
        idx = 1
    while idx < len(tree.body) and _is_future_import_stmt(tree.body[idx]):
        idx += 1

    last_import: cst.BaseStatement | None = None
    for stmt in tree.body[idx:]:
        if isinstance(stmt, (cst.FunctionDef, cst.ClassDef)):
            break
        if _is_import_stmt(stmt):
            last_import = stmt

    if last_import is not None:
        return _span_from_code_range(rel_path, pos_map[last_import]), InsertPosition.AFTER

    if idx > 0 and _is_future_import_stmt(tree.body[idx - 1]):
        return _span_from_code_range(rel_path, pos_map[tree.body[idx - 1]]), InsertPosition.AFTER

    if idx < len(tree.body):
        return _span_from_code_range(rel_path, pos_map[tree.body[idx]]), InsertPosition.BEFORE

    return _span_from_code_range(rel_path, pos_map[tree.body[0]]), InsertPosition.AFTER


def apply_m3_mutation(
    rel_path: str,
    source_text: str,
    *,
    target: str,
    op: str,
    source: str | None = None,
    position: str | None = None,
    old_name: str | None = None,
    new_name: str | None = None,
    index: int | None = None,
) -> dict[str, Any]:
    """Apply a single compile-gated M3 mutation to ``source_text`` without touching disk."""
    try:
        norm_rel = _normalize_rel_path(rel_path)
    except ValueError as exc:
        return _error_payload(
            rel_path=rel_path,
            target=target,
            resolved_target=None,
            op=op,
            op_requested=op,
            error=str(exc),
        )

    if index is not None and (isinstance(index, bool) or not isinstance(index, int)):
        return _error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=None,
            op=op,
            op_requested=op,
            error=f"index must be an int or None, got {index!r}",
        )

    body_text = source_text.removeprefix("\ufeff")
    effective_op = op
    normalized_from: str | None = None
    resolved_id: str

    if "#" not in target:
        if op != "insert_statement":
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=(
                    f"module-level target {target!r} only supports op='insert_statement'; "
                    "specify '<file>#<Symbol>' for symbol-level edits"
                ),
            )
        try:
            target_norm = _normalize_rel_path(target)
        except ValueError as exc:
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=str(exc),
                error_kind="target_not_found",
            )
        if target_norm != norm_rel:
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=f"target file {target!r} does not match {norm_rel!r}",
                error_kind="target_not_found",
            )
        if position not in ("body_start", "body_end", "before", "after"):
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error=(
                    "module-level insert_statement requires position in "
                    f"('body_start', 'body_end', 'before', 'after'), got {position!r}"
                ),
            )
        if source is None or source.strip() == "":
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error="insert_statement requires `source`",
            )

        try:
            wrapper = MetadataWrapper(cst.parse_module(body_text), unsafe_skip_copy=True)
        except cst.ParserSyntaxError as exc:
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error=f"source file {norm_rel} is not valid Python: {exc.message}",
            )

        if not wrapper.module.body:
            return _apply_empty_module_insert(
                norm_rel=norm_rel,
                source_text=source_text,
                target=target,
                op=op,
                source=source,
            )

        pos_map = wrapper.resolve(PositionProvider)
        target_span, mapped_pos = _select_module_insert_target(
            wrapper.module, pos_map, norm_rel, position
        )
        instruction = EditInstruction(
            op="insert_statement",
            source=source,
            position=mapped_pos,
        )
        resolved_id = norm_rel
    else:
        raw_tfile, sym = target.split("#", 1)
        if raw_tfile.strip():
            try:
                norm_tfile = _normalize_rel_path(raw_tfile)
            except ValueError as exc:
                return _error_payload(
                    rel_path=norm_rel,
                    target=target,
                    resolved_target=None,
                    op=op,
                    op_requested=op,
                    error=str(exc),
                    error_kind="target_not_found",
                )
        else:
            norm_tfile = norm_rel

        try:
            ast.parse(body_text, filename=norm_rel)
        except (SyntaxError, ValueError) as exc:
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=f"syntax error parsing {norm_rel}: {exc}",
            )

        graph_nodes = _stage_and_build_graph(norm_rel, body_text)
        by_id = {n.id: n for n in graph_nodes if n.span.path == norm_rel}
        target_node: Node | None = by_id.get(target)
        if target_node is None and norm_tfile == norm_rel:
            target_node = by_id.get(f"{norm_rel}#{sym}")

        if target_node is None:
            avail = [
                n.id
                for n in sorted(
                    (n for n in by_id.values() if n.kind in (NodeKind.CLASS, NodeKind.FUNCTION)),
                    key=lambda n: (n.span.start_line, n.span.end_line, n.id),
                )
            ]
            return _error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=(
                    f"target node not found: {target}. "
                    f"Available in {norm_rel}: {', '.join(avail[:20])}"
                ),
                error_kind="target_not_found",
            )

        resolved_id = target_node.id
        target_span = target_node.span
        bare_name = resolved_id.split("#", 1)[1].rsplit(".", 1)[-1]
        if op == "replace_body" and _should_upgrade_replace_body(
            target_node.kind, bare_name, source
        ):
            effective_op = "replace_node"
            normalized_from = "replace_body"

        instruction = EditInstruction(
            op=effective_op,
            source=source,
            position=position,
            old_name=old_name,
            new_name=new_name,
            index=index,
        )

    try:
        res = mutate(source_text, target_span, instruction, write=False)
    except TargetNotFoundError as exc:
        return _error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=resolved_id,
            op=effective_op,
            op_requested=op,
            error=str(exc),
            error_kind="target_not_found",
            normalized_from=normalized_from,
        )
    except (TransformError, OSError, UnicodeDecodeError) as exc:
        return _error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=resolved_id,
            op=effective_op,
            op_requested=op,
            error=str(exc),
            error_kind="transform_error",
            normalized_from=normalized_from,
        )

    return {
        "ok": res.applied,
        "exit_code": 0 if res.applied else 2,
        "rel_path": norm_rel,
        "target": target,
        "resolved_target": resolved_id,
        "op": effective_op,
        "op_requested": op,
        "normalized_from": normalized_from,
        "applied": res.applied,
        "changed": res.changed,
        "gate_rejected": res.gate_verdict.rejected,
        "gate_reason": res.gate_verdict.reason,
        "error": res.gate_verdict.reason if res.gate_verdict.rejected else None,
        "post_span": res.post_span.to_dict() if res.post_span is not None else None,
        "modified_source": res.source if (res.applied and res.changed) else None,
        "diff": res.diff,
    }


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp_path = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


class PatchworkM3Worker:
    """Host file-RPC loop servicing container M1/M3 calls and recording telemetry."""

    def __init__(
        self,
        bridge_dir: Path,
        *,
        poll_interval_s: float = 0.005,
        stop_event: threading.Event | None = None,
    ) -> None:
        self.bridge_dir = Path(bridge_dir)
        self.poll_interval_s = poll_interval_s
        self.stop_event = stop_event or threading.Event()
        self.m1_nodes_calls = 0
        self.m3_mutate_calls = 0
        self.m3_applied = 0
        self.m3_changed = 0
        self.m3_gate_rejections = 0
        self.m3_transform_errors = 0
        self.m3_target_not_found = 0
        self.events: list[dict[str, Any]] = []

    def stop(self) -> None:
        """Signal the worker loop to exit cleanly after draining pending requests."""
        self.stop_event.set()

    def telemetry_dict(self) -> dict[str, Any]:
        """Return exact invocation and gate counters without bloated source blobs."""
        return {
            "m1_nodes_calls": self.m1_nodes_calls,
            "m3_mutate_calls": self.m3_mutate_calls,
            "m3_applied": self.m3_applied,
            "m3_changed": self.m3_changed,
            "m3_gate_rejections": self.m3_gate_rejections,
            "m3_transform_errors": self.m3_transform_errors,
            "m3_target_not_found": self.m3_target_not_found,
            "events": list(self.events),
        }

    def _handle_request(self, req_path: Path) -> None:
        req_id = req_path.name.removeprefix("req_").removesuffix(".json")
        t0 = time.monotonic()
        try:
            payload = json.loads(req_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            resp = {"ok": False, "exit_code": 2, "error": f"malformed RPC request: {exc}"}
            _atomic_write_json(self.bridge_dir / f"resp_{req_id}.json", resp)
            req_path.unlink(missing_ok=True)
            return

        action = payload.get("action")
        if action == "m1_nodes":
            rel_path = str(payload.get("rel_path") or "")
            try:
                src_bytes = base64.b64decode(str(payload.get("source_b64") or ""))
                source_text = src_bytes.decode("utf-8")
            except (ValueError, UnicodeDecodeError) as exc:
                resp = {"ok": False, "exit_code": 2, "error": f"invalid source encoding: {exc}"}
            else:
                resp = list_file_nodes(rel_path, source_text)
            self.m1_nodes_calls += 1
            self.events.append(
                {
                    "action": "m1_nodes",
                    "rel_path": resp.get("rel_path", rel_path),
                    "ok": bool(resp.get("ok")),
                    "node_count": len(resp.get("nodes") or []),
                    "import_count": len(resp.get("imports") or []),
                    "error": resp.get("error"),
                    "wall_ms": round((time.monotonic() - t0) * 1000.0, 3),
                }
            )
        elif action == "m3_mutate":
            rel_path = str(payload.get("rel_path") or "")
            try:
                src_bytes = base64.b64decode(str(payload.get("source_b64") or ""))
                source_text = src_bytes.decode("utf-8")
            except (ValueError, UnicodeDecodeError) as exc:
                resp = {
                    "ok": False,
                    "exit_code": 2,
                    "applied": False,
                    "changed": False,
                    "gate_rejected": False,
                    "error": f"invalid source encoding: {exc}",
                    "error_kind": "transform_error",
                }
            else:
                resp = apply_m3_mutation(
                    rel_path,
                    source_text,
                    target=str(payload.get("target") or ""),
                    op=str(payload.get("op") or ""),
                    source=payload.get("source"),
                    position=payload.get("position"),
                    old_name=payload.get("old_name"),
                    new_name=payload.get("new_name"),
                    index=payload.get("index"),
                )

            self.m3_mutate_calls += 1
            if resp.get("applied"):
                self.m3_applied += 1
            if resp.get("changed"):
                self.m3_changed += 1
            if resp.get("gate_rejected"):
                self.m3_gate_rejections += 1
            elif not resp.get("ok"):
                if resp.get("error_kind") == "target_not_found":
                    self.m3_target_not_found += 1
                else:
                    self.m3_transform_errors += 1

            modified_source = resp.pop("modified_source", None)
            if isinstance(modified_source, str):
                resp["modified_b64"] = base64.b64encode(modified_source.encode("utf-8")).decode(
                    "ascii"
                )
            else:
                resp["modified_b64"] = None

            self.events.append(
                {
                    "action": "m3_mutate",
                    "rel_path": resp.get("rel_path", rel_path),
                    "target": resp.get("target"),
                    "resolved_target": resp.get("resolved_target"),
                    "op": resp.get("op"),
                    "op_requested": resp.get("op_requested"),
                    "normalized_from": resp.get("normalized_from"),
                    "ok": bool(resp.get("ok")),
                    "applied": bool(resp.get("applied")),
                    "changed": bool(resp.get("changed")),
                    "gate_rejected": bool(resp.get("gate_rejected")),
                    "error": resp.get("error"),
                    "wall_ms": round((time.monotonic() - t0) * 1000.0, 3),
                }
            )
        else:
            resp = {"ok": False, "exit_code": 2, "error": f"unknown action: {action!r}"}

        _atomic_write_json(self.bridge_dir / f"resp_{req_id}.json", resp)
        req_path.unlink(missing_ok=True)

    def serve_forever(self) -> dict[str, Any]:
        """Run the file-RPC poll loop until ``shutdown`` sentinel or ``stop_event``."""
        self.bridge_dir.mkdir(parents=True, exist_ok=True)
        shutdown_path = self.bridge_dir / "shutdown"
        _atomic_write_json(
            self.bridge_dir / "worker.ready",
            {"pid": os.getpid(), "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
        )
        try:
            while True:
                pending = sorted(self.bridge_dir.glob("req_*.json"))
                for req_path in pending:
                    self._handle_request(req_path)

                if shutdown_path.exists() or self.stop_event.is_set():
                    break
                if not pending:
                    time.sleep(self.poll_interval_s)
        finally:
            telemetry = self.telemetry_dict()
            _atomic_write_json(self.bridge_dir / "telemetry.json", telemetry)
        return telemetry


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
