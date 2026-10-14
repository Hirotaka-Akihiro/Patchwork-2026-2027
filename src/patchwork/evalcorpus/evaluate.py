"""Held-out evaluation runner (R1b).

Composes the **shipped M2 ranking path** over each instance of the pre-
registered SWE-bench Pro held-out set (governed by
``docs/eval/preregistration-swebench-pro.md`` — *Metrics*, *Runner isolation*,
*Frozen constants*, and *Addendum A*).

What this slice does and does not do
------------------------------------
* **Network-free.** The runner never fetches a base-repo tarball. Workspaces are
  looked up *read-only* in the E4a cache layout
  (``{cache_root}/{slug}/{commit}/.patchwork-ready``); a missing workspace is an
  ``errors`` entry, not a fetch. Real M2 runs (fetch + build + rank over the live
  qutebrowser tree) happen in the next slice.
* **No label re-run.** Gold labels are read from the committed ledger
  (``docs/eval/swebench-pro-labels.jsonl``); the label pipeline (E4b) is not
  re-executed.
* **Same code path as the shipped system.** Per instance the runner builds the
  M1 graph and then runs the *exact* M2 composition the CLI ``m2 rank`` and the
  E1 harness use — :func:`~patchwork.m2_retrieval.prepare_retrieval_graph`
  (function+class subgraph) -> :func:`~patchwork.m2_retrieval.map_seeds` (issue
  text -> seeds) -> :func:`~patchwork.m2_retrieval.rank` (4-channel RRF PPR).
  The only thing *not* reused is the CLI's graph-file round-trip
  (``to_dict`` -> write -> read -> ``from_dict``), which is an exact inverse and
  therefore a no-op; the in-memory ``Graph`` is ranked directly. This is the
  library composition over the same object, not a re-derived variant.
* **Per-instance isolation.** Any exception (workspace missing, graph build
  failure, rank failure) becomes an ``errors`` entry (instance_id + reason) and
  the batch continues — the pre-registered *Runner isolation* contract.
* **As-is artifacts.** Aggregates (R1a :func:`aggregate_metrics`) and analytical
  random baselines (R1a :func:`random_baselines`); per-instance values; errors;
  wall clock; code commit. No narrative, no interpretation.

Metrics
-------
Per instance (R1a functions): file@1, file@10 (over the gold file set),
function-MRR, function-MAP (over the gold function set). The ranked node list is
projected to (a) a file-level ranking (file node id = the node's repo-relative
path, first-member position wins, order preserved) and (b) a function-level
ranking (function nodes). ``m`` is the function-node count of the ranked
subgraph; ``r`` / ``g`` are the gold function / file counts from the ledger.

The retrieval query is the instance ``problem_statement`` **verbatim** (pre-
registration *Labels*). The committed label ledger does not carry that field;
it lives in the raw parquet and is joined in by the caller for a real run. For
this network-free slice the synthetic ledger records carry ``problem_statement``
directly, so the runner is exercised end-to-end over the real M1+M2 stack.
"""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from patchwork.m1_graph import NodeKind, build_graph
from patchwork.m2_retrieval import map_seeds, prepare_retrieval_graph, rank

from .basesources import READY_MARKER_NAME, sanitize_slug
from .corpus import ProInstance
from .labels import LabelRecord
from .metrics import (
    AggMetric,
    aggregate_metrics,
    average_precision,
    file_at_k,
    random_baselines,
    reciprocal_rank,
)

__all__ = [
    "EvalError",
    "EvalReport",
    "InstanceEvalResult",
    "WorkspaceMissing",
    "evaluate_instance",
    "run_evaluation",
    "write_results_json",
    "write_results_md",
]


@dataclass(frozen=True, slots=True)
class InstanceEvalResult:
    """Per-instance held-out evaluation result.

    ``ranked_files_top10`` is the first-10 file-level ranking (order preserved);
    the file node id is the node's repo-relative path (M1 module-node convention:
    a module node's id equals its path). ``m_functions`` is the function-node
    count of the ranked subgraph (the candidate pool for the function metrics).
    Nothing else is carried — the artifact stays compact.
    """

    instance_id: str
    file_at_1: float
    file_at_10: float
    function_mrr: float
    function_map: float
    ranked_files_top10: tuple[str, ...]
    m_functions: int


