"""Matched 2x2 factorial evaluation CLI across SWE-bench Pro V2 tasks."""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from pathlib import Path

from benchmarks.eval import (
    DEFAULT_METRICS_URL,
    DEFAULT_MODEL_NAME,
    DEFAULT_PYTHON,
    DEFAULT_R1_MAX_NODES,
    DEFAULT_R1_MAX_TOKENS,
    DEFAULT_TRAJECTORY_DIR,
    DEFAULT_VLLM_BASE_URL,
    resolve_arms_arg,
    resolve_instance_arg,
    run_evaluation,
    write_atomic_json,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--instances",
        default="smoke1",
        help="'smoke1', 'smoke5', 'extra5', 'eval10', 'mr-smoke', or comma-separated instance IDs",
    )
    parser.add_argument(
        "--arms",
        default="all",
        help="'all', 'both', or comma-separated subset of FACTORIAL_ARMS",
    )
    parser.add_argument("--vllm-base-url", default=DEFAULT_VLLM_BASE_URL)
    parser.add_argument("--metrics-url", default=DEFAULT_METRICS_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--python", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--react-step-limit", type=int, default=45)
    parser.add_argument("--command-timeout", type=int, default=60)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--grader-timeout-s", type=float, default=240.0)
    parser.add_argument("--r1-max-tokens", type=int, default=DEFAULT_R1_MAX_TOKENS)
    parser.add_argument("--r1-max-nodes", type=int, default=DEFAULT_R1_MAX_NODES)
    parser.add_argument(
        "--trajectory-dir",
        type=Path,
        default=DEFAULT_TRAJECTORY_DIR,
        help="Directory to persist per-arm trajectories and evaluation checkpoints",
    )
    parser.add_argument(
        "--resume",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Reuse existing per-arm checkpoints matching the current model and harness config",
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
        instance_ids = resolve_instance_arg(args.instances)
        arms = resolve_arms_arg(args.arms)
    except ValueError as exc:
        parser.error(str(exc))

    report = run_evaluation(
        instance_ids,
        arms=arms,
        vllm_base_url=args.vllm_base_url,
        metrics_url=args.metrics_url,
        model_name=args.model,
        python_exe=args.python,
        react_step_limit=args.react_step_limit,
        command_timeout_s=args.command_timeout,
        reasoning_effort=args.reasoning_effort,
        grader_timeout_s=args.grader_timeout_s,
        r1_max_tokens=args.r1_max_tokens,
        r1_max_nodes=args.r1_max_nodes,
        trajectory_dir=args.trajectory_dir,
        resume=args.resume,
        out_path=args.out,
    )
    write_atomic_json(args.out, report)
    print(json.dumps(report["summary_by_arm"], indent=2))
    print(json.dumps(report["factorial_effects"], indent=2))
    print(f"Wrote report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
