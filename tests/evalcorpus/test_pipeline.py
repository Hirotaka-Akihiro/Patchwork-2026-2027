"""E4b-2 label-pipeline composition: red-first tests.

All fixtures are synthetic (tiny tar.gz trees built in-test, a synthetic
pin doc, a tiny pyarrow parquet). No real network, no real corpus.

Covered:
1. Green path — labeled instance with correct gold_files, gold_functions
   (M1 ``path#qualname`` format), file_count_at_base; excluded instances
   with correct reasons (``patch_parse_error``, ``gold_file_missing_from_graph``).
2. Batch isolation — a raising fake fetcher for one instance yields
   ``workspace_failed``; other instances are unaffected.
3. ``only_held_out=False`` — reserve instances are also processed.
4. Determinism — two runs produce byte-identical JSONL.
5. Summary numbers consistent with the ledger.
6. ``write_run_summary_md`` — table-form, no narrative.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
from collections.abc import Callable
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from patchwork.evalcorpus import write_labels_jsonl
from patchwork.evalcorpus.basesources import SourceFetchError
from patchwork.evalcorpus.pipeline import (
    RunSummary,
    build_label_ledger,
    write_run_summary_md,
)

FetchFn = Callable[[str, str, Path], Path]

# ---------------------------------------------------------------------------
# Constants: source files and patches
# ---------------------------------------------------------------------------

MOD_A = "pkg/mod_a.py"
MOD_B = "pkg/mod_b.py"
MISSING = "pkg/missing.py"
ANS_MOD = "lib/ansible.py"

MOD_A_SRC = "def alpha():\n    return 1\n\n\ndef beta():\n    return 2\n"
MOD_B_SRC = "class Gamma:\n    def greet(self):\n        return 'hi'\n"
ANS_MOD_SRC = "def main():\n    return 0\n"

CLEAN_PATCH = (
    f"diff --git a/{MOD_A} b/{MOD_A}\n"
    f"--- a/{MOD_A}\n"
    f"+++ b/{MOD_A}\n"
    f"@@ -1,2 +1,2 @@\n"
    f" def alpha():\n"
    f"-    return 1\n"
    f"+    return 2\n"
)

MISSING_PATCH = (
    f"diff --git a/{MISSING} b/{MISSING}\n"
    f"--- a/{MISSING}\n"
    f"+++ b/{MISSING}\n"
    f"@@ -1,1 +1,1 @@\n"
    f"-def old():\n"
    f"+def new():\n"
)

MALFORMED_PATCH = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,3 +1,1 @@\n-1\n"

ANS_PATCH = (
    f"diff --git a/{ANS_MOD} b/{ANS_MOD}\n"
    f"--- a/{ANS_MOD}\n"
    f"+++ b/{ANS_MOD}\n"
    f"@@ -1,2 +1,2 @@\n"
    f" def main():\n"
    f"-    return 0\n"
    f"+    return 1\n"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_tar(archive: Path, top: str, files: dict[str, str]) -> None:
    """Build a gzipped tar with a single top-level directory."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tf:
        for rel, content in files.items():
            data = content.encode("utf-8")
            info = tarfile.TarInfo(f"{top}/{rel}")
            info.size = len(data)
            tf.addfile(info, fileobj=io.BytesIO(data))


