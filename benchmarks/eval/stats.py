"""Statistical analysis and audit module for matched 2x2 factorial evaluations.

Computes per-arm summaries with Wilson score confidence intervals, invisible
CodeStruct M3 fairness telemetry, Montgomery ``2^2`` factorial effects with
instance-cluster bootstrap confidence intervals, and the full matched-pair
hypothesis-test battery (exact McNemar, Cochran's Q, within-subject 2x2
repeated-measures ANOVA, Wilcoxon signed-rank, paired t-tests) with
Benjamini-Hochberg FDR adjustment.

CLI::

    python -m benchmarks.eval.stats <input_json> [--out stats.json] [--md report.md]
        [--bootstrap-iters 10000] [--seed 42]

Test oracle provenance (AGENTS.md §6.4): every analytic quantity below is
verified in ``tests/test_eval_stats.py`` against hand-calculated values
derivable from textbook definitions (Montgomery, *Design and Analysis of
Experiments*, 10th ed., Ch. 6; exact binomial tails; Cochran 1952; Benjamini
& Hochberg 1995), never against the implementation's own output.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from benchmarks.eval.factorial import (
    ARM_FACTORS,
    LIT_4ARM_CONTRACT_VERSION,
)

#: Canonical 4-arm 2x2 factorial (Context x Editing).
#: ``A1_react`` = (C0,E0), ``A2_context`` = (C1,E0),
#: ``A3_edit`` = (C0,E1), ``A4_full`` = (C1,E1).
ARMS: tuple[str, ...] = (
    "A1_react",
    "A2_context",
    "A3_edit",
    "A4_full",
)

#: Canonical pairwise contrasts (first arm is the "treatment" arm).
PAIR_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("A2_context", "A1_react"),
    ("A3_edit", "A1_react"),
    ("A4_full", "A1_react"),
    ("A4_full", "A2_context"),
    ("A4_full", "A3_edit"),
    ("A2_context", "A3_edit"),
)

#: Per-arm metric keys for which mean/std/median/IQR are reported.
CONTINUOUS_METRICS: tuple[str, ...] = (
    "f2p_pass_rate",
    "total_tokens",
    "prompt_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "turns",
    "wall_s",
    "agent_wall_s",
    "graph_build_s",
)

#: Metrics covered by Montgomery factorial effects (arm-level summaries).
EFFECT_METRICS: tuple[str, ...] = (
    "resolve_rate",
    "f2p_pass_rate",
    "total_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "turns",
    "wall_s",
)

#: Metrics covered by matched-pair tests.
MATCHED_METRICS: tuple[str, ...] = (
    "f2p_pass_rate",
    "total_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "turns",
    "wall_s",
)

#: Core M3 editor-telemetry counters (always present in the schema).
CORE_TEL_KEYS: tuple[str, ...] = (
    "edit_calls",
    "view_calls",
    "str_replace_calls",
    "insert_calls",
    "indent_rescues",
    "compile_gate_rejections",
    "structural_rejections",
    "errors",
)

#: Additive CodeStruct-only discriminators read from ``editor_telemetry``
#: (absent in literal-mode runs).
ADDITIVE_TEL_KEYS: tuple[str, ...] = (
    "view_summaries",
    "view_unit_expansions",
    "boundary_rejections",
    "finish_length_hits",
)

#: Out-of-/tmp bash-edit counter. The dual-tool-v3 harness stores the full list
#: of flagged bash commands as a *top-level* ``bash_tracked_edits`` field on the
#: arm outcome (see ``benchmarks/eval/runner.py``), so this counter is derived
#: from ``len(arm["bash_tracked_edits"])`` — it is NOT an ``editor_telemetry``
#: field.  (Older payloads that carry an explicit integer counter fall back to
#: ``editor_telemetry["bash_tracked_edits_count"]``.)
BASH_EDIT_KEY = "bash_tracked_edits_count"

#: Every per-arm telemetry counter reported in the fairness-audit block.
ALL_TEL_KEYS: tuple[str, ...] = CORE_TEL_KEYS + ADDITIVE_TEL_KEYS + (BASH_EDIT_KEY,)

#: Z value for the two-sided 95% Wilson score interval.
_WILSON_Z = 1.959963984540054

_DEFAULT_BOOTSTRAP_ITERS = 10000
_DEFAULT_SEED = 42
_BH_Q = 0.05


# ---------------------------------------------------------------------------
# Schema access helpers
# ---------------------------------------------------------------------------


def _as_number(value: Any) -> float | None:
    """Coerce a JSON scalar to float, or return ``None`` when absent/invalid."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _arm_value(row: Mapping[str, Any], key: str) -> float | None:
    """Return an arm-level metric, deriving ``f2p_pass_rate`` from the grade block."""
    if key == "f2p_pass_rate":
        grade = row.get("grade")
        if not isinstance(grade, Mapping):
            return None
        passed = _as_number(grade.get("fail_to_pass_passed"))
        total = _as_number(grade.get("fail_to_pass_total"))
        denom = max(1.0, total if total is not None else 1.0)
        return (passed if passed is not None else 0.0) / denom
    if key == "graph_build_s":
        value = _as_number(row.get("graph_build_s"))
        return 0.0 if value is None else value
    return _as_number(row.get(key))


def _is_infra_unavailable(row: Mapping[str, Any]) -> bool:
    """True when an arm row is an infrastructure failure (Docker / setup error).

    An infrastructure-``unavailable`` outcome means the evaluation harness
    itself never ran (the model was never asked to answer), so it must be
    excluded from arm resolution denominators, McNemar, and Cochran's Q
    instead of being tallied as a failure (an unresolved arm).
    """
    grade = row.get("grade")
    if isinstance(grade, Mapping):
        sandbox = grade.get("sandbox_outcome")
        if isinstance(sandbox, Mapping) and sandbox.get("status") == "unavailable":
            return True
    sandbox = row.get("sandbox_outcome")
    return isinstance(sandbox, Mapping) and sandbox.get("status") == "unavailable"


