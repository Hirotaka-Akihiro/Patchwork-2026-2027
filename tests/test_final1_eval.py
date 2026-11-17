"""Unit tests for Final-1 matched 2x2 factorial evaluation harness and V2 grader."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from benchmarks.final1_eval import (
    ARM_FACTORS,
    FACTORIAL_ARMS,
    HELD_OUT_QUTEBROWSER_EVAL_10,
    HELD_OUT_QUTEBROWSER_EXTRA_5,
    HELD_OUT_QUTEBROWSER_SMOKE_5,
    V2GradeResult,
    V2TaskBundle,
    _build_agent_cmd,
    _evaluate_one_instance,
    _resolve_arms_arg,
    _resolve_instance_arg,
    apply_edit_plan_with_m3,
    build_r1_structural_context_block,
    compose_instruction_for_arm,
    compute_factorial_effects,
    extract_edit_plan,
    extract_pr_description,
    grade_patch_v2,
    parse_test_list,
    parse_v2_grader_output,
    run_agent_arm,
    run_react_arm,
    summarize_by_arm,
)
from benchmarks.vllm_monitor import AdaptiveConcurrencyLimiter

from patchwork.m1_graph import build_graph
from patchwork.m2_retrieval.context import estimate_tokens
from patchwork.m3_editing import SandboxOutcome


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


def test_grade_patch_v2_short_circuits_empty_patch_without_docker() -> None:
    ws = Path("/nonexistent-workspace")
    bundle = V2TaskBundle(
        instance_id="inst-2",
        base_commit="deadbeef",
        image="ghcr.io/scaleapi/swe-bench_pro-v2:inst-2",
        instruction_md="base",
        pr_description="desc",
        workspace_dir=ws,
        tests_dir=Path("/nonexistent-tests"),
        fail_to_pass=("t::a", "t::b"),
        pass_to_pass=("t::c",),
        selected_test_files=(),
    )

    for empty_patch in ("", "   \n\t  \n"):
        with (
            patch("benchmarks.final1_eval.is_docker_available") as fake_docker,
            patch("benchmarks.final1_eval.subprocess.run") as fake_subprocess,
        ):
            fake_docker.assert_not_called()
            fake_subprocess.assert_not_called()
            result = grade_patch_v2(bundle, empty_patch, timeout_s=240.0)

            assert result.resolved is False
            assert result.patch_empty is True
            assert result.image == bundle.image
            assert result.fail_to_pass_passed == 0
            assert result.fail_to_pass_total == 2
            assert result.pass_to_pass_passed == 0
            assert result.pass_to_pass_total == 1
            assert result.sandbox_outcome.status == "failed"
            assert result.sandbox_outcome.duration_s == 0.0
            assert "empty_patch" in result.sandbox_outcome.failure_summary
            # Still no Docker or subprocess calls after the return path.
            fake_docker.assert_not_called()
            fake_subprocess.assert_not_called()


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


def test_r1_context_block_respects_3500_token_cap_and_includes_imports_and_siblings(
    tmp_path: Path,
) -> None:
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "patterns.py").write_text(
        "from typing import Optional\n\n"
        "class UrlPattern:\n"
        "    def __init__(self, raw: str) -> None:\n"
        "        self.raw = raw\n\n"
        "    def matches(self, url: str) -> bool:\n"
        "        return self.raw in url\n",
        encoding="utf-8",
    )
    (pkg / "values.py").write_text(
        "import collections\n"
        "from pkg.patterns import UrlPattern\n\n"
        "class Values:\n"
        "    def __init__(self) -> None:\n"
        "        self._items = []\n"
        "        self._hidden = {}\n\n"
        "    def __repr__(self) -> str:\n"
        "        return f'<Values items={self._items!r}>'\n\n"
        "    def clear(self) -> None:\n"
        "        self._items.clear()\n"
        "        self._hidden.clear()\n\n"
        "    def add(self, value: object, pattern: UrlPattern) -> None:\n"
        "        self._items.append((value, pattern))\n\n"
        "    def get_for_pattern(self, pattern: UrlPattern) -> object:\n"
        "        for value, pat in self._items:\n"
        "            if pat == pattern:\n"
        "                return value\n"
        "        return None\n",
        encoding="utf-8",
    )

    graph = build_graph(tmp_path)
    issue = (
        "Values.get_for_pattern and Values.__repr__ are inconsistent when UrlPattern "
        "entries are added via Values.add."
    )
    block, meta = build_r1_structural_context_block(
        tmp_path,
        graph,
        issue,
        max_tokens=3500,
        max_nodes=15,
    )

    assert '<m1_m2_structural_context token_budget="3500" max_nodes="15">' in block
    assert "</m1_m2_structural_context>" in block
    assert estimate_tokens(block) <= 3500
    assert meta["total_r1_tokens_est"] == estimate_tokens(block)
    assert meta["total_r1_tokens_est"] <= 3500
    assert meta["ranked_node_ids"]
    assert "pkg/values.py" in meta["ranked_files"]
    assert "import collections" in block
    assert "from pkg.patterns import UrlPattern" in block
    # Sibling methods not directly ranked/targeted still appear with line spans.
    assert "__init__[" in block
    assert "clear[" in block
    # Zero leakage of answers, test patches, or arm flags.
    for forbidden in ("gold_patch", "test_patch", "--enable-m3", "SOLUTION"):
        assert forbidden not in block

    # Tight top-k limit: clear() is omitted from code bodies yet remains visible in index.
    tight_block, tight_meta = build_r1_structural_context_block(
        tmp_path,
        graph,
        "Values.get_for_pattern fails on UrlPattern",
        max_tokens=500,
        max_nodes=2,
    )
    assert estimate_tokens(tight_block) <= 500
    assert tight_meta["total_r1_tokens_est"] <= 500
    assert "pkg/values.py#Values.clear" not in tight_meta["context_node_ids"]
    assert "clear[" in tight_block
    assert "__init__[" in tight_block

    # Extreme tiny budget clamp invariant.
    tiny_block, tiny_meta = build_r1_structural_context_block(
        tmp_path, graph, issue, max_tokens=80, max_nodes=5
    )
    assert estimate_tokens(tiny_block) <= 80
    assert tiny_meta["total_r1_tokens_est"] <= 80


def test_factorial_arm_config_and_prompt_parity(tmp_path: Path) -> None:
    assert FACTORIAL_ARMS == ("A1_react", "A5_context", "A3_edit", "A7_patchwork")
    assert ARM_FACTORS == {
        "A1_react": {"R": 0, "E": 0, "V": 0},
        "A5_context": {"R": 1, "E": 0, "V": 0},
        "A3_edit": {"R": 0, "E": 1, "V": 0},
        "A7_patchwork": {"R": 1, "E": 1, "V": 0},
    }
    assert len(HELD_OUT_QUTEBROWSER_EXTRA_5) == 5
    assert len(HELD_OUT_QUTEBROWSER_EVAL_10) == 10
    assert len(set(HELD_OUT_QUTEBROWSER_EVAL_10)) == 10

    assert _resolve_instance_arg("smoke1") == [HELD_OUT_QUTEBROWSER_SMOKE_5[0]]
    assert _resolve_instance_arg("smoke5") == list(HELD_OUT_QUTEBROWSER_SMOKE_5)
    assert _resolve_instance_arg("extra5") == list(HELD_OUT_QUTEBROWSER_EXTRA_5)
    assert _resolve_instance_arg("eval10") == list(HELD_OUT_QUTEBROWSER_EVAL_10)
    assert _resolve_instance_arg("a, b") == ["a", "b"]

    assert _resolve_arms_arg("all") == FACTORIAL_ARMS
    assert _resolve_arms_arg("both") == ("A1_react", "A7_patchwork")
    assert _resolve_arms_arg("A5_context") == ("A5_context",)
    assert _resolve_arms_arg("A3_edit, A7_patchwork, A3_edit") == ("A3_edit", "A7_patchwork")
    with pytest.raises(ValueError):
        _resolve_arms_arg("A_unknown")

    base_md = "Fix the bug in /app.\n\n<pr_description>\nBroken.\n</pr_description>"
    r1_block = "<m1_m2_structural_context>\nhint\n</m1_m2_structural_context>"
    assert compose_instruction_for_arm(base_md, r1_context_block=None) == base_md
    assert (
        compose_instruction_for_arm(base_md, r1_context_block=r1_block)
        == f"{base_md}\n\n{r1_block}\n"
    )

    cmd_e0 = _build_agent_cmd(
        mswea_python=Path("/tmp/python"),
        bridge=Path("/tmp/mswea_bridge.py"),
        image="img:1",
        instruction_file=Path("/tmp/inst.md"),
        out_json=Path("/tmp/out.json"),
        vllm_base_url="http://127.0.0.1:18020/v1",
        model_name="qwen3.8-27b",
        step_limit=30,
        command_timeout_s=60,
        reasoning_effort="medium",
        enable_m3=False,
    )
    cmd_e1 = _build_agent_cmd(
        mswea_python=Path("/tmp/python"),
        bridge=Path("/tmp/mswea_bridge.py"),
        image="img:1",
        instruction_file=Path("/tmp/inst.md"),
        out_json=Path("/tmp/out.json"),
        vllm_base_url="http://127.0.0.1:18020/v1",
        model_name="qwen3.8-27b",
        step_limit=30,
        command_timeout_s=60,
        reasoning_effort="medium",
        enable_m3=True,
    )
    for flag in (
        "--image",
        "--instruction-file",
        "--out",
        "--vllm-base-url",
        "--model",
        "--step-limit",
        "--command-timeout",
        "--reasoning-effort",
    ):
        assert flag in cmd_e0
        assert flag in cmd_e1
    assert "--enable-m3" not in cmd_e0
    assert cmd_e1[-1] == "--enable-m3"

    # End-to-end parity check for _evaluate_one_instance & run_react_arm without Docker/vLLM.
    ws = tmp_path / "repo"
    ws.mkdir()
    (ws / "app.py").write_text("def target_fn():\n    return 1\n", encoding="utf-8")
    fake_python = tmp_path / "fake_py"
    fake_python.write_text("#!/bin/sh\n", encoding="utf-8")
    bundle = V2TaskBundle(
        instance_id="inst-1",
        base_commit="deadbeef",
        image="ghcr.io/scaleapi/swe-bench_pro-v2:inst-1",
        instruction_md=base_md,
        pr_description="target_fn returns wrong value",
        workspace_dir=ws,
        tests_dir=tmp_path,
        fail_to_pass=("t::a",),
        pass_to_pass=(),
        selected_test_files=(),
    )

    observed_cmds: list[list[str]] = []
    observed_prompts: list[str] = []

    def fake_subprocess_run(cmd: list[str], **_kwargs: object) -> SimpleNamespace:
        observed_cmds.append(list(cmd))
        inst_path = Path(cmd[cmd.index("--instruction-file") + 1])
        out_path = Path(cmd[cmd.index("--out") + 1])
        observed_prompts.append(inst_path.read_text(encoding="utf-8"))
        has_m3 = "--enable-m3" in cmd
        payload = {
            "turns": 4 if has_m3 else 6,
            "exit_status": "Submitted",
            "prompt_tokens": 1000,
            "completion_tokens": 200,
            "reasoning_tokens": 50,
            "total_tokens": 1200,
            "agent_wall_s": 2.5,
            "patch_diff": "diff --git a/app.py b/app.py\n",
            "m3_bridge_telemetry": {"applied": 1} if has_m3 else None,
        }
        out_path.write_text(json.dumps(payload), encoding="utf-8")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    fake_grade = V2GradeResult(
        resolved=True,
        sandbox_outcome=SandboxOutcome(status="passed", pass_count=1, fail_count=0),
        fail_to_pass_passed=1,
        fail_to_pass_total=1,
        pass_to_pass_passed=0,
        pass_to_pass_total=0,
        image=bundle.image,
        patch_empty=False,
    )

    with (
        patch("benchmarks.final1_eval.subprocess.run", side_effect=fake_subprocess_run),
        patch("benchmarks.final1_eval.grade_patch_v2", return_value=fake_grade),
        patch(
            "benchmarks.final1_eval.build_r1_structural_context_block",
            wraps=build_r1_structural_context_block,
        ) as spy_r1,
    ):
        res = _evaluate_one_instance(
            bundle,
            arms=FACTORIAL_ARMS,
            vllm_base_url="http://127.0.0.1:18020/v1",
            model_name="qwen3.8-27b",
            mswea_python=fake_python,
            react_step_limit=10,
            command_timeout_s=30,
            reasoning_effort="medium",
            grader_timeout_s=60.0,
            limiter=AdaptiveConcurrencyLimiter(initial_limit=2),
        )
        # R=1 context block is computed ONCE per instance and shared across A5 & A7.
        assert spy_r1.call_count == 1

        react_only = run_react_arm(
            bundle,
            mswea_python=fake_python,
            limiter=AdaptiveConcurrencyLimiter(initial_limit=1),
        )
        assert react_only["arm"] == "A1_react"
        assert react_only["regime"] == {"R": 0, "E": 0, "V": 0}

        # Direct R=1 invocation without precomputed context builds it on demand.
        a5_direct = run_agent_arm(
            bundle,
            arm_name="A5_context",
            mswea_python=fake_python,
            limiter=AdaptiveConcurrencyLimiter(initial_limit=1),
        )
        assert a5_direct["arm"] == "A5_context"
        assert a5_direct["r1_context_meta"] is not None
        assert spy_r1.call_count == 2

    with pytest.raises(Exception, match="unknown factorial arm"):
        run_agent_arm(bundle, arm_name="A_bogus", mswea_python=fake_python)

    assert len(observed_cmds) == 6
    for idx, arm_name in enumerate(FACTORIAL_ARMS):
        arm_rec = res["arms"][arm_name]
        assert arm_rec["arm"] == arm_name
        assert arm_rec["regime"] == ARM_FACTORS[arm_name]
        assert arm_rec["reasoning_tokens"] == 50
        is_r1 = ARM_FACTORS[arm_name]["R"] == 1
        is_e1 = ARM_FACTORS[arm_name]["E"] == 1
        assert ("--enable-m3" in observed_cmds[idx]) is is_e1
        assert ("<m1_m2_structural_context" in observed_prompts[idx]) is is_r1
        if is_r1:
            assert arm_rec["r1_context_meta"] is not None
            assert arm_rec["m1_wall_s"] >= 0.0
        else:
            assert arm_rec["r1_context_meta"] is None
            assert arm_rec["m1_wall_s"] == 0.0
            assert arm_rec["m2_wall_s"] == 0.0
        if is_e1:
            assert arm_rec["m3_bridge_telemetry"] == {"applied": 1}
        else:
            assert arm_rec["m3_bridge_telemetry"] is None


def test_factorial_summary_effects_math() -> None:
    def _row(
        resolved: bool, prompt: int, comp: int, wall_s: float, turns: int
    ) -> dict[str, object]:
        return {
            "prompt_tokens": prompt,
            "completion_tokens": comp,
            "total_tokens": prompt + comp,
            "wall_s": wall_s,
            "turns": turns,
            "grade": {"resolved": resolved},
        }

    # 4 instances per arm with non-zero R x E interaction:
    # A1_react (0,0): 0/4 = 0.00, mean_tokens = 10000, mean_turns = 20, mean_wall = 100
    # A5_context (1,0): 1/4 = 0.25, mean_tokens = 7000, mean_turns = 14, mean_wall = 70
    # A3_edit (0,1): 1/4 = 0.25, mean_tokens = 8000, mean_turns = 16, mean_wall = 80
    # A7_patchwork (1,1): 4/4 = 1.00, mean_tokens = 4000, mean_turns = 8, mean_wall = 40
    results = [
        {
            "arms": {
                "A1_react": _row(False, 8000, 2000, 100.0, 20),
                "A5_context": _row(True, 6000, 1000, 70.0, 14),
                "A3_edit": _row(True, 6500, 1500, 80.0, 16),
                "A7_patchwork": _row(True, 3500, 500, 40.0, 8),
            }
        },
        {
            "arms": {
                "A1_react": _row(False, 8000, 2000, 100.0, 20),
                "A5_context": _row(False, 6000, 1000, 70.0, 14),
                "A3_edit": _row(False, 6500, 1500, 80.0, 16),
                "A7_patchwork": _row(True, 3500, 500, 40.0, 8),
            }
        },
        {
            "arms": {
                "A1_react": _row(False, 8000, 2000, 100.0, 20),
                "A5_context": _row(False, 6000, 1000, 70.0, 14),
                "A3_edit": _row(False, 6500, 1500, 80.0, 16),
                "A7_patchwork": _row(True, 3500, 500, 40.0, 8),
            }
        },
        {
            "arms": {
                "A1_react": _row(False, 8000, 2000, 100.0, 20),
                "A5_context": _row(False, 6000, 1000, 70.0, 14),
                "A3_edit": _row(False, 6500, 1500, 80.0, 16),
                "A7_patchwork": _row(True, 3500, 500, 40.0, 8),
            }
        },
    ]

    summary = summarize_by_arm(results, FACTORIAL_ARMS)
    assert summary["A1_react"]["resolved_count"] == 0
    assert summary["A1_react"]["resolve_rate"] == 0.0
    assert summary["A1_react"]["mean_tokens"] == 10000.0
    assert summary["A5_context"]["resolve_rate"] == 0.25
    assert summary["A3_edit"]["resolve_rate"] == 0.25
    assert summary["A7_patchwork"]["resolve_rate"] == 1.0
    assert summary["A7_patchwork"]["total_tokens"] == 16000
    assert summary["A7_patchwork"]["mean_tokens"] == 4000.0

    effects = compute_factorial_effects(summary)
    assert effects["complete_2x2"] is True
    assert effects["arms_present"] == list(FACTORIAL_ARMS)

    rr = effects["metrics"]["resolve_rate"]
    assert rr["simple_R_at_E0"] == pytest.approx(0.25)
    assert rr["simple_R_at_E1"] == pytest.approx(0.75)
    assert rr["delta_R"] == pytest.approx(0.5)
    assert rr["delta_E"] == pytest.approx(0.5)
    assert rr["did_RE"] == pytest.approx(0.5)
    assert rr["delta_RE"] == pytest.approx(0.25)

    mt = effects["metrics"]["mean_tokens"]
    assert mt["simple_R_at_E0"] == pytest.approx(-3000.0)
    assert mt["simple_R_at_E1"] == pytest.approx(-4000.0)
    assert mt["delta_R"] == pytest.approx(-3500.0)
    assert mt["delta_E"] == pytest.approx(-2500.0)
    assert mt["did_RE"] == pytest.approx(-1000.0)
    assert mt["delta_RE"] == pytest.approx(-500.0)

    tt = effects["metrics"]["total_tokens"]
    assert tt["delta_R"] == pytest.approx(-14000.0)
    assert tt["delta_E"] == pytest.approx(-10000.0)
    assert tt["delta_RE"] == pytest.approx(-2000.0)

    turns = effects["metrics"]["mean_turns"]
    assert turns["delta_R"] == pytest.approx(-7.0)
    assert turns["delta_E"] == pytest.approx(-5.0)
    assert turns["delta_RE"] == pytest.approx(-1.0)

    # Partial subset: only A1_react + A5_context -> delta_R is identifiable, delta_E/delta_RE None.
    partial_summary = summarize_by_arm(results, ("A1_react", "A5_context"))
    partial_effects = compute_factorial_effects(partial_summary)
    assert partial_effects["complete_2x2"] is False
    assert partial_effects["metrics"]["resolve_rate"]["delta_R"] == pytest.approx(0.25)
    assert partial_effects["metrics"]["resolve_rate"]["delta_E"] is None
    assert partial_effects["metrics"]["resolve_rate"]["delta_RE"] is None

    # Joint-only subset ("both": A1_react + A7_patchwork): no pure main effect or interaction.
    both_summary = summarize_by_arm(results, ("A1_react", "A7_patchwork"))
    both_effects = compute_factorial_effects(both_summary)
    assert both_effects["complete_2x2"] is False
    assert both_effects["metrics"]["resolve_rate"]["delta_R"] is None
    assert both_effects["metrics"]["resolve_rate"]["delta_E"] is None
    assert both_effects["metrics"]["resolve_rate"]["delta_RE"] is None
    assert both_effects["metrics"]["resolve_rate"]["joint_A7_minus_A1"] == pytest.approx(1.0)


def test_run_agent_arm_resume_checkpointing(tmp_path: Path) -> None:
    """Verify that run_agent_arm reuses valid cached eval_result.json on resume."""
    instance_id = "test_inst_123"
    arm_name = "A1_react"
    traj_dir = tmp_path / "trajectories"
    inst_dir = traj_dir / instance_id
    inst_dir.mkdir(parents=True)

    cached_data = {
        "arm": arm_name,
        "regime": {"R": 0, "E": 0, "V": 0},
        "instance_id": instance_id,
        "turns": 12,
        "exit_status": "Submitted",
        "prompt_tokens": 1000,
        "completion_tokens": 200,
        "reasoning_tokens": 50,
        "total_tokens": 1200,
        "agent_wall_s": 42.0,
        "slot_wait_s": 0.0,
        "wall_s": 45.0,
        "m1_wall_s": 0.0,
        "m2_wall_s": 0.0,
        "r1_context_meta": None,
        "m3_bridge_telemetry": None,
        "patch_bytes": 100,
        "patch_diff": "diff --git a/x b/x\n",
        "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
    }
    (inst_dir / f"{arm_name}.eval_result.json").write_text(
        json.dumps(cached_data), encoding="utf-8"
    )

    bundle = V2TaskBundle(
        instance_id=instance_id,
        base_commit="abc1234",
        image="ghcr.io/scaleapi/swe-bench_pro-v2:test",
        instruction_md="instruction",
        pr_description="desc",
        workspace_dir=tmp_path / "workspace",
        tests_dir=tmp_path / "tests",
        fail_to_pass=("test_f2p",),
        pass_to_pass=(),
        selected_test_files=(),
    )

    # When resume=True, should return cached_data without calling mswea_python or failing
    res = run_agent_arm(
        bundle,
        arm_name=arm_name,
        mswea_python=Path("/nonexistent/python"),
        trajectory_dir=traj_dir,
        resume=True,
    )
    assert res["arm"] == arm_name
    assert res["turns"] == 12
    assert res["grade"]["resolved"] is True
    assert res["wall_s"] == 45.0


def test_build_evaluation_report_supports_invisible_arms() -> None:
    from benchmarks.eval.factorial import build_evaluation_report

    def _row(resolved: bool, tokens: int, wall: float, turns: int) -> dict[str, object]:
        return {
            "prompt_tokens": tokens - 100,
            "completion_tokens": 100,
            "total_tokens": tokens,
            "wall_s": wall,
            "turns": turns,
            "grade": {"resolved": resolved, "sandbox_outcome": {"status": "passed"}},
        }

    selected = ("A1_react", "A5_context", "A3_invisible", "A7_invisible")
    results = [
        {
            "instance_id": "inst-1",
            "arms": {
                "A1_react": _row(False, 5000, 30.0, 20),
                "A5_context": _row(True, 4000, 25.0, 15),
                "A3_invisible": _row(True, 3500, 20.0, 12),
                "A7_invisible": _row(True, 3000, 15.0, 10),
            },
        }
    ]
    report = build_evaluation_report(
        model_name="qwen3.8-27b",
        vllm_base_url="http://127.0.0.1:18020/v1",
        e1_note="note",
        selected_arms=selected,
        total_wall_s=90.0,
        hiccup_log=[],
        results=results,
    )
    assert set(report["arm_factors"].keys()) == set(selected)
    assert report["arm_factors"]["A3_invisible"]["mode"] == "invisible"
    assert report["factorial_effects"]["complete_2x2"] is True
    assert report["factorial_effects"]["arms_present"] == list(selected)
    assert report["factorial_effects"]["metrics"]["resolve_rate"]["delta_E"] == pytest.approx(0.5)
