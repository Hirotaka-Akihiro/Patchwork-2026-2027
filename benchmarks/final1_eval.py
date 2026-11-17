"""Matched 2x2 factorial evaluation harness (R in {0,1} x E in {0,1}, V=0) and V2 grader.

Evaluates all four matched arms on held-out V2-clean SWE-bench Pro ``qutebrowser``
instances through the shared ``mini-swe-agent`` ReAct container harness
(``benchmarks/mswea_bridge.py``), differing only in the modular factor toggles
``R`` (M1/M2 structural context) and ``E`` (M3 LibCST edit tool):

* ``A1_react`` (``R=0, E=0, V=0``): baseline ReAct agent inside an isolated
  ``--network none`` container.
* ``A5_context`` (``R=1, E=0, V=0``): identical ReAct harness augmented with
  the bounded (``<= 2500`` token) M1+M2 structural context block, file imports,
  and enclosing class member spans.
* ``A3_edit`` (``R=0, E=1, V=0``): identical ReAct harness with ``--enable-m3``
  exposing M3 LibCST AST node surgery + compile-gate verification.
* ``A7_patchwork`` (``R=1, E=1, V=0``): both M1+M2 structural context (``R=1``)
  and M3 LibCST editing (``E=1``) active simultaneously.

All arms are graded identically inside pristine ``ghcr.io/scaleapi/swe-bench_pro-v2``
containers using the official V2 ``test_patch.patch``, ``run_script.sh``,
``parser.py``, and ``config.json`` (``fail_to_pass`` + ``pass_to_pass``),
returning structured :class:`~patchwork.m3_editing.SandboxOutcome` records.
"""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import difflib
import json
import logging
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from benchmarks.vllm_monitor import (
    DEFAULT_METRICS_URL,
    AdaptiveConcurrencyLimiter,
    AdaptiveConcurrencyMonitor,
    VllmMonitorWorker,
)
from patchwork.m1_graph import EdgeKind, Graph, Node, NodeKind, build_graph
from patchwork.m2_retrieval import (
    RankedNode,
    RetrievalError,
    assemble_context,
    map_seeds,
    prepare_retrieval_graph,
    rank,
)
from patchwork.m2_retrieval.context import estimate_tokens
from patchwork.m3_editing import (
    DEFAULT_SANDBOX_IMAGE,
    EditInstruction,
    SandboxOutcome,
    TargetNotFoundError,
    TransformError,
    ensure_sandbox_image,
    is_docker_available,
    mutate,
)
from patchwork.m3_editing.sandbox.run import classify_outcome, parse_pytest_counts

DEFAULT_VLLM_BASE_URL = "http://127.0.0.1:18020/v1"
DEFAULT_MODEL_NAME = "qwen3.8-27b"
DEFAULT_MSWEA_PYTHON = Path("/tmp/mswea-venv/bin/python")
DEFAULT_V2_TASKS_DIR = Path("data/swe-bench-pro/v2-tasks")
DEFAULT_WORKSPACES_DIR = Path("data/swe-bench-pro/workspaces")
DEFAULT_SWEBENCH_RAW = Path("data/swe-bench-pro/raw/v1-test-00000-of-00001.parquet")
DEFAULT_TRAJECTORY_DIR = Path("benchmarks/results/trajectories")
SWEBENCH_V2_RAW_BASE = "https://raw.githubusercontent.com/scaleapi/SWE-bench_Pro-os/main/v2/tasks"
SWEBENCH_V2_IMAGE_PREFIX = "ghcr.io/scaleapi/swe-bench_pro-v2"

FACTORIAL_ARMS: tuple[str, ...] = (
    "A1_react",
    "A5_context",
    "A3_edit",
    "A7_patchwork",
)
ARM_FACTORS: dict[str, dict[str, int]] = {
    "A1_react": {"R": 0, "E": 0, "V": 0},
    "A5_context": {"R": 1, "E": 0, "V": 0},
    "A3_edit": {"R": 0, "E": 1, "V": 0},
    "A7_patchwork": {"R": 1, "E": 1, "V": 0},
}

# Five deterministic V2-clean held-out qutebrowser instances with pre-cached
# base-commit workspaces under data/swe-bench-pro/workspaces/.
HELD_OUT_QUTEBROWSER_SMOKE_5: tuple[str, ...] = (
    "instance_qutebrowser__qutebrowser-77c3557995704a683cdb67e2a3055f7547fa22c3-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
    "instance_qutebrowser__qutebrowser-6b320dc18662580e1313d2548fdd6231d2a97e6d-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
    "instance_qutebrowser__qutebrowser-9ed748effa8f3bcd804612d9291da017b514e12f-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
    "instance_qutebrowser__qutebrowser-2dd8966fdcf11972062c540b7a787e4d0de8d372-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
    "instance_qutebrowser__qutebrowser-0b621cb0ce2b54d3f93d8d41d8ff4257888a87e5-v2ef375ac784985212b1805e1d0431dc8f1b3c171",
)
HELD_OUT_QUTEBROWSER_EXTRA_5: tuple[str, ...] = (
    "instance_qutebrowser__qutebrowser-1af602b258b97aaba69d2585ed499d95e2303ac2-v2ef375ac784985212b1805e1d0431dc8f1b3c171",
    "instance_qutebrowser__qutebrowser-305e7c96d5e2fdb3b248b27dfb21042fb2b7e0b8-v2ef375ac784985212b1805e1d0431dc8f1b3c171",
    "instance_qutebrowser__qutebrowser-35168ade46184d7e5b91dfa04ca42fe2abd82717-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
    "instance_qutebrowser__qutebrowser-36ade4bba504eb96f05d32ceab9972df7eb17bcc-v2ef375ac784985212b1805e1d0431dc8f1b3c171",
    "instance_qutebrowser__qutebrowser-5fdc83e5da6222fe61163395baaad7ae57fa2cb4-v363c8a7e5ccdf6968fc7ab84a2053ac78036691d",
)
HELD_OUT_QUTEBROWSER_EVAL_10: tuple[str, ...] = (
    HELD_OUT_QUTEBROWSER_SMOKE_5 + HELD_OUT_QUTEBROWSER_EXTRA_5
)

E1_DIAGNOSTIC_NOTE = (
    "benchmarks/e1/ (psf/requests 2.34.2) provides retrieval-only ground truth "
    "(labels.json + issue-*.txt on the already-fixed 2.34.2 snapshot, with no "
    "pre-fix base commits or fail_to_pass test patches); its M2 localization "
    "results are recorded in benchmarks/results/m2-e1.json."
)

_LOGGER = logging.getLogger("patchwork.final1_eval")
_PR_DESC_RE = re.compile(r"<pr_description>\s*(.*?)\s*</pr_description>", re.DOTALL)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_V2_JSON_START = "PATCHWORK_V2_OUTPUT_JSON_START"
_V2_JSON_END = "PATCHWORK_V2_OUTPUT_JSON_END"
_V2_RC_PREFIX = "PATCHWORK_V2_VERIFIER_RC="

_M3_SYSTEM_PROMPT = """\
You are Patchwork M3, a precise Python code-repair model.
You receive an issue description and bounded code context retrieved by Patchwork M2
(node_id, node kind, file:line range, and source code).

Emit ONLY a single JSON object of the form:
{
  "edits": [
    {
      "node_id": "<exact node_id from the retrieved context>",
      "op": "<one of the 6 M3 ops listed below>",
      "source": "<Python source snippet or null>",
      "position": "<before | after | body_start | body_end | parameters | returns | name | null>",
      "old_name": "<identifier or null>",
      "new_name": "<identifier or parameter spec or null>",
      "index": null
    }
  ]
}

Strict M3 EditInstruction semantics:
1. "replace_body": targets a FunctionDef or ClassDef node_id. `source` must contain ONLY
   the replacement body statements, UNIFORMLY dedented so every top-level body line
   starts at column 0 (strip the enclosing class/function indent from ALL lines,
   not just line 1!). Do NOT include the `def` or `class` header line or decorators.
   Example (WRONG: `"x = 1\n        return x"` — line 2 has stale indent;
   RIGHT: `"x = 1\nreturn x"` — all body lines uniformly start at column 0).
2. "replace_node": targets any node_id. `source` must contain the complete replacement
   definition or statement (including `def ...:` / `class ...:`), uniformly dedented
   to column 0.
3. "insert_statement": inserts `source` at `position` (`"before"`, `"after"`,
   `"body_start"`, or `"body_end"`). `body_start` and `body_end` require a FunctionDef
   or ClassDef target. To add a module-level import before a top-level class/function,
   use `insert_statement` with `position="before"` on that top-level node.
4. "update_signature": targets a FunctionDef. `position` is `"parameters"` (put parameter
   list string in `new_name`), `"returns"` (put annotation in `source`), or `"name"`.
5. "remove_statement": removes target statement (omit `index`/`source`) or body statement
   at `index` (0-based int) or matching `source` inside a FunctionDef/ClassDef.
6. "rebind_attribute": renames `old_name` to `new_name` inside the target node.
7. Every edit must be syntactically valid Python and target an exact `node_id` from the
   context. Return valid JSON with no extra prose outside the JSON object.
"""


