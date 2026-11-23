"""Matched 2x2 factorial evaluation CLI across SWE-bench Pro V2 and SWE-rebench tasks."""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# Allow direct script execution (``python benchmarks/final1_eval.py``) without
# requiring the repo root on ``PYTHONPATH``; the module form
# (``python -m benchmarks.final1_eval``) is unaffected.
if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.eval import (
    BRIDGE_CONTRACT_VERSION,
    BRIDGE_CONTRACT_VERSION_V3,
    DEFAULT_METRICS_URL,
    DEFAULT_MODEL_NAME,
    DEFAULT_PYTHON,
    DEFAULT_R1_MAX_NODES,
    DEFAULT_R1_MAX_TOKENS,
    DEFAULT_TRAJECTORY_DIR,
    DEFAULT_VLLM_BASE_URL,
    EvalHarnessError,
    resolve_arms_arg,
    resolve_instance_arg,
    run_evaluation,
    write_atomic_json,
)
from benchmarks.eval.rebench import (
    DEFAULT_REBENCH_PARQUET,
    DEFAULT_REBENCH_WORKSPACES,
    verify_rebench_gold_and_empty,
)
from benchmarks.eval.runner import (
    BENCHMARK_SWE_REBENCH,
    BENCHMARK_SWEBENCH_PRO_V2,
    ensure_rebench_bundle,
)

BENCHMARKS = (BENCHMARK_SWEBENCH_PRO_V2, BENCHMARK_SWE_REBENCH)
CONTRACTS = (BRIDGE_CONTRACT_VERSION, BRIDGE_CONTRACT_VERSION_V3)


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
    parser.add_argument(
        "--benchmark",
        choices=BENCHMARKS,
        default=BENCHMARK_SWEBENCH_PRO_V2,
        help="Task source: 'swebench-pro-v2' (official V2 bundles) or 'swe-rebench' "
        "(SWE-rebench leaderboard rows)",
    )
    parser.add_argument(
        "--contract",
        choices=CONTRACTS,
        default=BRIDGE_CONTRACT_VERSION,
        help="Bridge contract: 'dual-tool-v2' (legacy six-key cache) or "
        "'dual-tool-v3' (cache + benchmark + v_factor + tokenizer_backend)",
    )
    parser.add_argument(
        "--rebench-parquet",
        type=Path,
        default=DEFAULT_REBENCH_PARQUET,
        help="SWE-rebench leaderboard parquet (with --benchmark swe-rebench)",
    )
    parser.add_argument(
        "--rebench-workspaces",
        type=Path,
        default=DEFAULT_REBENCH_WORKSPACES,
        help="Directory for cached SWE-rebench workspaces extracted from images",
    )
    parser.add_argument(
        "--verify-gold",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Grade the gold patch and an empty patch on the requested instances and "
        "print a JSON summary (no LLM calls); exit non-zero if any instance is "
        "not valid (gold must resolve, empty must not)",
    )
    parser.add_argument(
        "--max-instances",
        type=int,
        default=None,
        help="Cap the number of instances to evaluate (useful for smoke runs)",
    )
    parser.add_argument("--vllm-base-url", default=DEFAULT_VLLM_BASE_URL)
    parser.add_argument("--metrics-url", default=DEFAULT_METRICS_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--python", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--react-step-limit", type=int, default=45)
    parser.add_argument("--command-timeout", type=int, default=60)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help=(
            "Sampling temperature; defaults to 1.0 for --contract dual-tool-v3 "
            "(Qwen3.8 Thinking-Mode generation_config.json) and 0.0 for dual-tool-v2"
        ),
    )
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument(
        "--top-k",
        type=int,
        default=20,
        help="Sampling top-k cutoff (0 or negative disables)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Sampling seed (negative disables seeding)",
    )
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
        "--allow-tokenizer-fallback",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="With --contract dual-tool-v3, permit the heuristic tokenizer fallback "
        "instead of failing when vLLM /tokenize is unreachable",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("scratch/final1-eval-report.json"),
    )
    return parser


def _verify_gold(args: argparse.Namespace, instance_ids: list[str]) -> int:
    """Grade gold + empty patches per instance; print a JSON summary (no LLM calls)."""
    summary: dict[str, Any] = {"instances": []}
    for iid in instance_ids:
        try:
            bundle, _ = ensure_rebench_bundle(
                iid,
                parquet_path=args.rebench_parquet,
                workspaces_dir=args.rebench_workspaces,
                pull_image=True,
                grader_timeout_s=args.grader_timeout_s,
            )
            result = verify_rebench_gold_and_empty(bundle, timeout_s=args.grader_timeout_s)
        except (EvalHarnessError, OSError) as exc:
            result = {"instance_id": iid, "error": str(exc), "valid": False}
        summary["instances"].append(result)
        print(f"[verify-gold] {iid}: valid={result.get('valid')}")
    summary["all_valid"] = bool(summary["instances"]) and all(
        r.get("valid") for r in summary["instances"]
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary["all_valid"] else 1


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
    if args.max_instances is not None and args.max_instances > 0:
        instance_ids = instance_ids[: args.max_instances]

    if args.benchmark == BENCHMARK_SWE_REBENCH and args.verify_gold:
        return _verify_gold(args, instance_ids)

    if not instance_ids:
        parser.error("--instances must select at least one instance (or a valid preset)")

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
        benchmark=args.benchmark,
        bridge_contract=args.contract,
        rebench_parquet=args.rebench_parquet,
        rebench_workspaces=args.rebench_workspaces,
        max_instances=None,
        allow_tokenizer_fallback=args.allow_tokenizer_fallback,
        temperature=args.temperature,
        top_p=args.top_p,
        top_k=args.top_k,
        seed=args.seed,
    )
    write_atomic_json(args.out, report)
    print(json.dumps(report["summary_by_arm"], indent=2))
    print(json.dumps(report["factorial_effects"], indent=2))
    print(f"Wrote report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
