"""E2 gold-file label extraction and exclusion ledger: red-first tests.

All fixtures are synthetic unified-diff strings — the real corpus snapshot is
never touched (no network, no data pull). The test-file rule is the one
pre-registered verbatim in ``docs/eval/preregistration-swebench-pro.md``
(Pin section, item 6); the exclusion reasons implement the pre-registered
*Labels* per-instance validity assertions and published exclusion ledger.

Covered:

1. ``parse_patch_files`` — modified / added / deleted / rename classification,
   ``a/``/``b/`` prefix stripping, ``/dev/null`` handling, multi-file patches,
   and parse-error propagation;
2. ``is_test_file`` — each frozen rule branch and near-misses;
3. ``build_labels`` — labeled instances, per-instance exclusions
   (``empty_fail_to_pass``, ``patch_parse_error``,
   ``no_eligible_gold_files``), held-out flag, sorted output;
4. ``write_labels_jsonl`` — exact field order, ``null`` exclusion reasons,
   lists for tuples, newline termination, JSONL roundtrip fidelity, and
   byte-identical output across two runs;
5. Addendum A gold-file eligibility — ``is_eligible_gold`` (non-test AND
   ``.py``), the ``gold_non_python`` ledger field, and the superseded
   ``no_eligible_gold_files`` exclusion reason.

Rename adjudication (E4b-1, recorded run summary): the pinned held-out corpus
(79 qutebrowser instances, pin-verified against
``docs/eval/preregistration-swebench-pro.md`` and
``data/swe-bench-pro/raw/v1-test-00000-of-00001.parquet``) contains
``rename_cases: 0`` — no gold patch hunk has ``is_rename`` set, so the
rename semantics of ``parse_patch_files`` (old path counted as modified,
new path as added, ``renamed_from`` kept) is **unexercised on the held-out
corpus** and was left untouched by the E4b-1 adjudication. The synthetic
rename tests below therefore document the current (frozen) semantics, not
adjudicated behavior.
"""

from __future__ import annotations

import json
from pathlib import Path

from patchwork.evalcorpus import (
    LabelRecord,
    PatchFileSet,
    build_labels,
    is_eligible_gold,
    is_test_file,
    parse_patch_files,
    write_labels_jsonl,
)
from patchwork.evalcorpus.corpus import ProInstance

# ---------------------------------------------------------------------------
# Synthetic diff fixtures
# ---------------------------------------------------------------------------

MODIFIED = (
    "diff --git a/src/app.py b/src/app.py\n"
    "index 1111111..2222222 100644\n"
    "--- a/src/app.py\n"
    "+++ b/src/app.py\n"
    "@@ -1,3 +1,3 @@\n"
    " a = 1\n"
    "-b = 2\n"
    "+b = 3\n"
    " c = 3\n"
)

ADDED = (
    "diff --git a/new_module.py b/new_module.py\n"
    "new file mode 100644\n"
    "index 0000000..abc1234\n"
    "--- /dev/null\n"
    "+++ b/new_module.py\n"
    "@@ -0,0 +1 @@\n"
    "+print('hi')\n"
)

DELETED = (
    "diff --git a/old_module.py b/old_module.py\n"
    "deleted file mode 100644\n"
    "index abc1234..0000000\n"
    "--- a/old_module.py\n"
    "+++ /dev/null\n"
    "@@ -1 +0,0 @@\n"
    "-print('bye')\n"
)

# A rename: neither added nor deleted by unidiff's own classification.
RENAME = (
    "diff --git a/src/old_name.py b/src/new_name.py\n"
    "similarity index 90%\n"
    "rename from src/old_name.py\n"
    "rename to src/new_name.py\n"
    "index 1111111..2222222 100644\n"
    "--- a/src/old_name.py\n"
    "+++ b/src/new_name.py\n"
    "@@ -1 +1 @@\n"
    "-x = 1\n"
    "+x = 2\n"
)