def _tel_counter(row: Mapping[str, Any], key: str) -> int:
    """Return an additive integer counter from ``editor_telemetry`` (default 0)."""
    tel = row.get("editor_telemetry")
    if not isinstance(tel, Mapping):
        return 0
    value = tel.get(key, 0)
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    return 0


def _bash_edit_count(row: Mapping[str, Any]) -> int:
    """Count of ``bash`` tool-call commands that genuinely mutate files outside
    ``/tmp/`` for one arm outcome.

    The dual-tool-v3 harness records these as a top-level ``bash_tracked_edits``
    list on the arm outcome, so the count is ``len(arm["bash_tracked_edits"])``.
    Older payloads that instead stamp an explicit integer
    ``editor_telemetry["bash_tracked_edits_count"]`` are honoured as a fallback.
    """
    edits = row.get("bash_tracked_edits")
    if isinstance(edits, (list, tuple)):
        return len(edits)
    return _tel_counter(row, BASH_EDIT_KEY)


#: Legacy arm-name → canonical 4-arm mapping (pre-rename payload compatibility).
#: Older ``dual-tool-v2`` / ``dual-tool-v3`` payloads keyed the retrieval and
#: full-context arms as ``A5_context`` / ``A7_patchwork``; normalize them here
#: so historical reports flow through the canonical 4-arm pipeline.
_LEGACY_ARM_MAP: dict[str, str] = {
    "A5_context": "A2_context",
    "A7_patchwork": "A4_full",
}

#: Canonical arm → historical legacy key (inverse of :data:`_LEGACY_ARM_MAP`).
_CANONICAL_TO_LEGACY: dict[str, str] = {v: k for k, v in _LEGACY_ARM_MAP.items()}


def _normalize_arm_name(arm: str) -> str | None:
    """Map a legacy arm key to its canonical 4-arm name (or ``None`` if unknown)."""
    if arm in ARMS:
        return arm
    return _LEGACY_ARM_MAP.get(arm)


