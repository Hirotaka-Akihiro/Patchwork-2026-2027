"""Factorial arms, Montgomery effect calculations, and report/checkpoint helpers."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

_SWEBENCH_PRO_ID_RE = re.compile(
    r"^(?:instance_)?[^_]+__([A-Za-z0-9._-]+?)-([0-9a-f]{7,40})(?:-v[0-9a-f]+)?$"
)


def short_instance_slug(instance_id: str) -> str:
    """Return a short, Windows-safe directory slug for a benchmark instance ID."""
    match = _SWEBENCH_PRO_ID_RE.match(instance_id)
    if match:
        return f"{match.group(1)}-{match.group(2)[:8]}"
    if len(instance_id) <= 40:
        return instance_id
    digest = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:8]
    return f"{instance_id[:24]}-{digest}"


BRIDGE_CONTRACT_VERSION = "dual-tool-v2"
BRIDGE_CONTRACT_VERSION_V3 = "dual-tool-v3"

FACTORIAL_ARMS: tuple[str, ...] = (
    "A1_react",
    "A5_context",
    "A3_edit",
    "A7_patchwork",
)

VISIBLE_ARMS: tuple[str, ...] = (
    "A3v_visible_edit",
    "A7v_visible_patchwork",
)

ARM_FACTORS: dict[str, dict[str, Any]] = {
    "A1_react": {"R": 0, "E": 0, "editor_mode": "literal", "V": 0},
    "A5_context": {"R": 1, "E": 0, "editor_mode": "literal", "V": 0},
    "A3_edit": {"R": 0, "E": 1, "editor_mode": "structured", "V": 0},
    "A7_patchwork": {"R": 1, "E": 1, "editor_mode": "structured", "V": 0},
    "A3v_visible_edit": {"R": 0, "E": 2, "editor_mode": "visible", "V": 0},
    "A7v_visible_patchwork": {"R": 1, "E": 2, "editor_mode": "visible", "V": 0},
}

_TELEMETRY_COUNTER_KEYS: tuple[str, ...] = (
    "edit_calls",
    "view_calls",
    "create_calls",
    "str_replace_calls",
    "insert_calls",
    "applied",
    "changed",
    "indent_rescues",
    "compile_gate_rejections",
    "structural_rejections",
    "errors",
)

# Structured-mode (E=1) M4 view/boundary telemetry counters, summed
# additively in summaries; absent from dual-tool-v2 caches (default 0).
_VIEW_TELEMETRY_KEYS: tuple[str, ...] = (
    "view_summaries",
    "view_unit_expansions",
    "boundary_rejections",
)


def resolve_arms_arg(spec: str) -> tuple[str, ...]:
    """Parse and validate CLI arm selection string."""
    cleaned = spec.strip()
    if cleaned == "all":
        return FACTORIAL_ARMS
    if cleaned == "visible":
        return VISIBLE_ARMS
    if cleaned == "both":
        return ("A1_react", "A7_patchwork")
    parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError("arm selection cannot be empty")
    invalid = [part for part in parts if part not in ARM_FACTORS]
    if invalid:
        valid_arms_str = ", ".join(ARM_FACTORS.keys())
        raise ValueError(
            f"unknown arm(s) {invalid!r}; valid arms: {valid_arms_str}, 'all', 'visible', 'both'"
        )
    return tuple(dict.fromkeys(parts))


def make_arm_cache_config(
    *,
    model_name: str,
    step_limit: int,
    reasoning_effort: str,
    r1_max_tokens: int,
    r1_max_nodes: int,
    bridge_contract: str = BRIDGE_CONTRACT_VERSION,
    benchmark: str | None = None,
    v_factor: int = 0,
    tokenizer_backend: str | None = None,
    temperature: float = 1.0,
    top_p: float = 0.95,
    top_k: int = 20,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Return canonical config fingerprint invalidating stale ``--resume`` checkpoints.

    For the legacy ``dual-tool-v2`` contract this returns the exact six-key
    dict produced before ``dual-tool-v3`` existed (100% backward compatible with
    the 48 archived caches) -- the sampling parameters are **not** stamped into
    the v2 fingerprint. For ``dual-tool-v3`` it returns those six keys plus
    ``benchmark``, ``v_factor``, ``tokenizer_backend``, and the sampling
    parameters (``temperature``, ``top_p``, ``top_k``, ``seed``) so a contract,
    benchmark, view-factor, tokenizer-backend, or sampling change invalidates
    the cache.
    """
    base: dict[str, Any] = {
        "bridge_contract": bridge_contract,
        "model": model_name,
        "step_limit": int(step_limit),
        "reasoning_effort": reasoning_effort,
        "r1_max_tokens": int(r1_max_tokens),
        "r1_max_nodes": int(r1_max_nodes),
    }
    if bridge_contract != BRIDGE_CONTRACT_VERSION:
        base["benchmark"] = benchmark
        base["v_factor"] = int(v_factor)
        base["tokenizer_backend"] = tokenizer_backend
        base["temperature"] = float(temperature)
        base["top_p"] = float(top_p)
        base["top_k"] = int(top_k)
        base["seed"] = int(seed) if (seed is not None and seed >= 0) else None
    return base