# Two ``diff --git`` file sections in one patch (modified + added).
MULTI_FILE = MODIFIED + ADDED

# Malformed: the hunk header claims 3 deleted lines, only 1 is present.
MALFORMED = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,3 +1,1 @@\n-1\n"

# A patch whose files are all test files → ``no_eligible_gold_files``.
ALL_TEST_FILES = (
    (
        "diff --git a/tests/test_a.py b/tests/test_a.py\n"
        "index 1111111..2222222 100644\n"
        "--- a/tests/test_a.py\n"
        "+++ b/tests/test_a.py\n"
        "@@ -1 +1 @@\n"
        "-x = 1\n"
        "+x = 2\n"
    )
    + (
        "diff --git a/test_b.py b/test_b.py\n"
        "index 1111111..2222222 100644\n"
        "--- a/test_b.py\n"
        "+++ b/test_b.py\n"
        "@@ -1 +1 @@\n"
        "-y = 1\n"
        "+y = 2\n"
    )
    + (
        "diff --git a/pkg/mod_test.py b/pkg/mod_test.py\n"
        "index 1111111..2222222 100644\n"
        "--- a/pkg/mod_test.py\n"
        "+++ b/pkg/mod_test.py\n"
        "@@ -1 +1 @@\n"
        "-z = 1\n"
        "+z = 2\n"
    )
)


# Addendum A fixtures: non-``.py`` touched files (documentation / config).
MODIFIED_ASCIIDOC = (
    "diff --git a/docs/user/manual.asciidoc b/docs/user/manual.asciidoc\n"
    "index 1111111..2222222 100644\n"
    "--- a/docs/user/manual.asciidoc\n"
    "+++ b/docs/user/manual.asciidoc\n"
    "@@ -1 +1 @@\n"
    "-old text\n"
    "+new text\n"
)

MODIFIED_YML = (
    "diff --git a/setup.cfg b/setup.cfg\n"
    "index 1111111..2222222 100644\n"
    "--- a/setup.cfg\n"
    "+++ b/setup.cfg\n"
    "@@ -1 +1 @@\n"
    "-key = 1\n"
    "+key = 2\n"
)

# Non-``.py`` ADDED file (documentation) plus a ``.py`` ADDED file.
ADDED_DOC = (
    "diff --git a/docs/new_manual.asciidoc b/docs/new_manual.asciidoc\n"
    "new file mode 100644\n"
    "index 0000000..abc1234\n"
    "--- /dev/null\n"
    "+++ b/docs/new_manual.asciidoc\n"
    "@@ -0,0 +1 @@\n"
    "+new manual\n"
)

# ``.py``-adjacent near-miss suffixes: ``.py`` near-miss must NOT be eligible.
MODIFIED_PY_BAK = (
    "diff --git a/src/app.py.bak b/src/app.py.bak\n"
    "index 1111111..2222222 100644\n"
    "--- a/src/app.py.bak\n"
    "+++ b/src/app.py.bak\n"
    "@@ -1 +1 @@\n"
    "-x = 1\n"
    "+x = 2\n"
)


def _instance(
    instance_id: str,
    *,
    repo: str = "qutebrowser/qutebrowser",
    base_commit: str = "c0ffee00",
    patch: str = MODIFIED,
    fail_to_pass: list[str] | None = None,
) -> ProInstance:
    """Build a synthetic :class:`ProInstance` (dataset-field shaped)."""
    return ProInstance(
        instance_id=instance_id,
        repo=repo,
        base_commit=base_commit,
        problem_statement="synthetic issue",
        patch=patch,
        test_patch="",
        fail_to_pass=tuple(fail_to_pass if fail_to_pass is not None else ["tests/test_x.py::t1"]),
        repo_language="python",
    )


# ---------------------------------------------------------------------------
# (a) parse_patch_files
# ---------------------------------------------------------------------------


