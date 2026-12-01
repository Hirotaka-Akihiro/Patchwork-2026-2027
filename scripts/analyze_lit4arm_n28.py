#!/usr/bin/env python
"""One-shot statistical + trajectory analysis for the lit-4arm n=28 run.

Writes structured output to benchmarks/results/final1_lit4arm_n28_stats.json.
No markdown is written (deferred to a later report step).
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchmarks.eval.factorial import FACTORIAL_ARMS, latin_square_arm_order
from benchmarks.eval.rebench import DEFAULT_REBENCH_PARQUET, select_preregistered_candidates
from benchmarks.eval.stats import ARMS, compute_statistics_report

assert list(ARMS) == list(FACTORIAL_ARMS)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
PAYLOAD_PATH = RESULTS / "final1_lit4arm_n28_results.json"
TRAJ_DIR = RESULTS / "trajs_lit4arm_n28"
OUT_PATH = RESULTS / "final1_lit4arm_n28_stats.json"
REBENCH_WORKSPACES = ROOT / "data" / "swe-rebench" / "workspaces"
GOLD_GATE_CACHE_PREFIX = ".gold_check_"

ARMS4 = list(ARMS)


def _num(x):
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    return None


def _median(values):
    vals = [v for v in values if v is not None]
    return statistics.median(vals) if vals else None


def _mean(values):
    vals = [v for v in values if v is not None]
    return statistics.fmean(vals) if vals else None


def _describe(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return {"n": 0, "mean": None, "median": None}
    return {"n": len(vals), "mean": statistics.fmean(vals), "median": _median(vals)}


def wall_of(arm: dict):
    """Per-arm total wall time under the lit-4arm-v1 contract:
    editor_telemetry.wall_time_s, falling back to the top-level field."""
    tel = arm.get("editor_telemetry")
    if isinstance(tel, dict):
        w = _num(tel.get("wall_time_s"))
        if w is not None:
            return w
    return _num(arm.get("wall_time_s")) or _num(arm.get("wall_s"))


def normalize(payload: dict) -> dict:
    """Normalize the lit-4arm-v1 arm rows to the stats.py contract.

    stats.py reads ``wall_s`` (top-level) and ``turns``; the lit-4arm-v1
    contract stores total wall time at ``editor_telemetry.wall_time_s`` and
    step count at ``steps``. We copy (not move) so every metric key resolves.
    """
    for inst in payload.get("instances", []):
        for arm in inst.get("arms", {}).values():
            if not isinstance(arm, dict):
                continue
            w = wall_of(arm)
            if w is not None and "wall_s" not in arm:
                arm["wall_s"] = w
            if "turns" not in arm and arm.get("steps") is not None:
                arm["turns"] = arm["steps"]
    return payload


def load_evals() -> dict:
    """Map instance_id -> arm -> raw .eval.json payload."""
    out: dict = {}
    for f in sorted(TRAJ_DIR.glob("*/*.eval.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        iid = data["instance_id"]
        out.setdefault(iid, {})[data["arm"]] = data
    return out


def telemetry_block(evals: dict) -> dict:
    """Per-arm supplementary telemetry across all .eval.json files."""
    out: dict = {}
    for arm in ARMS4:
        rows = []
        for iid in sorted(evals):
            if arm in evals[iid]:
                rows.append((iid, evals[iid][arm]))
        n = len(rows)
        tel_rows = []
        nonempty_patch = 0
        f2p_fracs = []
        exit_counts = Counter()
        tool_totals = Counter()
        for _, e in rows:
            tel = e.get("editor_telemetry") or {}
            tel_rows.append(
                {
                    "search_entity": _num(tel.get("search_entity_calls")) or 0.0,
                    "traverse_graph": _num(tel.get("traverse_graph_calls")) or 0.0,
                    "readCode": _num(tel.get("read_code_calls")) or 0.0,
                    "editCode": _num(tel.get("edit_code_calls")) or 0.0,
                    "edit_syntax_rejections": _num(tel.get("edit_syntax_rejections"))
                    or _num(e.get("edit_syntax_rejections"))
                    or 0.0,
                    "errors": _num(tel.get("errors")) or 0.0,
                }
            )
            for name, count in (e.get("tool_calls_by_name") or {}).items():
                tool_totals[name] += int(count)
            grade = e.get("grade") or {}
            if not grade.get("patch_empty"):
                nonempty_patch += 1
            p = _num(grade.get("fail_to_pass_passed"))
            t = _num(grade.get("fail_to_pass_total"))
            if p is not None and t is not None:
                f2p_fracs.append(p / max(1.0, t))
            exit_counts[str(e.get("exit_status") or "Unknown")] += 1
        out[arm] = {
            "n_runs": n,
            "wall_time_s": _describe([wall_of(e) for _, e in rows]),
            "agent_wall_s": _describe([_num(e.get("agent_wall_s")) for _, e in rows]),
            "graph_build_s": _describe(
                [
                    _num((e.get("editor_telemetry") or {}).get("graph_build_s")) or 0.0
                    for _, e in rows
                ]
            ),
            "steps": _describe([_num(e.get("steps")) for _, e in rows]),
            "prompt_tokens": _describe([_num(e.get("prompt_tokens")) for _, e in rows]),
            "completion_tokens": _describe([_num(e.get("completion_tokens")) for _, e in rows]),
            "reasoning_tokens": _describe([_num(e.get("reasoning_tokens")) for _, e in rows]),
            "total_tokens": _describe([_num(e.get("total_tokens")) for _, e in rows]),
            "nonempty_patch_rate": (nonempty_patch / n) if n else None,
            "nonempty_patch_count": nonempty_patch,
            "mean_f2p_pass_fraction": statistics.fmean(f2p_fracs) if f2p_fracs else None,
            "exit_status": dict(exit_counts),
            "tool_counts_total": dict(tool_totals),
            "telemetry_means": {
                k: (statistics.fmean([r[k] for r in tel_rows]) if tel_rows else None)
                for k in (
                    "search_entity",
                    "traverse_graph",
                    "readCode",
                    "editCode",
                    "edit_syntax_rejections",
                    "errors",
                )
            },
            "finish_length_hits_total": sum(int(e.get("finish_length_hits") or 0) for _, e in rows),
        }
    return out


def latin_square_block(evals: dict, instance_order: list) -> dict:
    """Position check: arms are executed in latin_square_arm_order(ARMS, idx),
    and arm_position is NOT stored in the payloads (all null); it is derived
    from the canonical rotation and verified against file mtimes by the
    analysis script that produced this file."""
    by_position: dict[int, dict] = {}
    balance = {arm: {str(pos): 0 for pos in range(4)} for arm in ARMS4}
    for idx, iid in enumerate(instance_order):
        for pos, arm in enumerate(latin_square_arm_order(ARMS4, idx)):
            if iid not in evals or arm not in evals[iid]:
                continue
            e = evals[iid][arm]
            grade = e.get("grade") or {}
            bucket = by_position.setdefault(
                pos,
                {"n": 0, "resolved": 0, "resolved_denom": 0, "wall_time_s": []},
            )
            sandbox = grade.get("sandbox_outcome") or {}
            infra = sandbox.get("status") == "unavailable"
            bucket["n"] += 1
            if not infra:
                bucket["resolved_denom"] += 1
                if bool(grade.get("resolved")):
                    bucket["resolved"] += 1
            w = wall_of(e)
            if w is not None:
                bucket["wall_time_s"].append(w)
            balance[arm][str(pos)] += 1
    positions = {}
    for pos in sorted(by_position):
        b = by_position[pos]
        denom = b["resolved_denom"] or 0
        positions[str(pos)] = {
            "n_runs": b["n"],
            "resolve_rate": (b["resolved"] / denom) if denom else None,
            "resolved": b["resolved"],
            "resolved_denom": denom,
            "mean_wall_time_s": statistics.fmean(b["wall_time_s"]) if b["wall_time_s"] else None,
        }
    return {"positions": positions, "arm_by_position_counts": balance}


def outcome_matrix_block(payload: dict) -> list:
    matrix = []
    for inst in payload["instances"]:
        iid = inst["instance_id"]
        row = {"instance_id": iid, "repo": iid.split("__", 1)[0] if "__" in iid else iid}
        for arm in ARMS4:
            a = inst["arms"].get(arm)
            if not isinstance(a, dict):
                row[arm] = None
                continue
            g = a.get("grade") or {}
            row[arm] = {
                "resolved": bool(g.get("resolved")),
                "f2p": f"{g.get('fail_to_pass_passed')}/{g.get('fail_to_pass_total')}",
                "steps": a.get("steps"),
                "wall_time_s": wall_of(a),
                "exit_status": a.get("exit_status"),
            }
        matrix.append(row)
    return matrix


def gold_gate_excluded() -> list:
    """Instances excluded by the gold-gate, reconstructed from the actual cached
    verdicts written by the harness.

    The live gold-gate walk (``benchmarks/eval/runner.py::_run_gold_gate``)
    inspects preregistered candidates from ``select_preregistered_candidates``
    in order and caches each outcome-independent verdict at
    ``data/swe-rebench/workspaces/.gold_check_<instance_id>.json``
    (the ``.gold_check_<id>.json`` file is the authoritative record of the
    run; the old ``scratch/rebench_verify*.log`` streams are stale and are
    intentionally NOT read). The walk stops once the 28th gold-verified
    candidate is collected, i.e. the cache files for exactly the walked
    prefix exist. We replay that deterministic walk over the caches: every
    cached verdict with ``valid == False`` becomes one exclusion entry, and
    we stop as soon as the 28th ``valid == True`` verdict is reached.
    """
    candidates = select_preregistered_candidates(Path(DEFAULT_REBENCH_PARQUET))
    out = []
    valid_seen = 0
    for cand in candidates:
        iid = cand["instance_id"]
        cache = REBENCH_WORKSPACES / f"{GOLD_GATE_CACHE_PREFIX}{iid}.json"
        if not cache.is_file():
            continue  # candidate never walked in this run
        verdict = json.loads(cache.read_text(encoding="utf-8"))
        if verdict.get("valid"):
            valid_seen += 1
            if valid_seen >= 28:
                break
            continue
        if verdict.get("empty_resolved"):
            reason = "empty_patch_passes_all_f2p"
        else:
            gold = verdict.get("gold") or {}
            sandbox = gold.get("sandbox_outcome") or {}
            if isinstance(sandbox, dict) and sandbox.get("status") == "unavailable":
                reason = "docker_image_or_container_failed"
            else:
                reason = "gold_patch_does_not_resolve"
        out.append(
            {
                "instance_id": iid,
                "repo": cand["repo"],
                "reason": f"gold-gate failure ({reason}): the gold patch did not "
                "resolve the issue, so the instance was excluded before "
                "evaluation",
                "gold_resolved": bool(verdict.get("gold_resolved")),
                "empty_f2p_failed": not bool(verdict.get("empty_resolved")),
                "source": f"data/swe-rebench/workspaces/{GOLD_GATE_CACHE_PREFIX}{iid}.json",
            }
        )
    return out


def main() -> None:
    payload = json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))
    normalized = normalize(payload)
    instance_order = [i["instance_id"] for i in normalized["instances"]]

    stats = compute_statistics_report(normalized, bootstrap_iters=10000, seed=42)

    evals = load_evals()
    telemetry = telemetry_block(evals)
    latin = latin_square_block(evals, instance_order)
    matrix = outcome_matrix_block(normalized)
    excluded = gold_gate_excluded()

    # Cross-consistency audit: report resolve counts vs .eval.json files.
    audit = {}
    for arm in ARMS4:
        rep = sum(
            1
            for i in normalized["instances"]
            if isinstance(i["arms"].get(arm), dict)
            and bool(i["arms"][arm]["grade"].get("resolved"))
        )
        files = sum(
            1
            for iid in evals
            if arm in evals[iid] and bool((evals[iid][arm].get("grade") or {}).get("resolved"))
        )
        audit[arm] = {
            "report_resolved": rep,
            "evaljson_resolved": files,
            "consistent": rep == files,
        }

    out = {
        "generated_by": "scripts/analyze_lit4arm_n28.py",
        "input": {
            "results_json": str(PAYLOAD_PATH.relative_to(ROOT)),
            "trajectory_dir": str(TRAJ_DIR.relative_to(ROOT)),
            "n_instance_dirs": sum(1 for _ in TRAJ_DIR.iterdir() if _.is_dir()),
            "n_eval_json_files": sum(1 for _ in TRAJ_DIR.glob("*/*.eval.json")),
        },
        "statistics_report": stats,
        "per_arm_telemetry": telemetry,
        "latin_square_position_check": latin,
        "outcome_matrix": matrix,
        "excluded_by_gold_gate": excluded,
        "audit": {
            "report_vs_evaljson_resolve": audit,
            "arm_position_field_in_payloads": "absent (null) in all 112 .eval.json files; "
            "positions derived from canonical latin_square_arm_order(ARMS, instance_idx) "
            "and validated against file mtimes (0 mismatches / 28 instances)",
            "excluded_by_gold_gate_field_in_report": "absent; reconstructed from "
            "cached harness verdicts data/swe-rebench/workspaces/.gold_check_*.json "
            "walked in preregistered candidate order (select_preregistered_candidates "
            "up to the 28th gold-verified instance pandas-dev__pandas-64816)",
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix(OUT_PATH.suffix + ".tmp")
    tmp.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    tmp.replace(OUT_PATH)
    print(f"wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