def extract_per_instance(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Normalize a factorial evaluation payload into per-instance arm records.

    Each record carries ``instance_id`` plus, per arm, ``resolved`` (0/1),
    ``f2p_pass_rate`` (``fail_to_pass_passed / max(1, fail_to_pass_total)``),
    the continuous metrics, and the telemetry counters. Arms missing from an
    instance are skipped for that instance.
    """
    raw_instances = payload.get("instances")
    if not isinstance(raw_instances, list):
        raise ValueError("evaluation payload has no top-level 'instances' list")
    records: list[dict[str, Any]] = []
    for entry in raw_instances:
        if not isinstance(entry, Mapping):
            raise ValueError("instance entry is not an object")
        instance_id = str(entry.get("instance_id") or "")
        arms_block = entry.get("arms")
        if not isinstance(arms_block, Mapping):
            raise ValueError(f"instance {instance_id!r} has no 'arms' block")
        record: dict[str, Any] = {"instance_id": instance_id, "arms": {}}
        for arm in ARMS:
            # Historical payloads keyed retrieval/full arms as A5/A7; normalize.
            row = arms_block.get(arm)
            if not isinstance(row, Mapping):
                row = arms_block.get(_CANONICAL_TO_LEGACY.get(arm, arm))
            if not isinstance(row, Mapping):
                continue
            grade = row.get("grade")
            resolved = 1 if isinstance(grade, Mapping) and bool(grade.get("resolved")) else 0
            arm_values: dict[str, Any] = {
                "resolved": resolved,
                # Infrastructure failures (Docker / setup errors) are flagged so
                # every downstream statistic can exclude them rather than count
                # them as unresolved.
                "infra": _is_infra_unavailable(row),
            }
            for key in ("f2p_pass_rate", *CONTINUOUS_METRICS):
                arm_values[key] = _arm_value(row, key)
            for key in CORE_TEL_KEYS + ADDITIVE_TEL_KEYS:
                arm_values[key] = _tel_counter(row, key)
            arm_values[BASH_EDIT_KEY] = _bash_edit_count(row)
            record["arms"][arm] = arm_values
        if record["arms"]:
            records.append(record)
    if not records:
        raise ValueError("evaluation payload contains no usable instances")
    return records


# ---------------------------------------------------------------------------
# Per-arm summary (counts, rates, Wilson CIs, descriptive statistics)
# ---------------------------------------------------------------------------


def wilson_ci(successes: int, n: int, z: float = _WILSON_Z) -> tuple[float, float] | None:
    """Two-sided Wilson score interval ``[lo, hi]`` (``None`` when ``n == 0``)."""
    if n <= 0:
        return None
    if successes < 0 or successes > n:
        raise ValueError("successes out of range for n")
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def _describe(values: list[float]) -> dict[str, float | None]:
    """Mean/std(ddof=1)/median/IQR of a numeric series (``None`` when empty)."""
    if not values:
        return {"mean": None, "std": None, "median": None, "iqr": None}
    arr = np.asarray(values, dtype=float)
    q1, q3 = (float(np.quantile(arr, q)) for q in (0.25, 0.75))
    std = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
    return {"mean": float(arr.mean()), "std": std, "median": float(np.median(arr)), "iqr": q3 - q1}


def summarize_arms(
    records: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[tuple[str, str], dict[str, Any]]]:
    """Per-arm descriptive statistics plus the pairwise matched-value tables.

    Returns the arm summary table and, for every :data:`PAIR_CONTRASTS`
    contrast, the instances where both arms ran with their per-arm value
    dicts (the input to the matched-pair tests).
    """
    summary: dict[str, Any] = {}
    for arm in ARMS:
        present = [rec for rec in records if arm in rec["arms"]]
        # An arm present but infrastructure-``unavailable`` (Docker / setup
        # failure) never actually ran, so it must not enter the resolution
        # denominator or the resolved count — only arms that genuinely ran do.
        running = [rec for rec in present if not rec["arms"][arm].get("infra")]
        n_infra = len(present) - len(running)
        n = len(running)
        resolved_count = sum(int(rec["arms"][arm]["resolved"]) for rec in running)
        series: dict[str, list[float]] = {key: [] for key in ("resolved", *CONTINUOUS_METRICS)}
        tel_totals: dict[str, int] = {key: 0 for key in ALL_TEL_KEYS}
        for rec in running:
            values = rec["arms"][arm]
            for key in ("resolved", *CONTINUOUS_METRICS):
                if values[key] is not None:
                    series[key].append(float(values[key]))
            for key in ALL_TEL_KEYS:
                tel_totals[key] += int(values[key])
        arm_entry: dict[str, Any] = {
            "n": n,
            "infra_unavailable": n_infra,
            "resolved_count": resolved_count,
            "resolve_rate": (resolved_count / n) if n else None,
            "resolve_rate_ci95": wilson_ci(resolved_count, n),
        }
        for key in CONTINUOUS_METRICS:
            block = _describe(series[key])
            arm_entry[f"{key}_mean"] = block["mean"]
            arm_entry[f"{key}_std"] = block["std"]
            arm_entry[f"{key}_median"] = block["median"]
            arm_entry[f"{key}_iqr"] = block["iqr"]
        arm_entry["telemetry"] = tel_totals
        summary[arm] = arm_entry

    matched: dict[tuple[str, str], dict[str, Any]] = {
        (a, b): {"arms": (a, b), "n_pairs": 0, "values": {}} for a, b in PAIR_CONTRASTS
    }
    for rec in records:
        for a, b in PAIR_CONTRASTS:
            if a in rec["arms"] and b in rec["arms"]:
                block = matched[(a, b)]
                block["n_pairs"] += 1
                block["values"][rec["instance_id"]] = {a: rec["arms"][a], b: rec["arms"][b]}
    return summary, matched


# ---------------------------------------------------------------------------
# Montgomery 2x2 factorial effects + instance-cluster bootstrap
# ---------------------------------------------------------------------------


def _complete_cases(records: list[dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    """Instances where **every** analyzed arm has a usable value for ``metric``.

    Restricting the factorial contrasts to the *joint* complete-case
    intersection across all arms (and dropping infrastructure-``unavailable``
    arms) ensures a metric missing on one arm of an instance cannot bias the
    factorial contrast: every contrast is then computed over the same set of
    instances.
    """
    key = "resolved" if metric == "resolve_rate" else metric
    out: list[dict[str, Any]] = []
    for rec in records:
        if all(
            arm in rec["arms"]
            and not rec["arms"][arm].get("infra")
            and rec["arms"][arm][key] is not None
            for arm in ARMS
        ):
            out.append(rec)
    return out


def _metric_by_arm(records: list[dict[str, Any]], metric: str) -> dict[str, float] | None:
    """Per-arm mean of a metric over the joint complete-case intersection.

    Only instances where *every* analyzed arm reported the metric (and no arm
    was infrastructure-``unavailable``) contribute, so missingness cannot bias
    the factorial contrasts (``None`` when the intersection is empty).
    ``resolve_rate`` is derived from the per-instance ``resolved`` (0/1) flag;
    all other metrics are read directly from the arm record.
    """
    key = "resolved" if metric == "resolve_rate" else metric
    complete = _complete_cases(records, metric)
    out: dict[str, float] = {}
    for arm in ARMS:
        values = [float(rec["arms"][arm][key]) for rec in complete]
        if values:
            out[arm] = sum(values) / len(values)
    return out or None


def factorial_effects(metric_by_arm: dict[str, float]) -> dict[str, float | None]:
    """Montgomery ``2^2`` effects from cell means ``y_{C,E}`` (Montgomery, 10th ed., Ch. 6).

    ``C`` = retrieval context (A1->A2 / A3->A4); ``E`` = structured editor
    (A1->A3 / A2->A4). ``delta_CE = 0.5 * did_CE`` is the signed interaction
    contrast; ``joint_vs_A1`` is the full (C+E) cell contrast.
    """
    y00 = metric_by_arm.get("A1_react")
    y10 = metric_by_arm.get("A2_context")
    y01 = metric_by_arm.get("A3_edit")
    y11 = metric_by_arm.get("A4_full")
    if y00 is None and y10 is None and y01 is None and y11 is None:
        return {
            "delta_C": None,
            "delta_E": None,
            "delta_CE": None,
            "did_CE": None,
            "simple_C_at_E0": None,
            "simple_C_at_E1": None,
            "simple_E_at_C0": None,
            "simple_E_at_C1": None,
            "joint_vs_A1": None,
        }
    simple_c_e0 = y10 - y00 if (y00 is not None and y10 is not None) else None
    simple_c_e1 = y11 - y01 if (y01 is not None and y11 is not None) else None
    simple_e_c0 = y01 - y00 if (y00 is not None and y01 is not None) else None
    simple_e_c1 = y11 - y10 if (y10 is not None and y11 is not None) else None
    c_pairs = [v for v in (simple_c_e0, simple_c_e1) if v is not None]
    e_pairs = [v for v in (simple_e_c0, simple_e_c1) if v is not None]
    delta_c = sum(c_pairs) / len(c_pairs) if c_pairs else None
    delta_e = sum(e_pairs) / len(e_pairs) if e_pairs else None
    did_ce = (
        simple_c_e1 - simple_c_e0 if (simple_c_e0 is not None and simple_c_e1 is not None) else None
    )
    delta_ce = 0.5 * did_ce if did_ce is not None else None
    joint = y11 - y00 if (y00 is not None and y11 is not None) else None
    return {
        "delta_C": delta_c,
        "delta_E": delta_e,
        "delta_CE": delta_ce,
        "did_CE": did_ce,
        "simple_C_at_E0": simple_c_e0,
        "simple_C_at_E1": simple_c_e1,
        "simple_E_at_C0": simple_e_c0,
        "simple_E_at_C1": simple_e_c1,
        "joint_vs_A1": joint,
    }


def _effect_on_sample(sample: list[dict[str, Any]], metric: str) -> dict[str, float | None]:
    metric_by_arm = _metric_by_arm(sample, metric)
    if metric_by_arm is None:
        return {
            "delta_C": None,
            "delta_E": None,
            "delta_CE": None,
            "did_CE": None,
            "simple_C_at_E0": None,
            "simple_C_at_E1": None,
            "simple_E_at_C0": None,
            "simple_E_at_C1": None,
            "joint_vs_A1": None,
        }
    return factorial_effects(metric_by_arm)


def bootstrap_factorial(
    records: list[dict[str, Any]],
    bootstrap_iters: int,
    seed: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Montgomery effects with instance-cluster bootstrap CIs.

    Instances (the clustering unit) are resampled uniformly with
    replacement; every statistic is recomputed on each resample.
    """
    if bootstrap_iters < 1:
        raise ValueError("bootstrap-iters must be >= 1")
    n = len(records)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, n, size=(bootstrap_iters, n))
    effect_keys = (
        "delta_C",
        "delta_E",
        "delta_CE",
        "did_CE",
        "simple_C_at_E0",
        "simple_C_at_E1",
        "simple_E_at_C0",
        "simple_E_at_C1",
        "joint_vs_A1",
    )
    out: dict[str, Any] = {}
    for metric in EFFECT_METRICS:
        observed = factorial_effects(_metric_by_arm(records, metric) or {})
        drawn: list[list[dict[str, Any]]] = [[records[int(i)] for i in row] for row in indices]
        boot: dict[str, list[float]] = {key: [] for key in effect_keys}
        for sample in drawn:
            effects = _effect_on_sample(sample, metric)
            for key in effect_keys:
                value = effects[key]
                if value is not None:
                    boot[key].append(float(value))
        metric_out: dict[str, Any] = {"effect": observed, "bootstrap": {}}
        for key in effect_keys:
            samples = boot[key]
            point = observed[key]
            if not samples:
                metric_out["bootstrap"][key] = {"value": point, "ci95": None, "n_boot": 0}
                continue
            arr = np.asarray(samples, dtype=float)
            lo_q, hi_q = alpha / 2.0, 1.0 - alpha / 2.0
            lo, hi = (float(np.quantile(arr, q)) for q in (lo_q, hi_q))
            metric_out["bootstrap"][key] = {"value": point, "ci95": [lo, hi], "n_boot": len(arr)}
        metric_out["bootstrap"]["meta"] = {"iters": bootstrap_iters, "seed": seed, "n_instances": n}
        out[metric] = metric_out
    return out


