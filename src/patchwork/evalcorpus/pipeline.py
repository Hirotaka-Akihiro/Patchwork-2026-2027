"""Label-pipeline composition over base-repo workspaces (E4b-2).

Thin composition of the pieces built by earlier slices:

* :func:`~patchwork.evalcorpus.load_pin` / :func:`~patchwork.evalcorpus.load_corpus`
  (E1) — pin-gated corpus loading (hash-then-parse, count assertions);
* :func:`~patchwork.evalcorpus.labels.build_labels` (E2) — gold-file labels
  and the first tier of per-instance exclusions
  (``empty_fail_to_pass`` / ``patch_parse_error`` /
  ``no_eligible_gold_files``);
* :func:`~patchwork.evalcorpus.basesources.prepare_workspace` (E4a) —
  per-commit immutable workspaces (injectable fetcher);
* :func:`~patchwork.m1_graph.build_graph` (M1) — the base graph, which
  provides the gold-file-presence check and ``file_count_at_base``;
* :func:`~patchwork.evalcorpus.functions.extract_gold_functions` (E3) —
  structural gold-function labels in M1's ``path#qualname`` node-id format.

Per-instance isolation: every instance is processed IN ISOLATION — the whole
per-instance body is wrapped so ANY exception becomes an exclusion with a
stable reason string and the batch always continues. Reasons are reused from
:mod:`~patchwork.evalcorpus.labels` where applicable and extended here with
``workspace_failed`` (workspace preparation or graph build raised) and
``gold_file_missing_from_graph`` (a gold file is not a FILE node of the
base graph).

Design choice (documented): the raw per-instance ``file_count_at_base``
values live in the ledger (:class:`~patchwork.evalcorpus.labels.LabelRecord`,
serialized by :func:`~patchwork.evalcorpus.labels.write_labels_jsonl`); the
:class:`RunSummary` carries the *sorted* tuple ``file_counts`` of the labeled
instances plus a small :meth:`RunSummary.file_count_stats` helper computing
count / min / max / median / quartiles — keeping the summary a compact,
deterministic record.

The pipeline performs no network I/O by itself: the tarball fetcher is
injectable (production default :func:`~patchwork.evalcorpus.basesources.fetch_tarball`).
"""

from __future__ import annotations

import statistics
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from unidiff.patch import PatchSet

from ..m1_graph import NodeKind, ParseError, build_graph
from .basesources import fetch_tarball, prepare_workspace
from .corpus import ProInstance, load_corpus, load_pin
from .functions import extract_gold_functions, hunk_pre_ranges
from .labels import LabelRecord, build_labels

FetchFn = Callable[[str, str, Path], Path]

#: Pre-registered held-out rule (Pin section, item 6, verbatim repo slug).
HELD_OUT_REPO = "qutebrowser/qutebrowser"

__all__ = [
    "HELD_OUT_REPO",
    "RunSummary",
    "build_label_ledger",
    "write_run_summary_md",
]


@dataclass(frozen=True, slots=True)
class RunSummary:
    """As-is record of one label-pipeline run (no narrative).

    ``file_counts`` is the *sorted* tuple of the labeled instances'
    ``file_count_at_base`` values (compact; raw per-instance values stay in
    the ledger). :meth:`file_count_stats` derives count / min / max / median /
    quartiles (linear interpolation, ``statistics.quantiles`` method
    ``"inclusive"`` — numpy's default type-7). ``code_commit`` is the git
    HEAD at call time (``"unknown"`` when git is unavailable).
    """

    total_held_out: int
    labeled: int
    excluded_by_reason: dict[str, int]
    function_parse_error_instances: int
    reserve_count: int
    file_counts: tuple[int, ...]
    wall_seconds: float
    cache_root: str
    code_commit: str

    def file_count_stats(self) -> dict[str, float | int]:
        """Summary statistics over :attr:`file_counts`.

        Returns a dict with ``count``, ``min``, ``max``, ``median`` and
        ``q1`` / ``q3``. Quartiles use linear interpolation (``"inclusive"``
        method). An empty input yields all-zero values (never ``None``), so
        every value is numeric and serializable as-is.
        """
        if not self.file_counts:
            return {"count": 0, "min": 0, "max": 0, "median": 0, "q1": 0, "q3": 0}
        n = len(self.file_counts)
        if n == 1:
            v = float(self.file_counts[0])
            return {"count": 1, "min": v, "max": v, "median": v, "q1": v, "q3": v}
        return {
            "count": n,
            "min": min(self.file_counts),
            "max": max(self.file_counts),
            "median": statistics.median(self.file_counts),
            "q1": statistics.quantiles(self.file_counts, n=4, method="inclusive")[0],
            "q3": statistics.quantiles(self.file_counts, n=4, method="inclusive")[2],
        }


def _code_commit() -> str:
    """Capture ``git rev-parse HEAD`` at call time; ``"unknown"`` if git is unavailable."""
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