class EvalError(NamedTuple):
    """One isolated failure: the instance id and a short reason string.

    A ``NamedTuple`` so the report's ``errors`` iterable is also indexable as
    ``(instance_id, reason)`` pairs (e.g. ``dict(report.errors)``) while still
    exposing named fields.
    """

    instance_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class EvalReport:
    """As-is record of one held-out evaluation run (no narrative).

    ``results`` are the per-instance outcomes in ledger (file) order; ``errors``
    the isolated failures in the same order; ``file_at_1`` / ``file_at_10`` /
    ``func_mrr`` / ``func_map`` are the R1a aggregates; ``random_baselines`` is
    the R1a analytical baseline dict; ``n_instances`` is the number of ledger
    records processed (including any that errored); ``wall_seconds`` the runner
    wall clock; ``code_commit`` the git HEAD at run time.
    """

    results: tuple[InstanceEvalResult, ...]
    errors: tuple[EvalError, ...]
    file_at_1: AggMetric
    file_at_10: AggMetric
    func_mrr: AggMetric
    func_map: AggMetric
    random_baselines: dict[str, dict]
    n_instances: int
    wall_seconds: float
    code_commit: str


class WorkspaceMissing(Exception):
    """The per-commit workspace is not prepared under ``cache_root``."""


# ---------------------------------------------------------------------------
# Workspace resolution (read-only, network-free)
# ---------------------------------------------------------------------------


def _resolve_workspace(cache_root: Path, repo: str, commit: str) -> Path:
    """Return the prepared workspace root for ``(repo, commit)``, or raise.

    Read-only: checks the E4a readiness marker at
    ``{cache_root}/{slug}/{commit}/.patchwork-ready`` and returns the single
    top-level directory inside. It never invokes a fetcher — a missing
    workspace raises :class:`WorkspaceMissing` (an isolation error, not a
    network action).
    """
    workspace = cache_root / sanitize_slug(repo) / commit
    marker = workspace / READY_MARKER_NAME
    if not marker.is_file():
        raise WorkspaceMissing(f"workspace not prepared: {workspace}")
    tops = [p for p in workspace.iterdir() if p.is_dir()]
    if len(tops) != 1:
        raise WorkspaceMissing(f"workspace has no single top-level dir: {workspace}")
    return tops[0]


# ---------------------------------------------------------------------------
# Ledger loading
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _LedgerRow:
    """One ledger record as read from the JSONL (label fields + query)."""

    instance_id: str
    repo: str
    base_commit: str
    problem_statement: str
    record: LabelRecord


def _load_ledger(ledger_path: Path) -> list[_LedgerRow]:
    """Read the committed JSONL ledger, in file order.

    Reads the label fields this runner needs (gold files/functions, file count,
    exclusion reason) plus the ``problem_statement`` when present (the retrieval
    query). The label pipeline is NOT re-run. Rows are returned in the order
    they appear in the file (the committed ledger is written sorted by
    ``instance_id``).
    """
    rows: list[_LedgerRow] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        o = json.loads(line)
        record = LabelRecord(
            instance_id=o["instance_id"],
            repo=o.get("repo", ""),
            base_commit=o.get("base_commit", ""),
            held_out=o.get("held_out", False),
            gold_files=tuple(o.get("gold_files", ())),
            added_files=tuple(o.get("added_files", ())),
            fail_to_pass_count=o.get("fail_to_pass_count", 0),
            exclusion_reason=o.get("exclusion_reason"),
            gold_non_python=tuple(o.get("gold_non_python", ())),
            gold_functions=tuple(o.get("gold_functions", ())),
            file_count_at_base=o.get("file_count_at_base"),
        )
        rows.append(
            _LedgerRow(
                instance_id=record.instance_id,
                repo=record.repo,
                base_commit=record.base_commit,
                problem_statement=o.get("problem_statement", ""),
                record=record,
            )
        )
    return rows


# ---------------------------------------------------------------------------
# Per-instance evaluation
# ---------------------------------------------------------------------------


