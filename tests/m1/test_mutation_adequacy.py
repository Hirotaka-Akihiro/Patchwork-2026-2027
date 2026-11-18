"""Mutation-testing adequacy audit for M1 (AGENTS.md §6.1).

Injects >= 12 non-equivalent faults into temporary copies of ``m1_graph``
modules, runs ``tests/m1`` against the mutated copy, and enforces >= 90%
mutant kill rate.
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
        name="m1_c3_skip_head_check",
        rel_path="m1_graph/builder.py",
        target="if not any(head in other[1:] for other in seqs):",
        replacement="if True:",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_c3_break_cycle_guard",
        rel_path="m1_graph/builder.py",
        target="        if class_id in visiting:\n            return []",
        replacement="        if False:\n            return []",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_drop_methods_of_cross_module",
        rel_path="m1_graph/builder.py",
        target=(
            "                for cid in self._c3_mro(ctx.class_id):\n"
            "                    methods = self._methods_of(cid)"
        ),
        replacement=(
            "                for cid in self._c3_mro(ctx.class_id):\n"
            "                    methods = info.class_methods.get(cid, {})"
        ),
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_skip_overload_filter",
        rel_path="m1_graph/builder.py",
        target="                if self._is_overload(child):\n                    continue",
        replacement="                if False:\n                    continue",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_break_relative_dots",
        rel_path="m1_graph/builder.py",
        target="        return parts[: max(len(parts) - dots, 0)]",
        replacement="        return parts[: max(len(parts) - dots + 1, 0)]",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_drop_dotted_base_lookup",
        rel_path="m1_graph/builder.py",
        target='        if "." not in base_expr:',
        replacement="        if True:",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_drop_field_type_resolution",
        rel_path="m1_graph/builder.py",
        target=(
            "        if ctx.class_id is not None:\n            field = self._field_of_base(base)"
        ),
        replacement="        if False:\n            field = self._field_of_base(base)",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_skip_ambiguous_branch",
        rel_path="m1_graph/builder.py",
        target="        if len(cands) > 1:\n            return self._ambiguous(cands)",
        replacement="        if False:\n            return self._ambiguous(cands)",
        test_file="tests/m1/test_builder.py",
    ),
    Mutant(
        name="m1_break_merge_update_node",
        rel_path="m1_graph/builder.py",
        target="        if self.graph.has_node(node.id):\n            self.graph.update_node(node)",
        replacement="        if False:\n            self.graph.update_node(node)",
        test_file="tests/m1/test_merge_collision.py",
    ),
    Mutant(
        name="m1_break_f6_col_to_byte",
        rel_path="m1_graph/graph.py",
        target='    return line_start + len(lines[line - 1][:col].encode("utf-8"))',
        replacement='    return line_start + len(lines[line - 1][: col + 1].encode("utf-8"))',
        test_file="tests/m1/test_graph.py",
    ),
    Mutant(
        name="m1_skip_duplicate_node_guard",
        rel_path="m1_graph/graph.py",
        target=(
            "        if node.id in self._nodes:\n"
            '            raise GraphError(f"duplicate node id: {node.id}")'
        ),
        replacement=(
            '        if False:\n            raise GraphError(f"duplicate node id: {node.id}")'
        ),
        test_file="tests/m1/test_graph.py",
    ),
    Mutant(
        name="m1_skip_calls_resolution_guard",
        rel_path="m1_graph/graph.py",
        target=(
            "        if edge.kind is EdgeKind.CALLS:\n"
            "            if edge.resolution is None:\n"
            '                raise GraphError("calls edge requires a resolution")'
        ),
        replacement=(
            "        if edge.kind is EdgeKind.CALLS:\n"
            "            if False:\n"
            '                raise GraphError("calls edge requires a resolution")'
        ),
        test_file="tests/m1/test_graph.py",
    ),
    Mutant(
        name="m1_break_col_range_guard",
        rel_path="m1_graph/graph.py",
        target="    if not 0 <= col <= len(lines[line - 1]):",
        replacement="    if False:",
        test_file="tests/m1/test_graph.py",
    ),
    Mutant(
        name="m1_drop_bom_strip_in_refresh",
        rel_path="m1_graph/builder.py",
        target='    clean_text = text.lstrip("\\ufeff")',
        replacement="    clean_text = text",
        test_file="tests/m1/test_builder.py",
    ),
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
        timeout=30.0,
        check=False,
    )
    return proc.returncode


def evaluate_mutants(tmp_root: Path) -> list[tuple[str, bool]]:
    """Copy ``patchwork`` into ``tmp_root`` and run every mutant against M1 tests."""
    sandbox_src = tmp_root / "src"
    pkg_copy = sandbox_src / "patchwork"
    shutil.copytree(
        PKG_SRC,
        pkg_copy,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    for tf in (
        "tests/m1/test_builder.py",
        "tests/m1/test_graph.py",
        "tests/m1/test_merge_collision.py",
    ):
        assert _run_suite(sandbox_src, tf) == 0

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


def test_m1_mutation_adequacy_kills_at_least_90_percent(tmp_path: Path) -> None:
    assert len(MUTANTS) >= 12
    results = evaluate_mutants(tmp_path)
    killed_count = sum(1 for _, killed in results if killed)
    kill_rate = killed_count / len(results)
    survivors = [name for name, killed in results if not killed]
    assert kill_rate >= 0.90, (
        f"mutation kill rate {killed_count}/{len(results)} ({kill_rate:.1%}) < 90%; "
        f"survivors={survivors}"
    )