def test_parse_modified_file() -> None:
    p = parse_patch_files(MODIFIED)
    assert isinstance(p, PatchFileSet)
    assert p.modified == ("src/app.py",)
    assert p.added == ()
    assert p.deleted == ()
    assert p.renamed_from == {}


def test_parse_added_file() -> None:
    p = parse_patch_files(ADDED)
    assert p.added == ("new_module.py",)
    assert p.modified == ()
    assert p.deleted == ()
    assert p.renamed_from == {}


def test_parse_deleted_file() -> None:
    p = parse_patch_files(DELETED)
    assert p.deleted == ("old_module.py",)
    assert p.added == ()
    assert p.modified == ()
    assert p.renamed_from == {}


def test_parse_rename() -> None:
    # Chosen semantics: a rename is recorded as the post-rename path in
    # ``added`` plus a ``renamed_from`` mapping (old → new); the old path is
    # not separately counted as deleted.
    p = parse_patch_files(RENAME)
    assert p.added == ("src/new_name.py",)
    assert p.deleted == ()
    assert p.modified == ()
    assert p.renamed_from == {"src/old_name.py": "src/new_name.py"}


def test_parse_multi_file() -> None:
    p = parse_patch_files(MULTI_FILE)
    assert p.modified == ("src/app.py",)
    assert p.added == ("new_module.py",)
    assert p.deleted == ()


def test_parse_sorted_output() -> None:
    # Two added files in reverse alphabetical order must come out sorted.
    patch = (
        "diff --git a/zeta.py b/zeta.py\n"
        "new file mode 100644\n"
        "index 0000000..abc1234\n"
        "--- /dev/null\n"
        "+++ b/zeta.py\n"
        "@@ -0,0 +1 @@\n"
        "+1\n"
        "diff --git a/alpha.py b/alpha.py\n"
        "new file mode 100644\n"
        "index 0000000..abc1234\n"
        "--- /dev/null\n"
        "+++ b/alpha.py\n"
        "@@ -0,0 +1 @@\n"
        "+1\n"
    )
    assert parse_patch_files(patch).added == ("alpha.py", "zeta.py")


def test_parse_propagates_parse_error() -> None:
    try:
        parse_patch_files(MALFORMED)
    except Exception:
        return
    raise AssertionError("parse_patch_files must propagate parse errors")


def test_parse_empty_string() -> None:
    p = parse_patch_files("")
    assert (p.modified, p.added, p.deleted, p.renamed_from) == ((), (), (), {})


# ---------------------------------------------------------------------------
# (b) is_test_file — the frozen pre-registered rule
# ---------------------------------------------------------------------------


def test_is_test_file_branches() -> None:
    # test_ prefix
    assert is_test_file("tests/test_foo.py")
    # _test.py suffix
    assert is_test_file("pkg/mod_test.py")
    # test / tests / testing segments
    assert is_test_file("test/whatever.py")
    assert is_test_file("tests/whatever.py")
    assert is_test_file("testing/whatever.py")
    assert is_test_file("src/tests/helpers.py")
    # top-level segment counts too
    assert is_test_file("testing")


def test_is_test_file_near_misses() -> None:
    # "contest" is not the "test" segment.
    assert not is_test_file("contest/config.py")
    # "latest" does not end with "test" (the rule is "_test.py").
    assert not is_test_file("src/latest_thing.py")
    # prefix must be exactly "test_" (no test segments on this path).
    assert not is_test_file("src/pretestfoo.py")
    # unrelated plain path.
    assert not is_test_file("src/app.py")


# ---------------------------------------------------------------------------
# (c) build_labels
# ---------------------------------------------------------------------------


