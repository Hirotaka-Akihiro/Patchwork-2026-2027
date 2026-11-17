"""Zero-dependency container CLI script installed at ``/usr/local/bin/patchwork``."""

from __future__ import annotations

import os
from pathlib import Path

CONTAINER_CLI_SCRIPT = """\
#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import stat
import sys
import time
import uuid

_DEFAULT_TIMEOUT_S = 60.0
_POLL_INTERVAL_S = 0.005
_SOURCE_REQUIRED_OPS = ("replace_node", "replace_body", "insert_statement")


def _bridge_dir() -> Path:
    raw = os.environ.get("PATCHWORK_BRIDGE_DIR", "/pw")
    p = Path(raw)
    if not p.is_dir():
        raise RuntimeError(f"patchwork bridge dir not found: {p}")
    return p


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

    try:
        rel_resolved = file_path.resolve().relative_to(repo_root.resolve())
        resolved_posix = rel_resolved.as_posix()
    except ValueError as exc:
        raise ValueError(
            f"target path {raw_file!r} is outside repo root {str(repo_root)!r}"
        ) from exc

    root_abs = Path(os.path.abspath(str(repo_root)))
    rel = os.path.relpath(str(file_path), str(root_abs))
    if rel.startswith("..") or os.path.isabs(rel):
        rel_posix = resolved_posix
    else:
        rel_posix = rel.replace(os.sep, "/")
    while rel_posix.startswith("./"):
        rel_posix = rel_posix[2:]
    rel_posix = rel_posix.lstrip("/")
    if not rel_posix or rel_posix == "." or rel_posix.startswith(".."):
        raise ValueError(f"invalid repo-relative target path: {raw_file!r}")
    return file_path, rel_posix


def _send_rpc(bridge: Path, payload: dict) -> dict:
    if not bridge.is_dir():
        raise RuntimeError(f"patchwork bridge directory not found: {bridge}")
    req_id = uuid.uuid4().hex
    payload = dict(payload)
    payload["id"] = req_id

    req_tmp = bridge / f"req_{req_id}.json.tmp"
    req_path = bridge / f"req_{req_id}.json"
    resp_path = bridge / f"resp_{req_id}.json"

    req_tmp.write_text(json.dumps(payload), encoding="utf-8")
    try:
        os.chmod(req_tmp, 0o644)
    except OSError:
        pass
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
    resolved = target_path.resolve()
    mode = stat.S_IMODE(resolved.stat().st_mode)
    tmp_path = resolved.with_name(f".{resolved.name}.pw.{uuid.uuid4().hex[:8]}.tmp")
    try:
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        except BaseException:
            raise
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, resolved)
    finally:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass


def _resolve_source_arg(
    raw_source: str | None,
    op: str,
    *,
    allow_implicit_stdin: bool = True,
) -> str | None:
    if raw_source == "-":
        return sys.stdin.read()
    if raw_source is not None:
        if raw_source.startswith("@") and "\\n" not in raw_source:
            ref = raw_source[1:]
            ref_path = Path(ref)
            if ref_path.is_file():
                return ref_path.read_text(encoding="utf-8")
            if raw_source.startswith(("@/", "@./", "@../")) or "/" in raw_source:
                raise FileNotFoundError(f"source file not found: {ref}")
        return raw_source
    if allow_implicit_stdin and not sys.stdin.isatty():
        stdin_text = sys.stdin.read()
        if stdin_text != "" or op in _SOURCE_REQUIRED_OPS:
            return stdin_text
    return None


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
    try:
        if getattr(args, "source_file", None) is not None:
            source = Path(args.source_file).read_text(encoding="utf-8")
        else:
            source = _resolve_source_arg(args.source, args.op)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    src_bytes = file_path.read_bytes()
    src_b64 = base64.b64encode(src_bytes).decode("ascii")

    try:
        resp = _send_rpc(
            _bridge_dir(),
            {
                "action": "m3_mutate",
                "rel_path": rel_path,
                "source_b64": src_b64,
                "target": normalized_target,
                "op": args.op,
                "source": source,
                "position": args.position,
                "old_name": args.old_name,
                "new_name": args.new_name,
                "index": args.index,
            },
        )
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    resolved = resp.get("resolved_target") or normalized_target
    eff_op = resp.get("op") or args.op
    gate_rejected = bool(resp.get("gate_rejected"))

    if not resp.get("ok"):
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

    if bool(args.write) and resp.get("applied") and resp.get("changed") and not gate_rejected:
        mod_b64 = resp.get("modified_b64")
        if isinstance(mod_b64, str) and mod_b64:
            try:
                _atomic_write_bytes(file_path, base64.b64decode(mod_b64))
            except OSError as exc:
                print(f"error: failed writing mutated file {file_path}: {exc}", file=sys.stderr)
                return 2
    parts = [
        "M3_APPLIED",
        f"target={resolved}",
        f"op={eff_op}",
        f"changed={resp.get('changed')}",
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
    print(" ".join(parts))
    return 0


def _cmd_m3_edit(args: argparse.Namespace) -> int:
    try:
        file_path, rel_path = _resolve_repo_rel(args.file, _repo_root())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not file_path.is_file():
        print(f"error: file not found: {args.file}", file=sys.stderr)
        return 2

    if args.old == "-" and args.new == "-":
        print("error: --old and --new cannot both read from stdin ('-')", file=sys.stderr)
        return 2

    try:
        if getattr(args, "old_file", None) is not None:
            old_str: str | None = Path(args.old_file).read_text(encoding="utf-8")
        else:
            old_str = _resolve_source_arg(args.old, "edit", allow_implicit_stdin=False)

        if getattr(args, "new_file", None) is not None:
            new_str: str | None = Path(args.new_file).read_text(encoding="utf-8")
        else:
            new_str = _resolve_source_arg(args.new, "edit", allow_implicit_stdin=False)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if old_str is None:
        print("error: --old or --old-file is required", file=sys.stderr)
        return 2
    if new_str is None:
        new_str = ""

    src_bytes = file_path.read_bytes()
    src_b64 = base64.b64encode(src_bytes).decode("ascii")

    try:
        resp = _send_rpc(
            _bridge_dir(),
            {
                "action": "m3_edit",
                "rel_path": rel_path,
                "source_b64": src_b64,
                "old_str": old_str,
                "new_str": new_str,
                "replace_all": bool(args.replace_all),
            },
        )
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not resp.get("ok"):
        print(f"error: {resp.get('error') or 'm3 edit failed'}", file=sys.stderr)
        return int(resp.get("exit_code") or 1)

    mod_b64 = resp.get("modified_b64")
    if isinstance(mod_b64, str) and mod_b64:
        try:
            _atomic_write_bytes(file_path, base64.b64decode(mod_b64))
        except OSError as exc:
            print(f"error: failed writing edited file {file_path}: {exc}", file=sys.stderr)
            return 2
    print(f"M3_EDIT_APPLIED target={rel_path} changed={resp.get('changed')}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="patchwork")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    m1_parser = sub.add_parser("m1")
    m1_sub = m1_parser.add_subparsers(dest="m1_cmd", required=True)
    m1_nodes = m1_sub.add_parser("nodes")
    m1_nodes.add_argument("file")

    m3_parser = sub.add_parser("m3")
    m3_sub = m3_parser.add_subparsers(dest="m3_cmd", required=True)
    mutate = m3_sub.add_parser("mutate")
    mutate.add_argument("target")
    mutate.add_argument("--op", required=True)
    mutate.add_argument("--source", default=None)
    mutate.add_argument("--source-file", dest="source_file", default=None)
    mutate.add_argument("--position", default=None)
    mutate.add_argument("--old-name", dest="old_name", default=None)
    mutate.add_argument("--new-name", dest="new_name", default=None)
    mutate.add_argument("--index", type=int, default=None)
    mutate.add_argument("--write", action=argparse.BooleanOptionalAction, default=True)

    edit_parser = sub.add_parser("edit")
    edit_parser.add_argument("file")
    edit_parser.add_argument("--old", default=None)
    edit_parser.add_argument("--old-file", dest="old_file", default=None)
    edit_parser.add_argument("--new", default="")
    edit_parser.add_argument("--new-file", dest="new_file", default=None)
    edit_parser.add_argument("--all", dest="replace_all", action="store_true", default=False)

    args = parser.parse_args(argv)
    if args.subcommand == "m1" and args.m1_cmd == "nodes":
        return _cmd_m1_nodes(args)
    if args.subcommand == "m3" and args.m3_cmd == "mutate":
        return _cmd_m3_mutate(args)
    if args.subcommand == "edit":
        return _cmd_m3_edit(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
"""


def write_container_cli(path: Path) -> Path:
    """Write the zero-dependency container CLI script with LF newlines and ``0o755`` mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(CONTAINER_CLI_SCRIPT.encode("utf-8"))
    os.chmod(path, 0o755)
    return path
