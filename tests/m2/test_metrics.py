"""M2 metrics: boundary coverage for :func:`patchwork.m2_retrieval.metrics.bootstrap_ci`.

Single-concern slice: the percentile-bootstrap CI helper only. All tests
assert observable behavior (returned bounds, ordering, degenerate-collapse)
and use fixed seeds for determinism.
"""

from __future__ import annotations

import random

from patchwork.m2_retrieval.metrics import bootstrap_ci


def test_single_value_collapses_ci_to_that_value() -> None:
    """n=1: the bootstrap distribution is a point mass; CI must collapse.

    With one value, every resample is that value, so ``lo == hi == value``
    and no exception is raised (the n==0 early return does not apply).
    """
    res = bootstrap_ci([0.7], n_boot=200, ci=0.95, seed=42)
    assert res.lo == 0.7
    assert res.hi == 0.7
    assert res.point == 0.7
    assert res.n_samples == 1
    assert res.n_boot == 200


def test_all_identical_values_collapse_ci() -> None:
    """Degenerate distribution: resampling identical values yields a point mass."""
    values = [0.3] * 5
    res = bootstrap_ci(values, n_boot=500, ci=0.95, seed=7)
    assert res.lo == 0.3
    assert res.hi == 0.3
    assert res.point == 0.3


def test_small_n_bounds_respect_unit_interval_semantics() -> None:
    """[0.0, 1.0] resampled with replacement: means lie in [0, 1], and
    the unit-interval semantics are preserved: 0 <= lo <= point <= hi <= 1.
    """
    values = [0.0, 1.0]
    res = bootstrap_ci(values, n_boot=2000, ci=0.95, seed=42)
    assert res.lo <= res.point <= res.hi
    assert 0.0 <= res.lo
    assert res.hi <= 1.0


def test_lower_ci_nested_in_higher_ci_same_data() -> None:
    """Nesting property: with the same data and seed, the 0.50 interval
    (percentile indices 250..749) must be nested within the 0.95 interval
    (indices 25..974) of the identical sorted bootstrap-mean sequence.
    """
    values = [1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0]
    wider = bootstrap_ci(values, n_boot=1000, ci=0.95, seed=42)
    narrower = bootstrap_ci(values, n_boot=1000, ci=0.50, seed=42)
    assert wider.lo <= narrower.lo
    assert narrower.hi <= wider.hi


def test_percentile_extremes_stay_within_sample_range() -> None:
    """Mostly-min distribution: 19 zeros and one 1.0.

    The 2.5th percentile of bootstrap means lands on the smallest resample
    mean (all zeros → 0.0), exercising the lower extreme of the percentile
    index path; the 97.5th percentile is a small positive mean. Both bounds
    must remain within the sample's [min, max] = [0.0, 1.0].
    """
    values = [0.0] * 19 + [1.0]
    res = bootstrap_ci(values, n_boot=1000, ci=0.95, seed=42)
    sample_min = min(values)
    sample_max = max(values)
    assert res.lo == sample_min, "lower bound lands on the extreme order statistic"
    assert sample_min <= res.lo <= res.hi <= sample_max


def test_tiny_n_boot_clamps_lo_index_to_zero() -> None:
    """Very small n_boot with ci=0.95: int(alpha * n_boot) == 0, so the
    lower bound is the first (minimum) bootstrap mean. The clamp
    ``max(0, lo_idx)`` must keep bounds valid and within sample range.
    """
    values = [0.0] * 9 + [1.0]
    res = bootstrap_ci(values, n_boot=10, ci=0.95, seed=42)
    # Reconstruct the sorted bootstrap means the same way to verify the
    # lower bound is the minimum of that sequence.
    n = len(values)
    rng = random.Random(42)
    boot_means = sorted(sum([values[rng.randrange(n)] for _ in range(n)]) / n for _ in range(10))
    assert res.lo == boot_means[0]
    assert res.hi == boot_means[8]  # hi_idx = int(0.975 * 10) - 1 = 8
    assert min(values) <= res.lo <= res.hi <= max(values)
