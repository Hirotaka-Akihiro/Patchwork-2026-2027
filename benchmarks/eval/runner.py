"""Sequential evaluation runner for the 4-arm ``lit-4arm-v1`` literature study.

Supports both SWE-bench Pro V2 and SWE-rebench task bundles through a single
per-arm code path: every arm receives the exact identical raw problem
statement (no ``<repository_context>`` injection), is executed via
``benchmarks/mswea_bridge.py`` with ``--mode <arm.tool_mode>`` and
(optionally) ``--repo-root <repo_root>`` for context arms, and is graded
with the benchmark-appropriate Docker grader.

Arms execute strictly sequentially (``n=1``) per instance in
:func:`latin_square_arm_order` to counteract execution-order effects.  Each
per-arm result is cached crash-safely under the ``lit-4arm-v1`` contract
fingerprint; resuming an evaluation skips valid non-infrastructure-failed
completed arms and re-runs missing or infrastructure-failed arms.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import (
    E1_DIAGNOSTIC_NOTE,
    EvalHarnessError,
    V2TaskBundle,
    ensure_v2_image,
    ensure_v2_task_bundle,
    resolve_base_commit_map,
)
from benchmarks.eval.factorial import (
    ARM_BY_NAME,
    ARM_FACTORS,
    LIT_4ARM_CONTRACT_VERSION,
    build_evaluation_report,
    latin_square_arm_order,
    load_valid_cached_arm,
    make_arm_cache_config,
    short_instance_slug,
    write_atomic_json,
)
from benchmarks.eval.grader import grade_patch_v2
from benchmarks.eval.rebench import (
    DEFAULT_REBENCH_PARQUET,
    DEFAULT_REBENCH_WORKSPACES,
    RebenchTaskBundle,
    build_rebench_bundle,
    extract_workspace_from_image,
    grade_patch_rebench,
    load_rebench_row,
    select_preregistered_candidates,
    verify_rebench_gold_and_empty,
)
from benchmarks.eval.vllm import (
    DEFAULT_METRICS_URL,
    DEFAULT_MODEL_NAME,
    DEFAULT_VLLM_BASE_URL,
    build_agent_cmd,
    compute_metrics_delta,
    scrape_vllm_metrics,
)

DEFAULT_PYTHON = Path(os.environ.get("PW_AGENT_PYTHON", sys.executable))

# Task bundles share a structural interface (``instance_id``, ``base_commit``,
# ``image``, ``instruction_md``, ``pr_description``, ``workspace_dir``,
# ``fail_to_pass``, ``pass_to_pass``, ``selected_test_files``) so both
# SWE-bench Pro V2 and SWE-rebench bundles flow through the same arm/eval
# helpers.
TaskBundle = V2TaskBundle | RebenchTaskBundle

BENCHMARK_SWEBENCH_PRO_V2 = "swebench-pro-v2"
BENCHMARK_SWE_REBENCH = "swe-rebench"

# SWE-bench Pro §5 defaults.
DEFAULT_STEP_LIMIT = 50
DEFAULT_COMMAND_TIMEOUT_S = 60
DEFAULT_GRADER_TIMEOUT_S = 240.0
DEFAULT_WALL_TIME_LIMIT_SECONDS = 1800
DEFAULT_TEMPERATURE = 1.0
DEFAULT_TOP_P = 0.95
DEFAULT_TOP_K = 20
DEFAULT_SEED = 42
DEFAULT_REASONING_EFFORT = "medium"

_LOGGER = logging.getLogger("patchwork.eval.runner")


# ---------------------------------------------------------------------------
# Bundle helpers
# ---------------------------------------------------------------------------


def ensure_rebench_bundle(
    instance_id: str,
    *,
    parquet_path: Path = DEFAULT_REBENCH_PARQUET,
    workspaces_dir: Path = DEFAULT_REBENCH_WORKSPACES,
    pull_image: bool = True,
    grader_timeout_s: float = DEFAULT_GRADER_TIMEOUT_S,
) -> tuple[RebenchTaskBundle, dict[str, Any]]:
    """Resolve one SWE-rebench instance to a :class:`RebenchTaskBundle`.

    Builds the bundle from the leaderboard parquet, ensures the Docker image
    is present, and lazily extracts (and caches) the repo workspace from the
    image on first use. Returns ``(bundle, image_pull_info)``.
    """
    row = load_rebench_row(parquet_path, instance_id)
    image = str(row.get("docker_image") or row.get("image_name") or "")
    if not image:
        raise EvalHarnessError(f"SWE-rebench row has no docker_image: {instance_id}")
    pull_info = ensure_v2_image(image) if pull_image else {"image": image, "pulled": False}
    workspace_dir = workspaces_dir / instance_id
    extract_workspace_from_image(image, workspace_dir)
    bundle = build_rebench_bundle(row, workspace_dir=workspace_dir)
    return bundle, pull_info


def _grade_bundle(bundle: TaskBundle, patch_text: str, *, grader_timeout_s: float) -> Any:
    """Dispatch to the benchmark-appropriate Docker grader."""
    if isinstance(bundle, RebenchTaskBundle):
        return grade_patch_rebench(bundle, patch_text, timeout_s=grader_timeout_s)
    return grade_patch_v2(bundle, patch_text, timeout_s=grader_timeout_s)


# ---------------------------------------------------------------------------
# Gold-gate helpers (swe-rebench)
# ---------------------------------------------------------------------------


def _gold_check_cache_path(bundle: RebenchTaskBundle) -> Path:
    """Cache path for an instance's outcome-independent gold+empty verdict."""
    return bundle.workspace_dir.parent / f".gold_check_{bundle.instance_id}.json"


