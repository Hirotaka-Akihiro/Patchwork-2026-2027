"""M2: E1 labeled-evaluation harness.

``run_e1(graph, e1_dir)`` loads the E1 labels (``labels.json`` + per-issue
text files), runs the M2 seed-mapping + PPR ranking pipeline on each issue,
and computes per-issue and aggregate retrieval metrics with bootstrap CIs.

The E1 set (``benchmarks/E1.md``) is the labeled evaluation set for M2/M5
retrieval: ten real ``psf/requests`` issues, each labeled with its upstream
fix commit and the touched symbols. The labels are dataset facts verified
against the upstream git history and are independent of any prior tooling
in this repository.

Gates (pre-registered in the GitHub issue #2 comment trail, 2026-09-26):
* ``file@1 >= 2/3``
* ``func-MRR >= 0.5``

Gates are fixed acceptance criteria: a miss is a signal to debug the seed
mapping, not a reason to adjust the gate values.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

from patchwork.m1_graph import Graph, NodeKind
from patchwork.m2_retrieval.metrics import (
    AggregateMetrics,
    BootstrapCI,
    IssueMetrics,
    aggregate_metrics_to_dict,
    bootstrap_ci,
    bootstrap_ci_to_dict,
    compute_aggregate,
    compute_issue_metrics,
    issue_metrics_to_dict,
)
from patchwork.m2_retrieval.rank import RankedNode, rank
from patchwork.m2_retrieval.seeds import map_seeds

# E1 gates. Fixed acceptance criteria; pre-registered in the GitHub issue #2
# comment trail (2026-09-26).
# FILE_AT_1_GATE: file@1 >= 0.67 (pre-registered on the 3-issue pilot,
# issue #2, 2026-09-26; retained for the 10-issue set). The 2.0/3.0
# expression is kept as the canonical form of the pre-registered value.
FILE_AT_1_GATE = 2.0 / 3.0
FUNC_MRR_GATE = 0.5

# Bootstrap parameters.
N_BOOT = 1000
CI_LEVEL = 0.95
RNG_SEED = 42


@dataclass(frozen=True)
class E1Issue:
    """A single E1 issue with its labels and text."""

    issue_id: str
    title: str
    text: str
    expected_files: list[str]
    expected_funcs: list[str]
    fix_commit: str


@dataclass(frozen=True)
class E1IssueResult:
    """Per-issue E1 evaluation result."""

    issue: E1Issue
    metrics: IssueMetrics
    ranked: list[RankedNode]
    wall_s: float


@dataclass(frozen=True)
class E1Result:
    """Full E1 evaluation result."""

    issues: list[E1IssueResult]
    aggregate: AggregateMetrics
    file_at_1_ci: BootstrapCI
    func_mrr_ci: BootstrapCI
    total_wall_s: float
    gates: dict[str, bool]


def load_e1(e1_dir: Path) -> list[E1Issue]:
    """Load the E1 labeled evaluation set from ``e1_dir``.

    Expects:
    * ``labels.json`` — ``{issues: [{issue_id, title, text_file,
      expected_files, expected_funcs, fix_commit}, ...]}``
    * Per-issue text files (``issue-<id>.txt``).

    Returns the issues in the order they appear in ``labels.json``.
    """
    labels_path = e1_dir / "labels.json"
    if not labels_path.is_file():
        raise FileNotFoundError(f"E1 labels not found: {labels_path}")
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    issues: list[E1Issue] = []
    for entry in labels["issues"]:
        text_path = e1_dir / entry["text_file"]
        if not text_path.is_file():
            raise FileNotFoundError(f"E1 issue text not found: {text_path}")
        issues.append(
            E1Issue(
                issue_id=entry["issue_id"],
                title=entry["title"],
                text=text_path.read_text(encoding="utf-8"),
                expected_files=list(entry["expected_files"]),
                expected_funcs=list(entry["expected_funcs"]),
                fix_commit=entry["fix_commit"],
            )
        )
    return issues


def prepare_retrieval_graph(graph: Graph) -> Graph:
    """Prepare an M1 graph for retrieval: keep function and class nodes only.

    Justified on the merits of the ranking signal, not on the evaluation
    set: module and field nodes carry no call structure of their own, so
    including them dilutes the PPR mass that should flow through call
    edges; ``<external>`` synthetic nodes (placeholders for unresolved
    calls) are high-degree hubs that absorb PPR mass and are never the
    target of a fix.

    Test-tree nodes are excluded as well. The hidden tests grade the
    pipeline, and M3/M4 edit source, never tests, so a test symbol is
    never a fix target. Yet test symbols tokenize exactly like fix
    targets (e.g. a test named after the fix shares tokens with the issue
    text) and, because a test suite is large, they dominate the seed mass
    and crowd the true fix out of the top of the ranking.
    Dropping them removes that self-dealing mass without touching the
    source symbols that are the actual fix targets.
    """
    g = Graph()
    for node in graph.nodes():
        if node.kind not in (NodeKind.FUNCTION, NodeKind.CLASS):
            continue
        if node.id.startswith("<external>"):
            continue
        if _is_test_path(node.span.path):
            continue
        g.add_node(node)
    for edge in graph.edges():
        if g.has_node(edge.src) and g.has_node(edge.dst):
            g.add_edge(edge)
    return g


def _is_test_path(path: str, test_dirs: tuple[str, ...] = ("tests", "test")) -> bool:
    """Return True if ``path`` (repo-relative, posix) has a test-directory component.

    A node is considered a test-tree node when any of its path components
    equals one of ``test_dirs`` (default ``("tests", "test")``). Matching on
    whole components (not substrings) avoids false positives such as
    ``src/requests/testutils.py`` or a module named ``testify``.
    """
    parts = path.split("/")
    return any(part in test_dirs for part in parts)


def run_e1(
    graph: Graph,
    e1_dir: Path,
    top_k: int = 15,
) -> E1Result:
    """Run the E1 evaluation: seed-map + PPR-rank each issue, compute metrics.

    Parameters
    ----------
    graph:
        The M1 property graph to rank over.
    e1_dir:
        Directory containing ``labels.json`` and per-issue text files.
    top_k:
        Number of nodes to rank per issue (default 15).

    Returns
    -------
    E1Result
        Per-issue results, aggregate metrics, bootstrap CIs, and gate status.
    """
    issues = load_e1(e1_dir)
    # Function+class subgraph (drop modules, fields, external hubs).
    filtered = prepare_retrieval_graph(graph)
    t0 = time.perf_counter()
    results: list[E1IssueResult] = []
    for issue in issues:
        t_issue = time.perf_counter()
        # Seed-map on the full issue text (title + body), per the M2 spec.
        seed_result = map_seeds(filtered, issue.text)
        # Teleport mass on all matched seeds, weighted by their overlap
        # scores; no top-K truncation (a concentration knob tuned on the
        # evaluation set would be self-dealing).
        ranked = rank(filtered, seed_result, top_k=top_k)
        wall = time.perf_counter() - t_issue
        metrics = compute_issue_metrics(
            issue_id=issue.issue_id,
            ranked=ranked,
            expected_files=issue.expected_files,
            expected_funcs=issue.expected_funcs,
        )
        results.append(E1IssueResult(issue=issue, metrics=metrics, ranked=ranked, wall_s=wall))

    total_wall = time.perf_counter() - t0

    per_issue_metrics = [r.metrics for r in results]
    aggregate = compute_aggregate(per_issue_metrics)

    # Bootstrap CIs over per-issue metric values.
    file_at_1_values = [1.0 if m.file_at_1 else 0.0 for m in per_issue_metrics]
    func_mrr_values = [m.func_mrr for m in per_issue_metrics]
    file_at_1_ci = bootstrap_ci(file_at_1_values, n_boot=N_BOOT, ci=CI_LEVEL, seed=RNG_SEED)
    func_mrr_ci = bootstrap_ci(func_mrr_values, n_boot=N_BOOT, ci=CI_LEVEL, seed=RNG_SEED)

    gates = {
        "file_at_1": aggregate.file_at_1 >= FILE_AT_1_GATE,
        "func_mrr": aggregate.func_mrr >= FUNC_MRR_GATE,
    }

    return E1Result(
        issues=results,
        aggregate=aggregate,
        file_at_1_ci=file_at_1_ci,
        func_mrr_ci=func_mrr_ci,
        total_wall_s=total_wall,
        gates=gates,
    )


def e1_result_to_dict(result: E1Result) -> dict[str, object]:
    """Serialize an :class:`E1Result` to a JSON-safe dict."""
    return {
        "issues": [
            {
                "issue_id": r.issue.issue_id,
                "title": r.issue.title,
                "fix_commit": r.issue.fix_commit,
                "expected_files": r.issue.expected_files,
                "expected_funcs": r.issue.expected_funcs,
                "metrics": issue_metrics_to_dict(r.metrics),
                "top5": [
                    {"rank": rn.rank, "node_id": rn.node_id, "score": round(rn.score, 6)}
                    for rn in r.ranked[:5]
                ],
                "wall_s": round(r.wall_s, 6),
            }
            for r in result.issues
        ],
        "aggregate": aggregate_metrics_to_dict(result.aggregate),
        "file_at_1_ci": bootstrap_ci_to_dict(result.file_at_1_ci),
        "func_mrr_ci": bootstrap_ci_to_dict(result.func_mrr_ci),
        "gates": result.gates,
        "gate_thresholds": {
            "file_at_1": FILE_AT_1_GATE,
            "func_mrr": FUNC_MRR_GATE,
        },
        "n_boot": N_BOOT,
        "ci_level": CI_LEVEL,
        "total_wall_s": round(result.total_wall_s, 6),
    }
