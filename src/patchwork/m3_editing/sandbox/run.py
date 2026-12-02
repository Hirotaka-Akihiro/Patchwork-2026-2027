"""Isolated Docker test runner for M3 candidate verification."""

from __future__ import annotations

import re
import shlex
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

from .image import DEFAULT_SANDBOX_IMAGE, is_docker_available
from .outcome import SandboxOutcome, SandboxStatus

_SUMMARY_LINE_RE = re.compile(r"\bin\s+\d+(?:\.\d+)?s\b")
_PASSED_RE = re.compile(r"\b(\d+)\s+passed\b")
_FAILED_RE = re.compile(r"\b(\d+)\s+failed\b")
_ERROR_RE = re.compile(r"\b(\d+)\s+errors?\b")

_CONTAINER_SCRIPT = (
    "set -eu\n"
    "rm -rf /tmp/workspace\n"
    "mkdir -p /tmp/workspace\n"
    "cp -a /src_ro/. /tmp/workspace/\n"
    "cd /tmp/workspace\n"
    'if [ -n "${PATCHWORK_APPLY_PATCH:-}" ]; then\n'
    "  cat > /tmp/patchwork.diff\n"
    "  if [ -s /tmp/patchwork.diff ]; then\n"
    "    if ! git apply --whitespace=nowarn /tmp/patchwork.diff 2>/tmp/patch.err; then\n"
    "      if ! patch -p1 < /tmp/patchwork.diff 2>>/tmp/patch.err; then\n"
    "        cat /tmp/patch.err >&2\n"
    "        exit 125\n"
    "      fi\n"
    "    fi\n"
    "  fi\n"
    "fi\n"
    "set +e\n"
    'sh -c "$PATCHWORK_CMD" < /dev/null\n'
    "exit $?\n"
)


def _format_command(test_command: Sequence[str] | str) -> str:
    if isinstance(test_command, str):
        cmd = test_command.strip()
        if not cmd:
            raise ValueError("test_command must be non-empty")
        return cmd
    parts = list(test_command)
    if not parts:
        raise ValueError("test_command must be non-empty")
    return shlex.join(parts)


def build_docker_command(
    workspace: Path,
    test_command: Sequence[str] | str = ("pytest", "-q"),
    *,
    image: str = DEFAULT_SANDBOX_IMAGE,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    network_disabled: bool = True,
    container_name: str | None = None,
    has_patch: bool = False,
    docker_bin: str = "docker",
) -> list[str]:
    """Construct the ``docker run`` invocation for isolated test execution."""
    cmd_str = _format_command(test_command)
    resolved = workspace.resolve()
    name = container_name or f"patchwork-sbx-{uuid.uuid4().hex[:12]}"

    cmd: list[str] = [
        docker_bin,
        "run",
        "--rm",
        "--name",
        name,
    ]
    if has_patch:
        cmd.append("-i")
    if network_disabled:
        cmd.extend(["--network", "none"])
    cmd.extend(
        [
            "--memory",
            memory_limit,
            "--cpus",
            str(cpus),
            "-e",
            "TMPDIR=/tmp",
            "-e",
            f"PATCHWORK_CMD={cmd_str}",
        ]
    )
    if has_patch:
        cmd.extend(["-e", "PATCHWORK_APPLY_PATCH=1"])
    cmd.extend(
        [
            "-v",
            f"{resolved}:/src_ro:ro",
            image,
            "/bin/sh",
            "-c",
            _CONTAINER_SCRIPT,
        ]
    )
    return cmd


def parse_pytest_counts(output: str) -> tuple[int, int]:
    """Parse ``(pass_count, fail_count)`` from pytest console output."""
    for raw_line in reversed(output.splitlines()):
        line = raw_line.strip().strip("=").strip()
        if not line or not _SUMMARY_LINE_RE.search(line):
            continue
        if not (
            "passed" in line
            or "failed" in line
            or "error" in line
            or "no tests ran" in line
            or "skipped" in line
            or "xfailed" in line
            or "xpassed" in line
        ):
            continue
        passed = int(m.group(1)) if (m := _PASSED_RE.search(line)) else 0
        failed = int(m.group(1)) if (m := _FAILED_RE.search(line)) else 0
        errors = int(m.group(1)) if (m := _ERROR_RE.search(line)) else 0
        return passed, failed + errors
    return 0, 0


def _extract_failure_summary(
    status: SandboxStatus,
    exit_code: int | None,
    stdout: str,
    stderr: str,
    *,
    timeout_s: float = 0.0,
) -> str:
    stdout = stdout or ""
    stderr = stderr or ""
    if status == "passed":
        return ""
    if status == "timeout":
        base = f"sandbox execution timed out after {timeout_s:g}s"
        tail = (stderr or stdout).strip()
        return f"{base}: {tail[-500:]}" if tail else base
    if status == "oom":
        tail = (stderr or stdout).strip()
        return (
            f"sandbox OOM (exit {exit_code}): {tail[-500:]}"
            if tail
            else f"sandbox OOM (exit {exit_code})"
        )

    if "=== short test summary info ===" in stdout:
        section = stdout.split("=== short test summary info ===", 1)[1].strip()
        return section[:2000]
    if "=== FAILURES ===" in stdout:
        section = stdout.split("=== FAILURES ===", 1)[1].strip()
        return section[:2000]
    if "=== ERRORS ===" in stdout:
        section = stdout.split("=== ERRORS ===", 1)[1].strip()
        return section[:2000]
    failed_lines = [ln for ln in stdout.splitlines() if ln.startswith(("FAILED ", "ERROR "))]
    if failed_lines:
        return "\n".join(failed_lines)[:2000]
    combined = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
    if combined:
        return combined[-2000:]
    return f"sandbox exited with status {status} (exit_code={exit_code})"


