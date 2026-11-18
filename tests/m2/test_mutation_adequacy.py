"""Mutation-testing adequacy audit for M2 (AGENTS.md §6.1).

Injects >= 12 non-equivalent faults into temporary copies of ``m2_retrieval``
modules, runs ``tests/m2`` against the mutated copy, and enforces >= 90%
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
        name="m2_seeds_drop_title_multiplier",
        rel_path="m2_retrieval/seeds.py",
        target="q_weight = TITLE_MULTIPLIER if tok in title_tokens else 1.0",
        replacement="q_weight = 1.0",
        test_file="tests/m2/test_seeds.py",
    ),
    Mutant(
        name="m2_seeds_drop_bm25f_len_norm",
        rel_path="m2_retrieval/seeds.py",
        target="return weight / (1.0 - b + b * ratio)",
        replacement="return weight",
        test_file="tests/m2/test_seeds.py",
    ),
    Mutant(
        name="m2_seeds_skip_system_info_sanitize",
        rel_path="m2_retrieval/seeds.py",
        target="if m_head and _SYSTEM_INFO_HEADER_RE.match(lines[i]):",
        replacement="if False:",
        test_file="tests/m2/test_seeds.py",
    ),
    Mutant(
        name="m2_seeds_skip_url_strip",
        rel_path="m2_retrieval/seeds.py",
        target='mention_text = _URL_RE.sub(" ", sanitized)',
        replacement="mention_text = sanitized",
        test_file="tests/m2/test_seeds.py",
    ),
    Mutant(
        name="m2_rank_invert_rrf_formula",
        rel_path="m2_retrieval/rank.py",
        target="score += 1.0 / (RRF_K + r_lex[nid])",
        replacement="score += float(r_lex[nid]) / RRF_K",
        test_file="tests/m2/test_rank.py",
    ),
    Mutant(
        name="m2_rank_zero_damping",
        rel_path="m2_retrieval/rank.py",
        target="x[nbr] += alpha * xlast[nid] * wt",
        replacement="x[nbr] += 0.0",
        test_file="tests/m2/test_networkx_parity.py",
    ),
    Mutant(
        name="m2_rank_ignore_empty_seeds",
        rel_path="m2_retrieval/rank.py",
        target=(
            "if not seed_weights:\n"
            '        raise RetrievalError("no seed nodes to rank (empty seed set)")'
        ),
        replacement="if False:\n        raise RetrievalError('unused')",
        test_file="tests/m2/test_rank.py",
    ),
    Mutant(
        name="m2_rank_ignore_nonconvergence",
        rel_path="m2_retrieval/rank.py",
        target='raise RetrievalError(f"PageRank failed to converge in {max_iter} iterations")',
        replacement="return x",
        test_file="tests/m2/test_networkx_parity.py",
    ),
    Mutant(
        name="m2_context_break_budget_clamp",
        rel_path="m2_retrieval/context.py",
        target="if candidate_tokens <= max_tokens:",
        replacement="if True:",
        test_file="tests/m2/test_context.py",
    ),
    Mutant(
        name="m2_context_floor_truncation",
        rel_path="m2_retrieval/context.py",
        target="best = _max_fitting_length(len(source), _total, max_tokens)",
        replacement="best = max(10, _max_fitting_length(len(source), _total, max_tokens))",
        test_file="tests/m2/test_context.py",
    ),
    Mutant(
        name="m2_context_ignore_custom_counter",
        rel_path="m2_retrieval/context.py",
        target=(
            "    counter = token_counter or estimate_tokens\n"
            "    nodes_by_id = {node.id: node for node in graph.nodes()}"
        ),
        replacement=(
            "    counter = estimate_tokens\n"
            "    nodes_by_id = {node.id: node for node in graph.nodes()}"
        ),
        test_file="tests/m2/test_context.py",
    ),
    Mutant(
        name="m2_eval_skip_test_tree_filter",
        rel_path="m2_retrieval/eval.py",
        target="if _is_test_path(node.span.path):\n            continue",
        replacement="if False:\n            continue",
        test_file="tests/m2/test_prepare_graph.py",
    ),
    Mutant(
        name="m2_eval_break_backslash_norm",
        rel_path="m2_retrieval/eval.py",
        target='parts = path.replace("\\\\", "/").split("/")',
        replacement='parts = path.split("/")',
        test_file="tests/m2/test_prepare_graph.py",
    ),
    Mutant(
        name="m2_metrics_break_ci_bounds",
        rel_path="m2_retrieval/metrics.py",
        target="lo_idx = int(alpha * n_boot)",
        replacement="lo_idx = n_boot - 1",
        test_file="tests/m2/test_metrics.py",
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
    """Copy ``patchwork`` into ``tmp_root`` and run every mutant against M2 tests."""
    sandbox_src = tmp_root / "src"
    pkg_copy = sandbox_src / "patchwork"
    shutil.copytree(
        PKG_SRC,
        pkg_copy,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    for tf in {m.test_file for m in MUTANTS}:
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


def test_m2_mutation_adequacy_kills_at_least_90_percent(tmp_path: Path) -> None:
    assert len(MUTANTS) >= 12
    results = evaluate_mutants(tmp_path)
    killed_count = sum(1 for _, killed in results if killed)
    kill_rate = killed_count / len(results)
    survivors = [name for name, killed in results if not killed]
    assert kill_rate >= 0.90, (
        f"mutation kill rate {killed_count}/{len(results)} ({kill_rate:.1%}) < 90%; "
        f"survivors={survivors}"
    )