class EvalHarnessError(RuntimeError):
    """Raised when required benchmark infrastructure or inputs are missing."""


@dataclass(frozen=True, slots=True)
class V2TaskBundle:
    """Resolved SWE-bench Pro V2 task files and local workspace path."""

    instance_id: str
    base_commit: str
    image: str
    instruction_md: str
    pr_description: str
    workspace_dir: Path
    tests_dir: Path
    fail_to_pass: tuple[str, ...]
    pass_to_pass: tuple[str, ...]
    selected_test_files: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class V2GradeResult:
    """Official SWE-bench Pro V2 Docker grading outcome."""

    resolved: bool
    sandbox_outcome: SandboxOutcome
    fail_to_pass_passed: int
    fail_to_pass_total: int
    pass_to_pass_passed: int
    pass_to_pass_total: int
    image: str
    patch_empty: bool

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


@dataclass(frozen=True, slots=True)
class VllmChatResult:
    """Raw vLLM ``/v1/chat/completions`` response with exact usage telemetry."""

    content: str
    reasoning: str
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    total_tokens: int
    finish_reason: str | None
    wall_s: float
    request_metrics: dict[str, Any] = field(default_factory=dict)


def extract_pr_description(instruction_text: str) -> str:
    """Extract the clean issue text inside ``<pr_description>`` if present."""
    match = _PR_DESC_RE.search(instruction_text)
    if match is not None:
        return match.group(1).strip()
    return instruction_text.strip()


def parse_test_list(raw: str | Sequence[str]) -> tuple[str, ...]:
    """Parse SWE-bench Pro ``fail_to_pass`` / ``pass_to_pass`` JSON or literal lists."""
    if not isinstance(raw, str):
        return tuple(str(item) for item in raw)
    stripped = raw.strip()
    if not stripped:
        return ()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, list):
            return tuple(str(item) for item in parsed)
    except json.JSONDecodeError:
        pass
    try:
        parsed = ast.literal_eval(stripped)
        if isinstance(parsed, list):
            return tuple(str(item) for item in parsed)
    except (ValueError, SyntaxError):
        pass
    return ()


def _download_bytes(url: str, *, timeout_s: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "patchwork-final1-eval"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return resp.read()


def resolve_base_commit_map(parquet_path: Path = DEFAULT_SWEBENCH_RAW) -> dict[str, str]:
    """Read ``{instance_id: base_commit}`` from the pinned SWE-bench Pro parquet."""
    if not parquet_path.is_file():
        raise EvalHarnessError(f"SWE-bench Pro parquet not found: {parquet_path}")
    table = pq.read_table(parquet_path, columns=["instance_id", "base_commit"])
    return {str(row["instance_id"]): str(row["base_commit"]) for row in table.to_pylist()}


def resolve_cached_workspace(
    workspaces_dir: Path,
    base_commit: str,
    *,
    repo_slug: str = "qutebrowser__qutebrowser",
) -> Path:
    """Locate the read-only prepared base-commit checkout under ``workspaces_dir``."""
    commit_dir = workspaces_dir / repo_slug / base_commit
    ready = commit_dir / ".patchwork-ready"
    if not ready.is_file():
        raise EvalHarnessError(f"cached workspace missing .patchwork-ready: {commit_dir}")
    dirs = [p for p in commit_dir.iterdir() if p.is_dir()]
    if len(dirs) != 1:
        raise EvalHarnessError(f"expected single checkout dir under {commit_dir}, got {len(dirs)}")
    return dirs[0]


def ensure_v2_task_bundle(
    instance_id: str,
    *,
    tasks_root: Path = DEFAULT_V2_TASKS_DIR,
    workspaces_dir: Path = DEFAULT_WORKSPACES_DIR,
    parquet_path: Path = DEFAULT_SWEBENCH_RAW,
    base_commit_map: dict[str, str] | None = None,
) -> V2TaskBundle:
    """Fetch (if not already cached) and load an official SWE-bench Pro V2 task bundle."""
    commits = base_commit_map or resolve_base_commit_map(parquet_path)
    base_commit = commits.get(instance_id)
    if not base_commit:
        raise EvalHarnessError(f"instance_id not found in parquet: {instance_id}")
    repo_slug = instance_id.removeprefix("instance_").split("-")[0]
    workspace_dir = resolve_cached_workspace(workspaces_dir, base_commit, repo_slug=repo_slug)

    task_dir = tasks_root / instance_id
    tests_dir = task_dir / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)

    rel_files = (
        ("instruction.md", task_dir / "instruction.md"),
        ("tests/config.json", tests_dir / "config.json"),
        ("tests/test_patch.patch", tests_dir / "test_patch.patch"),
        ("tests/run_script.sh", tests_dir / "run_script.sh"),
        ("tests/parser.py", tests_dir / "parser.py"),
        ("tests/test.sh", tests_dir / "test.sh"),
    )
    for remote_rel, local_path in rel_files:
        if not local_path.is_file():
            url = f"{SWEBENCH_V2_RAW_BASE}/{instance_id}/{remote_rel}"
            payload = _download_bytes(url)
            tmp_path = local_path.with_suffix(local_path.suffix + ".tmp")
            tmp_path.write_bytes(payload)
            tmp_path.replace(local_path)

    instruction_md = (task_dir / "instruction.md").read_text(encoding="utf-8")
    cfg = json.loads((tests_dir / "config.json").read_text(encoding="utf-8"))
    return V2TaskBundle(
        instance_id=instance_id,
        base_commit=base_commit,
        image=f"{SWEBENCH_V2_IMAGE_PREFIX}:{instance_id}",
        instruction_md=instruction_md,
        pr_description=extract_pr_description(instruction_md),
        workspace_dir=workspace_dir,
        tests_dir=tests_dir,
        fail_to_pass=parse_test_list(cfg.get("fail_to_pass", [])),
        pass_to_pass=parse_test_list(cfg.get("pass_to_pass", [])),
        selected_test_files=parse_test_list(cfg.get("selected_test_files_to_run", [])),
    )


