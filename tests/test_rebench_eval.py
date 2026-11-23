"""Tests for the SWE-rebench adapter, the dual-tool-v3 cache contract, and the
additive M4 telemetry extractors (AGENTS.md §6.4 — hand oracles, not
implementation echoes).

The candidate-selection tests are **self-contained**: they build a small
synthetic SWE-rebench-shaped parquet in ``tmp_path`` (all columns are
strings, with ``meta`` / ``install_config`` / ``FAIL_TO_PASS`` / ``PASS_TO_PASS``
as JSON strings — exactly the shapes ``_row_meta`` / ``_row_install_config`` /
``_test_list`` accept) and assert on the deterministic outcome-independent
ranking. A second, guarded test exercises the real
``data/swe-rebench/raw/leaderboard-2026_03.parquet`` when present (CI without
the data artifact simply skips it; no Docker / LLM is ever invoked — selection
is pure computation).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]
import pytest
from benchmarks.eval.factorial import (
    ARM_FACTORS,
    BRIDGE_CONTRACT_VERSION,
    BRIDGE_CONTRACT_VERSION_V3,
    load_valid_cached_arm,
    make_arm_cache_config,
    summarize_by_arm,
)
from benchmarks.eval.rebench import (
    _collapse_bracket_spaces,
    _grade_container_script,
    _reset_test_files_cmd,
    build_rebench_bundle,
    compose_rebench_instruction,
    extract_bash_tracked_edits,
    extract_finish_length_hits,
    extract_patch_paths,
    parse_rebench_grader_output,
    parse_rebench_pytest_statuses,
    select_preregistered_candidates,
)
from benchmarks.eval.vllm import build_agent_cmd

_WORKSPACE = Path(__file__).resolve().parents[1]
REBENCH_PARQUET = _WORKSPACE / "data" / "swe-rebench" / "raw" / "leaderboard-2026_03.parquet"


# ---------------------------------------------------------------------------
# Synthetic SWE-rebench-shaped parquet fixture
# ---------------------------------------------------------------------------


def _row(
    instance_id: str,
    repo: str,
    created_at: str,
    nfiles: int,
    f2p_count: int,
    p2p_count: int,
    *,
    interface: str = "",
    image: str = "swerebench/eval.img:latest",
    base_commit: str = "0a1b2c3d",
) -> dict[str, str]:
    """One leaderboard row. Every value is a string; list/struct fields are
    JSON strings (the shape the adapter's ``_test_list`` / ``_row_meta`` /
    ``_row_install_config`` helpers parse)."""
    short = repo.rsplit("/", 1)[-1]
    # A gold patch whose diff-header count equals ``nfiles`` (so the patch
    # derivation path and the ``meta.num_modified_files`` path agree).
    patch = "\n".join(
        f"diff --git a/src/f{i}.py b/src/f{i}.py\n--- a/src/f{i}.py\n+++ b/src/f{i}.py\n"
        f"@@ -1 +1 @@\n+x{i}"
        for i in range(nfiles)
    )
    test_patch = (
        "diff --git a/tests/t.py b/tests/t.py\n--- a/tests/t.py\n+++ b/tests/t.py\n@@ -1 +1 @@"
    )
    return {
        "repo": repo,
        "instance_id": instance_id,
        "base_commit": base_commit,
        "patch": patch,
        "test_patch": test_patch,
        "problem_statement": "A bug to fix.",
        "hints_text": "",
        "created_at": created_at,
        "version": "unknown",
        "meta": json.dumps({"num_modified_files": nfiles}),
        "install_config": json.dumps(
            {"test_cmd": "python -m pytest -rA", "log_parser": "parse_log_pytest"}
        ),
        "FAIL_TO_PASS": json.dumps([f"tests/{short}.py::t{i}" for i in range(f2p_count)]),
        "PASS_TO_PASS": json.dumps([f"tests/{short}.py::p{i}" for i in range(p2p_count)]),
        "docker_image": image,
        "image_name": image,
        "interface": interface,
    }


def _synthetic_rows() -> list[dict[str, str]]:
    """Rows exercising the selection filters; org/alpha has two candidates."""
    return [
        # org/alpha: two candidates, same repo; alpha-2 (later, 5 files) wins.
        _row("alpha-1", "org/alpha", "2026-01-15 09:00:00", 3, 1, 10),
        _row("alpha-2", "org/alpha", "2026-02-15 09:00:00", 5, 1, 10),
        # org/beta: the only row with a non-empty ``interface``.
        _row("beta-1", "org/beta", "2026-03-15 09:00:00", 4, 1, 50, interface="def foo(): ..."),
        # org/gamma: default in-scope row (2 files >= min, 20 p2p <= max).
        _row("gamma-1", "org/gamma", "2026-04-15 09:00:00", 2, 1, 20),
        # org/delta: 1 file < default min_modified_files (2) -> filtered.
        _row("delta-1", "org/delta", "2026-05-15 09:00:00", 1, 1, 10),
        # org/epsilon: 500 p2p > default max_p2p (400) -> filtered.
        _row("epsilon-1", "org/epsilon", "2026-06-15 09:00:00", 3, 1, 500),
        # org/zeta: 0 f2p < default min_f2p (1) -> filtered.
        _row("zeta-1", "org/zeta", "2026-07-15 09:00:00", 0, 0, 10),
    ]


def _distinct_rows() -> list[dict[str, str]]:
    """Distinct repos with distinct ``created_at`` and distinct file counts, so
    the 1-per-repo selection cannot interfere with the ``created_at`` ordering
    assertions (``prefer_latest`` only changes sort order, never selection)."""
    return [
        _row("r1", "org/r1", "2026-01-01 00:00:00", 2, 1, 10),
        _row("r2", "org/r2", "2026-02-01 00:00:00", 4, 1, 10),
        _row("r3", "org/r3", "2026-03-01 00:00:00", 3, 1, 10),
        _row("r4", "org/r4", "2026-04-01 00:00:00", 5, 1, 10),
    ]


def _tie_rows() -> list[dict[str, str]]:
    """Two rows for the SAME repo with identical ``created_at``; the
    more-files row must win the 1-per-repo selection (file-count tiebreak)."""
    return [
        _row("tie-a", "org/tie", "2026-01-01 00:00:00", 3, 1, 10),
        _row("tie-b", "org/tie", "2026-01-01 00:00:00", 5, 1, 10),
    ]


def _write_synthetic_parquet(path: Path, rows: list[dict[str, str]]) -> None:
    cols = list(rows[0].keys())
    table = pa.table({c: [row[c] for row in rows] for c in cols})
    pq.write_table(table, path)


@pytest.fixture()
def synth_parquet(tmp_path: Path) -> Path:
    p = tmp_path / "rebench.parquet"
    _write_synthetic_parquet(p, _synthetic_rows())
    return p


@pytest.fixture()
def distinct_parquet(tmp_path: Path) -> Path:
    p = tmp_path / "distinct.parquet"
    _write_synthetic_parquet(p, _distinct_rows())
    return p


class TestPreregisteredCandidates:
    def test_determinism_repeat_call_equal(self, synth_parquet: Path) -> None:
        first = select_preregistered_candidates(synth_parquet)
        second = select_preregistered_candidates(synth_parquet)
        assert first == second
        assert [c["instance_id"] for c in first] == [c["instance_id"] for c in second]

    def test_one_per_repo_uniqueness(self, synth_parquet: Path) -> None:
        cands = select_preregistered_candidates(synth_parquet)
        repos = [c["repo"] for c in cands]
        assert len(repos) == len(set(repos))  # no duplicate repos
        # alpha-2 (later + more files) is the survivor for org/alpha.
        alpha = [c for c in cands if c["repo"] == "org/alpha"]
        assert len(alpha) == 1
        assert alpha[0]["instance_id"] == "alpha-2"

    def test_ordering_latest_first(self, distinct_parquet: Path) -> None:
        cands = select_preregistered_candidates(distinct_parquet, prefer_latest=True)
        assert [c["instance_id"] for c in cands] == ["r4", "r3", "r2", "r1"]
        created = [c["created_at"] for c in cands]
        assert all(a >= b for a, b in zip(created, created[1:], strict=False))  # non-increasing

    def test_ordering_oldest_first(self, distinct_parquet: Path) -> None:
        cands = select_preregistered_candidates(distinct_parquet, prefer_latest=False)
        assert [c["instance_id"] for c in cands] == ["r1", "r2", "r3", "r4"]
        created = [c["created_at"] for c in cands]
        assert all(a <= b for a, b in zip(created, created[1:], strict=False))  # non-decreasing

    def test_include_interface_filters(self, synth_parquet: Path) -> None:
        no_iface = select_preregistered_candidates(synth_parquet, include_interface=False)
        with_iface = select_preregistered_candidates(synth_parquet, include_interface=True)
        # Only beta-1 has a non-empty interface.
        assert [c["instance_id"] for c in with_iface] == ["beta-1"]
        assert with_iface[0]["has_interface"] is True
        # The interface-filtered set is a subset of the unfiltered set.
        assert {c["instance_id"] for c in with_iface} <= {c["instance_id"] for c in no_iface}

    def test_min_modified_files_filter(self, synth_parquet: Path) -> None:
        cands = select_preregistered_candidates(synth_parquet, min_modified_files=4)
        ids = [c["instance_id"] for c in cands]
        # alpha-2 (5 files) and beta-1 (4 files) survive; gamma-1 (2) drops.
        assert ids == ["beta-1", "alpha-2"]
        assert all(c["num_modified_files"] >= 4 for c in cands)

    def test_max_p2p_filter(self, synth_parquet: Path) -> None:
        cands = select_preregistered_candidates(synth_parquet, max_p2p=15)
        ids = [c["instance_id"] for c in cands]
        # Only alpha-2 has p2p (10) <= 15; beta (50) and gamma (20) drop.
        assert ids == ["alpha-2"]
        assert all(c["pass_to_pass_count"] <= 15 for c in cands)

    def test_min_f2p_filter_default(self, synth_parquet: Path) -> None:
        cands = select_preregistered_candidates(synth_parquet)
        assert all(c["fail_to_pass_count"] >= 1 for c in cands)
        assert "zeta-1" not in [c["instance_id"] for c in cands]

    def test_one_per_repo_tiebreak_more_files(self, tmp_path: Path) -> None:
        p = tmp_path / "tie.parquet"
        _write_synthetic_parquet(p, _tie_rows())
        cands = select_preregistered_candidates(p)
        assert [c["instance_id"] for c in cands] == ["tie-b"]  # 5 files beats 3

    @pytest.mark.skipif(not REBENCH_PARQUET.is_file(), reason="SWE-rebench parquet not present")
    def test_real_parquet_structural_invariants(self) -> None:
        a = select_preregistered_candidates(REBENCH_PARQUET)
        b = select_preregistered_candidates(REBENCH_PARQUET)
        assert a == b  # determinism
        repos = [c["repo"] for c in a]
        assert len(repos) == len(set(repos))  # one per repo
        with_iface = select_preregistered_candidates(REBENCH_PARQUET, include_interface=True)
        # The interface filter can only drop repos (a repo's survivor is chosen
        # from among that repo's interface-bearing rows), so its repo set is a
        # subset of the unfiltered repo set. (The *instance* set is not, because
        # the flag changes which row wins the 1-per-repo selection.)
        assert {c["repo"] for c in with_iface} <= {c["repo"] for c in a}
        assert all(c["has_interface"] for c in with_iface)
        created = [c["created_at"] for c in a]
        assert all(x >= y for x, y in zip(created, created[1:], strict=False))  # latest first
        for c in a:
            assert c["num_modified_files"] >= 2
            assert c["pass_to_pass_count"] <= 400
            assert c["fail_to_pass_count"] >= 1


# ---------------------------------------------------------------------------
# compose_rebench_instruction: neutral framing, zero leakage
# ---------------------------------------------------------------------------


class TestComposeInstruction:
    def test_neutral_framing_contains_statement_only(self) -> None:
        out = compose_rebench_instruction("The parser crashes on empty input")
        assert "The parser crashes on empty input" in out
        assert "<problem_statement>" in out and "</problem_statement>" in out
        assert "container workspace" in out
        assert "/tmp/" in out
        assert "existing tests" in out

    def test_no_answer_leaking_metadata(self) -> None:
        out = compose_rebench_instruction("The parser crashes on empty input").lower()
        for leak in (
            "hints_text",
            "interface",
            "rebench",
            "swe-bench",
            "swe_bench",
            "swe bench",
            "nebius",
            "dual-tool",
            "patchwork",
            "vllm",
            "docker",
            "benchmark",
        ):
            assert leak not in out, f"instruction must not leak {leak!r}"

    def test_blank_statement_still_neutral(self) -> None:
        out = compose_rebench_instruction("   ")
        assert out.strip().startswith("A code repository is available")


# ---------------------------------------------------------------------------
# extract_patch_paths: modified/deleted vs newly created
# ---------------------------------------------------------------------------


class TestExtractPatchPaths:
    def test_modified_deleted_vs_created(self) -> None:
        patch = (
            "diff --git a/src/keep.py b/src/keep.py\n"
            "--- a/src/keep.py\n"
            "+++ b/src/keep.py\n"
            "diff --git a/src/gone.py /dev/null\n"
            "--- a/src/gone.py\n"
            "+++ /dev/null\n"
            "diff --git /dev/null b/src/new.py\n"
            "--- /dev/null\n"
            "+++ b/src/new.py\n"
        )
        modified, created = extract_patch_paths(patch)
        # Modified and deleted both land in the first bucket (in order);
        # only the a-side-/dev/null file is newly created.
        assert modified == ["src/keep.py", "src/gone.py"]
        assert created == ["src/new.py"]

    def test_slash_dot_prefix_normalized(self) -> None:
        patch = (
            "diff --git a/./src/x.py b/./src/x.py\n"
            "--- a/./src/x.py\n"
            "+++ b/./src/x.py\n"
            "diff --git /dev/null b/./src/y.py\n"
            "--- /dev/null\n"
            "+++ b/./src/y.py\n"
        )
        modified, created = extract_patch_paths(patch)
        assert modified == ["src/x.py"]
        assert created == ["src/y.py"]

    def test_dedup_preserves_first_appearance(self) -> None:
        patch = (
            "diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n"
            "diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n"
            "diff --git /dev/null b/src/n.py\n--- /dev/null\n+++ b/src/n.py\n"
            "diff --git /dev/null b/src/n.py\n--- /dev/null\n+++ b/src/n.py\n"
        )
        modified, created = extract_patch_paths(patch)
        assert modified == ["src/x.py"]
        assert created == ["src/n.py"]

    def test_empty_patch(self) -> None:
        assert extract_patch_paths("") == ([], [])
        assert extract_patch_paths("   \n") == ([], [])

    def test_created_file_marker_on_minus_line(self) -> None:
        # Canonical ``git diff``: a new file's ``/dev/null`` is on the ``---``
        # line, NOT the ``diff --git`` header. A parser reading only the
        # ``diff --git`` operands misclassifies this as a modification.
        patch = (
            "diff --git a/tests/new_test.py b/tests/new_test.py\n"
            "new file mode 100644\n"
            "index 0000000..e69de29\n"
            "--- /dev/null\n"
            "+++ b/tests/new_test.py\n"
            "@@ -0,0 +1 @@\n"
            "+def t(): ...\n"
        )
        modified, created = extract_patch_paths(patch)
        assert modified == []
        assert created == ["tests/new_test.py"]

    def test_modified_file_has_both_sides_real(self) -> None:
        patch = (
            "diff --git a/tests/t.py b/tests/t.py\n"
            "--- a/tests/t.py\n"
            "+++ b/tests/t.py\n"
            "@@ -1 +1 @@\n"
            "-a\n"
            "+b\n"
        )
        modified, created = extract_patch_paths(patch)
        assert modified == ["tests/t.py"]
        assert created == []

    def test_mixed_created_and_modified_same_block_stream(self) -> None:
        patch = (
            "diff --git a/src/f.py b/src/f.py\n"
            "--- a/src/f.py\n"
            "+++ b/src/f.py\n"
            "@@ -1 +1 @@\n"
            "-x\n"
            "+y\n"
            "diff --git a/tests/n.py b/tests/n.py\n"
            "new file mode 100644\n"
            "index 0000000..1111111\n"
            "--- /dev/null\n"
            "+++ b/tests/n.py\n"
            "@@ -0,0 +1 @@\n"
            "+n\n"
        )
        modified, created = extract_patch_paths(patch)
        assert modified == ["src/f.py"]
        assert created == ["tests/n.py"]

    def test_truncated_block_without_hunk_still_classified(self) -> None:
        # ``diff --git`` + ``---``/``+++`` present but no ``@@`` hunk (e.g. a
        # mode-only change): still classified from the header lines.
        patch = "diff --git a/tests/m.py b/tests/m.py\nold mode 100644\nnew mode 100755\n"
        modified, created = extract_patch_paths(patch)
        assert modified == ["tests/m.py"]
        assert created == []


# ---------------------------------------------------------------------------
# parse_rebench_pytest_statuses: -rA / verbose / brackets / ./ / at-setup-of
# ---------------------------------------------------------------------------


class TestPytestStatusParsing:
    def test_rA_passed(self) -> None:
        out = parse_rebench_pytest_statuses(
            "PASSED tests/test_x.py::test_a\n",
            "",
            bundle_nodes=("tests/test_x.py::test_a",),
        )
        assert out == {"tests/test_x.py::test_a": "PASSED"}

    def test_rA_failed_with_reason(self) -> None:
        out = parse_rebench_pytest_statuses(
            "FAILED tests/test_x.py::test_b - assert 1 == 2\n",
            "",
            bundle_nodes=("tests/test_x.py::test_b",),
        )
        assert out == {"tests/test_x.py::test_b": "FAILED"}

    def test_rA_error_at_setup_of(self) -> None:
        out = parse_rebench_pytest_statuses(
            "ERROR at setup of tests/test_x.py::test_e\n",
            "",
            bundle_nodes=("tests/test_x.py::test_e",),
        )
        assert out == {"tests/test_x.py::test_e": "ERROR"}

    def test_rA_error_plain(self) -> None:
        out = parse_rebench_pytest_statuses(
            "ERROR tests/test_x.py::test_e\n",
            "",
            bundle_nodes=("tests/test_x.py::test_e",),
        )
        assert out == {"tests/test_x.py::test_e": "ERROR"}

    def test_parametrized_brackets_with_pretty_spaces(self) -> None:
        # Pretty-printing injects extra spaces; the parser collapses any
        # whitespace *run* inside brackets/parens to a single space (while
        # preserving a single space adjacent to ``(``/``)``). Bundle nodes are
        # written in the collapsed form, so both must map to a canonical key.
        nodes = (
            "tests/test_x.py::test_param[value one]",  # collapsed form
            "tests/test_y.py::test_nested[case( a b )]",  # collapsed form (paren space kept)
        )
        stdout = (
            "PASSED tests/test_x.py::test_param[value  one]\n"  # double space inside []
            "PASSED tests/test_y.py::test_nested[case( a  b )]\n"  # double space inside ( )
        )
        out = parse_rebench_pytest_statuses(stdout, "", bundle_nodes=nodes)
        assert out == {
            "tests/test_x.py::test_param[value one]": "PASSED",
            "tests/test_y.py::test_nested[case( a b )]": "PASSED",
        }
        # The *uncollapsed* stdout forms collapse to the exact bundle-node keys.
        assert _collapse_bracket_spaces("tests/test_x.py::test_param[value  one]") == (
            "tests/test_x.py::test_param[value one]"
        )
        assert _collapse_bracket_spaces("tests/test_y.py::test_nested[case( a  b )]") == (
            "tests/test_y.py::test_nested[case( a b )]"
        )

    def test_verbose_trailing_status_with_slash_dot(self) -> None:
        out = parse_rebench_pytest_statuses(
            "",
            "./tests/test_x.py::test_v PASSED\n",
            bundle_nodes=("tests/test_x.py::test_v",),
        )
        assert out == {"tests/test_x.py::test_v": "PASSED"}

    def test_no_downgrade_from_passed(self) -> None:
        # A later weaker (FAILED) line must not downgrade an earlier PASSED.
        out = parse_rebench_pytest_statuses(
            "PASSED tests/test_x.py::test_t\n",
            "FAILED tests/test_x.py::test_t - boom\n",
            bundle_nodes=("tests/test_x.py::test_t",),
        )
        assert out == {"tests/test_x.py::test_t": "PASSED"}

    def test_only_bundle_nodes_tracked(self) -> None:
        # A status for a node not in bundle_nodes is ignored entirely.
        out = parse_rebench_pytest_statuses(
            "PASSED tests/test_x.py::test_a\nPASSED tests/test_other.py::test_zz\n",
            "",
            bundle_nodes=("tests/test_x.py::test_a",),
        )
        assert out == {"tests/test_x.py::test_a": "PASSED"}


# ---------------------------------------------------------------------------
# parse_rebench_grader_output: strict f2p/p2p gating
# ---------------------------------------------------------------------------


class TestGraderGating:
    def _grade(self, f2p: tuple[str, ...], p2p: tuple[str, ...], lines: list[str]) -> Any:
        return parse_rebench_grader_output(
            "\n".join(lines),
            "",
            exit_code=0,
            duration_s=1.0,
            fail_to_pass=f2p,
            pass_to_pass=p2p,
            image="img:1",
            patch_empty=False,
        )

    def test_all_pass_resolves(self) -> None:
        g = self._grade(
            ("tests/a.py::t1", "tests/a.py::t2"),
            ("tests/a.py::p1", "tests/a.py::p2"),
            [
                "PASSED tests/a.py::t1",
                "PASSED tests/a.py::t2",
                "PASSED tests/a.py::p1",
                "PASSED tests/a.py::p2",
            ],
        )
        assert g.resolved is True
        assert g.fail_to_pass_passed == 2 and g.fail_to_pass_total == 2
        assert g.pass_to_pass_passed == 2 and g.pass_to_pass_total == 2
        assert g.sandbox_outcome.status == "passed"

    def test_p2p_fail_not_resolved_downgraded(self) -> None:
        g = self._grade(
            ("tests/a.py::t1",),
            ("tests/a.py::p1", "tests/a.py::p2"),
            ["PASSED tests/a.py::t1", "PASSED tests/a.py::p1", "FAILED tests/a.py::p2 - boom"],
        )
        assert g.resolved is False
        assert g.pass_to_pass_passed == 1 and g.pass_to_pass_total == 2
        assert g.sandbox_outcome.status == "failed"  # downgraded from "passed"

    def test_f2p_fail_not_resolved(self) -> None:
        g = self._grade(
            ("tests/a.py::t1", "tests/a.py::t2"),
            ("tests/a.py::p1",),
            ["PASSED tests/a.py::t1", "FAILED tests/a.py::t2 - boom", "PASSED tests/a.py::p1"],
        )
        assert g.resolved is False
        assert g.fail_to_pass_passed == 1 and g.fail_to_pass_total == 2
        assert g.sandbox_outcome.status == "failed"

    def test_empty_f2p_never_resolves(self) -> None:
        g = self._grade((), ("tests/a.py::p1",), ["PASSED tests/a.py::p1"])
        assert g.resolved is False
        assert g.fail_to_pass_total == 0
        assert g.sandbox_outcome.status == "failed"


# ---------------------------------------------------------------------------
# Test-file reset: role-aware restore (regression guard for rc=124 "No such
# file or directory" when a test_patch modifies an existing file).
#
# Oracle provenance: the unified-diff format itself (a unified diff whose
# ``a/`` side is a real path *modifies* an existing file; a ``/dev/null``
# ``a/`` side *creates* a file). The reset must therefore restore modified
# test files to their base content without deleting them (deletion breaks
# the subsequent ``git apply`` of the test_patch), while deleting only
# candidate copies of *created* test files. These assertions are hand
# oracles over the generated shell text, not echoes of the implementation.
# ---------------------------------------------------------------------------


def _test_patch_modified(path: str, content_a: str = "line1\n", content_b: str = "line2\n") -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        f"@@ -1 +1 @@\n"
        f"-{content_a}"
        f"+{content_b}"
    )


def _test_patch_created(path: str, content: str = "new test\n") -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        "index 0000000..e69de29\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1 @@\n"
        f"+{content}"
    )


class TestResetTestFiles:
    def test_modified_file_restored_not_deleted(self) -> None:
        cmd = _reset_test_files_cmd(_test_patch_modified("tests/t1.py"))
        assert "git checkout -- 'tests/t1.py'" in cmd
        assert "git clean -f -- 'tests/t1.py'" in cmd
        # Regression guard: the old code ``rm -f``'d modified test files here,
        # which made the subsequent test_patch apply fail (rc 124).
        assert "rm -f" not in cmd

    def test_created_file_removed(self) -> None:
        cmd = _reset_test_files_cmd(_test_patch_created("tests/t2.py"))
        assert "rm -f -- 'tests/t2.py'" in cmd
        assert "git checkout -- 'tests/t2.py'" not in cmd

    def test_mixed_modified_and_created_roles(self) -> None:
        cmd = _reset_test_files_cmd(
            _test_patch_modified("tests/m.py") + "\n" + _test_patch_created("tests/c.py")
        )
        assert "git checkout -- 'tests/m.py'" in cmd
        assert "rm -f -- 'tests/c.py'" in cmd
        assert "rm -f -- 'tests/m.py'" not in cmd
        assert "git checkout -- 'tests/c.py'" not in cmd

    def test_single_quote_path_is_escaped(self) -> None:
        cmd = _reset_test_files_cmd(_test_patch_modified("tests/it's.py"))
        assert "git checkout -- 'tests/it'\\''s.py'" in cmd
        assert "rm -f" not in cmd

    def test_empty_test_patch_is_noop(self) -> None:
        assert _reset_test_files_cmd("") == "true"


class TestGradeContainerScript:
    def _bundle(self, test_patch: str, apply_candidate: bool = True) -> Any:
        row = {
            "repo": "org/x",
            "instance_id": "x-1",
            "base_commit": "abc",
            "created_at": "2026-01-01 00:00:00",
            "docker_image": "img:1",
            "problem_statement": "s",
            "hints_text": "",
            "interface": "",
            "patch": "diff --git a/src/f.py b/src/f.py\n--- a/src/f.py\n+++ b/src/f.py",
            "test_patch": test_patch,
            "FAIL_TO_PASS": ["tests/t.py::t1"],
            "PASS_TO_PASS": [],
            "install_config": {"test_cmd": "pytest", "log_parser": "p"},
            "meta": {},
        }
        return build_rebench_bundle(row, workspace_dir=Path("/tmp/ws"))

    def test_modified_test_file_never_rm_before_test_patch_apply(self) -> None:
        script = _grade_container_script(self._bundle(_test_patch_modified("tests/t1.py")))
        # The reset (pre-apply) must restore, not delete: a bare ``rm -f`` of
        # a file the test_patch modifies breaks the apply (rc 124).
        assert "rm -f -- 'tests/t1.py'" not in script
        assert "git checkout -- 'tests/t1.py'" in script
        # ... and the restore must happen before the test patch is applied.
        assert script.index("git checkout -- 'tests/t1.py'") < script.index(
            "git apply --whitespace=nowarn /pw/test_patch.diff"
        )

    def test_no_candidate_block_when_apply_candidate_false(self) -> None:
        script = _grade_container_script(
            self._bundle(_test_patch_modified("tests/t1.py")), apply_candidate=False
        )
        assert "/pw/candidate.patch" not in script
        assert "git apply --whitespace=nowarn /pw/test_patch.diff" in script

    def test_candidate_block_present_when_apply_candidate_true(self) -> None:
        script = _grade_container_script(self._bundle(_test_patch_modified("tests/t1.py")))
        assert "git apply --whitespace=nowarn /pw/candidate.patch" in script


# ---------------------------------------------------------------------------
# load_valid_cached_arm: dual-tool-v2 back-compat + dual-tool-v3 fingerprint
# ---------------------------------------------------------------------------


class TestCachedArmBackCompat:
    def _write_eval(self, tmp_path: Path, arm: str, iid: str, cfg: dict[str, Any]) -> Path:
        d = tmp_path / iid
        d.mkdir(parents=True)
        path = d / f"{arm}.eval.json"
        path.write_text(
            json.dumps(
                {
                    "arm": arm,
                    "instance_id": iid,
                    "regime": ARM_FACTORS[arm],
                    "cache_config": cfg,
                    "wall_s": 1.0,
                    "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
                }
            ),
            encoding="utf-8",
        )
        return path

    def test_v2_three_key_regime_still_valid(self, tmp_path: Path) -> None:
        # Simulate an archived dual-tool-v2 cache whose regime predates the "V"
        # key (3-key) and whose cache_config is the legacy 6-key fingerprint.
        cfg = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )
        assert cfg["bridge_contract"] == BRIDGE_CONTRACT_VERSION
        assert set(cfg) == {
            "bridge_contract",
            "model",
            "step_limit",
            "reasoning_effort",
            "r1_max_tokens",
            "r1_max_nodes",
        }
        d = tmp_path / "iid-1"
        d.mkdir(parents=True)
        (d / "A1_react.eval.json").write_text(
            json.dumps(
                {
                    "arm": "A1_react",
                    "instance_id": "iid-1",
                    "regime": {"R": 0, "E": 0, "editor_mode": "literal"},  # no "V"
                    "cache_config": cfg,
                    "wall_s": 1.0,
                    "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
                }
            ),
            encoding="utf-8",
        )
        # The 3-key regime (no V) must validate against ARM_FACTORS (V: 0) once
        # both sides are V-stripped, and the 6-key config must match exactly.
        assert load_valid_cached_arm(tmp_path, "iid-1", "A1_react", expected_config=cfg) is not None

    def test_v2_mismatched_regime_invalid(self, tmp_path: Path) -> None:
        cfg = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )
        d = tmp_path / "iid-2"
        d.mkdir(parents=True)
        # A1_react arm but a regime that actually belongs to A3_edit (E=1).
        (d / "A1_react.eval.json").write_text(
            json.dumps(
                {
                    "arm": "A1_react",
                    "instance_id": "iid-2",
                    "regime": {"R": 0, "E": 1, "editor_mode": "structured"},
                    "cache_config": cfg,
                    "wall_s": 1.0,
                    "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
                }
            ),
            encoding="utf-8",
        )
        assert load_valid_cached_arm(tmp_path, "iid-2", "A1_react", expected_config=cfg) is None

    def test_v3_config_adds_sampling_keys(self) -> None:
        cfg = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=1,
            tokenizer_backend="vllm",
        )
        assert cfg["bridge_contract"] == BRIDGE_CONTRACT_VERSION_V3
        assert cfg["benchmark"] == "swe-rebench"
        assert cfg["v_factor"] == 1
        assert cfg["tokenizer_backend"] == "vllm"
        # Sampling parameters default to the Qwen3.8 Thinking-Mode values and are
        # stamped into the v3 fingerprint (so a sampling change invalidates resume).
        assert cfg["temperature"] == 1.0
        assert cfg["top_p"] == 0.95
        assert cfg["top_k"] == 20
        assert cfg["seed"] == 42
        assert set(cfg) == {
            "bridge_contract",
            "model",
            "step_limit",
            "reasoning_effort",
            "r1_max_tokens",
            "r1_max_nodes",
            "benchmark",
            "v_factor",
            "tokenizer_backend",
            "temperature",
            "top_p",
            "top_k",
            "seed",
        }

    def test_v3_temperature_and_seed_change_invalidate_resume(self, tmp_path: Path) -> None:
        arm = "A7_patchwork"
        good = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=0,
            tokenizer_backend="vllm",
        )
        bad_temp = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=0,
            tokenizer_backend="vllm",
            temperature=0.0,  # old greedy run -> stale
        )
        bad_seed = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=0,
            tokenizer_backend="vllm",
            seed=7,  # different seed -> stale
        )
        self._write_eval(tmp_path, arm, "iid-sampling", good)
        assert (
            load_valid_cached_arm(tmp_path, "iid-sampling", arm, expected_config=good) is not None
        )
        assert (
            load_valid_cached_arm(tmp_path, "iid-sampling", arm, expected_config=bad_temp) is None
        )
        assert (
            load_valid_cached_arm(tmp_path, "iid-sampling", arm, expected_config=bad_seed) is None
        )

    def test_v2_stays_exactly_six_keys_ignoring_sampling(self) -> None:
        # Even when sampling params are passed, the legacy v2 contract must not
        # leak them into the fingerprint (100% back-compat with archived caches).
        cfg = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION,
            temperature=0.0,
            seed=7,
        )
        assert set(cfg) == {
            "bridge_contract",
            "model",
            "step_limit",
            "reasoning_effort",
            "r1_max_tokens",
            "r1_max_nodes",
        }
        assert cfg == make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )

    def test_v3_valid_then_invalidated_by_tokenizer(self, tmp_path: Path) -> None:
        arm = "A7_patchwork"
        good = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=1,
            tokenizer_backend="vllm",
        )
        bad_tok = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=1,
            tokenizer_backend="heuristic",  # different backend -> stale
        )
        self._write_eval(tmp_path, arm, "iid-v3", good)
        assert load_valid_cached_arm(tmp_path, "iid-v3", arm, expected_config=good) is not None
        assert load_valid_cached_arm(tmp_path, "iid-v3", arm, expected_config=bad_tok) is None

    def test_v3_invalidated_by_v_factor(self, tmp_path: Path) -> None:
        arm = "A3_edit"
        good = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=1,
            tokenizer_backend="vllm",
        )
        bad_v = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=0,  # different view factor -> stale
            tokenizer_backend="vllm",
        )
        self._write_eval(tmp_path, arm, "iid-v3b", good)
        assert load_valid_cached_arm(tmp_path, "iid-v3b", arm, expected_config=good) is not None
        assert load_valid_cached_arm(tmp_path, "iid-v3b", arm, expected_config=bad_v) is None

    def test_cross_contract_invalidates(self, tmp_path: Path) -> None:
        # A v2 (6-key) cache must not satisfy a v3 (9-key) expected_config, and
        # vice versa: the extra keys make the fingerprints differ.
        v2 = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )
        v3 = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            benchmark="swe-rebench",
            v_factor=1,
            tokenizer_backend="vllm",
        )
        assert v2 != v3
        arm = "A1_react"
        self._write_eval(tmp_path, arm, "iid-x", v2)  # archived 6-key cache
        assert load_valid_cached_arm(tmp_path, "iid-x", arm, expected_config=v2) is not None
        assert load_valid_cached_arm(tmp_path, "iid-x", arm, expected_config=v3) is None


# ---------------------------------------------------------------------------
# M4 telemetry extractors
# ---------------------------------------------------------------------------


def _assistant_extra(finish_reason: str) -> dict[str, Any]:
    return {"role": "assistant", "extra": {"response": {"finish_reason": finish_reason}}}


def _bash_cmd(cmd: str) -> dict[str, Any]:
    return {
        "role": "assistant",
        "tool_calls": [{"function": {"name": "bash", "arguments": json.dumps({"command": cmd})}}],
    }


class TestM4TelemetryExtractors:
    def test_finish_length_hits_counts_only_length(self) -> None:
        msgs = [
            {"role": "user", "content": "hello"},
            _assistant_extra("length"),
            _assistant_extra("stop"),
            _assistant_extra("length"),
            _assistant_extra("tool_calls"),
        ]
        assert extract_finish_length_hits(msgs) == 2

    def test_finish_length_hits_ignores_missing_extra(self) -> None:
        assert extract_finish_length_hits([{"role": "assistant"}]) == 0
        assert extract_finish_length_hits([{"role": "assistant", "extra": {}}]) == 0

    def test_bash_tracked_edits_flags_out_of_tmp_only(self) -> None:
        msgs = [
            _bash_cmd("sed -i 's/a/b/' src/foo.py"),  # sed -i outside /tmp -> flagged
            _bash_cmd("cat > src/newfile.py"),  # redirect outside /tmp -> flagged
            _bash_cmd("cat > /tmp/scratch.txt"),  # redirect into /tmp -> not flagged
            _bash_cmd("grep -rn foo src/"),  # read-only -> not flagged
            _bash_cmd("cat src/foo.py"),  # read-only -> not flagged
        ]
        flagged = extract_bash_tracked_edits(msgs)
        assert flagged == [
            "sed -i 's/a/b/' src/foo.py",
            "cat > src/newfile.py",
        ]

    def test_bash_tracked_edits_ignores_non_bash(self) -> None:
        msgs = [
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "function": {
                            "name": "editor",
                            "arguments": json.dumps({"command": "cp a b"}),
                        }
                    }
                ],
            }
        ]
        assert extract_bash_tracked_edits(msgs) == []

    def test_bash_tracked_edits_tightened_read_only_and_tmp_not_flagged(self) -> None:
        # Read-only inspection / test / version-control commands that previously
        # tripped the loose verb table, plus /tmp-only and /dev/null writes,
        # must all be IGNORED by the tightened audit.
        msgs = [
            _bash_cmd("sed -n '100,220p' src/foo.py"),
            _bash_cmd("pytest -q tests/test_a.py"),
            _bash_cmd("python -m pytest tests/test_a.py::t"),
            _bash_cmd("git log --oneline -5"),
            _bash_cmd("git status"),
            _bash_cmd("git diff"),
            _bash_cmd("git stash"),
            _bash_cmd("grep -rn TODO src/"),
            _bash_cmd("rg -n foo src/"),
            _bash_cmd("find . -name '*.py'"),
            _bash_cmd("cat > /tmp/repro.py"),
            _bash_cmd("cat >> /tmp/repro.py"),
            _bash_cmd("python3 /tmp/repro.py 2>&1"),
            _bash_cmd("python3 /tmp/repro.py >/dev/null 2>&1"),
            _bash_cmd("echo done >/dev/null"),
        ]
        assert extract_bash_tracked_edits(msgs) == []

    def test_bash_tracked_edits_tightened_genuine_mutations_flagged(self) -> None:
        # Only genuine out-of-/tmp/ file mutations are flagged.
        msgs = [
            _bash_cmd("sed -n '100,220p' src/foo.py"),  # read-only: ignored
            _bash_cmd("pytest -q tests/"),  # read-only: ignored
            _bash_cmd("git log -1"),  # read-only: ignored
            _bash_cmd("sed -i 's/a/b/' src/a.py"),  # in-place edit: flagged
            _bash_cmd("cat > src/a.py"),  # redirect to repo file: flagged
            _bash_cmd("tee pkg/b.py < /tmp/x"),  # tee to repo file: flagged
            _bash_cmd("cp /tmp/repro.py src/c.py"),  # cp into repo: flagged
            _bash_cmd("git apply /pw/candidate.patch"),  # git apply: flagged
        ]
        flagged = extract_bash_tracked_edits(msgs)
        assert flagged == [
            "sed -i 's/a/b/' src/a.py",
            "cat > src/a.py",
            "tee pkg/b.py < /tmp/x",
            "cp /tmp/repro.py src/c.py",
            "git apply /pw/candidate.patch",
        ]

    def test_bash_tracked_edits_python_adhoc_flagged_script_file_ignored(self) -> None:
        msgs = [
            _bash_cmd("python3 /tmp/repro.py 2>&1"),  # bare script file: ignored
            _bash_cmd(
                'python3 -c \'import pathlib; pathlib.Path("src/x.py").write_text("1")\''
            ),  # ad-hoc -c write: flagged
        ]
        assert extract_bash_tracked_edits(msgs) == [
            'python3 -c \'import pathlib; pathlib.Path("src/x.py").write_text("1")\''
        ]


# ---------------------------------------------------------------------------
# build_agent_cmd: emits the dual-tool-v3 sampling flags cleanly
# ---------------------------------------------------------------------------


class TestBuildAgentCmd:
    def test_emits_sampling_flags(self) -> None:
        cmd = build_agent_cmd(
            python_exe=Path("/usr/bin/python3"),
            bridge=Path("/repo/benchmarks/mswea_bridge.py"),
            image="swerebench/sweb.eval.x:latest",
            instruction_file=Path("/tmp/inst.md"),
            out_json=Path("/tmp/out.json"),
            vllm_base_url="http://127.0.0.1:18020/v1",
            model_name="qwen3.8-27b",
            step_limit=45,
            command_timeout_s=60,
            reasoning_effort="medium",
            editor_mode="structured",
        )
        assert cmd.index("--temperature") + 1 < len(cmd)
        assert cmd[cmd.index("--temperature") + 1] == "1.0"
        assert cmd[cmd.index("--top-p") + 1] == "0.95"
        assert cmd[cmd.index("--top-k") + 1] == "20"
        assert cmd[cmd.index("--seed") + 1] == "42"
        # Sampling flags come before the trailing --trajectory-out when set.
        assert (
            cmd.index("--temperature")
            < cmd.index("--top-p")
            < cmd.index("--top-k")
            < cmd.index("--seed")
        )

    def test_sampling_flags_custom_values(self) -> None:
        cmd = build_agent_cmd(
            python_exe=Path("/p"),
            bridge=Path("/b"),
            image="img",
            instruction_file=Path("/i"),
            out_json=Path("/o"),
            vllm_base_url="http://127.0.0.1:18020/v1",
            model_name="qwen3.8-27b",
            step_limit=10,
            command_timeout_s=30,
            reasoning_effort="default",
            editor_mode="literal",
            temperature=0.7,
            top_p=0.9,
            top_k=40,
            seed=7,
        )
        assert cmd[cmd.index("--temperature") + 1] == "0.7"
        assert cmd[cmd.index("--top-p") + 1] == "0.9"
        assert cmd[cmd.index("--top-k") + 1] == "40"
        assert cmd[cmd.index("--seed") + 1] == "7"

    def test_nonpositive_top_k_and_negative_seed_omitted(self) -> None:
        cmd = build_agent_cmd(
            python_exe=Path("/p"),
            bridge=Path("/b"),
            image="img",
            instruction_file=Path("/i"),
            out_json=Path("/o"),
            vllm_base_url="http://127.0.0.1:18020/v1",
            model_name="qwen3.8-27b",
            step_limit=10,
            command_timeout_s=30,
            reasoning_effort="default",
            editor_mode="literal",
            top_k=0,
            seed=-1,
        )
        assert "--top-k" not in cmd
        assert "--seed" not in cmd
        # temperature / top-p are always emitted
        assert "--temperature" in cmd and "--top-p" in cmd
        assert cmd[cmd.index("--temperature") + 1] == "1.0"
        assert cmd[cmd.index("--top-p") + 1] == "0.95"


# ---------------------------------------------------------------------------
# summarize_by_arm: additive M3 telemetry on v2 and v3 payloads
# ---------------------------------------------------------------------------


class TestSummarizeByArm:
    def test_v2_payload_no_view_counters(self) -> None:
        results = [
            {
                "instance_id": "i0",
                "arms": {
                    "A1_react": {
                        "grade": {"resolved": True},
                        "total_tokens": 100,
                        "editor_telemetry": {"edit_calls": 2, "view_calls": 1},
                    },
                    "A7_patchwork": {
                        "grade": {"resolved": False},
                        "total_tokens": 200,
                        "editor_telemetry": {"edit_calls": 3, "str_replace_calls": 2},
                    },
                },
            },
            {
                "instance_id": "i1",
                "arms": {
                    "A1_react": {
                        "grade": {"resolved": False},
                        "total_tokens": 150,
                        "editor_telemetry": {},
                    },
                    "A7_patchwork": {
                        "grade": {"resolved": True},
                        "total_tokens": 250,
                        "editor_telemetry": {"edit_calls": 1},
                    },
                },
            },
        ]
        summary = summarize_by_arm(results, ("A1_react", "A7_patchwork"))
        a7 = summary["A7_patchwork"]
        assert a7["view_summaries"] == 0
        assert a7["view_unit_expansions"] == 0
        assert a7["boundary_rejections"] == 0
        assert a7["finish_length_hits_total"] == 0
        assert a7["bash_tracked_edits_total"] == 0
        # Core telemetry still sums; A7 resolved 1 of 2.
        assert a7["editor_telemetry_totals"]["edit_calls"] == 4
        assert a7["resolved_count"] == 1

    def test_v3_payload_additive_counters(self) -> None:
        results = [
            {
                "instance_id": "i0",
                "arms": {
                    "A7_patchwork": {
                        "grade": {"resolved": True},
                        "total_tokens": 300,
                        "editor_telemetry": {
                            "edit_calls": 4,
                            "view_summaries": 2,
                            "view_unit_expansions": 5,
                            "boundary_rejections": 1,
                        },
                        "finish_length_hits": 2,
                        "bash_tracked_edits": ["cmd1", "cmd2"],
                    },
                },
            },
            {
                "instance_id": "i1",
                "arms": {
                    "A7_patchwork": {
                        "grade": {"resolved": False},
                        "total_tokens": 400,
                        "editor_telemetry": {
                            "view_summaries": 3,
                            "view_unit_expansions": 1,
                            "boundary_rejections": 2,
                        },
                        "finish_length_hits": 1,
                        "bash_tracked_edits": ["cmd3"],
                    },
                },
            },
        ]
        a7 = summarize_by_arm(results, ("A7_patchwork",))["A7_patchwork"]
        assert a7["view_summaries"] == 5  # 2 + 3
        assert a7["view_unit_expansions"] == 6  # 5 + 1
        assert a7["boundary_rejections"] == 3  # 1 + 2
        assert a7["finish_length_hits_total"] == 3  # 2 + 1
        assert a7["bash_tracked_edits_total"] == 3  # len 2 + len 1

    def test_mixed_v2_and_v3_rows_sum_cleanly(self) -> None:
        # A single arm may carry both a v2-style row (no additive keys) and a
        # v3-style row (with them); the additive counters default to 0 for the
        # v2 row and add for the v3 row.
        results = [
            {
                "instance_id": "i0",
                "arms": {
                    "A3_edit": {
                        "grade": {"resolved": True},
                        "total_tokens": 100,
                        "editor_telemetry": {
                            "view_summaries": 0,
                            "view_unit_expansions": 0,
                            "boundary_rejections": 0,
                        },
                    },
                },
            },
            {
                "instance_id": "i1",
                "arms": {
                    "A3_edit": {
                        "grade": {"resolved": True},
                        "total_tokens": 200,
                        "editor_telemetry": {
                            "view_summaries": 4,
                            "view_unit_expansions": 2,
                            "boundary_rejections": 1,
                        },
                        "finish_length_hits": 1,
                        "bash_tracked_edits": ["x"],
                    },
                },
            },
        ]
        a3 = summarize_by_arm(results, ("A3_edit",))["A3_edit"]
        assert a3["view_summaries"] == 4
        assert a3["view_unit_expansions"] == 2
        assert a3["boundary_rejections"] == 1
        assert a3["finish_length_hits_total"] == 1
        assert a3["bash_tracked_edits_total"] == 1


# ---------------------------------------------------------------------------
# final1_eval CLI smoke test (no LLM calls, no Docker, no data artifacts)
# ---------------------------------------------------------------------------


class TestFinal1EvalCli:
    def _run_cli(self, *extra: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["TMPDIR"] = "/tmp"
        env["PYTHONPATH"] = str(_WORKSPACE) + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
        )
        return subprocess.run(
            [sys.executable, "-m", "benchmarks.final1_eval", *extra],
            cwd=_WORKSPACE,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def test_help_exits_zero_without_import_error(self) -> None:
        proc = self._run_cli("--help")
        assert proc.returncode == 0, f"stderr: {proc.stderr[-2000:]}"
        assert "Traceback" not in proc.stderr
        assert "final1_eval" in proc.stdout
        assert "--contract" in proc.stdout
        assert BRIDGE_CONTRACT_VERSION_V3 in proc.stdout
        for flag in ("--temperature", "--top-p", "--top-k", "--seed"):
            assert flag in proc.stdout, f"{flag} missing from --help"

    def test_parse_swe_rebench_dual_tool_v3_arm(self) -> None:
        import benchmarks.final1_eval as cli

        args = cli.build_parser().parse_args(
            ["--benchmark", "swe-rebench", "--contract", "dual-tool-v3", "--arms", "A1_react"]
        )
        assert args.benchmark == "swe-rebench"
        assert args.contract == BRIDGE_CONTRACT_VERSION_V3
        assert args.arms == "A1_react"

    def test_parse_sampling_args(self) -> None:
        import benchmarks.final1_eval as cli

        args = cli.build_parser().parse_args(
            [
                "--contract",
                "dual-tool-v3",
                "--temperature",
                "0.7",
                "--top-p",
                "0.9",
                "--top-k",
                "40",
                "--seed",
                "7",
            ]
        )
        assert args.temperature == 0.7
        assert args.top_p == 0.9
        assert args.top_k == 40
        assert args.seed == 7

    def test_sampling_defaults(self) -> None:
        import benchmarks.final1_eval as cli

        args = cli.build_parser().parse_args([])
        # final1_eval defers temperature resolution to run_evaluation, so the
        # CLI default is None (resolved to 1.0 for v3 / 0.0 for v2 downstream);
        # the other three sampling params carry the generation_config defaults.
        assert args.temperature is None
        assert args.top_p == 0.95
        assert args.top_k == 20
        assert args.seed == 42
