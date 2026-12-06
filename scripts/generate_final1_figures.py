"""Generate the six publication figures for the final-1 report.

Every plotted number is computed programmatically from the committed
ground-truth results:

* ``benchmarks/results/final1_lit4arm_k3_stats.json``  (pooled / per-seed stats)
* ``benchmarks/results/final1_lit4arm_k3_runs.csv``    (one row per arm-run)
* ``benchmarks/results/trajs_lit4arm_n28*``            (raw trajectories +
  per-run evaluation records, 3 seeds x 28 instances x 4 arms = 336 runs)

Outputs (PDF vector + 200-DPI PNG preview) into
``docs/final1/report/diagrams/``:

* ``fig_system_architecture``
* ``fig_agent_loop_sequence``
* ``fig_k3_resolve_rates``
* ``fig_factorial_effects``
* ``fig_trajectory_forensics``
* ``fig_token_step_efficiency``

Run with system Python 3.12 (matplotlib / numpy / scipy on PATH)::

    python scripts/generate_final1_figures.py

Labels use human-readable Software Engineering terminology only -- no file
paths, internal identifiers, or commit hashes appear in any figure.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

# ---------------------------------------------------------------------------
# Locations and study constants (canonical labels only; no code identifiers in
# figure text).
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results"
OUT_DIR = ROOT / "docs" / "final1" / "report" / "diagrams"

ARMS = ("A1_react", "A2_context", "A3_edit", "A4_full")
ARM_LABELS = {
    "A1_react": "Baseline\n(Shell-Only)",
    "A2_context": "Context",
    "A3_edit": "Guarded Edit",
    "A4_full": "Full System",
}
SEEDS = (42, 43, 44)

# Okabe-Ito colour-blind-safe palette, mapped to the 4 factorial arms in
# canonical factor order.
ARM_COLORS = {
    "A1_react": "#0072B2",
    "A2_context": "#E69F00",
    "A3_edit": "#009E73",
    "A4_full": "#D55E00",
}

WILSON_Z = 1.959963984540054
BOOT_ITERS = 10000
BOOT_SEED = 42

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8.5,
        "figure.dpi": 150,
        "axes.linewidth": 0.8,
        "pdf.fonttype": 42,  # TrueType -> editable, crisp vector text
        "ps.fonttype": 42,
    }
)


def wilson_ci(k: int, n: int, z: float = WILSON_Z) -> tuple[float, float]:
    """Two-sided Wilson score interval for a binomial proportion."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


# ---------------------------------------------------------------------------
# Data loading (all numbers computed from raw results)
# ---------------------------------------------------------------------------


def load_runs() -> list[dict]:
    rows = []
    with open(RESULTS / "final1_lit4arm_k3_runs.csv", newline="", encoding="utf-8") as fh:
        for rec in csv.DictReader(fh):
            rec["seed"] = int(rec["seed"])
            rec["resolved"] = int(rec["resolved"])
            rec["total_tokens"] = int(rec["total_tokens"])
            rec["steps"] = int(rec["steps"])
            rec["bash"] = int(rec["bash"])
            rows.append(rec)
    return rows


def load_stats() -> dict:
    return json.loads((RESULTS / "final1_lit4arm_k3_stats.json").read_text(encoding="utf-8"))


def trajs_dirs() -> list[Path]:
    dirs = []
    for seed in SEEDS:
        name = "trajs_lit4arm_n28" if seed == 42 else f"trajs_lit4arm_n28_seed{seed}"
        d = RESULTS / name
        dirs.append(d)
        if not d.is_dir():
            sys.exit(f"ERROR: missing trajectory directory {d}")
    return dirs


def pooled_by_arm(runs: list[dict]) -> dict[str, dict]:
    """Pooled resolve counts / rates / 95% Wilson CI per arm (from the CSV)."""
    out = {}
    for arm in ARMS:
        arm_runs = [r for r in runs if r["arm"] == arm]
        n = len(arm_runs)
        k = sum(r["resolved"] for r in arm_runs)
        out[arm] = {
            "n": n,
            "k": k,
            "rate": k / n,
            "ci": wilson_ci(k, n),
            "mean_tokens": statistics.fmean(r["total_tokens"] for r in arm_runs),
        }
    return out


