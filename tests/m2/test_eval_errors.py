"""M2 E1 harness: error-path / edge-case coverage for ``load_e1`` and ``run_e1``.

These tests pin the *actual* failure behavior of the E1 evaluation harness
(``src/patchwork/m2_retrieval/eval.py``) on the failure modes the dispatch
calls out, using tiny synthetic E1 dirs and graphs built in ``tmp_path``
(no network, no corpus):

1. ``load_e1`` with an issue whose per-issue text file is missing →
   ``FileNotFoundError`` (the harness raises before any ranking).
2. ``load_e1`` with a malformed ``labels.json`` → ``json.JSONDecodeError``.
3. ``run_e1`` where an issue's text sanitizes down to zero usable seeds →
   ``RetrievalError`` propagates out of ``run_e1`` (the issue is *not*
   skipped with zero metrics; the whole run fails loudly).
4. ``run_e1`` where an issue's expected file/func are absent from the graph →
   does *not* crash; the issue is ranked over the available graph and its
   per-issue metrics come back as zeros (file@1=False, func-MRR=0.0).

All observable I/O only; the only on-disk artifacts are the synthetic E1
dirs we create ourselves.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from patchwork.m1_graph import Edge, EdgeKind, Graph, Node, NodeKind, Span
from patchwork.m2_retrieval import RetrievalError, load_e1, run_e1

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _span(path: str, sl: int, el: int) -> Span:
    return Span(path, sl * 10, el * 10, sl, 0, el, 0)


def _write_e1_dir(
    e1_dir: Path,
    *,
    labels_obj: object,
    text_files: dict[str, str],
) -> None:
    """Write a synthetic E1 dir: ``labels.json`` plus named per-issue text files."""
    e1_dir.mkdir(parents=True, exist_ok=True)
    (e1_dir / "labels.json").write_text(
        json.dumps(labels_obj) if not isinstance(labels_obj, str) else labels_obj,
        encoding="utf-8",
    )
    for name, body in text_files.items():
        (e1_dir / name).write_text(body, encoding="utf-8")


def _labels_one_issue(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "issue_id": "42",
        "title": "greeting bug",
        "text_file": "issue-42.txt",
        "expected_files": ["src/app.py"],
        "expected_funcs": ["src/app.py#greet"],
        "fix_commit": "abc123",
    }
    base.update(overrides)
    return {"issues": [base]}


def _tiny_graph() -> Graph:
    """A two-node function graph with one containment edge (offline)."""
    g = Graph()
    g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 10)))
    g.add_node(
        Node(
            "src/app.py#greet",
            NodeKind.FUNCTION,
            _span("src/app.py", 3, 8),
            docstring="Send a greeting to the user.",
        )
    )
    g.add_edge(Edge("src/app.py", "src/app.py#greet", EdgeKind.CONTAINS))
    return g


# ---------------------------------------------------------------------------
# 1. load_e1: missing per-issue text file
# ---------------------------------------------------------------------------


def test_load_e1_missing_text_file_raises_file_not_found(tmp_path: Path) -> None:
    labels = _labels_one_issue(text_file="issue-42.txt")
    # The labels file references a text file that we deliberately do not write.
    _write_e1_dir(tmp_path, labels_obj=labels, text_files={})

    with pytest.raises(FileNotFoundError) as excinfo:
        load_e1(tmp_path)
    # The harness names the missing path in the message.
    assert "issue-42.txt" in str(excinfo.value)


def test_load_e1_missing_labels_file_raises_file_not_found(tmp_path: Path) -> None:
    # No labels.json at all -> FileNotFoundError with the expected path.
    (tmp_path / "issue-42.txt").write_text("greeting", encoding="utf-8")
    with pytest.raises(FileNotFoundError) as excinfo:
        load_e1(tmp_path)
    assert "labels.json" in str(excinfo.value)


# ---------------------------------------------------------------------------
# 2. load_e1: malformed labels.json
# ---------------------------------------------------------------------------


def test_load_e1_malformed_labels_json_raises_json_error(tmp_path: Path) -> None:
    # ``json.dumps`` cannot produce this, so we write the raw string directly.
    _write_e1_dir(tmp_path, labels_obj="{ this is not valid json ]", text_files={})

    with pytest.raises(json.JSONDecodeError):
        load_e1(tmp_path)


# ---------------------------------------------------------------------------
# 3. run_e1: an issue whose sanitized text yields zero seeds
# ---------------------------------------------------------------------------


def test_run_e1_zero_seeds_propagates_retrieval_error(tmp_path: Path) -> None:
    # Issue text that is entirely stop words tokenizes to tokens, but after
    # stop-word filtering every token is dropped -> map_seeds returns zero
    # seeds -> rank() raises RetrievalError, which propagates out of run_e1.
    labels = _labels_one_issue(
        title="the and a",
        text_file="issue-42.txt",
        expected_files=["src/app.py"],
        expected_funcs=["src/app.py#greet"],
    )
    _write_e1_dir(
        tmp_path,
        labels_obj=labels,
        text_files={"issue-42.txt": "the and a"},
    )

    with pytest.raises(RetrievalError) as excinfo:
        run_e1(_tiny_graph(), tmp_path)
    assert "no seed nodes" in str(excinfo.value)


# ---------------------------------------------------------------------------
# 4. run_e1: an issue whose expected file is absent from the graph
# ---------------------------------------------------------------------------


def test_run_e1_file_not_in_graph_yields_zero_metrics_not_crash(tmp_path: Path) -> None:
    # The graph only contains src/app.py#User.greet, but the issue is labeled
    # with an expected file/func (src/other.py#handle_401) that does not exist
    # in the graph. run_e1 must NOT crash; it ranks over the available graph
    # and reports zero per-issue metrics for the missing fix.
    labels = _labels_one_issue(
        title="unauthorized response bug",
        text_file="issue-42.txt",
        expected_files=["src/other.py"],
        expected_funcs=["src/other.py#handle_401"],
    )
    _write_e1_dir(
        tmp_path,
        labels_obj=labels,
        # Text that seeds against the present node so the run proceeds.
        text_files={"issue-42.txt": "greeting greet"},
    )

    result = run_e1(_tiny_graph(), tmp_path)

    # Exactly one issue, ranked over the single available function node.
    assert len(result.issues) == 1
    r = result.issues[0]

    # The present node was ranked, but it is not the labeled fix.
    assert [rn.node_id for rn in r.ranked] == ["src/app.py#greet"]

    # Metrics: the labeled file/func never appear in the ranking -> zeros.
    assert r.metrics.issue_id == "42"
    assert r.metrics.file_at_1 is False
    assert r.metrics.file_at_10 is False
    assert r.metrics.func_at_10 is False
    assert r.metrics.func_mrr == 0.0
    assert r.metrics.true_fix_rank is None

    # Aggregate + gates reflect the single zero-metric issue, not a crash.
    assert result.aggregate.n_issues == 1
    assert result.aggregate.file_at_1 == 0.0
    assert result.aggregate.func_mrr == 0.0
    assert result.gates == {"file_at_1": False, "func_mrr": False}
