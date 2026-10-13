"""M2: retrieval evaluation metrics (file@k, func@k, func-MRR) with bootstrap CIs.

Pure functions over :class:`~patchwork.m2_retrieval.rank.RankedNode` lists.
No I/O, no graph access — the caller supplies the ranked lists and the
ground-truth labels.

Metrics
-------
* **file@k** — fraction of issues whose top-k ranked nodes include at least
  one node in an expected file.
* **func@k** — fraction of issues whose top-k ranked nodes include at least
  one node in the expected function set.
* **func-MRR** — mean reciprocal rank of the first expected function in the
  ranked list (1/rank; 0 if absent).

Bootstrap CIs
-------------
Percentile bootstrap with ``n_boot`` resamples (with replacement) over the
per-issue metric values. With the E1 set (n=10) the CIs are wide and should
be read as *directional* evidence, not precise estimates. This caveat is
documented in the E1.md provenance and the results JSON.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from patchwork.m2_retrieval.rank import RankedNode

# ---------------------------------------------------------------------------
# Per-issue metric
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IssueMetrics:
    """Per-issue retrieval metrics."""

    issue_id: str
    file_at_1: bool
    file_at_10: bool
    func_at_10: bool
    func_mrr: float
    true_fix_rank: int | None


def _node_file(node_id: str) -> str:
    """Extract the file path from a node ID (``path#symbol`` → ``path``)."""
    if "#" in node_id:
        return node_id.split("#", 1)[0]
    return node_id


def compute_issue_metrics(
    issue_id: str,
    ranked: list[RankedNode],
    expected_files: list[str],
    expected_funcs: list[str],
) -> IssueMetrics:
    """Compute per-issue metrics from a ranked list and ground-truth labels.

    Parameters
    ----------
    issue_id:
        Identifier for the issue (e.g. ``"6628"``).
    ranked:
        The top-k ranked nodes (1-based rank, descending score).
    expected_files:
        Repo-relative file paths that contain the true fix.
    expected_funcs:
        Node IDs (``path#symbol``) of the true fix functions.
    """
    top1_files = {_node_file(rn.node_id) for rn in ranked[:1]}
    top10_files = {_node_file(rn.node_id) for rn in ranked[:10]}
    top10_ids = {rn.node_id for rn in ranked[:10]}

    file_at_1 = any(f in top1_files for f in expected_files)
    file_at_10 = any(f in top10_files for f in expected_files)
    func_at_10 = any(fn in top10_ids for fn in expected_funcs)

    true_fix_rank: int | None = None
    for rn in ranked:
        if rn.node_id in expected_funcs:
            true_fix_rank = rn.rank
            break
    mrr = 1.0 / true_fix_rank if true_fix_rank else 0.0

    return IssueMetrics(
        issue_id=issue_id,
        file_at_1=file_at_1,
        file_at_10=file_at_10,
        func_at_10=func_at_10,
        func_mrr=mrr,
        true_fix_rank=true_fix_rank,
    )


# ---------------------------------------------------------------------------
# Aggregate metrics
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AggregateMetrics:
    """Aggregate retrieval metrics over a set of issues."""

    n_issues: int
    file_at_1: float
    file_at_10: float
    func_at_10: float
    func_mrr: float


def compute_aggregate(per_issue: list[IssueMetrics]) -> AggregateMetrics:
    """Compute aggregate metrics from per-issue metrics."""
    n = len(per_issue)
    if n == 0:
        return AggregateMetrics(0, 0.0, 0.0, 0.0, 0.0)
    return AggregateMetrics(
        n_issues=n,
        file_at_1=sum(1 for m in per_issue if m.file_at_1) / n,
        file_at_10=sum(1 for m in per_issue if m.file_at_10) / n,
        func_at_10=sum(1 for m in per_issue if m.func_at_10) / n,
        func_mrr=sum(m.func_mrr for m in per_issue) / n,
    )


# ---------------------------------------------------------------------------
# Bootstrap CIs
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BootstrapCI:
    """Percentile-bootstrap confidence interval."""

    point: float
    lo: float
    hi: float
    n_boot: int
    n_samples: int


def bootstrap_ci(
    values: list[float],
    n_boot: int = 1000,
    ci: float = 0.95,
    seed: int = 42,
) -> BootstrapCI:
    """Percentile-bootstrap CI for a list of per-issue metric values.

    Parameters
    ----------
    values:
        Per-issue metric values (e.g. ``[1.0, 0.0, 0.0]`` for MRR).
    n_boot:
        Number of bootstrap resamples.
    ci:
        Confidence level (default 0.95 → 2.5th / 97.5th percentiles).
    seed:
        RNG seed for reproducibility.

    Returns
    -------
    BootstrapCI
        Point estimate, lower/upper CI bounds, and metadata.

    Notes
    -----
    With n=10 (E1) the bootstrap distribution is still coarse and the CIs
    are wide. This is a known limitation of small-sample bootstrap; the CIs
    should be read as *directional* evidence, not precise estimates.
    """
    n = len(values)
    if n == 0:
        return BootstrapCI(0.0, 0.0, 0.0, n_boot, 0)

    point = sum(values) / n
    rng = random.Random(seed)
    alpha = (1.0 - ci) / 2.0
    boot_means: list[float] = []
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        boot_means.append(sum(sample) / n)
    boot_means.sort()
    lo_idx = int(alpha * n_boot)
    hi_idx = int((1.0 - alpha) * n_boot) - 1
    lo = boot_means[max(0, lo_idx)]
    hi = boot_means[min(n_boot - 1, hi_idx)]
    return BootstrapCI(point=point, lo=lo, hi=hi, n_boot=n_boot, n_samples=n)


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def issue_metrics_to_dict(m: IssueMetrics) -> dict[str, object]:
    """Serialize per-issue metrics to a JSON-safe dict."""
    return {
        "issue_id": m.issue_id,
        "file_at_1": m.file_at_1,
        "file_at_10": m.file_at_10,
        "func_at_10": m.func_at_10,
        "func_mrr": round(m.func_mrr, 6),
        "true_fix_rank": m.true_fix_rank,
    }


def aggregate_metrics_to_dict(a: AggregateMetrics) -> dict[str, object]:
    """Serialize aggregate metrics to a JSON-safe dict."""
    return {
        "n_issues": a.n_issues,
        "file_at_1": round(a.file_at_1, 6),
        "file_at_10": round(a.file_at_10, 6),
        "func_at_10": round(a.func_at_10, 6),
        "func_mrr": round(a.func_mrr, 6),
    }


def bootstrap_ci_to_dict(b: BootstrapCI) -> dict[str, object]:
    """Serialize a bootstrap CI to a JSON-safe dict."""
    return {
        "point": round(b.point, 6),
        "lo": round(b.lo, 6),
        "hi": round(b.hi, 6),
        "n_boot": b.n_boot,
        "n_samples": b.n_samples,
    }
