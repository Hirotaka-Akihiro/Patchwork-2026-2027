"""Host RPC worker backing the 4-arm tool contract (bash / graph / CodeStruct).

Serves container RPC requests for the clean, literature-faithful arms:

* ``search_entity`` / ``traverse_graph`` — M2 retrieval graph tools backed by an
  :class:`patchwork.m2_retrieval.graph_tools.EntityIndex` built once from
  ``--repo-root`` at startup (LocAgent ACL 2025 + RepoGraph ICLR 2025).
* ``readCode`` / ``editCode`` — CodeStruct (ACL 2026) Algorithms 1 & 2, executed
  against a per-request staged copy of the container file (the write path mirrors
  the existing bridge flow: host edits a staged file, returns ``modified_b64``,
  the container writes it back).

Legacy ``str_replace_editor`` / ``read_unit`` / ``edit_unit`` handlers are
**reproducibility interfaces** retained for the historical ``dual-tool-v3`` /
6-arm studies; they are no longer advertised by the 4-arm contract.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from patchwork.m3_editing import (
    EditorMode,
    EditorResult,
    VisibleToolResult,
    edit_code,
    execute_edit_unit,
    execute_editor_command,
    execute_read_unit,
    read_code,
)

WorkerMode = Literal["react", "context", "codestruct", "full", "literal", "structured", "visible"]

#: Canonical 4-arm modes.
CANONICAL_MODES: tuple[str, ...] = ("react", "context", "codestruct", "full")

#: Legacy-mode aliases normalised onto the canonical 4-arm contract.
MODE_ALIASES: dict[str, str] = {
    "react": "react",
    "context": "context",
    "codestruct": "codestruct",
    "full": "full",
    # Frozen ``dual-tool`` harness arms map onto the clean arms:
    "literal": "react",
    "structured": "codestruct",
    "visible": "codestruct",
}


def normalize_mode(mode: str) -> str | None:
    """Return the canonical arm name for ``mode`` (accepting legacy aliases)."""
    return MODE_ALIASES.get(str(mode))


DEFAULT_POLL_INTERVAL_S = 0.01
DEFAULT_RPC_TIMEOUT_S = 60.0

_LOGGER = logging.getLogger("patchwork.bridge.worker")

#: Modes that forward the M2 graph tools and therefore need an EntityIndex.
_GRAPH_MODES = frozenset({"context", "full"})
#: Tools that operate on a container file (staged per request on the host).
_FILE_TOOLS = frozenset({"readCode", "editCode", "read_unit", "edit_unit", "str_replace_editor"})
#: Tools with no ``path`` argument (forwarded as a bare RPC payload).
_GRAPH_TOOLS = frozenset({"search_entity", "traverse_graph"})


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _normalize_rel_path(raw_path: str) -> str:
    """Validate and normalize a container-relative POSIX path."""
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        raise ValueError("path must be non-empty")
    if cleaned in (".", "./"):
        return "."
    pure = PurePosixPath(cleaned)
    if pure.is_absolute():
        raise ValueError(f"relative path required inside bridge request, got {raw_path!r}")
    parts = [part for part in pure.parts if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise ValueError(f"path {raw_path!r} escapes repository root")
    return "/".join(parts) or "."


def _as_int(value: Any, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _error_response(
    req_id: str, command: str, path: str, message: str, error_kind: str
) -> dict[str, Any]:
    return {
        "id": req_id,
        "ok": False,
        "command": command,
        "path": path,
        "output": message,
        "changed": False,
        "applied": False,
        "gate_rejected": False,
        "structural_rejected": False,
        "error_kind": error_kind,
        "match_strategy": None,
        "touched_nodes": [],
        "post_nodes": [],
        "diff": "",
        "modified_b64": None,
    }


def _graph_response(
    req_id: str, tool: str, *, ok: bool, output: str, error: str | None, items: Sequence[str]
) -> dict[str, Any]:
    return {
        "id": req_id,
        "ok": ok,
        "tool": tool,
        "command": tool,
        "output": output,
        "error": error,
        "items": list(items),
        "changed": False,
        "applied": False,
        "modified_b64": None,
    }


class EditWorker:
    """Host polling RPC worker serving container tool calls."""

    def __init__(
        self,
        bridge_dir: Path,
        *,
        mode: WorkerMode = "codestruct",
        repo_root: Path | None = None,
    ) -> None:
        canonical = normalize_mode(str(mode))
        if canonical is None:
            raise ValueError(
                f"unsupported mode {mode!r}; expected one of "
                f"{list(CANONICAL_MODES) + list(MODE_ALIASES)}"
            )
        self.bridge_dir = Path(bridge_dir)
        self.mode: str = canonical
        self.repo_root = Path(repo_root) if repo_root is not None else None
        self.req_dir = self.bridge_dir / "requests"
        self.resp_dir = self.bridge_dir / "responses"
        self.ready_file = self.bridge_dir / "worker.ready"
        self.shutdown_file = self.bridge_dir / "shutdown"
        self.telemetry_file = self.bridge_dir / "telemetry.json"
        self.req_dir.mkdir(parents=True, exist_ok=True)
        self.resp_dir.mkdir(parents=True, exist_ok=True)
        for directory in (self.bridge_dir, self.req_dir, self.resp_dir):
            try:
                os.chmod(directory, 0o777)
            except OSError:
                pass

        self._entity_index: Any = None
        self._graph_build_s: float | None = None
        self._start_mono: float | None = None

        self._stats: dict[str, Any] = {
            "mode": canonical,
            "repo_root": str(self.repo_root) if self.repo_root is not None else None,
            "edit_calls": 0,
            "view_calls": 0,
            "create_calls": 0,
            "str_replace_calls": 0,
            "insert_calls": 0,
            "applied": 0,
            "changed": 0,
            "indent_rescues": 0,
            "compile_gate_rejections": 0,
            "structural_rejections": 0,
            "errors": 0,
            "view_summaries": 0,
            "view_unit_expansions": 0,
            "boundary_rejections": 0,
            "read_unit_calls": 0,
            "edit_unit_calls": 0,
            "selector_not_found": 0,
            "ambiguous_selector": 0,
            "fuzzy_matches": 0,
            # 4-arm telemetry
            "tool_calls_by_name": {},
            "read_code_calls": 0,
            "edit_code_calls": 0,
            "search_entity_calls": 0,
            "traverse_graph_calls": 0,
            "edit_syntax_rejections": 0,
            "graph_build_s": None,
            "wall_time_s": None,
            "events": [],
        }

        if self.mode in _GRAPH_MODES and self.repo_root is not None:
            self._build_entity_index()

    # -- construction --------------------------------------------------------

    def _build_entity_index(self) -> Any:
        """Build (once) the M2 :class:`EntityIndex` from ``repo_root``."""
        from patchwork.m2_retrieval.graph_tools import EntityIndex

        t0 = time.monotonic()
        self._entity_index = EntityIndex.from_repo(self.repo_root)  # type: ignore[arg-type]
        self._graph_build_s = round(time.monotonic() - t0, 6)
        self._stats["graph_build_s"] = self._graph_build_s
        _LOGGER.info(
            "EntityIndex built for mode=%s from %s in %.3fs",
            self.mode,
            self.repo_root,
            self._graph_build_s,
        )
        return self._entity_index

    @property
    def telemetry(self) -> dict[str, Any]:
        return dict(self._stats)

    def _record_tool_call(self, tool: str) -> None:
        counts = self._stats["tool_calls_by_name"]
        counts[tool] = int(counts.get(tool) or 0) + 1

    def _record_telemetry(self, res: EditorResult) -> None:
        self._stats["edit_calls"] += 1
        cmd_key = f"{res.command}_calls"
        if cmd_key in self._stats:
            self._stats[cmd_key] += 1
        if res.applied:
            self._stats["applied"] += 1
        if res.changed:
            self._stats["changed"] += 1
        if res.match_strategy == "indent_normalized":
            self._stats["indent_rescues"] += 1
        if res.gate_rejected:
            self._stats["compile_gate_rejections"] += 1
        if res.structural_rejected:
            self._stats["structural_rejections"] += 1
        if res.view_summary_used:
            self._stats["view_summaries"] += 1
        if res.view_unit_expanded:
            self._stats["view_unit_expansions"] += 1
        if res.boundary_rejected:
            self._stats["boundary_rejections"] += 1
        if not res.ok:
            self._stats["errors"] += 1
        self._stats["events"].append(
            {
                "command": res.command,
                "path": res.path,
                "ok": res.ok,
                "applied": res.applied,
                "changed": res.changed,
                "match_strategy": res.match_strategy,
                "gate_rejected": res.gate_rejected,
                "structural_rejected": res.structural_rejected,
                "view_summary_used": res.view_summary_used,
                "view_unit_expanded": res.view_unit_expanded,
                "boundary_rejected": res.boundary_rejected,
                "error_kind": res.error_kind,
                "touched_nodes": list(res.touched_nodes),
                "post_nodes": list(res.post_nodes),
            }
        )

    def _record_visible_telemetry(self, res: VisibleToolResult) -> None:
        self._stats["edit_calls"] += 1
        if res.tool == "read_unit":
            self._stats["read_unit_calls"] += 1
            self._stats["view_calls"] += 1
        else:
            self._stats["edit_unit_calls"] += 1
            if res.operation == "create":
                self._stats["create_calls"] += 1
        op_key = f"{res.operation}_calls"
        self._stats[op_key] = int(self._stats.get(op_key) or 0) + 1
        if res.applied:
            self._stats["applied"] += 1
        if res.changed:
            self._stats["changed"] += 1
        if res.gate_rejected:
            self._stats["compile_gate_rejections"] += 1
        if res.structural_rejected:
            self._stats["structural_rejections"] += 1
        if res.view_summary_used:
            self._stats["view_summaries"] += 1
        if res.match_strategy == "fuzzy":
            self._stats["fuzzy_matches"] += 1
        if res.error_kind == "selector_not_found":
            self._stats["selector_not_found"] += 1
        elif res.error_kind == "ambiguous_selector":
            self._stats["ambiguous_selector"] += 1
        if not res.ok:
            self._stats["errors"] += 1
        self._stats["events"].append(
            {
                "tool": res.tool,
                "command": res.operation,
                "path": res.path,
                "ok": res.ok,
                "applied": res.applied,
                "changed": res.changed,
                "view_mode": res.view_mode,
                "selector": res.selector,
                "matched_selectors": list(res.matched_selectors),
                "match_strategy": res.match_strategy,
                "gate_rejected": res.gate_rejected,
                "structural_rejected": res.structural_rejected,
                "view_summary_used": res.view_summary_used,
                "error_kind": res.error_kind,
            }
        )

    # -- dispatch -------------------------------------------------------------

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        """Process a single tool RPC payload and return a response dictionary."""
        req_id = str(req.get("id") or "")
        tool_name = str(req.get("tool") or "str_replace_editor")
        # Tool-specific arguments: prefer an explicit ``args`` sub-dict, else the
        # top-level request (legacy payloads place keys at the top level).
        args = req.get("args") if isinstance(req.get("args"), dict) else req
        command = str(args.get("command") or args.get("operation") or "")
        raw_path = str(args.get("path") or req.get("rel_path") or req.get("path") or "")

        self._record_tool_call(tool_name)

        if tool_name in _GRAPH_TOOLS:
            return self._handle_graph_tool(req_id, tool_name, args)

        try:
            rel_path = _normalize_rel_path(raw_path)
        except ValueError as exc:
            self._stats["errors"] += 1
            return _error_response(req_id, command, raw_path, f"error: {exc}", "invalid_path")

        with tempfile.TemporaryDirectory(prefix="pw-edit-stage-") as stage:
            stage_root = Path(stage).resolve()
            target = (stage_root / rel_path) if rel_path != "." else stage_root

            if req.get("is_dir"):
                target.mkdir(parents=True, exist_ok=True)
                for entry in self._req_dir_entries(req):
                    self._materialize_entry(target, entry)
            elif isinstance(req.get("file_b64"), str):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base64.b64decode(req["file_b64"].encode("ascii")))

            if tool_name in ("readCode", "editCode"):
                return self._handle_codestruct(
                    req_id, tool_name, stage_root, target, rel_path, args
                )

            if tool_name == "read_unit":
                return self._handle_read_unit(req_id, stage_root, rel_path, args)

            if tool_name == "edit_unit":
                return self._handle_edit_unit(req_id, stage_root, target, rel_path, args)

            return self._handle_str_replace(req_id, stage_root, target, rel_path, args)

    # -- helpers for staged materialization -----------------------------------

    @staticmethod
    def _req_dir_entries(req: dict[str, Any]) -> list[str]:
        entries = req.get("dir_entries")
        if isinstance(entries, list):
            return [str(e) for e in entries]
        return []

    @staticmethod
    def _materialize_entry(base: Path, entry: str) -> None:
        entry_str = entry.replace("\\", "/").lstrip("/")
        if not entry_str:
            return
        try:
            safe_entry = _normalize_rel_path(entry_str.rstrip("/"))
        except ValueError:
            return
        dest = base / safe_entry
        if entry_str.endswith("/"):
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"")

    # -- CodeStruct (Algorithms 1 & 2) ---------------------------------------

    def _handle_codestruct(
        self,
        req_id: str,
        tool_name: str,
        stage_root: Path,
        target: Path,
        rel_path: str,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        if tool_name == "readCode":
            start_line = args.get("start_line")
            end_line = args.get("end_line")
            res = read_code(
                stage_root,
                rel_path,
                selector=str(args["selector"]) if args.get("selector") is not None else None,
                start_line=_as_int(start_line, 0) or None,
                end_line=_as_int(end_line, 0) or None,
            )
            self._stats["read_code_calls"] += 1
        else:  # editCode
            res = edit_code(
                stage_root,
                rel_path,
                operation=str(args.get("operation") or ""),
                selector=str(args["selector"]) if args.get("selector") is not None else None,
                code=str(args["code"]) if args.get("code") is not None else "",
                write=True,
            )
            self._stats["edit_code_calls"] += 1
            if res.gate_rejected:
                self._stats["edit_syntax_rejections"] += 1

        payload: dict[str, Any] = res.to_dict()
        payload["id"] = req_id
        payload["modified_b64"] = (
            base64.b64encode(target.read_bytes()).decode("ascii")
            if tool_name == "editCode" and res.applied and target.is_file()
            else None
        )
        if not res.ok:
            self._stats["errors"] += 1
        return payload

    # -- M2 retrieval graph tools --------------------------------------------

    def _handle_graph_tool(
        self, req_id: str, tool_name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        from patchwork.m2_retrieval.graph_tools import (
            execute_search_entity,
            execute_traverse_graph,
        )

        index = self._entity_index
        if index is None:
            # Graph tools are only available when an EntityIndex was built at
            # startup (context/full with a repo root). Never build lazily for
            # arms that do not advertise the graph tools.
            self._stats["errors"] += 1
            return _graph_response(
                req_id,
                tool_name,
                ok=False,
                output=("error: graph tools unavailable in this mode (no repository index)"),
                error="graph tools unavailable",
                items=(),
            )

        if tool_name == "search_entity":
            self._stats["search_entity_calls"] = (
                int(self._stats.get("search_entity_calls") or 0) + 1
            )
            query = str(args.get("query") or "")
            limit = _as_int(args.get("limit"), 10)
            res = execute_search_entity(index, query, limit=limit)
        else:  # traverse_graph
            self._stats["traverse_graph_calls"] = (
                int(self._stats.get("traverse_graph_calls") or 0) + 1
            )
            entity = str(args.get("entity") or "")
            direction = str(args.get("direction") or "both")
            hops = _as_int(args.get("hops"), 1)
            rt_raw = args.get("relation_types")
            relation_types = [str(r) for r in rt_raw] if isinstance(rt_raw, list) else None
            res = execute_traverse_graph(
                index,
                entity,
                direction=direction,
                hops=hops,
                relation_types=relation_types,
            )

        if not res.ok:
            self._stats["errors"] += 1
        return _graph_response(
            req_id,
            tool_name,
            ok=res.ok,
            output=res.output,
            error=res.error,
            items=res.items,
        )

    # -- legacy handlers (kept for the frozen dual-tool harness) --------------

    def _handle_read_unit(
        self, req_id: str, stage_root: Path, rel_path: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        line_range_raw = args.get("line_range")
        line_range = [int(x) for x in line_range_raw] if isinstance(line_range_raw, list) else None
        vres = execute_read_unit(
            stage_root,
            rel_path,
            selector=str(args["selector"]) if args.get("selector") is not None else None,
            line_range=line_range,
        )
        self._record_visible_telemetry(vres)
        payload = vres.to_dict()
        payload["id"] = req_id
        payload["modified_b64"] = None
        return payload

    def _handle_edit_unit(
        self, req_id: str, stage_root: Path, target: Path, rel_path: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        vres = execute_edit_unit(
            stage_root,
            rel_path,
            operation=str(args.get("operation") or ""),
            selector=str(args["selector"]) if args.get("selector") is not None else None,
            new_source=str(args["new_source"]) if args.get("new_source") is not None else None,
            file_text=str(args["file_text"]) if args.get("file_text") is not None else None,
            write=True,
        )
        self._record_visible_telemetry(vres)
        payload = vres.to_dict()
        payload["id"] = req_id
        payload["modified_b64"] = (
            base64.b64encode(target.read_bytes()).decode("ascii")
            if vres.applied and target.is_file()
            else None
        )
        return payload

    def _handle_str_replace(
        self, req_id: str, stage_root: Path, target: Path, rel_path: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        view_range_raw = args.get("view_range")
        view_range = [int(x) for x in view_range_raw] if isinstance(view_range_raw, list) else None
        insert_line = _as_int(args.get("insert_line"), 0) or None
        file_text = args.get("file_text")
        old_str = args.get("old_str")
        new_str = args.get("new_str")
        editor_mode: EditorMode = "literal" if self.mode == "react" else "structured"
        res = execute_editor_command(
            stage_root,
            str(args.get("command") or ""),
            rel_path,
            mode=editor_mode,
            view_range=view_range,
            file_text=str(file_text) if file_text is not None else None,
            old_str=str(old_str) if old_str is not None else None,
            new_str=str(new_str) if new_str is not None else None,
            insert_line=insert_line,
            write=True,
        )
        self._record_telemetry(res)
        payload = res.to_dict()
        payload["id"] = req_id
        payload["modified_b64"] = (
            base64.b64encode(target.read_bytes()).decode("ascii")
            if res.applied and target.is_file()
            else None
        )
        return payload

    # -- serve loop -----------------------------------------------------------

    def process_once(self) -> int:
        """Process all queued ``*.json`` requests once; return count handled."""
        handled = 0
        for req_path in sorted(self.req_dir.glob("*.json")):
            if req_path.name.startswith(".") or req_path.name.endswith(".tmp"):
                continue
            try:
                req = json.loads(req_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                req_id = req_path.stem
                resp = _error_response(
                    req_id, "", "", f"error: invalid request JSON: {exc}", "bad_request"
                )
            else:
                req_id = str(req.get("id") or req_path.stem)
                resp = self.handle_request(req)
            finally:
                try:
                    req_path.unlink(missing_ok=True)
                except OSError:
                    pass
            _atomic_write_json(self.resp_dir / f"{req_id}.json", resp)
            handled += 1
        return handled

    def serve(self, *, poll_interval_s: float = DEFAULT_POLL_INTERVAL_S) -> None:
        """Serve requests until ``shutdown_file`` appears, then write ``telemetry.json``."""
        _atomic_write_json(
            self.ready_file,
            {
                "pid": os.getpid(),
                "mode": self.mode,
                "repo_root": str(self.repo_root) if self.repo_root is not None else None,
            },
        )
        _LOGGER.info("EditWorker serving %s in mode=%s", self.bridge_dir, self.mode)
        self._start_mono = time.monotonic()
        try:
            while not self.shutdown_file.is_file():
                handled = self.process_once()
                if handled == 0:
                    time.sleep(poll_interval_s)
            self.process_once()
        finally:
            if self._start_mono is not None:
                self._stats["wall_time_s"] = round(time.monotonic() - self._start_mono, 6)
            _atomic_write_json(self.telemetry_file, self._stats)
