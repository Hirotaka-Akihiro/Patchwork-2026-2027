"""CLI error-path coverage: ``patchwork.cli.app`` invoked in-process.

Pins the observable failure contract for the implemented commands (``m1
build``, ``m2 rank``, ``m2 eval``, ``visualize``) when their inputs are
missing, malformed, or out of contract. Contracts pinned (against
``src/patchwork/cli.py``):

1. ``m1 build`` with a ``root`` that is not a directory (e.g. a regular
   file) → ``app`` returns int 2, prints ``error: not a directory: <path>``
   to stdout, and raises nothing (no uncaught traceback at the API
   boundary).
2. ``m1 build`` with a nonexistent ``root`` → same contract as (1).
3. ``m2 rank`` with a valid issue file but a missing ``--graph`` file →
   ``app`` raises ``SystemExit(2)`` (same code as argparse usage errors),
   printing ``error: graph file not found: <path>`` to stdout; no
   ``FileNotFoundError``/traceback escapes.
4. ``m2 eval`` with a missing ``--graph`` file → same ``SystemExit(2)``
   contract as (3) (the graph is loaded before the E1 dir is checked).
5. ``m2 eval`` with a valid graph but a missing ``--e1`` directory →
   ``app`` returns int 2, prints ``error: E1 directory not found: <path>``.
6. ``m1 rank`` no longer exists (dead stub removed): argparse rejects it
   with ``SystemExit(2)`` and an ``invalid choice`` message on stderr —
   the command cannot silently exit 0.
7. ``--top-k <= 0`` on ``m2 rank`` and ``visualize`` and ``--max-tokens
   <= 0`` on ``visualize`` → argparse ``SystemExit(2)`` with a
   ``must be a positive integer`` message on stderr (rejected before any
   command body runs).
8. ``m2 rank`` / ``m2 eval`` with a graph file that is not valid JSON →
   ``SystemExit(2)`` with ``error: invalid graph file ...`` on stderr
   (no ``json.JSONDecodeError`` traceback).
9. ``m2 rank`` whose inputs make ranking impossible (empty graph, or issue
   text with no matching tokens → empty seed set) → ``app`` returns int 2
   with ``error: ranking failed: ...`` on stderr; no ``RetrievalError``
   traceback escapes.
10. ``visualize`` with a graph-JSON file target whose content violates the
    graph schema → ``app`` returns int 2 with ``error: visualization
    failed: ...`` on stderr (no ``ValueError``/``KeyError`` traceback).

All tests are offline: no corpus, no network; only tiny synthetic files in
``tmp_path``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from patchwork.cli import app


def _graph_json(tmp_path: Path) -> Path:
    """Write a minimal (empty) graph JSON file and return its path."""
    p = tmp_path / "graph.json"
    p.write_text(json.dumps({"nodes": [], "edges": []}) + "\n", encoding="utf-8")
    return p


def _assert_no_traceback(captured) -> None:
    """A single captured result must contain no uncaught traceback text."""
    for stream in (captured.out, captured.err):
        assert "Traceback (most recent call last)" not in stream
        assert "Traceback" not in stream


def _assert_no_traceback_spew(capsys: pytest.CaptureFixture[str]) -> None:
    """The API boundary must fail clean, not with an uncaught traceback."""
    _assert_no_traceback(capsys.readouterr())


# ---------------------------------------------------------------------------
# 1. m1 build: root is a file, not a directory
# ---------------------------------------------------------------------------


def test_m1_build_not_a_directory_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    f = tmp_path / "not_a_dir.py"
    f.write_text("x = 1\n", encoding="utf-8")

    rc = app(["m1", "build", str(f)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: not a directory: {f}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 2. m1 build: nonexistent root
# ---------------------------------------------------------------------------


def test_m1_build_nonexistent_root_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    missing = tmp_path / "no-such-tree"

    rc = app(["m1", "build", str(missing)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: not a directory: {missing}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 3. m2 rank: missing graph file (valid issue file)
# ---------------------------------------------------------------------------


def test_m2_rank_missing_graph_raises_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    issue = tmp_path / "issue.txt"
    issue.write_text("greeting greet\n", encoding="utf-8")
    missing_graph = tmp_path / "no-such-graph.json"

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "rank", str(issue), "--graph", str(missing_graph)])

    assert excinfo.value.code == 2
    out = capsys.readouterr().out
    assert f"error: graph file not found: {missing_graph}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 4. m2 eval: missing graph file
# ---------------------------------------------------------------------------


def test_m2_eval_missing_graph_raises_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    missing_graph = tmp_path / "no-such-graph.json"
    e1 = tmp_path / "e1"
    e1.mkdir()

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "eval", "--graph", str(missing_graph), "--e1", str(e1)])

    assert excinfo.value.code == 2
    out = capsys.readouterr().out
    assert f"error: graph file not found: {missing_graph}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 5. m2 eval: missing E1 directory (valid graph)
# ---------------------------------------------------------------------------


def test_m2_eval_missing_e1_dir_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    graph = _graph_json(tmp_path)
    missing_e1 = tmp_path / "no-such-e1-dir"

    rc = app(["m2", "eval", "--graph", str(graph), "--e1", str(missing_e1)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: E1 directory not found: {missing_e1}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 6. m1 rank: dead stub removed — invalid choice exits 2
# ---------------------------------------------------------------------------


def test_m1_rank_removed_invalid_choice_systemexit_2(capsys: pytest.CaptureFixture[str]) -> None:
    """The dead ``m1 rank`` stub no longer exists; argparse rejects it.

    Previously ``m1 rank`` silently returned 0 (the dispatcher's fallthrough
    default), which looked like a successful no-op to callers and CI.
    """
    with pytest.raises(SystemExit) as excinfo:
        app(["m1", "rank"])

    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "invalid choice: 'rank'" in captured.err
    _assert_no_traceback(captured)


def test_m2_unknown_subcommand_systemexit_2(capsys: pytest.CaptureFixture[str]) -> None:
    """Unknown m2 subcommands are argparse rejections, not silent 0s."""
    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "frobnicate"])

    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "invalid choice: 'frobnicate'" in captured.err
    _assert_no_traceback(captured)


# ---------------------------------------------------------------------------
# 7. non-positive --top-k / --max-tokens rejected at parse time
# ---------------------------------------------------------------------------


def test_m2_rank_nonpositive_top_k_rejected(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    issue = tmp_path / "issue.txt"
    issue.write_text("greeting greet\n", encoding="utf-8")
    graph = _graph_json(tmp_path)

    for bad in ("0", "-1", "notanint"):
        with pytest.raises(SystemExit) as excinfo:
            app(["m2", "rank", str(issue), "--graph", str(graph), "--top-k", bad])
        assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "must be a positive integer" in captured.err
    _assert_no_traceback(captured)


def test_visualize_nonpositive_top_k_rejected(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    target = tmp_path / "graph.json"
    target.write_text(json.dumps({"nodes": [], "edges": []}) + "\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        app(["visualize", str(target), "--top-k", "0", "--no-open"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "must be a positive integer" in captured.err
    _assert_no_traceback(captured)


def test_visualize_nonpositive_max_tokens_rejected(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    target = tmp_path / "graph.json"
    target.write_text(json.dumps({"nodes": [], "edges": []}) + "\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        app(["visualize", str(target), "--max-tokens", "-5", "--no-open"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "must be a positive integer" in captured.err
    _assert_no_traceback(captured)


# ---------------------------------------------------------------------------
# 8. malformed graph JSON file (both m2 rank and m2 eval)
# ---------------------------------------------------------------------------


def _malformed_graph(tmp_path: Path) -> Path:
    p = tmp_path / "bad-graph.json"
    p.write_text("{ this is not valid json\n", encoding="utf-8")
    return p


def test_m2_rank_malformed_graph_json_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    issue = tmp_path / "issue.txt"
    issue.write_text("greeting greet\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "rank", str(issue), "--graph", str(_malformed_graph(tmp_path))])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "error: invalid graph file" in captured.err
    _assert_no_traceback(captured)


def test_m2_eval_malformed_graph_json_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    e1 = tmp_path / "e1"
    e1.mkdir()

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "eval", "--graph", str(_malformed_graph(tmp_path)), "--e1", str(e1)])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "error: invalid graph file" in captured.err
    _assert_no_traceback(captured)


# ---------------------------------------------------------------------------
# 9. m2 rank: RetrievalError at the command boundary
# ---------------------------------------------------------------------------


def _issue(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "issue.txt"
    p.write_text(text, encoding="utf-8")
    return p


def test_m2_rank_empty_seed_set_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Issue text with no token match → empty seed set → RetrievalError → 2."""
    graph = _graph_json(tmp_path)
    issue = _issue(tmp_path, "zqq\n")

    rc = app(["m2", "rank", str(issue), "--graph", str(graph)])

    assert rc == 2
    captured = capsys.readouterr()
    assert "error: ranking failed:" in captured.err
    _assert_no_traceback(captured)


