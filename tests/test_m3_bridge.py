"""Tests for the 4-arm tool contract in ``benchmarks/m3_bridge.py``,
``benchmarks/bridge/`` and ``benchmarks/mswea_bridge.py``.

Covers:
* identical system / instance prompts across all four arms,
* the upstream 10,000-char observation truncation,
* exact tool lists per arm (react / context / codestruct / full),
* neutral tool JSON schemas,
* worker dispatch for ``readCode`` / ``editCode`` / ``search_entity`` /
  ``traverse_graph`` (including argument validation and telemetry),
* the container client script (graph tools bypass path resolution).
"""

from __future__ import annotations

import base64
import json
import py_compile
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import pytest
from benchmarks.bridge import (
    CANONICAL_MODES,
    MODE_ALIASES,
    EditWorker,
    normalize_mode,
    write_container_client,
)
from benchmarks.bridge.container_client import EDITOR_CLIENT_SCRIPT as SCRIPT_SRC
from benchmarks.mswea_bridge import (
    CANONICAL_MODES as BRIDGE_CANONICAL_MODES,
)
from benchmarks.mswea_bridge import (
    EDITCODE_TOOL,
    READCODE_TOOL,
    SEARCH_ENTITY_TOOL,
    TRAVERSE_GRAPH_TOOL,
    UNIFIED_FORMAT_ERROR_TEMPLATE,
    UNIFIED_INSTANCE_TEMPLATE,
    UNIFIED_OBSERVATION_TEMPLATE,
    UNIFIED_SYSTEM_TEMPLATE,
    build_parser,
    build_unified_templates,
    parse_tool_actions,
    tools_for_mode,
)
from benchmarks.mswea_bridge import (
    MODE_ALIASES as BRIDGE_MODE_ALIASES,
)

ALL_MODES = list(CANONICAL_MODES) + list(MODE_ALIASES)

SAMPLE_PY = "class Foo:\n    def bar(self, x):\n        return x + 1\n\ndef baz():\n    return 42\n"


# ---------------------------------------------------------------------------
# Mode normalisation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", CANONICAL_MODES)
def test_normalize_mode_identity(mode: str) -> None:
    assert normalize_mode(mode) == mode


@pytest.mark.parametrize("legacy,canonical", list(MODE_ALIASES.items()))
def test_normalize_mode_aliases(legacy: str, canonical: str) -> None:
    assert normalize_mode(legacy) == canonical


def test_normalize_mode_rejects_unknown() -> None:
    assert normalize_mode("bogus") is None
    assert normalize_mode("") is None


# ---------------------------------------------------------------------------
# Identical unified prompts across all arms
# ---------------------------------------------------------------------------


def test_unified_templates_are_single_identity() -> None:
    """Every arm must expose byte-identical prompt templates."""
    templates = build_unified_templates()
    assert set(templates) == {
        "system_template",
        "instance_template",
        "observation_template",
        "format_error_template",
    }
    assert templates["system_template"] == UNIFIED_SYSTEM_TEMPLATE
    assert templates["instance_template"] == UNIFIED_INSTANCE_TEMPLATE
    assert templates["observation_template"] == UNIFIED_OBSERVATION_TEMPLATE
    assert templates["format_error_template"] == UNIFIED_FORMAT_ERROR_TEMPLATE


@pytest.mark.parametrize("mode", CANONICAL_MODES)
def test_system_prompt_identical_across_arms(mode: str) -> None:
    # The single template constant is shared by every arm.
    assert UNIFIED_SYSTEM_TEMPLATE == (
        "You are an autonomous software engineer solving a GitHub issue in a repository.\n"
        "Use the available tools to inspect the codebase, implement a fix, and verify it "
        "with tests.\n"
        "When your fix is complete and verified, run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` "
        "via bash."
    )


@pytest.mark.parametrize("mode", CANONICAL_MODES)
def test_instance_prompt_identical_and_neutral(mode: str) -> None:
    assert "{{task}}" in UNIFIED_INSTANCE_TEMPLATE
    assert "Do not modify test files to bypass tests." in UNIFIED_INSTANCE_TEMPLATE
    # Zero arm-specific coaching: no tool names are advertised.
    for name in ("search_entity", "traverse_graph", "readCode", "editCode"):
        assert name not in UNIFIED_INSTANCE_TEMPLATE
    for name in ("search_entity", "traverse_graph", "readCode", "editCode"):
        assert name not in UNIFIED_SYSTEM_TEMPLATE


# ---------------------------------------------------------------------------
# 10,000-char observation truncation
# ---------------------------------------------------------------------------


def test_observation_truncation_10k_head_and_tail() -> None:
    from jinja2 import Template

    tmpl = Template(UNIFIED_OBSERVATION_TEMPLATE)
    long_output = "A" * 10_000 + "B" * 10_000
    rendered = tmpl.render(output={"exception_info": None, "returncode": 0, "output": long_output})
    assert "The output was truncated (20000 chars)" in rendered
    # 10,000 - 10,000 = 0 chars elided (head 5k + tail 5k cover the whole 10k budget).
    assert "0 characters elided" in rendered
    assert "<output_head>" in rendered and "<output_tail>" in rendered
    assert "B" * 5_000 in rendered  # the tail is the last 5,000 chars
    assert "A" * 5_000 in rendered  # the head is the first 5,000 chars


