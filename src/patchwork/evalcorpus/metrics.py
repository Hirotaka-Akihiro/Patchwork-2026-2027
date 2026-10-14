"""Metrics layer for the pre-registered SWE-bench Pro held-out evaluation.

Governing document: ``docs/eval/preregistration-swebench-pro.md`` (*Metrics* and
*Baselines* sections): file@1, file@10, function-MRR, function-MAP, 95%
percentile bootstrap CIs (n=1000, seed=42), and analytical random baselines.

Pure library: no runner wiring, no network, no M2 calls. The caller (the
evaluation runner) supplies ranked id lists and per-instance counts; the ledger
(``docs/eval/swebench-pro-labels.jsonl``) is the record shape these functions
compute over.

Per-instance metrics
-------------------
Generic over id strings: the same three functions serve file-level
(``ranked`` = ranked file ids, ``gold`` = gold files) and function-level
(``ranked`` = ranked function node ids, ``gold`` = gold functions). Rankings
are assumed tie-free (the M2 ranker emits strict orderings; ties would need a
tie-breaking policy that this pre-registered protocol does not define).

Aggregation
-----------
:func:`aggregate_metrics` returns the mean of the per-instance values plus a
95% percentile-bootstrap CI (n=1000, seed=42). The bootstrap *delegates to*
``patchwork.m2_retrieval.metrics.bootstrap_ci`` — the same resample-with-
replacement, ``random.Random(seed)``, 2.5/97.5 percentile semantics the E1
measurement used, so the two evaluations share one bootstrap implementation.

Analytical random baselines
---------------------------
Closed forms for a uniformly random ranking of the candidate set **without
replacement**, per instance, averaged over instances:

* **file@k** — g gold files among n candidates::

    E[hit@k] = 1 - C(n-k, g) / C(n, g)

  (the top-k window misses all g golds iff all g land in the n-k tail). The
  short form ``k/n`` in the pre-registration is the **g=1 special case**
  (reduces to 1 - (n-k)/(n) = k/n); the held-out ledger has 2-3 gold files per
  instance, so the general form is what the baseline actually needs.
* **function-MRR** — r gold functions among m candidates; R = rank (1-based)
  of the first gold (the minimum of the r gold positions)::

    E[MRR] = (1 / C(m, r)) * sum_{j=1}^{m-r+1} (1 / j) * C(m - j, r - 1)

  The short form ``H_m / m`` in the pre-registration is the **r=1 special
  case**; the ledger has 2-7 gold functions, so the general form applies.
* **function-MAP** — average precision over a random full ranking, with
  P_j the position of the j-th gold (in rank order):::

    E[AP] = (1/r) * sum_{j=1}^r j / (m - j + 1)
           = (H_m + (r-1)/(m-1) * (m - H_m)) / m

  (derived from E[1/P_j] = 1/(m-j+1) for the j-th gold order statistic
  P_j). For r = 1 this is ``H_m / m`` (one gold: AP is its reciprocal
  rank) — *not* the ``r/m`` short form in the pre-registration, which
  would only be correct for m = 1. The general form is what the
  multi-gold instances need.

Every closed form is validated against Monte-Carlo simulation in
``tests/evalcorpus/test_metrics.py`` (the closed-form provenance test).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclasses_field
from math import comb
from pathlib import Path
from typing import Any

from patchwork.m2_retrieval.metrics import bootstrap_ci

#: Pre-registered bootstrap resample count (preregistration, *Metrics*).
N_BOOT: int = 1000
#: Pre-registered bootstrap RNG seed (preregistration, *Metrics*).
BOOTSTRAP_SEED: int = 42
#: Pre-registered file@k candidate window (preregistration, *Metrics*).
FILE_AT_K: int = 10


# ---------------------------------------------------------------------------
# Per-instance metrics
# ---------------------------------------------------------------------------


def file_at_k(ranked: list[str], gold: set[str], k: int) -> float:
    """1.0 iff any of the top-k ranked ids is in ``gold``, else 0.0.

    Parameters
    ----------
    ranked:
        Ranked candidate ids, best first (1-based rank = position + 1).
    gold:
        Gold id set (files or functions).
    k:
        Candidate window; ``k >= len(ranked)`` means the full list.

    The metric is the binary hit indicator for one instance; the aggregate
    file@k is the mean of this over instances (see :func:`aggregate_metrics`).
    """
    if k <= 0:
        return 0.0
    top = set(ranked[:k])
    return 1.0 if top & gold else 0.0


def reciprocal_rank(ranked: list[str], gold: set[str]) -> float:
    """1/rank of the first ranked id in ``gold`` (1-based rank); 0 if none.

    Standard MRR per-instance value: the *first* hit defines the reciprocal
    rank; later hits do not enter.
    """
    for i, rid in enumerate(ranked):
        if rid in gold:
            return 1.0 / (i + 1)
    return 0.0


def average_precision(ranked: list[str], gold: set[str]) -> float:
    """Average precision over the full ranked list; 0.0 if no gold id is ranked.

    Standard AP: precision at each position where a gold id appears, averaged
    over the number of gold ids that appear in the list (not over |gold|, so
    gold ids absent from the candidate list do not deflate the score).
    """
    hits = 0
    total = 0.0
    for i, rid in enumerate(ranked):
        if rid in gold:
            hits += 1
            total += hits / (i + 1)
    return total / hits if hits else 0.0


# ---------------------------------------------------------------------------
# Aggregation + bootstrap CI
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AggMetric:
    """Mean of per-instance metric values with a 95% percentile-bootstrap CI.

    The CI is a percentile bootstrap (2.5th/97.5th percentiles of the
    resampled means) over instances, resampled **with replacement** —
    delegating to :func:`patchwork.m2_retrieval.metrics.bootstrap_ci`
    (same n=1000, seed=42, percentile semantics as the E1 evaluation).
    """

    point: float
    ci_low: float
    ci_high: float
    n: int
    n_boot: int = N_BOOT
    seed: int = BOOTSTRAP_SEED


def aggregate_metrics(per_instance_values: list[float]) -> AggMetric:
    """Mean + 95% bootstrap CI (n=1000, seed=42) over per-instance values.

    The bootstrap resamples *instances* with replacement — exactly the
    pre-registered protocol. It delegates to
    :func:`patchwork.m2_retrieval.metrics.bootstrap_ci` rather than
    reimplementing: that function already implements resample-with-replacement
    per instance, a fixed ``random.Random(seed)`` stream, and 2.5/97.5
    percentile bounds — the identical semantics this protocol requires, so a
    second implementation would be pure duplication with drift risk.
    """
    n = len(per_instance_values)
    if n == 0:
        return AggMetric(0.0, 0.0, 0.0, 0)
    ci = bootstrap_ci(per_instance_values, n_boot=N_BOOT, ci=0.95, seed=BOOTSTRAP_SEED)
    return AggMetric(
        point=ci.point,
        ci_low=ci.lo,
        ci_high=ci.hi,
        n=n,
        n_boot=ci.n_boot,
        seed=BOOTSTRAP_SEED,
    )


# ---------------------------------------------------------------------------
# Analytical random baselines (closed forms)
# ---------------------------------------------------------------------------


def random_file_at_k(n: int, g: int, k: int) -> float:
    r"""Expected file@k under a uniformly random ranking, one instance.

    Uniform random permutation of the n candidate files, without replacement:
    the top-k window misses the hit iff all g gold files land in the
    n-k-window-less tail. The number of ways to choose all g golds from the
    tail (n-k spots) divided by the total ways (n spots) gives the miss
    probability::

        E[hit@k] = 1 - C(n-k, g) / C(n, g)

    (``C(a, b) = 0`` for ``a < b`` or ``a < 0`` — the window then covers
    everything, or more than the tail does not exist). For g = 1 this
    reduces to ``k/n``: 1 - (n-k)/n.

    Parameters
    ----------
    n:
        Number of candidate files (the ledger's ``file_count_at_base``).
    g:
        Number of gold files for the instance (eligible golds; >= 1).
    k:
        Candidate window (1 <= k <= n).
    """
    if n <= 0 or not (1 <= g <= n) or not (1 <= k <= n):
        raise ValueError(f"invalid file baseline args: n={n}, g={g}, k={k}")
    if k >= n:
        return 1.0  # window covers all candidates; all golds are in it
    miss = comb(n - k, g) / comb(n, g)
    return 1.0 - miss


def random_mrr(m: int, r: int) -> float:
    r"""Expected MRR under a uniformly random function ranking, one instance.

    R = rank (1-based) of the first of r gold functions in a random
    permutation of m candidates. The r gold positions form a uniform
    r-element subset of ``{1..m}`` and ``R`` is its minimum;
    ``P(R = j) = C(m - j, r - 1) / C(m, r)`` (the other r - 1 golds fall in
    the m - j positions after j), so::

        E[MRR] = (1 / C(m, r)) * sum_{j=1}^{m-r+1} (1 / j) * C(m - j, r - 1)

    (the sum runs to ``m - r + 1`` because the minimum of an r-subset of
    ``{1..m}`` cannot exceed ``m - r + 1``). For r = 1 this reduces to
    ``H_m / m``: ``E[1 / Uniform(1..m)] = (1/m) sum_j 1/j``. The short form
    ``H_m / m`` in the pre-registration is that **r=1 special case**; the
    ledger has 2-7 gold functions, so the general form applies.

    Parameters
    ----------
    m:
        Number of candidate functions (graph function count at the instance
        base commit; supplied by the runner, not the ledger).
    r:
        Number of gold functions for the instance (>= 1, <= m).
    """
    if m <= 0 or not (1 <= r <= m):
        raise ValueError(f"invalid MRR baseline args: m={m}, r={r}")
    base = comb(m, r)
    total = 0.0
    for j in range(1, m - r + 2):
        total += (1.0 / j) * comb(m - j, r - 1) / base
    return total


def random_map(m: int, r: int) -> float:
    r"""Expected average precision under a uniformly random ranking, one instance.

    Let P_j be the position (1-based) of the j-th gold in the ranked list
    (j = 1..r in rank order). AP = (1/r) sum_j (j / P_j). The r gold positions
    form an r-element random subset of {1..m}; the j-th-smallest of a uniform
    r-subset is uniform over j..m, so ``E[1 / P_j] = 1 / (m - j + 1)`` and
    ``E[j / P_j] = j / (m - j + 1)``::

        E[1 / P_j] = 1 / (m - j + 1)

    so::

        E[AP] = (1/r) * sum_{j=1}^r j * 1/(m - j + 1)
               = (H_m + (r-1)/(m-1) * (m - H_m)) / m

    For r = 1 this is ``H_m / m`` (one gold: AP is its reciprocal rank,
    ``E[1 / Uniform(1..m)]``) — *not* the ``r/m`` short form in the
    pre-registration, which would only be correct for m = 1. For r = m
    (all candidates gold) it gives 1.0.

    Parameters
    ----------
    m:
        Number of candidate functions (>= 2 for the general form).
    r:
        Number of gold functions (>= 1, <= m).
    """
    if m <= 0 or not (1 <= r <= m):
        raise ValueError(f"invalid MAP baseline args: m={m}, r={r}")
    if m == 1:
        return 1.0  # single candidate is the single gold: rank 1, precision 1
    hm = _harmonic(m)
    return (hm + (r - 1) / (m - 1) * (m - hm)) / m


def _harmonic(n: int) -> float:
    """H_n = sum_{i=1}^n 1/i."""
    return sum(1.0 / i for i in range(1, n + 1))


def random_baselines(instances: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per-metric mean random baseline over instances.

    Parameters
    ----------
    instances:
        One dict per instance with:

        * ``n_files`` — number of candidate files at the base commit (the
          ledger's ``file_count_at_base``);
        * ``m_functions`` — number of candidate functions at the base commit
          (the graph function count; supplied by the runner, not the ledger);
        * ``r_functions`` — number of gold functions for the instance.

        Note: the per-instance *gold file count* ``g`` is required by the
        general file baseline; each instance dict may also carry
        ``g_files`` (default 1 — the pre-registered single-file special
        case). The runner passes it from the ledger's eligible
        ``gold_files``.

    Returns
    -------
    dict
        ``{"file_at_k": {"k", "value"}, "func_mrr": {"value"},
        "func_map": {"value"}}`` — one baseline value per metric, the mean
        of the closed forms over instances. Empty ``instances`` gives an
        empty dict (callers render an absent baseline, not a zero).
    """
    if not instances:
        return {}

    def _mean(f: Any) -> float:
        return sum(f(inst) for inst in instances) / len(instances)

    return {
        "file_at_k": {
            "k": FILE_AT_K,
            "value": _mean(
                lambda i: random_file_at_k(int(i["n_files"]), int(i.get("g_files", 1)), FILE_AT_K)
            ),
        },
        "func_mrr": {
            "value": _mean(lambda i: random_mrr(int(i["m_functions"]), int(i["r_functions"]))),
        },
        "func_map": {
            "value": _mean(lambda i: random_map(int(i["m_functions"]), int(i["r_functions"]))),
        },
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MetricsReport:
    """As-is result report for one evaluation run.

    Carries the four pre-registered aggregates (each an
    :class:`AggMetric`), the instance count, and the per-metric random
    baseline dict from :func:`random_baselines`. Nothing else — the
    pre-registration requires as-is tables, no narrative, no interpretation.
    """

    n_instances: int
    file_at_1: AggMetric
    file_at_10: AggMetric
    func_mrr: AggMetric
    func_map: AggMetric
    random_baselines: dict[str, dict[str, Any]] = dataclasses_field(default_factory=dict)


def write_metrics_md(report: MetricsReport, path: Path | str) -> None:
    """Write the as-is metrics table to ``path`` as Markdown.

    One row per metric: value, 95% bootstrap CI (low/high), random baseline.
    No narrative, no interpretation — the pre-registered protocol is a
    confirmatory descriptive measurement and the table is the result.
    """
    p = Path(path)

    def _fmt(x: float) -> str:
        return f"{x:.6f}"

    def _ci(a: AggMetric) -> str:
        return f"[{_fmt(a.ci_low)}, {_fmt(a.ci_high)}]"

    def _base(key: str) -> str:
        entry = report.random_baselines.get(key)
        if not entry:
            return "-"
        return _fmt(float(entry["value"]))

    file_1 = f"| file_at_1 | {_fmt(report.file_at_1.point)} | {_ci(report.file_at_1)} | - |"
    file_10 = f"| file_at_10 | {_fmt(report.file_at_10.point)} | {_ci(report.file_at_10)}"
    file_10 += f" | {_base('file_at_k')} |"
    func_mrr = f"| func_mrr | {_fmt(report.func_mrr.point)} | {_ci(report.func_mrr)}"
    func_mrr += f" | {_base('func_mrr')} |"
    func_map = f"| func_map | {_fmt(report.func_map.point)} | {_ci(report.func_map)}"
    func_map += f" | {_base('func_map')} |"
    rows = [
        "| Metric | Value | 95% CI | Random baseline |",
        "|---|---|---|---|",
        f"| n_instances | {report.n_instances} | | |",
        file_1,
        file_10,
        func_mrr,
        func_map,
    ]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
