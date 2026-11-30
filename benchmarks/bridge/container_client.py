"""Stdlib-only container client forwarding the 4-arm tool contract over ``/pw``."""

from __future__ import annotations

import os
from pathlib import Path

#: Tools that operate on a container file (need path resolution + file staging).
_FILE_TOOLS = ("readCode", "editCode", "read_unit", "edit_unit", "str_replace_editor")
#: Tools with no ``path`` argument (forwarded as a bare RPC payload).
_GRAPH_TOOLS = ("search_entity", "traverse_graph")
_ALL_TOOLS = _FILE_TOOLS + _GRAPH_TOOLS

EDITOR_CLIENT_SCRIPT = '''#!/usr/bin/env python3
"""Container-side stdlib client forwarding bridge tool calls to the host worker."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import uuid
from pathlib import Path

_MAX_DIR_DEPTH = 2

_FILE_TOOLS = ("readCode", "editCode", "read_unit", "edit_unit", "str_replace_editor")
_GRAPH_TOOLS = ("search_entity", "traverse_graph")


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.pw.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _resolve_repo_path(repo_root: Path, raw_path: str) -> tuple[Path, str]:
    root_real = repo_root.resolve()
    cleaned = raw_path.strip()
    if not cleaned:
        raise ValueError("path must be non-empty")
    cand = Path(cleaned)
    resolved = cand.resolve() if cand.is_absolute() else (root_real / cand).resolve()
    rel = resolved.relative_to(root_real).as_posix()
    return resolved, (rel or ".")


def _collect_dir_entries(target: Path) -> list[str]:
    entries: list[str] = []
    base_parts = len(target.parts)
    for cur_root, dirnames, filenames in os.walk(target):
        cur = Path(cur_root)
        depth = len(cur.parts) - base_parts
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "__pycache__")
        if depth > _MAX_DIR_DEPTH:
            dirnames[:] = []
            continue
        rel_dir = cur.relative_to(target).as_posix()
        prefix = f"{rel_dir}/" if rel_dir != "." else ""
        if depth > 0:
            entries.append(prefix)
        if depth < _MAX_DIR_DEPTH:
            for fname in sorted(filenames):
                if not fname.startswith("."):
                    entries.append(f"{prefix}{fname}")
    return entries


def _rpc_call(bridge_dir: Path, payload: dict[str, object], timeout_s: float = 60.0) -> dict:
    req_dir = bridge_dir / "requests"
    resp_dir = bridge_dir / "responses"
    req_id = str(payload["id"])
    req_tmp = req_dir / f".{req_id}.tmp"
    req_file = req_dir / f"{req_id}.json"
    req_tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(req_tmp, req_file)

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        resp_file = resp_dir / f"{req_id}.json"
        if resp_file.is_file():
            raw = resp_file.read_text(encoding="utf-8")
            try:
                resp_file.unlink()
            except OSError:
                pass
            return json.loads(raw)
        time.sleep(0.01)
    raise TimeoutError(f"bridge timed out after {timeout_s:.1f}s")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload-b64", required=True, help="Base64-encoded JSON tool arguments")
    parser.add_argument(
        "--tool",
        default="str_replace_editor",
        choices=tuple(_FILE_TOOLS) + tuple(_GRAPH_TOOLS),
        help="Tool name being forwarded over the bridge",
    )
    args = parser.parse_args(argv)

    bridge_dir = Path(os.environ.get("PW_BRIDGE_DIR", "/pw"))
    repo_root = Path(os.environ.get("PW_REPO_ROOT") or os.getcwd())
    tool_args = json.loads(base64.b64decode(args.payload_b64.encode("ascii")).decode("utf-8"))
    req_id = uuid.uuid4().hex

    if args.tool in _GRAPH_TOOLS:
        # Graph tools take no `path` argument: forward the payload directly.
        resp = _rpc_call(bridge_dir, {"id": req_id, "tool": args.tool, "args": tool_args})
    else:
        command = str(tool_args.get("command") or tool_args.get("operation") or "")
        raw_path = str(tool_args.get("path") or "")
        try:
            target, rel_path = _resolve_repo_path(repo_root, raw_path)
        except Exception as exc:
            print(f"error: invalid path {raw_path!r}: {exc}")
            return 1

        is_dir = target.is_dir()
        file_b64 = None
        dir_entries = None
        if is_dir:
            dir_entries = _collect_dir_entries(target)
        elif target.is_file():
            file_b64 = base64.b64encode(target.read_bytes()).decode("ascii")

        # The host worker validates ``path`` as a repo-relative path (it stages
        # the file under a temp dir and never touches the real filesystem).
        # Forward the already-validated, repo-relative ``rel_path`` everywhere
        # the worker can read ``path`` from, so in-root absolute paths
        # (e.g. ``/testbed/api/config.py`` when ``PW_REPO_ROOT=/testbed``)
        # behave identically to relative ones. Out-of-root and ``..`` escapes
        # were already rejected above by ``_resolve_repo_path``.
        sent_args = {**tool_args, "path": rel_path}

        req_payload = {
            "id": req_id,
            "tool": args.tool,
            "command": command,
            "operation": tool_args.get("operation"),
            "path": rel_path,
            "rel_path": rel_path,
            "is_dir": is_dir,
            "dir_entries": dir_entries,
            "file_b64": file_b64,
            # Forward every tool argument so the worker can dispatch on them.
            "args": sent_args,
            # Legacy flat keys (kept so old workers still work).
            "selector": tool_args.get("selector"),
            "start_line": tool_args.get("start_line"),
            "end_line": tool_args.get("end_line"),
            "code": tool_args.get("code"),
            "view_range": tool_args.get("view_range"),
            "line_range": tool_args.get("line_range"),
            "file_text": tool_args.get("file_text"),
            "old_str": tool_args.get("old_str"),
            "new_str": tool_args.get("new_str"),
            "new_source": tool_args.get("new_source"),
            "insert_line": tool_args.get("insert_line"),
        }

        resp = _rpc_call(bridge_dir, req_payload)
        if resp.get("applied") and resp.get("modified_b64") is not None:
            _atomic_write_bytes(target, base64.b64decode(resp["modified_b64"].encode("ascii")))

    output = str(resp.get("output") or "")
    if output:
        print(output)
    return 0 if resp.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
'''


def write_container_client(out_path: Path) -> Path:
    """Write ``editor_client.py`` with Unix LF line endings and ``0755`` permissions."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(EDITOR_CLIENT_SCRIPT.replace("\r\n", "\n").encode("utf-8"))
    try:
        os.chmod(out, 0o755)
    except OSError:
        pass
    return out