def summarize_by_arm(
    results: Sequence[Mapping[str, Any]],
    arms: Sequence[str],
) -> dict[str, dict[str, Any]]:
    """Aggregate per-arm resolve rate, tokens, wall time, turns, and editor telemetry."""
    summary_by_arm: dict[str, dict[str, Any]] = {}
    for arm_name in arms:
        arm_rows = [r["arms"][arm_name] for r in results if arm_name in r["arms"]]
        n = len(arm_rows)
        n_resolved = sum(1 for row in arm_rows if row["grade"]["resolved"])
        total_tokens = sum(int(row.get("total_tokens") or 0) for row in arm_rows)
        tel_totals = {key: 0 for key in _TELEMETRY_COUNTER_KEYS}
        view_totals = {key: 0 for key in _VIEW_TELEMETRY_KEYS}
        finish_hits_total = 0
        bash_edits_total = 0
        for row in arm_rows:
            tel = row.get("editor_telemetry") or {}
            if isinstance(tel, Mapping):
                for key in _TELEMETRY_COUNTER_KEYS:
                    tel_totals[key] += int(tel.get(key) or 0)
                for key in _VIEW_TELEMETRY_KEYS:
                    view_totals[key] += int(tel.get(key) or 0)
            finish_hits_total += int(row.get("finish_length_hits") or 0)
            bash_edits_total += len(row.get("bash_tracked_edits") or [])

        summary_by_arm[arm_name] = {
            "n_instances": n,
            "resolved_count": n_resolved,
            "resolve_rate": round(n_resolved / n, 4) if n else 0.0,
            "total_prompt_tokens": sum(int(row.get("prompt_tokens") or 0) for row in arm_rows),
            "total_completion_tokens": sum(
                int(row.get("completion_tokens") or 0) for row in arm_rows
            ),
            "total_reasoning_tokens": sum(
                int(row.get("reasoning_tokens") or 0) for row in arm_rows
            ),
            "total_tokens": total_tokens,
            "mean_tokens": round(total_tokens / n, 3) if n else 0.0,
            "mean_wall_s": (
                round(sum(float(row.get("wall_s") or 0.0) for row in arm_rows) / n, 3) if n else 0.0
            ),
            "mean_agent_wall_s": (
                round(sum(float(row.get("agent_wall_s") or 0.0) for row in arm_rows) / n, 3)
                if n
                else 0.0
            ),
            "mean_turns": (
                round(sum(int(row.get("turns") or 0) for row in arm_rows) / n, 3) if n else 0.0
            ),
            "editor_telemetry_totals": tel_totals,
            "view_summaries": view_totals["view_summaries"],
            "view_unit_expansions": view_totals["view_unit_expansions"],
            "boundary_rejections": view_totals["boundary_rejections"],
            "finish_length_hits_total": finish_hits_total,
            "bash_tracked_edits_total": bash_edits_total,
        }
    return summary_by_arm