def test_build_labels_labeled_instance() -> None:
    records = build_labels([_instance("qute-1", patch=MODIFIED + ADDED)])
    assert len(records) == 1
    r = records[0]
    assert r.held_out is True
    assert r.exclusion_reason is None
    assert r.gold_files == ("src/app.py",)
    assert r.added_files == ("new_module.py",)
    assert r.fail_to_pass_count == 1
    assert r.instance_id == "qute-1"
    assert r.repo == "qutebrowser/qutebrowser"
    assert r.base_commit == "c0ffee00"


def test_build_labels_held_out_flag() -> None:
    records = build_labels(
        [
            _instance("qb-1", repo="qutebrowser/qutebrowser"),
            _instance("ans-1", repo="ansible/ansible"),
        ]
    )
    by_id = {r.instance_id: r for r in records}
    assert by_id["qb-1"].held_out is True
    assert by_id["ans-1"].held_out is False


def test_build_labels_empty_fail_to_pass_excluded() -> None:
    records = build_labels(
        [
            _instance("a-1", fail_to_pass=[]),
            _instance("b-1"),
        ]
    )
    by_id = {r.instance_id: r for r in records}
    assert by_id["a-1"].exclusion_reason == "empty_fail_to_pass"
    assert by_id["b-1"].exclusion_reason is None


def test_build_labels_patch_parse_error_excluded() -> None:
    records = build_labels(
        [
            _instance("bad-1", patch=MALFORMED),
            _instance("good-1"),
        ]
    )
    by_id = {r.instance_id: r for r in records}
    assert by_id["bad-1"].exclusion_reason == "patch_parse_error"
    assert by_id["good-1"].exclusion_reason is None


def test_build_labels_no_eligible_gold_files_pure_test_excluded() -> None:
    # Addendum A: a pure-test patch lands in the same bucket as an
    # all-non-``.py`` patch — ``no_eligible_gold_files`` supersedes the
    # pre-refinement ``no_gold_files`` reason.
    records = build_labels([_instance("t-1", patch=ALL_TEST_FILES)])
    assert len(records) == 1
    assert records[0].exclusion_reason == "no_eligible_gold_files"
    # The added-file ledger is test-filtered as well.
    assert records[0].added_files == ()
    # No non-``.py`` touched files here either.
    assert records[0].gold_non_python == ()


def test_build_labels_rename_gold_files() -> None:
    records = build_labels([_instance("r-1", patch=RENAME)])
    # Post-rename path is added (not a gold file at base); no deleted gold.
    assert records[0].exclusion_reason == "no_eligible_gold_files"
    assert records[0].gold_files == ()
    assert records[0].added_files == ("src/new_name.py",)
    assert records[0].gold_non_python == ()


# ---------------------------------------------------------------------------
# (e) Addendum A — gold-file eligibility
# ---------------------------------------------------------------------------


def test_is_eligible_gold_branches() -> None:
    # Eligible gold = non-test AND path ends with ``.py`` (full-suffix check).
    assert is_eligible_gold("src/app.py")
    assert is_eligible_gold("pkg/mod.py")
    # ``.py`` near-miss: the suffix must be exactly ``.py``.
    assert not is_eligible_gold("src/app.py.bak")
    assert not is_eligible_gold("src/app.pyi")
    # Non-``.py`` touched files are never eligible.
    assert not is_eligible_gold("docs/user/manual.asciidoc")
    assert not is_eligible_gold("setup.cfg")
    # Test files are never eligible, even ``.py`` ones.
    assert not is_eligible_gold("tests/test_a.py")
    assert not is_eligible_gold("pkg/mod_test.py")
    assert not is_eligible_gold("testing/x.py")


def test_build_labels_mixed_gold_labeled() -> None:
    # Mixed gold set (the corpus fact Addendum A refines): a modified
    # ``.py`` plus a modified non-``.py`` file. The instance is labeled;
    # the eligible gold is the ``.py`` file, the non-``.py`` file is
    # recorded in ``gold_non_python`` (transparency, not exclusion).
    records = build_labels([_instance("m-1", patch=MODIFIED + MODIFIED_ASCIIDOC)])
    assert len(records) == 1
    r = records[0]
    assert r.exclusion_reason is None
    assert r.gold_files == ("src/app.py",)
    assert r.gold_non_python == ("docs/user/manual.asciidoc",)
    assert r.added_files == ()


