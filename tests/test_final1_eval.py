"""Unit tests for Final-1 matched evaluation runner helpers and V2 grader parser."""

from __future__ import annotations

from pathlib import Path

import pytest
from benchmarks.final1_eval import (
    HELD_OUT_QUTEBROWSER_SMOKE_5,
    apply_edit_plan_with_m3,
    extract_edit_plan,
    extract_pr_description,
    parse_test_list,
    parse_v2_grader_output,
)

from patchwork.m1_graph import build_graph


def test_extract_pr_description_and_parse_test_list() -> None:
    md = (
        "A code repository is available in `/app`.\n\n"
        "<pr_description>\n# Bug Title\nDetails here.\n</pr_description>\n\n"
        "Constraints: work independently."
    )
    assert extract_pr_description(md) == "# Bug Title\nDetails here."
    assert extract_pr_description("Plain body") == "Plain body"

    assert parse_test_list('["a::b", "c::d"]') == ("a::b", "c::d")
    assert parse_test_list("['x::y', 'z::w']") == ("x::y", "z::w")
    assert parse_test_list("") == ()
    assert len(HELD_OUT_QUTEBROWSER_SMOKE_5) == 5


def test_extract_edit_plan_strips_think_and_fences() -> None:
    raw = (
        "<think>Let me analyze the bug carefully.</think>\n"
        "Here is the plan:\n"
        "```json\n"
        '{"edits": [{"node_id": "app.py#add", "op": "replace_body", "source": "return a - b"}]}\n'
        "```\n"
    )
    edits = extract_edit_plan(raw)
    assert len(edits) == 1
    assert edits[0]["node_id"] == "app.py#add"
    assert edits[0]["op"] == "replace_body"

    with pytest.raises(ValueError):
        extract_edit_plan("no json here")


def test_apply_edit_plan_with_m3_chains_and_compile_gates(tmp_path: Path) -> None:
    mod = tmp_path / "calc.py"
    mod.write_text(
        "def first(x: int) -> int:\n"
        "    return x + 1\n"
        "\n"
        "def second(x: int) -> int:\n"
        "    return x + 2\n",
        encoding="utf-8",
    )
    graph = build_graph(tmp_path)

    edits = [
        {
            "node_id": "calc.py#first",
            "op": "replace_body",
            "source": "y = x * 2\nreturn y + 1",
        },
        {
            "node_id": "calc.py#second",
            "op": "replace_body",
            "source": "return x + 20",
        },
        {
            "node_id": "calc.py#second",
            "op": "replace_body",
            "source": "def broken(:",
        },
        {
            "node_id": "calc.py#missing_fn",
            "op": "replace_body",
            "source": "return 0",
        },
    ]
    outcomes, touched = apply_edit_plan_with_m3(tmp_path, graph, edits)
    assert [o["status"] for o in outcomes] == [
        "applied",
        "applied",
        "transform_error",
        "unknown_node_id",
    ]
    assert touched == ["calc.py", "calc.py"]
    updated = mod.read_text(encoding="utf-8")
    assert "return y + 1" in updated
    assert "return x + 20" in updated

    # Verify compile_gate rejection preserves file bytes (V=0 single-shot).
    bad_sig = [
        {
            "node_id": "calc.py#first",
            "op": "update_signature",
            "position": "name",
            "source": "return",
        }
    ]
    outcomes2, _ = apply_edit_plan_with_m3(tmp_path, build_graph(tmp_path), bad_sig)
    assert outcomes2[0]["status"] == "gate_rejected"
    assert outcomes2[0]["gate_verdict"]["rejected"] is True
    assert mod.read_text(encoding="utf-8") == updated


