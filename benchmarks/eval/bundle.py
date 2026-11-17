"""Task bundle resolution and Docker image management for SWE-bench Pro V2."""

from __future__ import annotations

import ast
import json
import logging
import re
import shutil
import subprocess
import time
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from patchwork.m3_editing import is_docker_available

DEFAULT_VLLM_BASE_URL = "http://127.0.0.1:18020/v1"
DEFAULT_MODEL_NAME = "qwen3.8-27b"
DEFAULT_MSWEA_PYTHON = Path("/tmp/mswea-venv/bin/python")
DEFAULT_V2_TASKS_DIR = Path("data/swe-bench-pro/v2-tasks")
DEFAULT_WORKSPACES_DIR = Path("data/swe-bench-pro/workspaces")
DEFAULT_SWEBENCH_RAW = Path("data/swe-bench-pro/raw/v1-test-00000-of-00001.parquet")
DEFAULT_TRAJECTORY_DIR = Path("benchmarks/results/trajectories")
SWEBENCH_V2_RAW_BASE = "https://raw.githubusercontent.com/scaleapi/SWE-bench_Pro-os/main/v2/tasks"
SWEBENCH_V2_IMAGE_PREFIX = "ghcr.io/scaleapi/swe-bench_pro-v2"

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

E1_DIAGNOSTIC_NOTE = (
    "benchmarks/e1/ (psf/requests 2.34.2) provides retrieval-only ground truth "
    "(labels.json + issue-*.txt on the already-fixed 2.34.2 snapshot, with no "
    "pre-fix base commits or fail_to_pass test patches); its M2 localization "
    "results are recorded in benchmarks/results/m2-e1.json."
)

_LOGGER = logging.getLogger("patchwork.final1_eval.bundle")
_PR_DESC_RE = re.compile(r"<pr_description>\s*(.*?)\s*</pr_description>", re.DOTALL)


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
    stripped = instance_id.removeprefix("instance_")
    repo_slug = stripped.rsplit("-", 2)[0] if stripped.count("-") >= 2 else stripped.split("-")[0]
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


def resolve_instance_arg(spec: str) -> list[str]:
    """Resolve instance preset or comma-separated list into concrete instance IDs."""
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
