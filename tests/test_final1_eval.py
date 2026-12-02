"""Tests for the 4-arm ``lit-4arm-v1`` literature evaluation harness.

Covers:
* ``latin_square_arm_order`` discrimination
* 4-arm ``FACTORIAL_ARMS`` / ``ARM_BY_NAME`` / ``ARM_FACTORS`` structure
* ``build_agent_cmd`` CLI forwarding (``--mode``, ``--repo-root``, sampling)
* identical raw problem statement (no ``<repository_context>`` injection)
* ``resolve_arms_arg`` / ``make_arm_cache_config`` / ``load_valid_cached_arm``
* ``summarize_by_arm`` / ``compute_factorial_effects`` on synthetic data
* ``parse_v2_grader_output`` / ``grade_patch_v2`` (empty patch)
* ``build_evaluation_report`` end-to-end
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from benchmarks.eval import (
    ARM_BY_NAME,
    ARM_FACTORS,
    ARM_NAMES,
    FACTORIAL_ARMS,
    LIT_4ARM_CONTRACT_VERSION,
    FactorialArm,
    build_evaluation_report,
    compute_factorial_effects,
    latin_square_arm_order,
    load_valid_cached_arm,
    make_arm_cache_config,
    resolve_arms_arg,
    short_instance_slug,
    summarize_by_arm,
)
from benchmarks.eval.vllm import build_agent_cmd

# ---------------------------------------------------------------------------
# latin_square_arm_order
# ---------------------------------------------------------------------------


class TestLatinSquareArmOrder:
    def test_identity_at_zero(self) -> None:
        arms = list(FACTORIAL_ARMS)
        assert latin_square_arm_order(arms, 0) == arms

    def test_rotation(self) -> None:
        arms = list(FACTORIAL_ARMS)
        assert latin_square_arm_order(arms, 1) == ["A2_context", "A3_edit", "A4_full", "A1_react"]
        assert latin_square_arm_order(arms, 2) == ["A3_edit", "A4_full", "A1_react", "A2_context"]
        assert latin_square_arm_order(arms, 3) == ["A4_full", "A1_react", "A2_context", "A3_edit"]

    def test_wraps_around(self) -> None:
        arms = list(FACTORIAL_ARMS)
        assert latin_square_arm_order(arms, 4) == arms
        assert latin_square_arm_order(arms, 5) == ["A2_context", "A3_edit", "A4_full", "A1_react"]

    def test_factorial_arm_objects(self) -> None:
        arms = [ARM_BY_NAME[n] for n in FACTORIAL_ARMS]
        result = latin_square_arm_order(arms, 2)
        assert [a.name for a in result] == ["A3_edit", "A4_full", "A1_react", "A2_context"]

    def test_single_arm(self) -> None:
        assert latin_square_arm_order(["A1_react"], 5) == ["A1_react"]

    def test_empty(self) -> None:
        assert latin_square_arm_order([], 3) == []


# ---------------------------------------------------------------------------
# 4-arm FACTORIAL_ARMS / ARM_BY_NAME / ARM_FACTORS
# ---------------------------------------------------------------------------


class Test4ArmFactorial:
    def test_arm_names(self) -> None:
        assert FACTORIAL_ARMS == ("A1_react", "A2_context", "A3_edit", "A4_full")
        assert ARM_NAMES == FACTORIAL_ARMS

    def test_arm_factors(self) -> None:
        assert ARM_FACTORS["A1_react"] == {"C": 0, "E": 0, "tool_mode": "react"}
        assert ARM_FACTORS["A2_context"] == {"C": 1, "E": 0, "tool_mode": "context"}
        assert ARM_FACTORS["A3_edit"] == {"C": 0, "E": 1, "tool_mode": "codestruct"}
        assert ARM_FACTORS["A4_full"] == {"C": 1, "E": 1, "tool_mode": "full"}

    def test_arm_by_name_tools(self) -> None:
        assert ARM_BY_NAME["A1_react"].tools == ("bash",)
        assert ARM_BY_NAME["A2_context"].tools == ("bash", "search_entity", "traverse_graph")
        assert ARM_BY_NAME["A3_edit"].tools == ("bash", "readCode", "editCode")
        assert ARM_BY_NAME["A4_full"].tools == (
            "bash",
            "search_entity",
            "traverse_graph",
            "readCode",
            "editCode",
        )

    def test_arm_by_name_is_factorial(self) -> None:
        for name, arm in ARM_BY_NAME.items():
            assert arm.name == name
            assert isinstance(arm, FactorialArm)
            assert arm.context in (0, 1)
            assert arm.editing in (0, 1)

    def test_resolve_arms_arg(self) -> None:
        assert resolve_arms_arg("all") == FACTORIAL_ARMS
        assert resolve_arms_arg("A1_react,A4_full") == ("A1_react", "A4_full")
        assert resolve_arms_arg("A2_context") == ("A2_context",)
        with pytest.raises(ValueError, match="unknown arm"):
            resolve_arms_arg("A0_bogus")
        with pytest.raises(ValueError, match="cannot be empty"):
            resolve_arms_arg(" , ")

    def test_make_arm_cache_config(self) -> None:
        cfg = make_arm_cache_config(model_name="qwen3.8", step_limit=50, reasoning_effort="medium")
        assert cfg["contract"] == LIT_4ARM_CONTRACT_VERSION
        assert cfg["model"] == "qwen3.8"
        assert cfg["step_limit"] == 50
        assert cfg["reasoning_effort"] == "medium"
        assert cfg["temperature"] == 1.0
        assert cfg["top_p"] == 0.95
        assert cfg["top_k"] == 20
        assert cfg["seed"] == 42
        # Different contract → different fingerprint.
        other = make_arm_cache_config(
            model_name="qwen3.8",
            step_limit=50,
            reasoning_effort="medium",
            contract_version="dual-tool-v3",
        )
        assert other != cfg


# ---------------------------------------------------------------------------
# build_agent_cmd: --mode / --repo-root / sampling forwarding
# ---------------------------------------------------------------------------


class TestBuildAgentCmd:
    def _cmd(self, **overrides: Any) -> list[str]:
        kwargs: dict[str, Any] = dict(
            python_exe=Path("/usr/bin/python"),
            bridge=Path("/tmp/bridge.py"),
            image="img:tag",
            instruction_file=Path("/tmp/i.md"),
            out_json=Path("/tmp/o.json"),
            vllm_base_url="http://x:1/v1",
            model_name="m",
            step_limit=50,
            command_timeout_s=60,
            wall_time_limit_s=1800,
            reasoning_effort="medium",
            tool_mode="react",
        )
        kwargs.update(overrides)
        return build_agent_cmd(**kwargs)  # type: ignore[arg-type]

    def test_react_mode_no_repo_root(self) -> None:
        cmd = self._cmd(tool_mode="react")
        assert cmd[cmd.index("--mode") + 1] == "react"
        assert "--repo-root" not in cmd

    def test_context_mode_with_repo_root(self) -> None:
        cmd = self._cmd(tool_mode="context", repo_root=Path("/repo"))
        assert cmd[cmd.index("--mode") + 1] == "context"
        assert cmd[cmd.index("--repo-root") + 1].replace("\\", "/") == "/repo"

    def test_codestruct_mode(self) -> None:
        cmd = self._cmd(tool_mode="codestruct")
        assert cmd[cmd.index("--mode") + 1] == "codestruct"
        assert "--repo-root" not in cmd

    def test_full_mode_with_repo_root(self) -> None:
        cmd = self._cmd(tool_mode="full", repo_root=Path("/repo"))
        assert cmd[cmd.index("--mode") + 1] == "full"
        assert cmd[cmd.index("--repo-root") + 1].replace("\\", "/") == "/repo"

    def test_sampling_forwarding(self) -> None:
        cmd = self._cmd(temperature=0.5, top_p=0.8, top_k=10, seed=99)
        assert cmd[cmd.index("--temperature") + 1] == "0.5"
        assert cmd[cmd.index("--top-p") + 1] == "0.8"
        assert cmd[cmd.index("--top-k") + 1] == "10"
        assert cmd[cmd.index("--seed") + 1] == "99"

    def test_no_static_context_injection(self) -> None:
        """The bridge receives the raw problem statement — no <repository_context>."""
        # The bridge CLI takes --instruction-file (the raw text); there is no
        # --context-file or --r1-* flag in the 4-arm contract.
        cmd = self._cmd(tool_mode="context")
        assert "--r1-max-tokens" not in cmd
        assert "--r1-injection" not in cmd
        assert "--r1-max-nodes" not in cmd
        assert "--editor-mode" not in cmd  # replaced by --mode


# ---------------------------------------------------------------------------
# load_valid_cached_arm
# ---------------------------------------------------------------------------


class TestCachedArm:
    def _write(self, tmp_path: Path, arm: str, payload: dict[str, Any]) -> None:
        f = tmp_path / short_instance_slug("instance_org__repo-cafebabe-v1") / f"{arm}.eval.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(payload), encoding="utf-8")

    def test_valid_arm_reuse(self, tmp_path: Path) -> None:
        iid = "instance_org__repo-cafebabe-v1"
        valid = {
            "arm": "A1_react",
            "instance_id": iid,
            "grade": {"sandbox_outcome": {}},
            "wall_time_s": 3.0,
        }
        self._write(tmp_path, "A1_react", valid)
        assert load_valid_cached_arm(tmp_path, iid, "A1_react") == valid

    def test_config_mismatch(self, tmp_path: Path) -> None:
        iid = "instance_org__repo-cafebabe-v1"
        valid = {
            "arm": "A1_react",
            "instance_id": iid,
            "grade": {"sandbox_outcome": {}},
            "wall_time_s": 3.0,
            "cache_config": make_arm_cache_config(
                model_name="m", step_limit=25, reasoning_effort="low"
            ),
        }
        self._write(tmp_path, "A1_react", valid)
        other_cfg = make_arm_cache_config(model_name="other", step_limit=25, reasoning_effort="low")
        assert load_valid_cached_arm(tmp_path, iid, "A1_react", expected_config=other_cfg) is None

    def test_infra_unavailable_never_reused(self, tmp_path: Path) -> None:
        iid = "instance_org__repo-cafebabe-v1"
        bad = {
            "arm": "A2_context",
            "instance_id": iid,
            "grade": {"sandbox_outcome": {"status": "unavailable", "reason": "docker"}},
            "wall_time_s": 1.0,
        }
        self._write(tmp_path, "A2_context", bad)
        assert load_valid_cached_arm(tmp_path, iid, "A2_context") is None

    def test_corrupt_json(self, tmp_path: Path) -> None:
        iid = "instance_org__repo-cafebabe-v1"
        f = tmp_path / short_instance_slug(iid) / "A3_edit.eval.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("{", encoding="utf-8")
        assert load_valid_cached_arm(tmp_path, iid, "A3_edit") is None

    def test_missing_file(self, tmp_path: Path) -> None:
        assert load_valid_cached_arm(tmp_path, "x", "A1_react") is None


# ---------------------------------------------------------------------------
# summarize_by_arm / compute_factorial_effects
# ---------------------------------------------------------------------------


class TestFactorialEffects:
    @staticmethod
    def _row(resolved: int, tokens: int, steps: int, wall: float) -> dict[str, Any]:
        return {
            "grade": {"resolved": resolved},
            "total_tokens": tokens,
            "prompt_tokens": tokens // 2,
            "completion_tokens": tokens - tokens // 2,
            "reasoning_tokens": tokens // 10,
            "steps": steps,
            "wall_time_s": wall,
            "graph_build_s": wall / 10.0,
            "tool_calls_by_name": {"bash": steps},
            "editor_telemetry": {},
        }

    def test_full_4arm_effects(self) -> None:
        instances = [
            {
                "instance_id": "i1",
                "arms": {
                    "A1_react": self._row(0, 100, 3, 10.0),
                    "A2_context": self._row(1, 200, 4, 12.0),
                    "A3_edit": self._row(1, 300, 5, 14.0),
                    "A4_full": self._row(0, 400, 6, 16.0),
                },
            },
            {
                "instance_id": "i2",
                "arms": {
                    "A1_react": self._row(0, 110, 3, 11.0),
                    "A2_context": self._row(1, 210, 4, 13.0),
                    "A3_edit": self._row(0, 310, 5, 15.0),
                    "A4_full": self._row(1, 410, 6, 17.0),
                },
            },
        ]
        summ = summarize_by_arm(instances, list(FACTORIAL_ARMS))
        assert summ["A1_react"]["n_instances"] == 2
        assert summ["A1_react"]["resolved_count"] == 0
        assert summ["A4_full"]["resolved_count"] == 1
        assert summ["A4_full"]["total_tokens"] == 810

        fx = compute_factorial_effects(summ)
        assert fx["complete_2x2"] is True
        # resolve_rate: A1=0.0, A2=1.0, A3=0.5, A4=0.5
        rr = fx["metrics"]["resolve_rate"]
        # delta_C = (1.0+0.5)/2 - (0.0+0.5)/2 = 0.75-0.25 = 0.5
        assert rr["delta_Context"] == pytest.approx(0.5)
        # delta_E = (0.5+0.5)/2 - (0.0+1.0)/2 = 0.5-0.5 = 0.0
        assert rr["delta_Editing"] == pytest.approx(0.0)
        # did_CE = (0.5-0.5) - (1.0-0.0) = 0-1 = -1 → delta_CE = -0.5
        assert rr["delta_CE"] == pytest.approx(-0.5)
        # joint_vs_A1 = 0.5 - 0.0 = 0.5
        assert rr["joint_vs_A1"] == pytest.approx(0.5)

    def test_partial_effects(self) -> None:
        instances = [{"instance_id": "i1", "arms": {"A1_react": self._row(1, 100, 3, 10.0)}}]
        summ = summarize_by_arm(instances, ["A1_react"])
        fx = compute_factorial_effects(summ)
        assert fx["complete_2x2"] is False
        assert fx["arms_present"] == ["A1_react"]


# ---------------------------------------------------------------------------
# build_evaluation_report
# ---------------------------------------------------------------------------


class TestBuildReport:
    def test_report_structure(self) -> None:
        instances = [
            {
                "instance_id": "i1",
                "arms": {
                    "A1_react": {
                        "grade": {"resolved": 1},
                        "total_tokens": 100,
                        "prompt_tokens": 50,
                        "completion_tokens": 30,
                        "reasoning_tokens": 5,
                        "steps": 3,
                        "wall_time_s": 10.0,
                        "graph_build_s": 0.0,
                        "tool_calls_by_name": {"bash": 3},
                        "editor_telemetry": {},
                    },
                    "A2_context": {
                        "grade": {"resolved": 0},
                        "total_tokens": 200,
                        "prompt_tokens": 90,
                        "completion_tokens": 60,
                        "reasoning_tokens": 10,
                        "steps": 4,
                        "wall_time_s": 12.0,
                        "graph_build_s": 1.5,
                        "tool_calls_by_name": {"bash": 2, "search_entity": 1},
                        "editor_telemetry": {},
                    },
                    "A3_edit": {
                        "grade": {"resolved": 0},
                        "total_tokens": 300,
                        "prompt_tokens": 120,
                        "completion_tokens": 80,
                        "reasoning_tokens": 15,
                        "steps": 5,
                        "wall_time_s": 14.0,
                        "graph_build_s": 0.0,
                        "tool_calls_by_name": {"bash": 2, "readCode": 1},
                        "editor_telemetry": {},
                    },
                    "A4_full": {
                        "grade": {"resolved": 1},
                        "total_tokens": 400,
                        "prompt_tokens": 160,
                        "completion_tokens": 100,
                        "reasoning_tokens": 20,
                        "steps": 6,
                        "wall_time_s": 16.0,
                        "graph_build_s": 2.0,
                        "tool_calls_by_name": {
                            "bash": 1,
                            "search_entity": 1,
                            "readCode": 1,
                            "editCode": 1,
                        },
                        "editor_telemetry": {"edit_syntax_rejections": 2},
                    },
                },
            }
        ]
        report = build_evaluation_report(
            model_name="qwen3.8",
            vllm_base_url="http://x",
            e1_note="E1 note",
            selected_arms=list(FACTORIAL_ARMS),
            total_wall_s=42.0,
            results=instances,
        )
        assert report["bridge_contract"] == LIT_4ARM_CONTRACT_VERSION
        assert report["arms"] == list(FACTORIAL_ARMS)
        assert report["summary_by_arm"]["A1_react"]["n_instances"] == 1
        assert report["factorial_effects"]["complete_2x2"] is True
        assert "A1_react" in report["instances"][0]["arms"]


# ---------------------------------------------------------------------------
# Grader contract
# ---------------------------------------------------------------------------


class TestGrader:
    def test_empty_patch(self) -> None:
        from benchmarks.eval.bundle import V2TaskBundle
        from benchmarks.eval.grader import grade_patch_v2

        bundle = V2TaskBundle(
            instance_id="instance_org__repo-cafebabe-v1",
            base_commit="cafebabe",
            image="img:tag",
            instruction_md="## Problem Statement\n\nFix it.",
            pr_description="Fix it.",
            workspace_dir=Path("/tmp"),
            tests_dir=Path("/tmp/tests"),
            fail_to_pass=("t::x",),
            pass_to_pass=(),
            selected_test_files=(),
        )
        grade = grade_patch_v2(bundle, "", timeout_s=1)
        assert grade.resolved is False
        assert grade.patch_empty is True
        assert grade.sandbox_outcome.status == "failed"


# ---------------------------------------------------------------------------
# Bug 2 regression: run_agent_arm forwards a real --repo-root for context arms
# ---------------------------------------------------------------------------


def _v2_bundle(tmp_path: Path, *, workspace_dir: Path) -> Any:
    from benchmarks.eval.bundle import V2TaskBundle

    return V2TaskBundle(
        instance_id="instance_org__repo-cafebabe-v1",
        base_commit="cafebabe",
        image="img:tag",
        instruction_md="## Problem Statement\n\nFix it.",
        pr_description="Fix it.",
        workspace_dir=workspace_dir,
        tests_dir=Path(tmp_path) / "tests",
        fail_to_pass=("t::x",),
        pass_to_pass=(),
        selected_test_files=(),
    )


def _run_arm_capturing_cmd(tmp_path: Path, **kwargs: Any) -> list[str]:
    """Run :func:`run_agent_arm` with a stubbed subprocess.run + grader,
    returning the captured agent command.

    The fake ``subprocess.run`` writes a minimal valid bridge result to the
    ``--out`` path referenced by the constructed command, so the arm can proceed
    all the way through grading without touching a real vLLM or Docker.
    """
    import json

    import benchmarks.eval.runner as runner_mod

    captured: dict[str, Any] = {}

    def fake_run(cmd, **run_kwargs):
        captured["cmd"] = cmd
        out_file = Path(cmd[cmd.index("--out") + 1])
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(
            json.dumps(
                {
                    "exit_status": "Submitted",
                    "turns": 1,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "reasoning_tokens": 0,
                    "total_tokens": 0,
                    "agent_wall_s": 0.0,
                    "repo_cwd": "/app",
                    "patch_diff": "",
                    "editor_telemetry": {"graph_build_s": 0.5, "tool_calls_by_name": {}},
                }
            ),
            encoding="utf-8",
        )
        return _FakeProc(0, "", "")

    orig_run = runner_mod.subprocess.run
    orig_grade = runner_mod._grade_bundle
    runner_mod.subprocess.run = fake_run  # type: ignore[assignment]
    runner_mod._grade_bundle = lambda bundle, patch_text, **kw: _FakeGrade()  # type: ignore[assignment]
    try:
        runner_mod.run_agent_arm(**kwargs)
    finally:
        runner_mod.subprocess.run = orig_run
        runner_mod._grade_bundle = orig_grade
    return captured["cmd"]


class _FakeProc:
    def __init__(self, returncode: int, stdout: str, stderr: str) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class _FakeGrade:
    resolved = False
    patch_empty = True
    sandbox_outcome = type("SO", (), {"status": "failed"})()

    def to_dict(self) -> dict:
        return {"resolved": self.resolved, "patch_empty": self.patch_empty}


class TestRunAgentArmRepoRoot:
    def test_context_arm_forwards_existing_repo_root(self, tmp_path: Path) -> None:
        """A2_context must pass a real, existing --repo-root (the bundle
        workspace_dir) even when the caller passes repo_root=None (Bug 2)."""

        workspace = tmp_path / "ws"
        (workspace / "src").mkdir(parents=True)
        (workspace / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")

        cmd = _run_arm_capturing_cmd(
            tmp_path,
            bundle=_v2_bundle(tmp_path, workspace_dir=workspace),
            arm_name="A2_context",
            repo_root=None,
        )
        assert "--repo-root" in cmd
        assert cmd[cmd.index("--repo-root") + 1] == str(workspace)
        assert cmd[cmd.index("--mode") + 1] == "context"

    def test_full_arm_forwards_existing_repo_root(self, tmp_path: Path) -> None:
        """A4_full must also forward a real --repo-root (Bug 2)."""
        workspace = tmp_path / "ws"
        (workspace / "src").mkdir(parents=True)
        (workspace / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")

        cmd = _run_arm_capturing_cmd(
            tmp_path,
            bundle=_v2_bundle(tmp_path, workspace_dir=workspace),
            arm_name="A4_full",
            repo_root=None,
        )
        assert cmd[cmd.index("--repo-root") + 1] == str(workspace)
        assert cmd[cmd.index("--mode") + 1] == "full"

    def test_context_arm_honours_explicit_repo_root(self, tmp_path: Path) -> None:
        """When the caller supplies repo_root, it takes precedence."""
        explicit = tmp_path / "explicit_repo"
        explicit.mkdir(parents=True)
        (explicit / "a.py").write_text("x = 1\n", encoding="utf-8")
        workspace = tmp_path / "ws"
        workspace.mkdir(parents=True)

        cmd = _run_arm_capturing_cmd(
            tmp_path,
            bundle=_v2_bundle(tmp_path, workspace_dir=workspace),
            arm_name="A2_context",
            repo_root=explicit,
        )
        assert cmd[cmd.index("--repo-root") + 1] == str(explicit)

    def test_react_arm_has_no_repo_root(self, tmp_path: Path) -> None:
        """A1_react (context==0) must NOT receive a --repo-root."""
        workspace = tmp_path / "ws"
        workspace.mkdir(parents=True)

        cmd = _run_arm_capturing_cmd(
            tmp_path,
            bundle=_v2_bundle(tmp_path, workspace_dir=workspace),
            arm_name="A1_react",
            repo_root=None,
        )
        assert "--repo-root" not in cmd
        assert cmd[cmd.index("--mode") + 1] == "react"

    def test_context_arm_missing_workspace_raises(self, tmp_path: Path) -> None:
        """A context arm whose workspace_dir does not exist must fail loudly
        rather than silently run with repo_root=None (Bug 2)."""
        from benchmarks.eval.bundle import EvalHarnessError
        from benchmarks.eval.runner import run_agent_arm

        workspace = tmp_path / "does-not-exist"  # not created

        with pytest.raises(EvalHarnessError, match="host workspace"):
            run_agent_arm(
                _v2_bundle(tmp_path, workspace_dir=workspace),
                arm_name="A2_context",
                repo_root=None,
            )


# ---------------------------------------------------------------------------
# Gold-gate verification: a gold-failing instance is excluded and replaced so
# exactly ``max_instances`` gold-verified instances are evaluated.
# ---------------------------------------------------------------------------


def _rebench_bundle(tmp_path: Path, instance_id: str) -> Any:
    from benchmarks.eval.rebench import RebenchTaskBundle

    workspaces = tmp_path / "workspaces"
    workspace_dir = workspaces / instance_id
    workspace_dir.mkdir(parents=True, exist_ok=True)
    return RebenchTaskBundle(
        instance_id=instance_id,
        repo="org/repo",
        base_commit="cafebabe",
        created_at="2026-01-01 00:00:00",
        image="swerebench/eval.img:latest",
        instruction_md="A code repository is available. Resolve the issue.",
        pr_description="Fix it.",
        workspace_dir=workspace_dir,
        patch="diff --git a/src/a.py b/src/a.py\n+x",
        test_patch="diff --git a/tests/t.py b/tests/t.py\n+x",
        fail_to_pass=("tests/t.py::t",),
        pass_to_pass=("tests/t.py::p",),
        test_cmd="python -m pytest -rA",
        log_parser="parse_log_pytest",
        num_modified_files=1,
    )


def _arm_result(instance_id: str, resolved: bool) -> dict[str, Any]:
    """A minimal valid per-instance result (all 4 arms) for the report builder."""
    arms: dict[str, Any] = {}
    for name in ("A1_react", "A2_context", "A3_edit", "A4_full"):
        arms[name] = {
            "arm": name,
            "instance_id": instance_id,
            "steps": 3,
            "total_tokens": 100,
            "prompt_tokens": 50,
            "completion_tokens": 40,
            "reasoning_tokens": 10,
            "wall_time_s": 5.0,
            "graph_build_s": 0.0,
            "tool_calls_by_name": {},
            "editor_telemetry": {},
            "grade": {"resolved": resolved},
        }
    return {
        "instance_id": instance_id,
        "base_commit": "cafebabe",
        "image": "swerebench/eval.img:latest",
        "benchmark": "swe-rebench",
        "arms": arms,
    }


def _verdict(instance_id: str, *, gold_resolved: bool, empty_resolved: bool) -> dict[str, Any]:
    """A verification verdict shaped like ``verify_rebench_gold_and_empty``."""
    sandbox = {"status": "passed" if gold_resolved else "failed"}
    return {
        "instance_id": instance_id,
        "image": "swerebench/eval.img:latest",
        "gold_resolved": gold_resolved,
        "empty_resolved": empty_resolved,
        "gold": {"resolved": gold_resolved, "sandbox_outcome": sandbox},
        "empty": {"resolved": empty_resolved},
        "valid": bool(gold_resolved) and (not empty_resolved),
    }


class TestGoldGateVerification:
    def test_gold_failing_instance_excluded_and_replaced(self, tmp_path: Path, monkeypatch) -> None:
        """When ``verify_gold=True``, a gold-failing instance is recorded in
        ``excluded_by_gold_gate`` and replaced by the next preregistered
        candidate so exactly ``max_instances`` gold-verified instances are
        evaluated (no pre-truncation to ``max_instances``)."""
        import benchmarks.eval.runner as runner_mod

        instance_ids = ["i1", "i2", "i3"]
        # i1 fails the gold gate; i2 and i3 pass.
        verdicts = {
            "i1": _verdict("i1", gold_resolved=False, empty_resolved=False),
            "i2": _verdict("i2", gold_resolved=True, empty_resolved=False),
            "i3": _verdict("i3", gold_resolved=True, empty_resolved=False),
        }
        evaluated: list[str] = []

        # Deterministic preregistered candidate order (NOT pre-truncated):
        # all three candidates are visible to the gold-gate walk.
        monkeypatch.setattr(
            runner_mod,
            "select_preregistered_candidates",
            lambda parquet, **kw: [{"instance_id": i} for i in instance_ids],
        )
        monkeypatch.setattr(
            runner_mod,
            "ensure_rebench_bundle",
            lambda iid, **kw: (_rebench_bundle(tmp_path, iid), {"image": "img", "pulled": False}),
        )
        monkeypatch.setattr(
            runner_mod,
            "_run_gold_gate",
            lambda bundle, **kw: verdicts[bundle.instance_id],
        )

        def fake_evaluate_instance(bundle, **kw):
            evaluated.append(bundle.instance_id)
            return _arm_result(bundle.instance_id, resolved=False)

        monkeypatch.setattr(runner_mod, "evaluate_instance", fake_evaluate_instance)
        monkeypatch.setattr(runner_mod, "scrape_vllm_metrics", lambda *a, **kw: None)
        monkeypatch.setattr(runner_mod, "compute_metrics_delta", lambda *a, **kw: None)

        report = runner_mod.run_evaluation(
            instance_ids,
            benchmark="swe-rebench",
            max_instances=2,
            verify_gold=True,
            rebench_parquet=tmp_path / "leaderboard.parquet",
            rebench_workspaces=tmp_path / "workspaces",
        )

        # i1 (gold-failing) was excluded and never evaluated.
        assert evaluated == ["i2", "i3"]
        assert report["excluded_by_gold_gate"] == [
            {
                "instance_id": "i1",
                "repo": "org/repo",
                "reason": "gold_patch_does_not_resolve",
                "gold_resolved": False,
                "empty_f2p_failed": True,
            }
        ]
        # Exactly ``max_instances`` gold-verified instances were evaluated.
        assert [r["instance_id"] for r in report["instances"]] == ["i2", "i3"]
        assert len(report["instances"]) == 2

    def test_all_valid_instances_no_exclusions(self, tmp_path: Path, monkeypatch) -> None:
        """When every candidate passes the gold gate, nothing is excluded and
        the first ``max_instances`` are evaluated in preregistered order."""
        import benchmarks.eval.runner as runner_mod

        instance_ids = ["i1", "i2", "i3", "i4"]
        verdicts = {i: _verdict(i, gold_resolved=True, empty_resolved=False) for i in instance_ids}
        evaluated: list[str] = []

        monkeypatch.setattr(
            runner_mod,
            "select_preregistered_candidates",
            lambda parquet, **kw: [{"instance_id": i} for i in instance_ids],
        )
        monkeypatch.setattr(
            runner_mod,
            "ensure_rebench_bundle",
            lambda iid, **kw: (_rebench_bundle(tmp_path, iid), {"image": "img", "pulled": False}),
        )
        monkeypatch.setattr(
            runner_mod, "_run_gold_gate", lambda bundle, **kw: verdicts[bundle.instance_id]
        )

        def fake_evaluate_instance(bundle, **kw):
            evaluated.append(bundle.instance_id)
            return _arm_result(bundle.instance_id, resolved=False)

        monkeypatch.setattr(runner_mod, "evaluate_instance", fake_evaluate_instance)
        monkeypatch.setattr(runner_mod, "scrape_vllm_metrics", lambda *a, **kw: None)
        monkeypatch.setattr(runner_mod, "compute_metrics_delta", lambda *a, **kw: None)

        report = runner_mod.run_evaluation(
            instance_ids,
            benchmark="swe-rebench",
            max_instances=3,
            verify_gold=True,
            rebench_parquet=tmp_path / "leaderboard.parquet",
            rebench_workspaces=tmp_path / "workspaces",
        )

        assert evaluated == ["i1", "i2", "i3"]
        assert report.get("excluded_by_gold_gate", []) == []
        assert [r["instance_id"] for r in report["instances"]] == ["i1", "i2", "i3"]

    def test_empty_patch_passes_all_f2p_excluded(self, tmp_path: Path, monkeypatch) -> None:
        """An instance whose empty patch already passes all F2P is excluded
        with the ``empty_patch_passes_all_f2p`` reason and replaced."""
        import benchmarks.eval.runner as runner_mod

        instance_ids = ["i1", "i2"]
        # i1: gold resolves but the empty patch ALSO passes all F2P (invalid).
        # i2: valid.
        verdicts = {
            "i1": _verdict("i1", gold_resolved=True, empty_resolved=True),
            "i2": _verdict("i2", gold_resolved=True, empty_resolved=False),
        }
        evaluated: list[str] = []

        monkeypatch.setattr(
            runner_mod,
            "select_preregistered_candidates",
            lambda parquet, **kw: [{"instance_id": i} for i in instance_ids],
        )
        monkeypatch.setattr(
            runner_mod,
            "ensure_rebench_bundle",
            lambda iid, **kw: (_rebench_bundle(tmp_path, iid), {"image": "img", "pulled": False}),
        )
        monkeypatch.setattr(
            runner_mod, "_run_gold_gate", lambda bundle, **kw: verdicts[bundle.instance_id]
        )

        def fake_evaluate_instance(bundle, **kw):
            evaluated.append(bundle.instance_id)
            return _arm_result(bundle.instance_id, resolved=False)

        monkeypatch.setattr(runner_mod, "evaluate_instance", fake_evaluate_instance)
        monkeypatch.setattr(runner_mod, "scrape_vllm_metrics", lambda *a, **kw: None)
        monkeypatch.setattr(runner_mod, "compute_metrics_delta", lambda *a, **kw: None)

        report = runner_mod.run_evaluation(
            instance_ids,
            benchmark="swe-rebench",
            max_instances=1,
            verify_gold=True,
            rebench_parquet=tmp_path / "leaderboard.parquet",
            rebench_workspaces=tmp_path / "workspaces",
        )

        assert evaluated == ["i2"]
        assert report["excluded_by_gold_gate"] == [
            {
                "instance_id": "i1",
                "repo": "org/repo",
                "reason": "empty_patch_passes_all_f2p",
                "gold_resolved": True,
                "empty_f2p_failed": False,
            }
        ]
        assert [r["instance_id"] for r in report["instances"]] == ["i2"]

    def test_candidates_exhausted_before_target(self, tmp_path: Path, monkeypatch) -> None:
        """If candidates are exhausted before reaching ``max_instances``, the
        run evaluates however many gold-verified remain and records the rest
        as excluded (no crash, no fabricated instances)."""
        import benchmarks.eval.runner as runner_mod

        instance_ids = ["i1", "i2"]
        verdicts = {
            "i1": _verdict("i1", gold_resolved=False, empty_resolved=False),
            "i2": _verdict("i2", gold_resolved=True, empty_resolved=False),
        }
        evaluated: list[str] = []

        monkeypatch.setattr(
            runner_mod,
            "select_preregistered_candidates",
            lambda parquet, **kw: [{"instance_id": i} for i in instance_ids],
        )
        monkeypatch.setattr(
            runner_mod,
            "ensure_rebench_bundle",
            lambda iid, **kw: (_rebench_bundle(tmp_path, iid), {"image": "img", "pulled": False}),
        )
        monkeypatch.setattr(
            runner_mod, "_run_gold_gate", lambda bundle, **kw: verdicts[bundle.instance_id]
        )

        def fake_evaluate_instance(bundle, **kw):
            evaluated.append(bundle.instance_id)
            return _arm_result(bundle.instance_id, resolved=False)

        monkeypatch.setattr(runner_mod, "evaluate_instance", fake_evaluate_instance)
        monkeypatch.setattr(runner_mod, "scrape_vllm_metrics", lambda *a, **kw: None)
        monkeypatch.setattr(runner_mod, "compute_metrics_delta", lambda *a, **kw: None)

        # Target 5, but only 1 candidate survives the gold gate.
        report = runner_mod.run_evaluation(
            instance_ids,
            benchmark="swe-rebench",
            max_instances=5,
            verify_gold=True,
            rebench_parquet=tmp_path / "leaderboard.parquet",
            rebench_workspaces=tmp_path / "workspaces",
        )

        assert evaluated == ["i2"]
        assert [r["instance_id"] for r in report["instances"]] == ["i2"]
        assert [e["instance_id"] for e in report["excluded_by_gold_gate"]] == ["i1"]
