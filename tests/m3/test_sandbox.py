"""Unit and live Docker integration tests for the M3 sandbox."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from patchwork.m1_graph import build_graph
from patchwork.m3_editing import (
    DEFAULT_SANDBOX_IMAGE,
    EditInstruction,
    SandboxOutcome,
    ensure_sandbox_image,
    is_docker_available,
    mutate,
    run_sandbox,
)
from patchwork.m3_editing.sandbox import (
    build_docker_command,
    classify_outcome,
    parse_pytest_counts,
)

# ---------------------------------------------------------------------------
# Offline unit tests (no Docker daemon calls)
# ---------------------------------------------------------------------------


def test_run_sandbox_unavailable_docker_returns_unavailable(tmp_path: Path) -> None:
    outcome = run_sandbox(
        tmp_path,
        docker_available_fn=lambda: (False, "docker daemon not running"),
    )
    assert outcome == SandboxOutcome(
        status="unavailable",
        pass_count=0,
        fail_count=0,
        failure_summary="docker daemon not running",
        exit_code=None,
        duration_s=0.0,
        stdout="",
        stderr="",
    )
    assert outcome.to_dict()["status"] == "unavailable"


def test_build_docker_command_flags(tmp_path: Path) -> None:
    cmd = build_docker_command(
        tmp_path,
        ("pytest", "-q", "tests/test_app.py"),
        image="patchwork-sandbox:final1",
        memory_limit="2g",
        cpus=1.5,
        network_disabled=True,
        container_name="sbx-test",
        has_patch=True,
        docker_bin="docker",
    )
    assert cmd[:5] == ["docker", "run", "--rm", "--name", "sbx-test"]
    assert "-i" in cmd
    assert "--network" in cmd and cmd[cmd.index("--network") + 1] == "none"
    assert "--memory" in cmd and cmd[cmd.index("--memory") + 1] == "2g"
    assert "--cpus" in cmd and cmd[cmd.index("--cpus") + 1] == "1.5"
    assert "TMPDIR=/tmp" in cmd
    assert "PATCHWORK_APPLY_PATCH=1" in cmd
    assert f"{tmp_path.resolve()}:/src_ro:ro" in cmd

    cmd_net = build_docker_command(tmp_path, "pytest -q", network_disabled=False, has_patch=False)
    assert "--network" not in cmd_net
    assert "-i" not in cmd_net
    assert "PATCHWORK_APPLY_PATCH=1" not in cmd_net


def test_parse_pytest_counts_and_classify_outcome() -> None:
    assert parse_pytest_counts("3 passed in 0.12s\n") == (3, 0)
    assert parse_pytest_counts("=== 1 failed, 2 passed, 1 error in 0.45s ===\n") == (2, 2)
    assert parse_pytest_counts("no tests ran in 0.01s\n") == (0, 0)
    assert parse_pytest_counts("arbitrary non-pytest output\n") == (0, 0)

    passed = classify_outcome(0, "4 passed in 0.10s\n", "", duration_s=0.2)
    assert passed.status == "passed"
    assert passed.pass_count == 4
    assert passed.fail_count == 0
    assert passed.failure_summary == ""

    failed = classify_outcome(
        1,
        "=== FAILURES ===\nAssertionError: 1 != 2\n=== 1 failed, 1 passed in 0.20s ===\n",
        "",
    )
    assert failed.status == "failed"
    assert failed.pass_count == 1
    assert failed.fail_count == 1
    assert "AssertionError" in failed.failure_summary

    oom_sig = classify_outcome(137, "", "Killed\n")
    assert oom_sig.status == "oom"

    oom_py = classify_outcome(1, "MemoryError: unable to allocate\n1 failed in 0.30s\n", "")
    assert oom_py.status == "oom"

    oom_false_pos = classify_outcome(
        1,
        "AssertionError: expected MemoryError substring\n1 failed in 0.20s\n",
        "",
    )
    assert oom_false_pos.status == "failed"

    crash = classify_outcome(2, "", "ERROR: collection failure\n")
    assert crash.status == "crash"
    assert "collection failure" in crash.failure_summary

    timeout = classify_outcome(None, "", "", timed_out=True, timeout_s=2.0)
    assert timeout.status == "timeout"
    assert "2s" in timeout.failure_summary


def test_classify_outcome_tolerates_missing_streams() -> None:
    """A dead subprocess reader yields ``None`` streams; classification must not raise."""
    outcome = classify_outcome(1, None, None)  # type: ignore[arg-type]
    assert outcome.status == "failed"
    assert outcome.pass_count == 0
    assert outcome.failure_summary

    timeout = classify_outcome(None, None, None, timed_out=True, timeout_s=5.0)  # type: ignore[arg-type]
    assert timeout.status == "timeout"
    assert "5s" in timeout.failure_summary


def test_run_sandbox_timeout_cleanup_failure_still_returns_outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from patchwork.m3_editing.sandbox import run as sandbox_run

    calls = 0

    def _fake_run(cmd: list[str], **_kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=5.0, output="partial", stderr="")
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=10.0)

    monkeypatch.setattr(sandbox_run.subprocess, "run", _fake_run)
    outcome = sandbox_run.run_sandbox(
        tmp_path,
        timeout_s=5.0,
        docker_available_fn=lambda: (True, "fake"),
    )
    assert outcome.status == "timeout"


# ---------------------------------------------------------------------------
# Live Docker integration tests (patchwork-sandbox:final1)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sandbox_image() -> str:
    """Live sandbox image; skipped without a Docker daemon.

    The skip is visible in the pytest summary (never silent). On the
    evaluation host, set ``PATCHWORK_REQUIRE_DOCKER=1`` to turn a missing
    daemon into a hard failure so the live tests can never be skipped there.
    """
    available, detail = is_docker_available()
    if not available:
        if os.environ.get("PATCHWORK_REQUIRE_DOCKER") == "1":
            pytest.fail(f"PATCHWORK_REQUIRE_DOCKER=1 but Docker is unavailable: {detail}")
        pytest.skip(f"live sandbox tests need a Docker daemon: {detail}")
    ok, msg = ensure_sandbox_image(DEFAULT_SANDBOX_IMAGE)
    assert ok, msg
    return DEFAULT_SANDBOX_IMAGE


def test_live_sandbox_passing_suite_and_host_readonly(sandbox_image: str, tmp_path: Path) -> None:
    ws = tmp_path / "ws_pass"
    ws.mkdir()
    (ws / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8"
    )
    (ws / "test_app.py").write_text(
        "from pathlib import Path\n"
        "from app import add\n\n"
        "def test_add() -> None:\n"
        "    assert add(2, 3) == 5\n\n"
        "def test_container_write_stays_isolated() -> None:\n"
        "    Path('marker.txt').write_text('inside')\n"
        "    assert Path('marker.txt').read_text() == 'inside'\n",
        encoding="utf-8",
    )

    outcome = run_sandbox(ws, ("pytest", "-q"), image=sandbox_image, timeout_s=60.0)
    assert outcome.status == "passed"
    assert outcome.exit_code == 0
    assert outcome.pass_count == 2
    assert outcome.fail_count == 0
    assert not (ws / "marker.txt").exists()


def test_live_sandbox_failing_then_fixed_by_m3_patch(sandbox_image: str, tmp_path: Path) -> None:
    ws = tmp_path / "ws_patch"
    ws.mkdir()
    app_file = ws / "app.py"
    app_file.write_text("def sub(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    (ws / "test_sub.py").write_text(
        "from app import sub\n\ndef test_sub() -> None:\n    assert sub(7, 2) == 5\n",
        encoding="utf-8",
    )

    before = run_sandbox(ws, ("pytest", "-q"), image=sandbox_image, timeout_s=60.0)
    assert before.status == "failed"
    assert before.fail_count == 1
    assert before.failure_summary != ""

    span = build_graph(ws).node("app.py#sub").span
    edit = mutate(
        app_file,
        span,
        EditInstruction(op="replace_body", source="return a - b"),
        write=False,
    )
    assert edit.applied is True
    assert edit.diff != ""

    after = run_sandbox(
        ws, ("pytest", "-q"), patch_text=edit.diff, image=sandbox_image, timeout_s=60.0
    )
    assert after.status == "passed"
    assert after.pass_count == 1
    assert after.fail_count == 0
    # Host workspace remains untouched when patch_text is applied inside sandbox.
    assert "return a + b" in app_file.read_text(encoding="utf-8")


def test_live_sandbox_network_disabled(sandbox_image: str, tmp_path: Path) -> None:
    ws = tmp_path / "ws_net"
    ws.mkdir()
    outcome = run_sandbox(
        ws,
        ("python", "-c", "import socket; socket.getaddrinfo('example.com', 80)"),
        image=sandbox_image,
        network_disabled=True,
        timeout_s=30.0,
    )
    assert outcome.status != "passed"
    assert outcome.exit_code not in (None, 0)


def test_live_sandbox_timeout(sandbox_image: str, tmp_path: Path) -> None:
    ws = tmp_path / "ws_timeout"
    ws.mkdir()
    outcome = run_sandbox(
        ws,
        ("python", "-c", "import time; time.sleep(30)"),
        image=sandbox_image,
        timeout_s=2.0,
    )
    assert outcome.status == "timeout"
    assert "timed out" in outcome.failure_summary


def test_live_sandbox_wheel_cli_installed(sandbox_image: str) -> None:
    docker_bin = shutil.which("docker")
    assert docker_bin is not None
    proc = subprocess.run(
        [docker_bin, "run", "--rm", "--network", "none", sandbox_image, "patchwork", "--help"],
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert proc.returncode == 0
    assert "patchwork" in proc.stdout