def _gold_gate_reason(verdict: dict[str, Any]) -> str:
    """Human-readable reason for a gold-gate failure (priority-ordered)."""
    gold = verdict.get("gold") or {}
    sandbox = gold.get("sandbox_outcome") or {}
    if isinstance(sandbox, dict) and sandbox.get("status") == "unavailable":
        return "docker_image_or_container_failed"
    if verdict.get("empty_resolved"):
        return "empty_patch_passes_all_f2p"
    return "gold_patch_does_not_resolve"


def _run_gold_gate(
    bundle: RebenchTaskBundle,
    *,
    grader_timeout_s: float,
) -> dict[str, Any]:
    """Run (or load from cache) the outcome-independent gold+empty verification.

    The verdict is cached at ``.gold_check_<instance_id>.json`` in the parent
    of the bundle's workspace directory, so resumed runs skip the Docker work
    entirely.
    """
    cache_path = _gold_check_cache_path(bundle)
    if cache_path.is_file():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass  # corrupt cache — fall through to re-run
    verdict = verify_rebench_gold_and_empty(bundle, timeout_s=grader_timeout_s)
    write_atomic_json(cache_path, verdict)
    return verdict


# ---------------------------------------------------------------------------
# Per-arm execution
# ---------------------------------------------------------------------------