def classify_outcome(
    exit_code: int | None,
    stdout: str,
    stderr: str,
    *,
    duration_s: float = 0.0,
    timed_out: bool = False,
    timeout_s: float = 0.0,
) -> SandboxOutcome:
    """Classify container exit status and pytest output into a :class:`SandboxOutcome`."""
    stdout = stdout or ""
    stderr = stderr or ""
    combined = f"{stdout}\n{stderr}"
    pass_count, fail_count = parse_pytest_counts(combined)

    if timed_out:
        summary = _extract_failure_summary(
            "timeout", exit_code, stdout, stderr, timeout_s=timeout_s
        )
        return SandboxOutcome(
            status="timeout",
            pass_count=pass_count,
            fail_count=fail_count,
            failure_summary=summary,
            exit_code=exit_code,
            duration_s=duration_s,
            stdout=stdout,
            stderr=stderr,
        )

    lower_combined = combined.lower()
    is_oom = exit_code == 137 or (
        exit_code not in (None, 0)
        and (
            re.search(r"(?m)^(?:[\w.]+:\s+)?MemoryError(?::|\s|$)", combined) is not None
            or "oom-kill" in lower_combined
            or ("out of memory" in lower_combined and "killed" in lower_combined)
        )
    )

    status: SandboxStatus
    if is_oom:
        status = "oom"
    elif exit_code == 0:
        status = "passed"
    elif exit_code == 1:
        status = "failed"
    else:
        status = "crash"

    summary = _extract_failure_summary(status, exit_code, stdout, stderr, timeout_s=timeout_s)
    return SandboxOutcome(
        status=status,
        pass_count=pass_count,
        fail_count=fail_count,
        failure_summary=summary,
        exit_code=exit_code,
        duration_s=duration_s,
        stdout=stdout,
        stderr=stderr,
    )


def _decode_stream(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def run_sandbox(
    workspace: Path,
    test_command: Sequence[str] | str = ("pytest", "-q"),
    *,
    patch_text: str | None = None,
    image: str = DEFAULT_SANDBOX_IMAGE,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    timeout_s: float = 2700.0,
    network_disabled: bool = True,
    docker_available_fn: Callable[[], tuple[bool, str]] | None = None,
) -> SandboxOutcome:
    """Run ``test_command`` against ``workspace`` in an isolated Docker container.

    Mounts ``workspace`` read-only at ``/src_ro`` and copies it to container-local
    ``/tmp/workspace`` (avoiding host mutations and 9p ``O_TMPFILE`` issues),
    optionally applying ``patch_text`` before running tests.
    """
    avail_fn = docker_available_fn or is_docker_available
    available, reason = avail_fn()
    if not available:
        return SandboxOutcome(status="unavailable", failure_summary=reason)

    if not workspace.is_dir():
        return SandboxOutcome(
            status="crash",
            failure_summary=f"workspace directory does not exist: {workspace}",
        )

    docker_bin = shutil.which("docker") or "docker"
    container_name = f"patchwork-sbx-{uuid.uuid4().hex[:12]}"
    has_patch = patch_text is not None and patch_text.strip() != ""
    patch_input: str | None = None
    if has_patch and patch_text is not None:
        patch_input = patch_text if patch_text.endswith("\n") else f"{patch_text}\n"

    try:
        cmd = build_docker_command(
            workspace,
            test_command,
            image=image,
            memory_limit=memory_limit,
            cpus=cpus,
            network_disabled=network_disabled,
            container_name=container_name,
            has_patch=has_patch,
            docker_bin=docker_bin,
        )
    except ValueError as exc:
        return SandboxOutcome(status="crash", failure_summary=str(exc))

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            input=patch_input,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        duration_s = round(time.monotonic() - t0, 6)
        try:
            subprocess.run(
                [docker_bin, "rm", "-f", container_name],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10.0,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        return classify_outcome(
            None,
            _decode_stream(exc.stdout),
            _decode_stream(exc.stderr),
            duration_s=duration_s,
            timed_out=True,
            timeout_s=timeout_s,
        )
    except OSError as exc:
        return SandboxOutcome(
            status="crash",
            failure_summary=f"docker execution error: {exc}",
            duration_s=round(time.monotonic() - t0, 6),
        )

    duration_s = round(time.monotonic() - t0, 6)
    return classify_outcome(
        proc.returncode,
        proc.stdout,
        proc.stderr,
        duration_s=duration_s,
    )
