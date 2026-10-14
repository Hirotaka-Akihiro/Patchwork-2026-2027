"""Tests for :mod:`patchwork.evalcorpus.metrics` (slice R1a).

Covers:
* per-instance metrics (``file_at_k``, ``reciprocal_rank``, ``average_precision``)
  on hand-computable rankings (tie-free rankings; M2 emits strict orderings);
* ``aggregate_metrics`` bootstrap CI: seeded-determinism (stable across runs)
  and containment of the mean on a well-behaved mixed input;
* **Monte-Carlo validation of every analytical random baseline** — the
  closed-form provenance test: ~20k simulated random rankings per synthetic
  (n, m, r) configuration must land within a documented tolerance (5 sample
  standard errors of the simulated mean) of the analytic value;
* degenerate single-gold special cases where the pre-registered short-forms
  must hold exactly (``k/n`` for file, ``H_m/m`` for MRR, ``r/m`` for MAP);
* bootstrap-of-a-constant sanity (CI collapses to the constant);
* ``write_metrics_md`` as-is table output.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pytest

from patchwork.evalcorpus import metrics as em

MC_SEED = 20261010
MC_N = 20_000
MC_TOL_SE = 5.0  # max allowed deviation, in sample standard-error units


def _harmonic(n: int) -> float:
    return sum(1.0 / i for i in range(1, n + 1))


# ---------------------------------------------------------------------------
# Per-instance metrics — hand-computable cases
# ---------------------------------------------------------------------------


class TestFileAtK:
    def test_hit_at_k1(self) -> None:
        assert em.file_at_k(["a", "b", "c"], {"b"}, 1) == 0.0
        assert em.file_at_k(["a", "b", "c"], {"a"}, 1) == 1.0

    def test_hit_in_top10_window(self) -> None:
        ranked = [f"f{i}" for i in range(1, 13)]
        assert em.file_at_k(ranked, {"f3"}, 1) == 0.0
        assert em.file_at_k(ranked, {"f3"}, 10) == 1.0

    def test_k_larger_than_list(self) -> None:
        assert em.file_at_k(["a"], {"a"}, 10) == 1.0

    def test_no_hit_is_zero(self) -> None:
        ranked = ["a", "b", "c"]
        assert em.file_at_k(ranked, {"x"}, 10) == 0.0
        assert em.file_at_k(ranked, set(), 10) == 0.0

    def test_k_zero_is_zero(self) -> None:
        assert em.file_at_k(["a"], {"a"}, 0) == 0.0

    def test_multi_gold_any_match(self) -> None:
        assert em.file_at_k(["x", "y", "z"], {"y", "w"}, 2) == 1.0  # y in top2
        assert em.file_at_k(["x", "y", "z"], {"z", "w"}, 2) == 0.0  # only 3rd


class TestReciprocalRank:
    def test_exact_ranks(self) -> None:
        ranked = ["a", "b", "c", "d"]
        assert em.reciprocal_rank(ranked, {"a"}) == pytest.approx(1.0)
        assert em.reciprocal_rank(ranked, {"b"}) == pytest.approx(0.5)
        assert em.reciprocal_rank(ranked, {"c"}) == pytest.approx(1.0 / 3.0)
        assert em.reciprocal_rank(ranked, {"d"}) == pytest.approx(0.25)

    def test_first_hit_wins(self) -> None:
        assert em.reciprocal_rank(["a", "b", "c"], {"c", "b"}) == pytest.approx(0.5)

    def test_no_hit_is_zero(self) -> None:
        assert em.reciprocal_rank(["a", "b"], {"z"}) == 0.0
        assert em.reciprocal_rank(["a", "b"], set()) == 0.0

    def test_empty_ranked_is_zero(self) -> None:
        assert em.reciprocal_rank([], {"a"}) == 0.0


class TestAveragePrecision:
    def test_exact_ap(self) -> None:
        # gold {b, d}: ranks 2, 4 -> precision at 2 is 1/2, at 4 is 2/4
        # -> AP = (1/2 + 2/4) / 2 = 0.5
        assert em.average_precision(["a", "b", "c", "d"], {"b", "d"}) == pytest.approx(0.5)

    def test_single_gold(self) -> None:
        assert em.average_precision(["a", "b", "c"], {"c"}) == pytest.approx(1.0 / 3.0)

    def test_first_position(self) -> None:
        assert em.average_precision(["a", "b"], {"a", "b"}) == pytest.approx(1.0)

    def test_no_hit_is_zero(self) -> None:
        assert em.average_precision(["a", "b"], {"z"}) == 0.0
        assert em.average_precision(["a", "b"], set()) == 0.0

    def test_empty_ranked_is_zero(self) -> None:
        assert em.average_precision([], {"a"}) == 0.0


# ---------------------------------------------------------------------------
# Aggregation + bootstrap CI
# ---------------------------------------------------------------------------

_MIXED_VALUES = [0.0, 1.0, 0.5, 0.0, 1.0, 0.5, 0.0, 1.0, 1.0, 0.5, 1.0, 0.0]


class TestAggregateMetrics:
    def test_mean_is_arithmetic_mean(self) -> None:
        agg = em.aggregate_metrics([1.0, 0.0, 0.5])
        assert agg.point == pytest.approx(0.5)
        assert agg.n == 3

    def test_bootstrap_is_deterministic(self) -> None:
        # Seeded bootstrap: identical input must produce bit-identical CIs.
        a1 = em.aggregate_metrics(_MIXED_VALUES)
        a2 = em.aggregate_metrics(list(_MIXED_VALUES))
        assert a1.point == a2.point
        assert a1.ci_low == a2.ci_low
        assert a1.ci_high == a2.ci_high

    def test_ci_contains_mean(self) -> None:
        agg = em.aggregate_metrics(_MIXED_VALUES)
        assert agg.ci_low <= agg.point <= agg.ci_high

    def test_bootstrap_of_constant_is_that_constant(self) -> None:
        agg = em.aggregate_metrics([0.25] * 7)
        assert agg.point == pytest.approx(0.25)
        assert agg.ci_low == pytest.approx(0.25)
        assert agg.ci_high == pytest.approx(0.25)

    def test_pre_registered_constants(self) -> None:
        assert em.N_BOOT == 1000
        assert em.BOOTSTRAP_SEED == 42
        agg = em.aggregate_metrics([0.0, 1.0])
        assert (agg.n_boot, agg.seed) == (1000, 42)

    def test_empty_is_zero(self) -> None:
        agg = em.aggregate_metrics([])
        assert (agg.n, agg.point, agg.ci_low, agg.ci_high) == (0, 0.0, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Monte-Carlo validation of the analytical random baselines
# (closed-form provenance). Each simulator draws full random permutations
# (without replacement) of the candidate set, exactly the baseline model.
# ---------------------------------------------------------------------------


def _mc_file_at_k(n: int, g: int, k: int) -> float:
    """Simulated mean hit@k over random permutations (1 if any top-k is gold)."""
    rng = random.Random(MC_SEED)
    hits = 0
    for _ in range(MC_N):
        gold = set(rng.sample(range(n), g))
        ranked = rng.sample(range(n), n)
        hits += 1 if any(x in gold for x in ranked[:k]) else 0
    return hits / MC_N


def _mc_mrr(m: int, r: int) -> float:
    """Simulated mean 1/(1-based rank of first gold) over random permutations."""
    rng = random.Random(MC_SEED)
    total = 0.0
    for _ in range(MC_N):
        gold = set(rng.sample(range(m), r))
        ranked = rng.sample(range(m), m)
        first = next(i for i in range(m) if ranked[i] in gold)
        total += 1.0 / (first + 1)
    return total / MC_N


def _mc_map(m: int, r: int) -> float:
    """Simulated standard AP (precision at hits, averaged over hits) over permutations."""
    rng = random.Random(MC_SEED)
    total = 0.0
    for _ in range(MC_N):
        gold = set(rng.sample(range(m), r))
        ranked = rng.sample(range(m), m)
        hits = 0
        ap = 0.0
        for i in range(m):
            if ranked[i] in gold:
                hits += 1
                ap += hits / (i + 1)
        total += ap / r
    return total / MC_N


def _check_within_tol(sim: float, analytic: float, label: str) -> None:
    """Assert |sim - analytic| <= 5 standard errors of the simulated mean."""
    se = math.sqrt(sim * (1.0 - sim) / MC_N)
    assert abs(sim - analytic) <= MC_TOL_SE * se, (label, sim, analytic, se)


class TestBaselineMonteCarlo:
    def test_file_at_k_closed_form(self) -> None:
        # (n, g, k): includes multi-gold (ledger has 2-3 gold files) and the
        # degenerate g=1 case where the pre-registered k/n must hold.
        for n, g, k in [(1000, 2, 10), (200, 5, 10), (1000, 1, 10), (50, 3, 10)]:
            analytic = em.random_file_at_k(n, g, k)
            sim = _mc_file_at_k(n, g, k)
            _check_within_tol(sim, analytic, f"file n={n} g={g} k={k}")

    def test_mrr_closed_form(self) -> None:
        # (m, r): includes multi-gold (ledger has 2-7 gold functions) and the
        # degenerate r=1 case where H_m/m must hold.
        for m, r in [(100, 2), (50, 7), (100, 1), (200, 5)]:
            analytic = em.random_mrr(m, r)
            sim = _mc_mrr(m, r)
            _check_within_tol(sim, analytic, f"mrr m={m} r={r}")

    def test_map_closed_form(self) -> None:
        for m, r in [(100, 2), (50, 7), (100, 1), (200, 5)]:
            analytic = em.random_map(m, r)
            sim = _mc_map(m, r)
            _check_within_tol(sim, analytic, f"map m={m} r={r}")

    def test_pre_registered_short_forms_in_degenerate_cases(self) -> None:
        # The pre-registered short-forms are the single-gold special cases
        # where they hold: file k/n (g=1), MRR H_m/m (r=1). The MAP r/m
        # short form holds only for m=1; for r=1 the correct value is H_m/m.
        assert em.random_file_at_k(1000, 1, 10) == pytest.approx(10 / 1000)
        assert em.random_mrr(100, 1) == pytest.approx(_harmonic(100) / 100)
        assert em.random_map(100, 1) == pytest.approx(_harmonic(100) / 100)
        assert em.random_map(1, 1) == pytest.approx(1.0)  # r/m degenerate case
        # ...and the short forms must NOT coincide with the general forms
        # for g, r > 1:
        assert em.random_file_at_k(1000, 2, 10) != pytest.approx(10 / 1000, abs=1e-4)
        assert em.random_mrr(100, 2) != pytest.approx(_harmonic(100) / 100, abs=1e-4)
        assert em.random_map(100, 2) != pytest.approx(2 / 100, abs=1e-4)

    def test_baseline_guards(self) -> None:
        with pytest.raises(ValueError):
            em.random_file_at_k(5, 6, 3)  # g > n
        with pytest.raises(ValueError):
            em.random_file_at_k(5, 1, 0)  # k < 1
        with pytest.raises(ValueError):
            em.random_mrr(3, 5)  # r > m
        with pytest.raises(ValueError):
            em.random_map(5, 6)  # r > m


class TestRandomBaselines:
    def test_means_over_instances(self) -> None:
        instances = [
            {"n_files": 1000, "g_files": 2, "m_functions": 50, "r_functions": 2},
            {"n_files": 2000, "g_files": 5, "m_functions": 100, "r_functions": 5},
        ]
        out = em.random_baselines(instances)
        assert set(out) == {"file_at_k", "func_mrr", "func_map"}
        assert out["file_at_k"]["k"] == 10
        assert out["file_at_k"]["value"] == pytest.approx(
            (em.random_file_at_k(1000, 2, 10) + em.random_file_at_k(2000, 5, 10)) / 2
        )
        assert out["func_mrr"]["value"] == pytest.approx(
            (em.random_mrr(50, 2) + em.random_mrr(100, 5)) / 2
        )
        assert out["func_map"]["value"] == pytest.approx(
            (em.random_map(50, 2) + em.random_map(100, 5)) / 2
        )

    def test_g_files_defaults_to_one(self) -> None:
        out = em.random_baselines([{"n_files": 1000, "m_functions": 50, "r_functions": 2}])
        assert out["file_at_k"]["value"] == pytest.approx(em.random_file_at_k(1000, 1, 10))

    def test_empty_is_none(self) -> None:
        assert em.random_baselines([]) == {}


# ---------------------------------------------------------------------------
# write_metrics_md
# ---------------------------------------------------------------------------


class TestWriteMetricsMd:
    def test_as_is_table(self, tmp_path: Path) -> None:
        report = em.MetricsReport(
            n_instances=3,
            file_at_1=em.aggregate_metrics([1.0, 0.0, 1.0]),
            file_at_10=em.aggregate_metrics([1.0, 1.0, 0.0]),
            func_mrr=em.aggregate_metrics([0.5, 0.25, 0.0]),
            func_map=em.aggregate_metrics([0.4, 0.2, 0.1]),
            random_baselines=em.random_baselines(
                [{"n_files": 1000, "g_files": 2, "m_functions": 50, "r_functions": 2}]
            ),
        )
        out = tmp_path / "metrics.md"
        em.write_metrics_md(report, out)
        text = out.read_text()
        assert "| Metric | Value | 95% CI | Random baseline |" in text
        assert "| n_instances | 3 | | |" in text
        assert "| file_at_10 |" in text
        assert "| func_mrr |" in text
        assert "| func_map |" in text
        # numeric values appear as-is, one row per metric, no narrative
        for row in text.splitlines():
            if row.startswith("| file_at_1 |"):
                cells = [c.strip() for c in row.split("|") if c.strip() != ""]
                assert len(cells) == 4  # metric, value, CI, baseline
                # .6f: exactly six digits after the decimal point
                assert cells[1].split(".")[-1] and len(cells[1].split(".")[1]) == 6
                float(cells[1])
        non_table = [
            ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("|")
        ]
        assert not non_table

    def test_without_baselines(self, tmp_path: Path) -> None:
        report = em.MetricsReport(
            n_instances=2,
            file_at_1=em.aggregate_metrics([1.0, 0.0]),
            file_at_10=em.aggregate_metrics([1.0, 0.0]),
            func_mrr=em.aggregate_metrics([0.5, 0.5]),
            func_map=em.aggregate_metrics([0.3, 0.3]),
            random_baselines={},
        )
        out = tmp_path / "m2.md"
        em.write_metrics_md(report, out)
        text = out.read_text()
        assert "| file_at_1 |" in text
        assert "None" not in text  # absent baselines are rendered "-", not literal