def compute_factorial_effects(
    summary_by_arm: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute Montgomery 2x2 factorial main effects (``delta_R``, ``delta_E``) and ``delta_RE``.

    Follows Montgomery (*Design and Analysis of Experiments*, 10th ed., Ch. 6)
    for ``2^2`` factorials over cell means ``y_{R,E}``.
    """
    quad = FACTORIAL_ARMS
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
            round(vals["A7_patchwork"] - vals["A3_edit"], 6)
            if "A7_patchwork" in vals and "A3_edit" in vals
            else None
        )
        e_at_r0 = (
            round(vals["A3_edit"] - vals["A1_react"], 6)
            if "A3_edit" in vals and "A1_react" in vals
            else None
        )
        e_at_r1 = (
            round(vals["A7_patchwork"] - vals["A5_context"], 6)
            if "A7_patchwork" in vals and "A5_context" in vals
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
            round(vals["A7_patchwork"] - vals["A1_react"], 6)
            if "A7_patchwork" in vals and "A1_react" in vals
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
    results: list[dict[str, Any]],
    image_pulls: list[dict[str, Any]] | None = None,
    vllm_metrics_delta: dict[str, Any] | None = None,
    tokenizer_stats: dict[str, Any] | None = None,
    bridge_contract: str = BRIDGE_CONTRACT_VERSION,
    benchmark: str | None = None,
) -> dict[str, Any]:
    """Compose the canonical evaluation report with arm summaries and factorial effects."""
    summary = summarize_by_arm(results, selected_arms)
    effects = compute_factorial_effects(summary)
    report: dict[str, Any] = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "bridge_contract": bridge_contract,
        "model": model_name,
        "vllm_base_url": vllm_base_url,
        "e1_note": e1_note,
        "arms": list(selected_arms),
        "arm_factors": {arm: dict(ARM_FACTORS[arm]) for arm in selected_arms},
        "total_wall_s": round(total_wall_s, 3),
        "summary_by_arm": summary,
        "factorial_effects": effects,
        "instances": results,
    }
    if benchmark is not None:
        report["benchmark"] = benchmark
    if image_pulls is not None:
        report["image_info"] = image_pulls
    if vllm_metrics_delta is not None:
        report["vllm_metrics_delta"] = vllm_metrics_delta
    if tokenizer_stats is not None:
        report["tokenizer_stats"] = tokenizer_stats
    return report


def write_atomic_json(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON report atomically via sibling temp file."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = dest.with_suffix(".tmp")
    tmp_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp_out.replace(dest)


def load_valid_cached_arm(
    trajectory_dir: Path | None,
    instance_id: str,
    arm_name: str,
    *,
    expected_config: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Return cached per-arm eval payload if valid and matching ``expected_config``."""
    if trajectory_dir is None or arm_name not in ARM_FACTORS:
        return None
    base = Path(trajectory_dir)
    candidates = (
        base / short_instance_slug(instance_id) / f"{arm_name}.eval.json",
        base / instance_id / f"{arm_name}.eval_result.json",
    )
    eval_result_file = next((path for path in candidates if path.is_file()), None)
    if eval_result_file is None:
        return None
    try:
        cached = json.loads(eval_result_file.read_text(encoding="utf-8"))
        if not isinstance(cached, dict):
            return None
        grade = cached.get("grade")

        # The additive ``V`` factor is not part of the arm's effective 2x2
        # regime; strip it from *both* sides so dual-tool-v2 archives (no ``V``
        # key) still validate against ARM_FACTORS (which now records ``V: 0``)
        # while a genuine R/E/editor_mode mismatch still invalidates the cache.
        def _strip_v(regime: Any) -> Any:
            if isinstance(regime, Mapping):
                return {k: v for k, v in regime.items() if k != "V"}
            return regime

        if (
            cached.get("arm") != arm_name
            or cached.get("instance_id") != instance_id
            or _strip_v(cached.get("regime")) != _strip_v(ARM_FACTORS[arm_name])
            or not isinstance(grade, dict)
            or "wall_s" not in cached
            or (grade.get("sandbox_outcome") or {}).get("status") == "unavailable"
        ):
            return None
        if expected_config is not None and cached.get("cache_config") != dict(expected_config):
            return None
        return cached
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return None