def _strip_prefix(path: str) -> str:
    """Strip a leading ``a/`` or ``b/`` VCS prefix from a diff path."""
    return path[2:] if path.startswith(("a/", "b/")) else path


def _pre_ranges_for(instance: ProInstance, gold_file: str) -> tuple[tuple[int, int], ...]:
    """Pre-image line intervals of the gold-patch hunk(s) touching ``gold_file``.

    The gold file set is the E2 one (modified + deleted, test-filtered), so
    ``gold_file`` names a path that appears on the hunk's source side; the
    pre-ranges come from that side (``hunk_pre_ranges`` is source-side by
    definition). A gold file absent from the patch yields ``()`` (no
    functions — correct, since an E2 gold file always originates in the
    patch).
    """
    for pf in PatchSet(instance.patch):
        if _strip_prefix(pf.source_file) == gold_file:
            return hunk_pre_ranges(pf)
    return ()


def _extract_gold(
    record: LabelRecord,
    instance: ProInstance,
    ws_root: Path,
) -> tuple[tuple[str, ...], bool]:
    """Gold-function ids for a labeled instance, with per-file parse tolerance.

    For every gold file (from the E2 record) the base source is read from
    the workspace and run through E3's :func:`extract_gold_functions` (the
    graph's file-node existence was verified by the caller). A per-file M1
    :class:`ParseError` records that file's contribution as absent and the
    instance is NOT excluded; the second return value reports whether any
    file failed to parse (the caller bumps
    ``function_parse_error_instances``).

    Returns ``(sorted union over gold files, had_parse_error)``.
    """
    collected: set[str] = set()
    had_parse_error = False
    for gold_file in record.gold_files:
        try:
            source = (ws_root / gold_file).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            # The graph says the file node exists, so a read failure here is
            # an environmental anomaly of this file: its function
            # contribution is absent and the instance survives.
            had_parse_error = True
            continue
        try:
            collected.update(
                extract_gold_functions(source, _pre_ranges_for(instance, gold_file), gold_file)
            )
        except ParseError:
            # Per-file parse failure: that file's functions are absent; the
            # instance is still labeled with what did parse.
            had_parse_error = True
            continue
    return tuple(sorted(collected)), had_parse_error


def _process_one(
    instance: ProInstance,
    cache_root: Path,
    fetcher: FetchFn,
) -> tuple[LabelRecord, bool]:
    """Process one instance IN ISOLATION; return ``(record, had_parse_error)``.

    Any exception raised anywhere in the body becomes an exclusion with a
    stable reason string; the batch never crashes on one bad instance.
    Reason priority (first match wins):

    1. E2 reasons (``empty_fail_to_pass`` / ``patch_parse_error`` /
       ``no_eligible_gold_files``) — decided before any workspace is
       touched, verbatim from
       :func:`~patchwork.evalcorpus.labels.build_labels`;
    2. ``workspace_failed`` — workspace preparation or graph build raised;
    3. ``gold_file_missing_from_graph`` — a gold file is not a FILE node of
       the base graph;
    4. (catch-all) any other unexpected exception → ``workspace_failed``.
    """
    try:
        base = build_labels([instance])[0]
        if base.exclusion_reason is not None:
            return base, False

        # Labeled by E2: workspace + base graph (any raise → workspace_failed).
        ws_root = prepare_workspace(
            instance.repo, instance.base_commit, cache_root, fetcher=fetcher
        )
        graph = build_graph(ws_root)
        file_count = sum(1 for n in graph.nodes() if n.kind == NodeKind.MODULE)

        # Verify every gold file is a file node of the base graph.
        missing = [gf for gf in base.gold_files if not graph.has_node(gf)]
        if missing:
            return _excluded(base, "gold_file_missing_from_graph"), False

        gold_functions, had_parse_error = _extract_gold(base, instance, ws_root)
        return (
            LabelRecord(
                instance_id=base.instance_id,
                repo=base.repo,
                base_commit=base.base_commit,
                held_out=base.held_out,
                gold_files=base.gold_files,
                added_files=base.added_files,
                fail_to_pass_count=base.fail_to_pass_count,
                exclusion_reason=None,
                gold_non_python=base.gold_non_python,
                gold_functions=gold_functions,
                file_count_at_base=file_count,
            ),
            had_parse_error,
        )
    except Exception:
        # Catch-all isolation: whatever failed (fetch, extract, graph build,
        # anything unexpected) becomes a stable exclusion.
        try:
            base = build_labels([instance])[0]
        except Exception:
            # Even E2 labeling of this instance blew up (should not happen —
            # E2 is total): fall back to a minimally constructed record.
            base = LabelRecord(
                instance_id=instance.instance_id,
                repo=instance.repo,
                base_commit=instance.base_commit,
                held_out=instance.repo == HELD_OUT_REPO,
                gold_files=(),
                added_files=(),
                fail_to_pass_count=len(instance.fail_to_pass),
                exclusion_reason="workspace_failed",
            )
            return base, False
        if base.exclusion_reason is not None:
            # E2 already decided a stable reason — keep it (it cannot be a
            # pipeline-level failure, E2 is total).
            return base, False
        return _excluded(base, "workspace_failed"), False