def evaluate_instance(
    instance: ProInstance,
    record: LabelRecord,
    workspace_root: Path,
) -> InstanceEvalResult:
    """Evaluate one instance: M1 build -> M2 rank -> project -> R1a metrics.

    Composes the shipped M2 path (``prepare_retrieval_graph`` -> ``map_seeds``
    -> ``rank``) over an M1 ``build_graph`` of ``workspace_root``, ranks with
    the verbatim ``problem_statement``, and projects the ranked node list to a
    file-level and a function-level ranking. Per-instance file@1/file@10 and
    function-MRR/function-MAP come from the R1a functions over the gold file /
    function sets. Any exception (graph build, seed mapping, ranking) propagates
    to the caller, which isolates it into an error entry.
    """
    # M1: build the base graph from the workspace (the shipped M1 build API).
    graph = build_graph(workspace_root)

    # M2: the exact shipped composition (prepare subgraph -> map seeds -> rank),
    # the same path the CLI ``m2 rank`` / E1 harness run. ``top_k`` is the full
    # subgraph size so the projection has the complete ordering (required for
    # function-MAP, which needs every gold's position).
    filtered = prepare_retrieval_graph(graph)
    seed_result = map_seeds(filtered, instance.problem_statement)

    function_ids = {n.id for n in filtered.nodes() if n.kind == NodeKind.FUNCTION}
    file_by_node = {n.id: n.span.path for n in filtered.nodes()}

    # A no-seed match (the statement lexically reaches no node) is a *degenerate
    # result*, not a failure: the shipped ``rank`` raises ``RetrievalError`` on
    # an empty seed set, but the pre-registered protocol wants such an instance
    # to record zero metrics and continue, not to be an error entry. The
    # non-empty path below is the exact shipped composition.
    if not seed_result.seeds:
        return InstanceEvalResult(
            instance_id=record.instance_id,
            file_at_1=0.0,
            file_at_10=0.0,
            function_mrr=0.0,
            function_map=0.0,
            ranked_files_top10=(),
            m_functions=len(function_ids),
        )

    n_nodes = len(filtered.nodes())
    ranked = rank(filtered, seed_result, top_k=n_nodes)

    # (a) file-level ranking: project each ranked node to its file path, keeping
    # first-appearance order (a file's rank = its first member node's rank).
    ranked_files: list[str] = []
    seen_files: set[str] = set()
    for rn in ranked:
        path = file_by_node.get(rn.node_id)
        if path is None:
            continue
        if path not in seen_files:
            seen_files.add(path)
            ranked_files.append(path)

    # (b) function-level ranking: function nodes only, order preserved.
    ranked_functions = [rn.node_id for rn in ranked if rn.node_id in function_ids]

    gold_files = set(record.gold_files)
    gold_functions = set(record.gold_functions)

    return InstanceEvalResult(
        instance_id=record.instance_id,
        file_at_1=file_at_k(ranked_files, gold_files, 1),
        file_at_10=file_at_k(ranked_files, gold_files, 10),
        function_mrr=reciprocal_rank(ranked_functions, gold_functions),
        function_map=average_precision(ranked_functions, gold_functions),
        ranked_files_top10=tuple(ranked_files[:10]),
        m_functions=len(function_ids),
    )


# ---------------------------------------------------------------------------
# Batch runner
# ---------------------------------------------------------------------------


def _code_commit() -> str:
    """Capture ``git rev-parse HEAD`` at run time; ``"unknown"`` if unavailable."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if result.returncode != 0:
        return "unknown"
    return result.stdout.strip() or "unknown"


def run_evaluation(
    ledger_path: Path,
    cache_root: Path,
    limit: int | None = None,
) -> EvalReport:
    """Run the held-out evaluation over the committed ledger.

    Loads the ledger (the committed label records; the label pipeline is not
    re-run) and iterates in file order. ``limit`` truncates the ledger
    deterministically (the first ``limit`` rows) for smoke runs. Each instance
    is evaluated IN ISOLATION: any exception (workspace missing, graph build
    failure, seed mapping, rank failure) becomes an :class:`EvalError` entry
    (instance_id + reason) and the batch always continues. Aggregates (R1a) and
    analytical random baselines (R1a, over the successfully-evaluated instances)
    are assembled into an :class:`EvalReport` with the runner wall clock and the
    code commit.
    """
    rows = _load_ledger(ledger_path)
    if limit is not None:
        rows = rows[:limit]

    results: list[InstanceEvalResult] = []
    errors: list[EvalError] = []

    t0 = time.perf_counter()
    for row in rows:
        instance = ProInstance(
            instance_id=row.instance_id,
            repo=row.repo,
            base_commit=row.base_commit,
            problem_statement=row.problem_statement,
            patch="",
            test_patch="",
            fail_to_pass=(),
            repo_language="python",
        )
        try:
            workspace_root = _resolve_workspace(cache_root, row.repo, row.base_commit)
            results.append(evaluate_instance(instance, row.record, workspace_root))
        except Exception as exc:  # per-instance isolation: never crash the batch
            reason = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
            errors.append(EvalError(instance_id=row.instance_id, reason=reason))
    wall = time.perf_counter() - t0

    f1 = [r.file_at_1 for r in results]
    f10 = [r.file_at_10 for r in results]
    mrr = [r.function_mrr for r in results]
    mapp = [r.function_map for r in results]

    result_by_id = {r.instance_id: r for r in results}
    baseline_inputs = [
        {
            "n_files": row.record.file_count_at_base,
            "m_functions": result_by_id[row.instance_id].m_functions,
            "r_functions": len(row.record.gold_functions),
            "g_files": len(row.record.gold_files),
        }
        for row in rows
        if row.instance_id in result_by_id
    ]

    return EvalReport(
        results=tuple(results),
        errors=tuple(errors),
        file_at_1=aggregate_metrics(f1),
        file_at_10=aggregate_metrics(f10),
        func_mrr=aggregate_metrics(mrr),
        func_map=aggregate_metrics(mapp),
        random_baselines=random_baselines(baseline_inputs),
        n_instances=len(rows),
        wall_seconds=round(wall, 6),
        code_commit=_code_commit(),
    )


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def _agg_to_dict(a: AggMetric) -> dict:
    return {
        "point": a.point,
        "ci_low": a.ci_low,
        "ci_high": a.ci_high,
        "n": a.n,
        "n_boot": a.n_boot,
        "seed": a.seed,
    }


def _report_to_dict(report: EvalReport) -> dict:
    """Serialize an :class:`EvalReport` with a stable key order.

    Dict insertion order is preserved (no key sorting) so the field order is
    deterministic; per-instance and error lists keep their file order. This
    makes the JSON a pure function of the report, hence byte-identical across
    two runs of the same (deterministic) inputs.

    ``wall_seconds`` (a non-deterministic clock value) and ``code_commit`` (the
    git HEAD) are deliberately **excluded**: the pre-registered JSON artifact is
    the as-is measurement (per-instance + aggregates + baselines + errors +
    instance count), and a byte-stable file must not embed a clock value. Both
    remain on the report and in the MD.
    """
    return {
        "n_instances": report.n_instances,
        "per_instance": [
            {
                "instance_id": r.instance_id,
                "file_at_1": r.file_at_1,
                "file_at_10": r.file_at_10,
                "function_mrr": r.function_mrr,
                "function_map": r.function_map,
                "ranked_files_top10": list(r.ranked_files_top10),
                "m_functions": r.m_functions,
            }
            for r in report.results
        ],
        "errors": [{"instance_id": e.instance_id, "reason": e.reason} for e in report.errors],
        "aggregates": {
            "file_at_1": _agg_to_dict(report.file_at_1),
            "file_at_10": _agg_to_dict(report.file_at_10),
            "func_mrr": _agg_to_dict(report.func_mrr),
            "func_map": _agg_to_dict(report.func_map),
        },
        "baselines": report.random_baselines,
    }


def write_results_json(report: EvalReport, path: Path) -> None:
    """Write the full report (per-instance + aggregates + baselines + errors)
    as JSON with a stable key order, 2-space indent, newline-terminated."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(_report_to_dict(report), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


