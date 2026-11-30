"""Literature 4-arm 2x2 factorial: ``Context in {0,1}`` x ``Editing in {0,1}``.

The clean, literature-faithful 4-arm design (CodeStruct ACL 2026 §4.3 /
SWE-rebench §3.2) is a full ``2^2`` factorial over two binary factors:

* ``Context`` (``C``) — retrieval context (M1/M2): the agent receives
  ``search_entity`` / ``traverse_graph`` tools and an in-sandbox graph index.
* ``Editing`` (``E``) — CodeStruct editing (M3): the agent receives
  ``readCode`` / ``editCode`` tools.

Each arm is identified by its factor values (``context``, ``editing``) and the
``mswea_bridge.py`` ``--mode`` value it maps to:

* ``A1_react``   = ``(C=0, E=0)`` -> ``--mode react``       (``bash`` only)
* ``A2_context`` = ``(C=1, E=0)`` -> ``--mode context``     (``bash`` + M2 tools)
* ``A3_edit``    = ``(C=0, E=1)`` -> ``--mode codestruct``  (``bash`` + M3 tools)
* ``A4_full``    = ``(C=1, E=1)`` -> ``--mode full``        (``bash`` + M2 + M3)

Every arm receives the *exact identical raw problem statement* (no
``<repository_context>`` injection, no tool advertising).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SWEBENCH_PRO_ID_RE = re.compile(
    r"^(?:instance_)?[^_]+__([A-Za-z0-9._-]+?)-([0-9a-f]{7,40})(?:-v[0-9a-f]+)?$"
)

#: Default contract version for the 4-arm literature evaluation.
LIT_4ARM_CONTRACT_VERSION = "lit-4arm-v1"


def short_instance_slug(instance_id: str) -> str:
    """Return a short, Windows-safe directory slug for a benchmark instance ID."""
    match = _SWEBENCH_PRO_ID_RE.match(instance_id)
    if match:
        return f"{match.group(1)}-{match.group(2)[:8]}"
    if len(instance_id) <= 40:
        return instance_id
    digest = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:8]
    return f"{instance_id[:24]}-{digest}"


@dataclass(frozen=True)
class FactorialArm:
    """One cell of the 2x2 factorial.

    Attributes:
        name: Stable arm identifier (``A1_react`` .. ``A4_full``).
        context: 0/1 — whether M1/M2 retrieval tools are available.
        editing: 0/1 — whether M3 CodeStruct editing tools are available.
        tool_mode: The canonical ``mswea_bridge.py`` ``--mode`` value.
        tools: The exact tool list the bridge advertises for this arm.
    """

    name: str
    context: int
    editing: int
    tool_mode: str
    tools: tuple[str, ...]


#: The canonical 4-arm 2^2 factorial as name strings (in factor order
#: A1=(C0,E0), A2=(C1,E0), A3=(C0,E1), A4=(C1,E1)).
FACTORIAL_ARMS: tuple[str, ...] = (
    "A1_react",
    "A2_context",
    "A3_edit",
    "A4_full",
)

#: Lookup by arm name -> :class:`FactorialArm` (rich factor/mode metadata).
ARM_BY_NAME: dict[str, FactorialArm] = {
    "A1_react": FactorialArm(
        name="A1_react",
        context=0,
        editing=0,
        tool_mode="react",
        tools=("bash",),
    ),
    "A2_context": FactorialArm(
        name="A2_context",
        context=1,
        editing=0,
        tool_mode="context",
        tools=("bash", "search_entity", "traverse_graph"),
    ),
    "A3_edit": FactorialArm(
        name="A3_edit",
        context=0,
        editing=1,
        tool_mode="codestruct",
        tools=("bash", "readCode", "editCode"),
    ),
    "A4_full": FactorialArm(
        name="A4_full",
        context=1,
        editing=1,
        tool_mode="full",
        tools=("bash", "search_entity", "traverse_graph", "readCode", "editCode"),
    ),
}

#: Canonical arm-name order (matches ``FACTORIAL_ARMS``).
ARM_NAMES: tuple[str, ...] = FACTORIAL_ARMS

#: 2x2 factor mapping per arm (``C`` = Context, ``E`` = Editing, plus the
#: resolved ``tool_mode``); consumed by the runner and the report builder.
ARM_FACTORS: dict[str, dict[str, Any]] = {
    arm.name: {"C": arm.context, "E": arm.editing, "tool_mode": arm.tool_mode}
    for arm in ARM_BY_NAME.values()
}

#: Telemetry counter keys summed additively in per-arm summaries.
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

#: 4-arm specific additive telemetry counters (absent in some arms; default 0).
_4ARM_TELEMETRY_KEYS: tuple[str, ...] = (
    "read_code_calls",
    "edit_code_calls",
    "search_entity_calls",
    "traverse_graph_calls",
    "edit_syntax_rejections",
)


def resolve_arms_arg(spec: str) -> tuple[str, ...]:
    """Parse and validate a CLI arm-selection string (``all`` / comma-separated)."""
    cleaned = spec.strip()
    if cleaned == "all":
        return FACTORIAL_ARMS
    parts = [part.strip() for part in cleaned.split(",") if part.strip()]
    if not parts:
        raise ValueError("arm selection cannot be empty")
    invalid = [part for part in parts if part not in ARM_BY_NAME]
    if invalid:
        valid_arms_str = ", ".join(ARM_NAMES)
        raise ValueError(f"unknown arm(s) {invalid!r}; valid arms: {valid_arms_str}, 'all'")
    # Preserve canonical order from FACTORIAL_ARMS for determinism.
    seen = set(parts)
    return tuple(name for name in FACTORIAL_ARMS if name in seen)


def latin_square_arm_order(
    arms: Sequence[str] | Sequence[FactorialArm],
    instance_idx: int,
) -> list[Any]:
    """Rotate ``arms`` by ``instance_idx % len(arms)`` to counteract order effects.

    For a 4-arm list and ``instance_idx = 0, 1, 2, 3, 4, 5`` the orders are::

        [A1, A2, A3, A4]   (idx 0)
        [A2, A3, A4, A1]   (idx 1)
        [A3, A4, A1, A2]   (idx 2)
        [A4, A1, A2, A3]   (idx 3)
        [A1, A2, A3, A4]   (idx 4)
        [A2, A3, A4, A1]   (idx 5)

    Returns a list of the same element type (str or :class:`FactorialArm`) as
    the input so both the string-based runner and rich consumers work.
    """
    seq = list(arms)
    n = len(seq)
    if n == 0:
        return []
    k = instance_idx % n
    return seq[k:] + seq[:k]


def make_arm_cache_config(
    *,
    model_name: str,
    step_limit: int,
    reasoning_effort: str,
    contract_version: str = LIT_4ARM_CONTRACT_VERSION,
    temperature: float = 1.0,
    top_p: float = 0.95,
    top_k: int = 20,
    seed: int = 42,
) -> dict[str, Any]:
    """Return a canonical config fingerprint for cache invalidation.

    Any change to these parameters (model, step limit, sampling, contract)
    invalidates the per-arm checkpoint so it is re-run.
    """
    return {
        "contract": contract_version,
        "model": model_name,
        "step_limit": int(step_limit),
        "reasoning_effort": reasoning_effort,
        "temperature": float(temperature),
        "top_p": float(top_p),
        "top_k": int(top_k),
        "seed": int(seed),
    }


def summarize_by_arm(
    results: Sequence[Mapping[str, Any]],
    arms: Sequence[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Aggregate per-arm resolution, tokens, wall-time, steps, and telemetry.

    ``arms`` defaults to :data:`FACTORIAL_ARMS`.
    """
    if arms is None:
        arms = FACTORIAL_ARMS
    summary_by_arm: dict[str, dict[str, Any]] = {}
    for arm_name in arms:
        arm_rows = [r["arms"][arm_name] for r in results if arm_name in r["arms"]]
        n = len(arm_rows)
        n_resolved = sum(1 for row in arm_rows if row.get("grade", {}).get("resolved"))
        total_tokens = sum(int(row.get("total_tokens") or 0) for row in arm_rows)
        tel_totals = {key: 0 for key in _TELEMETRY_COUNTER_KEYS}
        arm4_totals = {key: 0 for key in _4ARM_TELEMETRY_KEYS}
        tool_calls_total: dict[str, int] = {}
        for row in arm_rows:
            tel = row.get("editor_telemetry") or {}
            if isinstance(tel, Mapping):
                for key in _TELEMETRY_COUNTER_KEYS:
                    tel_totals[key] += int(tel.get(key) or 0)
                for key in _4ARM_TELEMETRY_KEYS:
                    arm4_totals[key] += int(tel.get(key) or 0)
            # Aggregate tool_calls_by_name across instances.
            tcn = row.get("tool_calls_by_name") or {}
            if isinstance(tcn, Mapping):
                for tool_name, count in tcn.items():
                    tool_calls_total[tool_name] = int(
                        tool_calls_total.get(tool_name, 0) + (count or 0)
                    )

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
                round(sum(float(row.get("wall_time_s") or 0.0) for row in arm_rows) / n, 3)
                if n
                else 0.0
            ),
            "mean_steps": (
                round(sum(int(row.get("steps") or 0) for row in arm_rows) / n, 3) if n else 0.0
            ),
            "mean_graph_build_s": (
                round(
                    sum(float(row.get("graph_build_s") or 0.0) for row in arm_rows) / n,
                    3,
                )
                if n
                else 0.0
            ),
            "editor_telemetry_totals": tel_totals,
            "arm4_telemetry_totals": arm4_totals,
            "tool_calls_by_name": tool_calls_total,
        }
    return summary_by_arm