def test_parse_v2_grader_output_maps_to_sandbox_outcome() -> None:
    f2p = ("tests/unit/test_a.py::test_fix",)
    p2p = ("tests/unit/test_a.py::test_keep",)

    passed_stdout = (
        "PATCHWORK_V2_VERIFIER_RC=0\n"
        "PATCHWORK_V2_OUTPUT_JSON_START\n"
        '{"tests": [{"name": "tests/unit/test_a.py::test_fix", "status": "PASSED"}, '
        '{"name": "tests/unit/test_a.py::test_keep", "status": "PASSED"}]}\n'
        "PATCHWORK_V2_OUTPUT_JSON_END\n"
    )
    res_ok = parse_v2_grader_output(
        0,
        passed_stdout,
        "",
        duration_s=3.5,
        fail_to_pass=f2p,
        pass_to_pass=p2p,
        image="ghcr.io/scaleapi/swe-bench_pro-v2:demo",
        patch_empty=False,
    )
    assert res_ok.resolved is True
    assert res_ok.sandbox_outcome.status == "passed"
    assert res_ok.fail_to_pass_passed == 1
    assert res_ok.pass_to_pass_passed == 1

    failed_stdout = (
        "PATCHWORK_V2_VERIFIER_RC=1\n"
        "PATCHWORK_V2_OUTPUT_JSON_START\n"
        '{"tests": [{"name": "tests/unit/test_a.py::test_fix", "status": "FAILED"}, '
        '{"name": "tests/unit/test_a.py::test_keep", "status": "PASSED"}]}\n'
        "PATCHWORK_V2_OUTPUT_JSON_END\n"
    )
    res_fail = parse_v2_grader_output(
        1,
        failed_stdout,
        "",
        duration_s=2.0,
        fail_to_pass=f2p,
        pass_to_pass=p2p,
        image="ghcr.io/scaleapi/swe-bench_pro-v2:demo",
        patch_empty=False,
    )
    assert res_fail.resolved is False
    assert res_fail.sandbox_outcome.status == "failed"
    assert res_fail.fail_to_pass_passed == 0
    assert res_fail.pass_to_pass_passed == 1

    res_timeout = parse_v2_grader_output(
        None,
        "",
        "",
        duration_s=240.0,
        fail_to_pass=f2p,
        pass_to_pass=p2p,
        image="ghcr.io/scaleapi/swe-bench_pro-v2:demo",
        patch_empty=True,
        timed_out=True,
        timeout_s=240.0,
    )
    assert res_timeout.resolved is False
    assert res_timeout.sandbox_outcome.status == "timeout"

    res_apply_err = parse_v2_grader_output(
        125,
        "",
        "error: patch failed",
        duration_s=0.4,
        fail_to_pass=f2p,
        pass_to_pass=p2p,
        image="ghcr.io/scaleapi/swe-bench_pro-v2:demo",
        patch_empty=False,
    )
    assert res_apply_err.resolved is False
    assert res_apply_err.sandbox_outcome.status == "crash"


def test_workspace_diff_and_boolean_index_rejected(tmp_path: Path) -> None:
    from benchmarks.final1_eval import _compute_workspace_diff

    orig = tmp_path / "orig"
    mod = tmp_path / "mod"
    orig.mkdir()
    mod.mkdir()
    (orig / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (mod / "a.py").write_text("def f():\n    return 2\n", encoding="utf-8")

    diff = _compute_workspace_diff(orig, mod, ["a.py"])
    assert "diff --git a/a.py b/a.py" in diff
    assert "-    return 1" in diff
    assert "+    return 2" in diff
    assert _compute_workspace_diff(orig, orig, ["a.py"]) == ""

    g = build_graph(orig)
    outcomes, touched = apply_edit_plan_with_m3(
        orig,
        g,
        [{"node_id": "a.py#f", "op": "remove_statement", "index": True}],
    )
    assert touched == []
    assert outcomes[0]["status"] == "transform_error"
    assert "index must be an int" in str(outcomes[0]["error"])


def test_build_container_m3_command_quotes_source_from_file(tmp_path: Path) -> None:
    from benchmarks.final1_eval import build_container_m3_command

    cmd = build_container_m3_command(
        {
            "node_id": "pkg/mod.py#Cls.fn",
            "op": "replace_body",
            "source": "return self._vmap\n",
        },
        io_dir=tmp_path,
    )
    assert '"$(cat /issue_ro/source.txt)"' in cmd
    assert "__PW_SOURCE_FILE_REF__" not in cmd
    assert (tmp_path / "source.txt").read_text(encoding="utf-8") == "return self._vmap\n"
