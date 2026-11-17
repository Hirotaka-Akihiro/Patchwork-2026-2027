"""SWE-bench Pro V2 Docker grading and container verification."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import V2TaskBundle
from patchwork.m3_editing import (
    DEFAULT_SANDBOX_IMAGE,
    SandboxOutcome,
    ensure_sandbox_image,
    is_docker_available,
)
from patchwork.m3_editing.sandbox.run import classify_outcome, parse_pytest_counts

_LOGGER = logging.getLogger("patchwork.final1_eval.grader")
_V2_JSON_START = "PATCHWORK_V2_OUTPUT_JSON_START"
_V2_JSON_END = "PATCHWORK_V2_OUTPUT_JSON_END"
_V2_RC_PREFIX = "PATCHWORK_V2_VERIFIER_RC="


class V2GradeResult:
    """Official SWE-bench Pro V2 Docker grading outcome."""

    __slots__ = (
        "resolved",
        "sandbox_outcome",
        "fail_to_pass_passed",
        "fail_to_pass_total",
        "pass_to_pass_passed",
        "pass_to_pass_total",
        "image",
        "patch_empty",
    )

    def __init__(
        self,
        *,
        resolved: bool,
        sandbox_outcome: SandboxOutcome,
        fail_to_pass_passed: int,
        fail_to_pass_total: int,
        pass_to_pass_passed: int,
        pass_to_pass_total: int,
        image: str,
        patch_empty: bool,
    ) -> None:
        self.resolved = resolved
        self.sandbox_outcome = sandbox_outcome
        self.fail_to_pass_passed = fail_to_pass_passed
        self.fail_to_pass_total = fail_to_pass_total
        self.pass_to_pass_passed = pass_to_pass_passed
        self.pass_to_pass_total = pass_to_pass_total
        self.image = image
        self.patch_empty = patch_empty

    def to_dict(self) -> dict[str, Any]:
        return {
            "resolved": self.resolved,
            "patch_empty": self.patch_empty,
            "image": self.image,
            "fail_to_pass_passed": self.fail_to_pass_passed,
            "fail_to_pass_total": self.fail_to_pass_total,
            "pass_to_pass_passed": self.pass_to_pass_passed,
            "pass_to_pass_total": self.pass_to_pass_total,
            "sandbox_outcome": self.sandbox_outcome.to_dict(),
        }


def _extract_v2_output_json(stdout: str) -> tuple[dict[str, str], int | None]:
    """Extract ``{test_name: status}`` from V2 ``parser.py`` output embedded in stdout."""
    verifier_rc: int | None = None
    for line in stdout.splitlines():
        if line.startswith(_V2_RC_PREFIX):
            raw_rc = line[len(_V2_RC_PREFIX) :].strip()
            if raw_rc.lstrip("-").isdigit():
                verifier_rc = int(raw_rc)

    if _V2_JSON_START in stdout and _V2_JSON_END in stdout:
        body = stdout.split(_V2_JSON_START, 1)[1].split(_V2_JSON_END, 1)[0].strip()
        try:
            data = json.loads(body)
            tests = data.get("tests", [])
            if isinstance(tests, list):
                statuses = {
                    str(item["name"]): str(item["status"])
                    for item in tests
                    if isinstance(item, dict) and "name" in item and "status" in item
                }
                return statuses, verifier_rc
        except json.JSONDecodeError:
            pass
    return {}, verifier_rc


def parse_v2_grader_output(
    exit_code: int | None,
    stdout: str,
    stderr: str,
    *,
    duration_s: float,
    fail_to_pass: Sequence[str],
    pass_to_pass: Sequence[str],
    image: str,
    patch_empty: bool,
    timed_out: bool = False,
    timeout_s: float = 0.0,
) -> V2GradeResult:
    """Parse SWE-bench Pro V2 ``test.sh`` output into :class:`V2GradeResult`."""
    statuses, verifier_rc = _extract_v2_output_json(stdout)
    effective_rc = verifier_rc if verifier_rc is not None else exit_code

    clean_stdout = stdout
    if _V2_JSON_START in clean_stdout and _V2_JSON_END in clean_stdout:
        before, rest = clean_stdout.split(_V2_JSON_START, 1)
        after = rest.split(_V2_JSON_END, 1)[1]
        clean_stdout = (before + after).strip()

    base_outcome = classify_outcome(
        effective_rc,
        clean_stdout,
        stderr,
        duration_s=duration_s,
        timed_out=timed_out,
        timeout_s=timeout_s,
    )

    f2p_total = len(fail_to_pass)
    p2p_total = len(pass_to_pass)
    if statuses:
        f2p_passed = sum(1 for name in fail_to_pass if statuses.get(name) == "PASSED")
        p2p_passed = sum(1 for name in pass_to_pass if statuses.get(name) == "PASSED")
        pass_count = sum(1 for st in statuses.values() if st == "PASSED")
        fail_count = sum(1 for st in statuses.values() if st in ("FAILED", "ERROR"))
    else:
        f2p_passed = 0
        p2p_passed = 0
        pass_count, fail_count = parse_pytest_counts(f"{stdout}\n{stderr}")

    resolved = (
        not timed_out
        and effective_rc == 0
        and base_outcome.status == "passed"
        and f2p_total > 0
        and f2p_passed == f2p_total
        and p2p_passed == p2p_total
    )

    outcome_status = base_outcome.status
    if outcome_status == "passed" and not resolved:
        outcome_status = "failed"

    sandbox_outcome = SandboxOutcome(
        status=outcome_status,
        pass_count=pass_count,
        fail_count=fail_count,
        failure_summary="" if resolved else base_outcome.failure_summary,
        exit_code=effective_rc,
        duration_s=round(duration_s, 6),
        stdout=clean_stdout[-8000:],
        stderr=stderr[-4000:],
    )
    return V2GradeResult(
        resolved=resolved,
        sandbox_outcome=sandbox_outcome,
        fail_to_pass_passed=f2p_passed,
        fail_to_pass_total=f2p_total,
        pass_to_pass_passed=p2p_passed,
        pass_to_pass_total=p2p_total,
        image=image,
        patch_empty=patch_empty,
    )


def grade_patch_v2(
    bundle: V2TaskBundle,
    patch_text: str,
    *,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    timeout_s: float = 240.0,
) -> V2GradeResult:
    """Grade a candidate unified diff inside the pristine SWE-bench Pro V2 container."""
    if not patch_text.strip():
        return V2GradeResult(
            resolved=False,
            sandbox_outcome=SandboxOutcome(
                status="failed",
                failure_summary="empty_patch: no candidate diff to grade; skipped container run",
            ),
            fail_to_pass_passed=0,
            fail_to_pass_total=len(bundle.fail_to_pass),
            pass_to_pass_passed=0,
            pass_to_pass_total=len(bundle.pass_to_pass),
            image=bundle.image,
            patch_empty=True,
        )

    available, detail = is_docker_available()
    if not available:
        outcome = SandboxOutcome(status="unavailable", failure_summary=detail)
        return V2GradeResult(
            resolved=False,
            sandbox_outcome=outcome,
            fail_to_pass_passed=0,
            fail_to_pass_total=len(bundle.fail_to_pass),
            pass_to_pass_passed=0,
            pass_to_pass_total=len(bundle.pass_to_pass),
            image=bundle.image,
            patch_empty=True,
        )

    docker_bin = shutil.which("docker") or "docker"
    cname = f"patchwork-v2grade-{uuid.uuid4().hex[:12]}"
    has_patch = bool(patch_text.strip())
    patch_input = (
        (patch_text if patch_text.endswith("\n") else f"{patch_text}\n") if has_patch else None
    )

    container_script = (
        "set -uo pipefail\n"
        'cd /app 2>/dev/null || cd /testbed || { echo "No repo dir" >&2; exit 126; }\n'
        'if [ -n "${PATCHWORK_HAS_PATCH:-}" ]; then\n'
        "  cat > /tmp/candidate.patch\n"
        "  if ! git apply --whitespace=nowarn /tmp/candidate.patch 2>/tmp/apply.err; then\n"
        "    if ! patch -p1 < /tmp/candidate.patch 2>>/tmp/apply.err; then\n"
        "      cat /tmp/apply.err >&2\n"
        "      exit 125\n"
        "    fi\n"
        "  fi\n"
        "fi\n"
        "mkdir -p /logs/verifier\n"
        "set +e\n"
        "bash /tests/test.sh\n"
        "rc=$?\n"
        f'echo "{_V2_RC_PREFIX}$rc"\n'
        'out_json=""\n'
        "if [ -f /logs/verifier/output.json ]; then\n"
        "  out_json=/logs/verifier/output.json\n"
        "elif [ -f /tmp/output.json ]; then\n"
        "  out_json=/tmp/output.json\n"
        "fi\n"
        'if [ -n "$out_json" ]; then\n'
        f'  echo "{_V2_JSON_START}"\n'
        '  cat "$out_json"\n'
        '  echo ""\n'
        f'  echo "{_V2_JSON_END}"\n'
        "fi\n"
        "exit $rc\n"
    )

    with tempfile.TemporaryDirectory(prefix="pw-v2tests-") as td:
        td_path = Path(td)
        for name in ("config.json", "test_patch.patch", "run_script.sh", "parser.py", "test.sh"):
            shutil.copy2(bundle.tests_dir / name, td_path / name)

        cmd: list[str] = [docker_bin, "run", "--rm", "--name", cname]
        if has_patch:
            cmd.append("-i")
        cmd.extend(
            [
                "--network",
                "none",
                "--memory",
                memory_limit,
                "--cpus",
                str(cpus),
                "-e",
                "TMPDIR=/tmp",
            ]
        )
        if has_patch:
            cmd.extend(["-e", "PATCHWORK_HAS_PATCH=1"])
        cmd.extend(
            [
                "-v",
                f"{td_path.resolve()}:/tests:ro",
                bundle.image,
                "/bin/bash",
                "-c",
                container_script,
            ]
        )

        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                input=patch_input,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
            duration_s = time.monotonic() - t0
            return parse_v2_grader_output(
                proc.returncode,
                proc.stdout,
                proc.stderr,
                duration_s=duration_s,
                fail_to_pass=bundle.fail_to_pass,
                pass_to_pass=bundle.pass_to_pass,
                image=bundle.image,
                patch_empty=not has_patch,
            )
        except subprocess.TimeoutExpired as exc:
            duration_s = time.monotonic() - t0
            subprocess.run(
                [docker_bin, "rm", "-f", cname],
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
            )
            stdout = (
                exc.stdout.decode("utf-8", errors="replace")
                if isinstance(exc.stdout, bytes)
                else (exc.stdout or "")
            )
            stderr = (
                exc.stderr.decode("utf-8", errors="replace")
                if isinstance(exc.stderr, bytes)
                else (exc.stderr or "")
            )
            return parse_v2_grader_output(
                None,
                stdout,
                stderr,
                duration_s=duration_s,
                fail_to_pass=bundle.fail_to_pass,
                pass_to_pass=bundle.pass_to_pass,
                image=bundle.image,
                patch_empty=not has_patch,
                timed_out=True,
                timeout_s=timeout_s,
            )


def verify_patchwork_container(
    bundle: V2TaskBundle,
    *,
    sample_edit: dict[str, Any] | None = None,
    image: str = DEFAULT_SANDBOX_IMAGE,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    timeout_s: float = 180.0,
) -> dict[str, Any]:
    """Verify M1 -> M2 -> M3 CLI execution inside ``patchwork-sandbox:final1`` (``#21``)."""
    available, detail = is_docker_available()
    if not available:
        return {"status": "unavailable", "detail": detail}
    ok_img, img_msg = ensure_sandbox_image(image)
    if not ok_img:
        return {"status": "unavailable", "detail": img_msg}

    docker_bin = shutil.which("docker") or "docker"
    cname = f"patchwork-cli-{uuid.uuid4().hex[:12]}"

    with tempfile.TemporaryDirectory(prefix="pw-cli-sbx-") as td:
        io_dir = Path(td)
        (io_dir / "issue.txt").write_text(bundle.pr_description + "\n", encoding="utf-8")
        from benchmarks.eval.m3_plan import build_container_m3_command

        m3_cmd = build_container_m3_command(sample_edit, io_dir=io_dir)

        container_script = (
            "set -eu\n"
            "rm -rf /tmp/workspace\n"
            "mkdir -p /tmp/workspace\n"
            "cp -a /src_ro/. /tmp/workspace/\n"
            "echo '=== STEP 1: M1 ==='\n"
            "patchwork m1 build /tmp/workspace --out /tmp/graph.json --report /tmp/report.json\n"
            "echo '=== STEP 2: M2 ==='\n"
            "patchwork m2 rank /issue_ro/issue.txt --graph /tmp/graph.json --top-k 15\n"
            "echo '=== STEP 3: M3 ==='\n"
            f"{m3_cmd}\n"
        )
        cmd = [
            docker_bin,
            "run",
            "--rm",
            "--name",
            cname,
            "--network",
            "none",
            "--memory",
            memory_limit,
            "--cpus",
            str(cpus),
            "-e",
            "TMPDIR=/tmp",
            "-v",
            f"{bundle.workspace_dir.resolve()}:/src_ro:ro",
            "-v",
            f"{io_dir.resolve()}:/issue_ro:ro",
            image,
            "/bin/sh",
            "-c",
            container_script,
        ]
        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            subprocess.run([docker_bin, "rm", "-f", cname], capture_output=True, check=False)
            return {"status": "timeout", "image": image, "wall_s": round(time.monotonic() - t0, 3)}

        wall_s = round(time.monotonic() - t0, 3)
        img_insp = subprocess.run(
            [docker_bin, "image", "inspect", image, "--format", "{{.Size}}"],
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        size_bytes = int(img_insp.stdout.strip()) if img_insp.stdout.strip().isdigit() else None
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode,
            "image": image,
            "image_size_bytes": size_bytes,
            "wall_s": wall_s,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-2000:],
        }
