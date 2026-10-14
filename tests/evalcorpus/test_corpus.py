"""E1 pin-gated corpus loader: red-first tests for ``patchwork.evalcorpus``.

All fixtures are tiny synthetic artifacts built in ``tmp_path`` (pyarrow-written
parquet + a synthetic pre-registration doc). The real 7.8 MB raw snapshot is
never touched.

Covered failure modes (per pre-registration "Data pinning (enforced
mechanically)"):

1. green path — sorted instances with exactly the pinned field set;
2. sha256 mismatch → ``PinError`` before any row is read (byte corrupted);
3. pin block missing / placeholder-filled → ``PinError``;
4. count mismatch between data and pin → ``PinError``;
5. hash-then-parse ordering — sha error, never a parquet parse error, when the
   pinned sha is right but the file is truncated.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import fields
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from patchwork.evalcorpus import PinError, PinRecord, ProInstance, load_corpus, load_pin

# ---------------------------------------------------------------------------
# Synthetic fixture data
# ---------------------------------------------------------------------------

# Deliberately unsorted instance ids so the green-path test pins the sort.
PY_ROWS = [
    {
        "instance_id": "inst-02",
        "repo": "qutebrowser/qutebrowser",
        "base_commit": "aaaa1111",
        "problem_statement": "second python issue",
        "patch": "diff --git a/x.py",
        "test_patch": "diff --git a/tests/test_x.py",
        "fail_to_pass": ["tests/test_x.py::t2"],
        "repo_language": "python",
    },
    {
        "instance_id": "inst-01",
        "repo": "ansible/ansible",
        "base_commit": "bbbb2222",
        "problem_statement": "first python issue",
        "patch": "diff --git a/y.py",
        "test_patch": "diff --git a/tests/test_y.py",
        "fail_to_pass": ["tests/test_y.py::t1", "tests/test_y.py::t2"],
        "repo_language": "python",
    },
    {
        "instance_id": "inst-03",
        "repo": "ansible/ansible",
        "base_commit": "cccc3333",
        "problem_statement": "third python issue",
        "patch": "diff --git a/z.py",
        "test_patch": "diff --git a/tests/test_z.py",
        "fail_to_pass": ["tests/test_z.py::t3"],
        "repo_language": "python",
    },
    {
        "instance_id": "inst-04",
        "repo": "internetarchive/openlibrary",
        "base_commit": "dddd4444",
        "problem_statement": "fourth python issue",
        "patch": "diff --git a/w.py",
        "test_patch": "diff --git a/tests/test_w.py",
        "fail_to_pass": ["tests/test_w.py::t4"],
        "repo_language": "python",
    },
    {
        "instance_id": "inst-05",
        "repo": "some/go-repo",
        "base_commit": "eeee5555",
        "problem_statement": "a go issue (outside the Python subset)",
        "patch": "diff --git a/go/file.go",
        "test_patch": "diff --git a/go/test.go",
        "fail_to_pass": ["go: TestX"],
        "repo_language": "go",
    },
]

# Python subset n=4, held-out (qutebrowser) n=1, reserve n=3.
COUNTS = {"python_subset": 4, "held_out_qutebrowser": 1, "reserve": 3}


def write_parquet(path: Path, rows: list[dict]) -> None:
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pin_block_text(**overrides: object) -> str:
    block: dict[str, object] = {
        "pin_schema": 1,
        "dataset_id": "ScaleAI/SWE-bench_Pro",
        "revision": "307bd006a0a3807424d3c5525eaf98ca8e63aed3",
        "raw_parquet_sha256": "0" * 64,  # filled per-test below
        **COUNTS,
        **overrides,  # type: ignore[arg-type]
    }
    return "```json\n" + json.dumps(block, indent=2) + "\n```"


def _write_pin_doc(path: Path, *, raw_sha: str, block_text: str | None = None) -> Path:
    """Write a synthetic pre-registration doc with a machine-readable pin block."""
    if block_text is None:
        block_text = _pin_block_text(raw_parquet_sha256=raw_sha)
    doc = (
        "# Pre-registration — synthetic\n\n"
        "## Data pinning (enforced mechanically)\n\n"
        "### Pin\n\n"
        f"{block_text}\n"
    )
    path.write_text(doc, encoding="utf-8")
    return path


@pytest.fixture
def corpus_and_pin(tmp_path: Path) -> tuple[Path, Path]:
    """Synthetic parquet + synthetic pin doc agreeing on sha and counts."""
    raw = tmp_path / "v1-test-00000-of-00001.parquet"
    write_parquet(raw, PY_ROWS)
    pin_doc = _write_pin_doc(tmp_path / "preregistration.md", raw_sha=_sha256(raw))
    return raw, pin_doc


# ---------------------------------------------------------------------------
# (a) Green path
# ---------------------------------------------------------------------------


def test_green_path_sorted_instances_exact_fields(corpus_and_pin: tuple[Path, Path]) -> None:
    raw, pin_doc = corpus_and_pin
    pin = load_pin(pin_doc)
    instances = load_corpus(raw, pin)

    assert [i.instance_id for i in instances] == [
        "inst-01",
        "inst-02",
        "inst-03",
        "inst-04",
    ]
    assert isinstance(instances[0], ProInstance)
    # Exactly the pinned field set — nothing more, nothing less.
    assert {f.name for f in fields(ProInstance)} == {
        "instance_id",
        "repo",
        "base_commit",
        "problem_statement",
        "patch",
        "test_patch",
        "fail_to_pass",
        "repo_language",
    }
    # The non-Python row is filtered out.
    assert all(i.repo_language == "python" for i in instances)
    by_id = {i.instance_id: i for i in instances}
    assert by_id["inst-01"].repo == "ansible/ansible"
    assert by_id["inst-01"].base_commit == "bbbb2222"
    assert by_id["inst-01"].problem_statement == "first python issue"
    assert by_id["inst-01"].fail_to_pass == ("tests/test_y.py::t1", "tests/test_y.py::t2")
    assert by_id["inst-02"].repo == "qutebrowser/qutebrowser"


def test_pin_record_fields(corpus_and_pin: tuple[Path, Path]) -> None:
    _, pin_doc = corpus_and_pin
    pin = load_pin(pin_doc)
    assert isinstance(pin, PinRecord)
    assert pin.dataset_id == "ScaleAI/SWE-bench_Pro"
    assert pin.revision == "307bd006a0a3807424d3c5525eaf98ca8e63aed3"
    assert pin.python_subset == 4
    assert pin.held_out_qutebrowser == 1
    assert pin.reserve == 3
    assert pin.raw_parquet_sha256 == _sha256(corpus_and_pin[0])


# ---------------------------------------------------------------------------
# (b) sha256 mismatch → PinError before any row read
# ---------------------------------------------------------------------------


def test_sha_mismatch_pin_error_before_row_read(
    tmp_path: Path, corpus_and_pin: tuple[Path, Path]
) -> None:
    raw, pin_doc = corpus_and_pin
    # Corrupt one byte of the raw snapshot.
    raw.write_bytes(b"X" + raw.read_bytes()[1:])
    with pytest.raises(PinError):
        load_corpus(raw, load_pin(pin_doc))


# ---------------------------------------------------------------------------
# (c) Pin block missing or placeholder-filled → PinError
# ---------------------------------------------------------------------------


def test_pin_block_missing(tmp_path: Path) -> None:
    doc = tmp_path / "preregistration.md"
    doc.write_text("# Pre-registration\n\n### Pin\n\n(not filled yet)\n", encoding="utf-8")
    with pytest.raises(PinError):
        load_pin(doc)


def test_pin_block_placeholder_filled(tmp_path: Path) -> None:
    block = _pin_block_text(dataset_id="TBD", revision="placeholder", raw_parquet_sha256="0" * 64)
    doc = _write_pin_doc(tmp_path / "preregistration.md", raw_sha="0" * 64, block_text=block)
    with pytest.raises(PinError):
        load_pin(doc)


def test_pin_block_missing_field(tmp_path: Path) -> None:
    block: dict[str, object] = {"pin_schema": 1, "dataset_id": "ScaleAI/SWE-bench_Pro"}
    doc = tmp_path / "preregistration.md"
    doc.write_text(
        "# Pre-registration\n\n### Pin\n\n```json\n" + json.dumps(block) + "\n```\n",
        encoding="utf-8",
    )
    with pytest.raises(PinError):
        load_pin(doc)


# ---------------------------------------------------------------------------
# (d) Count mismatch between data and pin → PinError
# ---------------------------------------------------------------------------


def test_count_mismatch_pin_error(tmp_path: Path, corpus_and_pin: tuple[Path, Path]) -> None:
    raw, _ = corpus_and_pin
    block = _pin_block_text(raw_parquet_sha256=_sha256(raw), python_subset=99)
    pin_doc = _write_pin_doc(tmp_path / "preregistration.md", raw_sha="0" * 64, block_text=block)
    with pytest.raises(PinError):
        load_corpus(raw, load_pin(pin_doc))


def test_qutebrowser_count_mismatch_pin_error(
    tmp_path: Path, corpus_and_pin: tuple[Path, Path]
) -> None:
    raw, _ = corpus_and_pin
    block = _pin_block_text(raw_parquet_sha256=_sha256(raw), held_out_qutebrowser=4)
    pin_doc = _write_pin_doc(tmp_path / "preregistration.md", raw_sha="0" * 64, block_text=block)
    with pytest.raises(PinError):
        load_corpus(raw, load_pin(pin_doc))


# ---------------------------------------------------------------------------
# (e) Hash-then-parse ordering
# ---------------------------------------------------------------------------


def test_hash_then_parse_ordering(tmp_path: Path, corpus_and_pin: tuple[Path, Path]) -> None:
    raw, pin_doc = corpus_and_pin
    pin = load_pin(pin_doc)  # sha is *correct* for this file…
    # …but truncate the file so the pinned sha no longer matches AND the
    # parquet is unparseable. The loader must fail on the sha check
    # (PinError), not on a parquet parse error.
    raw.write_bytes(raw.read_bytes()[:16])

    # Sanity: the truncated file really is unparseable (pyarrow raises an
    # ArrowInvalid, a ValueError subclass), so the PinError below can only come
    # from the sha check, not from a parse error leaking through.
    with pytest.raises(ValueError):
        pq.read_table(raw)

    with pytest.raises(PinError):
        load_corpus(raw, pin)
