"""Tests for :mod:`patchwork.evalcorpus.evaluate` (slice R1b).

The held-out evaluation runner, exercised against tiny synthetic repos
through the **real** M1+M2 stack (no fakes of the retrieval path):

* per instance the runner composes the shipped M2 ranking path —
  ``prepare_retrieval_graph`` -> ``map_seeds`` -> ``rank`` — over an M1
  ``build_graph`` of the instance workspace (the same composition the CLI
  ``m2 rank`` command runs, minus the graph-file round-trip, which is an
  exact ``to_dict``/``from_dict`` no-op);
* the ledger is a synthetic JSONL in the shape of the committed
  ``docs/eval/swebench-pro-labels.jsonl`` (label fields plus the Pro
  instance fields) — the label pipeline is NOT re-run;
* workspaces are pre-prepared under the E4a cache layout via the real
  ``prepare_workspace`` with a fake fetcher (no network).

Covered:

1. A statement naming a distinctive symbol -> that file first in
   ``ranked_files_top10`` (and present in the top-10) and ``file_at_1 == 1``;
   function MRR / MAP over the gold function.
2. A no-hit statement -> per-instance metrics 0, gracefully (a zero-seed
   match is a degenerate result, not an error entry).
3. Missing workspace -> ``errors`` entry; the batch continues.
4. ``limit`` truncation is deterministic (file order).
5. ``write_results_json`` is a pure function of the report: two full runs
   produce byte-identical JSON.
6. Aggregates are consistent with the per-instance values.
7. The analytical random baselines match the R1a closed forms for the
   synthetic counts (n_files = 12, m = 25, r = 1, g = 1 per instance).
8. ``write_results_md`` as-is tables (aggregates vs baseline, errors,
   per-instance) with no narrative.
"""

from __future__ import annotations

import io
import json
import shutil
import tarfile
from math import comb
from pathlib import Path

import pytest

from patchwork.evalcorpus.basesources import prepare_workspace
from patchwork.evalcorpus.evaluate import run_evaluation, write_results_json, write_results_md

REPO = "org/synthrepo"
COMMIT_HIT = "aaa111"
COMMIT_MISS = "bbb222"
COMMIT_NOWS = "ccc333"

GOLD_FILE = "pkg/mod_3.py"
GOLD_FUNC = "pkg/mod_3.py#quiver_whistle"

# The synthetic base tree: 12 small modules, 25 functions total
# (mod_3 carries three: fn_a_3, fn_b_3, quiver_whistle; every other module
# carries two). No test directories, no classes.
_FILES: dict[str, str] = {}
for _i in range(6):
    for _prefix in ("pkg", "lib"):
        _name = f"{_prefix}/mod_{_i}.py" if _prefix == "pkg" else f"{_prefix}/util_{_i}.py"
        src = f"def fn_a_{_i}():\n    return {_i}\n\n\ndef fn_b_{_i}():\n    return 2 * {_i}\n"
        if _name == GOLD_FILE:
            src += "\n\n"
            src += "def quiver_whistle():\n    return 'whistle'\n"
        _FILES[_name] = src

# mod_0 gets one call edge so the graph is not edge-free.
_FILES["pkg/mod_0.py"] += "\n\ndef entry():\n    return fn_a_0() + fn_b_0()\n"
# (entry() makes the function count 26, not 25 — see M_FUNCTIONS below.)

M_FUNCTIONS = 26
N_FILES = 12

HIT_STATEMENT = "The quiver_whistle function in pkg/mod_3.py misbehaves."
MISS_STATEMENT = "The zqzxwv frobnicator is misbehaving."


