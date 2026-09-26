"""M1 golden-corpus test: vendored requests 2.34.2 (corpus-a, Apache-2.0).

Offline: builds the frozen snapshot under ``benchmarks/corpora/requests`` and
asserts lower bounds from the 2026-09-26 acceptance run (``benchmarks/results/``),
that every ``calls`` edge carries a resolution status, and that two builds hash
identically.
"""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import CallResolution, EdgeKind, build_graph

CORPUS = Path(__file__).resolve().parents[2] / "benchmarks" / "corpora" / "requests"


def test_corpus_a_golden_counts() -> None:
    g = build_graph(CORPUS)
    assert len(g.nodes()) >= 1200
    assert len(g.edges()) >= 3500


def test_corpus_a_every_calls_edge_has_status() -> None:
    g = build_graph(CORPUS)
    calls = [e for e in g.edges() if e.kind is EdgeKind.CALLS]
    assert calls
    for e in calls:
        assert e.resolution is not None
        if e.resolution is CallResolution.AMBIGUOUS:
            assert e.candidates


def test_corpus_a_two_builds_same_hash() -> None:
    assert build_graph(CORPUS).sha256() == build_graph(CORPUS).sha256()
