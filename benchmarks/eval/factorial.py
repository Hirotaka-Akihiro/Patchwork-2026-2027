"""Factorial arms, factors, Montgomery effect calculations and arm summarization."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

FACTORIAL_ARMS: tuple[str, ...] = (
    "A1_react",
    "A5_context",
    "A3_edit",
    "A7_patchwork",
)

ALL_EVAL_ARMS: tuple[str, ...] = (
    "A1_react",
    "A5_context",
    "A3_edit",
    "A7_patchwork",
    "A3_invisible",
    "A7_invisible",
)

ARM_FACTORS: dict[str, dict[str, int]] = {
    "A1_react": {"R": 0, "E": 0, "V": 0},
    "A5_context": {"R": 1, "E": 0, "V": 0},
    "A3_edit": {"R": 0, "E": 1, "V": 0},
    "A7_patchwork": {"R": 1, "E": 1, "V": 0},
}

EXTENDED_ARM_FACTORS: dict[str, dict[str, Any]] = {
    **ARM_FACTORS,
    "A3_invisible": {"R": 0, "E": 1, "V": 0, "mode": "invisible"},
    "A7_invisible": {"R": 1, "E": 1, "V": 0, "mode": "invisible"},
}


def resolve_arms_arg(spec: str) -> tuple[str, ...]:
    """Parse and validate CLI arm selection string."""
    cleaned = spec.strip()
    if cleaned == "all":
        return FACTORIAL_ARMS
    if cleaned in ("all6", "compare_all"):
        return ALL_EVAL_ARMS
    if cleaned in ("m3_compare", "m3-compare"):
        return ("A3_edit", "A3_invisible")
    if cleaned == "both":
        return ("A1_react", "A7_patchwork")
    if cleaned in ("both_invisible", "both-invisible"):
        return ("A1_react", "A7_invisible")
    parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError("arm selection cannot be empty")
    invalid = [part for part in parts if part not in EXTENDED_ARM_FACTORS]
    if invalid:
        valid_arms_str = ", ".join(EXTENDED_ARM_FACTORS.keys())
        raise ValueError(f"unknown arm(s) {invalid!r}; valid arms: {valid_arms_str}, 'all', 'both'")
    return tuple(dict.fromkeys(parts))


def summarize_by_arm(
    results: Sequence[Mapping[str, Any]],
    arms: Sequence[str],
) -> dict[str, dict[str, Any]]:
    """Aggregate per-arm resolve rate, token usage, wall time, and turn counts."""
    summary_by_arm: dict[str, dict[str, Any]] = {}
    for arm_name in arms:
        arm_rows = [r["arms"][arm_name] for r in results if arm_name in r["arms"]]
        n = len(arm_rows)
        n_resolved = sum(1 for row in arm_rows if row["grade"]["resolved"])
        total_tokens = sum(int(row["total_tokens"]) for row in arm_rows)
        summary_by_arm[arm_name] = {
            "n_instances": n,
            "resolved_count": n_resolved,
            "resolve_rate": round(n_resolved / n, 4) if n else 0.0,
            "total_prompt_tokens": sum(int(row["prompt_tokens"]) for row in arm_rows),
            "total_completion_tokens": sum(int(row["completion_tokens"]) for row in arm_rows),
            "total_tokens": total_tokens,
            "mean_tokens": round(total_tokens / n, 3) if n else 0.0,
            "mean_wall_s": (
                round(sum(float(row["wall_s"]) for row in arm_rows) / n, 3) if n else 0.0
            ),
            "mean_turns": round(sum(int(row["turns"]) for row in arm_rows) / n, 3) if n else 0.0,
        }
    return summary_by_arm


def compute_factorial_effects(
    summary_by_arm: Mapping[str, Mapping[str, Any]],
    *,
    edit_arm: str = "A3_edit",
    joint_arm: str = "A7_patchwork",
) -> dict[str, Any]:
    """Compute Montgomery 2x2 factorial main effects (``delta_R``, ``delta_E``) and ``delta_RE``.

    Follows Montgomery (*Design and Analysis of Experiments*, 10th ed., Ch. 6)
    for ``2^2`` factorials over cell means ``y_{R,E}``:

    * ``delta_R = 0.5 * ((y_{1,0} - y_{0,0}) + (y_{1,1} - y_{0,1}))``
    * ``delta_E = 0.5 * ((y_{0,1} - y_{0,0}) + (y_{1,1} - y_{1,0}))``
    * ``delta_RE = 0.5 * ((y_{1,1} - y_{0,1}) - (y_{1,0} - y_{0,0}))``
    * ``did_RE = (y_{1,1} - y_{0,1}) - (y_{1,0} - y_{0,0})``
    """
    quad = ("A1_react", "A5_context", edit_arm, joint_arm)
    active = {
        arm: summary_by_arm[arm]
        for arm in quad
        if arm in summary_by_arm and int(summary_by_arm[arm].get("n_instances", 0)) > 0
    }
    metrics_out: dict[str, dict[str, float | None]] = {}
    metric_keys = ("resolve_rate", "total_tokens", "mean_tokens", "mean_turns", "mean_wall_s")
    for key in metric_keys:
        vals = {arm: float(row.get(key, 0.0)) for arm, row in active.items()}
        r_at_e0 = (
            round(vals["A5_context"] - vals["A1_react"], 6)
            if "A5_context" in vals and "A1_react" in vals
            else None
        )
        r_at_e1 = (
            round(vals[joint_arm] - vals[edit_arm], 6)
            if joint_arm in vals and edit_arm in vals
            else None
        )
        e_at_r0 = (
            round(vals[edit_arm] - vals["A1_react"], 6)
            if edit_arm in vals and "A1_react" in vals
            else None
        )
        e_at_r1 = (
            round(vals[joint_arm] - vals["A5_context"], 6)
            if joint_arm in vals and "A5_context" in vals
            else None
        )

        r_pairs = [d for d in (r_at_e0, r_at_e1) if d is not None]
        e_pairs = [d for d in (e_at_r0, e_at_r1) if d is not None]
        delta_r = round(sum(r_pairs) / len(r_pairs), 6) if r_pairs else None
        delta_e = round(sum(e_pairs) / len(e_pairs), 6) if e_pairs else None
        did_re = (
            round(r_at_e1 - r_at_e0, 6) if (r_at_e0 is not None and r_at_e1 is not None) else None
        )
        delta_re = round(0.5 * did_re, 6) if did_re is not None else None
        joint_vs_a1 = (
            round(vals[joint_arm] - vals["A1_react"], 6)
            if joint_arm in vals and "A1_react" in vals
            else None
        )

        metrics_out[key] = {
            "delta_R": delta_r,
            "delta_E": delta_e,
            "delta_RE": delta_re,
            "did_RE": did_re,
            "simple_R_at_E0": r_at_e0,
            "simple_R_at_E1": r_at_e1,
            "simple_E_at_R0": e_at_r0,
            "simple_E_at_R1": e_at_r1,
            "joint_vs_A1": joint_vs_a1,
            "joint_A7_minus_A1": joint_vs_a1,
        }

    return {
        "complete_2x2": len(active) == len(quad),
        "arms_present": [arm for arm in quad if arm in active],
        "metrics": metrics_out,
    }


def build_evaluation_report(
    *,
    model_name: str,
    vllm_base_url: str,
    e1_note: str,
    selected_arms: Sequence[str],
    total_wall_s: float,
    hiccup_log: Sequence[dict[str, Any]],
    results: list[dict[str, Any]],
    image_pulls: list[dict[str, Any]] | None = None,
    monitor_summary: dict[str, Any] | None = None,
    scrape_errors: int = 0,
    container_smoke: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compose the standard evaluation report with arm summaries and factorial effects."""
    import time

    summary = summarize_by_arm(results, selected_arms)
    edit_arm = (
        "A3_invisible"
        if ("A3_invisible" in selected_arms and "A3_edit" not in selected_arms)
        else "A3_edit"
    )
    joint_arm = (
        "A7_invisible"
        if ("A7_invisible" in selected_arms and "A7_patchwork" not in selected_arms)
        else "A7_patchwork"
    )
    effects = compute_factorial_effects(summary, edit_arm=edit_arm, joint_arm=joint_arm)
    report: dict[str, Any] = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": model_name,
        "vllm_base_url": vllm_base_url,
        "e1_note": e1_note,
        "arms": list(selected_arms),
        "arm_factors": {arm: dict(EXTENDED_ARM_FACTORS[arm]) for arm in selected_arms},
        "total_wall_s": round(total_wall_s, 3),
        "hiccup_log": list(hiccup_log),
        "summary_by_arm": summary,
        "factorial_effects": effects,
        "instances": results,
    }
    if image_pulls is not None:
        report["image_info"] = image_pulls
    if monitor_summary is not None:
        report["vllm_monitor"] = monitor_summary
        report["vllm_scrape_errors"] = scrape_errors
    if container_smoke is not None:
        report["container_deployment_smoke"] = container_smoke
    return report


def write_atomic_json(path: Any, payload: dict[str, Any]) -> None:
    """Write JSON report atomically via sibling temp file."""
    from pathlib import Path

    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = dest.with_suffix(".tmp")
    tmp_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp_out.replace(dest)


def load_valid_cached_arm(
    trajectory_dir: Any,
    instance_id: str,
    arm_name: str,
) -> dict[str, Any] | None:
    """Return cached per-arm eval payload if valid and from a real Docker grading run."""
    from pathlib import Path

    if trajectory_dir is None:
        return None
    eval_result_file = Path(trajectory_dir) / instance_id / f"{arm_name}.eval_result.json"
    if not eval_result_file.is_file():
        return None
    try:
        cached = json.loads(eval_result_file.read_text(encoding="utf-8"))
        if not isinstance(cached, dict):
            return None
        grade = cached.get("grade")
        if (
            cached.get("arm") == arm_name
            and cached.get("instance_id") == instance_id
            and cached.get("regime") == EXTENDED_ARM_FACTORS[arm_name]
            and isinstance(grade, dict)
            and "wall_s" in cached
            and (grade.get("sandbox_outcome") or {}).get("status") != "unavailable"
        ):
            return cached
    except Exception:
        return None
    return None