def test_build_labels_non_py_added_in_gold_non_python() -> None:
    # ``added_files`` semantics are unchanged by Addendum A (all added minus
    # test files), so a non-``.py`` ADDED file appears in ``gold_non_python``
    # (gathered from all categories) AND — the documented overlap — in
    # ``added_files``. The ``.py`` ADDED file appears in ``added_files`` but
    # not ``gold_non_python``.
    patch = MODIFIED + ADDED + ADDED_DOC
    records = build_labels([_instance("a-1", patch=patch)])
    r = records[0]
    assert r.exclusion_reason is None
    assert r.gold_files == ("src/app.py",)
    assert r.added_files == ("docs/new_manual.asciidoc", "new_module.py")
    assert r.gold_non_python == ("docs/new_manual.asciidoc",)


def test_build_labels_all_non_py_excluded() -> None:
    # An all-non-``.py`` patch (modified only) has zero eligible golds:
    # excluded as ``no_eligible_gold_files`` with ``gold_non_python``
    # populated (the non-``.py`` file is recorded, not silently dropped).
    records = build_labels([_instance("y-1", patch=MODIFIED_YML)])
    assert len(records) == 1
    r = records[0]
    assert r.exclusion_reason == "no_eligible_gold_files"
    assert r.gold_files == ()
    assert r.gold_non_python == ("setup.cfg",)


def test_build_labels_py_bak_not_eligible() -> None:
    # A ``.py``-adjacent near-miss (``.py.bak``) is not eligible gold;
    # ``foo.py`` in the same patch stays eligible, so the instance is
    # labeled and the near-miss lands in ``gold_non_python``.
    records = build_labels([_instance("n-1", patch=MODIFIED + MODIFIED_PY_BAK)])
    r = records[0]
    assert r.exclusion_reason is None
    assert r.gold_files == ("src/app.py",)
    assert r.gold_non_python == ("src/app.py.bak",)


def test_build_labels_sorted_output() -> None:
    records = build_labels(
        [
            _instance("z-2"),
            _instance("a-1"),
            _instance("m-3"),
        ]
    )
    assert [r.instance_id for r in records] == ["a-1", "m-3", "z-2"]


# ---------------------------------------------------------------------------
# (d) write_labels_jsonl
# ---------------------------------------------------------------------------

_EXPECTED_FIELDS = (
    "instance_id",
    "repo",
    "base_commit",
    "held_out",
    "gold_files",
    "added_files",
    "fail_to_pass_count",
    "exclusion_reason",
    # Addendum A: non-eligible (non-``.py``) touched files — transparency,
    # not exclusion. Declared after the no-default fields so existing
    # constructors stay valid (default empty tuple).
    "gold_non_python",
    # E4b-1 ledger extension: gold function labels (M2) and base graph file
    # count. Defaults stay empty until the pipeline slice populates them.
    "gold_functions",
    "file_count_at_base",
)


def test_jsonl_field_order_and_null_reason(tmp_path: Path) -> None:
    records = [
        _instance("i-1"),
        _instance("i-0", fail_to_pass=[]),
    ]
    out = tmp_path / "labels.jsonl"
    write_labels_jsonl(build_labels(records), out)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert out.read_text(encoding="utf-8").endswith("\n")
    assert len(lines) == 2
    by_id = {json.loads(line)["instance_id"]: json.loads(line) for line in lines}
    # Labeled record: stable field order, tuples as JSON lists.
    labeled = by_id["i-1"]
    assert list(labeled.keys()) == list(_EXPECTED_FIELDS)
    assert labeled["gold_files"] == ["src/app.py"]
    assert labeled["exclusion_reason"] is None
    # Excluded record: null reason.
    assert by_id["i-0"]["exclusion_reason"] == "empty_fail_to_pass"