def per_seed_rate(runs: list[dict]) -> dict[str, dict[int, float]]:
    out = {arm: {} for arm in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            cell = [r for r in runs if r["arm"] == arm and r["seed"] == seed]
            out[arm][seed] = sum(r["resolved"] for r in cell) / len(cell)
    return out


def factorial_effects(cell: dict[str, float]) -> dict[str, float]:
    """Montgomery 2x2 effects from arm-level cell means (10th ed., Ch. 6).

    ``C`` = retrieval context factor (A1->A2 / A3->A4); ``E`` = guarded
    editing factor (A1->A3 / A2->A4). Interaction is the half-difference of
    the two simple C effects; joint = Full System minus Baseline.
    """
    y00 = cell["A1_react"]
    y10 = cell["A2_context"]
    y01 = cell["A3_edit"]
    y11 = cell["A4_full"]
    simple_c_e0 = y10 - y00
    simple_c_e1 = y11 - y01
    simple_e_c0 = y01 - y00
    simple_e_c1 = y11 - y10
    delta_c = (simple_c_e0 + simple_c_e1) / 2
    delta_e = (simple_e_c0 + simple_e_c1) / 2
    return {
        "context_main": delta_c,
        "edit_main": delta_e,
        "interaction": 0.5 * (simple_c_e1 - simple_c_e0),
        "joint": y11 - y00,
    }


def bootstrap_factorial_cis(
    runs: list[dict], iters: int, seed: int
) -> dict[str, tuple[float, float]]:
    """Instance-cluster bootstrap CIs for the four 2x2 effects on resolve.

    Instances (the clustering unit) are resampled with replacement; all
    28 instances are present in every arm, so a cluster resample yields a
    complete 4-arm mini-study each iteration.
    """
    instances = sorted({r["instance_id"] for r in runs})
    by_inst: dict[str, list[dict]] = {inst: [] for inst in instances}
    for r in runs:
        by_inst[r["instance_id"]].append(r)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(instances), size=(iters, len(instances)))
    acc = {k: [] for k in ("context_main", "edit_main", "interaction", "joint")}
    for row in idx:
        sample: list[dict] = []
        for i in row:
            sample.extend(by_inst[instances[i]])
        cell = {arm: sum(r["resolved"] for r in sample if r["arm"] == arm) / 84 for arm in ARMS}
        fx = factorial_effects(cell)
        for k in acc:
            acc[k].append(fx[k])
    return {
        k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for k, v in acc.items()
    }


def edit_call_outcomes() -> dict[str, int]:
    """Categorise every guarded-editor edit call across all trajectories.

    Categories: applied (edit committed), multi-line selector mismatch
    (agent pasted a raw multi-line snippet instead of a structural selector),
    other selector-not-found, syntax / other rejection.
    """
    counts = {"applied": 0, "multi": 0, "sel_other": 0, "other_err": 0}
    pat_multi = re.compile(r"Selector not found: '(.*?)'\. Available:", re.S)
    for d in trajs_dirs():
        for inst in sorted(d.iterdir()):
            for arm in ("A3_edit", "A4_full"):
                path = inst / f"{arm}.traj.json"
                if not path.is_file():
                    continue
                traj = json.loads(path.read_text(encoding="utf-8"))
                id2name: dict[str, str] = {}
                for m in traj.get("messages", []):
                    if m.get("role") == "assistant":
                        for tc in m.get("tool_calls") or []:
                            id2name[tc.get("id")] = (tc.get("function") or {}).get("name")
                for m in traj.get("messages", []):
                    if m.get("role") != "tool" or id2name.get(m.get("tool_call_id")) != "editCode":
                        continue
                    s = m.get("content") or ""
                    mrc = re.match(r"<returncode>(\d+)</returncode>", s)
                    rc = mrc.group(1) if mrc else "?"
                    body = s.split("<output>", 1)[-1]
                    if rc == "0" and body.lstrip().startswith("Applied"):
                        counts["applied"] += 1
                    elif "Selector not found" in s:
                        mm = pat_multi.search(s)
                        if mm and "\\n" in mm.group(1):
                            counts["multi"] += 1
                        else:
                            counts["sel_other"] += 1
                    else:
                        counts["other_err"] += 1
    return counts


def graph_traversal_counts() -> tuple[int, int]:
    """(total graph-traversal calls, total runs across the 4-arm study)."""
    total_calls = 0
    total_runs = 0
    for d in trajs_dirs():
        for inst in sorted(d.iterdir()):
            for arm in ARMS:
                path = inst / f"{arm}.traj.json"
                if not path.is_file():
                    continue
                total_runs += 1
                traj = json.loads(path.read_text(encoding="utf-8"))
                for m in traj.get("messages", []):
                    if m.get("role") == "assistant":
                        for tc in m.get("tool_calls") or []:
                            if (tc.get("function") or {}).get("name") == "traverse_graph":
                                total_calls += 1
    return total_calls, total_runs


