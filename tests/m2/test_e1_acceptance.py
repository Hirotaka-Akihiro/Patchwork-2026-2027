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
    # Official M2 acceptance gates (issue #2): file@1 >= 0.67, func-MRR >= 0.50.
    assert result.aggregate.file_at_1 >= 0.67
    assert result.aggregate.func_mrr >= 0.50
    assert result.gates["file_at_1"] is True
    assert result.gates["func_mrr"] is True
    assert result.file_at_1_ci.n_boot == 1000
    assert result.func_mrr_ci.n_boot == 1000
