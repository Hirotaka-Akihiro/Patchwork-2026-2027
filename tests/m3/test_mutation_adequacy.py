"""Mutation-testing adequacy audit for M3 (AGENTS.md §6.1).

Injects a battery of non-equivalent faults into temporary copies of
``compile_gate.py``, ``transform.py`` and ``editor.py``, runs the
corresponding M3 test suite under ``PYTHONPATH`` pointing at the mutated copy,
and asserts an overall kill rate >= 90%. The ``editor.py`` mutants target the
invisible CodeStruct view / boundary paths (Alg 1 structural outline + range
snap, Alg 2 unit-boundary conservation) and are required to be killed 100%.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_SRC = REPO_ROOT / "src" / "patchwork"


@dataclass(frozen=True)
class Mutant:
    name: str
    rel_path: str
    target: str
    replacement: str
    test_file: str


MUTANTS: tuple[Mutant, ...] = (
    Mutant(
        name="cg_skip_compile_semantic",
        rel_path="m3_editing/compile_gate.py",
        target='        compile(text, filename, "exec")',
        replacement="        pass",
        test_file="tests/m3/test_compile_gate.py",
    ),
    Mutant(
        name="cg_flip_rejected_flag",
        rel_path="m3_editing/compile_gate.py",
        target=(
            "        return GateVerdict(rejected=True, reason=reason, line=err.line, col=err.col)"
        ),
        replacement=(
            "        return GateVerdict(rejected=False, reason=reason, line=err.line, col=err.col)"
        ),
        test_file="tests/m3/test_compile_gate.py",
    ),
    Mutant(
        name="cg_break_offset_norm",
        rel_path="m3_editing/compile_gate.py",
        target=(
            "        col: int | None = offset - 1 "
            "if isinstance(offset, int) and offset >= 1 else None"
        ),
        replacement=(
            "        col: int | None = offset if isinstance(offset, int) and offset >= 1 else None"
        ),
        test_file="tests/m3/test_compile_gate.py",
    ),
    Mutant(
        name="cg_drop_filename_label",
        rel_path="m3_editing/compile_gate.py",
        target='        reason = f"{filename}: {err.reason}{location}"',
        replacement='        reason = f"{err.reason}{location}"',
        test_file="tests/m3/test_compile_gate.py",
    ),
    Mutant(
        name="tr_skip_prewrite_gate",
        rel_path="m3_editing/transform.py",
        target="    if verdict.rejected:",
        replacement="    if False:",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_break_exact_span_end",
        rel_path="m3_editing/transform.py",
        target="        and rng.end.column == span.end_col",
        replacement="        and rng.end.column >= 0",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_invert_changed_flag",
        rel_path="m3_editing/transform.py",
        target="    changed = candidate_body != body_text",
        replacement="    changed = True",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_drop_bom_write",
        rel_path="m3_editing/transform.py",
        target='        if has_bom:\n            payload = b"\\xef\\xbb\\xbf" + payload',
        replacement="        if False:\n            payload = b''",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_skip_bom_strip_on_read",
        rel_path="m3_editing/transform.py",
        target="    body_text = raw_text[1:] if has_bom else raw_text",
        replacement="    body_text = raw_text",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_break_rebind_scope",
        rel_path="m3_editing/transform.py",
        target="        return start_in and end_in",
        replacement="        return True",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_break_rebind_skip_name",
        rel_path="m3_editing/transform.py",
        target=(
            "        if self._skip_name_node is not None and node is self._skip_name_node:\n"
            "            return False"
        ),
        replacement="        if False:\n            return False",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_break_returns_remove",
        rel_path="m3_editing/transform.py",
        target='        if src in {"-", ""}:',
        replacement='        if src == "":',
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_break_normalize_crlf",
        rel_path="m3_editing/transform.py",
        target='    if newline != "\\n":\n        dedented = dedented.replace("\\n", newline)',
        replacement=(
            '    if False and newline != "\\n":\n'
            '        dedented = dedented.replace("\\n", newline)'
        ),
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="tr_drop_post_span_refresh",
        rel_path="m3_editing/transform.py",
        target=(
            "        post_span = _refresh_span(\n"
            "            candidate_body, target, matched, instruction, "
            "module, pos_map, rebuilt, snip_mod\n"
            "        )"
        ),
        replacement="        post_span = None",
        test_file="tests/m3/test_transform.py",
    ),
    Mutant(
        name="ed_skip_compile_gate",
        rel_path="m3_editing/editor.py",
        target=(
            "        verdict = compile_gate(cand_body, filename=rel_path)\n"
            "        if verdict.rejected:"
        ),
        replacement=(
            "        verdict = compile_gate(cand_body, filename=rel_path)\n        if False:"
        ),
        test_file="tests/m3/test_editor.py",
    ),
    Mutant(
        name="ed_skip_structural_guard",
        rel_path="m3_editing/editor.py",
        target="        if struct_err is not None:",
        replacement="        if False:",
        test_file="tests/m3/test_editor.py",
    ),
    # --- Alg 1 (view) mutants: structural outline for > 400-line Python views ---
    Mutant(
        name="ed_skip_outline_on_total",
        rel_path="m3_editing/editor.py",
        target="        and total > _MAX_VIEW_LINES",
        replacement="        and False",
        test_file="tests/m3/test_editor.py",
    ),
    Mutant(
        name="ed_break_outline_zero_defs",
        rel_path="m3_editing/editor.py",
        target="    spans = _cst_outline_spans(body)",
        replacement="    spans = ()",
        test_file="tests/m3/test_editor.py",
    ),
    # --- Alg 1 (view) mutants: ranged view snapping to whole syntactic units ---
    Mutant(
        name="ed_skip_snap_call",
        rel_path="m3_editing/editor.py",
        target="        snapped = _snap_view_range_to_unit(body, start_line, end_line)",
        replacement="        snapped = None",
        test_file="tests/m3/test_editor.py",
    ),
    Mutant(
        name="ed_break_snap_fits_threshold",
        rel_path="m3_editing/editor.py",
        target="        return sp.end_line - sp.start_line + 1 <= _MAX_VIEW_LINES",
        replacement="        return False",
        test_file="tests/m3/test_editor.py",
    ),
    # --- Alg 2 (unit-boundary conservation) mutants ---
    Mutant(
        name="ed_skip_boundary_check",
        rel_path="m3_editing/editor.py",
        target=(
            "        if struct_err is None:\n"
            "            struct_err = _check_unit_boundary_conservation("
        ),
        replacement=(
            "        if False:\n            struct_err = _check_unit_boundary_conservation("
        ),
        test_file="tests/m3/test_editor.py",
    ),
    Mutant(
        name="ed_break_boundary_scope_equal",
        rel_path="m3_editing/editor.py",
        target="        if o_scope == c_scope:",
        replacement="        if False:",
        test_file="tests/m3/test_editor.py",
    ),
    Mutant(
        name="ed_break_boundary_swallow_branch",
        rel_path="m3_editing/editor.py",
        target="        if c_scope and not o_scope:",
        replacement="        if False:",
        test_file="tests/m3/test_editor.py",
    ),
)

# The new CodeStruct view/boundary (Alg 1+2) mutants must all be killed; the
# overall suite must still clear the 90% adequacy bar.
VIEW_BOUNDARY_MUTANTS: frozenset[str] = frozenset(
    {
        "ed_skip_outline_on_total",
        "ed_break_outline_zero_defs",
        "ed_skip_snap_call",
        "ed_break_snap_fits_threshold",
        "ed_skip_boundary_check",
        "ed_break_boundary_scope_equal",
        "ed_break_boundary_swallow_branch",
    }
)


def _run_suite(src_dir: Path, test_rel: str) -> int:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing}" if existing else str(src_dir)
    env.setdefault("TMPDIR", "/tmp")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-x", str(REPO_ROOT / test_rel)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120.0,
        check=False,
    )
    return proc.returncode


def evaluate_mutants(tmp_root: Path) -> list[tuple[str, bool]]:
    """Copy ``patchwork`` into ``tmp_root`` and run every mutant against M3 tests."""
    sandbox_src = tmp_root / "src"
    pkg_copy = sandbox_src / "patchwork"
    shutil.copytree(
        PKG_SRC,
        pkg_copy,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    assert _run_suite(sandbox_src, "tests/m3/test_compile_gate.py") == 0
    assert _run_suite(sandbox_src, "tests/m3/test_transform.py") == 0

    results: list[tuple[str, bool]] = []
    for mutant in MUTANTS:
        target_file = pkg_copy / mutant.rel_path
        original = target_file.read_text(encoding="utf-8")
        assert mutant.target in original, f"target snippet missing for {mutant.name}"
        assert original.count(mutant.target) == 1, f"ambiguous target for {mutant.name}"
        target_file.write_text(
            original.replace(mutant.target, mutant.replacement, 1),
            encoding="utf-8",
        )
        try:
            rc = _run_suite(sandbox_src, mutant.test_file)
            results.append((mutant.name, rc != 0))
        finally:
            target_file.write_text(original, encoding="utf-8")
    return results


def test_m3_mutation_adequacy_kills_at_least_90_percent(tmp_path: Path) -> None:
    assert len(MUTANTS) >= 12
    results = evaluate_mutants(tmp_path)
    killed_count = sum(1 for _, killed in results if killed)
    kill_rate = killed_count / len(results)
    survivors = [name for name, killed in results if not killed]
    assert kill_rate >= 0.90, (
        f"mutation kill rate {killed_count}/{len(results)} ({kill_rate:.1%}) < 90%; "
        f"survivors={survivors}"
    )
    # The new Alg 1+2 view/boundary mutants are required to be fully killed.
    survivors_by_name = dict(results)
    vb_survivors = [n for n in VIEW_BOUNDARY_MUTANTS if not survivors_by_name.get(n, False)]
    assert not vb_survivors, f"new view/boundary mutants survived: {vb_survivors}"