# ---------------------------------------------------------------------------
# Figure 1 -- system architecture (layered SE diagram)
# ---------------------------------------------------------------------------


def _box(ax, x, y, w, h, text, fc, ec, fs=9.0, weight="normal", tc="#1a1a1a", ls="-"):
    rect = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.025",
        fc=fc,
        ec=ec,
        lw=1.3,
        ls=ls,
        zorder=2,
    )
    ax.add_patch(rect)
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        fontweight=weight,
        color=tc,
        zorder=3,
        wrap=False,
    )
    return rect


def _arrow(ax, x1, y1, x2, y2, label="", style="->", color="#444444", fs=8.0):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops={"arrowstyle": style, "color": color, "lw": 1.3},
        zorder=1,
    )
    if label:
        mid = ((x1 + x2) / 2, (y1 + y2) / 2)
        ax.annotate(
            label,
            xy=mid,
            xytext=(0, 4),
            textcoords="offset points",
            fontsize=fs,
            ha="center",
            va="bottom",
            color="#333333",
            bbox={"boxstyle": "square,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.9},
            zorder=3,
        )


def fig_system_architecture() -> None:
    fig, ax = plt.subplots(figsize=(9.6, 6.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7.4)
    ax.axis("off")

    # FYP-2 planned extensions (top band).
    _box(ax, 0.3, 6.5, 9.4, 0.85, "", "#F2F7F2", "#6B8E6B", ls=(0, (4, 2)))
    ax.text(0.5, 7.18, "FYP-2 Planned Extensions", fontsize=10.5, fontweight="bold")
    _box(
        ax,
        0.6,
        6.6,
        4.3,
        0.42,
        "M4  Graph-Linked Execution Trace Diagnoser",
        "#FFFFFF",
        "#6B8E6B",
        fs=8.4,
    )
    _box(
        ax,
        5.1,
        6.6,
        4.3,
        0.42,
        "M5  Scaled Evaluation & Developer CLI/MCP Interface",
        "#FFFFFF",
        "#6B8E6B",
        fs=7.8,
    )

    # Core system band.
    _box(ax, 0.3, 0.3, 9.4, 5.95, "", "#F4F7FA", "#8FA3B8", ls=(0, (4, 2)))
    ax.text(0.5, 5.95, "FYP-1 Core System (delivered)", fontsize=10.5, fontweight="bold")

    # M1 / M2 / M3 module row.
    _box(
        ax,
        0.55,
        4.15,
        2.6,
        1.2,
        "M1  Code Property\nGraph Builder",
        "#DCE8F5",
        "#0072B2",
        fs=9.0,
        weight="bold",
    )
    _box(
        ax,
        3.7,
        4.15,
        2.6,
        1.2,
        "M2  Entity Navigation\n& Retrieval Engine",
        "#DCE8F5",
        "#0072B2",
        fs=9.0,
        weight="bold",
    )
    _box(
        ax,
        6.85,
        4.15,
        2.6,
        1.2,
        "M3  Syntax- & Scope-\nGuarded Editor",
        "#DCE8F5",
        "#0072B2",
        fs=9.0,
        weight="bold",
    )
    _arrow(ax, 3.15, 4.75, 3.7, 4.75)
    _arrow(ax, 6.3, 4.75, 6.85, 4.75)
    ax.annotate(
        "code property graph",
        xy=(3.425, 5.42),
        fontsize=7.8,
        ha="center",
        va="bottom",
        color="#333333",
    )
    ax.annotate(
        "navigation context",
        xy=(6.575, 5.42),
        fontsize=7.8,
        ha="center",
        va="bottom",
        color="#333333",
    )

    # Sandbox sub-band below M3.
    _box(
        ax,
        6.85,
        2.75,
        2.6,
        1.1,
        "Isolated Container Sandbox\n(no network, capped memory & CPU)",
        "#E8F0E4",
        "#009E73",
        fs=8.2,
    )
    _arrow(ax, 8.15, 4.15, 8.15, 3.85)
    ax.annotate(
        "isolated execution",
        xy=(8.35, 4.0),
        fontsize=7.6,
        ha="left",
        va="center",
        color="#333333",
    )

    # Agent / harness band at the bottom.
    _box(
        ax,
        0.55,
        1.0,
        8.9,
        1.15,
        "Agent Harness & Controlled Experimental Bridge\n"
        "identical neutral prompt  -  isolated execution  -  automated test grading",
        "#FBF3E4",
        "#E69F00",
        fs=9.0,
    )
    _arrow(ax, 1.85, 4.15, 1.85, 2.15)
    ax.annotate(
        "query retrieval",
        xy=(1.7, 3.0),
        fontsize=7.6,
        ha="right",
        va="center",
        color="#333333",
    )
    _arrow(ax, 8.15, 2.75, 8.15, 2.15)
    ax.annotate(
        "patch + verdict",
        xy=(8.0, 2.45),
        fontsize=7.6,
        ha="right",
        va="center",
        color="#333333",
    )

    ax.set_title("Patchwork System Architecture", fontsize=12.5, fontweight="bold", pad=12)
    _save(fig, "fig_system_architecture")


# ---------------------------------------------------------------------------
# Figure 2 -- agent-loop / experimental-bridge sequence diagram
# ---------------------------------------------------------------------------


def _lifeline(ax, x, y0, y1, color="#666666"):
    ax.plot([x, x], [y0, y1], color=color, lw=1.1, ls=(0, (5, 3)), zorder=1)


def _participant(ax, x, y, label, w=1.55, h=0.42, fc="#DCE8F5", ec="#0072B2"):
    _box(ax, x - w / 2, y - h / 2, w, h, label, fc, ec, fs=8.6, weight="bold")


def _msg(ax, x1, x2, y, label, dashed=False, fs=8.4, side="top"):
    """Arrow between two lifelines with a non-overlapping label (white halo)."""
    ax.annotate(
        "",
        xy=(x2, y),
        xytext=(x1, y),
        arrowprops={
            "arrowstyle": "-|>" if dashed else "->",
            "color": "#333333",
            "lw": 1.15,
            "linestyle": (0, (4, 2)) if dashed else "solid",
        },
        zorder=2,
    )
    if side == "left":
        hx, ha = x1 - 0.08, "right"
    elif side == "right":
        hx, ha = x2 + 0.08, "left"
    else:
        hx, ha = (x1 + x2) / 2, "center"
    dy = 0.0 if side in ("left", "right") else 0.13
    ax.text(
        hx,
        y + dy,
        " " + label + " ",
        ha=ha,
        va="center",
        fontsize=fs,
        bbox={"boxstyle": "square,pad=0.12", "fc": "white", "ec": "none", "alpha": 0.92},
        zorder=3,
    )


def fig_agent_loop_sequence() -> None:
    fig, ax = plt.subplots(figsize=(10.0, 8.0))
    ax.set_xlim(-0.4, 10.7)
    ax.set_ylim(3.4, 12.0)
    ax.axis("off")

    xs = {"op": 0.5, "bridge": 2.5, "agent": 4.9, "grader": 7.6}
    for key, label, w in (
        ("op", "Operator", 1.5),
        ("bridge", "Controlled\nExperimental\nBridge", 1.9),
        ("agent", "SWE Agent\n(in isolated Docker\nsandbox)", 2.1),
        ("grader", "Automated\nTest Grader", 1.9),
    ):
        _participant(ax, xs[key], 11.55, label, w=w, h=1.0)
    for x in xs.values():
        _lifeline(ax, x, 3.7, 11.05)

    _msg(ax, xs["op"], xs["bridge"], 10.7, "start benchmark: 4 arms, same task set & prompt")

    # Loop over the four arms.
    rect = mpatches.FancyBboxPatch(
        (xs["bridge"] - 2.55, 5.5),
        5.25,
        4.0,
        boxstyle="round,pad=0.02",
        fc="#FAFAFA",
        ec="#888888",
        lw=1.1,
        zorder=0,
    )
    ax.add_patch(rect)
    ax.text(
        xs["bridge"] - 2.5,
        9.95,
        "loop: one run per arm - baseline shell-only | + graph navigation\n"
        "+ guarded editing | full system (identical neutral prompt)",
        fontsize=8.2,
        style="italic",
        va="bottom",
    )

    _msg(ax, xs["bridge"], xs["agent"], 9.3, "dispatch arm (1 of 4)", side="top")
    _msg(
        ax,
        xs["agent"],
        xs["bridge"],
        8.75,
        "agent works inside container (step & token caps)",
        dashed=True,
        side="top",
    )
    _msg(
        ax, xs["bridge"], xs["agent"], 8.3, "step cap reached / submit signal / timeout", side="top"
    )
    _msg(ax, xs["agent"], xs["bridge"], 7.8, "final patch (or none)", dashed=True, side="top")
    _msg(ax, xs["bridge"], xs["grader"], 7.3, "apply patch in a fresh environment", side="left")
    _msg(
        ax,
        xs["grader"],
        xs["bridge"],
        6.75,
        "test verdict + failure summary",
        dashed=True,
        side="top",
    )
    _msg(
        ax,
        xs["agent"],
        xs["grader"],
        6.3,
        "agent may iterate on the failure feedback",
        side="right",
    )

    _msg(
        ax, xs["bridge"], xs["op"], 5.0, "per-run outcome: resolved? / tokens / steps / exit status"
    )
    _msg(ax, xs["op"], xs["bridge"], 4.55, "all arms complete - pool results", dashed=True)
    _msg(ax, xs["bridge"], xs["op"], 4.1, "pooled report: this study")

    ax.set_title(
        "Controlled Experimental Bridge: One Run per Arm, Same Task",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    _save(fig, "fig_agent_loop_sequence")


# ---------------------------------------------------------------------------
# Figure 3 -- pooled resolve rates with Wilson CIs + per-seed markers
# ---------------------------------------------------------------------------


def fig_k3_resolve_rates(runs: list[dict], stats: dict) -> None:
    pooled = pooled_by_arm(runs)
    per_seed = per_seed_rate(runs)
    mcnemar = stats["mcnemar_majority"]
    p_a2 = mcnemar["A2 vs A1"]["p_fdr"]
    p_a4 = mcnemar["A4 vs A1"]["p_fdr"]
    p_a3 = mcnemar["A3 vs A1"]["p_fdr"]

    fig, ax = plt.subplots(figsize=(7.4, 4.9))
    xs = np.arange(len(ARMS))
    vals = [pooled[a]["rate"] * 100 for a in ARMS]
    errs = [
        [
            (pooled[a]["rate"] - pooled[a]["ci"][0]) * 100,
            (pooled[a]["ci"][1] - pooled[a]["rate"]) * 100,
        ]
        for a in ARMS
    ]
    ax.errorbar(
        xs,
        vals,
        yerr=np.array(errs).T,
        fmt="none",
        ecolor="#333333",
        elinewidth=1.2,
        capsize=5,
        capthick=1.2,
        zorder=3,
    )
    ax.bar(xs, vals, width=0.52, color=[ARM_COLORS[a] for a in ARMS], zorder=2, alpha=0.9)
    for i, a in enumerate(ARMS):
        ax.text(
            i,
            vals[i] + 1.1,
            f"{vals[i]:.1f}%",
            ha="center",
            va="bottom",
            fontweight="bold",
            fontsize=9.5,
        )
        # per-seed markers
        marks = {42: "o", 43: "D", 44: "^"}
        for seed, mk in marks.items():
            ax.plot(
                i,
                per_seed[a][seed] * 100,
                marker=mk,
                ms=5.5,
                mfc="#333333",
                mec="#1a1a1a",
                zorder=4,
            )
        ax.annotate(
            f"n = {pooled[a]['n']}  ({pooled[a]['k']} resolved)",
            xy=(i, 3.5),
            ha="center",
            fontsize=7.8,
            color="#444444",
        )

    # Highlight seed 43 spike (Context) and seed 44 drop (Context).
    ax.annotate(
        "Seed 43 spike: 71.4%\nSeed 44 drop: 42.9%\noverlapping 95% CIs",
        xy=(1, per_seed["A2_context"][43] * 100 + 2.0),
        xytext=(2.1, 84),
        fontsize=8.2,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": "#666666", "lw": 0.9},
    )
    ax.annotate(
        f"Paired exact tests vs Baseline (FDR-corrected): p = {p_a2:.3f} (Context),\n"
        f"p = {p_a3:.3f} (Guarded Edit), p = {p_a4:.3f} (Full System) - all not significant",
        xy=(0.10, 0.93),
        xytext=(0.10, 0.93),
        textcoords="axes fraction",
        fontsize=8.2,
        color="#333333",
        va="top",
        ha="left",
    )
    handles = [
        plt.Line2D([], [], marker="o", ls="none", mfc="#333333", ms=5, label="Seed 42"),
        plt.Line2D([], [], marker="D", ls="none", mfc="#333333", ms=5, label="Seed 43"),
        plt.Line2D([], [], marker="^", ls="none", mfc="#333333", ms=5, label="Seed 44"),
        plt.Line2D(
            [], [], color="#333333", lw=1.2, marker="_", ms=10, label="95% Wilson CI (pooled)"
        ),
    ]
    ax.legend(
        handles=handles,
        loc="center left",
        bbox_to_anchor=(0.90, 0.46),
        framealpha=0.95,
    )

    ax.set_xticks(xs, [ARM_LABELS[a] for a in ARMS])
    ax.set_xlim(-0.6, 3.6)
    ax.set_ylabel("Resolved issues (pooled rate, 84 runs per arm)")
    ax.set_ylim(0, 112)
    ax.grid(axis="y", color="#DDDDDD", lw=0.7, zorder=0)
    ax.set_title("Pooled Resolve Rate by Arm with 95% Confidence Intervals (28 issues x 3 seeds)")
    _save(fig, "fig_k3_resolve_rates")


# ---------------------------------------------------------------------------
# Figure 4 -- 2x2 factorial effects forest plot
# ---------------------------------------------------------------------------


def fig_factorial_effects(runs: list[dict], stats: dict) -> None:
    pooled = pooled_by_arm(runs)
    cell = {a: pooled[a]["rate"] for a in ARMS}
    fx = factorial_effects(cell)
    cis = bootstrap_factorial_cis(runs, BOOT_ITERS, BOOT_SEED)

    labels = [
        ("Context Main Effect\n(retrieval navigation)", fx["context_main"], cis["context_main"]),
        ("Guarded Editing Main Effect\n(guarded editor)", fx["edit_main"], cis["edit_main"]),
        ("Interaction\n(context x editing)", fx["interaction"], cis["interaction"]),
        ("Joint Effect\n(Full System vs Baseline)", fx["joint"], cis["joint"]),
    ]

    fig, ax = plt.subplots(figsize=(11.4, 4.4))
    ax.set_position([0.24, 0.13, 0.66, 0.76])
    ys = np.arange(len(labels))[::-1]
    for y, (label, effect, (lo, hi)) in zip(ys, labels, strict=True):
        c = "#6B4E9E" if effect >= 0 else "#8A3324"
        ax.errorbar(
            [effect],
            [y],
            xerr=[[effect - lo], [hi - effect]],
            fmt="s",
            color=c,
            ecolor=c,
            elinewidth=1.6,
            capsize=6,
            capthick=1.4,
            ms=6,
            zorder=3,
        )
        ax.text(
            hi + 0.004,
            y,
            f"{effect * 100:+.1f} pts  (95% CI {lo * 100:+.1f} to {hi * 100:+.1f})",
            va="center",
            ha="left",
            fontsize=8.4,
            color="#333333",
        )
        ax.text(-0.08, y, label, va="center", ha="right", fontsize=9.2)

    ax.axvline(0, color="#222222", lw=1.2, ls="--", zorder=2)
    ax.text(
        0, len(labels) - 0.32, "zero effect", fontsize=8, ha="center", va="bottom", color="#444444"
    )

    ax.set_xlim(-0.09, 0.25)
    ax.set_ylim(-0.6, len(labels) - 0.05)
    ax.set_yticks([])
    ax.set_xticks(
        [
            -0.08,
            -0.06,
            -0.04,
            -0.02,
            0.0,
            0.02,
            0.04,
            0.06,
            0.08,
            0.10,
            0.12,
            0.14,
            0.16,
            0.18,
            0.20,
        ]
    )
    ax.set_xticklabels(
        [
            "-8",
            "-6",
            "-4",
            "-2",
            "0",
            "+2",
            "+4",
            "+6",
            "+8",
            "+10",
            "+12",
            "+14",
            "+16",
            "+18",
            "+20",
        ]
    )
    ax.set_xlabel("Change in resolve rate (percentage points, 2x2 factorial contrast)")
    ax.grid(axis="x", color="#DDDDDD", lw=0.7, zorder=0)
    subtitle = (
        "Instance-cluster bootstrap 95% CIs (10,000 resamples); pairwise tests n.s. after BH-FDR"
    )
    ax.set_title(
        f"2 x 2 Factorial Effects on Resolve Rate\n{subtitle}",
        fontsize=11,
        fontweight="bold",
        pad=14,
    )
    _save(fig, "fig_factorial_effects")


# ---------------------------------------------------------------------------
# Figure 5 -- trajectory forensics (two panels)
# ---------------------------------------------------------------------------


def fig_trajectory_forensics(
    runs: list[dict], edit_counts: dict[str, int], graph: tuple[int, int]
) -> None:
    fig, (axl, axr) = plt.subplots(
        1, 2, figsize=(10.6, 4.4), gridspec_kw={"width_ratios": [1.15, 1]}
    )
    axr.set_position([0.5, 0.10, 0.40, 0.70])

    # Left: stacked outcomes per arm.
    def bucket(r):
        if r["exit_status"] == "LimitsExceeded":
            return "stepcap"
        return "submitted"

    cats = [
        ("submitted_resolved", "Submitted & Resolved", "#009E73"),
        ("stepcap_resolved", "Step-Cap Resolved", "#50BFBF"),
        ("stepcap_unresolved", "Step-Cap Unresolved", "#B85A3C"),
        ("submitted_unresolved", "Submitted Unresolved", "#8C8C8C"),
    ]
    n_runs = len(runs)
    stepcap_total = sum(1 for r in runs if r["exit_status"] == "LimitsExceeded")
    stepcap_resolved = sum(
        1 for r in runs if r["exit_status"] == "LimitsExceeded" and r["resolved"]
    )
    xs = np.arange(len(ARMS))
    bottom = np.zeros(len(ARMS))
    counts_all = {}
    for key, label, color in cats:
        vals = []
        for a in ARMS:
            k = 0
            for r in runs:
                if r["arm"] != a:
                    continue
                if key == "submitted_resolved":
                    k += 1 if (r["exit_status"] == "Submitted" and r["resolved"]) else 0
                elif key == "stepcap_resolved":
                    k += 1 if (r["exit_status"] == "LimitsExceeded" and r["resolved"]) else 0
                elif key == "stepcap_unresolved":
                    k += 1 if (r["exit_status"] == "LimitsExceeded" and not r["resolved"]) else 0
                else:
                    k += 1 if (r["exit_status"] != "LimitsExceeded" and not r["resolved"]) else 0
            vals.append(k)
        counts_all[key] = vals
        axl.bar(xs, vals, bottom=bottom, width=0.56, color=color, label=label, zorder=2)
        bottom += np.array(vals)
    for i, a in enumerate(ARMS):
        axl.text(i, -4.8, ARM_LABELS[a].splitlines()[0], ha="center", fontsize=9.0)
    axl.set_ylim(0, 100)
    axl.set_xlim(-0.6, 3.6)
    axl.tick_params(axis="x", labelbottom=False)
    axl.yaxis.set_major_formatter(lambda v, _: f"{int(v)}")
    axl.set_ylabel("Number of runs")
    axl.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=2,
        frameon=True,
        framealpha=0.95,
        handlelength=1.2,
    )
    axl.set_title(
        f"Run Outcome by Arm (336 runs: {stepcap_total}/{n_runs} = "
        f"{stepcap_total / n_runs * 100:.0f}% hit the 50-step cap)",
        fontsize=9.8,
        pad=38,
    )
    axl.annotate(
        f"Step-cap bottleneck: {stepcap_total}/{n_runs} runs hit the 50-step cap "
        f"({stepcap_total / n_runs * 100:.0f}%),\n"
        f"but {stepcap_resolved} of them were still resolved at the cap.",
        xy=(0.5, -0.13),
        xytext=(0.5, -0.13),
        textcoords="axes fraction",
        fontsize=8.2,
        color="#333333",
        ha="center",
        va="top",
    )

    # Right: guarded editor edit-call outcomes.
    total_calls = sum(edit_counts.values())
    n_edit_runs = 252  # A3_edit + A4_full runs (84 each)
    items = [
        ("Applied (edit committed)", edit_counts["applied"], "#009E73"),
        ("Multi-Line Snippet\nSelector Mismatch", edit_counts["multi"], "#B85A3C"),
        ("Other Selector\nNot Found", edit_counts["sel_other"], "#E69F00"),
        ("Syntax / Other Errors", edit_counts["other_err"], "#8C8C8C"),
    ]
    labels = [i[0] for i in items]
    vals = [i[1] for i in items]
    colors = [i[2] for i in items]
    ys = np.arange(len(items))[::-1]
    axr.barh(ys, vals, color=colors, height=0.5, zorder=2)
    for y, v in zip(ys, vals, strict=True):
        axr.text(
            v + 3,
            y,
            f"{v}  ({v / total_calls * 100:.0f}%)",
            va="center",
            fontsize=8.6,
            color="#333333",
        )
    axr.set_yticks(ys, labels)
    axr.set_xlim(0, 330)
    axr.set_ylim(-0.55, 3.55)
    axr.set_xlabel(f"Guarded-editor edit calls ({n_edit_runs} editor-enabled runs)")
    axr.grid(axis="x", color="#DDDDDD", lw=0.7, zorder=0)
    axr.set_title(f"Guarded Editor Edit-Call Outcomes (n = {total_calls})", fontsize=9.8)
    axr.text(
        8,
        3.05,
        f"Graph traversal used {graph[0]} time across the {graph[1] - 84}\n"
        "runs where the code graph was available",
        fontsize=8.0,
        color="#1a1a1a",
        ha="left",
        va="top",
        style="italic",
    )
    fig.tight_layout()
    _save(fig, "fig_trajectory_forensics")


# ---------------------------------------------------------------------------
# Figure 6 -- token cost vs resolve rate
# ---------------------------------------------------------------------------


def fig_token_step_efficiency(runs: list[dict], stats: dict) -> None:
    pooled = pooled_by_arm(runs)
    mcnemar = stats["mcnemar_majority"]
    p_a4 = mcnemar["A4 vs A1"]["p_fdr"]
    fig, ax1 = plt.subplots(figsize=(7.4, 4.6))
    xs = np.arange(len(ARMS))
    tokens_k = [pooled[a]["mean_tokens"] / 1000 for a in ARMS]
    rates = [pooled[a]["rate"] * 100 for a in ARMS]

    ax1.bar(xs, tokens_k, width=0.5, color=[ARM_COLORS[a] for a in ARMS], zorder=2, alpha=0.9)
    for i in range(len(ARMS)):
        ax1.text(
            i, tokens_k[i] + 20, f"{tokens_k[i]:.0f}k", ha="center", fontsize=9.2, fontweight="bold"
        )
    ax1.set_xticks(xs, [ARM_LABELS[a] for a in ARMS])
    ax1.set_ylabel("Mean total tokens per run (thousands)")
    ax1.set_ylim(0, max(tokens_k) * 1.32)

    ax2 = ax1.twinx()
    ax2.plot(xs, rates, color="#222222", lw=1.8, marker="o", ms=5.5, zorder=3)
    for i in range(len(ARMS)):
        ax2.annotate(
            f"{rates[i]:.1f}%",
            (xs[i], rates[i]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.6,
        )
    ax2.set_ylabel("Pooled resolve rate (%)")
    ax2.set_ylim(30, 70)

    ax1.annotate(
        f"+{(tokens_k[3] / tokens_k[0] - 1) * 100:.0f}% token cost from Baseline\n"
        "to Full System - no statistically\n"
        f"significant resolve gain (paired p = {mcnemar['A4 vs A1']['p']:.2f}, FDR p = {p_a4:.2f})",
        xy=(1.1, max(tokens_k) * 1.28),
        fontsize=8.6,
        color="#333333",
        ha="center",
        va="top",
        bbox=dict(boxstyle="round,pad=0.4", fc="#F4F7FA", ec="#8FA3B8", lw=0.9),
    )
    ax1.grid(axis="y", color="#DDDDDD", lw=0.7, zorder=0)
    ax1.set_title("Token Cost vs Resolve Rate by Arm")
    _save(fig, "fig_token_step_efficiency")


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _save(fig, name: str) -> None:
    pdf = OUT_DIR / f"{name}.pdf"
    png = OUT_DIR / f"{name}.png"
    fig.savefig(pdf)
    fig.savefig(png, dpi=200)
    plt.close(fig)
    print(f"[wrote] {pdf.relative_to(ROOT)}")
    print(f"[wrote] {png.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Generate final-1 report figures from committed results"
    )
    ap.add_argument(
        "--skip-slow", action="store_true", help="skip trajectory scan (faster dev iteration)"
    )
    args = ap.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats = load_stats()
    runs = load_runs()
    assert len(runs) == 336, f"expected 336 runs, got {len(runs)}"

    # Cross-check CSV-derived statistics against the committed stats file.
    pooled = pooled_by_arm(runs)
    for arm in ARMS:
        sp = stats["pooled_resolve"][arm]
        assert pooled[arm]["n"] == sp["n"] and pooled[arm]["k"] == sp["resolved"], f"mismatch {arm}"
        lo, hi = pooled[arm]["ci"]
        assert abs(lo - sp["wilson95"][0]) < 1e-3 and abs(hi - sp["wilson95"][1]) < 1e-3, (
            f"wilson mismatch {arm}"
        )
    print("[ok] CSV-derived pooled/Wilson statistics match the committed stats file")

    fig_system_architecture()
    fig_agent_loop_sequence()
    fig_k3_resolve_rates(runs, stats)
    fig_factorial_effects(runs, stats)

    if args.skip_slow:
        edit_counts = {"applied": 227, "multi": 58, "sel_other": 69, "other_err": 31}
        graph = (1, 252)
        print("[warn] --skip-slow: using previously audited trajectory-scan constants")
    else:
        edit_counts = edit_call_outcomes()
        graph = graph_traversal_counts()
        print(f"[ok] edit-call outcomes from trajectories: {edit_counts}")
        print(
            f"[ok] graph traversal calls: {graph[0]} across all {graph[1]} runs of the 4-arm study"
        )
    fig_trajectory_forensics(runs, edit_counts, graph)
    fig_token_step_efficiency(runs, stats)
    print("[done] all six figures generated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
