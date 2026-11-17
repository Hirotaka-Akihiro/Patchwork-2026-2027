"""Matched 2x2 Factorial Evaluation Harness across SWE-bench Pro V2 tasks."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
import logging
from pathlib import Path
import subprocess
import time

from patchwork.m3_editing import is_docker_available

from benchmarks.eval.bundle import (
    DEFAULT_SWEBENCH_RAW,
    DEFAULT_TRAJECTORY_DIR,
    DEFAULT_V2_TASKS_DIR,
    DEFAULT_WORKSPACES_DIR,
    HELD_OUT_QUTEBROWSER_EVAL_10,
    HELD_OUT_QUTEBROWSER_EXTRA_5,
    HELD_OUT_QUTEBROWSER_SMOKE_5,
    SWEBENCH_V2_IMAGE_PREFIX,
    SWEBENCH_V2_RAW_BASE,
    EvalHarnessError,
    V2TaskBundle,
    ensure_v2_image,
    ensure_v2_task_bundle,
    extract_pr_description,
    parse_test_list,
    resolve_base_commit_map,
    resolve_cached_workspace,
)
from benchmarks.eval.factorial import (
    ARM_FACTORS,
    FACTORIAL_ARMS,
    compute_factorial_effects,
    resolve_arms_arg,
    summarize_by_arm,
)
from benchmarks.eval.grader import (
    V2GradeResult,
    grade_patch_v2,
    parse_v2_grader_output,
)
from benchmarks.eval.m3_plan import (
    _compute_workspace_diff,
    apply_edit_plan_with_m3,
    build_container_m3_command,
    extract_edit_plan,
    verify_patchwork_container,
)
from benchmarks.eval.r1_context import (
    build_r1_structural_context_block,
)
from benchmarks.eval.runner import (
    DEFAULT_METRICS_URL,
    DEFAULT_MSWEA_PYTHON,
    E1_DIAGNOSTIC_NOTE,
    _evaluate_one_instance,
    run_agent_arm,
    run_evaluation,
    run_react_arm,
)
from benchmarks.eval.vllm import (
    DEFAULT_MODEL_NAME,
    DEFAULT_VLLM_BASE_URL,
    VllmChatResult,
    _build_agent_cmd,
    call_vllm_chat,
    compose_instruction_for_arm,
)

# Backwards compatibility alias
_resolve_arms_arg = resolve_arms_arg

__all__ = [
    "ARM_FACTORS",
    "DEFAULT_METRICS_URL",
    "DEFAULT_MODEL_NAME",
    "DEFAULT_MSWEA_PYTHON",
    "DEFAULT_SWEBENCH_RAW",
    "DEFAULT_TRAJECTORY_DIR",
    "DEFAULT_V2_TASKS_DIR",
    "DEFAULT_VLLM_BASE_URL",
    "DEFAULT_WORKSPACES_DIR",
    "E1_DIAGNOSTIC_NOTE",
    "EvalHarnessError",
    "FACTORIAL_ARMS",
    "HELD_OUT_QUTEBROWSER_EVAL_10",
    "HELD_OUT_QUTEBROWSER_EXTRA_5",
    "HELD_OUT_QUTEBROWSER_SMOKE_5",
    "SWEBENCH_V2_IMAGE_PREFIX",
    "SWEBENCH_V2_RAW_BASE",
    "V2GradeResult",
    "V2TaskBundle",
    "VllmChatResult",
    "_build_agent_cmd",
    "_compute_workspace_diff",
    "_evaluate_one_instance",
    "_resolve_arms_arg",
    "_resolve_instance_arg",
    "apply_edit_plan_with_m3",
    "build_container_m3_command",
    "build_parser",
    "build_r1_structural_context_block",
    "call_vllm_chat",
    "compose_instruction_for_arm",
    "compute_factorial_effects",
    "ensure_v2_image",
    "ensure_v2_task_bundle",
    "extract_edit_plan",
    "extract_pr_description",
    "grade_patch_v2",
    "is_docker_available",
    "main",
    "parse_test_list",
    "parse_v2_grader_output",
    "resolve_arms_arg",
    "resolve_base_commit_map",
    "resolve_cached_workspace",
    "run_agent_arm",
    "run_evaluation",
    "run_react_arm",
    "subprocess",
    "summarize_by_arm",
    "verify_patchwork_container",
]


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--instances",
        default="smoke1",
        help=(
            "'smoke1', 'smoke5', 'extra5', 'eval10', 'mr-smoke', or comma-separated instance_ids"
        ),
    )
    parser.add_argument(
        "--arms",
        default="all",
        help=(
            "Evaluation arms: 'all' (4 factorial arms), 'both', 'm3_compare', "
            "or comma-separated subset of FACTORIAL_ARMS"
        ),
    )
    parser.add_argument("--concurrency", type=int, default=1)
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
        help="Directory to persist per-arm mini-swe-agent trajectories for offline audit",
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
        arms = resolve_arms_arg(args.arms)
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
