"""Hand-oracle tests for ``benchmarks.eval.stats`` (AGENTS.md §6.4).

Every expected value below is derived independently from textbook
definitions, never from the implementation under test:

* exact McNemar = two-sided binomial tail on the discordant count,
  ``p = min(1, 2 * sum_{j <= min(b,c)} C(m,j)/2^m)``;
* Cochran (1952) Q = ``k(k-1) * sum_j (X_j - N/k)^2 / sum_i X_i (k - X_i)``
  with chi-square df = k-1;
* within-subject 2x2 RM-ANOVA cell-means decomposition with
  F = (SS_factor / df) / (SS_residual / 3(n-1)) and
  ``p = scipy.stats.f.sf`` (``p = 1.0`` when SS_factor = 0;
  ``p = 0.0`` when SS_residual = 0 and SS_factor > 0, i.e. F = inf);
* Benjamini-Hochberg (1995) step-up: ``p_adj_(i) = min_{j>=i} p_(j) * m/j``;
* Wilson (1927) score interval;
* paired t: two-sided p = ``F.sf(t^2, 1, n-1)`` (t^2 ~ F(1, df)),
  d_z = mean(diff) / std(diff), and Cliff's delta.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from benchmarks.eval.stats import (
    PAIR_CONTRASTS,
    benjamini_hochberg,
    cliffs_delta,
    cochran_q,
    compute_statistics_report,
    factorial_effects,
    format_markdown_report,
    mcnemar_exact,
    paired_t_test,
    rm_anova_2x2,
    wilcoxon_signed_rank,
    wilson_ci,
)
from scipy import stats

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
FINAL1_RESULTS = WORKSPACE_ROOT / "benchmarks" / "results" / "final1_dual_tool_factorial.json"

# A minimal but complete 3-instance x 4-arm payload for structural checks.
SAMPLE_PAYLOAD: dict[str, Any] = {
    "bridge_contract": "dual-tool-v2",
    "model": "test-model",
    "instances": [
        {
            "instance_id": f"inst-{i}",
            "arms": {
                "A1_react": {
                    "grade": {"resolved": 1},
                    "wall_s": 10.0 + i,
                    "editor_telemetry": {},
                },
                "A5_context": {
                    "grade": {"resolved": 1},
                    "wall_s": 12.0 + i,
                    "editor_telemetry": {},
                },
                "A3_edit": {
                    "grade": {"resolved": 0},
                    "wall_s": 14.0 + i,
                    "editor_telemetry": {},
                },
                "A7_patchwork": {
                    "grade": {"resolved": 1 if i == 0 else 0},
                    "wall_s": 16.0 + i,
                    "editor_telemetry": {
                        "view_summaries": 1,
                        "view_unit_expansions": 2,
                        "boundary_rejections": 3,
                        "finish_length_hits": 4,
                        "bash_tracked_edits_count": 5,
                    },
                },
            },
        }
        for i in range(3)
    ],
}


# ---------------------------------------------------------------------------
# Exact McNemar
# ---------------------------------------------------------------------------


def test_mcnemar_exact_binomial_tail_b6_c0() -> None:
    """(b=6, c=0): p = 2 * 0.5^6 = 0.03125 (the only mass at or below P(0))."""
    pairs = [(1, 0)] * 6
    result = mcnemar_exact(pairs)
    assert result["n_pairs"] == 6
    assert (result["n_11"], result["n_10"], result["n_01"], result["n_00"]) == (0, 6, 0, 0)
    assert result["p_value"] == pytest.approx(0.03125)
    assert result["discordant_or"] == math.inf


def test_mcnemar_all_concordant_returns_one() -> None:
    """(b=0, c=0): m = 0, the test is undefined and p = 1.0."""
    result = mcnemar_exact([(1, 1)] * 4 + [(0, 0)] * 2)
    assert result["n_11"] == 4
    assert result["n_00"] == 2
    assert result["p_value"] == 1.0
    assert result["discordant_or"] == 1.0


def test_mcnemar_two_tail_matches_binomtest() -> None:
    """(b=5, c=1): m=6, two-sided binomial tail = 2*(1/64 + 6/64) = 0.21875."""
    pairs = [(1, 0)] * 5 + [(0, 1)]
    result = mcnemar_exact(pairs)
    assert result["p_value"] == pytest.approx(0.21875)
    # Independent oracle: scipy's exact two-sided binomial test on (min, m).
    assert result["p_value"] == pytest.approx(
        stats.binomtest(1, 6, 0.5, alternative="two-sided").pvalue
    )
    assert result["discordant_or"] == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# Cochran's Q
# ---------------------------------------------------------------------------


def test_cochran_q_hand_checked_matrix() -> None:
    """4 subjects x 4 treatments; column totals (2,2,3,2), row totals
    (2,2,3,2), N = 9.
    Q = 4*3 * ((2-9/4)^2 + (2-9/4)^2 + (3-9/4)^2 + (2-9/4)^2) / 15 = 2.7/4.5 = 0.6
    p = chi2.sf(0.6, 3) = 0.8964323733."""
    pairs = [(1, 1, 0, 0), (1, 0, 1, 0), (0, 1, 1, 1), (0, 0, 1, 1)]
    result = cochran_q(pairs)
    assert result["n_subjects"] == 4
    assert result["k"] == 4
    assert result["df"] == 3
    assert result["Q_stat"] == pytest.approx(0.6)
    assert result["p_value"] == pytest.approx(stats.chi2.sf(0.6, 3), rel=1e-12)


def test_cochran_q_degenerate_all_equal_arms() -> None:
    """All subjects fully concordant => denominator 0 => Q = 0.0, p = 1.0."""
    pairs = [(1, 1, 1, 1)] * 2 + [(0, 0, 0, 0)]
    result = cochran_q(pairs)
    assert result["Q_stat"] == 0.0
    assert result["p_value"] == 1.0
    assert result["df"] == 3


# ---------------------------------------------------------------------------
# Within-instance 2x2 RM-ANOVA (hand-checked F statistics)
# ---------------------------------------------------------------------------


def test_rm_anova_pure_r_effect() -> None:
    """R=1 cells (indices 1,3) +1: SS_R = 2, SS_res = 0 => F_R = inf,
    p = 0.0; E and R x E exactly zero (F = 0, p = 1.0)."""
    result = rm_anova_2x2([(0.0, 1.0, 0.0, 1.0)] * 2)
    assert result["ss"]["R"] == pytest.approx(2.0)
    assert result["ss"]["E"] == pytest.approx(0.0)
    assert result["ss"]["RE"] == pytest.approx(0.0)
    assert result["ss"]["residual"] == pytest.approx(0.0)
    assert result["df_residual"] == 3
    assert result["R"]["F"] == math.inf
    assert result["R"]["p"] == 0.0
    assert result["E"]["F"] == 0.0
    assert result["E"]["p"] == 1.0
    assert result["RE"]["F"] == 0.0
    assert result["RE"]["p"] == 1.0
    assert result["R"]["eta_p2"] == pytest.approx(1.0)


def test_rm_anova_pure_e_effect() -> None:
    """E=1 cells (indices 2,3) +1: SS_E = 2, SS_res = 0 => F_E = inf,
    p = 0.0; R and R x E exactly zero (F = 0, p = 1.0)."""
    result = rm_anova_2x2([(0.0, 0.0, 1.0, 1.0)] * 2)
    assert result["ss"]["E"] == pytest.approx(2.0)
    assert result["ss"]["R"] == pytest.approx(0.0)
    assert result["ss"]["RE"] == pytest.approx(0.0)
    assert result["ss"]["residual"] == pytest.approx(0.0)
    assert result["R"]["F"] == 0.0
    assert result["R"]["p"] == 1.0
    assert result["E"]["F"] == math.inf
    assert result["E"]["p"] == 0.0
    assert result["RE"]["F"] == 0.0
    assert result["RE"]["p"] == 1.0


def test_rm_anova_pure_interaction() -> None:
    """y = (0,1,1,0) (checkerboard): SS_RE = 2, SS_res = 0 => F_RE = inf,
    p = 0.0; R and E exactly zero (F = 0, p = 1.0)."""
    result = rm_anova_2x2([(0.0, 1.0, 1.0, 0.0)] * 2)
    assert result["ss"]["RE"] == pytest.approx(2.0)
    assert result["ss"]["R"] == pytest.approx(0.0)
    assert result["ss"]["E"] == pytest.approx(0.0)
    assert result["ss"]["residual"] == pytest.approx(0.0)
    assert result["R"]["F"] == 0.0
    assert result["R"]["p"] == 1.0
    assert result["E"]["F"] == 0.0
    assert result["E"]["p"] == 1.0
    assert result["RE"]["F"] == math.inf
    assert result["RE"]["p"] == 0.0
    assert result["RE"]["eta_p2"] == pytest.approx(1.0)


def test_rm_anova_mixed_case_exact_f() -> None:
    """3 subjects: two all-zero, one (0,2,0,4) = 2*R*E. Hand: grand = 1/2;
    SS_total = 17; SS_subject = 6; cell means (0, 2/3, 0, 4/3) =>
    SS_cells = 11/3; SS_R = 3; SS_E = SS_RE = 1/3; SS_res = 22/3 (df 6,
    MS_res = 22/18 = 11/9).
    F_R = SS_R/MS_res = 3 / (11/9) = 27/11; F_E = F_RE = (1/3) / (11/9) = 3/11;
    eta_p2: R = 3/17, E = RE = (1/3)/17 = 1/51."""
    result = rm_anova_2x2([(0.0, 0.0, 0.0, 0.0)] * 2 + [(0.0, 2.0, 0.0, 4.0)])
    assert result["ss"]["total"] == pytest.approx(17.0)
    assert result["ss"]["subject"] == pytest.approx(6.0)
    assert result["ss"]["residual"] == pytest.approx(22.0 / 3.0)
    assert result["ss"]["R"] == pytest.approx(3.0)
    assert result["ss"]["E"] == pytest.approx(1.0 / 3.0)
    assert result["ss"]["RE"] == pytest.approx(1.0 / 3.0)
    assert result["df_residual"] == 6
    assert result["R"]["F"] == pytest.approx(27.0 / 11.0, rel=1e-12)
    assert result["R"]["p"] == pytest.approx(stats.f.sf(27.0 / 11.0, 1, 6), rel=1e-12)
    assert result["E"]["F"] == pytest.approx(3.0 / 11.0, rel=1e-12)
    assert result["RE"]["F"] == pytest.approx(3.0 / 11.0, rel=1e-12)
    for factor in ("E", "RE"):
        assert result[factor]["p"] == pytest.approx(stats.f.sf(3.0 / 11.0, 1, 6), rel=1e-12)
        assert result[factor]["eta_p2"] == pytest.approx(1.0 / 51.0, rel=1e-12)
    assert result["R"]["eta_p2"] == pytest.approx(3.0 / 17.0, rel=1e-12)


# ---------------------------------------------------------------------------
# Benjamini-Hochberg step-up
# ---------------------------------------------------------------------------


def test_bh_fdr_exact_step_up_oracle() -> None:
    """[0.01, 0.04, 0.03, 0.20] -> step-up [0.04, 0.0533..., 0.0533..., 0.20]
    (values 0.04 and 0.0533... both appear twice, 0.06 is suppressed)."""
    adj = benjamini_hochberg([0.01, 0.04, 0.03, 0.20])
    assert adj[0] == pytest.approx(0.04)
    assert adj[1] == pytest.approx(0.05333333333333333)
    assert adj[2] == pytest.approx(0.05333333333333333)
    assert adj[3] == pytest.approx(0.20)
    # Monotonicity of the ordered adjusted values.
    ordered = sorted(adj)
    assert all(a <= b for a, b in zip(ordered, ordered[1:], strict=False))


# ---------------------------------------------------------------------------
# Wilson score CI + paired tests (hand oracles)
# ---------------------------------------------------------------------------


def test_wilson_ci_seven_of_ten() -> None:
    z = 1.959963984540054
    n, k = 10, 7
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    interval = wilson_ci(k, n)
    assert interval is not None
    lo, hi = interval
    assert lo == pytest.approx(center - half, rel=1e-12)
    assert hi == pytest.approx(center + half, rel=1e-12)
    assert lo == pytest.approx(0.3967781475)
    assert hi == pytest.approx(0.8922087326)


def test_paired_t_hand_oracle() -> None:
    """x=[1,2,3,4], y=[1.5,2.5,2,5]: d=(-0.5,-0.5,1,-1),
    mean_d=-0.25, sd_d=sqrt(3/4); t = mean_d/(sd_d/sqrt(4)) = -1/sqrt(3)
    = -0.5773502692; two-sided p = F.sf(t^2, 1, 3) = F.sf(1/3, 1, 3);
    d_z = mean_d / sd_d = -0.25/sqrt(0.75) = -0.2886751346."""
    result = paired_t_test([1.0, 2.0, 3.0, 4.0], [1.5, 2.5, 2.0, 5.0])
    assert result["t_stat"] == pytest.approx(-1.0 / math.sqrt(3.0), rel=1e-12)
    assert result["df"] == 3
    assert result["p_value"] == pytest.approx(stats.f.sf(1.0 / 3.0, 1, 3), rel=1e-12)
    # d_z = mean(d) / sd(d).
    assert result["d_z"] == pytest.approx(-0.25 / math.sqrt(0.75), rel=1e-12)


def test_paired_t_zero_variance_is_null() -> None:
    """Constant differences: var = 0 => t = 0, p = 1 (null holds trivially)."""
    result = paired_t_test([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    assert result["t_stat"] == 0.0
    assert result["p_value"] == 1.0
    assert result["d_z"] == 0.0


def test_wilcoxon_matches_scipy_oracle() -> None:
    """Tied-difference case: scipy returns p = 0.25 for these samples."""
    result = wilcoxon_signed_rank([1.0, 2.0, 2.0, 4.0], [2.0, 2.0, 3.0, 5.0])
    assert result["p_value"] == pytest.approx(0.25)


def test_cliffs_delta_hand_oracle() -> None:
    """x=[1,2,3,4] vs y=[2,3,4,5]: hand count gives 3 wins, 10 losses,
    3 ties out of 16 comparisons => delta = (3 - 10) / 16 = -7/16."""
    assert cliffs_delta([1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]) == pytest.approx(-7.0 / 16.0)
    assert cliffs_delta([2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0]) == pytest.approx(7.0 / 16.0)


# ---------------------------------------------------------------------------
# Montgomery effects (cell means)
# ---------------------------------------------------------------------------


def test_factorial_effects_hand_values() -> None:
    """Cell means A1=1, A5=3, A3=2, A7=4:
    delta_R = (2 + 2)/2 = 2, delta_E = (1 + 1)/2 = 1, did_RE = 0, delta_RE = 0,
    joint_vs_A1 = 3."""
    effects = factorial_effects(
        {"A1_react": 1.0, "A5_context": 3.0, "A3_edit": 2.0, "A7_patchwork": 4.0}
    )
    assert effects["delta_R"] == pytest.approx(2.0)
    assert effects["delta_E"] == pytest.approx(1.0)
    assert effects["did_RE"] == pytest.approx(0.0)
    assert effects["delta_RE"] == pytest.approx(0.0)
    assert effects["simple_R_at_E0"] == pytest.approx(2.0)
    assert effects["simple_R_at_E1"] == pytest.approx(2.0)
    assert effects["simple_E_at_R0"] == pytest.approx(1.0)
    assert effects["simple_E_at_R1"] == pytest.approx(1.0)
    assert effects["joint_vs_A1"] == pytest.approx(3.0)


# ---------------------------------------------------------------------------
# End-to-end: sample payload, reproducibility, CLI, real dataset
# ---------------------------------------------------------------------------


def test_report_structure_and_additive_telemetry() -> None:
    report = compute_statistics_report(SAMPLE_PAYLOAD, bootstrap_iters=200, seed=42)
    assert report["n_instances"] == 3
    assert set(report["arms"]) == {
        "A1_react",
        "A5_context",
        "A3_edit",
        "A7_patchwork",
    }
    a7 = report["arm_summary"]["A7_patchwork"]
    assert a7["n"] == 3
    assert a7["resolved_count"] == 1
    assert a7["resolve_rate"] == pytest.approx(1 / 3)
    assert a7["telemetry"]["view_summaries"] == 3
    assert a7["telemetry"]["view_unit_expansions"] == 6
    assert a7["telemetry"]["boundary_rejections"] == 9
    assert a7["telemetry"]["finish_length_hits"] == 12
    assert a7["telemetry"]["bash_tracked_edits_count"] == 15
    # Literal arms never saw the additive counters.
    assert report["arm_summary"]["A1_react"]["telemetry"]["view_summaries"] == 0
    # Binary tests cover all six contrasts plus Cochran's Q.
    assert set(report["binary_matched_tests"]["mcnemar"]) == {
        f"{a}_vs_{b}" for a, b in PAIR_CONTRASTS
    }
    q = report["binary_matched_tests"]["cochran_q"]
    assert q["n_subjects"] == 3
    assert q["df"] == 3
    # ANOVA and continuous blocks exist for every matched metric.
    for metric in (
        "f2p_pass_rate",
        "total_tokens",
        "completion_tokens",
        "reasoning_tokens",
        "turns",
        "wall_s",
    ):
        assert metric in report["anova_2x2"]
        assert metric in report["continuous_matched_tests"]
    # Bootstrap CIs are well-formed (lo <= hi).
    for _metric, block in report["factorial_effects"].items():
        assert block["bootstrap"]["meta"]["seed"] == 42
        for key, entry in block["bootstrap"].items():
            if key == "meta":
                continue
            ci = entry["ci95"]
            if ci is not None:
                assert ci[0] <= ci[1]


def test_bootstrap_reproducible_same_seed() -> None:
    first = compute_statistics_report(SAMPLE_PAYLOAD, bootstrap_iters=500, seed=42)
    second = compute_statistics_report(SAMPLE_PAYLOAD, bootstrap_iters=500, seed=42)
    assert json.dumps(first["factorial_effects"], sort_keys=True) == json.dumps(
        second["factorial_effects"], sort_keys=True
    )
    # A different seed produces a different draw (with overwhelming probability).
    other = compute_statistics_report(SAMPLE_PAYLOAD, bootstrap_iters=500, seed=7)
    assert json.dumps(first["factorial_effects"]) != json.dumps(other["factorial_effects"])


def test_format_markdown_sections_and_table_shape() -> None:
    report = compute_statistics_report(SAMPLE_PAYLOAD, bootstrap_iters=50, seed=42)
    text = format_markdown_report(report)
    for heading in (
        "Arm Summary",
        "M3 Telemetry & Fairness Audit",
        "Montgomery 2×2 Factorial Effects",
        "McNemar",
        "Cochran's Q",
        "Repeated-Measures ANOVA",
        "Paired Contrasts",
    ):
        assert heading in text
    # Every table's second line is a valid separator row (dashes only).
    lines = [line for line in text.splitlines() if line.startswith("|")]
    separators = [line for line in lines if set(line.strip().strip("|").split("|")) <= {"---"}]
    # One table per single-table section (Arm Summary, M3 Telemetry, Factorial
    # Effects, McNemar, ANOVA) plus one table per matched metric under
    # "Paired Contrasts".
    assert len(separators) == 5 + len(report["continuous_matched_tests"])
    # The full report renders to non-trivial length.
    assert len(text) > 2000


@pytest.mark.skipif(not FINAL1_RESULTS.is_file(), reason="final1 dataset not present")
def test_cli_smoke_on_final1_dataset(tmp_path: Path) -> None:
    """``python -m benchmarks.eval.stats`` on the real dataset: valid JSON,
    non-empty markdown, all sections rendered."""
    out_json = tmp_path / "stats.json"
    out_md = tmp_path / "report.md"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "benchmarks.eval.stats",
            str(FINAL1_RESULTS),
            "--out",
            str(out_json),
            "--md",
            str(out_md),
            "--bootstrap-iters",
            "1000",
            "--seed",
            "42",
        ],
        cwd=WORKSPACE_ROOT,
        env={"PYTHONPATH": str(WORKSPACE_ROOT), "TMPDIR": "/tmp", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert proc.returncode == 0, f"stderr: {proc.stderr[-2000:]}"
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["n_instances"] == 12
    assert set(payload["arm_summary"]) == {"A1_react", "A5_context", "A3_edit", "A7_patchwork"}
    assert all(
        entry["n_boot"] == 1000
        for metric in payload["factorial_effects"].values()
        for key, entry in metric["bootstrap"].items()
        if key != "meta" and entry["ci95"] is not None
    )
    md_text = out_md.read_text(encoding="utf-8")
    assert len(md_text) > 500
    for heading in (
        "Arm Summary",
        "M3 Telemetry & Fairness Audit",
        "Montgomery 2×2 Factorial Effects",
        "McNemar",
        "Cochran's Q",
        "Repeated-Measures ANOVA",
        "Paired Contrasts",
    ):
        assert heading in md_text
