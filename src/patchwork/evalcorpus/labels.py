"""Gold-file label extraction and per-instance exclusion ledger (E2).

Implements the pre-registered *Labels* contract
(``docs/eval/preregistration-swebench-pro.md``): ground truth is derived from
dataset fields only — the gold patch's file set (test files excluded by the
frozen rule of the Pin section) and the non-empty ``fail_to_pass`` assertion.

Excluded instances are never silently dropped: each becomes a
:class:`LabelRecord` with a machine-readable ``exclusion_reason``
(``empty_fail_to_pass`` / ``patch_parse_error`` / ``no_eligible_gold_files``),
which downstream consumers turn into the published exclusion ledger.

Added files are deliberately kept in a separate ``added_files`` ledger: they
do not exist in the base graph, so they cannot participate in retrieval
labeling at ``base_commit``.

Addendum A (pre-eval refinement): the system under test is a *Python*
code-graph retrieval substrate, so an **eligible gold** file is a non-test
``.py`` file. Touched (modified/deleted/added) non-``.py`` files are never
retrieval candidates; they are recorded in ``gold_non_python`` for
transparency, not excluded. An instance with zero *eligible* golds is
excluded as ``no_eligible_gold_files`` (which supersedes the pre-refinement
``no_gold_files`` reason: a pure-test patch and an all-non-``.py`` patch now
land in the same bucket).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from unidiff.constants import DEV_NULL
from unidiff.patch import PatchSet

if TYPE_CHECKING:
    from .corpus import ProInstance


@dataclass(frozen=True, slots=True)
class PatchFileSet:
    """File-level classification of a parsed unified diff.

    All paths are repo-relative (the ``a/``/``b/`` prefixes are stripped) and
    tuples are sorted for determinism.

    ``renamed_from`` maps each pre-rename path to its post-rename path.
    Chosen semantics: unidiff surfaces renames (``is_rename`` is True, neither
    side is ``/dev/null``), so a rename is recorded as the *post*-rename path
    in ``added`` plus a ``renamed_from`` entry; the pre-rename path is *not*
    additionally counted as deleted.
    """

    modified: tuple[str, ...]
    added: tuple[str, ...]
    deleted: tuple[str, ...]
    renamed_from: dict[str, str]


def _strip_prefix(path: str) -> str:
    """Strip a leading ``a/`` or ``b/`` VCS prefix from a diff path."""
    return path[2:] if path.startswith(("a/", "b/")) else path


def parse_patch_files(patch_text: str) -> PatchFileSet:
    """Parse a unified diff into :class:`PatchFileSet` using ``unidiff``.

    ``/dev/null`` is handled from the correct side: added files come from the
    ``+++`` (target) side, deleted files from the ``---`` (source) side.
    Parse errors (malformed hunks, etc.) propagate as exceptions; the caller
    (see :func:`build_labels`) converts them into exclusions.
    """
    patch_set = PatchSet(patch_text)
    modified: list[str] = []
    added: list[str] = []
    deleted: list[str] = []
    renamed_from: dict[str, str] = {}
    for file in patch_set:
        source = file.source_file
        target = file.target_file
        if file.is_rename:
            old = _strip_prefix(source)
            new = _strip_prefix(target)
            renamed_from[old] = new
            added.append(new)
        elif source == DEV_NULL:
            added.append(_strip_prefix(target))
        elif target == DEV_NULL:
            deleted.append(_strip_prefix(source))
        else:
            modified.append(_strip_prefix(target))
    return PatchFileSet(
        modified=tuple(sorted(modified)),
        added=tuple(sorted(added)),
        deleted=tuple(sorted(deleted)),
        renamed_from=renamed_from,
    )


#: Frozen test-file rule, verbatim from the pre-registration Pin section
#: (item 6). A gold-patch file is a test file iff its basename starts with
#: ``test_``, its basename ends with ``_test.py``, or any path segment is one
#: of ``test``/``tests``/``testing``.
_TEST_SEGMENTS = ("test", "tests", "testing")


def is_test_file(path: str) -> bool:
    """Return True iff ``path`` is a test file under the frozen rule."""
    p = path.lower()
    base = p.split("/")[-1]
    segs = p.split("/")
    return (
        base.startswith("test_")
        or base.endswith("_test.py")
        or any(s in _TEST_SEGMENTS for s in segs)
    )


def is_eligible_gold(path: str) -> bool:
    """Return True iff ``path`` is an eligible gold file (Addendum A).

    An eligible gold is a non-test ``.py`` file: the system under test is a
    Python code-graph retrieval substrate, so only ``.py`` files can be
    retrieval candidates (and graph nodes). The ``.py`` check is a *full
    suffix* comparison on the whole path — ``foo.py`` is eligible, but a
    near-miss such as ``foo.py.bak`` is not. Non-``.py`` touched files are
    never eligible; they are recorded in ``gold_non_python`` instead.
    """
    return not is_test_file(path) and path.endswith(".py")


@dataclass(frozen=True, slots=True)
class LabelRecord:
    """One instance's labels or exclusion entry (published exclusion ledger).

    ``gold_files`` is the pre-registered *eligible* gold file set (Addendum
    A): non-test ``.py`` files among the modified + deleted patch files.
    ``gold_non_python`` records the non-test touched files that are *not*
    eligible gold (anything not ending in ``.py``), gathered from ALL
    categories (modified + deleted + added), deduplicated and sorted —
    transparency, not exclusion. ``added_files`` semantics are UNCHANGED by
    Addendum A: all added files minus test files (a separate ledger, since
    added files do not exist in the graph at ``base_commit``). NOTE: a
    non-``.py`` added file therefore appears in BOTH ``added_files`` and
    ``gold_non_python`` (a genuine, intentional overlap). ``exclusion_reason``
    is None for labeled instances; the per-instance validity assertions are:
    non-empty ``fail_to_pass`` and a non-empty *eligible* gold file set.
    """

    instance_id: str
    repo: str
    base_commit: str
    held_out: bool
    gold_files: tuple[str, ...]
    added_files: tuple[str, ...]
    fail_to_pass_count: int
    exclusion_reason: str | None
    # Addendum A: non-eligible (non-``.py``) touched files, recorded for
    # transparency. Declared after the no-default fields (with a default) so
    # existing positional/kw constructors stay valid.
    gold_non_python: tuple[str, ...] = ()
    # E4b-1 ledger extension (populated by the evaluation pipeline slice):
    # ``gold_functions`` holds the structural gold-function node ids (E3) and
    # ``file_count_at_base`` the base-graph file count used by the size
    # stratum. Defaults keep existing constructors valid; ``build_labels``
    # does not populate them yet.
    gold_functions: tuple[str, ...] = ()
    file_count_at_base: int | None = None


def build_labels(instances: list[ProInstance]) -> list[LabelRecord]:
    """Build the per-instance label records, sorted by ``instance_id``.

    Per instance: parse the gold patch; a ``fail_to_pass`` that is empty
    excludes the instance (``empty_fail_to_pass``), a patch that fails to
    parse excludes it (``patch_parse_error`` — the batch never crashes on a
    single bad patch), and a patch with no *eligible* (non-test ``.py``)
    modified + deleted files excludes it (``no_eligible_gold_files``,
    Addendum A). All other instances are labeled.
    """
    records: list[LabelRecord] = []
    for instance in instances:
        held_out = instance.repo == "qutebrowser/qutebrowser"
        if not instance.fail_to_pass:
            records.append(
                LabelRecord(
                    instance_id=instance.instance_id,
                    repo=instance.repo,
                    base_commit=instance.base_commit,
                    held_out=held_out,
                    gold_files=(),
                    added_files=(),
                    fail_to_pass_count=0,
                    exclusion_reason="empty_fail_to_pass",
                )
            )
            continue

        try:
            file_set = parse_patch_files(instance.patch)
        except Exception:
            records.append(
                LabelRecord(
                    instance_id=instance.instance_id,
                    repo=instance.repo,
                    base_commit=instance.base_commit,
                    held_out=held_out,
                    gold_files=(),
                    added_files=(),
                    fail_to_pass_count=len(instance.fail_to_pass),
                    exclusion_reason="patch_parse_error",
                )
            )
            continue

        gold_files = tuple(
            sorted(p for p in (*file_set.modified, *file_set.deleted) if is_eligible_gold(p))
        )
        # ``added_files`` semantics are UNCHANGED by Addendum A: all added
        # files minus test files (the ledger is not restricted to ``.py``).
        added_files = tuple(sorted(p for p in file_set.added if not is_test_file(p)))
        # Addendum A: non-eligible (non-``.py``) non-test touched files from
        # ALL categories (modified + deleted + added), deduplicated, sorted.
        gold_non_python = tuple(
            sorted(
                {
                    p
                    for p in (*file_set.modified, *file_set.deleted, *file_set.added)
                    if not is_test_file(p) and not p.endswith(".py")
                }
            )
        )
        if not gold_files:
            records.append(
                LabelRecord(
                    instance_id=instance.instance_id,
                    repo=instance.repo,
                    base_commit=instance.base_commit,
                    held_out=held_out,
                    gold_files=(),
                    added_files=added_files,
                    fail_to_pass_count=len(instance.fail_to_pass),
                    exclusion_reason="no_eligible_gold_files",
                    gold_non_python=gold_non_python,
                )
            )
        else:
            records.append(
                LabelRecord(
                    instance_id=instance.instance_id,
                    repo=instance.repo,
                    base_commit=instance.base_commit,
                    held_out=held_out,
                    gold_files=gold_files,
                    added_files=added_files,
                    fail_to_pass_count=len(instance.fail_to_pass),
                    exclusion_reason=None,
                    gold_non_python=gold_non_python,
                )
            )
    return sorted(records, key=lambda r: r.instance_id)


def _record_as_json_object(record: LabelRecord) -> dict[str, object]:
    """Serialize a record with stable field order (dataclass declaration)."""
    return {
        "instance_id": record.instance_id,
        "repo": record.repo,
        "base_commit": record.base_commit,
        "held_out": record.held_out,
        "gold_files": list(record.gold_files),
        "added_files": list(record.added_files),
        "fail_to_pass_count": record.fail_to_pass_count,
        "exclusion_reason": record.exclusion_reason,
        "gold_non_python": list(record.gold_non_python),
        "gold_functions": list(record.gold_functions),
        "file_count_at_base": record.file_count_at_base,
    }


def write_labels_jsonl(records: list[LabelRecord], path: Path) -> None:
    """Write one JSON object per record, one line each, newline-terminated.

    Fields are written in the frozen :class:`LabelRecord` declaration order;
    sorted tuples are serialized as JSON lists; ``exclusion_reason`` is
    JSON ``null`` when the instance is labeled.
    """
    lines = [json.dumps(_record_as_json_object(r), separators=(",", ":")) for r in records]
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