def ensure_v2_image(image: str, *, timeout_s: float = 900.0) -> dict[str, Any]:
    """Ensure ``image`` is pulled locally and report exact size & pull wall time."""
    available, detail = is_docker_available()
    if not available:
        raise EvalHarnessError(f"Docker unavailable: {detail}")
    docker_bin = shutil.which("docker") or "docker"

    insp = subprocess.run(
        [docker_bin, "image", "inspect", image, "--format", "{{.Size}}"],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    if insp.returncode == 0:
        size_bytes = int(insp.stdout.strip()) if insp.stdout.strip().isdigit() else None
        return {"image": image, "pulled": False, "pull_wall_s": 0.0, "size_bytes": size_bytes}

    t0 = time.monotonic()
    pull = subprocess.run(
        [docker_bin, "pull", image],
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    pull_wall_s = round(time.monotonic() - t0, 3)
    if pull.returncode != 0:
        err = (pull.stderr or pull.stdout or f"exit {pull.returncode}").strip()
        raise EvalHarnessError(f"docker pull failed for {image}: {err[-800:]}")

    insp2 = subprocess.run(
        [docker_bin, "image", "inspect", image, "--format", "{{.Size}}"],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    size_bytes = int(insp2.stdout.strip()) if insp2.stdout.strip().isdigit() else None
    return {
        "image": image,
        "pulled": True,
        "pull_wall_s": pull_wall_s,
        "size_bytes": size_bytes,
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


def call_vllm_chat(
    messages: list[dict[str, str]],
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    temperature: float = 0.0,
    max_tokens: int = 32768,
    reasoning_effort: str = "medium",
    timeout_s: float = 420.0,
) -> VllmChatResult:
    """Call an OpenAI-compatible vLLM ``/chat/completions`` endpoint directly."""
    url = f"{vllm_base_url.rstrip('/')}/chat/completions"
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort and reasoning_effort != "default":
        payload["chat_template_kwargs"] = {"reasoning_effort": reasoning_effort}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise EvalHarnessError(f"vLLM HTTP {exc.code} from {url}: {body[:1000]}") from exc
    wall_s = round(time.monotonic() - t0, 6)

    choices = data.get("choices") or []
    choice0 = choices[0] if choices else {}
    msg = choice0.get("message") or {}
    usage = data.get("usage") or {}
    comp_details = usage.get("completion_tokens_details") or {}
    return VllmChatResult(
        content=str(msg.get("content") or ""),
        reasoning=str(msg.get("reasoning") or msg.get("reasoning_content") or ""),
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        reasoning_tokens=int(comp_details.get("reasoning_tokens") or 0),
        total_tokens=int(usage.get("total_tokens") or 0),
        finish_reason=choice0.get("finish_reason"),
        wall_s=wall_s,
        request_metrics=dict(data.get("metrics") or {}),
    )


def extract_edit_plan(raw_content: str) -> list[dict[str, Any]]:
    """Parse ``{"edits": [...]}`` (or bare JSON list) from an LLM response."""
    cleaned = _THINK_RE.sub("", raw_content).strip()
    if not cleaned:
        raise ValueError("empty model response (no JSON edit plan)")

    candidates: list[str] = []
    fenced = _FENCED_JSON_RE.findall(cleaned)
    candidates.extend(fenced)
    candidates.append(cleaned)

    decoder = json.JSONDecoder()
    for text in candidates:
        stripped = text.strip()
        for start_ch in ("{", "["):
            idx = stripped.find(start_ch)
            if idx == -1:
                continue
            try:
                obj, _ = decoder.raw_decode(stripped[idx:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and isinstance(obj.get("edits"), list):
                if all(isinstance(item, dict) for item in obj["edits"]):
                    return list(obj["edits"])
            if isinstance(obj, list) and all(isinstance(item, dict) for item in obj):
                return list(obj)
    raise ValueError(f"could not extract JSON edits list from response: {cleaned[:300]!r}")


def _build_m3_user_prompt(
    pr_description: str,
    context_text: str,
    nodes_meta: Sequence[dict[str, Any]],
) -> str:
    node_lines = "\n".join(
        f"- {n['node_id']} ({n['kind']} at {n['file_path']}:{n['start_line']}-{n['end_line']})"
        for n in nodes_meta
    )
    return (
        f"## Issue Description\n\n{pr_description}\n\n"
        f"## Available Target Node IDs (M2 Top-Ranked)\n\n{node_lines}\n\n"
        f"{context_text}\n"
        'Emit the JSON object `{"edits": [...]}` implementing the fix.'
    )


def _nodes_for_modified_file(work_tree: Path, rel_path: str) -> dict[str, Node]:
    """Re-parse a single modified ``.py`` file with M1 so subsequent M3 spans stay exact."""
    src_file = work_tree / rel_path
    with tempfile.TemporaryDirectory(prefix="pw-m1file-") as td:
        stage = Path(td)
        dest = stage / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest)
        sub_graph = build_graph(stage)
        return {node.id: node for node in sub_graph.nodes()}


def _compute_workspace_diff(orig_root: Path, mod_root: Path, rel_paths: Sequence[str]) -> str:
    chunks: list[str] = []
    for rel in sorted(set(rel_paths)):
        orig_file = orig_root / rel
        mod_file = mod_root / rel
        if not orig_file.is_file() or not mod_file.is_file():
            continue
        orig_text = orig_file.read_bytes().decode("utf-8", errors="replace")
        mod_text = mod_file.read_bytes().decode("utf-8", errors="replace")
        if orig_text == mod_text:
            continue
        diff_lines = list(
            difflib.unified_diff(
                orig_text.splitlines(keepends=True),
                mod_text.splitlines(keepends=True),
                fromfile=f"a/{rel}",
                tofile=f"b/{rel}",
            )
        )
        if diff_lines:
            chunks.append(f"diff --git a/{rel} b/{rel}\n" + "".join(diff_lines))
    return "".join(chunks)


def apply_edit_plan_with_m3(
    work_tree: Path,
    graph: Graph,
    edits: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Apply M3 ``EditInstruction`` list sequentially onto ``work_tree`` (``V=0``)."""
    file_node_cache: dict[str, dict[str, Node]] = {}
    touched_files: list[str] = []
    outcomes: list[dict[str, Any]] = []

    for idx, raw_edit in enumerate(edits):
        node_id = str(raw_edit.get("node_id") or "").strip()
        op = str(raw_edit.get("op") or "").strip()
        record: dict[str, Any] = {
            "edit_index": idx,
            "node_id": node_id,
            "op": op,
            "instruction": {
                "position": raw_edit.get("position"),
                "old_name": raw_edit.get("old_name"),
                "new_name": raw_edit.get("new_name"),
                "index": raw_edit.get("index"),
                "source": raw_edit.get("source"),
            },
            "status": "pending",
            "changed": False,
            "applied": False,
            "gate_verdict": None,
            "error": None,
        }
        if not node_id or "#" not in node_id:
            record["status"] = "unknown_node_id"
            record["error"] = f"invalid or empty node_id: {node_id!r}"
            outcomes.append(record)
            continue

        rel_path = node_id.split("#", 1)[0]
        target_node: Node | None = None
        if rel_path in file_node_cache:
            target_node = file_node_cache[rel_path].get(node_id)
        elif graph.has_node(node_id):
            target_node = graph.node(node_id)

        if target_node is None:
            record["status"] = "unknown_node_id"
            record["error"] = f"node_id not found in graph: {node_id}"
            outcomes.append(record)
            continue

        file_path = work_tree / target_node.span.path
        if not file_path.is_file():
            record["status"] = "target_not_found"
            record["error"] = f"target file missing: {target_node.span.path}"
            outcomes.append(record)
            continue

        raw_index = raw_edit.get("index")
        parsed_index: int | None = None
        if raw_index is not None:
            if isinstance(raw_index, int) and not isinstance(raw_index, bool):
                parsed_index = raw_index
            else:
                record["status"] = "transform_error"
                record["error"] = f"index must be an int or null, got {raw_index!r}"
                outcomes.append(record)
                continue

        instruction = EditInstruction(
            op=op,
            source=raw_edit.get("source"),
            position=raw_edit.get("position"),
            old_name=raw_edit.get("old_name"),
            new_name=raw_edit.get("new_name"),
            index=parsed_index,
        )
        try:
            res = mutate(file_path, target_node.span, instruction, write=True)
        except TargetNotFoundError as exc:
            record["status"] = "target_not_found"
            record["error"] = str(exc)
            outcomes.append(record)
            continue
        except (TransformError, OSError, UnicodeDecodeError) as exc:
            record["status"] = "transform_error"
            record["error"] = str(exc)
            outcomes.append(record)
            continue

        record["gate_verdict"] = res.gate_verdict.to_dict()
        record["applied"] = res.applied
        record["changed"] = res.changed
        if res.gate_verdict.rejected:
            record["status"] = "gate_rejected"
            record["error"] = res.gate_verdict.reason
        else:
            record["status"] = "applied" if res.changed else "noop"
            if res.changed:
                touched_files.append(target_node.span.path)
                file_node_cache[target_node.span.path] = _nodes_for_modified_file(
                    work_tree, target_node.span.path
                )
        outcomes.append(record)

    return outcomes, touched_files


def build_container_m3_command(
    sample_edit: dict[str, Any] | None, io_dir: Path | None = None
) -> str:
    """Build the shell command invoking ``patchwork m3 mutate`` inside the sandbox."""
    if not (sample_edit and sample_edit.get("node_id") and sample_edit.get("op")):
        return "patchwork m3 mutate --help >/dev/null && echo 'm3_cli: help_ok'"

    node_id = str(sample_edit["node_id"])
    rel_file = node_id.split("#", 1)[0]
    op = str(sample_edit["op"])
    parts: list[str] = [
        "patchwork",
        "m3",
        "mutate",
        f"/tmp/workspace/{rel_file}",
        "/issue_ro/issue.txt",
        "--graph",
        "/tmp/graph.json",
        "--node-id",
        node_id,
        "--op",
        op,
        "--write",
    ]
    source_sentinel = "__PW_SOURCE_FILE_REF__"
    if sample_edit.get("source") is not None:
        if io_dir is not None:
            (io_dir / "source.txt").write_text(str(sample_edit["source"]), encoding="utf-8")
        parts.extend(["--source", source_sentinel])
    if sample_edit.get("position") is not None:
        parts.extend(["--position", str(sample_edit["position"])])
    if sample_edit.get("old_name") is not None:
        parts.extend(["--old-name", str(sample_edit["old_name"])])
    if sample_edit.get("new_name") is not None:
        parts.extend(["--new-name", str(sample_edit["new_name"])])
    if sample_edit.get("index") is not None:
        parts.extend(["--index", str(sample_edit["index"])])
    return " ".join(
        '"$(cat /issue_ro/source.txt)"' if part == source_sentinel else shlex.quote(part)
        for part in parts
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
            timeout=10.0,
            check=False,
        )
        size_bytes = int(img_insp.stdout.strip()) if img_insp.stdout.strip().isdigit() else None
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode,
            "image": image,
            "image_size_bytes": size_bytes,
            "wall_s": wall_s,
            "stdout_tail": proc.stdout[-3000:],
            "stderr_tail": proc.stderr[-1000:],
        }


def run_patchwork_m3_arm(
    bundle: V2TaskBundle,
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    reasoning_effort: str = "medium",
    max_tokens: int = 32768,
    grader_timeout_s: float = 240.0,
    verify_container: bool = True,
    limiter: AdaptiveConcurrencyLimiter | None = None,
) -> dict[str, Any]:
    """Execute ``A_patchwork_m3`` (``R=1, E=1, V=0``) and grade its candidate diff."""
    t_total_0 = time.monotonic()

    t_m1_0 = time.monotonic()
    graph = build_graph(bundle.workspace_dir)
    m1_wall_s = round(time.monotonic() - t_m1_0, 6)

    t_m2_0 = time.monotonic()
    filtered = prepare_retrieval_graph(graph)
    seeds = map_seeds(filtered, bundle.pr_description)
    ranked = rank(filtered, seeds, top_k=15)
    ctx = assemble_context(filtered, ranked, max_tokens=3500, max_nodes=15)
    m2_wall_s = round(time.monotonic() - t_m2_0, 6)

    nodes_meta = [
        {
            "node_id": n.node_id,
            "kind": n.kind,
            "file_path": n.file_path,
            "start_line": n.start_line,
            "end_line": n.end_line,
        }
        for n in ctx.nodes
    ]
    user_prompt = _build_m3_user_prompt(bundle.pr_description, ctx.rendered_text, nodes_meta)
    messages = [
        {"role": "system", "content": _M3_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    slot_wait_s = 0.0
    if limiter is not None:
        t_slot_0 = time.monotonic()
        limiter.acquire()
        slot_wait_s = round(time.monotonic() - t_slot_0, 6)
        try:
            chat = call_vllm_chat(
                messages,
                vllm_base_url=vllm_base_url,
                model_name=model_name,
                temperature=0.0,
                max_tokens=max_tokens,
                reasoning_effort=reasoning_effort,
            )
        finally:
            limiter.release()
    else:
        chat = call_vllm_chat(
            messages,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            temperature=0.0,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
        )

    parse_error: str | None = None
    edits: list[dict[str, Any]] = []
    try:
        edits = extract_edit_plan(chat.content)
    except ValueError as exc:
        parse_error = str(exc)

    edit_outcomes: list[dict[str, Any]] = []
    touched_files: list[str] = []
    candidate_diff = ""

    with tempfile.TemporaryDirectory(prefix="pw-m3work-") as td:
        work_tree = Path(td) / "repo"
        shutil.copytree(bundle.workspace_dir, work_tree, symlinks=True)
        if edits:
            edit_outcomes, touched_files = apply_edit_plan_with_m3(work_tree, graph, edits)
            if touched_files:
                candidate_diff = _compute_workspace_diff(
                    bundle.workspace_dir, work_tree, touched_files
                )

    container_smoke: dict[str, Any] | None = None
    if verify_container:
        first_applied = next(
            (edits[o["edit_index"]] for o in edit_outcomes if o["status"] == "applied"),
            edits[0] if edits else None,
        )
        container_smoke = verify_patchwork_container(bundle, sample_edit=first_applied)

    grade = grade_patch_v2(bundle, candidate_diff, timeout_s=grader_timeout_s)
    total_wall_s = round(max(0.0, (time.monotonic() - t_total_0) - slot_wait_s), 6)

    n_gate_rejected = sum(1 for o in edit_outcomes if o["status"] == "gate_rejected")
    n_applied = sum(1 for o in edit_outcomes if o["status"] == "applied")
    return {
        "arm": "A_patchwork_m3",
        "regime": {"R": 1, "E": 1, "V": 0},
        "instance_id": bundle.instance_id,
        "turns": 1,
        "prompt_tokens": chat.prompt_tokens,
        "completion_tokens": chat.completion_tokens,
        "reasoning_tokens": chat.reasoning_tokens,
        "total_tokens": chat.total_tokens,
        "finish_reason": chat.finish_reason,
        "m1_wall_s": m1_wall_s,
        "m1_nodes": len(graph.nodes()),
        "m1_edges": len(graph.edges()),
        "m2_wall_s": m2_wall_s,
        "m2_context_tokens_est": ctx.total_tokens_est,
        "m2_context_node_ids": [n.node_id for n in ctx.nodes],
        "llm_wall_s": chat.wall_s,
        "llm_request_metrics": chat.request_metrics,
        "slot_wait_s": slot_wait_s,
        "wall_s": total_wall_s,
        "parse_error": parse_error,
        "edits_emitted": len(edits),
        "edits_applied": n_applied,
        "compile_gate_rejections": n_gate_rejected,
        "edit_outcomes": edit_outcomes,
        "patch_bytes": len(candidate_diff.encode("utf-8")),
        "patch_diff": candidate_diff,
        "container_deployment_smoke": container_smoke,
        "grade": grade.to_dict(),
    }


_MAX_HEADER_FILES = 8
_MAX_IMPORTS_PER_FILE = 25
_MAX_HEADER_CLASSES = 8
_MAX_MEMBERS_PER_CLASS = 40


def _max_fitting_prefix(text: str, budget: int) -> int:
    """Return the largest prefix length ``k`` with ``estimate_tokens(text[:k]) <= budget``."""
    if budget <= 0 or not text:
        return 0
    lo, hi = 0, len(text)
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if estimate_tokens(text[:mid]) <= budget:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _extract_file_imports(file_path: Path) -> list[str]:
    """Extract canonical top-level import statements from ``file_path`` via ``ast.parse``."""
    if not file_path.is_file():
        return []
    try:
        source_text = file_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source_text, filename=str(file_path))
    except (OSError, SyntaxError, ValueError):
        return []
    return [
        ast.unparse(stmt) for stmt in tree.body if isinstance(stmt, (ast.Import, ast.ImportFrom))
    ]


def _collect_ranked_files_and_classes(
    filtered: Graph,
    graph: Graph,
    ranked: Sequence[RankedNode],
    max_nodes: int,
) -> tuple[list[str], list[str]]:
    """Collect unique file paths and enclosing class IDs in descending retrieval rank order."""
    filtered_nodes = {node.id: node for node in filtered.nodes()}
    graph_nodes = {node.id: node for node in graph.nodes()}

    ranked_files: list[str] = []
    seen_files: set[str] = set()
    enclosing_classes: list[str] = []
    seen_classes: set[str] = set()

    for r_node in ranked[:max_nodes]:
        g_node = filtered_nodes.get(r_node.node_id) or graph_nodes.get(r_node.node_id)
        if g_node is None:
            continue
        rel_path = g_node.span.path
        if rel_path not in seen_files:
            seen_files.add(rel_path)
            ranked_files.append(rel_path)

        if "#" not in g_node.id:
            continue
        path_part, qualname = g_node.id.split("#", 1)
        if g_node.kind == NodeKind.CLASS:
            if g_node.id not in seen_classes:
                seen_classes.add(g_node.id)
                enclosing_classes.append(g_node.id)
        elif g_node.kind == NodeKind.FUNCTION and "." in qualname:
            parts = qualname.split(".")
            for i in range(len(parts) - 1, 0, -1):
                cand_id = f"{path_part}#{'.'.join(parts[:i])}"
                cand_node = filtered_nodes.get(cand_id) or graph_nodes.get(cand_id)
                if cand_node is not None and cand_node.kind == NodeKind.CLASS:
                    if cand_id not in seen_classes:
                        seen_classes.add(cand_id)
                        enclosing_classes.append(cand_id)
                    break

    return ranked_files, enclosing_classes


def _collect_class_members(filtered: Graph, graph: Graph, class_id: str) -> list[Node]:
    """Return direct member nodes of ``class_id`` sorted by source start line."""
    members: list[Node] = []
    seen_ids: set[str] = set()

    for edge in filtered.edges():
        if edge.kind == EdgeKind.CONTAINS and edge.src == class_id and edge.dst not in seen_ids:
            seen_ids.add(edge.dst)
            members.append(filtered.node(edge.dst))

    if not members:
        for edge in graph.edges():
            if edge.kind == EdgeKind.CONTAINS and edge.src == class_id and edge.dst not in seen_ids:
                dst_node = graph.node(edge.dst)
                if dst_node.kind in (NodeKind.FUNCTION, NodeKind.CLASS):
                    seen_ids.add(edge.dst)
                    members.append(dst_node)

    if not members:
        prefix = f"{class_id}."
        for node in filtered.nodes():
            if node.id.startswith(prefix) and "." not in node.id[len(prefix) :]:
                members.append(node)

    members.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))
    return members


def _select_lines_within_budget(lines: Sequence[str], token_budget: int) -> list[str]:
    selected: list[str] = []
    for line in lines:
        candidate = "\n".join([*selected, line])
        if estimate_tokens(candidate) <= token_budget:
            selected.append(line)
        else:
            break
    return selected


def _build_r1_header_section(
    workspace_dir: Path,
    filtered: Graph,
    graph: Graph,
    ranked_files: Sequence[str],
    enclosing_class_ids: Sequence[str],
    ranked_ids: set[str],
    *,
    header_token_cap: int,
) -> str:
    """Build a compact File Imports & Enclosing Class Member Index within ``header_token_cap``."""
    if header_token_cap <= 0:
        return ""

    import_lines: list[str] = []
    for rel_path in ranked_files[:_MAX_HEADER_FILES]:
        imps = _extract_file_imports(workspace_dir / rel_path)
        if not imps:
            continue
        shown = imps[:_MAX_IMPORTS_PER_FILE]
        rendered = "; ".join(shown)
        if len(imps) > _MAX_IMPORTS_PER_FILE:
            rendered += f"; ... (+{len(imps) - _MAX_IMPORTS_PER_FILE} more)"
        import_lines.append(f"- {rel_path}: {rendered}")

    filtered_nodes = {node.id: node for node in filtered.nodes()}
    graph_nodes = {node.id: node for node in graph.nodes()}
    class_lines: list[str] = []
    for class_id in enclosing_class_ids[:_MAX_HEADER_CLASSES]:
        members = _collect_class_members(filtered, graph, class_id)
        if not members:
            continue
        class_node = filtered_nodes.get(class_id) or graph_nodes.get(class_id)
        class_qual = class_id.split("#", 1)[-1]
        if len(members) > _MAX_MEMBERS_PER_CLASS:
            priority_ids = {
                m.id for m in members if m.id in ranked_ids or m.id.rsplit(".", 1)[-1] == "__init__"
            }
            kept: list[Node] = []
            for m in members:
                if m.id in priority_ids:
                    kept.append(m)
            for m in members:
                if len(kept) >= _MAX_MEMBERS_PER_CLASS:
                    break
                if m.id not in priority_ids:
                    kept.append(m)
            kept.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))
            extra_count = len(members) - len(kept)
        else:
            kept = members
            extra_count = 0

        member_spans: list[str] = []
        prefix = f"{class_qual}."
        for m in kept:
            m_qual = m.id.split("#", 1)[-1]
            short_m = m_qual[len(prefix) :] if m_qual.startswith(prefix) else m_qual.split(".")[-1]
            member_spans.append(f"{short_m}[{m.span.start_line}-{m.span.end_line}]")
        if extra_count > 0:
            member_spans.append(f"... (+{extra_count} more)")

        span_suffix = (
            f" [{class_node.span.start_line}-{class_node.span.end_line}]"
            if class_node is not None
            else ""
        )
        class_lines.append(f"- {class_id}{span_suffix}: {', '.join(member_spans)}")

    if not import_lines and not class_lines:
        return ""

    heading = "### File Imports & Class Member Index\n"
    imp_heading = "Imports:\n"
    cls_heading = "Class Members:\n"
    scaffold_tokens = estimate_tokens(
        heading + (imp_heading if import_lines else "") + (cls_heading if class_lines else "")
    )
    body_budget = max(0, header_token_cap - scaffold_tokens)
    if body_budget <= 0:
        return ""

    cls_raw_tokens = estimate_tokens("\n".join(class_lines)) if class_lines else 0
    imp_budget = (
        max(0, body_budget - min(body_budget // 2, cls_raw_tokens)) if class_lines else body_budget
    )
    selected_imports = _select_lines_within_budget(import_lines, imp_budget)
    used_imp_tokens = estimate_tokens("\n".join(selected_imports)) if selected_imports else 0
    cls_budget = max(0, body_budget - used_imp_tokens)
    selected_classes = _select_lines_within_budget(class_lines, cls_budget)

    parts: list[str] = [heading]
    if selected_imports:
        parts.append(imp_heading + "\n".join(selected_imports) + "\n")
    if selected_classes:
        if selected_imports:
            parts.append("\n")
        parts.append(cls_heading + "\n".join(selected_classes) + "\n")
    if not selected_imports and not selected_classes:
        return ""
    return "".join(parts).rstrip()


def _compose_r1_block(open_tag: str, header_section: str, code_text: str, close_tag: str) -> str:
    parts: list[str] = [open_tag]
    if header_section:
        parts.append(header_section.rstrip() + "\n\n")
    if code_text:
        parts.append(code_text.rstrip())
    parts.append(close_tag)
    return "".join(parts)


def build_r1_structural_context_block(
    workspace_dir: Path,
    graph: Graph,
    pr_description: str,
    *,
    max_tokens: int = 3500,
    max_nodes: int = 15,
) -> tuple[str, dict[str, Any]]:
    """Build a bounded (``<= max_tokens``) M1+M2 structural context block for ``R=1`` arms."""
    t_m2_0 = time.monotonic()
    filtered = prepare_retrieval_graph(graph)
    seeds = map_seeds(filtered, pr_description)
    try:
        ranked = rank(filtered, seeds, top_k=max_nodes)
    except RetrievalError as exc:
        _LOGGER.warning("M2 rank returned no candidates: %s", exc)
        ranked = []

    ranked_files, enclosing_classes = _collect_ranked_files_and_classes(
        filtered, graph, ranked, max_nodes
    )
    ranked_ids = {r.node_id for r in ranked[:max_nodes]}

    open_tag = (
        f'<m1_m2_structural_context token_budget="{max_tokens}" max_nodes="{max_nodes}">\n'
        "The code context below was pre-ranked statically from `/app` by Patchwork M1 "
        "(Tree-sitter code property graph) and M2 (BM25F + Personalized PageRank + "
        "Reciprocal Rank Fusion), paired with top-level file imports and enclosing class "
        "member line spans, to help reduce exploratory `grep`/`find` steps.\n"
        "Note: These ranked candidates are advisory retrieval hints only; inspect or edit "
        "any file or symbol in `/app` as needed to solve the issue.\n\n"
    )
    close_tag = "\n</m1_m2_structural_context>"

    wrapper_base_tokens = estimate_tokens(open_tag + close_tag)
    header_token_cap = min(
        1000,
        max_tokens // 3 if max_tokens >= 300 else max_tokens // 2,
        max(0, (max_tokens - wrapper_base_tokens) // 2),
    )
    header_section = _build_r1_header_section(
        workspace_dir,
        filtered,
        graph,
        ranked_files,
        enclosing_classes,
        ranked_ids,
        header_token_cap=header_token_cap,
    )

    wrapper_plus_header = _compose_r1_block(open_tag, header_section, "", close_tag)
    overhead_tokens = estimate_tokens(wrapper_plus_header)
    code_budget = max(1, max_tokens - overhead_tokens) if max_tokens > 0 else 0
    ctx = (
        assemble_context(filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes)
        if code_budget > 0
        else assemble_context(filtered, [], max_tokens=0, max_nodes=max_nodes)
    )
    full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    while estimate_tokens(full_block) > max_tokens and code_budget > 1:
        overshoot = estimate_tokens(full_block) - max_tokens
        code_budget = max(1, code_budget - max(1, overshoot))
        ctx = assemble_context(filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes)
        full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    included_nodes = [n.node_id for n in ctx.nodes]
    included_code_tokens = ctx.total_tokens_est

    if estimate_tokens(full_block) > max_tokens:
        included_nodes = []
        included_code_tokens = 0
        full_block = _compose_r1_block(open_tag, header_section, "", close_tag)
        if estimate_tokens(full_block) > max_tokens:
            header_section = ""
            full_block = _compose_r1_block(open_tag, "", "", close_tag)
        if estimate_tokens(full_block) > max_tokens:
            full_block = full_block[: _max_fitting_prefix(full_block, max_tokens)]

    total_r1_tokens_est = estimate_tokens(full_block)
    assert total_r1_tokens_est <= max_tokens
    m2_wall_s = round(time.monotonic() - t_m2_0, 6)

    meta: dict[str, Any] = {
        "ranked_node_ids": [r.node_id for r in ranked],
        "ranked_files": ranked_files,
        "enclosing_classes": enclosing_classes,
        "context_node_ids": included_nodes,
        "context_tokens_est": included_code_tokens,
        "header_tokens_est": estimate_tokens(header_section),
        "total_r1_tokens_est": total_r1_tokens_est,
        "m2_wall_s": m2_wall_s,
    }
    return full_block, meta


def compose_instruction_for_arm(
    base_instruction_md: str,
    *,
    r1_context_block: str | None,
) -> str:
    """Append the ``R=1`` structural context block verbatim when provided."""
    if not r1_context_block:
        return base_instruction_md
    return f"{base_instruction_md}\n\n{r1_context_block}\n"


def _build_agent_cmd(
    *,
    mswea_python: Path,
    bridge: Path,
    image: str,
    instruction_file: Path,
    out_json: Path,
    vllm_base_url: str,
    model_name: str,
    step_limit: int,
    command_timeout_s: int,
    reasoning_effort: str,
    enable_m3: bool,
    trajectory_out: Path | None = None,
) -> list[str]:
    """Construct the ``benchmarks/mswea_bridge.py`` CLI command for any factorial arm.

    When ``trajectory_out`` is given, every turn, token, and tool observation of
    the arm is persisted to ``<trajectory-dir>/<instance_id>/<arm_name>.trajectory.json``
    by mini-swe-agent (``--trajectory-out`` → ``agent_cfg["output_path"]``) for
    offline audit.
    """
    cmd = [
        str(mswea_python),
        str(bridge),
        "--image",
        image,
        "--instruction-file",
        str(instruction_file),
        "--out",
        str(out_json),
        "--vllm-base-url",
        vllm_base_url,
        "--model",
        model_name,
        "--step-limit",
        str(step_limit),
        "--command-timeout",
        str(command_timeout_s),
        "--reasoning-effort",
        reasoning_effort,
    ]
    if trajectory_out is not None:
        cmd.extend(["--trajectory-out", str(trajectory_out)])
    if enable_m3:
        cmd.append("--enable-m3")
    return cmd


def run_agent_arm(
    bundle: V2TaskBundle,
    *,
    arm_name: str,
    r1_context_block: str | None = None,
    r1_context_meta: dict[str, Any] | None = None,
    m1_wall_s: float = 0.0,
    m2_wall_s: float = 0.0,
    r1_max_tokens: int = 2500,
    r1_max_nodes: int = 15,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    mswea_python: Path = DEFAULT_MSWEA_PYTHON,
    step_limit: int = 30,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    limiter: AdaptiveConcurrencyLimiter | None = None,
    trajectory_dir: Path | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Execute one matched 2x2 factorial arm via ``mini-swe-agent`` and grade its diff.

    When ``trajectory_dir`` is given, the full agent trajectory (every turn,
    token, and tool observation) is persisted to
    ``<trajectory-dir>/<instance_id>/<arm_name>.trajectory.json`` for offline audit.
    When ``resume`` is True, reuses existing ``<arm_name>.eval_result.json`` if valid.
    """
    if arm_name not in ARM_FACTORS:
        raise EvalHarnessError(
            f"unknown factorial arm {arm_name!r}; expected one of {FACTORIAL_ARMS}"
        )

    if trajectory_dir is not None:
        eval_result_file = trajectory_dir / bundle.instance_id / f"{arm_name}.eval_result.json"
        if resume and eval_result_file.is_file():
            try:
                cached = json.loads(eval_result_file.read_text(encoding="utf-8"))
                if (
                    isinstance(cached, dict)
                    and cached.get("arm") == arm_name
                    and "grade" in cached
                    and "wall_s" in cached
                ):
                    _LOGGER.info(
                        "[%s] [RESUME] Reusing cached evaluation for %s from %s",
                        bundle.instance_id[:35],
                        arm_name,
                        eval_result_file.name,
                    )
                    return cached
            except Exception as exc:
                _LOGGER.warning(
                    "[%s] Failed to parse cached eval result %s: %s; re-running arm",
                    bundle.instance_id[:35],
                    eval_result_file,
                    exc,
                )

    if not mswea_python.is_file():
        raise EvalHarnessError(f"mini-swe-agent python not found: {mswea_python}")
    bridge = Path(__file__).resolve().parent / "mswea_bridge.py"
    if not bridge.is_file():
        raise EvalHarnessError(f"mswea_bridge.py not found: {bridge}")

    regime = dict(ARM_FACTORS[arm_name])
    is_r1 = regime["R"] == 1
    is_e1 = regime["E"] == 1

    t_total_0 = time.monotonic()

    resolved_r1_block = r1_context_block if is_r1 else None
    resolved_r1_meta = dict(r1_context_meta) if (is_r1 and r1_context_meta is not None) else None
    resolved_m1_wall_s = m1_wall_s if is_r1 else 0.0
    resolved_m2_wall_s = m2_wall_s if is_r1 else 0.0

    if is_r1 and resolved_r1_block is None:
        t_m1_0 = time.monotonic()
        graph = build_graph(bundle.workspace_dir)
        resolved_m1_wall_s = round(time.monotonic() - t_m1_0, 6)
        resolved_r1_block, resolved_r1_meta = build_r1_structural_context_block(
            bundle.workspace_dir,
            graph,
            bundle.pr_description,
            max_tokens=r1_max_tokens,
            max_nodes=r1_max_nodes,
        )
        resolved_m2_wall_s = float(resolved_r1_meta.get("m2_wall_s") or 0.0)
    elif is_r1 and resolved_r1_meta is not None and resolved_m2_wall_s == 0.0:
        resolved_m2_wall_s = float(resolved_r1_meta.get("m2_wall_s") or 0.0)

    instruction_text = compose_instruction_for_arm(
        bundle.instruction_md,
        r1_context_block=resolved_r1_block,
    )

    with tempfile.TemporaryDirectory(prefix=f"pw-{arm_name.lower()}-") as td:
        td_path = Path(td)
        inst_file = td_path / "instruction.md"
        inst_file.write_text(instruction_text, encoding="utf-8")
        out_json = td_path / "arm_result.json"

        trajectory_file = (
            (trajectory_dir / bundle.instance_id / f"{arm_name}.trajectory.json")
            if trajectory_dir is not None
            else None
        )
        if trajectory_file is not None:
            trajectory_file.parent.mkdir(parents=True, exist_ok=True)

        cmd = _build_agent_cmd(
            mswea_python=mswea_python,
            bridge=bridge,
            image=bundle.image,
            instruction_file=inst_file,
            out_json=out_json,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            step_limit=step_limit,
            command_timeout_s=command_timeout_s,
            reasoning_effort=reasoning_effort,
            enable_m3=is_e1,
            trajectory_out=trajectory_file,
        )
        env = dict(os.environ)
        env["MSWEA_COST_TRACKING"] = "ignore_errors"
        env["TMPDIR"] = "/tmp"

        def _invoke() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=max(600, step_limit * 60),
                check=False,
            )

        slot_wait_s = 0.0
        if limiter is not None:
            t_slot_0 = time.monotonic()
            limiter.acquire()
            slot_wait_s = round(time.monotonic() - t_slot_0, 6)
            try:
                proc = _invoke()
            finally:
                limiter.release()
        else:
            proc = _invoke()

        if proc.returncode != 0 or not out_json.is_file():
            err = (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()
            raise EvalHarnessError(
                f"{arm_name} bridge failed ({bundle.instance_id}): {err[-1500:]}"
            )
        bridge_data = json.loads(out_json.read_text(encoding="utf-8"))

    candidate_diff = str(bridge_data.get("patch_diff") or "")
    grade = grade_patch_v2(bundle, candidate_diff, timeout_s=grader_timeout_s)
    total_wall_s = round(max(0.0, (time.monotonic() - t_total_0) - slot_wait_s), 6)

    arm_outcome = {
        "arm": arm_name,
        "regime": regime,
        "instance_id": bundle.instance_id,
        "turns": int(bridge_data.get("turns") or 0),
        "exit_status": bridge_data.get("exit_status"),
        "prompt_tokens": int(bridge_data.get("prompt_tokens") or 0),
        "completion_tokens": int(bridge_data.get("completion_tokens") or 0),
        "reasoning_tokens": int(bridge_data.get("reasoning_tokens") or 0),
        "total_tokens": int(bridge_data.get("total_tokens") or 0),
        "agent_wall_s": float(bridge_data.get("agent_wall_s") or 0.0),
        "slot_wait_s": slot_wait_s,
        "wall_s": total_wall_s,
        "m1_wall_s": resolved_m1_wall_s,
        "m2_wall_s": resolved_m2_wall_s,
        "r1_context_meta": resolved_r1_meta,
        "m3_bridge_telemetry": bridge_data.get("m3_bridge_telemetry") if is_e1 else None,
        "patch_bytes": len(candidate_diff.encode("utf-8")),
        "patch_diff": candidate_diff,
        "grade": grade.to_dict(),
    }

    if trajectory_dir is not None:
        eval_result_file = trajectory_dir / bundle.instance_id / f"{arm_name}.eval_result.json"
        eval_result_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_eval = eval_result_file.with_suffix(".tmp")
        tmp_eval.write_text(json.dumps(arm_outcome, indent=2) + "\n", encoding="utf-8")
        tmp_eval.replace(eval_result_file)

    return arm_outcome


def run_react_arm(
    bundle: V2TaskBundle,
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    mswea_python: Path = DEFAULT_MSWEA_PYTHON,
    step_limit: int = 30,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    limiter: AdaptiveConcurrencyLimiter | None = None,
    trajectory_dir: Path | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Execute ``A1_react`` (``R=0, E=0, V=0``) via ``mini-swe-agent`` and grade its diff."""
    return run_agent_arm(
        bundle,
        arm_name="A1_react",
        vllm_base_url=vllm_base_url,
        model_name=model_name,
        mswea_python=mswea_python,
        step_limit=step_limit,
        command_timeout_s=command_timeout_s,
        reasoning_effort=reasoning_effort,
        grader_timeout_s=grader_timeout_s,
        limiter=limiter,
        trajectory_dir=trajectory_dir,
        resume=resume,
    )


def _evaluate_one_instance(
    bundle: V2TaskBundle,
    *,
    arms: Sequence[str],
    vllm_base_url: str,
    model_name: str,
    mswea_python: Path,
    react_step_limit: int,
    command_timeout_s: int = 60,
    reasoning_effort: str,
    grader_timeout_s: float,
    limiter: AdaptiveConcurrencyLimiter,
    r1_max_tokens: int = 2500,
    r1_max_nodes: int = 15,
    trajectory_dir: Path | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "instance_id": bundle.instance_id,
        "base_commit": bundle.base_commit,
        "image": bundle.image,
        "arms": {},
    }
    short_id = bundle.instance_id[:35]

    needs_r1 = any(ARM_FACTORS[arm]["R"] == 1 for arm in arms)
    r1_block: str | None = None
    r1_meta: dict[str, Any] | None = None
    m1_wall_s = 0.0
    m2_wall_s = 0.0
    if needs_r1:
        t_m1_0 = time.monotonic()
        graph = build_graph(bundle.workspace_dir)
        m1_wall_s = round(time.monotonic() - t_m1_0, 6)
        r1_block, r1_meta = build_r1_structural_context_block(
            bundle.workspace_dir,
            graph,
            bundle.pr_description,
            max_tokens=r1_max_tokens,
            max_nodes=r1_max_nodes,
        )
        m2_wall_s = float(r1_meta.get("m2_wall_s") or 0.0)

    for arm_name in arms:
        _LOGGER.info("[%s] >>> Starting %s arm...", short_id, arm_name)
        is_r1 = ARM_FACTORS[arm_name]["R"] == 1
        out["arms"][arm_name] = run_agent_arm(
            bundle,
            arm_name=arm_name,
            r1_context_block=r1_block if is_r1 else None,
            r1_context_meta=r1_meta if is_r1 else None,
            m1_wall_s=m1_wall_s if is_r1 else 0.0,
            m2_wall_s=m2_wall_s if is_r1 else 0.0,
            r1_max_tokens=r1_max_tokens,
            r1_max_nodes=r1_max_nodes,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            mswea_python=mswea_python,
            step_limit=react_step_limit,
            command_timeout_s=command_timeout_s,
            reasoning_effort=reasoning_effort,
            grader_timeout_s=grader_timeout_s,
            limiter=limiter,
            trajectory_dir=trajectory_dir,
            resume=resume,
        )
        res = out["arms"][arm_name]["grade"].get("resolved")
        turns = out["arms"][arm_name].get("turns")
        toks = out["arms"][arm_name].get("total_tokens")
        _LOGGER.info(
            "[%s] <<< %s finished: resolved=%s, turns=%s, tokens=%s",
            short_id,
            arm_name,
            res,
            turns,
            toks,
        )
    return out


def summarize_by_arm(
    results: Sequence[Mapping[str, Any]],
    arms: Sequence[str],
) -> dict[str, dict[str, Any]]:
    """Aggregate per-arm resolve rate, token usage, wall time, and turn counts."""
    summary_by_arm: dict[str, dict[str, Any]] = {}
    for arm_name in arms:
        arm_rows = [r["arms"][arm_name] for r in results if arm_name in r["arms"]]
        n = len(arm_rows)
        n_resolved = sum(1 for row in arm_rows if row["grade"]["resolved"])
        total_tokens = sum(int(row["total_tokens"]) for row in arm_rows)
        summary_by_arm[arm_name] = {
            "n_instances": n,
            "resolved_count": n_resolved,
            "resolve_rate": round(n_resolved / n, 4) if n else 0.0,
            "total_prompt_tokens": sum(int(row["prompt_tokens"]) for row in arm_rows),
            "total_completion_tokens": sum(int(row["completion_tokens"]) for row in arm_rows),
            "total_tokens": total_tokens,
            "mean_tokens": round(total_tokens / n, 3) if n else 0.0,
            "mean_wall_s": round(sum(float(row["wall_s"]) for row in arm_rows) / n, 3)
            if n
            else 0.0,
            "mean_turns": round(sum(int(row["turns"]) for row in arm_rows) / n, 3) if n else 0.0,
        }
    return summary_by_arm


def compute_factorial_effects(
    summary_by_arm: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute Montgomery 2x2 factorial main effects (``delta_R``, ``delta_E``) and ``delta_RE``.

    Follows Montgomery (*Design and Analysis of Experiments*, 10th ed., Ch. 6)
    for ``2^2`` factorials over cell means ``y_{R,E}``:

    * ``delta_R = 0.5 * ((y_{1,0} - y_{0,0}) + (y_{1,1} - y_{0,1}))``
    * ``delta_E = 0.5 * ((y_{0,1} - y_{0,0}) + (y_{1,1} - y_{1,0}))``
    * ``delta_RE = 0.5 * ((y_{1,1} - y_{0,1}) - (y_{1,0} - y_{0,0}))``
    * ``did_RE = (y_{1,1} - y_{0,1}) - (y_{1,0} - y_{0,0})``

    When only a subset of matched pairs is present, computes available within-level
    contrasts and leaves unidentifiable terms as ``None``.
    """
    active = {
        arm: summary_by_arm[arm]
        for arm in FACTORIAL_ARMS
        if arm in summary_by_arm and int(summary_by_arm[arm].get("n_instances", 0)) > 0
    }
    metrics_out: dict[str, dict[str, float | None]] = {}
    metric_keys = ("resolve_rate", "total_tokens", "mean_tokens", "mean_turns", "mean_wall_s")
    for key in metric_keys:
        vals = {arm: float(row.get(key, 0.0)) for arm, row in active.items()}
        r_at_e0 = (
            round(vals["A5_context"] - vals["A1_react"], 6)
            if "A5_context" in vals and "A1_react" in vals
            else None
        )
        r_at_e1 = (
            round(vals["A7_patchwork"] - vals["A3_edit"], 6)
            if "A7_patchwork" in vals and "A3_edit" in vals
            else None
        )
        e_at_r0 = (
            round(vals["A3_edit"] - vals["A1_react"], 6)
            if "A3_edit" in vals and "A1_react" in vals
            else None
        )
        e_at_r1 = (
            round(vals["A7_patchwork"] - vals["A5_context"], 6)
            if "A7_patchwork" in vals and "A5_context" in vals
            else None
        )

        r_pairs = [d for d in (r_at_e0, r_at_e1) if d is not None]
        e_pairs = [d for d in (e_at_r0, e_at_r1) if d is not None]
        delta_r = round(sum(r_pairs) / len(r_pairs), 6) if r_pairs else None
        delta_e = round(sum(e_pairs) / len(e_pairs), 6) if e_pairs else None
        did_re = (
            round(r_at_e1 - r_at_e0, 6) if (r_at_e0 is not None and r_at_e1 is not None) else None
        )
        delta_re = round(0.5 * did_re, 6) if did_re is not None else None
        joint_a7_vs_a1 = (
            round(vals["A7_patchwork"] - vals["A1_react"], 6)
            if "A7_patchwork" in vals and "A1_react" in vals
            else None
        )

        metrics_out[key] = {
            "delta_R": delta_r,
            "delta_E": delta_e,
            "delta_RE": delta_re,
            "did_RE": did_re,
            "simple_R_at_E0": r_at_e0,
            "simple_R_at_E1": r_at_e1,
            "simple_E_at_R0": e_at_r0,
            "simple_E_at_R1": e_at_r1,
            "joint_A7_minus_A1": joint_a7_vs_a1,
        }

    return {
        "complete_2x2": len(active) == len(FACTORIAL_ARMS),
        "arms_present": [arm for arm in FACTORIAL_ARMS if arm in active],
        "metrics": metrics_out,
    }


def run_evaluation(
    instance_ids: Sequence[str],
    *,
    arms: Sequence[str] = FACTORIAL_ARMS,
    initial_concurrency: int = 4,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    metrics_url: str = DEFAULT_METRICS_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    mswea_python: Path = DEFAULT_MSWEA_PYTHON,
    react_step_limit: int = 30,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    verify_container: bool = False,
    sample_interval_s: float = 2.0,
    monitor_patience: int = 2,
    r1_max_tokens: int = 2500,
    r1_max_nodes: int = 15,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    out_path: Path | None = None,
    hiccup_log: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run matched 2x2 factorial arms across ``instance_ids`` under adaptive vLLM concurrency."""
    selected_arms = tuple(arms)
    if not selected_arms:
        raise EvalHarnessError("at least one factorial arm must be selected")
    unknown_arms = [arm for arm in selected_arms if arm not in ARM_FACTORS]
    if unknown_arms:
        raise EvalHarnessError(
            f"unknown factorial arm(s) {unknown_arms!r}; expected subset of {FACTORIAL_ARMS}"
        )

    default_hiccups = [
        {
            "timestamp_utc": "2026-11-17T12:10:00Z",
            "event": "Host system reboot during N=1 multi-repo evaluation sweep",
            "impact": (
                "Interrupted rollout instance_6b32 arm A7_patchwork; "
                "prior memory-only aggregation lost"
            ),
            "remedy": (
                "Implemented per-arm atomic checkpointing (.eval_result.json), "
                "--resume flag, and incremental partial report streaming"
            ),
        }
    ]
    resolved_hiccups = list(hiccup_log) if hiccup_log is not None else default_hiccups

    commits = resolve_base_commit_map()
    bundles: list[V2TaskBundle] = []
    image_pulls: list[dict[str, Any]] = []
    for iid in instance_ids:
        bundle = ensure_v2_task_bundle(iid, base_commit_map=commits)
        bundles.append(bundle)
        image_pulls.append(ensure_v2_image(bundle.image))

    container_smoke: dict[str, Any] | None = None
    if verify_container and bundles:
        container_smoke = verify_patchwork_container(bundles[0])

    ladder = tuple(c for c in (4, 2, 1) if c <= initial_concurrency) or (1,)
    limiter = AdaptiveConcurrencyLimiter(initial_limit=ladder[0])
    monitor = AdaptiveConcurrencyMonitor(
        ladder=ladder,
        min_tok_per_s=100.0,
        patience=monitor_patience,
        limiter=limiter,
    )
    worker = VllmMonitorWorker(monitor, metrics_url=metrics_url, interval_s=sample_interval_s)

    t0 = time.monotonic()
    worker.start()
    results: list[dict[str, Any]] = []
    try:
        max_workers = min(len(bundles), ladder[0]) or 1
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [
                pool.submit(
                    _evaluate_one_instance,
                    bundle,
                    arms=selected_arms,
                    vllm_base_url=vllm_base_url,
                    model_name=model_name,
                    mswea_python=mswea_python,
                    react_step_limit=react_step_limit,
                    command_timeout_s=command_timeout_s,
                    reasoning_effort=reasoning_effort,
                    grader_timeout_s=grader_timeout_s,
                    limiter=limiter,
                    r1_max_tokens=r1_max_tokens,
                    r1_max_nodes=r1_max_nodes,
                    trajectory_dir=trajectory_dir,
                    resume=resume,
                )
                for bundle in bundles
            ]
            for fut in futs:
                instance_res = fut.result()
                results.append(instance_res)
                if out_path is not None:
                    try:
                        partial_summary = summarize_by_arm(results, selected_arms)
                        partial_effects = compute_factorial_effects(partial_summary)
                        partial_report = {
                            "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "model": model_name,
                            "vllm_base_url": vllm_base_url,
                            "e1_note": E1_DIAGNOSTIC_NOTE,
                            "arms": list(selected_arms),
                            "arm_factors": {arm: dict(ARM_FACTORS[arm]) for arm in selected_arms},
                            "total_wall_s": round(time.monotonic() - t0, 3),
                            "hiccup_log": resolved_hiccups,
                            "summary_by_arm": partial_summary,
                            "factorial_effects": partial_effects,
                            "instances": results,
                        }
                        out_path.parent.mkdir(parents=True, exist_ok=True)
                        tmp_out = out_path.with_suffix(".tmp")
                        tmp_out.write_text(
                            json.dumps(partial_report, indent=2) + "\n",
                            encoding="utf-8",
                        )
                        tmp_out.replace(out_path)
                    except Exception as exc:
                        _LOGGER.warning("Failed writing partial report to %s: %s", out_path, exc)
    finally:
        worker.stop()
        worker.poll_once()

    wall_s = round(time.monotonic() - t0, 3)
    summary_by_arm = summarize_by_arm(results, selected_arms)
    factorial_effects = compute_factorial_effects(summary_by_arm)

    report: dict[str, Any] = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": model_name,
        "vllm_base_url": vllm_base_url,
        "e1_note": E1_DIAGNOSTIC_NOTE,
        "arms": list(selected_arms),
        "arm_factors": {arm: dict(ARM_FACTORS[arm]) for arm in selected_arms},
        "total_wall_s": wall_s,
        "hiccup_log": resolved_hiccups,
        "image_info": image_pulls,
        "vllm_monitor": monitor.summary_dict(),
        "vllm_scrape_errors": worker.scrape_errors,
        "summary_by_arm": summary_by_arm,
        "factorial_effects": factorial_effects,
        "instances": results,
    }
    if container_smoke is not None:
        report["container_deployment_smoke"] = container_smoke
    return report


def _resolve_instance_arg(spec: str) -> list[str]:
    cleaned = spec.strip()
    if cleaned == "smoke1":
        return [HELD_OUT_QUTEBROWSER_SMOKE_5[0]]
    if cleaned == "smoke5":
        return list(HELD_OUT_QUTEBROWSER_SMOKE_5)
    if cleaned == "extra5":
        return list(HELD_OUT_QUTEBROWSER_EXTRA_5)
    if cleaned == "eval10":
        return list(HELD_OUT_QUTEBROWSER_EVAL_10)
    if cleaned in ("mr_smoke", "mr-smoke"):
        return [
            HELD_OUT_QUTEBROWSER_SMOKE_5[0],
            HELD_OUT_QUTEBROWSER_SMOKE_5[1],
            "instance_internetarchive__openlibrary-111347e9583372e8ef91c82e0612ea437ae3a9c9-v2d9a6c849c60ed19fd0858ce9e40b7cc8e097e59",
            "instance_internetarchive__openlibrary-1351c59fd43689753de1fca32c78d539a116ffc1-v29f82c9cf21d57b242f8d8b0e541525d259e2d63",
        ]
    parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError("instance selection cannot be empty")
    return parts


def _resolve_arms_arg(spec: str) -> tuple[str, ...]:
    cleaned = spec.strip()
    if cleaned == "all":
        return FACTORIAL_ARMS
    if cleaned == "both":
        return ("A1_react", "A7_patchwork")
    parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError("arm selection cannot be empty")
    invalid = [part for part in parts if part not in ARM_FACTORS]
    if invalid:
        raise ValueError(
            f"unknown arm(s) {invalid!r}; valid arms: {', '.join(FACTORIAL_ARMS)}, 'all', 'both'"
        )
    return tuple(dict.fromkeys(parts))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--instances",
        default="smoke1",
        help=(
            "'smoke1', 'smoke5', 'extra5', 'eval10', or comma-separated V2 qutebrowser instance_ids"
        ),
    )
    parser.add_argument(
        "--arms",
        default="all",
        help=(
            "Evaluation arms: 'all' (4 factorial arms), 'both' (A1_react,A7_patchwork), "
            "or comma-separated subset of FACTORIAL_ARMS"
        ),
    )
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--vllm-base-url", default=DEFAULT_VLLM_BASE_URL)
    parser.add_argument("--metrics-url", default=DEFAULT_METRICS_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--mswea-python", type=Path, default=DEFAULT_MSWEA_PYTHON)
    parser.add_argument("--react-step-limit", type=int, default=30)
    parser.add_argument("--command-timeout", type=int, default=60)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--grader-timeout-s", type=float, default=240.0)
    parser.add_argument("--r1-max-tokens", type=int, default=2500)
    parser.add_argument("--r1-max-nodes", type=int, default=15)
    parser.add_argument(
        "--trajectory-dir",
        type=Path,
        default=DEFAULT_TRAJECTORY_DIR,
        help=(
            "Directory to persist per-arm mini-swe-agent trajectories "
            "(`<dir>/<instance_id>/<arm_name>.trajectory.json`) for offline audit"
        ),
    )
    parser.add_argument(
        "--verify-patchwork-container",
        action=argparse.BooleanOptionalAction,
        default=False,
    )
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Reuse existing completed per-arm eval_result.json files if present",
    )
    parser.add_argument(
        "--hiccup-note",
        default=None,
        help="Optional additional hiccup/recovery event description for report metadata",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("scratch/final1-eval-report.json"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        instance_ids = _resolve_instance_arg(args.instances)
        arms = _resolve_arms_arg(args.arms)
    except ValueError as exc:
        parser.error(str(exc))

    hiccups = None
    if args.hiccup_note:
        hiccups = [
            {
                "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "event": "Operational hiccup",
                "impact": args.hiccup_note,
                "remedy": "Resumed via atomic checkpointing",
            }
        ]

    report = run_evaluation(
        instance_ids,
        arms=arms,
        initial_concurrency=args.concurrency,
        vllm_base_url=args.vllm_base_url,
        metrics_url=args.metrics_url,
        model_name=args.model,
        mswea_python=args.mswea_python,
        react_step_limit=args.react_step_limit,
        command_timeout_s=args.command_timeout,
        reasoning_effort=args.reasoning_effort,
        grader_timeout_s=args.grader_timeout_s,
        verify_container=args.verify_patchwork_container,
        r1_max_tokens=args.r1_max_tokens,
        r1_max_nodes=args.r1_max_nodes,
        trajectory_dir=args.trajectory_dir,
        resume=args.resume,
        out_path=args.out,
        hiccup_log=hiccups,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary_by_arm"], indent=2))
    print(json.dumps(report["factorial_effects"], indent=2))
    print(f"Wrote report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