def test_observation_short_passthrough() -> None:
    from jinja2 import Template

    tmpl = Template(UNIFIED_OBSERVATION_TEMPLATE)
    rendered = tmpl.render(output={"exception_info": None, "returncode": 2, "output": "boom"})
    assert "<returncode>2</returncode>" in rendered
    assert "<output>\nboom</output>" in rendered
    assert "elided" not in rendered


# ---------------------------------------------------------------------------
# Exact tool lists and schemas per arm
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("react", ["bash"]),
        ("context", ["bash", "search_entity", "traverse_graph"]),
        ("codestruct", ["bash", "readCode", "editCode"]),
        ("full", ["bash", "search_entity", "traverse_graph", "readCode", "editCode"]),
    ],
)
def test_tool_names_per_arm(mode: str, expected: list[str]) -> None:
    tools = tools_for_mode(mode)
    assert [t["function"]["name"] for t in tools] == expected
    assert all(t["type"] == "function" for t in tools)


@pytest.mark.parametrize("mode", CANONICAL_MODES)
def test_tool_schemas_are_neutral(mode: str) -> None:
    """Zero promotional / coaching language in any tool description."""
    text = json.dumps(tools_for_mode(mode)).lower()
    for word in ("best", "powerful", "easy", "smart", "helpful", "recommend", "try to"):
        assert word not in text


def test_bash_tool_matches_upstream_shape() -> None:
    fn = tools_for_mode("react")[0]["function"]
    assert fn["name"] == "bash"
    assert fn["parameters"]["required"] == ["command"]
    assert "command" in fn["parameters"]["properties"]


def test_search_entity_schema() -> None:
    fn = SEARCH_ENTITY_TOOL["function"]
    props = fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["query"]
    assert props["query"]["type"] == "string"
    assert props["limit"]["type"] == "integer"
    assert props["limit"].get("default") == 10


def test_traverse_graph_schema() -> None:
    fn = TRAVERSE_GRAPH_TOOL["function"]
    props = fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["entity"]
    assert props["direction"]["enum"] == ["both", "forward", "backward"]
    assert props["direction"]["default"] == "both"
    assert props["hops"]["enum"] == [1, 2]
    assert props["hops"]["default"] == 1
    assert props["relation_types"]["type"] == "array"
    assert props["relation_types"]["items"]["type"] == "string"


def test_readcode_schema() -> None:
    fn = READCODE_TOOL["function"]
    props = fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["path"]
    assert props["path"]["type"] == "string"
    assert props["selector"]["type"] == "string"
    assert props["start_line"]["type"] == "integer"
    assert props["end_line"]["type"] == "integer"


def test_editcode_schema() -> None:
    fn = EDITCODE_TOOL["function"]
    props = fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["path", "operation", "selector"]
    assert props["operation"]["enum"] == ["insert", "replace", "removal"]
    assert props["selector"]["type"] == "string"
    assert props["code"]["type"] == "string"


# ---------------------------------------------------------------------------
# parse_tool_actions (neutral validation + FormatError)
# ---------------------------------------------------------------------------


def _tc(name: str, arguments: str, tc_id: str = "call-1") -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(function=SimpleNamespace(name=name, arguments=arguments), id=tc_id)


def test_parse_bash_action() -> None:
    actions = parse_tool_actions([_tc("bash", '{"command": "ls"}')], allowed_tools=["bash"])
    assert actions[0]["tool"] == "bash"
    assert actions[0]["arguments"] == {"command": "ls"}


def test_parse_format_error_on_bad_json() -> None:
    from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

    with pytest.raises(FormatError):
        parse_tool_actions([_tc("bash", '{"command": "ls"')])


def test_parse_rejects_unknown_tool_for_arm() -> None:
    from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

    # A codestruct arm must not accept graph tools.
    with pytest.raises(FormatError):
        parse_tool_actions(
            [_tc("search_entity", '{"query": "x"}')],
            allowed_tools=["bash", "readCode", "editCode"],
        )


@pytest.mark.parametrize(
    ("name", "args", "should_fail"),
    [
        ("search_entity", '{"query": ""}', True),
        ("search_entity", '{"query": "Foo"}', False),
        ("search_entity", '{"query": "Foo", "limit": "ten"}', True),
        ("traverse_graph", '{"entity": ""}', True),
        ("traverse_graph", '{"entity": "Foo", "hops": 3}', True),
        ("traverse_graph", '{"entity": "Foo", "direction": "sideways"}', True),
        ("traverse_graph", '{"entity": "Foo", "hops": 2, "direction": "forward"}', False),
        ("readCode", '{"path": ""}', True),
        ("readCode", '{"path": "a/b.py"}', False),
        ("editCode", '{"path": "a.py", "operation": "delete"}', True),
        ("editCode", '{"path": "a.py", "operation": "replace", "selector": ""}', True),
        (
            "editCode",
            '{"path": "a.py", "operation": "replace", "selector": "Foo", "code": "x"}',
            False,
        ),
        ("bash", '{"command": ""}', True),
    ],
)
def test_parse_argument_validation(name: str, args: str, should_fail: bool) -> None:
    from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

    if should_fail:
        with pytest.raises(FormatError):
            parse_tool_actions([_tc(name, args)], allowed_tools=[name])
    else:
        actions = parse_tool_actions([_tc(name, args)], allowed_tools=[name])
        assert actions[0]["tool"] == name


# ---------------------------------------------------------------------------
# Container client script
# ---------------------------------------------------------------------------


def test_editor_client_script_compiles() -> None:
    compile(SCRIPT_SRC, "editor_client.py", "exec")