def _excluded(base: LabelRecord, reason: str) -> LabelRecord:
    """Re-emit ``base`` as an exclusion under a pipeline-level reason."""
    return LabelRecord(
        instance_id=base.instance_id,
        repo=base.repo,
        base_commit=base.base_commit,
        held_out=base.held_out,
        gold_files=base.gold_files,
        added_files=base.added_files,
        fail_to_pass_count=base.fail_to_pass_count,
        exclusion_reason=reason,
        gold_non_python=base.gold_non_python,
        gold_functions=(),
        file_count_at_base=None,
    )


def build_label_ledger(
    pin_doc: Path,
    raw_parquet: Path,
    cache_root: Path,
    only_held_out: bool = True,
    fetcher: FetchFn = fetch_tarball,
) -> tuple[list[LabelRecord], RunSummary]:
    """Run the label pipeline over the pinned corpus.

    Steps:

    1. ``load_pin`` + ``load_corpus`` (E1: hash-then-parse, count assertions);
    2. filter to held-out (``repo == "qutebrowser/qutebrowser"``) when
       ``only_held_out`` (default) — ``reserve_count`` is the corpus size
       minus the held-out count; with ``only_held_out=False`` the whole
       Python subset is processed and ``reserve_count`` is 0;
    3. process the selected instances in sorted ``instance_id`` order, each
       in isolation (:func:`_process_one`) — ``wall_seconds`` is measured
       around this loop only;
    4. assemble the :class:`RunSummary` and return ``(records, summary)``.

    ``records`` is sorted by ``instance_id``. ``file_counts`` in the summary
    is the sorted tuple of the labeled instances' ``file_count_at_base``
    values.
    """
    pin = load_pin(pin_doc)
    instances = load_corpus(raw_parquet, pin)

    held_out = [i for i in instances if i.repo == HELD_OUT_REPO]
    if only_held_out:
        selected = held_out
        reserve_count = len(instances) - len(held_out)
    else:
        selected = instances
        reserve_count = 0

    records: list[LabelRecord] = []
    function_parse_error_instances = 0
    wall_t0 = time.perf_counter()
    for instance in sorted(selected, key=lambda i: i.instance_id):
        record, had_parse_error = _process_one(instance, cache_root, fetcher)
        records.append(record)
        if record.exclusion_reason is None and had_parse_error:
            function_parse_error_instances += 1
    wall_seconds = time.perf_counter() - wall_t0

    labeled = [r for r in records if r.exclusion_reason is None]
    excluded_by_reason: dict[str, int] = {}
    for r in records:
        if r.exclusion_reason is not None:
            excluded_by_reason[r.exclusion_reason] = (
                excluded_by_reason.get(r.exclusion_reason, 0) + 1
            )

    summary = RunSummary(
        total_held_out=len(selected),
        labeled=len(labeled),
        excluded_by_reason=excluded_by_reason,
        function_parse_error_instances=function_parse_error_instances,
        reserve_count=reserve_count,
        file_counts=tuple(
            sorted(r.file_count_at_base for r in labeled if r.file_count_at_base is not None)
        ),
        wall_seconds=round(wall_seconds, 6),
        cache_root=str(cache_root),
        code_commit=_code_commit(),
    )
    return records, summary


def write_run_summary_md(summary: RunSummary, path: Path) -> None:
    """Write the run summary as an as-is markdown record (no narrative).

    Emits three tables: scalar counts, exclusion reasons, and file-count
    statistics. No prose.
    """
    stats = summary.file_count_stats()
    lines: list[str] = [
        "# Run summary",
        "",
        "## Counts",
        "",
        "| field | value |",
        "|---|---|",
        f"| total_held_out | {summary.total_held_out} |",
        f"| labeled | {summary.labeled} |",
        f"| reserve_count | {summary.reserve_count} |",
        f"| function_parse_error_instances | {summary.function_parse_error_instances} |",
        f"| wall_seconds | {summary.wall_seconds} |",
        f"| cache_root | {summary.cache_root} |",
        f"| code_commit | {summary.code_commit} |",
        "",
        "## Exclusions",
        "",
        "| reason | count |",
        "|---|---|",
    ]
    if summary.excluded_by_reason:
        for reason in sorted(summary.excluded_by_reason):
            lines.append(f"| {reason} | {summary.excluded_by_reason[reason]} |")
    else:
        lines.append("| (none) | 0 |")
    lines += [
        "",
        "## File-count stats (labeled instances)",
        "",
        "| stat | value |",
        "|---|---|",
        f"| count | {stats['count']} |",
        f"| min | {stats['min']} |",
        f"| max | {stats['max']} |",
        f"| median | {stats['median']} |",
        f"| q1 | {stats['q1']} |",
        f"| q3 | {stats['q3']} |",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