# ---------------------------------------------------------------------------
# Binary matched-pair tests: exact McNemar + Cochran's Q
# ---------------------------------------------------------------------------


def mcnemar_exact(pairs: list[tuple[int, int]]) -> dict[str, Any]:
    """Exact two-sided McNemar's test on matched binary outcomes.

    ``pairs`` are ``(a, b)`` outcome pairs per subject; ``m = b + c`` is the
    discordant count. The test is exact binomial:
    ``p = min(1, 2 * sum_{j <= min(b,c)} C(m, j) / 2^m)`` — the two-sided
    binomial tail, which equals ``scipy.stats.binomtest(min(b,c), m, 0.5,
    alternative='two-sided')``. ``m = 0`` returns ``p = 1.0``. The
    discordant odds ratio is ``b / c`` (``inf`` when ``c = 0 < b``).
    """
    n_11 = sum(1 for a, b in pairs if a == 1 and b == 1)
    n_10 = sum(1 for a, b in pairs if a == 1 and b == 0)
    n_01 = sum(1 for a, b in pairs if a == 0 and b == 1)
    n_00 = sum(1 for a, b in pairs if a == 0 and b == 0)
    m = n_10 + n_01
    if m == 0:
        p_value = 1.0
    else:
        lower = min(n_10, n_01)
        tail = sum(math.comb(m, j) for j in range(lower + 1)) / (2.0**m)
        p_value = min(1.0, 2.0 * tail)
    if n_10 and n_01:
        discordant_or = n_10 / n_01
    elif n_10 or n_01:
        discordant_or = float("inf")
    else:
        discordant_or = 1.0
    return {
        "n_pairs": len(pairs),
        "n_11": n_11,
        "n_10": n_10,
        "n_01": n_01,
        "n_00": n_00,
        "discordant_or": discordant_or,
        "p_value": p_value,
    }


def cochran_q(pairs_by_subject: list[tuple[int, ...]]) -> dict[str, Any]:
    """Cochran's Q test for matched k binary treatments (Cochran, 1952).

    ``Q = k(k-1) * sum_j (X_j - N/k)^2 / sum_i X_i (k - X_i)`` with
    df = k - 1 and chi-square reference. Degenerate cases (denominator 0,
    e.g. all subjects fully concordant) return ``Q = 0.0, p = 1.0``.
    """
    if not pairs_by_subject:
        return {"n_subjects": 0, "k": 0, "Q_stat": 0.0, "df": 0, "p_value": 1.0}
    k = len(pairs_by_subject[0])
    if any(len(row) != k for row in pairs_by_subject):
        raise ValueError("rows must have uniform length")
    n = len(pairs_by_subject)
    col_totals = [sum(row[j] for row in pairs_by_subject) for j in range(k)]
    denom = sum(x * (k - x) for x in (sum(row) for row in pairs_by_subject))
    if denom == 0:
        return {"n_subjects": n, "k": k, "Q_stat": 0.0, "df": k - 1, "p_value": 1.0}
    grand_total = sum(sum(row) for row in pairs_by_subject)
    q_stat = k * (k - 1) * sum((x - grand_total / k) ** 2 for x in col_totals) / denom
    p_value = float(stats.chi2.sf(q_stat, k - 1))
    return {"n_subjects": n, "k": k, "Q_stat": float(q_stat), "df": k - 1, "p_value": p_value}