def test_jsonl_roundtrip_preserves_records(tmp_path: Path) -> None:
    records = sorted(
        build_labels(
            [
                _instance("i-3"),
                _instance("i-1", fail_to_pass=[]),
                _instance("i-2", patch=ALL_TEST_FILES),
            ]
        ),
        key=lambda r: r.instance_id,
    )
    out = tmp_path / "labels.jsonl"
    write_labels_jsonl(records, out)
    # Tuples are serialized as JSON lists; restore the tuple shape to
    # compare record-for-record equality.
    roundtripped = [
        LabelRecord(
            **{
                **json.loads(line),
                "gold_files": tuple(json.loads(line)["gold_files"]),
                "added_files": tuple(json.loads(line)["added_files"]),
                "gold_non_python": tuple(json.loads(line)["gold_non_python"]),
                "gold_functions": tuple(json.loads(line)["gold_functions"]),
            }
        )
        for line in out.read_text(encoding="utf-8").splitlines()
    ]
    assert roundtripped == records
    assert all(isinstance(r, LabelRecord) for r in roundtripped)


def test_jsonl_deterministic_across_runs(tmp_path: Path) -> None:
    instances = [
        _instance("a-1"),
        _instance("b-1", fail_to_pass=[]),
        _instance("c-1", patch=ALL_TEST_FILES),
    ]
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"
    write_labels_jsonl(build_labels(instances), first)
    write_labels_jsonl(build_labels(instances), second)
    assert first.read_bytes() == second.read_bytes()


def test_record_new_fields_default() -> None:
    # E4b-1 ledger extension: gold_functions and file_count_at_base exist on
    # every record with defaults (empty tuple / None) until the pipeline
    # slice populates them; existing positional/kw constructors stay valid.
    records = build_labels([_instance("d-1")])
    assert records[0].gold_functions == ()
    assert records[0].file_count_at_base is None
    explicit = LabelRecord(
        instance_id="x-1",
        repo="r/r",
        base_commit="b",
        held_out=False,
        gold_files=("a.py",),
        added_files=(),
        fail_to_pass_count=2,
        exclusion_reason=None,
        gold_functions=("a.py::f",),
        file_count_at_base=42,
    )
    assert explicit.gold_functions == ("a.py::f",)
    assert explicit.file_count_at_base == 42


def test_record_gold_non_python_default() -> None:
    # Addendum A: ``gold_non_python`` defaults to the empty tuple, so
    # existing positional/kw constructors stay valid; ``build_labels``
    # populates it for every record.
    records = build_labels([_instance("d-2")])
    assert records[0].gold_non_python == ()
    explicit = LabelRecord(
        instance_id="x-2",
        repo="r/r",
        base_commit="b",
        held_out=False,
        gold_files=("a.py",),
        added_files=(),
        gold_non_python=("docs/x.asciidoc",),
        fail_to_pass_count=2,
        exclusion_reason=None,
    )
    assert explicit.gold_non_python == ("docs/x.asciidoc",)


def test_jsonl_new_fields_serialized(tmp_path: Path) -> None:
    # The new fields are serialized in the frozen declaration order and with
    # their default shapes: gold_functions as a JSON list, file_count_at_base
    # as JSON null.
    records = build_labels([_instance("n-1")])
    out = tmp_path / "labels.jsonl"
    write_labels_jsonl(records, out)
    obj = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert list(obj.keys()) == list(_EXPECTED_FIELDS)
    assert obj["gold_functions"] == []
    assert obj["file_count_at_base"] is None


def test_jsonl_empty(tmp_path: Path) -> None:
    out = tmp_path / "empty.jsonl"
    write_labels_jsonl([], out)
    assert out.read_text(encoding="utf-8") == ""
