"""Offline M2 acceptance test over the frozen Requests E1 corpus."""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import build_graph
from patchwork.m2_retrieval import run_e1

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "benchmarks" / "corpora" / "requests"
E1 = ROOT / "benchmarks" / "e1"


def test_e1_quality_gates() -> None:
    result = run_e1(build_graph(CORPUS), E1)
    assert len(result.issues) == 10
    assert result.aggregate.file_at_1 >= 0.5
    assert result.aggregate.func_mrr >= 0.35
    assert result.file_at_1_ci.n_boot == 1000
    assert result.func_mrr_ci.n_boot == 1000
