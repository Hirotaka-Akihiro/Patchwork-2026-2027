"""Run the ``lit4arm-n28`` 2x2 factorial across multiple seeds (k>=1).

The single-seed study committed as ``benchmarks/results/final1_lit4arm_n28_results.json``
(seeds=42) can be replicated with ``--seeds 43,44``. Each seed is written to its own
results/trajectory pair so the seed-42 artefacts are never overwritten; the runner's
resume cache is seed-keyed, so an interrupted replicate continues where it stopped.

Examples
--------
Preflight only (no model calls, no grading)::

    python scripts/run_lit4arm_seeds.py --check-only

Replicate seeds 43 and 44 (224 rollouts, ~25 h on the reference RTX 3090)::

    python scripts/run_lit4arm_seeds.py --seeds 43,44

The script refuses to start when the vLLM endpoint, the Docker grader or the Python
environment is not usable, because a half-broken run silently produces empty patches
that are graded as agent failures.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
PARQUET = ROOT / "data" / "swe-rebench" / "raw" / "leaderboard-2026_03.parquet"
ARMS = "A1_react,A2_context,A3_edit,A4_full"
N_INSTANCES = 28
RUNS_PER_SEED = N_INSTANCES * 4


def results_path(seed: int) -> Path:
    return RESULTS / f"final1_lit4arm_n28_seed{seed}_results.json"


def trajs_dir(seed: int) -> Path:
    return RESULTS / f"trajs_lit4arm_n28_seed{seed}"


def _http_ok(url: str, timeout: float = 5.0) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            body = resp.read(4096).decode("utf-8", "replace")
            return resp.status == 200, body
    except (urllib.error.URLError, TimeoutError, OSError) as exc:  # pragma: no cover
        return False, str(exc)


def preflight(vllm_base_url: str) -> list[str]:
    """Return a list of blocking problems (empty means the run can start)."""
    problems: list[str] = []

    if not PARQUET.is_file():
        problems.append(f"missing SWE-rebench parquet: {PARQUET}")

    ok, body = _http_ok(vllm_base_url.rstrip("/") + "/models")
    if not ok:
        problems.append(f"vLLM endpoint unreachable at {vllm_base_url} ({body[:160]})")
    elif "id" not in body:
        problems.append(f"vLLM endpoint returned an unexpected /models payload: {body[:160]}")

    try:
        docker = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if docker.returncode != 0:
            problems.append(f"Docker daemon not usable ({docker.stderr.strip()[:160]})")
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        problems.append(f"docker CLI not runnable ({exc})")

    probe = subprocess.run(
        [sys.executable, "-c", "import patchwork, benchmarks.eval.runner"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src") + os.pathsep + str(ROOT)},
    )
    if probe.returncode != 0:
        tail = (
            (probe.stderr or probe.stdout).strip().splitlines()[-1]
            if probe.stderr or probe.stdout
            else ""
        )
        problems.append(f"runner environment not importable with {sys.executable} ({tail})")

    return problems


def completed_runs(path: Path) -> int:
    if not path.is_file():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    return sum(1 for inst in payload.get("instances", []) for _ in inst.get("arms", {}))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Multi-seed lit4arm-n28 replication driver")
    parser.add_argument("--seeds", default="43,44", help="Comma-separated seeds (default: 43,44)")
    parser.add_argument("--arms", default=ARMS, help=f"Comma-separated arms (default: {ARMS})")
    parser.add_argument("--step-limit", type=int, default=50)
    parser.add_argument("--max-instances", type=int, default=N_INSTANCES)
    parser.add_argument(
        "--vllm-base-url",
        default=os.environ.get("VLLM_BASE_URL", "http://127.0.0.1:18020/v1"),
    )
    parser.add_argument("--check-only", action="store_true", help="Run preflight checks and exit")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-run seeds that already look complete",
    )
    args = parser.parse_args(argv)

    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    if not seeds:
        print("no seeds given", file=sys.stderr)
        return 2

    print(f"vLLM  : {args.vllm_base_url}")
    print(f"seeds : {seeds}  arms: {args.arms}  step-limit: {args.step_limit}")
    for seed in seeds:
        print(f"  seed {seed}: {results_path(seed)}  trajs: {trajs_dir(seed)}")

    problems = preflight(args.vllm_base_url)
    if problems:
        print("\nPREFLIGHT FAILED:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print(
            "\nNothing was launched. Start the vLLM server (MAX_LEN=150000) and Docker, "
            "repair the Python environment, then re-run this command.",
            file=sys.stderr,
        )
        return 1
    print("preflight OK")
    if args.check_only:
        return 0

    for seed in seeds:
        done = completed_runs(results_path(seed))
        if done >= RUNS_PER_SEED and not args.force:
            print(f"seed {seed}: already complete ({done} arm-runs), skipping")
            continue
        if done:
            print(f"seed {seed}: resuming ({done}/{RUNS_PER_SEED} arm-runs on disk)")

        cmd = [
            sys.executable,
            "-m",
            "benchmarks.eval.runner",
            "--benchmark",
            "swe-rebench",
            "--split",
            "2026_03",
            "--arms",
            args.arms,
            "--step-limit",
            str(args.step_limit),
            "--seed",
            str(seed),
            "--max-instances",
            str(args.max_instances),
            "--verify-gold",
            "--output",
            str(results_path(seed)),
            "--trajs-dir",
            str(trajs_dir(seed)),
        ]
        print(f"\n=== seed {seed} ===\n$ {' '.join(cmd)}", flush=True)
        env = {**os.environ, "VLLM_BASE_URL": args.vllm_base_url}
        proc = subprocess.run(cmd, cwd=ROOT, env=env, check=False)
        if proc.returncode != 0:
            print(f"seed {seed} failed with exit code {proc.returncode}", file=sys.stderr)
            return proc.returncode
        print(f"seed {seed}: {completed_runs(results_path(seed))} arm-runs written")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
