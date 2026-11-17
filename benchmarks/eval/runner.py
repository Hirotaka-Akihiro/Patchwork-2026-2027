"""Evaluation runner: single-instance evaluation, agent arms, and factorial sweep."""

from __future__ import annotations

import concurrent.futures
import json
import logging
import os
import subprocess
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
    EXTENDED_ARM_FACTORS,
    FACTORIAL_ARMS,
    build_evaluation_report,
)
from benchmarks.eval.grader import grade_patch_v2
from benchmarks.eval.m3_plan import verify_patchwork_container
from benchmarks.eval.r1_context import build_r1_structural_context_block
from benchmarks.eval.vllm import (
    DEFAULT_MODEL_NAME,
    DEFAULT_VLLM_BASE_URL,
    _build_agent_cmd,
    compose_instruction_for_arm,
)
from benchmarks.vllm_monitor import (
    AdaptiveConcurrencyLimiter,
    AdaptiveConcurrencyMonitor,
    VllmMonitorWorker,
)
from patchwork.m1_graph import build_graph

DEFAULT_MSWEA_PYTHON = Path(os.environ.get("MSWEA_PYTHON", ".venv/bin/python"))
DEFAULT_METRICS_URL = os.environ.get("VLLM_METRICS_URL", "http://127.0.0.1:18020/metrics")

_LOGGER = logging.getLogger("patchwork.final1_eval")


def _get_grade_patch_v2() -> Any:
    import sys

    mod = sys.modules.get("benchmarks.final1_eval")
    return getattr(mod, "grade_patch_v2", grade_patch_v2)


def _get_subprocess() -> Any:
    import sys

    mod = sys.modules.get("benchmarks.final1_eval")
    return getattr(mod, "subprocess", subprocess)


def _get_build_r1_context() -> Any:
    import sys

    mod = sys.modules.get("benchmarks.final1_eval")
    return getattr(mod, "build_r1_structural_context_block", build_r1_structural_context_block)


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
    """Execute one matched 2x2 factorial arm via ``mini-swe-agent`` and grade its diff."""
    if arm_name not in EXTENDED_ARM_FACTORS:
        valid_arms = tuple(EXTENDED_ARM_FACTORS.keys())
        raise EvalHarnessError(f"unknown factorial arm {arm_name!r}; expected one of {valid_arms}")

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
    bridge = Path(__file__).resolve().parents[1] / "mswea_bridge.py"
    if not bridge.is_file():
        raise EvalHarnessError(f"mswea_bridge.py not found: {bridge}")

    regime = dict(EXTENDED_ARM_FACTORS[arm_name])
    is_r1 = regime["R"] == 1
    is_e1 = regime["E"] == 1
    m3_mode = str(regime.get("mode") or "visible")

    t_total_0 = time.monotonic()

    resolved_r1_block = r1_context_block if is_r1 else None
    resolved_r1_meta = dict(r1_context_meta) if (is_r1 and r1_context_meta is not None) else None
    resolved_m1_wall_s = m1_wall_s if is_r1 else 0.0
    resolved_m2_wall_s = m2_wall_s if is_r1 else 0.0

    if is_r1 and resolved_r1_block is None:
        t_m1_0 = time.monotonic()
        graph = build_graph(bundle.workspace_dir)
        resolved_m1_wall_s = round(time.monotonic() - t_m1_0, 6)
        resolved_r1_block, resolved_r1_meta = _get_build_r1_context()(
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
            m3_mode=m3_mode,
            trajectory_out=trajectory_file,
        )
        env = dict(os.environ)
        env["MSWEA_COST_TRACKING"] = "ignore_errors"
        env["TMPDIR"] = "/tmp"

        def _invoke() -> subprocess.CompletedProcess[str]:
            return _get_subprocess().run(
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
    grade = _get_grade_patch_v2()(bundle, candidate_diff, timeout_s=grader_timeout_s)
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
    """Execute A1_react (control arm with R=0, E=0, V=0)."""
    return run_agent_arm(
        bundle,
        arm_name="A1_react",
        r1_context_block=None,
        r1_context_meta=None,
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

    needs_r1 = any(EXTENDED_ARM_FACTORS[arm]["R"] == 1 for arm in arms)
    r1_block: str | None = None
    r1_meta: dict[str, Any] | None = None
    m1_wall_s = 0.0
    m2_wall_s = 0.0
    if needs_r1:
        t_m1_0 = time.monotonic()
        graph = build_graph(bundle.workspace_dir)
        m1_wall_s = round(time.monotonic() - t_m1_0, 6)
        r1_block, r1_meta = _get_build_r1_context()(
            bundle.workspace_dir,
            graph,
            bundle.pr_description,
            max_tokens=r1_max_tokens,
            max_nodes=r1_max_nodes,
        )
        m2_wall_s = float(r1_meta.get("m2_wall_s") or 0.0)

    for arm_name in arms:
        _LOGGER.info("[%s] >>> Starting %s arm...", short_id, arm_name)
        is_r1 = EXTENDED_ARM_FACTORS[arm_name]["R"] == 1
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


def run_evaluation(
    instance_ids: Sequence[str],
    *,
    arms: Sequence[str] = FACTORIAL_ARMS,
    initial_concurrency: int = 1,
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
    unknown_arms = [arm for arm in selected_arms if arm not in EXTENDED_ARM_FACTORS]
    if unknown_arms:
        valid_arms = tuple(EXTENDED_ARM_FACTORS.keys())
        raise EvalHarnessError(
            f"unknown factorial arm(s) {unknown_arms!r}; expected subset of {valid_arms}"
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
                        partial_report = build_evaluation_report(
                            model_name=model_name,
                            vllm_base_url=vllm_base_url,
                            e1_note=E1_DIAGNOSTIC_NOTE,
                            selected_arms=selected_arms,
                            total_wall_s=time.monotonic() - t0,
                            hiccup_log=resolved_hiccups,
                            results=results,
                        )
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
    return build_evaluation_report(
        model_name=model_name,
        vllm_base_url=vllm_base_url,
        e1_note=E1_DIAGNOSTIC_NOTE,
        selected_arms=selected_arms,
        total_wall_s=wall_s,
        hiccup_log=resolved_hiccups,
        results=results,
        image_pulls=image_pulls,
        monitor_summary=monitor.summary_dict(),
        scrape_errors=worker.scrape_errors,
        container_smoke=container_smoke,
    )