def test_editor_client_handles_graph_tools_without_path() -> None:
    assert "search_entity" in SCRIPT_SRC
    assert "traverse_graph" in SCRIPT_SRC
    # Graph tools must be forwarded without a path / file staging.
    assert "_GRAPH_TOOLS" in SCRIPT_SRC
    # File tools need path resolution.
    assert "_resolve_repo_path" in SCRIPT_SRC


def test_write_container_client_roundtrip(tmp_path: Path) -> None:
    out = write_container_client(tmp_path / "client.py")
    assert out.is_file()
    if sys.platform != "win32":  # NTFS does not report POSIX executable bits
        assert out.stat().st_mode & 0o755 == 0o755
    # LF line endings only.
    raw = out.read_bytes()
    assert b"\r\n" not in raw
    # Must be importable as a module.
    py_compile.compile(str(out), doraise=True)


def test_editor_client_executes_end_to_end(tmp_path: Path) -> None:
    """Smoke-test the generated client against a live in-process host worker."""
    import threading
    import time

    bridge_dir = tmp_path / "bridge"
    worker = EditWorker(bridge_dir, mode="codestruct")

    stop = threading.Event()

    def _serve():
        while not stop.is_set():
            worker.process_once()
            time.sleep(0.01)

    t = threading.Thread(target=_serve, daemon=True)
    t.start()

    client_path = tmp_path / "client.py"
    write_container_client(client_path)

    # Set up a target file so path resolution succeeds.
    (tmp_path / "a.py").write_text("def foo():\n    return 0\n")

    runner_src = f"""
import base64
import json
import os
import subprocess
import sys

args = {{"path": "a.py", "operation": "replace", "selector": "foo",
        "code": "def foo():\\n    return 1"}}
b64 = base64.b64encode(json.dumps(args).encode()).decode()
env = dict(os.environ)
env["PW_BRIDGE_DIR"] = {str(bridge_dir)!r}
env["PW_REPO_ROOT"] = {str(tmp_path)!r}
p = subprocess.run(
    [sys.executable, {str(client_path)!r}, "--tool", "editCode",
     "--payload-b64", b64],
    env=env,
    capture_output=True,
    text=True,
    timeout=60,
)
print("RC=" + str(p.returncode) + "|OUT:" + p.stdout[:200] + "|ERR:" + p.stderr[:400])
"""
    runner_path = tmp_path / "runner.py"
    runner_path.write_text(runner_src, encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(runner_path)],
        capture_output=True,
        text=True,
        timeout=90,
    )
    stop.set()
    t.join(timeout=5)
    assert res.returncode == 0, f"runner failed: {res.stderr}"
    assert "RC=0|OUT:" in res.stdout, f"stdout={res.stdout} stderr={res.stderr}"
    # The file should have been edited by the client writing the staged bytes back.
    assert "return 1" in (tmp_path / "a.py").read_text()


def _run_container_client(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_root: Path,
    tool: str,
    tool_args: dict[str, Any],
) -> tuple[int, list[dict[str, Any]], list[str]]:
    """Run the generated client with ``_rpc_call`` replaced by a capture stub.

    Returns ``(returncode, sent_payloads, printed_output)`` where
    ``sent_payloads`` is the list of payloads the client would forward over the
    bridge (empty if the client rejected the path before sending anything).
    Running the client in-process with ``_rpc_call`` captured makes the path
    normalisation fully deterministic — no live worker, no filesystem polling.
    """
    import sys as _sys
    import types as _types

    module_src = SCRIPT_SRC
    client_path = tmp_path / "editor_client_under_test.py"
    client_mod = _types.ModuleType("pw_editor_client_under_test")
    client_mod.__dict__["__file__"] = str(client_path)
    exec(compile(module_src, str(client_path), "exec"), client_mod.__dict__)

    sent: list[dict[str, Any]] = []
    orig_stdout = _sys.stdout

    def _capture_rpc(bridge_dir, payload, timeout_s=60.0):
        sent.append(payload)
        # Return an "applied" edit response so the client's post-logic runs and
        # exercises the full code path (staged write-back is a no-op in-memory).
        return {
            "id": payload.get("id"),
            "ok": True,
            "command": payload.get("command", ""),
            "path": payload.get("path", ""),
            "output": "",
            "changed": False,
            "applied": False,
            "gate_rejected": False,
            "structural_rejected": False,
            "error_kind": None,
            "match_strategy": None,
            "touched_nodes": [],
            "post_nodes": [],
            "diff": "",
            "modified_b64": None,
        }

    client_mod.__dict__["_rpc_call"] = _capture_rpc
    client_mod.__dict__["_atomic_write_bytes"] = lambda _path, _data: None

    bridge_dir = tmp_path / "bridge"
    (bridge_dir / "requests").mkdir(parents=True, exist_ok=True)
    (bridge_dir / "responses").mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("PW_BRIDGE_DIR", str(bridge_dir))
    monkeypatch.setenv("PW_REPO_ROOT", str(repo_root))

    b64 = base64.b64encode(json.dumps(tool_args).encode("ascii")).decode("ascii")

    import io as _io

    buf = _io.StringIO()
    _sys.stdout = buf
    try:
        rc = client_mod.main(["--tool", tool, "--payload-b64", b64])
    finally:
        _sys.stdout = orig_stdout

    return rc, sent, [s for s in buf.getvalue().splitlines() if s]