def benjamini_hochberg(p_values: list[float], q: float = _BH_Q) -> list[float]:
    """Benjamini-Hochberg step-up adjusted p-values (Benjamini & Hochberg, 1995).

    For m ordered p-values ``p_(i)`` (ascending):
    ``p_adj_(i) = min_{j >= i} p_(j) * m / j`` — the monotone suffix
    cumulative minimum (each rank ``j`` gets ``p_(j) * m / j``), capped at 1.
    """
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: p_values[i])
    raw: list[float] = []
    for rank, i in enumerate(order):
        raw.append(min(1.0, p_values[i] * m / (rank + 1)))
    for rank in range(len(raw) - 2, -1, -1):
        raw[rank] = min(raw[rank], raw[rank + 1])
    adj: list[float] = [1.0] * m
    for rank, i in enumerate(order):
        adj[i] = raw[rank]
    return adj


def mcnemar_table(matched: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    """Exact McNemar for all six pairwise contrasts, BH-adjusted across them.

    A pair is dropped whenever either arm is an infrastructure-``unavailable``
    outcome; the count of such dropped pairs is reported per contrast
    (``n_infra_excluded``) so the exclusion is transparent and never tallied
    as an unresolved (0/0) pair.
    """
    table: dict[str, Any] = {}
    for arm_a, arm_b in PAIR_CONTRASTS:
        values = matched.get((arm_a, arm_b), {"values": {}})["values"]
        pairs: list[tuple[int, int]] = []
        infra_excluded = 0
        for instance_id in values:
            va = values[instance_id][arm_a]
            vb = values[instance_id][arm_b]
            if va.get("infra") or vb.get("infra"):
                infra_excluded += 1
                continue
            pairs.append((int(va["resolved"]), int(vb["resolved"])))
        row = mcnemar_exact(pairs)
        row["n_infra_excluded"] = infra_excluded
        table[f"{arm_a}_vs_{arm_b}"] = row
    adj = benjamini_hochberg([table[key]["p_value"] for key in table])
    for key, adjusted in zip(table, adj, strict=True):
        table[key]["p_fdr"] = adjusted
    return table


# ---------------------------------------------------------------------------
# Within-instance 2x2 repeated-measures ANOVA
# ---------------------------------------------------------------------------


def rm_anova_2x2(values_by_subject: list[tuple[float, ...]]) -> dict[str, Any]:
    """Within-subject 2x2 repeated-measures ANOVA (pure algebraic decomposition).

    ``values_by_subject[i] = (y_00, y_10, y_01, y_11)`` where index ``c + 2e``
    is cell (C=c, E=e) — the canonical A1/A2/A3/A4 order. C=1 level = indices
    {1, 3}, E=1 level = indices {2, 3}. Decomposes total SS into subject,
    the four cell means, factor C, factor E, and the C x E interaction
    (interaction cell means minus the additive C + E expectation); residual
    = total - subject - cells. F statistics use the residual mean square
    (df_residual = 3(n-1)); SS_res = 0 yields ``F = inf`` for a positive
    numerator and ``F = 0`` for a zero one. p-values are exact
    ``scipy.stats.f.sf``; ``eta_p2 = SS_factor / SS_total``.
    """
    n = len(values_by_subject)
    if n < 2:
        raise ValueError("RM-ANOVA requires at least 2 subjects")
    if any(len(row) != 4 for row in values_by_subject):
        raise ValueError("each subject row must have 4 values (y_00, y_10, y_01, y_11)")
    y = [list(row) for row in values_by_subject]
    grand = sum(v for row in y for v in row) / (4.0 * n)

    def ss(values: list[float]) -> float:
        return sum((v - grand) ** 2 for v in values)

    ss_total = ss([v for row in y for v in row])
    cell_sum = [sum(row[c] for row in y) for c in range(4)]
    cell_mean = [c / n for c in cell_sum]
    ss_cells = n * sum((m - grand) ** 2 for m in cell_mean)
    sub_sum = [sum(row) for row in y]
    sub_mean = [s / 4.0 for s in sub_sum]
    ss_subject = 4.0 * sum((m - grand) ** 2 for m in sub_mean)

    # Index mapping: idx 0=(C0,E0), 1=(C1,E0), 2=(C0,E1), 3=(C1,E1).
    c_mean = [
        (sum(y[i][0] for i in range(n)) + sum(y[i][2] for i in range(n))) / (2.0 * n),
        (sum(y[i][1] for i in range(n)) + sum(y[i][3] for i in range(n))) / (2.0 * n),
    ]
    e_mean = [
        (sum(y[i][0] for i in range(n)) + sum(y[i][1] for i in range(n))) / (2.0 * n),
        (sum(y[i][2] for i in range(n)) + sum(y[i][3] for i in range(n))) / (2.0 * n),
    ]
    ce_mean = [[sum(y[i][c + 2 * e] for i in range(n)) / n for e in range(2)] for c in range(2)]
    ss_c = 2.0 * n * sum((m - grand) ** 2 for m in c_mean)
    ss_e = 2.0 * n * sum((m - grand) ** 2 for m in e_mean)
    ss_ce = n * sum(
        (ce_mean[c][e] - (c_mean[c] + e_mean[e] - grand)) ** 2 for c in range(2) for e in range(2)
    )
    ss_residual = ss_total - ss_subject - ss_cells
    df_residual = 3 * (n - 1)
    ms_residual = ss_residual / df_residual if df_residual > 0 else float("inf")

    def f_block(ss_factor: float, df_factor: int) -> dict[str, Any]:
        if ss_factor <= 0.0:
            f_stat = 0.0
            p_value = 1.0
        elif ss_residual <= 0.0:
            f_stat = float("inf")
            p_value = 0.0
        else:
            f_stat = (ss_factor / df_factor) / ms_residual
            p_value = float(stats.f.sf(f_stat, df_factor, df_residual))
        eta_sq = (ss_factor / ss_total) if ss_total > 0.0 else 0.0
        return {"F": f_stat, "df": df_factor, "p": p_value, "eta_p2": eta_sq}

    return {
        "n_subjects": n,
        "grand_mean": grand,
        "ss": {
            "total": ss_total,
            "subject": ss_subject,
            "cells": ss_cells,
            "C": ss_c,
            "E": ss_e,
            "CE": ss_ce,
            "residual": ss_residual,
        },
        "df_residual": df_residual,
        "C": f_block(ss_c, 1),
        "E": f_block(ss_e, 1),
        "CE": f_block(ss_ce, 1),
    }


# ---------------------------------------------------------------------------
# Continuous matched-pair tests: Wilcoxon, paired t, Cliff's delta
# ---------------------------------------------------------------------------


def cliffs_delta(a: list[float], b: list[float]) -> float:
    """Cliff's delta: ``P(a > b) - P(a < b)`` over the full cross-product.

    ``(n_ab - n_ba) / (n_a * n_b)`` where ``n_ab`` counts pairs ``a_i > b_j``
    and ``n_ba`` counts ``a_i < b_j`` across all ``n_a * n_b`` comparisons;
    ties contribute 0. The denominator is ``n_a * n_b`` (not ``n^2``) so the
    definition is correct even when the two samples differ in length, and for
    the equal-length matched samples this codebase passes it is the standard
    effect-size estimator (symmetric: reversing ``a`` and ``b`` negates it).
    Returns 0.0 when either sample is empty.
    """
    n_a = len(a)
    n_b = len(b)
    if n_a == 0 or n_b == 0:
        return 0.0
    wins = 0
    losses = 0
    for x in a:
        for y in b:
            diff = x - y
            if diff > 0.0:
                wins += 1
            elif diff < 0.0:
                losses += 1
    return (wins - losses) / (n_a * n_b)


def paired_t_test(a: list[float], b: list[float]) -> dict[str, float]:
    """Paired t-test via the classical t statistic (df = n - 1).

    Zero-variance difference => ``t = 0.0, p = 1.0`` (the null holds
    trivially); the p-value is the exact two-sided ``scipy.stats.f.sf``.
    """
    n = len(a)
    if n < 2:
        return {"t_stat": 0.0, "df": max(0, n - 1), "p_value": 1.0, "d_z": 0.0}
    diffs = [a[i] - b[i] for i in range(n)]
    mean_d = sum(diffs) / n
    var_d = sum((d - mean_d) ** 2 for d in diffs) / (n - 1)
    if var_d <= 0.0:
        return {"t_stat": 0.0, "df": n - 1, "p_value": 1.0, "d_z": 0.0}
    t_stat = mean_d / (math.sqrt(var_d) / math.sqrt(n))
    p_value = float(stats.f.sf(t_stat * t_stat, 1, n - 1))
    d_z = mean_d / math.sqrt(var_d)
    return {"t_stat": t_stat, "df": n - 1, "p_value": p_value, "d_z": d_z}


def wilcoxon_signed_rank(a: list[float], b: list[float]) -> dict[str, float]:
    """Two-sided Wilcoxon signed-rank test (scipy, continuity-corrected).

    When every paired difference is zero the statistic has zero variance and
    scipy's normal approximation returns ``nan`` with a ``RuntimeWarning``;
    the null holds trivially there, so ``p = 1.0`` is returned directly.
    Zero-difference pairs are dropped by scipy (``zero_method='wilcox'``) as
    in the documented default.
    """
    if not a:
        return {"statistic": 0.0, "p_value": 1.0}
    diffs = [a[i] - b[i] for i in range(len(a))]
    if all(d == 0.0 for d in diffs):
        return {"statistic": 0.0, "p_value": 1.0}
    result = stats.wilcoxon(a, b)
    p_value = float(result.pvalue)
    if math.isnan(p_value):
        p_value = 1.0
    return {"statistic": float(result.statistic), "p_value": p_value}


def run_continuous_matched_tests(
    matched: dict[tuple[str, str], dict[str, Any]],
    metrics: tuple[str, ...] = MATCHED_METRICS,
) -> dict[str, Any]:
    """Wilcoxon + paired t for each pairwise contrast, BH-FDR across contrasts."""
    out: dict[str, Any] = {}
    for metric in metrics:
        contrast: dict[str, Any] = {}
        p_values: list[float] = []
        for arm_a, arm_b in PAIR_CONTRASTS:
            values = matched.get((arm_a, arm_b), {"values": {}})["values"]
            # Only pairs where BOTH arms reported the metric are usable; a
            # missing metric (None) on either arm is dropped so a partial /
            # dual-tool-v2 payload degrades to fewer pairs instead of crashing.
            # A pair is also dropped when either arm is an infrastructure-
            # ``unavailable`` outcome (it never ran, so its metric is not a
            # real measurement and must not enter the paired contrast).
            pairs = [
                iid
                for iid in values
                if not values[iid][arm_a].get("infra")
                and not values[iid][arm_b].get("infra")
                and values[iid][arm_a][metric] is not None
                and values[iid][arm_b][metric] is not None
            ]
            a = [float(values[iid][arm_a][metric]) for iid in pairs]
            b = [float(values[iid][arm_b][metric]) for iid in pairs]
            if not a:
                continue
            entry: dict[str, Any] = {
                "n_pairs": len(a),
                "wilcoxon": wilcoxon_signed_rank(a, b),
                "paired_t": paired_t_test(a, b),
                "cliffs_delta": cliffs_delta(a, b),
                "wilcoxon_p_fdr": None,
                "paired_t_p_fdr": None,
            }
            contrast[f"{arm_a}_vs_{arm_b}"] = entry
            p_values.append(entry["wilcoxon"]["p_value"])
            p_values.append(entry["paired_t"]["p_value"])
        adj = benjamini_hochberg(p_values)
        idx = 0
        for key in contrast:
            contrast[key]["wilcoxon_p_fdr"] = adj[idx]
            contrast[key]["paired_t_p_fdr"] = adj[idx + 1]
            idx += 2
        out[metric] = {"contrasts": contrast, "fdr": {"q": _BH_Q, "n_p_values": len(p_values)}}
    return out


# ---------------------------------------------------------------------------
# Report composition
# ---------------------------------------------------------------------------


def compute_statistics_report(
    payload: Mapping[str, Any],
    bootstrap_iters: int = _DEFAULT_BOOTSTRAP_ITERS,
    seed: int = _DEFAULT_SEED,
) -> dict[str, Any]:
    """Compute the full structured statistics report for a factorial payload."""
    records = extract_per_instance(payload)
    arm_summary, matched = summarize_arms(records)
    bootstrap = bootstrap_factorial(records, bootstrap_iters, seed)

    # Transparent infrastructure-failure accounting: counts are reported but
    # those outcomes are excluded from every hypothesis test below.
    infra_by_arm = {
        arm: sum(1 for rec in records if arm in rec["arms"] and rec["arms"][arm].get("infra"))
        for arm in ARMS
    }
    infra_total = sum(infra_by_arm.values())

    # Cochran's Q over the instances where all four arms ran and none was an
    # infrastructure-``unavailable`` outcome (an infra arm never ran, so it is
    # excluded, not tallied as an unresolved arm).
    q_pairs: list[tuple[int, ...]] = []
    q_infra_excluded = 0
    for rec in records:
        if all(arm in rec["arms"] for arm in ARMS):
            if any(rec["arms"][arm].get("infra") for arm in ARMS):
                q_infra_excluded += 1
                continue
            q_pairs.append(tuple(int(rec["arms"][arm]["resolved"]) for arm in ARMS))

    anova_metrics: dict[str, Any] = {}
    for metric in MATCHED_METRICS:
        # A subject contributes to the ANOVA only if all four arms reported the
        # metric and none was infrastructure-``unavailable`` (a missing or
        # infra outcome degrades the design rather than crashing).
        rows: list[tuple[float, ...]] = []
        for rec in records:
            if all(arm in rec["arms"] and not rec["arms"][arm].get("infra") for arm in ARMS):
                cell = [rec["arms"][arm][metric] for arm in ARMS]
                if all(v is not None for v in cell):
                    rows.append(tuple(float(v) for v in cell))
        if len(rows) >= 2:
            anova_metrics[metric] = rm_anova_2x2(rows)
        else:
            anova_metrics[metric] = {
                "n_subjects": len(rows),
                "grand_mean": None,
                "ss": None,
                "df_residual": None,
                "C": None,
                "E": None,
                "CE": None,
            }

    return {
        "schema_version": 1,
        "bridge_contract": payload.get("bridge_contract") or LIT_4ARM_CONTRACT_VERSION,
        "model": payload.get("model"),
        "arms": list(ARMS),
        "arm_factors": {arm: dict(ARM_FACTORS[arm]) for arm in ARMS},
        "n_instances": len(records),
        "instances": [rec["instance_id"] for rec in records],
        "infra_unavailable": {
            "total": infra_total,
            "by_arm": infra_by_arm,
            "cochran_q_pairs_excluded": q_infra_excluded,
        },
        "arm_summary": arm_summary,
        "factorial_effects": bootstrap,
        "binary_matched_tests": {
            "mcnemar": mcnemar_table(matched),
            "cochran_q": cochran_q(q_pairs),
        },
        "anova_2x2": anova_metrics,
        "continuous_matched_tests": run_continuous_matched_tests(matched),
    }


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any) -> str:
    """Format a scalar for markdown tables (``—`` for missing, compact floats)."""
    if value is None:
        return "—"
    if isinstance(value, float):
        if math.isnan(value):
            return "—"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        if value == int(value) and abs(value) < 1e6:
            return f"{value:.0f}"
        return f"{value:,.4g}"
    if isinstance(value, (list, tuple)):
        return " / ".join(_fmt(v) for v in value)
    return str(value)