def test_m2_rank_unmatched_tokens_only_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """A graph with a function node that no issue token matches → 2."""
    p = tmp_path / "graph.json"
    p.write_text(
        json.dumps(
            {
                "nodes": [
                    {
                        "id": "mod.py#f",
                        "kind": "function",
                        "span": {
                            "path": "mod.py",
                            "start_byte": 0,
                            "end_byte": 20,
                            "start_line": 1,
                            "start_col": 0,
                            "end_line": 2,
                            "end_col": 0,
                        },
                        "docstring": None,
                        "source": None,
                    }
                ],
                "edges": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    issue = _issue(tmp_path, "zqq\n")

    rc = app(["m2", "rank", str(issue), "--graph", str(p)])

    assert rc == 2
    captured = capsys.readouterr()
    assert "error: ranking failed:" in captured.err
    _assert_no_traceback(captured)


# ---------------------------------------------------------------------------
# 10. visualize: malformed graph file target returns 2
# ---------------------------------------------------------------------------


def test_visualize_malformed_graph_file_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    target = tmp_path / "graph.json"
    target.write_text("definitely not json", encoding="utf-8")

    rc = app(["visualize", str(target), "--no-open"])

    assert rc == 2
    captured = capsys.readouterr()
    assert "error: visualization failed:" in captured.err
    _assert_no_traceback(captured)