def _make_fetcher(
    tarballs: dict[tuple[str, str], Path],
) -> FetchFn:
    """Fake fetcher: copies the pre-built tarball for (repo, commit)."""

    def fetcher(repo_slug: str, commit: str, dest: Path) -> Path:
        key = (repo_slug, commit)
        if key not in tarballs:
            raise SourceFetchError(f"no tarball for {key}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tarballs[key], dest)
        return dest

    return fetcher


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_parquet(path: Path, rows: list[dict]) -> None:
    table = pa.table(
        {
            "instance_id": [r["instance_id"] for r in rows],
            "repo": [r["repo"] for r in rows],
            "base_commit": [r["base_commit"] for r in rows],
            "problem_statement": [r["problem_statement"] for r in rows],
            "patch": [r["patch"] for r in rows],
            "test_patch": [r["test_patch"] for r in rows],
            "fail_to_pass": [r["fail_to_pass"] for r in rows],
            "repo_language": [r["repo_language"] for r in rows],
        }
    )
    pq.write_table(table, path)


def _write_pin_doc(
    path: Path, raw_sha: str, *, python_subset: int, held_out: int, reserve: int
) -> None:
    block = {
        "pin_schema": 1,
        "dataset_id": "test/dataset",
        "revision": "abc123",
        "raw_parquet_sha256": raw_sha,
        "python_subset": python_subset,
        "held_out_qutebrowser": held_out,
        "reserve": reserve,
    }
    path.write_text(
        "# Pre-registration — synthetic\n\n"
        "## Data pinning (enforced mechanically)\n\n"
        "### Pin\n\n"
        "```json\n" + json.dumps(block, indent=2) + "\n```\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Fixture: the full synthetic environment
# ---------------------------------------------------------------------------

QB_REPO = "qutebrowser/qutebrowser"
ANS_REPO = "ansible/ansible"
QB_A = "aaa111"
QB_B = "bbb222"
QB_C = "ccc333"
ANS_A = "ddd444"


def _base_rows() -> list[dict]:
    """The four synthetic instances (3 qutebrowser + 1 ansible)."""
    return [
        {
            "instance_id": "qb-01",
            "repo": QB_REPO,
            "base_commit": QB_A,
            "problem_statement": "clean issue",
            "patch": CLEAN_PATCH,
            "test_patch": "",
            "fail_to_pass": ["tests/test_a.py::t1"],
            "repo_language": "python",
        },
        {
            "instance_id": "qb-02",
            "repo": QB_REPO,
            "base_commit": QB_B,
            "problem_statement": "missing gold file",
            "patch": MISSING_PATCH,
            "test_patch": "",
            "fail_to_pass": ["tests/test_b.py::t1"],
            "repo_language": "python",
        },
        {
            "instance_id": "qb-03",
            "repo": QB_REPO,
            "base_commit": QB_C,
            "problem_statement": "malformed patch",
            "patch": MALFORMED_PATCH,
            "test_patch": "",
            "fail_to_pass": ["tests/test_c.py::t1"],
            "repo_language": "python",
        },
        {
            "instance_id": "ans-01",
            "repo": ANS_REPO,
            "base_commit": ANS_A,
            "problem_statement": "ansible issue",
            "patch": ANS_PATCH,
            "test_patch": "",
            "fail_to_pass": ["tests/test_d.py::t1"],
            "repo_language": "python",
        },
    ]


@pytest.fixture()
def env(tmp_path: Path) -> dict:
    """Build the full synthetic environment: tarballs, pin doc, parquet, fetcher."""
    cache = tmp_path / "cache"

    # --- tarballs ---
    # qb@aaa111: two modules (one with functions, one with a class)
    tar_a = tmp_path / "tarballs" / "qb_aaa111.tar.gz"
    _build_tar(
        tar_a,
        "qutebrowser-aaa111",
        {MOD_A: MOD_A_SRC, MOD_B: MOD_B_SRC},
    )

    # qb@bbb222: only mod_a.py (missing.py is absent)
    tar_b = tmp_path / "tarballs" / "qb_bbb222.tar.gz"
    _build_tar(
        tar_b,
        "qutebrowser-bbb222",
        {MOD_A: MOD_A_SRC},
    )

    # qb@ccc333: same as bbb222 (patch fails before workspace is needed)
    tar_c = tmp_path / "tarballs" / "qb_ccc333.tar.gz"
    _build_tar(
        tar_c,
        "qutebrowser-ccc333",
        {MOD_A: MOD_A_SRC},
    )

    # ans@ddd444: one module
    tar_d = tmp_path / "tarballs" / "ans_ddd444.tar.gz"
    _build_tar(
        tar_d,
        "ansible-ddd444",
        {ANS_MOD: ANS_MOD_SRC},
    )

    tarballs = {
        (QB_REPO, QB_A): tar_a,
        (QB_REPO, QB_B): tar_b,
        (QB_REPO, QB_C): tar_c,
        (ANS_REPO, ANS_A): tar_d,
    }

    # --- parquet + pin doc ---
    rows = _base_rows()
    raw = tmp_path / "corpus.parquet"
    _write_parquet(raw, rows)
    pin_doc = tmp_path / "prereg.md"
    _write_pin_doc(
        pin_doc,
        _sha256(raw),
        python_subset=4,
        held_out=3,
        reserve=1,
    )

    return {
        "pin_doc": pin_doc,
        "raw": raw,
        "cache": cache,
        "fetcher": _make_fetcher(tarballs),
        "tarballs": tarballs,
    }


# ---------------------------------------------------------------------------
# (a) Green path: labeled + excluded instances
# ---------------------------------------------------------------------------


def test_green_path_ledger_contents(env: dict) -> None:
    records, summary = build_label_ledger(
        env["pin_doc"], env["raw"], env["cache"], fetcher=env["fetcher"]
    )

    assert len(records) == 3
    by_id = {r.instance_id: r for r in records}

    # qb-01: clean → labeled
    r1 = by_id["qb-01"]
    assert r1.exclusion_reason is None
    assert r1.held_out is True
    assert r1.gold_files == (MOD_A,)
    assert r1.gold_functions == (f"{MOD_A}#alpha",)
    assert r1.file_count_at_base == 2  # mod_a.py + mod_b.py

    # qb-02: gold file missing from graph
    r2 = by_id["qb-02"]
    assert r2.exclusion_reason == "gold_file_missing_from_graph"
    assert r2.gold_functions == ()
    assert r2.file_count_at_base is None

    # qb-03: malformed patch
    r3 = by_id["qb-03"]
    assert r3.exclusion_reason == "patch_parse_error"
    assert r3.gold_files == ()
    assert r3.gold_functions == ()
    assert r3.file_count_at_base is None


def test_ledger_sorted_by_instance_id(env: dict) -> None:
    records, _ = build_label_ledger(
        env["pin_doc"], env["raw"], env["cache"], fetcher=env["fetcher"]
    )
    ids = [r.instance_id for r in records]
    assert ids == sorted(ids)


# ---------------------------------------------------------------------------
# (b) Batch isolation: raising fetcher for one instance
# ---------------------------------------------------------------------------


def test_batch_isolation_workspace_failed(tmp_path: Path, env: dict) -> None:
    """A fetcher that raises for qb@aaa111 → workspace_failed for qb-01 only;
    the other two instances are unaffected."""

    def raising_fetcher(repo_slug: str, commit: str, dest: Path) -> Path:
        if repo_slug == QB_REPO and commit == QB_A:
            raise SourceFetchError("simulated network failure")
        return env["fetcher"](repo_slug, commit, dest)

    records, summary = build_label_ledger(
        env["pin_doc"],
        env["raw"],
        tmp_path / "iso_cache",
        fetcher=raising_fetcher,
    )

    by_id = {r.instance_id: r for r in records}
    # qb-01: workspace_failed (fetcher raised)
    assert by_id["qb-01"].exclusion_reason == "workspace_failed"
    assert by_id["qb-01"].gold_functions == ()
    assert by_id["qb-01"].file_count_at_base is None
    # qb-02: still gold_file_missing_from_graph (unaffected)
    assert by_id["qb-02"].exclusion_reason == "gold_file_missing_from_graph"
    # qb-03: still patch_parse_error (never reaches fetcher)
    assert by_id["qb-03"].exclusion_reason == "patch_parse_error"

    assert summary.excluded_by_reason == {
        "workspace_failed": 1,
        "gold_file_missing_from_graph": 1,
        "patch_parse_error": 1,
    }
    assert summary.labeled == 0


# ---------------------------------------------------------------------------
# (c) only_held_out=False processes all instances
# ---------------------------------------------------------------------------


def test_only_held_out_false_processes_all(tmp_path: Path, env: dict) -> None:
    records, summary = build_label_ledger(
        env["pin_doc"],
        env["raw"],
        tmp_path / "all_cache",
        only_held_out=False,
        fetcher=env["fetcher"],
    )

    assert len(records) == 4
    by_id = {r.instance_id: r for r in records}

    # The ansible instance is processed and labeled
    r_ans = by_id["ans-01"]
    assert r_ans.held_out is False
    assert r_ans.exclusion_reason is None
    assert r_ans.gold_files == (ANS_MOD,)
    assert r_ans.gold_functions == (f"{ANS_MOD}#main",)
    assert r_ans.file_count_at_base == 1

    # qutebrowser instances are the same as in the held-out-only run
    assert by_id["qb-01"].exclusion_reason is None
    assert by_id["qb-02"].exclusion_reason == "gold_file_missing_from_graph"
    assert by_id["qb-03"].exclusion_reason == "patch_parse_error"

    assert summary.reserve_count == 0  # spec: 0 when only_held_out=False
    assert summary.labeled == 2  # qb-01 + ans-01
    # total_held_out is the number of instances processed in this run.
    # With only_held_out=False that is the whole Python subset (4).
    assert summary.total_held_out == 4


# ---------------------------------------------------------------------------
# (d) Determinism: byte-identical JSONL
# ---------------------------------------------------------------------------


def test_determinism_byte_identical_jsonl(tmp_path: Path, env: dict) -> None:
    records1, _ = build_label_ledger(
        env["pin_doc"], env["raw"], tmp_path / "det1", fetcher=env["fetcher"]
    )
    records2, _ = build_label_ledger(
        env["pin_doc"], env["raw"], tmp_path / "det2", fetcher=env["fetcher"]
    )

    out1 = tmp_path / "out1.jsonl"
    out2 = tmp_path / "out2.jsonl"
    write_labels_jsonl(records1, out1)
    write_labels_jsonl(records2, out2)

    assert out1.read_bytes() == out2.read_bytes()


# ---------------------------------------------------------------------------
# (e) Summary numbers consistent with the ledger
# ---------------------------------------------------------------------------


def test_summary_consistent_with_ledger(env: dict) -> None:
    records, summary = build_label_ledger(
        env["pin_doc"], env["raw"], env["cache"], fetcher=env["fetcher"]
    )

    assert summary.total_held_out == 3
    assert summary.reserve_count == 1
    assert summary.labeled == 1
    assert summary.excluded_by_reason == {
        "gold_file_missing_from_graph": 1,
        "patch_parse_error": 1,
    }
    assert summary.function_parse_error_instances == 0
    assert summary.file_counts == (2,)
    assert summary.wall_seconds >= 0
    assert isinstance(summary.cache_root, str)
    assert isinstance(summary.code_commit, str) and len(summary.code_commit) > 0

    # Invariants
    assert summary.labeled + sum(summary.excluded_by_reason.values()) == summary.total_held_out


# ---------------------------------------------------------------------------
# (f) write_run_summary_md — table-form, no narrative
# ---------------------------------------------------------------------------


def test_write_run_summary_md(env: dict, tmp_path: Path) -> None:
    records, summary = build_label_ledger(
        env["pin_doc"], env["raw"], env["cache"], fetcher=env["fetcher"]
    )
    out = tmp_path / "summary.md"
    write_run_summary_md(summary, out)
    text = out.read_text(encoding="utf-8")

    # Contains the right field names
    assert "total_held_out" in text
    assert "labeled" in text
    assert "reserve_count" in text
    assert "function_parse_error_instances" in text
    assert "wall_seconds" in text
    assert "cache_root" in text
    assert "code_commit" in text

    # Contains the exclusion reasons
    assert "gold_file_missing_from_graph" in text
    assert "patch_parse_error" in text

    # Table-form (has markdown table separators)
    assert "|---|" in text or "| --- |" in text

    # No narrative: no long prose sentences (every non-table, non-header
    # line should be short)
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|"):
            continue
        # Non-table, non-header lines should be very short (at most a
        # single word or a short value)
        assert len(stripped) < 40, f"narrative line found: {stripped!r}"


# ---------------------------------------------------------------------------
# (h) Per-file M1 ParseError: file contribution absent, instance survives,
#     counter bumped
# ---------------------------------------------------------------------------

BROKEN_SRC = "def alpha():\n    return 1\n\ndef broken(:\n    pass\n"
BROKEN_PATCH = (
    "diff --git a/broken.py b/broken.py\n"
    "--- a/broken.py\n"
    "+++ b/broken.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def alpha():\n"
    "-    return 1\n"
    "+    return 2\n"
)
GOOD_SRC = "def gamma():\n    return 7\n"
GOOD_PATCH = (
    "diff --git a/good.py b/good.py\n"
    "--- a/good.py\n"
    "+++ b/good.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def gamma():\n"
    "-    return 7\n"
    "+    return 8\n"
)


def test_per_file_parse_error_not_excluded(tmp_path: Path) -> None:
    """A gold file with a syntax error in its source does NOT exclude the
    instance: that file's function contribution is absent, the instance is
    still labeled with the functions from other (parseable) gold files, and
    ``function_parse_error_instances`` is bumped."""

    rows = [
        {
            "instance_id": "qb-broken",
            "repo": QB_REPO,
            "base_commit": "eee555",
            "problem_statement": "broken gold file",
            "patch": BROKEN_PATCH,
            "test_patch": "",
            "fail_to_pass": ["t1"],
            "repo_language": "python",
        },
        {
            "instance_id": "qb-good",
            "repo": QB_REPO,
            "base_commit": "fff666",
            "problem_statement": "clean",
            "patch": GOOD_PATCH,
            "test_patch": "",
            "fail_to_pass": ["t2"],
            "repo_language": "python",
        },
    ]

    # Build tiny tarballs: qb@eee555 has broken.py (with a syntax error),
    # qb@fff666 has good.py.
    tar_broken = tmp_path / "tarballs" / "qb_eee555.tar.gz"
    _build_tar(tar_broken, "qutebrowser-eee555", {"broken.py": BROKEN_SRC})
    tar_good = tmp_path / "tarballs" / "qb_fff666.tar.gz"
    _build_tar(tar_good, "qutebrowser-fff666", {"good.py": GOOD_SRC})

    tarballs = {
        (QB_REPO, "eee555"): tar_broken,
        (QB_REPO, "fff666"): tar_good,
    }

    raw = tmp_path / "corpus.parquet"
    _write_parquet(raw, rows)
    pin_doc = tmp_path / "prereg.md"
    _write_pin_doc(pin_doc, _sha256(raw), python_subset=2, held_out=2, reserve=0)

    from patchwork.evalcorpus.basesources import SourceFetchError

    def fetcher(repo: str, commit: str, dest: Path) -> Path:
        key = (repo, commit)
        if key not in tarballs:
            raise SourceFetchError(f"no tarball for {key}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tarballs[key], dest)
        return dest

    records, summary = build_label_ledger(pin_doc, raw, tmp_path / "cache", fetcher=fetcher)

    by_id = {r.instance_id: r for r in records}

    # qb-broken: labeled (NOT excluded), but its gold file's functions are
    # absent (parse error) -> gold_functions is empty.
    r_b = by_id["qb-broken"]
    assert r_b.exclusion_reason is None, "per-file parse error must not exclude the instance"
    assert r_b.gold_functions == ()
    assert r_b.file_count_at_base == 1  # broken.py is the only file

    # qb-good: labeled normally with its function.
    r_g = by_id["qb-good"]
    assert r_g.exclusion_reason is None
    assert r_g.gold_functions == ("good.py#gamma",)
    assert r_g.file_count_at_base == 1

    # Summary: both labeled, one had a per-file parse error.
    assert summary.labeled == 2
    assert summary.function_parse_error_instances == 1
    assert summary.excluded_by_reason == {}
    assert summary.file_counts == (1, 1)


# ---------------------------------------------------------------------------
# (g) file_count_stats helper
# ---------------------------------------------------------------------------


def test_file_count_stats_helper(env: dict) -> None:
    records, summary = build_label_ledger(
        env["pin_doc"], env["raw"], env["cache"], fetcher=env["fetcher"]
    )
    stats = summary.file_count_stats()
    assert stats["count"] == 1
    assert stats["min"] == 2
    assert stats["max"] == 2
    assert stats["median"] == 2.0
    assert stats["q1"] == 2.0
    assert stats["q3"] == 2.0


def test_file_count_stats_multiple_values() -> None:
    """A summary with multiple file counts computes correct quartiles."""
    summary = RunSummary(
        total_held_out=4,
        labeled=4,
        excluded_by_reason={},
        function_parse_error_instances=0,
        reserve_count=0,
        file_counts=(1, 2, 3, 4),
        wall_seconds=0.0,
        cache_root="/tmp",
        code_commit="abc",
    )
    stats = summary.file_count_stats()
    assert stats["count"] == 4
    assert stats["min"] == 1
    assert stats["max"] == 4
    assert stats["median"] == 2.5
    # Linear-interpolation (statistics "inclusive" / numpy type-7) quartiles
    # of [1,2,3,4]:
    # q1: virtual position 1 + 3*0.25 = 1.75 -> 1 + 0.75*(2-1) = 1.75
    # q3: virtual position 1 + 3*0.75 = 3.25 -> 3 + 0.25*(4-3) = 3.25
    assert stats["q1"] == pytest.approx(1.75)
    assert stats["q3"] == pytest.approx(3.25)


def test_file_count_stats_empty() -> None:
    summary = RunSummary(
        total_held_out=0,
        labeled=0,
        excluded_by_reason={},
        function_parse_error_instances=0,
        reserve_count=0,
        file_counts=(),
        wall_seconds=0.0,
        cache_root="/tmp",
        code_commit="abc",
    )
    stats = summary.file_count_stats()
    assert stats["count"] == 0


# ---------------------------------------------------------------------------
# (i) Addendum A: gold_non_python propagates through the pipeline
# ---------------------------------------------------------------------------

MIXED_DOC = "docs/notes.txt"

MIXED_PATCH = (
    f"diff --git a/{MOD_A} b/{MOD_A}\n"
    f"--- a/{MOD_A}\n"
    f"+++ b/{MOD_A}\n"
    f"@@ -1,2 +1,2 @@\n"
    f" def alpha():\n"
    f"-    return 1\n"
    f"+    return 2\n"
    f"diff --git a/{MIXED_DOC} b/{MIXED_DOC}\n"
    f"--- a/{MIXED_DOC}\n"
    f"+++ b/{MIXED_DOC}\n"
    f"@@ -1 +1 @@\n"
    f"-old note\n"
    f"+new note\n"
)

MISS_DOC_PATCH = (
    f"diff --git a/{MISSING} b/{MISSING}\n"
    f"--- a/{MISSING}\n"
    f"+++ b/{MISSING}\n"
    f"@@ -1,1 +1,1 @@\n"
    f"-def old():\n"
    f"+def new():\n"
    f"diff --git a/{MIXED_DOC} b/{MIXED_DOC}\n"
    f"--- a/{MIXED_DOC}\n"
    f"+++ b/{MIXED_DOC}\n"
    f"@@ -1 +1 @@\n"
    f"-old note\n"
    f"+new note\n"
)


def test_gold_non_python_propagates_through_pipeline(tmp_path: Path) -> None:
    """Addendum A: the pipeline's record reconstruction (labeled and
    excluded instances) must carry ``gold_non_python`` from E2's
    ``build_labels`` output instead of defaulting it to ``()``."""

    rows = [
        {
            "instance_id": "qb-mixed",
            "repo": QB_REPO,
            "base_commit": "ggg777",
            "problem_statement": "mixed gold set",
            "patch": MIXED_PATCH,
            "test_patch": "",
            "fail_to_pass": ["t1"],
            "repo_language": "python",
        },
        {
            "instance_id": "qb-mixed-miss",
            "repo": QB_REPO,
            "base_commit": "hhh888",
            "problem_statement": "missing gold file, mixed set",
            "patch": MISS_DOC_PATCH,
            "test_patch": "",
            "fail_to_pass": ["t2"],
            "repo_language": "python",
        },
    ]

    tar_mixed = tmp_path / "tarballs" / "qb_ggg777.tar.gz"
    _build_tar(
        tar_mixed,
        "qutebrowser-ggg777",
        {MOD_A: MOD_A_SRC, MIXED_DOC: "old note\n"},
    )
    tar_miss = tmp_path / "tarballs" / "qb_hhh888.tar.gz"
    _build_tar(
        tar_miss,
        "qutebrowser-hhh888",
        {MOD_A: MOD_A_SRC, MIXED_DOC: "old note\n"},
    )

    tarballs = {
        (QB_REPO, "ggg777"): tar_mixed,
        (QB_REPO, "hhh888"): tar_miss,
    }

    raw = tmp_path / "corpus.parquet"
    _write_parquet(raw, rows)
    pin_doc = tmp_path / "prereg.md"
    _write_pin_doc(pin_doc, _sha256(raw), python_subset=2, held_out=2, reserve=0)

    def fetcher(repo: str, commit: str, dest: Path) -> Path:
        key = (repo, commit)
        if key not in tarballs:
            raise SourceFetchError(f"no tarball for {key}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tarballs[key], dest)
        return dest

    records, summary = build_label_ledger(pin_doc, raw, tmp_path / "cache", fetcher=fetcher)

    by_id = {r.instance_id: r for r in records}

    # Labeled mixed-gold instance: the reconstruction in ``_process_one``
    # must carry the E2 field through.
    r_mix = by_id["qb-mixed"]
    assert r_mix.exclusion_reason is None
    assert r_mix.gold_files == (MOD_A,)
    assert r_mix.gold_non_python == (MIXED_DOC,)
    assert r_mix.gold_functions == (f"{MOD_A}#alpha",)
    assert r_mix.file_count_at_base == 1

    # Excluded (``_excluded``) mixed-gold instance: the field must survive
    # the pipeline-level exclusion re-emit as well.
    r_miss = by_id["qb-mixed-miss"]
    assert r_miss.exclusion_reason == "gold_file_missing_from_graph"
    assert r_miss.gold_non_python == (MIXED_DOC,)
    assert r_miss.gold_functions == ()

    assert summary.labeled == 1
    assert summary.excluded_by_reason == {"gold_file_missing_from_graph": 1}