def test_client_absolute_path_in_repo_root_becomes_relative(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """In-root absolute path (``/testbed/pkg/mod.py``) → clean ``pkg/mod.py``."""
    repo_root = tmp_path / "testbed"
    (repo_root / "pkg").mkdir(parents=True)
    (repo_root / "pkg" / "mod.py").write_text("X = 1\n")
    rc, sent, _printed = _run_container_client(
        monkeypatch,
        tmp_path,
        repo_root,
        "readCode",
        {"path": str(repo_root / "pkg" / "mod.py")},
    )
    assert rc == 0
    assert len(sent) == 1, "in-root absolute path must produce exactly one RPC"
    payload = sent[0]
    # The worker-facing ``path`` (read first) and ``rel_path`` are both relative.
    assert payload["path"] == "pkg/mod.py"
    assert payload["rel_path"] == "pkg/mod.py"
    # The forwarded ``args`` sub-dict must carry the normalized path too, since
    # ``handle_request`` prefers ``args.get("path")`` over the top-level keys.
    assert payload["args"]["path"] == "pkg/mod.py"


def test_client_absolute_path_outside_repo_root_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Out-of-root absolute path (``/etc/passwd``) → rejected before any RPC."""
    repo_root = tmp_path / "testbed"
    repo_root.mkdir(parents=True)
    rc, sent, printed = _run_container_client(
        monkeypatch, tmp_path, repo_root, "readCode", {"path": "/etc/passwd"}
    )
    assert rc != 0
    assert sent == [], "client must not send out-of-root paths over the bridge"
    assert any("invalid path" in line for line in printed)


def test_client_dotdot_escape_rejected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """``..`` escapes (even when anchored in-root) → rejected before any RPC."""
    repo_root = tmp_path / "testbed"
    (repo_root / "pkg").mkdir(parents=True)
    (repo_root / "pkg" / "mod.py").write_text("X = 1\n")
    rc, sent, printed = _run_container_client(
        monkeypatch,
        tmp_path,
        repo_root,
        "readCode",
        {"path": str(repo_root / "pkg" / ".." / ".." / "secret.py")},
    )
    assert rc != 0
    assert sent == [], "client must not send `..` escapes over the bridge"
    assert any("invalid path" in line for line in printed)


# ---------------------------------------------------------------------------
# Worker dispatch — CodeStruct (readCode / editCode)
# ---------------------------------------------------------------------------


def _stage_file_request(rel_path: str, content: str, **extra: Any) -> dict[str, Any]:
    b64 = base64.b64encode(content.encode()).decode()
    payload: dict[str, Any] = {
        "id": "abc123",
        "path": rel_path,
        "rel_path": rel_path,
        "is_dir": False,
        "file_b64": b64,
    }
    payload.update(extra)
    return payload


def test_worker_read_code(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    payload = _stage_file_request("a.py", SAMPLE_PY)
    payload["tool"] = "readCode"
    payload["args"] = {"path": "a.py"}
    res = worker.handle_request(payload)
    assert res["ok"] is True
    assert "def baz" in res["output"]
    assert "modified_b64" not in res or res.get("modified_b64") is None


def test_worker_read_code_selector(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    # For a small file, readCode returns the full numbered contents; the
    # selector narrows the result only for large (structural) files.
    payload = _stage_file_request("a.py", SAMPLE_PY)
    payload["tool"] = "readCode"
    payload["args"] = {"path": "a.py", "selector": "Foo.bar"}
    res = worker.handle_request(payload)
    assert res["ok"] is True
    assert "def bar" in res["output"]
    assert "Contents of a.py" in res["output"]


def test_worker_edit_code_replace(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    payload = _stage_file_request("a.py", SAMPLE_PY)
    payload["tool"] = "editCode"
    payload["args"] = {
        "path": "a.py",
        "operation": "replace",
        "selector": "Foo.bar",
        "code": "def bar(self, x):\n        return x + 100",
    }
    res = worker.handle_request(payload)
    assert res["ok"] is True
    assert res["applied"] is True
    assert res["modified_b64"] is not None
    new_src = base64.b64decode(res["modified_b64"]).decode()
    assert "x + 100" in new_src


def test_worker_edit_code_removal(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    src = (
        "class Foo:\n"
        "    def bar(self, x):\n"
        "        return x + 1\n"
        "    def baz(self):\n"
        "        return 42\n"
    )
    payload = _stage_file_request("a.py", src)
    payload["tool"] = "editCode"
    payload["args"] = {
        "path": "a.py",
        "operation": "removal",
        "selector": "Foo.bar",
    }
    res = worker.handle_request(payload)
    assert res["ok"] is True
    new_src = base64.b64decode(res["modified_b64"]).decode()
    assert "def bar" not in new_src
    assert "def baz" in new_src


def test_worker_edit_code_bad_operation_rejected(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    payload = _stage_file_request("a.py", SAMPLE_PY)
    payload["tool"] = "editCode"
    payload["args"] = {"path": "a.py", "operation": "delete", "selector": "Foo"}
    res = worker.handle_request(payload)
    assert res["ok"] is False
    assert worker.telemetry["edit_syntax_rejections"] >= 0  # telemetry key exists


def test_worker_read_code_missing_path(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    res = worker.handle_request({"id": "x", "tool": "readCode", "args": {}})
    assert res["ok"] is False
    assert res["error_kind"] == "invalid_path"


def test_worker_path_traversal_rejected(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    payload = _stage_file_request("../evil.py", "x")
    payload["tool"] = "readCode"
    payload["args"] = {"path": "../evil.py"}
    res = worker.handle_request(payload)
    assert res["ok"] is False
    assert res["error_kind"] == "invalid_path"


# ---------------------------------------------------------------------------
# Worker dispatch — M2 retrieval graph tools (search_entity / traverse_graph)
# ---------------------------------------------------------------------------


@pytest.fixture()
def tiny_repo(tmp_path: Path) -> Path:
    """A tiny repo that :meth:`EntityIndex.from_repo` can index."""
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "a.py").write_text(SAMPLE_PY, encoding="utf-8")
    (repo / "pkg" / "b.py").write_text(
        "from .a import Foo\n\n\ndef caller():\n    return Foo().bar(1)\n",
        encoding="utf-8",
    )
    return repo


def test_worker_search_entity_roundtrip(tmp_path: Path, tiny_repo: Path) -> None:
    worker = EditWorker(tmp_path, mode="context", repo_root=tiny_repo)
    res = worker.handle_request({"id": "g1", "tool": "search_entity", "args": {"query": "Foo"}})
    assert res["tool"] == "search_entity"
    assert res["ok"] is True
    assert res["error"] is None
    assert isinstance(res["items"], list)
    assert "search_entity" in worker.telemetry["tool_calls_by_name"]


def test_worker_search_entity_requires_index_in_context_mode(tmp_path: Path) -> None:
    """context mode without a repo root cannot serve graph tools."""
    worker = EditWorker(tmp_path, mode="context")
    res = worker.handle_request({"id": "g2", "tool": "search_entity", "args": {"query": "Foo"}})
    assert res["ok"] is False
    assert "graph tools unavailable" in (res.get("error") or "")


def test_worker_traverse_graph_roundtrip(tmp_path: Path, tiny_repo: Path) -> None:
    worker = EditWorker(tmp_path, mode="full", repo_root=tiny_repo)
    res = worker.handle_request(
        {"id": "g3", "tool": "traverse_graph", "args": {"entity": "Foo", "hops": 1}}
    )
    assert res["tool"] == "traverse_graph"
    assert res["ok"] is True
    assert isinstance(res["items"], list)


def test_worker_graph_build_telemetry_recorded(tmp_path: Path, tiny_repo: Path) -> None:
    worker = EditWorker(tmp_path, mode="context", repo_root=tiny_repo)
    assert worker.telemetry["graph_build_s"] is not None
    assert worker.telemetry["graph_build_s"] >= 0.0


def test_worker_react_mode_does_not_serve_graph(tmp_path: Path, tiny_repo: Path) -> None:
    """react mode only advertises bash; the host worker has no graph index."""
    worker = EditWorker(tmp_path, mode="react", repo_root=tiny_repo)
    # No EntityIndex is built in react mode.
    assert worker._entity_index is None
    res = worker.handle_request({"id": "g4", "tool": "search_entity", "args": {"query": "Foo"}})
    assert res["ok"] is False


# ---------------------------------------------------------------------------
# Worker telemetry accounting
# ---------------------------------------------------------------------------


def test_tool_calls_by_name_counts(tmp_path: Path, tiny_repo: Path) -> None:
    worker = EditWorker(tmp_path, mode="full", repo_root=tiny_repo)
    worker.handle_request(
        {"id": "t1", "tool": "readCode", "args": {"path": "x.py", "file_b64": ""}}
    )
    payload = _stage_file_request("a.py", SAMPLE_PY)
    payload["tool"] = "editCode"
    payload["args"] = {
        "path": "a.py",
        "operation": "replace",
        "selector": "Foo.bar",
        "code": "def bar(self, x):\n        return x + 1",
    }
    worker.handle_request(payload)
    worker.handle_request({"id": "t2", "tool": "search_entity", "args": {"query": "Foo"}})
    counts = worker.telemetry["tool_calls_by_name"]
    assert counts.get("readCode") == 1
    assert counts.get("editCode") == 1
    assert counts.get("search_entity") == 1


def test_worker_process_once_writes_response(tmp_path: Path, tiny_repo: Path) -> None:
    worker = EditWorker(tmp_path, mode="full", repo_root=tiny_repo)
    (worker.req_dir / "0001.json").write_text(
        json.dumps({"id": "r1", "tool": "search_entity", "args": {"query": "Foo"}}),
        encoding="utf-8",
    )
    handled = worker.process_once()
    assert handled == 1
    resp = json.loads((worker.resp_dir / "r1.json").read_text())
    assert resp["ok"] is True


def test_worker_wall_time_and_edit_syntax_telemetry_keys(tmp_path: Path) -> None:
    worker = EditWorker(tmp_path, mode="codestruct")
    tel = worker.telemetry
    assert tel["tool_calls_by_name"] == {}
    assert tel["edit_syntax_rejections"] == 0
    assert tel["graph_build_s"] is None
    assert tel["wall_time_s"] is None


# ---------------------------------------------------------------------------
# CLI wiring
# ---------------------------------------------------------------------------


def test_m3_bridge_serve_parser_accepts_repo_root() -> None:
    from benchmarks.m3_bridge import build_parser as build_m3_parser

    parsed = build_m3_parser().parse_args(
        ["serve", "--bridge-dir", "/tmp/x", "--mode", "context", "--repo-root", "/tmp/y"]
    )
    assert parsed.mode == "context"
    assert parsed.repo_root == Path("/tmp/y")
    assert parsed.subcmd == "serve"


def test_m3_bridge_serve_parser_rejects_bad_mode() -> None:
    import pytest as _pytest
    from benchmarks.m3_bridge import build_parser as build_m3_parser

    with _pytest.raises(SystemExit):
        build_m3_parser().parse_args(["serve", "--bridge-dir", "/tmp/x", "--mode", "nonsense"])


def test_mswea_bridge_parser_editor_mode_alias() -> None:
    # Frozen dual-tool harness passes --editor-mode; canonical names must be accepted.
    parsed = build_parser().parse_args(
        [
            "--image",
            "img",
            "--instruction-file",
            "/tmp/i.md",
            "--out",
            "/tmp/o.json",
            "--editor-mode",
            "structured",
        ]
    )
    assert parsed.editor_mode == "structured"
    assert parsed.mode is None  # --mode not provided; --editor-mode will resolve it


def test_mswea_bridge_parser_mode_wins() -> None:
    parsed = build_parser().parse_args(
        [
            "--image",
            "img",
            "--instruction-file",
            "/tmp/i.md",
            "--out",
            "/tmp/o.json",
            "--mode",
            "full",
            "--editor-mode",
            "literal",
        ]
    )
    assert parsed.mode == "full"
    assert parsed.editor_mode == "literal"


def test_mswea_bridge_normalization_consistency() -> None:
    """The bridge and worker must map legacy aliases to the same canonical arms."""
    assert BRIDGE_CANONICAL_MODES == CANONICAL_MODES
    for legacy, canonical in BRIDGE_MODE_ALIASES.items():
        assert normalize_mode(legacy) == canonical


def test_normalize_helper_matches_mswea_bridge() -> None:
    from benchmarks.mswea_bridge import normalize_mode as bridge_normalize

    for mode in ALL_MODES:
        assert bridge_normalize(mode) == normalize_mode(mode)
    assert bridge_normalize("nope") is None


# ---------------------------------------------------------------------------
# Bug 1 regression: top-level "command" on bash actions
# ---------------------------------------------------------------------------


def test_parse_bash_action_includes_top_level_command() -> None:
    """parse_tool_actions must emit a top-level 'command' for bash actions so
    DockerEnvironment.execute can find it (Bug 1)."""
    actions = parse_tool_actions(
        [_tc("bash", '{"command": "echo hello"}')],
        allowed_tools=["bash"],
    )
    action = actions[0]
    assert action["tool"] == "bash"
    assert action["arguments"] == {"command": "echo hello"}
    # THE KEY FIX: top-level "command" must equal arguments["command"].
    assert action["command"] == "echo hello"


def test_parse_non_bash_action_has_no_bogus_command() -> None:
    """Non-bash tools (search_entity etc.) must NOT get a synthetic top-level 'command'."""
    actions = parse_tool_actions(
        [_tc("search_entity", '{"query": "Foo"}')],
        allowed_tools=["search_entity"],
    )
    # search_entity uses arguments["query"], not a bash command.
    assert "command" not in actions[0]


def test_executable_command_bash_passthrough() -> None:
    """_executable_command returns the original command string for bash actions."""
    from benchmarks.mswea_bridge import _executable_command

    action = {
        "tool": "bash",
        "arguments": {"command": "echo REAL"},
        "tool_call_id": "t1",
        "command": "echo REAL",
    }
    cmd = _executable_command(action, forwarded_tools=frozenset({"search_entity"}))
    assert cmd == "echo REAL"


def test_executable_command_search_entity_rpc() -> None:
    """_executable_command wraps search_entity in a /pw/editor_client.py invocation."""
    from benchmarks.mswea_bridge import _executable_command

    action = {
        "tool": "search_entity",
        "arguments": {"query": "Foo"},
        "tool_call_id": "t2",
    }
    forwarded = frozenset({"search_entity", "traverse_graph", "readCode", "editCode"})
    cmd = _executable_command(action, forwarded_tools=forwarded)
    assert "editor_client.py" in cmd
    assert "--tool search_entity" in cmd
    import base64

    payload = base64.b64encode(json.dumps({"query": "Foo"}).encode()).decode("ascii")
    assert payload in cmd


@pytest.mark.parametrize(
    ("tool", "args", "needle"),
    [
        ("search_entity", {"query": "Foo"}, "--tool search_entity"),
        ("traverse_graph", {"entity": "Foo"}, "--tool traverse_graph"),
        ("readCode", {"path": "a/b.py"}, "--tool readCode"),
        (
            "editCode",
            {"path": "a.py", "operation": "replace", "selector": "Foo", "code": "x"},
            "--tool editCode",
        ),
    ],
)
def test_executable_command_all_forwarded_tools(tool: str, args: dict, needle: str) -> None:
    """Every forwarded 4-arm tool produces a /pw/editor_client.py RPC command."""
    from benchmarks.mswea_bridge import _executable_command

    action = {"tool": tool, "arguments": args, "tool_call_id": "t3"}
    forwarded = frozenset({"search_entity", "traverse_graph", "readCode", "editCode"})
    cmd = _executable_command(action, forwarded_tools=forwarded)
    assert needle in cmd


# ---------------------------------------------------------------------------
# Bug 1 regression: ToolEnvironment.execute forwards top-level command
# ---------------------------------------------------------------------------


def _make_tool_env(mode: str, tool_env_cls: type) -> Any:
    """Construct a ToolEnvironment without starting a real Docker container."""
    from minisweagent.environments.docker import DockerEnvironment

    orig_start = DockerEnvironment._start_container
    DockerEnvironment._start_container = lambda self: None  # type: ignore[assignment]
    try:
        return tool_env_cls(
            image="python:3.12-slim",
            cwd="/",
            interpreter=["bash", "-c"],
            timeout=30,
            run_args=["--rm"],
        )
    finally:
        DockerEnvironment._start_container = orig_start  # type: ignore[assignment]


def test_tool_environment_execute_bash_real_command() -> None:
    """ToolEnvironment.execute must forward a non-empty top-level 'command' to
    DockerEnvironment.execute for bash actions (Bug 1)."""
    from benchmarks.mswea_bridge import _build_tool_classes
    from minisweagent.environments.docker import DockerEnvironment

    _, ToolEnvironment = _build_tool_classes("react")

    received: list[dict] = []

    def fake_execute(self, action, cwd="", *, timeout=None):
        received.append(action)
        return {"output": "ok", "returncode": 0, "exception_info": ""}

    orig_start = DockerEnvironment._start_container
    orig_exec = DockerEnvironment.execute
    DockerEnvironment._start_container = lambda self: None
    DockerEnvironment.execute = fake_execute
    try:
        env = _make_tool_env("react", ToolEnvironment)
        action = {
            "tool": "bash",
            "arguments": {"command": "echo REAL"},
            "tool_call_id": "t1",
            "command": "echo REAL",
        }
        result = env.execute(action)
    finally:
        DockerEnvironment._start_container = orig_start
        DockerEnvironment.execute = orig_exec

    assert len(received) == 1
    # THE KEY ASSERTION: the forwarded action carries a non-empty top-level command.
    assert received[0].get("command") == "echo REAL"
    assert result["output"] == "ok"


def test_tool_environment_execute_forwarded_tool() -> None:
    """ToolEnvironment.execute wraps forwarded tools in a /pw/editor_client.py RPC."""
    from benchmarks.mswea_bridge import _build_tool_classes
    from minisweagent.environments.docker import DockerEnvironment

    _, ToolEnvironment = _build_tool_classes("full")

    received: list[dict] = []

    def fake_execute(self, action, cwd="", *, timeout=None):
        received.append(action)
        return {"output": "tool-result", "returncode": 0, "exception_info": ""}

    orig_start = DockerEnvironment._start_container
    orig_exec = DockerEnvironment.execute
    DockerEnvironment._start_container = lambda self: None
    DockerEnvironment.execute = fake_execute
    try:
        env = _make_tool_env("full", ToolEnvironment)
        action = {
            "tool": "search_entity",
            "arguments": {"query": "Foo"},
            "tool_call_id": "t2",
        }
        result = env.execute(action)
    finally:
        DockerEnvironment._start_container = orig_start
        DockerEnvironment.execute = orig_exec

    assert len(received) == 1
    cmd = received[0].get("command", "")
    assert "editor_client.py" in cmd
    assert "--tool search_entity" in cmd
    assert result["output"] == "tool-result"


# ---------------------------------------------------------------------------
# Bug 2 regression: run_bridge fails loud for context/full without repo_root
# ---------------------------------------------------------------------------


def test_run_bridge_context_without_repo_root_fails_loud(tmp_path: Path) -> None:
    """A context arm must fail loudly if --repo-root is not provided (Bug 2)."""
    import benchmarks.mswea_bridge as bridge_mod

    (tmp_path / "i.md").write_text("Fix something", encoding="utf-8")
    args = bridge_mod.build_parser().parse_args(
        [
            "--image",
            "python:3.12-slim",
            "--instruction-file",
            str(tmp_path / "i.md"),
            "--out",
            str(tmp_path / "o.json"),
            "--mode",
            "context",
            # NO --repo-root
        ]
    )

    with pytest.raises(ValueError, match=r"repo-root|EntityIndex|repository index"):
        bridge_mod.run_bridge(args)


def test_run_bridge_full_without_repo_root_fails_loud(tmp_path: Path) -> None:
    """A full arm must fail loudly if --repo-root is not provided (Bug 2)."""
    import benchmarks.mswea_bridge as bridge_mod

    (tmp_path / "i.md").write_text("Fix something", encoding="utf-8")
    args = bridge_mod.build_parser().parse_args(
        [
            "--image",
            "python:3.12-slim",
            "--instruction-file",
            str(tmp_path / "i.md"),
            "--out",
            str(tmp_path / "o.json"),
            "--mode",
            "full",
            # NO --repo-root
        ]
    )

    with pytest.raises(ValueError, match=r"repo-root|EntityIndex|repository index"):
        bridge_mod.run_bridge(args)


def test_run_bridge_context_with_missing_repo_root_fails_loud(tmp_path: Path) -> None:
    """A context arm with a non-existent --repo-root must fail loudly (Bug 2)."""
    import benchmarks.mswea_bridge as bridge_mod

    (tmp_path / "i.md").write_text("Fix something", encoding="utf-8")
    missing = tmp_path / "does-not-exist"
    args = bridge_mod.build_parser().parse_args(
        [
            "--image",
            "python:3.12-slim",
            "--instruction-file",
            str(tmp_path / "i.md"),
            "--out",
            str(tmp_path / "o.json"),
            "--mode",
            "context",
            "--repo-root",
            str(missing),
        ]
    )

    with pytest.raises(ValueError, match=r"repo-root|EntityIndex|repository index"):
        bridge_mod.run_bridge(args)


# ---------------------------------------------------------------------------
# Bug 1+2 end-to-end smoke: all 5 tools return real output via real Docker
# ---------------------------------------------------------------------------


def test_e2e_smoke_all_tools_real_docker(tmp_path: Path) -> None:
    """End-to-end smoke test: all 5 tools (bash, search_entity, traverse_graph,
    readCode, editCode) return non-empty real output through the real Docker
    environment and the real worker.

    Uses python:3.12-slim (no LLM needed). Skipped if Docker is unavailable.
    """
    import shutil
    import subprocess

    from benchmarks.bridge import write_container_client

    docker_bin = shutil.which("docker")
    if docker_bin is None:
        pytest.skip("docker not available")

    # 1. Create a tiny repo for the graph tools
    repo_dir = tmp_path / "tiny_repo"
    (repo_dir / "pkg").mkdir(parents=True)
    (repo_dir / "pkg" / "a.py").write_text(
        "class Foo:\n    def bar(self, x):\n        return x + 1\n",
        encoding="utf-8",
    )
    (repo_dir / "pkg" / "b.py").write_text(
        "from .a import Foo\n\ndef caller():\n    return Foo().bar(1)\n",
        encoding="utf-8",
    )

    # 2. Create the bridge directory with the container client
    bridge_dir = tmp_path / "bridge"
    bridge_dir.mkdir()
    (bridge_dir / "requests").mkdir()
    (bridge_dir / "responses").mkdir()
    write_container_client(bridge_dir / "editor_client.py")

    # 3. Start the host worker
    pw_root = Path(__file__).resolve().parents[1]
    import tempfile as _tempfile

    worker_log = _tempfile.NamedTemporaryFile(prefix="pw-e2e-worker-", suffix=".log", delete=False)
    worker_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "benchmarks.m3_bridge",
            "serve",
            "--bridge-dir",
            str(bridge_dir),
            "--mode",
            "full",
            "--repo-root",
            str(repo_dir),
        ],
        cwd=str(pw_root),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=worker_log,
        text=True,
    )

    # Wait for worker to be ready
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if (bridge_dir / "worker.ready").is_file():
            break
        if worker_proc.poll() is not None:
            worker_log.close()
            stderr_text = Path(worker_log.name).read_text(encoding="utf-8", errors="replace")
            raise RuntimeError(f"Worker exited before becoming ready.\nSTDERR:\n{stderr_text}")
        time.sleep(0.05)
    if not (bridge_dir / "worker.ready").is_file():
        worker_proc.kill()
        worker_log.close()
        stderr_text = Path(worker_log.name).read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"Worker did not become ready in time.\nSTDERR:\n{stderr_text}")

    try:
        # 4. Start a real Docker container with the bridge dir mounted at /pw and
        #    the tiny repo mounted at /repo (PW_REPO_ROOT points at it so
        #    readCode/editCode resolve paths correctly).
        container_id = subprocess.run(
            [
                docker_bin,
                "run",
                "-d",
                "--rm",
                "--name",
                f"pw-e2e-smoke-{uuid.uuid4().hex[:6]}",
                "-v",
                f"{bridge_dir}:/pw",
                "-v",
                f"{repo_dir}:/repo",
                "-e",
                "PW_BRIDGE_DIR=/pw",
                "-e",
                "PW_REPO_ROOT=/repo",
                "python:3.12-slim",
                "sleep",
                "120",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        def docker_exec(cmd: str) -> str:
            result = subprocess.run(
                [docker_bin, "exec", container_id, "bash", "-c", cmd],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return (result.stdout + result.stderr).strip()

        try:
            # --- bash: should return real output, not empty string (Bug 1) ---
            out = docker_exec("echo HELLO_FROM_BASH")
            assert "HELLO_FROM_BASH" in out, f"bash returned wrong output: {out!r}"

            # --- search_entity: non-empty output via /pw/editor_client.py ---
            import base64 as b64

            payload = b64.b64encode(json.dumps({"query": "Foo"}).encode("utf-8")).decode("ascii")
            out = docker_exec(
                f"python3 /pw/editor_client.py --tool search_entity --payload-b64 '{payload}'"
            )
            assert len(out) > 0, "search_entity returned empty output"
            assert "Foo" in out, f"search_entity output doesn't mention Foo: {out!r}"

            # --- traverse_graph ---
            payload = b64.b64encode(
                json.dumps({"entity": "Foo", "hops": 1}).encode("utf-8")
            ).decode("ascii")
            out = docker_exec(
                f"python3 /pw/editor_client.py --tool traverse_graph --payload-b64 '{payload}'"
            )
            assert len(out) > 0, "traverse_graph returned empty output"
            assert "Foo" in out, f"traverse_graph output doesn't mention Foo: {out!r}"

            # --- readCode ---
            payload = b64.b64encode(json.dumps({"path": "pkg/a.py"}).encode("utf-8")).decode(
                "ascii"
            )
            out = docker_exec(
                f"python3 /pw/editor_client.py --tool readCode --payload-b64 '{payload}'"
            )
            assert len(out) > 0, "readCode returned empty output"
            assert "class Foo" in out, f"readCode output doesn't show class Foo: {out!r}"

            # --- editCode ---
            payload = b64.b64encode(
                json.dumps(
                    {
                        "path": "pkg/a.py",
                        "operation": "replace",
                        "selector": "Foo.bar",
                        "code": "def bar(self, x):\n        return x * 2",
                    }
                ).encode("utf-8")
            ).decode("ascii")
            out = docker_exec(
                f"python3 /pw/editor_client.py --tool editCode --payload-b64 '{payload}'"
            )
            assert len(out) > 0, "editCode returned empty output"

        finally:
            subprocess.run(
                [docker_bin, "rm", "-f", container_id],
                capture_output=True,
                timeout=10,
                check=False,
            )
    finally:
        # Shutdown the worker
        (bridge_dir / "shutdown").write_text("", encoding="utf-8")
        worker_proc.wait(timeout=15)
        worker_proc.kill()  # force cleanup
