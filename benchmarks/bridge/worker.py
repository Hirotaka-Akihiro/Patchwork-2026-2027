"""Host RPC worker backing container ``str_replace_editor`` operations.

Stages container file bytes into an isolated temporary workspace per request and
delegates to :func:`patchwork.m3_editing.execute_editor_command` in either
``literal`` (``E=0``) or ``structured`` (``E=1``) mode. Telemetry tracks command
volume, rejections, and the invisible CodeStruct discriminators (``view_summaries``,
``view_unit_expansions``, ``boundary_rejections``).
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
    execute_edit_unit,
    execute_editor_command,
    execute_read_unit,
)

WorkerMode = EditorMode | Literal["visible"]

DEFAULT_POLL_INTERVAL_S = 0.01
DEFAULT_RPC_TIMEOUT_S = 60.0

_LOGGER = logging.getLogger("patchwork.bridge.worker")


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


class EditWorker:
    """Host polling RPC worker serving container editor commands."""

    def __init__(self, bridge_dir: Path, *, mode: WorkerMode = "structured") -> None:
        if mode not in ("literal", "structured", "visible"):
            raise ValueError(
                f"unsupported editor mode {mode!r}; expected 'literal', 'structured', or 'visible'"
            )
        self.bridge_dir = Path(bridge_dir)
        self.mode: WorkerMode = mode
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
        self._stats: dict[str, Any] = {
            "mode": mode,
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
            "events": [],
        }

    @property
    def telemetry(self) -> dict[str, Any]:
        return dict(self._stats)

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

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        """Process a single editor RPC payload and return response dictionary."""
        req_id = str(req.get("id") or "")
        tool_name = str(req.get("tool") or "str_replace_editor")
        command = str(req.get("command") or req.get("operation") or "")
        raw_path = str(req.get("rel_path") or req.get("path") or "")

        try:
            rel_path = _normalize_rel_path(raw_path)
        except ValueError as exc:
            self._stats["edit_calls"] += 1
            self._stats["errors"] += 1
            return _error_response(req_id, command, raw_path, f"error: {exc}", "invalid_path")

        view_range_raw = req.get("view_range")
        view_range: Sequence[int] | None = (
            [int(x) for x in view_range_raw] if isinstance(view_range_raw, list) else None
        )
        line_range_raw = req.get("line_range")
        line_range: Sequence[int] | None = (
            [int(x) for x in line_range_raw] if isinstance(line_range_raw, list) else None
        )
        file_text = req.get("file_text")
        old_str = req.get("old_str")
        new_str = req.get("new_str")
        new_source = req.get("new_source")
        selector = req.get("selector")
        operation = str(req.get("operation") or command)
        insert_line_raw = req.get("insert_line")
        insert_line = (
            int(insert_line_raw)
            if isinstance(insert_line_raw, int) and not isinstance(insert_line_raw, bool)
            else None
        )
        file_b64 = req.get("file_b64")
        is_dir = bool(req.get("is_dir", False))
        dir_entries = req.get("dir_entries")

        with tempfile.TemporaryDirectory(prefix="pw-edit-stage-") as stage:
            stage_root = Path(stage).resolve()
            target = (stage_root / rel_path) if rel_path != "." else stage_root

            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                if isinstance(dir_entries, list):
                    for entry in dir_entries:
                        entry_str = str(entry).replace("\\", "/").lstrip("/")
                        if not entry_str:
                            continue
                        try:
                            safe_entry = _normalize_rel_path(entry_str.rstrip("/"))
                        except ValueError:
                            continue
                        dest = target / safe_entry
                        if entry_str.endswith("/"):
                            dest.mkdir(parents=True, exist_ok=True)
                        else:
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            dest.write_bytes(b"")
            elif isinstance(file_b64, str):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base64.b64decode(file_b64.encode("ascii")))

            if tool_name == "read_unit":
                vres = execute_read_unit(
                    stage_root,
                    rel_path,
                    selector=str(selector) if selector is not None else None,
                    line_range=line_range,
                )
                self._record_visible_telemetry(vres)
                payload = vres.to_dict()
                payload["id"] = req_id
                payload["modified_b64"] = None
                return payload
            if tool_name == "edit_unit":
                vres = execute_edit_unit(
                    stage_root,
                    rel_path,
                    operation=operation,
                    selector=str(selector) if selector is not None else None,
                    new_source=str(new_source) if new_source is not None else None,
                    file_text=str(file_text) if file_text is not None else None,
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

            editor_mode: EditorMode = "literal" if self.mode == "literal" else "structured"
            res = execute_editor_command(
                stage_root,
                command,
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
        _atomic_write_json(self.ready_file, {"pid": os.getpid(), "mode": self.mode})
        _LOGGER.info("EditWorker serving %s in mode=%s", self.bridge_dir, self.mode)
        try:
            while not self.shutdown_file.is_file():
                handled = self.process_once()
                if handled == 0:
                    time.sleep(poll_interval_s)
            self.process_once()
        finally:
            _atomic_write_json(self.telemetry_file, self._stats)
