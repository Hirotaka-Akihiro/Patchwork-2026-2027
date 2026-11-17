"""Host file-RPC worker servicing container M1/M3 commands and recording telemetry."""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from benchmarks.bridge.ast_mutations import apply_m3_invisible_edit, apply_m3_mutation
from benchmarks.bridge.nodes import list_file_nodes

logger = logging.getLogger(__name__)


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp_path = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)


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
        self.m3_edit_calls = 0
        self.m3_edit_applied = 0
        self.m3_edit_changed = 0
        self.m3_edit_gate_rejections = 0
        self.m3_edit_errors = 0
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
            "m3_edit_calls": self.m3_edit_calls,
            "m3_edit_applied": self.m3_edit_applied,
            "m3_edit_changed": self.m3_edit_changed,
            "m3_edit_gate_rejections": self.m3_edit_gate_rejections,
            "m3_edit_errors": self.m3_edit_errors,
            "events": list(self.events),
        }

    def _handle_request(self, req_path: Path) -> None:
        req_id = req_path.name.removeprefix("req_").removesuffix(".json")
        t0 = time.monotonic()
        try:
            payload = json.loads(req_path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("RPC request payload must be a JSON object")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            resp = {"ok": False, "exit_code": 2, "error": f"malformed RPC request: {exc}"}
            _atomic_write_json(self.bridge_dir / f"resp_{req_id}.json", resp)
            req_path.unlink(missing_ok=True)
            return

        try:
            resp = self._dispatch_request(payload, t0)
        except Exception as exc:
            logger.exception("Unhandled error servicing RPC %s", req_id)
            resp = {
                "ok": False,
                "exit_code": 2,
                "applied": False,
                "changed": False,
                "gate_rejected": False,
                "error": f"internal worker error: {exc}",
                "error_kind": "internal_error",
            }

        _atomic_write_json(self.bridge_dir / f"resp_{req_id}.json", resp)
        req_path.unlink(missing_ok=True)

    def _dispatch_request(self, payload: dict[str, Any], t0: float) -> dict[str, Any]:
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
                    "error_kind": resp.get("error_kind"),
                    "wall_ms": round((time.monotonic() - t0) * 1000.0, 3),
                }
            )
        elif action == "m3_edit":
            rel_path = str(payload.get("rel_path") or "")
            raw_old = payload.get("old_str")
            raw_new = payload.get("new_str")
            bad_types = not isinstance(raw_old, str) or (
                raw_new is not None and not isinstance(raw_new, str)
            )
            if bad_types:
                resp = {
                    "ok": False,
                    "exit_code": 2,
                    "applied": False,
                    "changed": False,
                    "gate_rejected": False,
                    "error": "old_str and new_str must be strings",
                    "error_kind": "invalid_target",
                }
            else:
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
                        "error_kind": "invalid_encoding",
                    }
                else:
                    resp = apply_m3_invisible_edit(
                        rel_path,
                        source_text,
                        old_str=raw_old,
                        new_str=raw_new or "",
                        replace_all=bool(payload.get("replace_all")),
                    )

            self.m3_edit_calls += 1
            if resp.get("applied"):
                self.m3_edit_applied += 1
            if resp.get("changed"):
                self.m3_edit_changed += 1
            if resp.get("gate_rejected"):
                self.m3_edit_gate_rejections += 1
            elif not resp.get("ok"):
                self.m3_edit_errors += 1

            modified_source = resp.pop("modified_source", None)
            if isinstance(modified_source, str):
                resp["modified_b64"] = base64.b64encode(modified_source.encode("utf-8")).decode(
                    "ascii"
                )
            else:
                resp["modified_b64"] = None

            self.events.append(
                {
                    "action": "m3_edit",
                    "rel_path": resp.get("rel_path", rel_path),
                    "ok": bool(resp.get("ok")),
                    "applied": bool(resp.get("applied")),
                    "changed": bool(resp.get("changed")),
                    "gate_rejected": bool(resp.get("gate_rejected")),
                    "error": resp.get("error"),
                    "error_kind": resp.get("error_kind"),
                    "wall_ms": round((time.monotonic() - t0) * 1000.0, 3),
                }
            )
        else:
            resp = {"ok": False, "exit_code": 2, "error": f"unknown action: {action!r}"}

        return resp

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

    def run(self) -> None:
        """Alias for serve_forever()."""
        self.serve_forever()
