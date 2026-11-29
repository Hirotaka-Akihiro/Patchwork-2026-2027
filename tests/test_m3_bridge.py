"""Tests for the dual-tool (bash + str_replace_editor) host-container bridge."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from benchmarks.bridge import EditWorker, write_container_client
from benchmarks.m3_bridge import main as bridge_cli_main
from benchmarks.mswea_bridge import (
    EDIT_UNIT_TOOL,
    READ_UNIT_TOOL,
    STR_REPLACE_EDITOR_TOOL,
    build_dual_tool_templates,
    build_visible_tool_templates,
    extract_token_details,
    parse_dual_tool_actions,
)
from jinja2 import StrictUndefined, Template


def _fake_tc(name: str, arguments: Any, tc_id: str = "tc-1") -> SimpleNamespace:
    raw = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return SimpleNamespace(id=tc_id, function=SimpleNamespace(name=name, arguments=raw))


class TestDualToolContract:
    def test_schema_and_templates_are_neutral_and_identical(self) -> None:
        schema_json = json.dumps(STR_REPLACE_EDITOR_TOOL).lower()
        assert "patchwork" not in schema_json
        assert STR_REPLACE_EDITOR_TOOL["function"]["name"] == "str_replace_editor"
        cmd_enum = STR_REPLACE_EDITOR_TOOL["function"]["parameters"]["properties"]["command"][
            "enum"
        ]
        assert cmd_enum == ["view", "create", "str_replace", "insert"]

        templates = build_dual_tool_templates()
        combined = "\n".join(templates.values())
        assert "patchwork" not in combined.lower()
        assert "sed -i" not in combined
        assert "str_replace_editor" in combined
        assert "/tmp/" in combined
        assert "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in combined

        rendered_inst = Template(templates["instance_template"], undefined=StrictUndefined).render(
            task="Fix bug X"
        )
        assert "Fix bug X" in rendered_inst

        short_obs = Template(templates["observation_template"], undefined=StrictUndefined).render(
            output={"returncode": 0, "output": "ok\n", "exception_info": ""}
        )
        assert "<returncode>0</returncode>" in short_obs
        assert "<output>\nok\n</output>" in short_obs

        long_text = "a" * 13000
        long_obs = Template(templates["observation_template"], undefined=StrictUndefined).render(
            output={"returncode": 0, "output": long_text, "exception_info": ""}
        )
        assert "<elided_chars>" in long_obs
        assert "1000 characters elided" in long_obs

        len_err = Template(templates["format_error_template"], undefined=StrictUndefined).render(
            finish_reason="length", has_tool_calls=False, error="truncated"
        )
        assert "output token limit" in len_err

        bad_err = Template(templates["format_error_template"], undefined=StrictUndefined).render(
            finish_reason="stop", has_tool_calls=True, error="bad args"
        )
        assert "str_replace_editor" in bad_err
        assert "bash" in bad_err

    def test_parse_dual_tool_actions_valid_and_invalid(self) -> None:
        from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

        actions = parse_dual_tool_actions(
            [
                _fake_tc("bash", {"command": "pytest -q"}, "c1"),
                _fake_tc(
                    "str_replace_editor",
                    {"command": "str_replace", "path": "a.py", "old_str": "x", "new_str": "y"},
                    "c2",
                ),
            ]
        )
        assert actions == [
            {"tool": "bash", "command": "pytest -q", "tool_call_id": "c1"},
            {
                "tool": "str_replace_editor",
                "arguments": {
                    "command": "str_replace",
                    "path": "a.py",
                    "old_str": "x",
                    "new_str": "y",
                },
                "tool_call_id": "c2",
            },
        ]

        bad_cases: list[list[SimpleNamespace]] = [
            [],
            [_fake_tc("bash", "{not json")],
            [_fake_tc("unknown_tool", {"command": "ls"})],
            [_fake_tc("bash", {})],
            [_fake_tc("str_replace_editor", {"command": "view", "path": ""})],
            [
                _fake_tc(
                    "str_replace_editor", {"command": "view", "path": "a.py", "view_range": [1]}
                )
            ],
            [_fake_tc("str_replace_editor", {"command": "create", "path": "a.py"})],
            [_fake_tc("str_replace_editor", {"command": "str_replace", "path": "a.py"})],
            [
                _fake_tc(
                    "str_replace_editor",
                    {"command": "insert", "path": "a.py", "insert_line": True, "new_str": "x"},
                )
            ],
        ]
        for case in bad_cases:
            with pytest.raises(FormatError):
                parse_dual_tool_actions(case)

    def test_extract_token_details_counts_format_errors_and_dedups(self) -> None:
        messages = [
            {"role": "system", "content": "sys"},
            {
                "role": "assistant",
                "content": "",
                "extra": {
                    "response": {
                        "id": "resp-1",
                        "usage": {
                            "prompt_tokens": 100,
                            "completion_tokens": 20,
                            "total_tokens": 120,
                            "completion_tokens_details": {"reasoning_tokens": 12},
                        },
                    }
                },
            },
            # FormatError turns are recorded as role="user" with extra["response"]
            {
                "role": "user",
                "content": "Tool call error",
                "extra": {
                    "interrupt_type": "FormatError",
                    "response": {
                        "id": "resp-fmt",
                        "usage": {
                            "prompt_tokens": 150,
                            "completion_tokens": 30,
                            "total_tokens": 180,
                            "completion_tokens_details": {"reasoning_tokens": 25},
                        },
                    },
                },
            },
            # Duplicate resp-1 id must not be double-counted
            {
                "role": "assistant",
                "content": "",
                "extra": {
                    "response": {
                        "id": "resp-1",
                        "usage": {
                            "prompt_tokens": 999,
                            "completion_tokens": 999,
                            "total_tokens": 1998,
                        },
                    }
                },
            },
        ]
        assert extract_token_details(messages) == (250, 50, 37, 300)


def _run_client_with_worker(
    repo: Path,
    bridge_dir: Path,
    tool_args: dict[str, Any],
    *,
    mode: str,
    tool: str | None = None,
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    client_path = write_container_client(bridge_dir / "editor_client.py")
    worker = EditWorker(bridge_dir, mode=mode)  # type: ignore[arg-type]

    stop_flag = threading.Event()

    def _serve_loop() -> None:
        while not stop_flag.is_set():
            worker.process_once()
            time.sleep(0.005)
        worker.process_once()

    thread = threading.Thread(target=_serve_loop, daemon=True)
    thread.start()
    try:
        encoded = base64.b64encode(json.dumps(tool_args).encode("utf-8")).decode("ascii")
        env = dict(os.environ)
        env["PW_BRIDGE_DIR"] = str(bridge_dir)
        env["PW_REPO_ROOT"] = str(repo)
        cmd = [sys.executable, str(client_path), "--payload-b64", encoded]
        if tool is not None:
            cmd.extend(["--tool", tool])
        proc = subprocess.run(
            cmd,
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
    finally:
        stop_flag.set()
        thread.join(timeout=5.0)
    return proc, worker.telemetry


class TestEditWorkerAndClientBridge:
    def test_end_to_end_rpc_view_create_insert_and_security(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        (repo / "pkg").mkdir(parents=True)
        (repo / ".git").mkdir()
        (repo / "pkg" / "__pycache__").mkdir()
        (repo / "pkg" / "mod.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

        bridge_dir = tmp_path / "bridge"
        proc_dir, _ = _run_client_with_worker(
            repo, bridge_dir, {"command": "view", "path": "."}, mode="structured"
        )
        assert proc_dir.returncode == 0
        assert "pkg/" in proc_dir.stdout
        assert "pkg/mod.py" in proc_dir.stdout
        assert ".git" not in proc_dir.stdout
        assert "__pycache__" not in proc_dir.stdout

        proc_file, _ = _run_client_with_worker(
            repo,
            bridge_dir,
            {"command": "view", "path": "pkg/mod.py", "view_range": [1, 2]},
            mode="structured",
        )
        assert proc_file.returncode == 0
        assert "     1\tdef add(a, b):" in proc_file.stdout

        proc_create, tel_create = _run_client_with_worker(
            repo,
            bridge_dir,
            {"command": "create", "path": "pkg/new_mod.py", "file_text": "VALUE = 1\n"},
            mode="structured",
        )
        assert proc_create.returncode == 0
        assert (repo / "pkg" / "new_mod.py").read_text(encoding="utf-8") == "VALUE = 1\n"
        assert tel_create["create_calls"] == 1
        assert tel_create["applied"] == 1

        proc_ins, _ = _run_client_with_worker(
            repo,
            bridge_dir,
            {
                "command": "insert",
                "path": "pkg/new_mod.py",
                "insert_line": 1,
                "new_str": "VALUE2 = 2",
            },
            mode="structured",
        )
        assert proc_ins.returncode == 0
        assert (repo / "pkg" / "new_mod.py").read_text(
            encoding="utf-8"
        ) == "VALUE = 1\nVALUE2 = 2\n"

        # Path traversal must be rejected before touching files outside repo
        secret = tmp_path / "secret.py"
        secret.write_text("SECRET = 1\n", encoding="utf-8")
        proc_esc, _ = _run_client_with_worker(
            repo,
            bridge_dir,
            {"command": "view", "path": "../secret.py"},
            mode="structured",
        )
        assert proc_esc.returncode == 1
        assert "invalid path" in proc_esc.stdout

    def test_structured_vs_literal_mode_discriminators(self, tmp_path: Path) -> None:
        # 1. Syntax compile gate rejects invalid syntax only in structured mode
        repo = tmp_path / "repo"
        repo.mkdir()
        target = repo / "app.py"
        original = "def compute(x):\n    return x + 1\n"
        target.write_text(original, encoding="utf-8")

        bad_args = {
            "command": "str_replace",
            "path": "app.py",
            "old_str": "    return x + 1",
            "new_str": "    return (x +",
        }
        proc_struct, tel_struct = _run_client_with_worker(
            repo, tmp_path / "b1", bad_args, mode="structured"
        )
        assert proc_struct.returncode == 1
        assert "rejected by syntax check" in proc_struct.stdout
        assert tel_struct["compile_gate_rejections"] == 1
        assert target.read_text(encoding="utf-8") == original

        proc_lit, tel_lit = _run_client_with_worker(repo, tmp_path / "b2", bad_args, mode="literal")
        assert proc_lit.returncode == 0
        assert tel_lit["compile_gate_rejections"] == 0
        assert "return (x +" in target.read_text(encoding="utf-8")

        # 2. Indentation rescue applies only in structured mode (multi-line shifted indent)
        multi_orig = "def compute(x):\n    if x:\n        return x + 1\n    return 0\n"
        target.write_text(multi_orig, encoding="utf-8")
        reindented_args = {
            "command": "str_replace",
            "path": "app.py",
            "old_str": "if x:\n    return x + 1",
            "new_str": "if x:\n    return x + 2",
        }
        proc_lit_miss, _ = _run_client_with_worker(
            repo, tmp_path / "b3", reindented_args, mode="literal"
        )
        assert proc_lit_miss.returncode == 1
        assert target.read_text(encoding="utf-8") == multi_orig

        proc_struct_hit, tel_rescue = _run_client_with_worker(
            repo, tmp_path / "b4", reindented_args, mode="structured"
        )
        assert proc_struct_hit.returncode == 0
        assert tel_rescue["indent_rescues"] == 1
        assert (
            target.read_text(encoding="utf-8")
            == "def compute(x):\n    if x:\n        return x + 2\n    return 0\n"
        )

        # 3. Sibling-scope shift is blocked only in structured mode
        box_orig = (
            "class Box:\n"
            "    def first(self):\n"
            "        return 1\n\n"
            "    def second(self):\n"
            "        return 2\n"
        )
        (repo / "box.py").write_text(box_orig, encoding="utf-8")
        shift_args = {
            "command": "str_replace",
            "path": "box.py",
            "old_str": "class Box:\n    def first(self):\n        return 1",
            "new_str": "if True:\n    def first(self):\n        return 1",
        }
        proc_shift_rej, tel_shift = _run_client_with_worker(
            repo, tmp_path / "b5", shift_args, mode="structured"
        )
        assert proc_shift_rej.returncode == 1
        assert tel_shift["structural_rejections"] == 1
        assert (repo / "box.py").read_text(encoding="utf-8") == box_orig

        proc_shift_lit, _ = _run_client_with_worker(
            repo, tmp_path / "b6", shift_args, mode="literal"
        )
        assert proc_shift_lit.returncode == 0
        assert (repo / "box.py").read_text(encoding="utf-8") != box_orig

    def test_codestruct_counters_in_worker_telemetry(self, tmp_path: Path) -> None:
        # Additive CodeStruct discriminators must be surfaced in EditWorker telemetry:
        # view_summaries (Plan A), view_unit_expansions (Plan B), boundary_rejections
        # (Plan C). Each sub-case uses a fresh worker so counters start at zero.

        # --- view_summaries: structured view of a > 400-line Python file ---
        repo = tmp_path / "repo_sum"
        repo.mkdir()
        big_lines = ["import os", "from pathlib import Path", ""]
        i = 0
        while len(big_lines) < 401:
            if i < 2:
                big_lines.append(f"def fn{i:03d}():")
                big_lines.append(f"    return {i}")
                i += 1
            else:
                big_lines.append(f"# pad {len(big_lines)}")
        (repo / "big.py").write_text("\n".join(big_lines[:401]) + "\n", encoding="utf-8")

        proc_sum, tel_sum = _run_client_with_worker(
            repo, tmp_path / "b_sum", {"command": "view", "path": "big.py"}, mode="structured"
        )
        assert proc_sum.returncode == 0
        assert "structural outline" in proc_sum.stdout
        assert tel_sum["view_summaries"] == 1
        assert tel_sum["view_unit_expansions"] == 0
        assert tel_sum["boundary_rejections"] == 0

        # --- view_unit_expansions: ranged view snapping outward to a whole def ---
        repo2 = tmp_path / "repo_snap"
        repo2.mkdir()
        (repo2 / "snappy.py").write_text(
            "def alpha():\n    a = 1\n    b = 2\n    c = 3\n    return a\n", encoding="utf-8"
        )
        proc_snap, tel_snap = _run_client_with_worker(
            repo2,
            tmp_path / "b_snap",
            {"command": "view", "path": "snappy.py", "view_range": [3, 4]},
            mode="structured",
        )
        assert proc_snap.returncode == 0
        assert tel_snap["view_unit_expansions"] == 1
        assert tel_snap["view_summaries"] == 0
        assert tel_snap["boundary_rejections"] == 0

        # --- boundary_rejections: str_replace that re-nests a method (Alg 2) ---
        repo3 = tmp_path / "repo_bound"
        repo3.mkdir()
        box_src = (
            "class Box:\n"
            "    def first(self):\n"
            "        return 1\n"
            "    def second(self):\n"
            "        return 2\n"
        )
        (repo3 / "box.py").write_text(box_src, encoding="utf-8")
        proc_bound, tel_bound = _run_client_with_worker(
            repo3,
            tmp_path / "b_bound",
            {
                "command": "str_replace",
                "path": "box.py",
                "old_str": "    def second(self):\n        return 2",
                "new_str": "def second(self):\n    return 2",
            },
            mode="structured",
        )
        assert proc_bound.returncode == 1
        assert tel_bound["boundary_rejections"] == 1
        assert tel_bound["structural_rejections"] == 1
        assert (repo3 / "box.py").read_text(encoding="utf-8") == box_src

        # --- contrast: literal mode never fires any of the three counters ---
        repo4 = tmp_path / "repo_lit"
        repo4.mkdir()
        (repo4 / "box.py").write_text(box_src, encoding="utf-8")
        proc_lit, tel_lit = _run_client_with_worker(
            repo4,
            tmp_path / "b_lit",
            {
                "command": "str_replace",
                "path": "box.py",
                "old_str": "    def second(self):\n        return 2",
                "new_str": "def second(self):\n    return 2",
            },
            mode="literal",
        )
        assert proc_lit.returncode == 0
        assert tel_lit["view_summaries"] == 0
        assert tel_lit["view_unit_expansions"] == 0
        assert tel_lit["boundary_rejections"] == 0

    def test_bridge_cli_write_client_and_lf_endings(self, tmp_path: Path) -> None:
        client = tmp_path / "editor_client.py"
        rc = bridge_cli_main(["write-client", "--out", str(client)])
        assert rc == 0
        raw = client.read_bytes()
        assert b"\r\n" not in raw
        assert raw.startswith(b"#!/usr/bin/env python3\n")


class TestVisibleCodeStructContractAndRpc:
    def test_visible_schemas_and_templates_are_fair_and_neutral(self) -> None:
        for schema in (READ_UNIT_TOOL, EDIT_UNIT_TOOL):
            raw = json.dumps(schema).lower()
            assert "patchwork" not in raw
            assert "str_replace_editor" not in raw
            assert "semantic" not in raw

        assert READ_UNIT_TOOL["function"]["name"] == "read_unit"
        assert set(READ_UNIT_TOOL["function"]["parameters"]["properties"]) == {
            "path",
            "selector",
            "line_range",
        }
        assert EDIT_UNIT_TOOL["function"]["name"] == "edit_unit"
        assert EDIT_UNIT_TOOL["function"]["parameters"]["properties"]["operation"]["enum"] == [
            "replace",
            "replace_body",
            "insert_before",
            "insert_after",
            "append_member",
            "remove",
            "add_import",
            "create",
        ]

        templates = build_visible_tool_templates()
        combined = "\n".join(templates.values())
        assert "patchwork" not in combined.lower()
        assert "str_replace_editor" not in combined
        assert "avoid bash" not in combined.lower()
        assert "read_unit" in combined
        assert "edit_unit" in combined
        assert "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in combined

        rendered_inst = Template(templates["instance_template"], undefined=StrictUndefined).render(
            task="Fix bug Y"
        )
        assert "Fix bug Y" in rendered_inst

        bad_err = Template(templates["format_error_template"], undefined=StrictUndefined).render(
            finish_reason="stop", has_tool_calls=True, error="bad args"
        )
        assert "read_unit" in bad_err
        assert "edit_unit" in bad_err
        assert "bash" in bad_err
        assert "str_replace_editor" not in bad_err

    def test_parse_visible_tool_actions_valid_and_invalid(self) -> None:
        from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

        allowed = ("bash", "read_unit", "edit_unit")
        actions = parse_dual_tool_actions(
            [
                _fake_tc("bash", {"command": "pytest -q"}, "v1"),
                _fake_tc("read_unit", {"path": "pkg/mod.py", "selector": "MyCls.run"}, "v2"),
                _fake_tc(
                    "edit_unit",
                    {
                        "path": "pkg/mod.py",
                        "operation": "replace",
                        "selector": "MyCls.run",
                        "new_source": "def run(self):\n    return 2\n",
                    },
                    "v3",
                ),
            ],
            allowed_tools=allowed,
        )
        assert actions == [
            {"tool": "bash", "command": "pytest -q", "tool_call_id": "v1"},
            {
                "tool": "read_unit",
                "arguments": {"path": "pkg/mod.py", "selector": "MyCls.run"},
                "tool_call_id": "v2",
            },
            {
                "tool": "edit_unit",
                "arguments": {
                    "path": "pkg/mod.py",
                    "operation": "replace",
                    "selector": "MyCls.run",
                    "new_source": "def run(self):\n    return 2\n",
                },
                "tool_call_id": "v3",
            },
        ]

        # str_replace_editor must be rejected when replaced by read_unit/edit_unit
        with pytest.raises(FormatError) as exc_unknown:
            parse_dual_tool_actions(
                [_fake_tc("str_replace_editor", {"command": "view", "path": "a.py"}, "v4")],
                allowed_tools=allowed,
            )
        assert "Unknown tool" in json.dumps(exc_unknown.value.messages)

        with pytest.raises(FormatError) as exc_src:
            parse_dual_tool_actions(
                [
                    _fake_tc(
                        "edit_unit",
                        {"path": "a.py", "operation": "replace", "selector": "fn"},
                        "v5",
                    )
                ],
                allowed_tools=allowed,
            )
        assert "new_source" in json.dumps(exc_src.value.messages)

        with pytest.raises(FormatError) as exc_range:
            parse_dual_tool_actions(
                [_fake_tc("read_unit", {"path": "a.py", "line_range": [10]}, "v6")],
                allowed_tools=allowed,
            )
        assert "line_range" in json.dumps(exc_range.value.messages)

    def test_end_to_end_rpc_visible_read_and_edit_unit(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        (repo / "pkg").mkdir(parents=True)
        src = (
            "class Calc:\n"
            "    def compute(self, x):\n"
            "        return x + 1\n\n"
            "    def helper(self):\n"
            "        return 0\n"
        )
        (repo / "pkg" / "calc.py").write_text(src, encoding="utf-8")
        bridge_dir = tmp_path / "bridge"

        # 1. read_unit by selector
        proc_r, _ = _run_client_with_worker(
            repo,
            bridge_dir,
            {"path": "pkg/calc.py", "selector": "Calc.compute"},
            mode="visible",
            tool="read_unit",
        )
        assert proc_r.returncode == 0
        assert "def compute(self, x):" in proc_r.stdout
        assert "def helper" not in proc_r.stdout

        # 2. edit_unit replace with auto-indent normalization
        proc_e, tel_e = _run_client_with_worker(
            repo,
            bridge_dir,
            {
                "path": "pkg/calc.py",
                "operation": "replace",
                "selector": "Calc.compute",
                "new_source": "def compute(self, x):\n    return x * 2",
            },
            mode="visible",
            tool="edit_unit",
        )
        assert proc_e.returncode == 0
        updated = (repo / "pkg" / "calc.py").read_text(encoding="utf-8")
        assert "return x * 2" in updated
        assert tel_e["edit_unit_calls"] == 1
        assert tel_e["applied"] == 1
        assert tel_e["changed"] == 1

        # 3. edit_unit compile gate rejection leaves file intact
        proc_bad, tel_bad = _run_client_with_worker(
            repo,
            tmp_path / "bridge_bad",
            {
                "path": "pkg/calc.py",
                "operation": "replace",
                "selector": "Calc.helper",
                "new_source": "def helper(self):\n    return (",
            },
            mode="visible",
            tool="edit_unit",
        )
        assert proc_bad.returncode == 1
        assert tel_bad["compile_gate_rejections"] == 1
        assert (repo / "pkg" / "calc.py").read_text(encoding="utf-8") == updated

        # 4. read_unit missing selector records selector_not_found
        proc_miss, tel_miss = _run_client_with_worker(
            repo,
            tmp_path / "bridge_miss",
            {"path": "pkg/calc.py", "selector": "Calc.nonexistent"},
            mode="visible",
            tool="read_unit",
        )
        assert proc_miss.returncode == 1
        assert tel_miss["selector_not_found"] == 1