def _build_tar(archive: Path, top: str, files: dict[str, str]) -> None:
    """Build a gzipped tar with a single top-level directory (E4a layout)."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tf:
        for rel, content in files.items():
            data = content.encode("utf-8")
            info = tarfile.TarInfo(f"{top}/{rel}")
            info.size = len(data)
            tf.addfile(info, fileobj=io.BytesIO(data))


def _make_fetcher(tarballs: dict[tuple[str, str], Path]):
    """Fake fetcher: copies the pre-built tarball for (repo, commit)."""

    def fetcher(repo_slug: str, commit: str, dest: Path) -> Path:
        key = (repo_slug, commit)
        if key not in tarballs:
            raise FileNotFoundError(f"no tarball for {key}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tarballs[key], dest)
        return dest

    return fetcher


def _ledger_line(
    instance_id: str,
    commit: str,
    statement: str,
    gold_file: str,
    gold_func: str,
) -> dict:
    """One synthetic ledger record: the committed E4b-4c label fields plus the
    Pro instance fields (the real-run ledger enrichment)."""
    return {
        "instance_id": instance_id,
        "repo": REPO,
        "base_commit": commit,
        "held_out": True,
        "problem_statement": statement,
        "patch": "",
        "test_patch": "",
        "fail_to_pass": ["t1"],
        "repo_language": "python",
        "gold_files": [gold_file],
        "added_files": [],
        "fail_to_pass_count": 1,
        "exclusion_reason": None,
        "gold_non_python": [],
        "gold_functions": [gold_func],
        "file_count_at_base": N_FILES,
    }


@pytest.fixture()
def env(tmp_path: Path) -> dict:
    """Synthetic ledger (file order: hit, miss, no-workspace) + E4a workspaces
    for the first two instances only."""
    cache = tmp_path / "cache"
    # Build tarballs for the two instances that have a workspace. The
    # no-workspace instance (COMMIT_NOWS) intentionally has NO tarball, so a
    # cache miss for it cannot be satisfied (it is a "workspace missing" case,
    # not a fetch — the runner in this slice never fetches).
    tarballs: dict[tuple[str, str], Path] = {}
    for commit in (COMMIT_HIT, COMMIT_MISS):
        tar = tmp_path / "tarballs" / f"synth_{commit}.tar.gz"
        _build_tar(tar, f"synthrepo-{commit[:6]}", _FILES)
        tarballs[(REPO, commit)] = tar

    fetcher = _make_fetcher(tarballs)
    prepare_workspace(REPO, COMMIT_HIT, cache, fetcher=fetcher)
    prepare_workspace(REPO, COMMIT_MISS, cache, fetcher=fetcher)
    # COMMIT_NOWS deliberately NOT prepared -> missing workspace.

    ledger = tmp_path / "labels.jsonl"
    lines = [
        _ledger_line("inst-hit", COMMIT_HIT, HIT_STATEMENT, GOLD_FILE, GOLD_FUNC),
        _ledger_line(
            "inst-miss",
            COMMIT_MISS,
            MISS_STATEMENT,
            "pkg/mod_1.py",
            "pkg/mod_1.py#fn_a_1",
        ),
        _ledger_line(
            "inst-no-ws",
            COMMIT_NOWS,
            HIT_STATEMENT,
            GOLD_FILE,
            GOLD_FUNC,
        ),
    ]
    ledger.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")

    return {"ledger": ledger, "cache": cache}


def _by_id(report) -> dict:
    return {r.instance_id: r for r in report.results}


# ---------------------------------------------------------------------------
# 1. Hit case: named symbol -> its file first, file@1 == 1
# ---------------------------------------------------------------------------


def test_hit_named_symbol(env: dict) -> None:
    report = run_evaluation(env["ledger"], env["cache"])
    r = _by_id(report)["inst-hit"]

    assert "pkg/mod_3.py" in r.ranked_files_top10
    assert r.ranked_files_top10[0] == "pkg/mod_3.py"
    assert r.file_at_1 == 1.0
    assert r.file_at_10 == 1.0
    # The gold function is the sole lexical attractor -> rank 1.
    assert r.function_mrr == 1.0
    assert r.function_map == 1.0
    assert r.m_functions == M_FUNCTIONS


# ---------------------------------------------------------------------------
# 2. No-hit case: nonsense statement -> metric 0, gracefully
# ---------------------------------------------------------------------------


def test_no_hit_records_zero_gracefully(env: dict) -> None:
    report = run_evaluation(env["ledger"], env["cache"])
    r = _by_id(report)["inst-miss"]

    assert r.file_at_1 == 0.0
    assert r.file_at_10 == 0.0
    assert r.function_mrr == 0.0
    assert r.function_map == 0.0
    assert r.ranked_files_top10 == ()
    assert r.m_functions == M_FUNCTIONS
    # A zero-seed match is a result, not an error.
    assert all(eid != "inst-miss" for eid, _ in report.errors)


# ---------------------------------------------------------------------------
# 3. Missing workspace -> error entry, batch continues
# ---------------------------------------------------------------------------


def test_missing_workspace_isolated(env: dict) -> None:
    report = run_evaluation(env["ledger"], env["cache"])

    errors = dict(report.errors)
    assert "inst-no-ws" in errors
    assert "workspace" in errors["inst-no-ws"]
    # The other instances are unaffected.
    assert set(_by_id(report)) == {"inst-hit", "inst-miss"}


# ---------------------------------------------------------------------------
# 4. Limit truncation is deterministic (file order)
# ---------------------------------------------------------------------------


def test_limit_truncates_in_file_order(env: dict) -> None:
    r1 = run_evaluation(env["ledger"], env["cache"], limit=1)
    assert [r.instance_id for r in r1.results] == ["inst-hit"]
    assert r1.errors == ()

    r2 = run_evaluation(env["ledger"], env["cache"], limit=2)
    assert [r.instance_id for r in r2.results] == ["inst-hit", "inst-miss"]
    assert r2.errors == ()  # the no-workspace line is third; truncated away

    r3 = run_evaluation(env["ledger"], env["cache"], limit=3)
    assert [r.instance_id for r in r3.results] == ["inst-hit", "inst-miss"]
    assert [e[0] for e in r3.errors] == ["inst-no-ws"]


# ---------------------------------------------------------------------------
# 5. JSON serialization: two runs byte-identical
# ---------------------------------------------------------------------------


def test_write_results_json_stable_across_runs(env: dict, tmp_path: Path) -> None:
    p1 = tmp_path / "results_a.json"
    p2 = tmp_path / "results_b.json"
    write_results_json(run_evaluation(env["ledger"], env["cache"]), p1)
    write_results_json(run_evaluation(env["ledger"], env["cache"]), p2)
    assert p1.read_bytes() == p2.read_bytes()

    payload = json.loads(p1.read_text(encoding="utf-8"))
    assert set(payload) == {"aggregates", "baselines", "errors", "n_instances", "per_instance"}
    assert [p["instance_id"] for p in payload["per_instance"]] == ["inst-hit", "inst-miss"]
    assert [e["instance_id"] for e in payload["errors"]] == ["inst-no-ws"]
    for key in ("file_at_1", "file_at_10", "func_mrr", "func_map"):
        assert set(payload["aggregates"][key]) == {
            "ci_high",
            "ci_low",
            "n",
            "n_boot",
            "point",
            "seed",
        }


# ---------------------------------------------------------------------------
# 6. Aggregates consistent with per-instance values
# ---------------------------------------------------------------------------


def test_aggregates_consistent_with_per_instance(env: dict) -> None:
    report = run_evaluation(env["ledger"], env["cache"])

    f1 = [r.file_at_1 for r in report.results]
    f10 = [r.file_at_10 for r in report.results]
    mrr = [r.function_mrr for r in report.results]
    mapp = [r.function_map for r in report.results]

    assert report.file_at_1.n == len(report.results) == 2
    assert report.file_at_1.point == pytest.approx(sum(f1) / len(f1))
    assert report.file_at_10.point == pytest.approx(sum(f10) / len(f10))
    assert report.func_mrr.point == pytest.approx(sum(mrr) / len(mrr))
    assert report.func_map.point == pytest.approx(sum(mapp) / len(mapp))
    for agg in (report.file_at_1, report.file_at_10, report.func_mrr, report.func_map):
        assert agg.ci_low <= agg.point <= agg.ci_high


# ---------------------------------------------------------------------------
# 7. Analytical baselines match the R1a closed forms
# ---------------------------------------------------------------------------


def test_baselines_match_closed_forms(env: dict) -> None:
    report = run_evaluation(env["ledger"], env["cache"])

    # Both evaluated instances: n=12 files, m=26 functions, r=1 gold function,
    # g=1 gold file.
    h_m = sum(1.0 / i for i in range(1, M_FUNCTIONS + 1))
    exp_file = 1.0 - comb(N_FILES - 10, 1) / comb(N_FILES, 1)
    exp_mrr = h_m / M_FUNCTIONS  # r = 1 special case
    exp_map = h_m / M_FUNCTIONS  # r = 1 special case

    base = report.random_baselines
    assert base["file_at_k"]["k"] == 10
    assert base["file_at_k"]["value"] == pytest.approx(exp_file)
    assert base["func_mrr"]["value"] == pytest.approx(exp_mrr)
    assert base["func_map"]["value"] == pytest.approx(exp_map)


# ---------------------------------------------------------------------------
# 8. write_results_md: as-is tables, no narrative
# ---------------------------------------------------------------------------


def test_write_results_md_tables(env: dict, tmp_path: Path) -> None:
    out = tmp_path / "results.md"
    write_results_md(run_evaluation(env["ledger"], env["cache"]), out)
    text = out.read_text(encoding="utf-8")

    # Aggregates table with the baseline column.
    assert "| Metric | Value | 95% CI | Random baseline |" in text
    assert "file_at_10" in text
    assert "func_mrr" in text
    # Errors table.
    assert "workspace" in text
    assert "inst-no-ws" in text
    # Per-instance table: both evaluated instances, in file order.
    assert "inst-hit" in text
    assert "inst-miss" in text
    # No narrative: every non-table, non-header line is short.
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|"):
            continue
        assert len(stripped) < 40, f"narrative line found: {stripped!r}"
