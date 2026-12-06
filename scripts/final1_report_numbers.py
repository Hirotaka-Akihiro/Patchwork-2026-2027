"""Re-derive every Final-1 report statistic from the raw lit-4arm trajectories.

Inputs (read-only, committed in the repository):

* ``benchmarks/results/trajs_lit4arm_n28{,_seed43,_seed44}/<instance>/<arm>.eval.json``
  -- grader verdict, exit status, token counts and step counts per rollout;
* ``.../<arm>.traj.json`` -- the full agent conversation, from which every
  tool call and every tool response is counted directly.

Output: ``benchmarks/results/final1_report_numbers.json``. Every number quoted in
Chapter 8 of the Final-1 report is read from this file.

Usage::

    uv run python scripts/final1_report_numbers.py
"""

from __future__ import annotations

import json
import math
import random
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from scipy.stats import binomtest, chi2, t

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
SEED_DIRS = {
    "42": "trajs_lit4arm_n28",
    "43": "trajs_lit4arm_n28_seed43",
    "44": "trajs_lit4arm_n28_seed44",
}
ARMS = ("A1_react", "A2_context", "A3_edit", "A4_full")
SEEDS = tuple(SEED_DIRS)
BOOT_ITERS = 10_000
BOOT_SEED = 42
Z95 = 1.959963984540054
Z80 = 0.8416212335729143

Key = tuple[str, str, str]  # (instance, seed, arm)


def _edit_outcome(content: str) -> str:
    body = content.split("<output>", 1)[-1].lstrip()
    if content.startswith("<returncode>0") and body.startswith("Applied"):
        return "applied"
    if "Selector not found" in content:
        return "selector_not_found"
    return "other_error"


def _is_test(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    return (
        any(p in ("tests", "test", "testing") for p in parts[:-1])
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name == "conftest.py"
    )


def load_runs() -> dict[Key, dict[str, Any]]:
    runs: dict[Key, dict[str, Any]] = {}
    for seed, dirname in SEED_DIRS.items():
        for eval_path in sorted((RESULTS / dirname).glob("*/*.eval.json")):
            ev = json.loads(eval_path.read_text(encoding="utf-8"))
            traj_path = eval_path.with_name(eval_path.name.replace(".eval.json", ".traj.json"))
            traj = json.loads(traj_path.read_text(encoding="utf-8"))
            msgs = traj["messages"]
            names: dict[str, tuple[str, str]] = {}
            calls: Counter[str] = Counter()
            for m in msgs:
                for tc in m.get("tool_calls") or []:
                    fn = tc["function"]["name"]
                    calls[fn] += 1
                    names[tc["id"]] = (fn, tc["function"].get("arguments") or "{}")
            edits: list[str] = []
            multiline: list[tuple[str, int]] = []
            for m in msgs:
                if m.get("role") != "tool" or m.get("tool_call_id") not in names:
                    continue
                fn, args = names[m["tool_call_id"]]
                if fn != "editCode":
                    continue
                outcome = _edit_outcome(m.get("content") or "")
                edits.append(outcome)
                selector = str(json.loads(args).get("selector", ""))
                if "\n" in selector:
                    multiline.append((outcome, selector.count("\n")))
            grade = ev.get("grade") or {}
            patch = str(ev.get("patch_diff") or "")
            # One text per agent step (its tool calls and message), for "when did the agent
            # first name a file" in the failure analysis.
            step_texts = [
                json.dumps(m.get("tool_calls") or []) + str(m.get("content") or "")
                for m in msgs
                if m.get("role") == "assistant"
            ]
            runs[(ev["instance_id"], seed, ev["arm"])] = {
                "patch_empty": bool(grade.get("patch_empty")) or not patch.strip(),
                "patch_files": {
                    f for f in re.findall(r"^diff --git a/(\S+)", patch, re.M) if not _is_test(f)
                },
                "step_texts": step_texts,
                "resolved": int(bool(grade.get("resolved"))),
                "exit": ev["exit_status"],
                "steps": int(ev["steps"]),
                "tokens": int(ev["total_tokens"]),
                "wall_s": float(ev["wall_time_s"]),
                "calls": dict(calls),
                "edits": edits,
                "multiline": multiline,
                "system_prompt": msgs[0]["content"],
                "first_user": msgs[1]["content"],
                "cfg_seed": str(ev["cache_config"].get("seed")),
                "model_kwargs": traj["info"]["config"]["model"]["model_kwargs"],
                "step_limit": ev["cache_config"].get("step_limit"),
            }
    return runs


def wilson(k: int, n: int) -> tuple[float, float]:
    p = k / n
    d = 1 + Z95**2 / n
    c = (p + Z95**2 / (2 * n)) / d
    h = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n * n)) / d
    return c - h, c + h


