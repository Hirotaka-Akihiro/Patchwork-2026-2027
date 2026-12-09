"""Tests for the live demonstration server (web/server.py).

Each test calls the endpoint functions directly. The expected values come from the
sample repository's source and from the M1-M3 contracts, not from earlier output.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from web import server

from patchwork.m3_editing.sandbox.outcome import SandboxOutcome

FIX = (
    "def apply_discount(amount, code):\n"
    '    """Return the amount to pay after applying a discount code."""\n'
    "    rate = discount_rate(code)\n"
    "    return amount * (1 - rate)"
)


@pytest.fixture(autouse=True)
def fresh_shop() -> Any:
    server._STATE.clear()
    yield server.api_build({"repository": "shop"})
    ws = server._STATE.get("current")
    if ws is not None:
        import shutil

        shutil.rmtree(ws.root.parent, ignore_errors=True)
    server._STATE.clear()


def test_build_reads_every_sample_file(fresh_shop: dict[str, Any]) -> None:
    assert fresh_shop["files_read"] == 6
    assert not fresh_shop["files_skipped"]
    assert "shop/pricing.py" in fresh_shop["files"]
    assert fresh_shop["node_counts"]["class"] == 1  # Cart is the only class


def test_rank_requires_a_built_graph_and_an_issue() -> None:
    with pytest.raises(server.DemoError):
        server.api_rank({"issue": "   "})
    server._STATE.clear()
    with pytest.raises(server.DemoError):
        server.api_rank({"issue": "discount"})


def test_rank_finds_the_function_with_the_bug() -> None:
    out = server.api_rank({"issue": server.SAMPLES["shop"]["issue"], "top_k": 10})
    ids = [r["id"] for r in out["results"]]
    assert "shop/pricing.py#apply_discount" in ids
    assert all(not i.startswith("tests/") for i in ids)  # test code is excluded from ranking


def test_broken_edit_is_rejected_and_file_unchanged() -> None:
    out = server.api_edit(
        {
            "path": "shop/pricing.py",
            "operation": "replace",
            "selector": "apply_discount",
            "code": "def apply_discount(amount, code):\n    return amount * (1 - rate",
        }
    )
    assert not out["applied"]
    assert out["error_kind"] == "invalid_syntax"
    assert out["file_unchanged"] is True


def test_code_used_as_selector_is_rejected() -> None:
    out = server.api_edit(
        {"path": "shop/pricing.py", "operation": "replace", "selector": "return amount * rate"}
    )
    assert out["error_kind"] == "selector_not_found"
    assert "apply_discount" in out["output"]  # the available names are listed


def test_correct_fix_is_applied_and_reset_restores_the_bug() -> None:
    out = server.api_edit(
        {
            "path": "shop/pricing.py",
            "operation": "replace",
            "selector": "apply_discount",
            "code": FIX,
        }
    )
    assert out["applied"] is True
    assert "+    return amount * (1 - rate)" in out["diff"]
    server.api_reset({})
    ws = server._workspace()
    assert "return amount * rate" in (ws.root / "shop" / "pricing.py").read_text(encoding="utf-8")


def test_units_lists_functions_methods_and_classes_with_their_lines() -> None:
    units = {u["name"]: u for u in server.api_units({"path": "shop/cart.py"})["units"]}
    # From web/samples/shop/shop/cart.py: class Cart spans lines 6-22, total() is 20-22.
    assert units["Cart"]["kind"] == "class"
    assert (units["Cart"]["start"], units["Cart"]["end"]) == (6, 22)
    assert units["Cart.total"]["kind"] == "method"
    assert (units["Cart.total"]["start"], units["Cart.total"]["end"]) == (20, 22)
    assert units["Cart.total"]["source"].startswith("    def total(self, code")


def test_units_leave_out_names_defined_more_than_once() -> None:
    server.api_build({"repository": "requests"})
    names = [u["name"] for u in server.api_units({"path": "src/requests/models.py"})["units"]]
    # _encode_params is defined five times in models.py (typing overloads).
    assert "RequestEncodingMixin._encode_params" not in names
    assert "RequestEncodingMixin" in names


def test_units_reject_paths_outside_the_repository() -> None:
    with pytest.raises(server.DemoError):
        server.api_units({"path": "../../pyproject.toml"})


@pytest.mark.parametrize(
    ("unit", "path"), [("apply_discount", "shop/pricing.py"), ("Cart.total", "shop/cart.py")]
)
def test_example_broken_edit_is_rejected_for_any_function(unit: str, path: str) -> None:
    out = server.api_edit_example({"path": path, "unit": unit, "kind": "broken"})
    assert out["error_kind"] == "invalid_syntax"
    assert out["file_unchanged"] is True
    assert out["sent"]["selector"] == unit


def test_example_wrong_name_sends_a_line_of_code_and_is_rejected() -> None:
    out = server.api_edit_example(
        {"path": "shop/pricing.py", "unit": "apply_discount", "kind": "wrong_name"}
    )
    assert out["sent"]["selector"] == "return amount * rate"
    assert out["error_kind"] == "selector_not_found"
    assert out["file_unchanged"] is True


def test_example_fix_is_applied_only_where_the_bug_is() -> None:
    out = server.api_edit_example(
        {"path": "shop/pricing.py", "unit": "apply_discount", "kind": "fix"}
    )
    assert out["applied"] is True
    assert "+    return amount * (1 - rate)" in out["diff"]
    with pytest.raises(server.DemoError):
        server.api_edit_example({"path": "shop/cart.py", "unit": "Cart.total", "kind": "fix"})


def test_example_rejects_unknown_kinds_and_units() -> None:
    with pytest.raises(server.DemoError):
        server.api_edit_example({"path": "shop/pricing.py", "unit": "apply_discount", "kind": "x"})
    with pytest.raises(server.DemoError):
        server.api_edit_example({"path": "shop/pricing.py", "unit": "nope", "kind": "broken"})


def test_break_syntax_falls_back_to_the_colon_when_there_is_no_bracket() -> None:
    assert server._break_syntax("class A:\n    x = 1") == "class A\n    x = 1"
    assert server._break_syntax("def f(a):\n    return (a)") == "def f(a):\n    return (a"


def test_edit_outside_the_repository_is_rejected() -> None:
    out = server.api_edit({"path": "../escape.py", "operation": "replace", "selector": "x"})
    assert out["error_kind"] == "invalid_path"


def test_tests_report_unavailable_without_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        server,
        "run_sandbox",
        lambda *a, **k: SandboxOutcome(status="unavailable", failure_summary="docker not running"),
    )
    out = server.api_test({})
    assert out["status"] == "unavailable"


def test_recorded_run_rejects_unknown_task_names() -> None:
    with pytest.raises(server.DemoError):
        server.api_run({"seed": "42", "task": "../../etc", "configuration": "A1_react"})
    with pytest.raises(server.DemoError):
        server.api_run({"seed": "7", "task": "agronholm__anyio-1134", "configuration": "A1_react"})


def test_recorded_run_matches_its_saved_grade() -> None:
    run = server.api_run(
        {"seed": "43", "task": "celestoai__smolvm-172", "configuration": "A4_full"}
    )
    assert run["resolved"] is True
    assert run["target_tests"] == [8, 8]
    assert run["steps_taken"] == len(run["steps"]) == 50


_ANNOTATED_RUNS = [
    ("42", "microsoft__qcodes-8039", "A4_full", "trajs_lit4arm_n28"),
    ("43", "celestoai__smolvm-172", "A4_full", "trajs_lit4arm_n28_seed43"),
    ("43", "nesquena__hermes-webui-2056", "A3_edit", "trajs_lit4arm_n28_seed43"),
]


def test_api_runs_includes_qcodes_example_and_existing_examples() -> None:
    out = server.api_runs({})
    examples = {(e["seed"], e["task"], e["configuration"]): e for e in out["examples"]}
    expected_keys = {
        ("42", "microsoft__qcodes-8039", "A4_full"),
        ("43", "celestoai__smolvm-172", "A4_full"),
        ("43", "nesquena__hermes-webui-2056", "A3_edit"),
        ("43", "agronholm__anyio-1134", "A2_context"),
        ("44", "pennylaneai__pennylane-9298", "A1_react"),
    }
    assert expected_keys.issubset(examples.keys())
    qcodes = examples[("42", "microsoft__qcodes-8039", "A4_full")]
    assert qcodes["label"] == "Full System"
    assert "18" in qcodes["note"]
    assert len(out["tasks"]) == 28
    assert out["seeds"] == ["42", "43", "44"]


@pytest.mark.parametrize(("seed", "task", "arm", "seed_dir"), _ANNOTATED_RUNS)
def test_api_run_annotated_runs_match_annotations_and_eval_json(
    seed: str, task: str, arm: str, seed_dir: str
) -> None:
    root = Path(__file__).resolve().parents[1]
    annotations = json.loads((root / "web" / "trace_annotations.json").read_text(encoding="utf-8"))
    ev = json.loads(
        (root / "benchmarks" / "results" / seed_dir / task / f"{arm}.eval.json").read_text(
            encoding="utf-8"
        )
    )
    run = server.api_run({"seed": seed, "task": task, "configuration": arm})
    assert run["annotation"] == annotations["runs"][f"{seed}/{task}/{arm}"]
    assert run["tool_calls_by_name"] == ev["tool_calls_by_name"]
    assert run["tokens"] == ev["total_tokens"]
    assert [s["step"] for s in run["steps"]] == list(range(1, len(run["steps"]) + 1))


def test_api_run_unannotated_returns_none_and_preserves_contract() -> None:
    run = server.api_run(
        {"seed": "43", "task": "agronholm__anyio-1134", "configuration": "A2_context"}
    )
    expected_keys = {
        "seed",
        "task",
        "configuration",
        "issue",
        "resolved",
        "target_tests",
        "existing_tests",
        "exit_status",
        "steps_taken",
        "tokens",
        "minutes",
        "patch",
        "tool_calls_by_name",
        "annotation",
        "steps",
    }
    assert expected_keys.issubset(run.keys())
    assert run["annotation"] is None
    assert run["seed"] == "43"
    assert run["task"] == "agronholm__anyio-1134"
    assert run["configuration"] == "Graph Tools"
    assert run["resolved"] is True
    assert [s["step"] for s in run["steps"]] == list(range(1, len(run["steps"]) + 1))