def _fmt(x: float) -> str:
    return f"{x:.6f}"


def _ci(a: AggMetric) -> str:
    return f"[{_fmt(a.ci_low)}, {_fmt(a.ci_high)}]"


def _base(report: EvalReport, key: str) -> str:
    entry = report.random_baselines.get(key)
    if not entry:
        return "-"
    return _fmt(float(entry["value"]))


def write_results_md(report: EvalReport, path: Path) -> None:
    """Write the as-is result tables (no narrative, no interpretation).

    Three tables: (1) scalar run fields plus aggregate metrics with 95% CI and
    the analytical random baseline; (2) the per-instance error table; (3) the
    full per-instance table in file order.
    """
    p = Path(path)

    lines: list[str] = [
        "# Held-out evaluation results",
        "",
        "## Run",
        "",
        "| field | value |",
        "|---|---|",
        f"| n_instances | {report.n_instances} |",
        f"| evaluated | {len(report.results)} |",
        f"| errors | {len(report.errors)} |",
        f"| wall_seconds | {report.wall_seconds} |",
        f"| code_commit | {report.code_commit} |",
        "",
        "## Aggregates",
        "",
        "| Metric | Value | 95% CI | Random baseline |",
        "|---|---|---|---|",
        f"| file_at_1 | {_fmt(report.file_at_1.point)} | {_ci(report.file_at_1)} | - |",
        f"| file_at_10 | {_fmt(report.file_at_10.point)} | {_ci(report.file_at_10)}"
        f" | {_base(report, 'file_at_k')} |",
        f"| func_mrr | {_fmt(report.func_mrr.point)} | {_ci(report.func_mrr)}"
        f" | {_base(report, 'func_mrr')} |",
        f"| func_map | {_fmt(report.func_map.point)} | {_ci(report.func_map)}"
        f" | {_base(report, 'func_map')} |",
        "",
        "## Errors",
        "",
        "| instance_id | reason |",
        "|---|---|",
    ]
    if report.errors:
        for e in report.errors:
            lines.append(f"| {e.instance_id} | {e.reason} |")
    else:
        lines.append("| (none) | 0 |")

    lines += [
        "",
        "## Per-instance",
        "",
        "| instance_id | file@1 | file@10 | func-MRR | func-MAP | m_functions | top-file |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report.results:
        top_file = r.ranked_files_top10[0] if r.ranked_files_top10 else "-"
        lines.append(
            f"| {r.instance_id} | {_fmt(r.file_at_1)} | {_fmt(r.file_at_10)}"
            f" | {_fmt(r.function_mrr)} | {_fmt(r.function_map)}"
            f" | {r.m_functions} | {top_file} |"
        )

    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