def compute_factorial_effects(
    summary_by_arm: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute Montgomery ``2^2`` factorial main effects for ``Context``,
    ``Editing``, and their interaction.

    Cell means (``y_{C,E}``):
      ``y_{00} = A1_react``, ``y_{10} = A2_context``, ``y_{01} = A3_edit``,
      ``y_{11} = A4_full``.

    Main effect for factor ``C`` (Context) = mean(y_{C=1}) - mean(y_{C=0}).
    Main effect for factor ``E`` (Editing) = mean(y_{E=1}) - mean(y_{E=0}).
    Interaction (``delta_CE``) = 0.5 * (did_CE) where
    ``did_CE = (y_{11} - y_{01}) - (y_{10} - y_{00})``.
    """
    metric_keys = ("resolve_rate", "total_tokens", "mean_tokens", "mean_steps", "mean_wall_s")
    metrics_out: dict[str, dict[str, float | None]] = {}
    for key in metric_keys:
        y00 = float(summary_by_arm.get("A1_react", {}).get(key) or 0.0)
        y10 = float(summary_by_arm.get("A2_context", {}).get(key) or 0.0)
        y01 = float(summary_by_arm.get("A3_edit", {}).get(key) or 0.0)
        y11 = float(summary_by_arm.get("A4_full", {}).get(key) or 0.0)

        delta_context = round((y10 + y11) / 2.0 - (y00 + y01) / 2.0, 6)
        delta_editing = round((y01 + y11) / 2.0 - (y00 + y10) / 2.0, 6)
        did_ce = round((y11 - y01) - (y10 - y00), 6)
        delta_ce = round(0.5 * did_ce, 6)
        joint_vs_a1 = round(y11 - y00, 6)

        metrics_out[key] = {
            "delta_Context": delta_context,
            "delta_Editing": delta_editing,
            "delta_CE": delta_ce,
            "did_CE": did_ce,
            "simple_Context_at_E0": round(y10 - y00, 6),
            "simple_Context_at_E1": round(y11 - y01, 6),
            "simple_Editing_at_C0": round(y01 - y00, 6),
            "simple_Editing_at_C1": round(y11 - y10, 6),
            "joint_vs_A1": joint_vs_a1,
        }

    return {
        "complete_2x2": len(summary_by_arm) == 4,
        "arms_present": [name for name in FACTORIAL_ARMS if name in summary_by_arm],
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
    bridge_contract: str = LIT_4ARM_CONTRACT_VERSION,
    benchmark: str | None = None,
) -> dict[str, Any]:
    """Compose the canonical 4-arm evaluation report."""
    summary = summarize_by_arm(results, selected_arms)
    effects = compute_factorial_effects(summary)
    report: dict[str, Any] = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "bridge_contract": bridge_contract,
        "model": model_name,
        "vllm_base_url": vllm_base_url,
        "e1_note": e1_note,
        "arms": list(selected_arms),
        "arm_factors": {name: ARM_FACTORS[name] for name in selected_arms},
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
    """Return a cached per-arm eval payload if valid and matching ``expected_config``.

    A cached arm is valid when:
      * its arm name and instance id match;
      * it has a grade dict with a non-``unavailable`` sandbox status;
      * its ``wall_time_s`` key is present;
      * its ``cache_config`` matches ``expected_config`` (when provided).
    """
    if trajectory_dir is None or arm_name not in ARM_BY_NAME:
        return None
    base = Path(trajectory_dir)
    eval_result_file = base / short_instance_slug(instance_id) / f"{arm_name}.eval.json"
    if not eval_result_file.is_file():
        return None
    try:
        cached = json.loads(eval_result_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(cached, dict):
        return None
    grade = cached.get("grade")
    if not isinstance(grade, dict):
        return None
    sandbox = grade.get("sandbox_outcome") or {}
    if isinstance(sandbox, dict) and sandbox.get("status") == "unavailable":
        return None
    if "wall_time_s" not in cached:
        return None
    if cached.get("arm") != arm_name:
        return None
    if cached.get("instance_id") != instance_id:
        return None
    if expected_config is not None and cached.get("cache_config") != dict(expected_config):
        return None
    return cached
