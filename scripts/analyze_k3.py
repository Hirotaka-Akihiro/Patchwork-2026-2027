"""Pool seeds 42/43/44 of the lit4arm-n28 study: resolve, seed variance, adoption.

Reads the per-seed `benchmarks/results/final1_lit4arm_n28_seed{42,43,44}_results.json`
files (seed 42 lives under the un-suffixed name) and the committed trajectories,
and writes:

* ``benchmarks/results/final1_lit4arm_k3_stats.json`` - deterministic statistics
* ``benchmarks/results/final1_lit4arm_k3_runs.csv``  - one row per arm-run (for teammates)
* a Markdown summary on stdout

Usage::

    python scripts/analyze_k3.py                 # all three seeds, require complete
    python scripts/analyze_k3.py --allow-partial # analyse whatever exists
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
ARMS = ("A1_react", "A2_context", "A3_edit", "A4_full")
SEEDS = (42, 43, 44)
N_INSTANCES = 28
N_ARMS = len(ARMS)


def results_path(seed: int) -> Path:
    name = (
        "final1_lit4arm_n28_results.json"
        if seed == 42
        else f"final1_lit4arm_n28_seed{seed}_results.json"
    )
    return RESULTS / name


def trajs_dir(seed: int) -> Path:
    name = "trajs_lit4arm_n28" if seed == 42 else f"trajs_lit4arm_n28_seed{seed}"
    return RESULTS / name


def load_seed(seed: int) -> dict[str, dict[str, dict]]:
    """Return {instance_id: {arm: cell}} for one seed."""
    payload = json.loads(results_path(seed).read_text(encoding="utf-8"))
    out: dict[str, dict[str, dict]] = {}
    for inst in payload.get("instances", []):
        out[inst["instance_id"]] = inst["arms"]
    return out


def bash_counts(seed: int) -> dict[tuple[str, str], int]:
    """Count ``bash`` tool calls per (instance, arm) from the raw trajectories."""
    counts: dict[tuple[str, str], int] = {}
    for inst_dir in sorted(trajs_dir(seed).iterdir()):
        if not inst_dir.is_dir():
            continue
        for arm in ARMS:
            path = inst_dir / f"{arm}.traj.json"
            if not path.is_file():
                continue
            n = 0
            try:
                traj = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for msg in traj.get("messages", []):
                for tc in msg.get("tool_calls") or []:
                    fn = tc.get("function") or {}
                    if fn.get("name") == "bash":
                        n += 1
            counts[(inst_dir.name, arm)] = n
    return counts


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def exact_mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / (2**n)
    return min(1.0, 2 * tail)


def bh_fdr(pvals: dict[str, float]) -> dict[str, float]:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out: dict[str, float] = {}
    prev = 1.0
    for rank, (key, p) in enumerate(reversed(items), start=1):
        idx = m - rank + 1
        adj = min(prev, p * m / idx)
        out[key] = min(1.0, adj)
        prev = adj
    return out


def icc_oneway(groups: list[list[float]]) -> dict[str, float]:
    """One-way random-effects ICC(1) over seeds within instance."""
    groups = [g for g in groups if g]
    k = len(groups[0]) if groups else 0
    n = len(groups)
    if n < 2 or k < 2:
        return {"icc": 0.0, "between_var": 0.0, "within_var": 0.0}
    grand = statistics.fmean(v for g in groups for v in g)
    ssb = sum(len(g) * (statistics.fmean(g) - grand) ** 2 for g in groups)
    ssw = sum((v - statistics.fmean(g)) ** 2 for g in groups for v in g)
    dfb, dfw = n - 1, n * (k - 1)
    msb, msw = ssb / dfb, ssw / dfw
    between = max(0.0, (msb - msw) / k)
    within = max(msw, 0.0)
    total = between + within
    return {
        "icc": round(between / total, 4) if total else 0.0,
        "between_var": round(between, 6),
        "within_var": round(within, 6),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pool lit4arm-n28 seeds and compute k=3 stats")
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--seeds", default="42,43,44")
    args = ap.parse_args(argv)

    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]

    data: dict[int, dict[str, dict[str, dict]]] = {}
    for seed in seeds:
        if not results_path(seed).is_file():
            if args.allow_partial:
                print(f"[skip] seed {seed}: no results file", file=sys.stderr)
                continue
            print(f"ERROR: missing {results_path(seed)}", file=sys.stderr)
            return 2
        data[seed] = load_seed(seed)
        n = len(data[seed])
        if n != N_INSTANCES and not args.allow_partial:
            print(f"ERROR: seed {seed} has {n}/{N_INSTANCES} instances", file=sys.stderr)
            return 2

    complete_seeds = [s for s in seeds if s in data and len(data[s]) == N_INSTANCES]
    if not complete_seeds:
        print("ERROR: no complete seed", file=sys.stderr)
        return 2

    instances = [iid for iid in data[complete_seeds[0]]]
    if any(set(data[s]) != set(instances) for s in complete_seeds):
        print("ERROR: seeds cover different instance sets", file=sys.stderr)
        return 2

    # ---- per-seed and pooled resolve -------------------------------------
    per_seed: dict[str, dict[str, dict]] = {}
    for seed in complete_seeds:
        row = {}
        for arm in ARMS:
            k = sum(bool(data[seed][i][arm]["grade"].get("resolved")) for i in instances)
            lo, hi = wilson(k, len(instances))
            row[arm] = {
                "resolved": k,
                "n": len(instances),
                "rate": round(k / len(instances), 4),
                "wilson95": [round(lo, 4), round(hi, 4)],
            }
        per_seed[str(seed)] = row

    pooled = {}
    for arm in ARMS:
        k = sum(
            bool(data[s][i][arm]["grade"].get("resolved"))
            for s in complete_seeds
            for i in instances
        )
        n = len(complete_seeds) * len(instances)
        lo, hi = wilson(k, n)
        pooled[arm] = {
            "resolved": k,
            "n": n,
            "rate": round(k / n, 4),
            "wilson95": [round(lo, 4), round(hi, 4)],
        }

    # ---- seed variance + ICC ---------------------------------------------
    seed_variance = {}
    for arm in ARMS:
        rates = [per_seed[str(s)][arm]["rate"] for s in complete_seeds]
        flips = sum(
            1
            for i in instances
            if len({bool(data[s][i][arm]["grade"].get("resolved")) for s in complete_seeds}) > 1
        )
        groups = [
            [float(bool(data[s][i][arm]["grade"].get("resolved"))) for s in complete_seeds]
            for i in instances
        ]
        seed_variance[arm] = {
            "per_seed_rate": [round(r, 4) for r in rates],
            "rate_range": round(max(rates) - min(rates), 4),
            "rate_sd": round(statistics.pstdev(rates), 4) if len(rates) > 1 else 0.0,
            "instances_flipping_across_seeds": flips,
            **icc_oneway(groups),
        }

    # ---- majority-of-seeds McNemar ---------------------------------------
    majority = {}
    for i in instances:
        majority[i] = {}
        for arm in ARMS:
            votes = sum(bool(data[s][i][arm]["grade"].get("resolved")) for s in complete_seeds)
            majority[i][arm] = votes >= math.ceil(len(complete_seeds) / 2)

    contrasts = {
        "A2 vs A1": ("A2_context", "A1_react"),
        "A3 vs A1": ("A3_edit", "A1_react"),
        "A4 vs A1": ("A4_full", "A1_react"),
        "A4 vs A2": ("A4_full", "A2_context"),
        "A4 vs A3": ("A4_full", "A3_edit"),
        "A2 vs A3": ("A2_context", "A3_edit"),
    }
    mcnemar = {}
    raw_p = {}
    for name, (a, b) in contrasts.items():
        bb = sum(1 for i in instances if majority[i][a] and not majority[i][b])
        cc = sum(1 for i in instances if majority[i][b] and not majority[i][a])
        p = exact_mcnemar(bb, cc)
        mcnemar[name] = {"a_wins": bb, "b_wins": cc, "p": round(p, 4)}
        raw_p[name] = p
    for name, adj in bh_fdr(raw_p).items():
        mcnemar[name]["p_fdr"] = round(adj, 4)

    # ---- tokens -----------------------------------------------------------
    tokens = {}
    for arm in ARMS:
        vals = [data[s][i][arm]["total_tokens"] for s in complete_seeds for i in instances]
        tokens[arm] = {
            "mean": round(statistics.fmean(vals)),
            "median": int(statistics.median(vals)),
        }

    # ---- adoption (per seed, summed over that seed's 28 runs) -------------
    adoption = {}
    for seed in complete_seeds:
        counts = bash_counts(seed)
        row = {}
        for arm in ARMS:
            rpc = Counter()
            for i in instances:
                for name, n in (data[seed][i][arm].get("tool_calls_by_name") or {}).items():
                    rpc[name] += int(n)
            row[arm] = {
                "bash": sum(counts.get((i, arm), 0) for i in instances),
                **{
                    name: rpc.get(name, 0)
                    for name in ("readCode", "editCode", "search_entity", "traverse_graph")
                },
            }
        adoption[str(seed)] = row

    payload = {
        "generated_by": "scripts/analyze_k3.py",
        "seeds": complete_seeds,
        "n_instances": len(instances),
        "per_seed_resolve": per_seed,
        "pooled_resolve": pooled,
        "seed_variance": seed_variance,
        "mcnemar_majority": mcnemar,
        "total_tokens": tokens,
        "adoption_by_seed": adoption,
    }
    out = RESULTS / "final1_lit4arm_k3_stats.json"
    out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    csv_path = RESULTS / "final1_lit4arm_k3_runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "seed",
                "instance_id",
                "arm",
                "resolved",
                "f2p_passed",
                "f2p_total",
                "p2p_passed",
                "p2p_total",
                "total_tokens",
                "steps",
                "exit_status",
                "bash",
                "readCode",
                "editCode",
                "search_entity",
                "traverse_graph",
            ]
        )
        for seed in complete_seeds:
            counts = bash_counts(seed)
            for i in instances:
                for arm in ARMS:
                    c = data[seed][i][arm]
                    g = c["grade"]
                    tc = c.get("tool_calls_by_name") or {}
                    w.writerow(
                        [
                            seed,
                            i,
                            arm,
                            int(bool(g.get("resolved"))),
                            g.get("fail_to_pass_passed"),
                            g.get("fail_to_pass_total"),
                            g.get("pass_to_pass_passed"),
                            g.get("pass_to_pass_total"),
                            c.get("total_tokens"),
                            c.get("steps"),
                            c.get("exit_status"),
                            counts.get((i, arm), 0),
                            tc.get("readCode", 0),
                            tc.get("editCode", 0),
                            tc.get("search_entity", 0),
                            tc.get("traverse_graph", 0),
                        ]
                    )

    # ---- console summary --------------------------------------------------
    print(
        f"seeds: {complete_seeds}  instances: {len(instances)}  "
        f"runs: {len(complete_seeds) * len(instances) * N_ARMS}"
    )
    print("\nPer-seed resolve (resolved/n):")
    for seed in complete_seeds:
        print(
            "  seed",
            seed,
            " ".join(
                f"{a}={per_seed[str(seed)][a]['resolved']}/{per_seed[str(seed)][a]['n']}"
                for a in ARMS
            ),
        )
    print("\nPooled resolve:")
    for arm in ARMS:
        p = pooled[arm]
        print(
            f"  {arm:12s} {p['resolved']:3d}/{p['n']} = {p['rate']:.4f}  "
            f"95% CI [{p['wilson95'][0]:.4f}, {p['wilson95'][1]:.4f}]"
        )
    print("\nSeed variance (resolve):")
    for arm in ARMS:
        s = seed_variance[arm]
        print(
            f"  {arm:12s} rates={s['per_seed_rate']} range={s['rate_range']:.3f} "
            f"ICC={s['icc']:.3f} flips={s['instances_flipping_across_seeds']}/28"
        )
    print("\nMcNemar on majority-of-seeds outcome:")
    for name, m in mcnemar.items():
        print(
            f"  {name:10s} b={m['a_wins']:2d} c={m['b_wins']:2d} "
            f"p={m['p']:.4f} p_fdr={m['p_fdr']:.4f}"
        )
    print("\nAdoption (summed per seed):")
    for seed in complete_seeds:
        print("  seed", seed, json.dumps(adoption[str(seed)]))
    print(f"\nwrote {out.relative_to(ROOT)}")
    print(f"wrote {csv_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