def format_markdown_report(report: Mapping[str, Any]) -> str:
    """Render the structured statistics report as publication-grade markdown."""
    lines: list[str] = []
    model = report.get("model") or "unknown model"
    arms = list(report.get("arms") or [])
    lines.append(f"# Factorial Evaluation Statistics — {model}")
    lines.append("")
    lines.append(
        f"Bridge contract `{report.get('bridge_contract')}` over "
        f"{report.get('n_instances')} instances; arms {', '.join(arms)}."
    )
    lines.append("")
    infra = report.get("infra_unavailable") or {}
    by_arm = infra.get("by_arm") or {}
    per_arm = ", ".join(f"{arm} = {by_arm.get(arm, 0)}" for arm in arms)
    lines.append("## Infrastructure Failures (excluded from all tests)")
    lines.append("")
    lines.append(
        f"{infra.get('total', 0)} arm-outcome(s) were infrastructure-`unavailable` "
        f"(Docker / setup failure); they are excluded from every test below and are "
        f"never tallied as unresolved. Per arm: {per_arm}. Cochran's-Q subjects with "
        f"an infra arm excluded: {infra.get('cochran_q_pairs_excluded', 0)}."
    )
    lines.append("")

    lines.append("## 1. Arm Summary")
    lines.append("")
    lines.append(
        "| Arm | n | infra | resolved | resolve rate | Wilson 95% CI | f2p mean | total tok (mean) "
        "| completion (mean) | reasoning (mean) | turns (mean) | wall_s (mean) |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in arms:
        s = report["arm_summary"].get(arm) or {}
        lines.append(
            f"| {arm} | {s.get('n')} | {s.get('infra_unavailable', 0)} | {s.get('resolved_count')} "
            f"| {_fmt(s.get('resolve_rate'))} | {_fmt(s.get('resolve_rate_ci95'))} "
            f"| {_fmt(s.get('f2p_pass_rate_mean'))} "
            f"| {_fmt(s.get('total_tokens_mean'))} | {_fmt(s.get('completion_tokens_mean'))} "
            f"| {_fmt(s.get('reasoning_tokens_mean'))} | {_fmt(s.get('turns_mean'))} "
            f"| {_fmt(s.get('wall_s_mean'))} |"
        )
    lines.append("")

    lines.append("## 2. M3 Telemetry & Fairness Audit (per-arm totals)")
    lines.append("")
    tel_keys = list(ALL_TEL_KEYS)
    labels = [
        "edit",
        "view",
        "str_repl",
        "insert",
        "indent_rescue",
        "compile_rej",
        "struct_rej",
        "errors",
        "view_summ",
        "view_unit",
        "boundary_rej",
        "finish_len",
        "bash_edits",
    ]
    lines.append("| " + " | ".join(["Arm"] + labels) + " |")
    lines.append("|" + "---|" * (len(labels) + 1))
    for arm in arms:
        tel = (report["arm_summary"].get(arm) or {}).get("telemetry") or {}
        cells = [arm] + [str(tel.get(key, 0)) for key in tel_keys]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    lines.append("## 3. Montgomery 2×2 Factorial Effects (instance-cluster bootstrap)")
    lines.append("")
    effects = report.get("factorial_effects") or {}
    lines.append(
        "| Metric | ΔC | CI(ΔC) | ΔE | CI(ΔE) | ΔC×E | CI(ΔC×E) | joint vs A1 | CI(joint) |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for metric in EFFECT_METRICS:
        block = effects.get(metric) or {}
        effect = block.get("effect") or {}
        boot = block.get("bootstrap") or {}
        ci_c = boot.get("delta_C", {}).get("ci95")
        ci_e = boot.get("delta_E", {}).get("ci95")
        ci_ce = boot.get("delta_CE", {}).get("ci95")
        ci_joint = boot.get("joint_vs_A1", {}).get("ci95")
        lines.append(
            f"| {metric} | {_fmt(effect.get('delta_C'))} | {_fmt(ci_c)} "
            f"| {_fmt(effect.get('delta_E'))} | {_fmt(ci_e)} "
            f"| {_fmt(effect.get('delta_CE'))} | {_fmt(ci_ce)} "
            f"| {_fmt(effect.get('joint_vs_A1'))} | {_fmt(ci_joint)} |"
        )
    lines.append("")

    lines.append("## 4. Matched Binary Tests (resolved)")
    lines.append("")
    binary = report.get("binary_matched_tests") or {}
    lines.append("### 4.1 McNemar (exact binomial, BH-FDR q = 0.05)")
    lines.append("")
    lines.append("| Contrast | n | n₁₁ | n₁₀ | n₀₁ | n₀₀ | discordant OR | p | p (BH) |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for key, row in (binary.get("mcnemar") or {}).items():
        lines.append(
            f"| {key} | {row.get('n_pairs')} | {row.get('n_11')} | {row.get('n_10')} "
            f"| {row.get('n_01')} | {row.get('n_00')} | {_fmt(row.get('discordant_or'))} "
            f"| {_fmt(row.get('p_value'))} | {_fmt(row.get('p_fdr'))} |"
        )
    q = binary.get("cochran_q") or {}
    lines.append("")
    lines.append(f"### 4.2 Cochran's Q (all four arms, {q.get('n_subjects', 0)} matched subjects)")
    lines.append("")
    lines.append(
        "Q = **{q}** (df = {df}), p = **{p}**.".format(
            q=_fmt(q.get("Q_stat")), df=q.get("df"), p=_fmt(q.get("p_value"))
        )
    )
    lines.append("")

    lines.append("## 5. Within-Instance 2×2 Repeated-Measures ANOVA")
    lines.append("")
    lines.append(
        "| Metric | F(C) | p(C) | η²(C) | F(E) | p(E) | η²(E) | F(C×E) | p(C×E) | η²(C×E) |"
    )  # noqa: E501
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for metric, block in (report.get("anova_2x2") or {}).items():
        cells: list[str] = []
        for factor in ("C", "E", "CE"):
            f_block = block.get(factor)
            if f_block is None:
                cells.extend(["—", "—", "—"])
            else:
                cells.extend(
                    [_fmt(f_block.get("F")), _fmt(f_block.get("p")), _fmt(f_block.get("eta_p2"))]
                )
        lines.append(f"| {metric} | " + " | ".join(cells) + " |")
    lines.append("")

    lines.append("## 6. Paired Contrasts (Wilcoxon signed-rank / paired t, BH-FDR q = 0.05)")
    lines.append("")
    for metric, block in (report.get("continuous_matched_tests") or {}).items():
        lines.append(f"### {metric}")
        lines.append("")
        lines.append("| Contrast | n | W p | W p (BH) | t | t p | t p (BH) | Cliff's Δ | d_z |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for key, row in (block.get("contrasts") or {}).items():
            w = row.get("wilcoxon") or {}
            t = row.get("paired_t") or {}
            lines.append(
                f"| {key} | {row.get('n_pairs')} | {_fmt(w.get('p_value'))} "
                f"| {_fmt(row.get('wilcoxon_p_fdr'))} | {_fmt(t.get('t_stat'))} "
                f"| {_fmt(t.get('p_value'))} | {_fmt(row.get('paired_t_p_fdr'))} "
                f"| {_fmt(row.get('cliffs_delta'))} | {_fmt(t.get('d_z'))} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _atomic_write(path: Path, text: str) -> None:
    """Write text atomically via a sibling temp file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: analyze a factorial JSON, emit stats JSON and markdown."""
    parser = argparse.ArgumentParser(
        prog="benchmarks.eval.stats",
        description="Statistical analysis and audit for matched 2x2 factorial evaluations.",
    )
    parser.add_argument("input_json", help="path to the factorial evaluation JSON")
    parser.add_argument("--out", default=None, help="write the structured stats JSON here")
    parser.add_argument("--md", default=None, help="write the markdown report here")
    parser.add_argument(
        "--bootstrap-iters",
        type=int,
        default=_DEFAULT_BOOTSTRAP_ITERS,
        help="instance-cluster bootstrap resamples (default 10000)",
    )
    parser.add_argument(
        "--seed", type=int, default=_DEFAULT_SEED, help="bootstrap RNG seed (default 42)"
    )
    args = parser.parse_args(argv)

    payload = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("input JSON must be an object with an 'instances' list")
    report = compute_statistics_report(
        payload, bootstrap_iters=args.bootstrap_iters, seed=args.seed
    )

    if args.out:
        _atomic_write(Path(args.out), json.dumps(report, indent=2) + "\n")
        print(f"wrote {args.out}")
    if args.md:
        _atomic_write(Path(args.md), format_markdown_report(report))
        print(f"wrote {args.md}")
    if not args.out and not args.md:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