def pct(x: float) -> float:
    return round(100 * x, 1)


def main() -> None:
    runs = load_runs()
    instances = sorted({k[0] for k in runs})
    assert len(runs) == 336 and len(instances) == 28
    assert all(r["cfg_seed"] == k[1] for k, r in runs.items())

    def res(i: str, s: str, a: str) -> int:
        return runs[(i, s, a)]["resolved"]

    out: dict[str, Any] = {"generated_by": "scripts/final1_report_numbers.py"}

    # --- protocol facts read from the trajectories ---------------------------
    prompts = {r["system_prompt"] for r in runs.values()}
    by_cell: dict[tuple[str, str], set[str]] = {}
    for (i, s, _), r in runs.items():
        by_cell.setdefault((i, s), set()).add(r["first_user"])
    mk = next(iter(runs.values()))["model_kwargs"]
    out["protocol"] = {
        "n_runs": len(runs),
        "n_instances": len(instances),
        "seeds": list(SEEDS),
        "distinct_system_prompts": len(prompts),
        "system_prompt_lines": len(next(iter(prompts)).splitlines()),
        "cells_with_differing_task_prompt": sum(len(v) > 1 for v in by_cell.values()),
        "runs_with_injected_repository_context": sum(
            "repository_context" in r["first_user"] for r in runs.values()
        ),
        "temperature": mk.get("temperature"),
        "top_p": mk.get("top_p"),
        "top_k": (mk.get("extra_body") or {}).get("top_k"),
        "max_tokens_per_turn": mk.get("max_tokens"),
        "step_limit": next(iter(runs.values()))["step_limit"],
    }

    # --- resolve rates -------------------------------------------------------
    rng = random.Random(BOOT_SEED)
    boot_samples = [[rng.choice(instances) for _ in instances] for _ in range(BOOT_ITERS)]

    def arm_rate(sample: list[str], a: str) -> float:
        return sum(res(i, s, a) for i in sample for s in SEEDS) / (3 * len(sample))

    arms: dict[str, Any] = {}
    for a in ARMS:
        per_seed = {s: sum(res(i, s, a) for i in instances) for s in SEEDS}
        k = sum(per_seed.values())
        rows = [[res(i, s, a) for s in SEEDS] for i in instances]
        g, n = len(rows), 3
        grand = sum(map(sum, rows)) / (g * n)
        msb = n * sum((sum(y) / n - grand) ** 2 for y in rows) / (g - 1)
        msw = sum((v - sum(y) / n) ** 2 for y in rows for v in y) / (g * (n - 1))
        icc = (msb - msw) / (msb + (n - 1) * msw)
        boots = sorted(arm_rate(smp, a) for smp in boot_samples)
        wl, wh = wilson(k, 84)
        cell = [runs[(i, s, a)] for i in instances for s in SEEDS]
        arms[a] = {
            "per_seed_resolved": per_seed,
            "pooled_resolved": k,
            "pooled_rate_pct": pct(k / 84),
            "wilson95_pct_independent_runs": [pct(wl), pct(wh)],
            "task_cluster_bootstrap95_pct": [
                pct(boots[int(0.025 * BOOT_ITERS)]),
                pct(boots[int(0.975 * BOOT_ITERS) - 1]),
            ],
            "icc1": round(icc, 3),
            "tasks_with_mixed_outcome_across_seeds": sum(1 for y in rows if 0 < sum(y) < 3),
            "majority_resolved_tasks": sum(1 for y in rows if sum(y) >= 2),
            "step_limit_hits": sum(r["exit"] == "LimitsExceeded" for r in cell),
            "mean_steps": round(statistics.mean(r["steps"] for r in cell), 1),
            "mean_total_tokens": round(statistics.mean(r["tokens"] for r in cell)),
            "shell_calls_per_run": round(
                statistics.mean(r["calls"].get("bash", 0) for r in cell), 1
            ),
            "search_entity_calls_per_run": round(
                statistics.mean(r["calls"].get("search_entity", 0) for r in cell), 2
            ),
            "runs_using_search_entity": sum(r["calls"].get("search_entity", 0) > 0 for r in cell),
            "traverse_graph_calls": sum(r["calls"].get("traverse_graph", 0) for r in cell),
            "runs_using_editCode": sum(r["calls"].get("editCode", 0) > 0 for r in cell),
        }
    out["arms"] = arms
    base_tok = arms["A1_react"]["mean_total_tokens"]
    for a in ARMS:
        arms[a]["token_change_vs_baseline_pct"] = pct(arms[a]["mean_total_tokens"] / base_tok - 1)

    exits = Counter(r["exit"] for r in runs.values())
    out["termination"] = {
        "exit_status_counts": dict(exits),
        "resolved_total": sum(r["resolved"] for r in runs.values()),
        "resolved_after_step_limit": sum(
            r["resolved"] for r in runs.values() if r["exit"] == "LimitsExceeded"
        ),
        "resolved_after_format_errors": sum(
            r["resolved"] for r in runs.values() if r["exit"] == "RepeatedFormatError"
        ),
        "mean_run_minutes": round(statistics.mean(r["wall_s"] for r in runs.values()) / 60, 1),
        "total_run_hours": round(sum(r["wall_s"] for r in runs.values()) / 3600, 1),
    }

    # --- 2x2 factorial effects -----------------------------------------------
    def effects(sample: list[str], seeds: tuple[str, ...] = SEEDS) -> dict[str, float]:
        m = {
            a: sum(res(i, s, a) for i in sample for s in seeds) / (len(seeds) * len(sample))
            for a in ARMS
        }
        return {
            "graph_tools_main": ((m["A2_context"] + m["A4_full"]) - (m["A1_react"] + m["A3_edit"]))
            / 2,
            "guarded_editing_main": (
                (m["A3_edit"] + m["A4_full"]) - (m["A1_react"] + m["A2_context"])
            )
            / 2,
            "interaction": ((m["A4_full"] - m["A3_edit"]) - (m["A2_context"] - m["A1_react"])) / 2,
            "full_vs_baseline": m["A4_full"] - m["A1_react"],
        }

    point = effects(instances)
    boot_eff = [effects(smp) for smp in boot_samples]
    factorial: dict[str, Any] = {}
    for name, val in point.items():
        vs = sorted(b[name] for b in boot_eff)
        factorial[name] = {
            "estimate_pp": pct(val),
            "task_cluster_bootstrap95_pp": [
                pct(vs[int(0.025 * BOOT_ITERS)]),
                pct(vs[int(0.975 * BOOT_ITERS) - 1]),
            ],
        }

    def per_task_diff(i: str, s: str, factor: str) -> float:
        if factor == "graph_tools_main":
            return (
                res(i, s, "A2_context")
                + res(i, s, "A4_full")
                - res(i, s, "A1_react")
                - res(i, s, "A3_edit")
            ) / 2
        return (
            res(i, s, "A3_edit")
            + res(i, s, "A4_full")
            - res(i, s, "A1_react")
            - res(i, s, "A2_context")
        ) / 2

    for factor in ("graph_tools_main", "guarded_editing_main"):
        f = factorial[factor]
        # instance-level sign test and permutation test (tasks as the only random factor)
        inst_diff = [sum(per_task_diff(i, s, factor) for s in SEEDS) for i in instances]
        pos, neg = sum(d > 0 for d in inst_diff), sum(d < 0 for d in inst_diff)
        f["tasks_favouring"] = pos
        f["tasks_against"] = neg
        f["tasks_tied"] = len(instances) - pos - neg
        f["sign_test_p"] = round(binomtest(pos, pos + neg, 0.5).pvalue, 4) if pos + neg else 1.0
        prng = random.Random(BOOT_SEED)
        obs = abs(sum(inst_diff))
        hits = sum(
            abs(sum(d if prng.random() < 0.5 else -d for d in inst_diff)) >= obs - 1e-12
            for _ in range(20_000)
        )
        f["task_permutation_p"] = round(hits / 20_000, 4)
        # per-seed estimates and heterogeneity across seeds
        seed_eff, seed_se = [], []
        per_seed: dict[str, Any] = {}
        for s in SEEDS:
            d = [per_task_diff(i, s, factor) for i in instances]
            m = statistics.mean(d)
            se = statistics.stdev(d) / math.sqrt(len(d))
            seed_eff.append(m)
            seed_se.append(se)
            per_seed[s] = {"estimate_pp": pct(m), "ci95_pp": [pct(m - Z95 * se), pct(m + Z95 * se)]}
        f["per_seed"] = per_seed
        w = [1 / x**2 if x > 0 else 0.0 for x in seed_se]
        if all(x > 0 for x in w):
            pooled = sum(a * b for a, b in zip(w, seed_eff, strict=True)) / sum(w)
            q = sum(wi * (ei - pooled) ** 2 for wi, ei in zip(w, seed_eff, strict=True))
            f["seed_heterogeneity_Q"] = round(q, 2)
            f["seed_heterogeneity_p"] = round(float(chi2.sf(q, 2)), 4)
        # seed-level test: each seed is one replicate of the whole study
        mean_e = statistics.mean(seed_eff)
        se_e = statistics.stdev(seed_eff) / math.sqrt(3)
        tstat = mean_e / se_e if se_e > 0 else float("inf")
        f["seed_level_t"] = round(tstat, 2)
        f["seed_level_p"] = round(float(2 * t.sf(abs(tstat), 2)), 3)
        # minimum detectable effect at 80% power, alpha 0.05 (task-level variance)
        sd_task = statistics.stdev(d / 3 for d in inst_diff)
        f["mde80_task_level_pp"] = pct((Z95 + Z80) * sd_task / math.sqrt(len(instances)))
    out["factorial"] = factorial

    # --- McNemar on majority-of-seeds outcomes, BH-FDR --------------------------
    maj = {a: {i: int(sum(res(i, s, a) for s in SEEDS) >= 2) for i in instances} for a in ARMS}
    pairs = [
        ("A2_context", "A1_react"),
        ("A2_context", "A3_edit"),
        ("A3_edit", "A1_react"),
        ("A4_full", "A1_react"),
        ("A4_full", "A2_context"),
        ("A4_full", "A3_edit"),
    ]
    raw = []
    for x, y in pairs:
        b = sum(1 for i in instances if maj[x][i] and not maj[y][i])
        c = sum(1 for i in instances if maj[y][i] and not maj[x][i])
        raw.append((x, y, b, c, binomtest(b, b + c, 0.5).pvalue if b + c else 1.0))
    order = sorted(range(len(raw)), key=lambda j: raw[j][4])
    adj = [0.0] * len(raw)
    prev = 1.0
    for rank in range(len(raw), 0, -1):
        j = order[rank - 1]
        prev = min(prev, raw[j][4] * len(raw) / rank)
        adj[j] = prev
    out["mcnemar_majority"] = {
        f"{x} vs {y}": {"first_wins": b, "second_wins": c, "p": round(p, 4), "p_bh": round(q, 3)}
        for (x, y, b, c, p), q in zip(raw, adj, strict=True)
    }

    # --- guarded-editor call outcomes and their effect on results -------------
    edit_runs = {k: r for k, r in runs.items() if k[2] in ("A3_edit", "A4_full")}
    outcomes = Counter(o for r in edit_runs.values() for o in r["edits"])
    ml = [m for r in edit_runs.values() for m in r["multiline"]]
    partner = {"A3_edit": "A1_react", "A4_full": "A2_context"}
    groups: dict[str, list[tuple[int, int, bool, bool]]] = {
        "no_editCode_use": [],
        "edits_without_selector_failure": [],
        "edits_with_selector_failure": [],
    }
    for (i, s, a), r in edit_runs.items():
        p = runs[(i, s, partner[a])]
        if not r["edits"]:
            g = "no_editCode_use"
        elif "selector_not_found" in r["edits"]:
            g = "edits_with_selector_failure"
        else:
            g = "edits_without_selector_failure"
        groups[g].append(
            (
                r["resolved"],
                p["resolved"],
                r["exit"] == "LimitsExceeded",
                p["exit"] == "LimitsExceeded",
            )
        )
    failed_calls = outcomes["selector_not_found"] + outcomes["other_error"]
    out["guarded_editor"] = {
        "edit_calls": sum(outcomes.values()),
        "outcomes": dict(outcomes),
        "selector_not_found_pct": pct(outcomes["selector_not_found"] / sum(outcomes.values())),
        "multiline_selector_calls": len(ml),
        "multiline_selector_newlines": sum(n for _, n in ml),
        "multiline_selector_outcomes": dict(Counter(o for o, _ in ml)),
        "failed_edit_calls_share_of_steps_pct": pct(
            failed_calls / sum(r["steps"] for r in edit_runs.values())
        ),
        "paired_comparison": {
            g: {
                "runs": len(v),
                "resolved_pct": pct(sum(x[0] for x in v) / len(v)),
                "paired_no_editor_resolved_pct": pct(sum(x[1] for x in v) / len(v)),
                "step_limit_pct": pct(sum(x[2] for x in v) / len(v)),
                "paired_step_limit_pct": pct(sum(x[3] for x in v) / len(v)),
            }
            for g, v in groups.items()
        },
    }

    # --- does the graph-tools gain follow actual tool use? -------------------
    ctx_partner = {"A2_context": "A1_react", "A4_full": "A3_edit"}
    split: dict[str, list[int]] = {"search_entity_used": [], "search_entity_not_used": []}
    for (i, s, a), r in runs.items():
        if a in ctx_partner:
            key = (
                "search_entity_used"
                if r["calls"].get("search_entity", 0)
                else ("search_entity_not_used")
            )
            split[key].append(r["resolved"] - runs[(i, s, ctx_partner[a])]["resolved"])
    out["graph_tools_by_use"] = {
        k: {"runs": len(v), "gain_vs_paired_run_pp": pct(sum(v) / len(v))} for k, v in split.items()
    }

    # --- why runs failed --------------------------------------------------------
    # The benchmark's reference fixes are not stored with the runs, so the files a fix
    # needs are taken from the runs that resolved the task: a non-test file is "needed"
    # if every resolved run of that task changed it. Tasks no run resolved are reported
    # separately. A run "reaches" a needed file at the first step whose tool call or
    # message names one of them (full path, or the path without its first directory).
    needed: dict[str, set[str]] = {}
    for i in instances:
        sets = [
            r["patch_files"]
            for (ii, _s, _a), r in runs.items()
            if ii == i and r["resolved"] and r["patch_files"]
        ]
        if sets:
            needed[i] = set.intersection(*sets)

    def first_reach(r: dict[str, Any], files: set[str]) -> int | None:
        names = {f for f in files} | {f.split("/", 1)[1] for f in files if "/" in f}
        for step, text in enumerate(r["step_texts"], start=1):
            if any(n in text for n in names):
                return step
        return None

    categories: Counter[str] = Counter()
    missing_by_arm: dict[str, list[int]] = {a: [0, 0] for a in ARMS}
    reach_by_arm: dict[str, list[int | None]] = {a: [] for a in ARMS}
    for (i, _s, a), r in runs.items():
        if needed.get(i):
            reach_by_arm[a].append(first_reach(r, needed[i]))
        if r["resolved"]:
            continue
        if i not in needed or not needed[i]:
            categories["task_never_resolved"] += 1
        elif r["patch_empty"] or not r["patch_files"]:
            categories["no_code_change"] += 1
        elif needed[i] <= r["patch_files"]:
            categories["changed_all_needed_files"] += 1
            missing_by_arm[a][1] += 1
        else:
            categories["missed_a_needed_file"] += 1
            missing_by_arm[a][0] += 1
            missing_by_arm[a][1] += 1
    out["failure_analysis"] = {
        "definition": (
            "needed files = non-test files changed by every resolved run of the task; "
            "tasks with no resolved run are counted separately"
        ),
        "tasks_with_needed_files": sum(1 for v in needed.values() if v),
        "failed_runs": sum(1 for r in runs.values() if not r["resolved"]),
        "failed_by_category": dict(categories),
        "missed_a_needed_file_by_arm": {
            a: {"missed": m, "failed_runs_with_a_code_change": n}
            for a, (m, n) in missing_by_arm.items()
        },
        "first_step_naming_a_needed_file": {
            a: {
                "median": statistics.median([x for x in v if x is not None]),
                "runs": len(v),
                "never": sum(1 for x in v if x is None),
            }
            for a, v in reach_by_arm.items()
        },
    }

    path = RESULTS / "final1_report_numbers.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
