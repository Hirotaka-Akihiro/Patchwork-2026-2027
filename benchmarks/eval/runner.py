"""Sequential evaluation runner across SWE-bench Pro V2 factorial arms."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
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
    ARM_FACTORS,
    FACTORIAL_ARMS,
    build_evaluation_report,
    load_valid_cached_arm,
    make_arm_cache_config,
    short_instance_slug,
    write_atomic_json,
)
from benchmarks.eval.grader import grade_patch_v2
from benchmarks.eval.r1_context import (
    DEFAULT_R1_MAX_NODES,
    DEFAULT_R1_MAX_TOKENS,
    build_r1_structural_context_block,
)
from benchmarks.eval.vllm import (
    DEFAULT_METRICS_URL,
    DEFAULT_MODEL_NAME,
    DEFAULT_VLLM_BASE_URL,
    build_agent_cmd,
    compose_instruction_for_arm,
    compute_metrics_delta,
    make_vllm_token_counter,
    scrape_vllm_metrics,
)
from patchwork.m1_graph import build_graph

DEFAULT_PYTHON = Path(os.environ.get("PW_AGENT_PYTHON", sys.executable))

_LOGGER = logging.getLogger("patchwork.eval.runner")


def run_agent_arm(
    bundle: V2TaskBundle,
    *,
    arm_name: str,
    r1_context_block: str | None = None,
    r1_context_meta: dict[str, Any] | None = None,
    m1_wall_s: float = 0.0,
    m2_wall_s: float = 0.0,
    r1_max_tokens: int = DEFAULT_R1_MAX_TOKENS,
    r1_max_nodes: int = DEFAULT_R1_MAX_NODES,
    token_counter: Callable[[str], int] | None = None,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    python_exe: Path = DEFAULT_PYTHON,
    step_limit: int = 45,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    cache_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one matched 2x2 factorial arm via ``benchmarks/mswea_bridge.py`` and grade."""
    if arm_name not in ARM_FACTORS:
        raise EvalHarnessError(
            f"unknown factorial arm {arm_name!r}; expected one of {tuple(ARM_FACTORS.keys())}"
        )

    resolved_cache_cfg = dict(
        cache_config
        or make_arm_cache_config(
            model_name=model_name,
            step_limit=step_limit,
            reasoning_effort=reasoning_effort,
            r1_max_tokens=r1_max_tokens,
            r1_max_nodes=r1_max_nodes,
        )
    )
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

    regime = dict(ARM_FACTORS[arm_name])
    is_r1 = regime["R"] == 1
    editor_mode = str(regime["editor_mode"])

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
            token_counter=token_counter,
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

        instance_slug = short_instance_slug(bundle.instance_id)
        trajectory_file = (
            (trajectory_dir / instance_slug / f"{arm_name}.traj.json")
            if trajectory_dir is not None
            else None
        )
        if trajectory_file is not None:
            trajectory_file.parent.mkdir(parents=True, exist_ok=True)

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
            reasoning_effort=reasoning_effort,
            editor_mode=editor_mode,
            trajectory_out=trajectory_file,
        )
        repo_root = str(bridge.resolve().parents[1])
        env = dict(os.environ)
        env["MSWEA_COST_TRACKING"] = "ignore_errors"
        env["PYTHONPATH"] = (
            f"{repo_root}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else repo_root
        )
        if os.name == "posix":
            env["TMPDIR"] = "/tmp"

        proc = subprocess.run(
            cmd,
            cwd=repo_root,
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
    grade = grade_patch_v2(bundle, candidate_diff, timeout_s=grader_timeout_s)
    total_wall_s = round(time.monotonic() - t_total_0, 6)

    arm_outcome: dict[str, Any] = {
        "arm": arm_name,
        "regime": regime,
        "cache_config": resolved_cache_cfg,
        "instance_id": bundle.instance_id,
        "turns": int(bridge_data.get("turns") or 0),
        "exit_status": bridge_data.get("exit_status"),
        "prompt_tokens": int(bridge_data.get("prompt_tokens") or 0),
        "completion_tokens": int(bridge_data.get("completion_tokens") or 0),
        "reasoning_tokens": int(bridge_data.get("reasoning_tokens") or 0),
        "total_tokens": int(bridge_data.get("total_tokens") or 0),
        "agent_wall_s": float(bridge_data.get("agent_wall_s") or 0.0),
        "wall_s": total_wall_s,
        "m1_wall_s": resolved_m1_wall_s,
        "m2_wall_s": resolved_m2_wall_s,
        "r1_context_meta": resolved_r1_meta,
        "editor_telemetry": bridge_data.get("editor_telemetry"),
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


def run_react_arm(
    bundle: V2TaskBundle,
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    python_exe: Path = DEFAULT_PYTHON,
    step_limit: int = 45,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    trajectory_dir: Path | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Execute ``A1_react`` (``R=0``, ``E=0`` literal editor control)."""
    return run_agent_arm(
        bundle,
        arm_name="A1_react",
        vllm_base_url=vllm_base_url,
        model_name=model_name,
        python_exe=python_exe,
        step_limit=step_limit,
        command_timeout_s=command_timeout_s,
        reasoning_effort=reasoning_effort,
        grader_timeout_s=grader_timeout_s,
        trajectory_dir=trajectory_dir,
        resume=resume,
    )


def evaluate_instance(
    bundle: V2TaskBundle,
    *,
    arms: Sequence[str],
    vllm_base_url: str,
    model_name: str,
    python_exe: Path,
    react_step_limit: int,
    command_timeout_s: int,
    reasoning_effort: str,
    grader_timeout_s: float,
    r1_max_tokens: int,
    r1_max_nodes: int,
    token_counter: Callable[[str], int] | None,
    trajectory_dir: Path | None,
    resume: bool,
    cache_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Evaluate all selected factorial arms sequentially for a single task bundle."""
    out: dict[str, Any] = {
        "instance_id": bundle.instance_id,
        "base_commit": bundle.base_commit,
        "image": bundle.image,
        "arms": {},
    }
    short_id = bundle.instance_id[:35]

    needs_r1 = any(
        ARM_FACTORS[arm]["R"] == 1
        and not (
            resume
            and load_valid_cached_arm(
                trajectory_dir,
                bundle.instance_id,
                arm,
                expected_config=cache_config,
            )
            is not None
        )
        for arm in arms
    )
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
            token_counter=token_counter,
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
            token_counter=token_counter,
            vllm_base_url=vllm_base_url,
            model_name=model_name,
            python_exe=python_exe,
            step_limit=react_step_limit,
            command_timeout_s=command_timeout_s,
            reasoning_effort=reasoning_effort,
            grader_timeout_s=grader_timeout_s,
            trajectory_dir=trajectory_dir,
            resume=resume,
            cache_config=cache_config,
        )
        arm_res = out["arms"][arm_name]
        _LOGGER.info(
            "[%s] <<< %s finished: resolved=%s, turns=%s, tokens=%s",
            short_id,
            arm_name,
            arm_res["grade"].get("resolved"),
            arm_res.get("turns"),
            arm_res.get("total_tokens"),
        )
    return out


def run_evaluation(
    instance_ids: Sequence[str],
    *,
    arms: Sequence[str] = FACTORIAL_ARMS,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    metrics_url: str = DEFAULT_METRICS_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    python_exe: Path = DEFAULT_PYTHON,
    react_step_limit: int = 45,
    command_timeout_s: int = 60,
    reasoning_effort: str = "medium",
    grader_timeout_s: float = 240.0,
    r1_max_tokens: int = DEFAULT_R1_MAX_TOKENS,
    r1_max_nodes: int = DEFAULT_R1_MAX_NODES,
    trajectory_dir: Path | None = None,
    resume: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run matched 2x2 factorial arms sequentially across ``instance_ids``."""
    selected_arms = tuple(arms)
    if not selected_arms:
        raise EvalHarnessError("at least one factorial arm must be selected")
    unknown_arms = [arm for arm in selected_arms if arm not in ARM_FACTORS]
    if unknown_arms:
        raise EvalHarnessError(
            f"unknown factorial arm(s) {unknown_arms!r}; expected subset of {tuple(ARM_FACTORS)}"
        )

    commits = resolve_base_commit_map()
    bundles: list[V2TaskBundle] = []
    image_pulls: list[dict[str, Any]] = []
    for iid in instance_ids:
        bundle = ensure_v2_task_bundle(iid, base_commit_map=commits)
        bundles.append(bundle)
        image_pulls.append(ensure_v2_image(bundle.image))

    cache_config = make_arm_cache_config(
        model_name=model_name,
        step_limit=react_step_limit,
        reasoning_effort=reasoning_effort,
        r1_max_tokens=r1_max_tokens,
        r1_max_nodes=r1_max_nodes,
    )
    token_counter, tok_stats = make_vllm_token_counter(
        vllm_base_url=vllm_base_url,
        model_name=model_name,
    )
    metrics_before = scrape_vllm_metrics(metrics_url, vllm_base_url=vllm_base_url)

    t0 = time.monotonic()
    results: list[dict[str, Any]] = []
    for bundle in bundles:
        results.append(
            evaluate_instance(
                bundle,
                arms=selected_arms,
                vllm_base_url=vllm_base_url,
                model_name=model_name,
                python_exe=python_exe,
                react_step_limit=react_step_limit,
                command_timeout_s=command_timeout_s,
                reasoning_effort=reasoning_effort,
                grader_timeout_s=grader_timeout_s,
                r1_max_tokens=r1_max_tokens,
                r1_max_nodes=r1_max_nodes,
                token_counter=token_counter,
                trajectory_dir=trajectory_dir,
                resume=resume,
                cache_config=cache_config,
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
            )
            write_atomic_json(out_path, partial)

    metrics_after = scrape_vllm_metrics(metrics_url, vllm_base_url=vllm_base_url)
    metrics_delta = compute_metrics_delta(metrics_before, metrics_after)
    wall_s = round(time.monotonic() - t0, 3)

    return build_evaluation_report(
        model_name=model_name,
        vllm_base_url=vllm_base_url,
        e1_note=E1_DIAGNOSTIC_NOTE,
        selected_arms=selected_arms,
        total_wall_s=wall_s,
        results=results,
        image_pulls=image_pulls,
        vllm_metrics_delta=metrics_delta,
        tokenizer_stats=tok_stats,
    )