def run_agent_arm(
    bundle: TaskBundle,
    *,
    arm_name: str,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    python_exe: Path = DEFAULT_PYTHON,
    step_limit: int = DEFAULT_STEP_LIMIT,
    command_timeout_s: int = DEFAULT_COMMAND_TIMEOUT_S,
    wall_time_limit_s: int = DEFAULT_WALL_TIME_LIMIT_SECONDS,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    grader_timeout_s: float = DEFAULT_GRADER_TIMEOUT_S,
    temperature: float = DEFAULT_TEMPERATURE,
    top_p: float = DEFAULT_TOP_P,
    top_k: int = DEFAULT_TOP_K,
    seed: int = DEFAULT_SEED,
    repo_root: Path | None = None,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    cache_config: dict[str, Any] | None = None,
    benchmark: str = BENCHMARK_SWEBENCH_PRO_V2,
    bridge_contract: str = LIT_4ARM_CONTRACT_VERSION,
) -> dict[str, Any]:
    """Execute one 4-arm factorial arm via ``benchmarks/mswea_bridge.py`` and grade.

    Every arm receives the exact identical raw problem statement — no
    ``<repository_context>`` injection, no tool advertising.  The arm's
    ``tool_mode`` (from :data:`ARM_BY_NAME`) selects the bridge ``--mode``
    value; context arms (``context == 1``) also receive ``--repo-root``.

    When ``cache_config`` is supplied and ``resume=True``, a valid cached
    arm result (matching the config fingerprint) is returned without
    re-execution.
    """
    if arm_name not in ARM_BY_NAME:
        raise EvalHarnessError(
            f"unknown factorial arm {arm_name!r}; expected one of {tuple(ARM_BY_NAME.keys())}"
        )

    arm = ARM_BY_NAME[arm_name]
    regime = ARM_FACTORS[arm_name]

    resolved_cache_cfg = cache_config

    if resume:
        cached = load_valid_cached_arm(
            trajectory_dir,
            bundle.instance_id,
            arm_name,
            expected_config=resolved_cache_cfg,
        )
        if cached is not None:
            _LOGGER.info("[%s] [RESUME] Reusing cached %s", bundle.instance_id[:35], arm_name)
            return cached

    if not python_exe.is_file():
        raise EvalHarnessError(f"python interpreter not found: {python_exe}")
    bridge = Path(__file__).resolve().parents[1] / "mswea_bridge.py"
    if not bridge.is_file():
        raise EvalHarnessError(f"mswea_bridge.py not found: {bridge}")

    t_total_0 = time.monotonic()

    # Every arm gets the exact identical raw problem statement.
    instruction_text = bundle.instruction_md

    with tempfile.TemporaryDirectory(prefix=f"pw-{arm_name.lower()}-") as td:
        td_path = Path(td)
        inst_file = td_path / "instruction.md"
        inst_file.write_text(instruction_text, encoding="utf-8")
        out_json = td_path / "arm_result.json"

        instance_slug = short_instance_slug(bundle.instance_id)
        trajectory_file = (
            (trajectory_dir / instance_slug / f"{arm_name}.traj.json")
            if trajectory_dir is not None
            else None
        )
        if trajectory_file is not None:
            trajectory_file.parent.mkdir(parents=True, exist_ok=True)

        # ``--repo-root`` is ALWAYS forwarded for context arms (context == 1):
        # the bundle's base-commit workspace is the host repo the M2 EntityIndex
        # is built from. A context arm must never run with a missing repo root.
        effective_repo_root: Path | None = None
        if arm.context == 1:
            effective_repo_root = repo_root if repo_root is not None else bundle.workspace_dir
            if not effective_repo_root.is_dir():
                raise EvalHarnessError(
                    f"{arm_name} requires a host workspace at base_commit for the M2 "
                    f"EntityIndex, but {effective_repo_root} is missing"
                )

        cmd = build_agent_cmd(
            python_exe=python_exe,
            bridge=bridge,
            image=bundle.image,
            instruction_file=inst_file,
            out_json=out_json,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            step_limit=step_limit,
            command_timeout_s=command_timeout_s,
            wall_time_limit_s=wall_time_limit_s,
            reasoning_effort=reasoning_effort,
            tool_mode=arm.tool_mode,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            seed=seed,
            trajectory_out=trajectory_file,
            repo_root=effective_repo_root,
        )

        pw_repo_root = str(bridge.resolve().parents[1])
        env = dict(os.environ)
        env["MSWEA_COST_TRACKING"] = "ignore_errors"
        env["PYTHONPATH"] = (
            f"{pw_repo_root}{os.pathsep}{env['PYTHONPATH']}"
            if env.get("PYTHONPATH")
            else pw_repo_root
        )
        if os.name == "posix":
            env["TMPDIR"] = "/tmp"

        proc = subprocess.run(
            cmd,
            cwd=pw_repo_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=max(600, step_limit * 60),
            check=False,
        )
        if proc.returncode != 0 or not out_json.is_file():
            err = (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()
            raise EvalHarnessError(
                f"{arm_name} bridge failed ({bundle.instance_id}): {err[-1500:]}"
            )
        bridge_data = json.loads(out_json.read_text(encoding="utf-8"))

    candidate_diff = str(bridge_data.get("patch_diff") or "")
    grade = _grade_bundle(bundle, candidate_diff, grader_timeout_s=grader_timeout_s)
    total_wall_s = round(time.monotonic() - t_total_0, 6)

    # Extract 4-arm telemetry from the bridge result.
    ed_tel = bridge_data.get("editor_telemetry") or {}
    if not isinstance(ed_tel, dict):
        ed_tel = {}
    graph_build_s = float(ed_tel.get("graph_build_s") or 0.0)
    tool_calls_by_name = ed_tel.get("tool_calls_by_name") or {}
    if not isinstance(tool_calls_by_name, dict):
        tool_calls_by_name = {}
    edit_syntax_rejections = int(ed_tel.get("edit_syntax_rejections") or 0)

    arm_outcome: dict[str, Any] = {
        "arm": arm_name,
        "regime": regime,
        "cache_config": resolved_cache_cfg,
        "instance_id": bundle.instance_id,
        "turns": int(bridge_data.get("turns") or 0),
        "steps": int(bridge_data.get("turns") or 0),
        "exit_status": bridge_data.get("exit_status"),
        "prompt_tokens": int(bridge_data.get("prompt_tokens") or 0),
        "completion_tokens": int(bridge_data.get("completion_tokens") or 0),
        "reasoning_tokens": int(bridge_data.get("reasoning_tokens") or 0),
        "total_tokens": int(bridge_data.get("total_tokens") or 0),
        "agent_wall_s": float(bridge_data.get("agent_wall_s") or 0.0),
        "wall_time_s": total_wall_s,
        "graph_build_s": graph_build_s,
        "tool_calls_by_name": tool_calls_by_name,
        "edit_syntax_rejections": edit_syntax_rejections,
        "editor_telemetry": bridge_data.get("editor_telemetry"),
        "m4_telemetry": None,
        "finish_length_hits": int(bridge_data.get("finish_length_hits") or 0),
        "bash_tracked_edits": list(bridge_data.get("bash_tracked_edits") or []),
        "patch_bytes": len(candidate_diff.encode("utf-8")),
        "patch_diff": candidate_diff,
        "grade": grade.to_dict(),
    }

    if trajectory_dir is not None:
        eval_result_file = (
            trajectory_dir / short_instance_slug(bundle.instance_id) / f"{arm_name}.eval.json"
        )
        write_atomic_json(eval_result_file, arm_outcome)

    return arm_outcome


def evaluate_instance(
    bundle: TaskBundle,
    *,
    arms: list[str],
    vllm_base_url: str,
    model_name: str,
    python_exe: Path,
    step_limit: int = DEFAULT_STEP_LIMIT,
    command_timeout_s: int = DEFAULT_COMMAND_TIMEOUT_S,
    wall_time_limit_s: int = DEFAULT_WALL_TIME_LIMIT_SECONDS,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    grader_timeout_s: float = DEFAULT_GRADER_TIMEOUT_S,
    temperature: float = DEFAULT_TEMPERATURE,
    top_p: float = DEFAULT_TOP_P,
    top_k: int = DEFAULT_TOP_K,
    seed: int = DEFAULT_SEED,
    repo_root: Path | None = None,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    cache_config: dict[str, Any] | None = None,
    benchmark: str = BENCHMARK_SWEBENCH_PRO_V2,
    bridge_contract: str = LIT_4ARM_CONTRACT_VERSION,
    instance_idx: int = 0,
    total_instances: int = 1,
) -> dict[str, Any]:
    """Evaluate all selected arms sequentially for a single task bundle.

    Arms are executed in :func:`latin_square_arm_order` (rotated by
    ``instance_idx``) to counteract execution-order effects.  Every arm
    receives the exact identical raw problem statement.

    ``total_instances`` is the count of gold-verified instances in the run;
    it is used only to render the ``[i/N]`` progress prefix so live runs are
    100% observable (``[i/N] <instance> <arm> pos=<p>: ...``).
    """
    out: dict[str, Any] = {
        "instance_id": bundle.instance_id,
        "base_commit": bundle.base_commit,
        "image": bundle.image,
        "benchmark": benchmark,
        "arms": {},
    }
    short_id = bundle.instance_id[:35]
    instance_num = instance_idx + 1
    total = max(total_instances, 1)

    ordered = latin_square_arm_order(arms, instance_idx)
    for position, arm_name in enumerate(ordered):
        prefix = f"[{instance_num}/{total}] {short_id} {arm_name} pos={position}"
        print(f"{prefix}:", flush=True)
        _LOGGER.info("[%s] >>> Starting %s arm (position %d)...", short_id, arm_name, position)
        out["arms"][arm_name] = run_agent_arm(
            bundle,
            arm_name=arm_name,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            python_exe=python_exe,
            step_limit=step_limit,
            command_timeout_s=command_timeout_s,
            wall_time_limit_s=wall_time_limit_s,
            reasoning_effort=reasoning_effort,
            grader_timeout_s=grader_timeout_s,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            seed=seed,
            repo_root=repo_root,
            trajectory_dir=trajectory_dir,
            resume=resume,
            cache_config=cache_config,
            benchmark=benchmark,
            bridge_contract=bridge_contract,
        )
        arm_res = out["arms"][arm_name]
        resolved = arm_res["grade"].get("resolved")
        steps = arm_res.get("steps")
        wall = arm_res.get("wall_time_s", 0.0)
        print(f"{prefix}: resolved={resolved} steps={steps} wall={wall:.1f}s", flush=True)
        _LOGGER.info(
            "[%s] <<< %s finished: resolved=%s, steps=%s, tokens=%s",
            short_id,
            arm_name,
            resolved,
            steps,
            arm_res.get("total_tokens"),
        )
    return out


# ---------------------------------------------------------------------------
# Top-level evaluation driver
# ---------------------------------------------------------------------------


def run_evaluation(
    instance_ids: Sequence[str],
    *,
    arms: Sequence[str] = ("A1_react", "A2_context", "A3_edit", "A4_full"),
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    metrics_url: str = DEFAULT_METRICS_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    python_exe: Path = DEFAULT_PYTHON,
    step_limit: int = DEFAULT_STEP_LIMIT,
    command_timeout_s: int = DEFAULT_COMMAND_TIMEOUT_S,
    wall_time_limit_s: int = DEFAULT_WALL_TIME_LIMIT_SECONDS,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    grader_timeout_s: float = DEFAULT_GRADER_TIMEOUT_S,
    temperature: float = DEFAULT_TEMPERATURE,
    top_p: float = DEFAULT_TOP_P,
    top_k: int = DEFAULT_TOP_K,
    seed: int = DEFAULT_SEED,
    repo_root: Path | None = None,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    out_path: Path | None = None,
    benchmark: str = BENCHMARK_SWEBENCH_PRO_V2,
    bridge_contract: str = LIT_4ARM_CONTRACT_VERSION,
    rebench_parquet: Path = DEFAULT_REBENCH_PARQUET,
    rebench_workspaces: Path = DEFAULT_REBENCH_WORKSPACES,
    max_instances: int | None = None,
    verify_gold: bool = False,
) -> dict[str, Any]:
    """Run the full 4-arm evaluation over ``instance_ids``.

    Args:
        instance_ids: List of instance IDs (SWE-bench Pro V2 or SWE-rebench).
        arms: Arm names to evaluate (default: all 4 arms).
        vllm_base_url: vLLM OpenAI-compatible base URL.
        metrics_url: Prometheus metrics URL (optional).
        model_name: vLLM model name.
        python_exe: Python interpreter for the bridge subprocess.
        step_limit: Per-arm step limit (default 50, SWE-bench Pro §5).
        command_timeout_s: Per-command timeout (default 60 s).
        wall_time_limit_s: Per-arm wall-time limit (default 1800 s).
        reasoning_effort: Reasoning effort (default "medium").
        grader_timeout_s: Grader timeout (default 240 s).
        temperature, top_p, top_k, seed: Sampling parameters.
        repo_root: Host-side repo root for M2 EntityIndex (context arms).
        trajectory_dir: Directory for per-arm trajectory/eval JSON files.
        resume: Enable crash-safe resumption.
        out_path: Output path for the JSON evaluation report.
        benchmark: ``"swebench-pro-v2"`` or ``"swe-rebench"``.
        bridge_contract: Contract version string.
        rebench_parquet: SWE-rebench leaderboard parquet path.
        rebench_workspaces: SWE-rebench workspaces directory.
        max_instances: Target number of gold-verified instances to evaluate.
            With ``verify_gold=True`` this is a target count, not a pre-
            truncation: the candidate list is walked in deterministic
            preregistered order until ``max_instances`` gold-verified
            instances are collected (or candidates are exhausted). Without
            ``verify_gold`` it truncates the first N candidates.
        verify_gold: For ``swe-rebench`` only: run the outcome-independent
            gold+empty verification gate on each candidate before evaluating.
            Failing instances are skipped and recorded in
            ``report["excluded_by_gold_gate"]``.

    Returns:
        The canonical evaluation report dict.
    """
    selected_arms = list(arms)
    is_rebench = benchmark == BENCHMARK_SWE_REBENCH

    cache_config = make_arm_cache_config(
        model_name=model_name,
        step_limit=step_limit,
        reasoning_effort=reasoning_effort,
        contract_version=bridge_contract,
        temperature=temperature,
        top_p=top_p,
        top_k=top_k,
        seed=seed,
    )

    metrics_before = scrape_vllm_metrics(metrics_url, vllm_base_url=vllm_base_url)
    t0 = time.monotonic()

    bundles: list[TaskBundle] = []
    image_pulls: list[dict[str, Any]] = []
    excluded_by_gold_gate: list[dict[str, Any]] = []

    if verify_gold and is_rebench:
        # Deterministic preregistered candidate order — NOT pre-truncated.
        candidates = [
            c["instance_id"]
            for c in select_preregistered_candidates(rebench_parquet)
            if c["instance_id"] in set(instance_ids)
        ]
        print(
            f"[gold-gate] {len(candidates)} preregistered candidates; "
            f"target {max_instances} gold-verified instances",
            flush=True,
        )
        verified: list[TaskBundle] = []
        verified_pulls: list[dict[str, Any]] = []
        for cand_id in candidates:
            if max_instances is not None and len(verified) >= max_instances:
                break
            bundle, pull_info = ensure_rebench_bundle(
                cand_id,
                parquet_path=rebench_parquet,
                workspaces_dir=rebench_workspaces,
            )
            print(f"[gold-gate] checking {cand_id} ...", flush=True)
            verdict = _run_gold_gate(bundle, grader_timeout_s=grader_timeout_s)
            if verdict.get("valid"):
                print(f"[gold-gate] PASS {cand_id}", flush=True)
                verified.append(bundle)
                verified_pulls.append(pull_info)
            else:
                entry = {
                    "instance_id": cand_id,
                    "repo": bundle.repo,
                    "reason": _gold_gate_reason(verdict),
                    "gold_resolved": bool(verdict.get("gold_resolved")),
                    "empty_f2p_failed": not bool(verdict.get("empty_resolved")),
                }
                excluded_by_gold_gate.append(entry)
                print(f"[gold-gate] SKIP {cand_id}: {entry['reason']}", flush=True)
        bundles = verified
        image_pulls = verified_pulls
    else:
        ids = list(instance_ids)
        if max_instances is not None and max_instances > 0:
            ids = ids[:max_instances]
        if is_rebench:
            for iid in ids:
                bundle, pull_info = ensure_rebench_bundle(
                    iid,
                    parquet_path=rebench_parquet,
                    workspaces_dir=rebench_workspaces,
                )
                bundles.append(bundle)
                image_pulls.append(pull_info)
        else:
            commits = resolve_base_commit_map(ids)
            for iid in ids:
                bundle = ensure_v2_task_bundle(iid, base_commit_map=commits)
                bundles.append(bundle)
                image_pulls.append(ensure_v2_image(bundle.image))

    results: list[dict[str, Any]] = []
    for idx, bundle in enumerate(bundles):
        results.append(
            evaluate_instance(
                bundle,
                arms=selected_arms,
                vllm_base_url=vllm_base_url,
                model_name=model_name,
                python_exe=python_exe,
                step_limit=step_limit,
                command_timeout_s=command_timeout_s,
                wall_time_limit_s=wall_time_limit_s,
                reasoning_effort=reasoning_effort,
                grader_timeout_s=grader_timeout_s,
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                seed=seed,
                repo_root=repo_root,
                trajectory_dir=trajectory_dir,
                resume=resume,
                cache_config=cache_config,
                benchmark=benchmark,
                bridge_contract=bridge_contract,
                instance_idx=idx,
                total_instances=len(bundles),
            )
        )
        if out_path is not None:
            partial = build_evaluation_report(
                model_name=model_name,
                vllm_base_url=vllm_base_url,
                e1_note=E1_DIAGNOSTIC_NOTE,
                selected_arms=selected_arms,
                total_wall_s=time.monotonic() - t0,
                results=results,
                bridge_contract=bridge_contract,
                benchmark=benchmark,
            )
            write_atomic_json(out_path, partial)

    metrics_after = scrape_vllm_metrics(metrics_url, vllm_base_url=vllm_base_url)
    metrics_delta = compute_metrics_delta(metrics_before, metrics_after)
    wall_s = round(time.monotonic() - t0, 3)

    report = build_evaluation_report(
        model_name=model_name,
        vllm_base_url=vllm_base_url,
        e1_note=E1_DIAGNOSTIC_NOTE,
        selected_arms=selected_arms,
        total_wall_s=wall_s,
        results=results,
        image_pulls=image_pulls,
        vllm_metrics_delta=metrics_delta,
        bridge_contract=bridge_contract,
        benchmark=benchmark,
    )
    if excluded_by_gold_gate:
        report["excluded_by_gold_gate"] = excluded_by_gold_gate
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for launching the 4-arm literature evaluation.

    Examples:
        # 2-instance pilot:
        python -m benchmarks.eval.runner --split 2026_03 --max-instances 2 \\
            --output results/pilot.json --trajs-dir results/trajs

        # Full 28-32 instance study:
        python -m benchmarks.eval.runner --split 2026_03 --arms all \\
            --output results/full.json --trajs-dir results/trajs
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="4-arm lit-4arm-v1 literature evaluation runner",
    )
    parser.add_argument(
        "--split",
        default="2026_03",
        help="SWE-rebench split name (default: 2026_03)",
    )
    parser.add_argument(
        "--max-instances",
        type=int,
        default=None,
        help="Limit to first N instances (for pilot runs).",
    )
    parser.add_argument(
        "--arms",
        default="all",
        help="Comma-separated arm names or 'all' (default: all)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON report path (default: none)",
    )
    parser.add_argument(
        "--trajs-dir",
        default=None,
        help="Trajectory/eval JSON directory (default: none)",
    )
    parser.add_argument(
        "--step-limit",
        type=int,
        default=DEFAULT_STEP_LIMIT,
        help=f"Per-arm step limit (default: {DEFAULT_STEP_LIMIT})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=(
            "Sampling seed (default: %(default)s). The seed is part of the "
            "arm cache fingerprint, so each seed resumes/validates independently."
        ),
    )
    parser.add_argument(
        "--verify-gold",
        action="store_true",
        help="Also run a gold-patch verification pass.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Disable crash-safe resumption (always re-run all arms).",
    )
    parser.add_argument(
        "--benchmark",
        choices=[BENCHMARK_SWEBENCH_PRO_V2, BENCHMARK_SWE_REBENCH],
        default=BENCHMARK_SWE_REBENCH,
        help="Benchmark to evaluate (default: swe-rebench)",
    )
    args = parser.parse_args(argv)

    from benchmarks.eval.factorial import resolve_arms_arg

    selected_arms = list(resolve_arms_arg(args.arms))
    out_path = Path(args.output) if args.output else None
    trajs_dir = Path(args.trajs_dir) if args.trajs_dir else None
    resume = not args.no_resume

    # Determine instance IDs from the parquet.
    if args.benchmark == BENCHMARK_SWE_REBENCH:
        parquet_path = DEFAULT_REBENCH_PARQUET
        if not parquet_path.is_file():
            _LOGGER.error("SWE-rebench parquet not found: %s", parquet_path)
            return 1
        import pyarrow.parquet as pq

        table = pq.read_table(parquet_path, columns=["instance_id"])
        all_ids = table.column("instance_id").to_pylist()
    else:
        _LOGGER.error("SWE-bench Pro V2 runner requires --split and tasks dir")
        return 1

    if not all_ids:
        _LOGGER.error("No instances found for split %s", args.split)
        return 1

    # ``--verify-gold`` walks the preregistered candidates in deterministic
    # order until ``--max-instances`` gold-verified instances are collected,
    # so the candidate list must NOT be pre-truncated here (that would skip
    # over gold-failing candidates that a later candidate could replace).
    if args.max_instances is not None and not args.verify_gold:
        all_ids = all_ids[: args.max_instances]

    _LOGGER.info(
        "Launching 4-arm evaluation: %d candidates (target %s instances), "
        "arms=%s, step_limit=%d, seed=%d, verify_gold=%s",
        len(all_ids),
        args.max_instances if args.max_instances is not None else "all",
        selected_arms,
        args.step_limit,
        args.seed,
        args.verify_gold,
    )

    report = run_evaluation(
        all_ids,
        arms=selected_arms,
        step_limit=args.step_limit,
        seed=args.seed,
        out_path=out_path,
        trajectory_dir=trajs_dir,
        resume=resume,
        benchmark=args.benchmark,
        max_instances=args.max_instances,
        verify_gold=args.verify_gold,
    )

    _LOGGER.info(
        "Evaluation complete in %.1fs: %s",
        report.get("total_wall_s", 0),
        json.dumps(
            {
                arm: {
                    "resolved": info.get("resolved_count", 0),
                    "n": info.get("n_instances", 0),
                }
                for arm, info in report.get("summary_by_arm", {}).items()
            },
            indent=2,
        ),
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
