"""Tests for the modular evaluation harness (bundle, vLLM, R=1 context, grader, runner)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]
import pytest
from benchmarks.eval import (
    ARM_FACTORS,
    BRIDGE_CONTRACT_VERSION,
    BRIDGE_CONTRACT_VERSION_V3,
    FACTORIAL_ARMS,
    VISIBLE_ARMS,
    EvalHarnessError,
    V2TaskBundle,
    build_r1_structural_context_block,
    compute_factorial_effects,
    compute_metrics_delta,
    count_vllm_tokens,
    ensure_v2_task_bundle,
    grade_patch_v2,
    load_valid_cached_arm,
    make_arm_cache_config,
    make_vllm_token_counter,
    parse_prometheus_totals,
    parse_test_list,
    parse_v2_grader_output,
    resolve_arms_arg,
    resolve_cached_workspace,
    resolve_instance_arg,
    run_evaluation,
    scrape_vllm_metrics,
    summarize_by_arm,
    vllm_root_url,
)
from benchmarks.eval import runner as runner_mod
from benchmarks.eval.factorial import short_instance_slug

from patchwork.m1_graph import build_graph


def _start_mock_vllm_server(metrics_payload: str) -> tuple[ThreadingHTTPServer, str, list[str]]:
    seen_paths: list[str] = []

    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            seen_paths.append(f"POST {self.path}")
            length = int(self.headers.get("Content-Length") or "0")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/tokenize":
                words = str(body.get("prompt") or "").split()
                resp = json.dumps({"count": len(words), "tokens": list(range(len(words)))}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(resp)
                return
            self.send_response(404)
            self.end_headers()

        def do_GET(self) -> None:
            seen_paths.append(f"GET {self.path}")
            if self.path == "/metrics":
                data = metrics_payload.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host = server.server_address[0]
    port = server.server_port
    return server, f"http://{host}:{port}/v1", seen_paths


class TestPresetsAndBundle:
    def test_instance_and_arm_presets(self) -> None:
        assert len(resolve_instance_arg("smoke1")) == 1
        assert len(resolve_instance_arg("smoke5")) == 5
        assert len(resolve_instance_arg("eval10")) == 10
        assert len(resolve_instance_arg("mr-smoke")) == 4
        assert resolve_instance_arg("a, b") == ["a", "b"]
        with pytest.raises(ValueError):
            resolve_instance_arg(" , ")

        assert resolve_arms_arg("all") == FACTORIAL_ARMS
        assert resolve_arms_arg("both") == ("A1_react", "A7_patchwork")
        assert ARM_FACTORS["A1_react"]["editor_mode"] == "literal"
        assert ARM_FACTORS["A3_edit"]["editor_mode"] == "structured"
        with pytest.raises(ValueError):
            resolve_arms_arg("A3_invisible")

    def test_parse_test_list_and_workspace_bundle(self, tmp_path: Path) -> None:
        assert parse_test_list('["tests/test_a.py::test_x"]') == ("tests/test_a.py::test_x",)
        assert parse_test_list("['tests/test_b.py::test_y']") == ("tests/test_b.py::test_y",)
        assert parse_test_list("") == ()

        iid = "instance_org__repo-deadbeef-v1"
        ws_root = tmp_path / "ws"
        commit_dir = ws_root / "org__repo" / "deadbeef"
        repo_dir = commit_dir / "repo"
        repo_dir.mkdir(parents=True)
        with pytest.raises(EvalHarnessError, match=r"\.patchwork-ready"):
            resolve_cached_workspace(ws_root, "deadbeef", repo_slug="org__repo")
        (commit_dir / ".patchwork-ready").write_text("ok\n", encoding="utf-8")
        assert resolve_cached_workspace(ws_root, "deadbeef", repo_slug="org__repo") == repo_dir

        pq_path = tmp_path / "data.parquet"
        pq.write_table(
            pa.table({"instance_id": [iid], "base_commit": ["deadbeef"]}),
            pq_path,
        )
        tasks_root = tmp_path / "tasks"
        tests_dir = tasks_root / iid / "tests"
        tests_dir.mkdir(parents=True)
        (tasks_root / iid / "instruction.md").write_text(
            "<pr_description>\nFix crash in foo\n</pr_description>", encoding="utf-8"
        )
        (tests_dir / "config.json").write_text(
            json.dumps({"fail_to_pass": ["t1"], "pass_to_pass": ["t2"]}),
            encoding="utf-8",
        )
        for fname in ("test_patch.patch", "run_script.sh", "parser.py", "test.sh"):
            (tests_dir / fname).write_text("", encoding="utf-8")

        bundle = ensure_v2_task_bundle(
            iid, tasks_root=tasks_root, workspaces_dir=ws_root, parquet_path=pq_path
        )
        assert bundle.pr_description == "Fix crash in foo"
        assert bundle.fail_to_pass == ("t1",)
        assert bundle.pass_to_pass == ("t2",)


class TestVllmTokenizeAndMetrics:
    def test_tokenize_root_url_memoization_and_offline_fallback(self) -> None:
        assert vllm_root_url("http://127.0.0.1:18020/v1") == "http://127.0.0.1:18020"
        assert vllm_root_url("http://127.0.0.1:18020/") == "http://127.0.0.1:18020"

        prom_text = (
            "# HELP vllm:prompt_tokens_total Prompt tokens\n"
            'vllm:prompt_tokens_total{model_name="q"} 120.0\n'
            'vllm:generation_tokens_total{model_name="q"} 45.0\n'
            'vllm:prefix_cache_hits_total{model_name="q"} 60.0\n'
            'vllm:prefix_cache_queries_total{model_name="q"} 100.0\n'
            'vllm:num_preemptions_total{model_name="q"} 1.0\n'
            'vllm:kv_cache_usage_perc{model_name="q"} 0.25\n'
        )
        server, base_url, seen = _start_mock_vllm_server(prom_text)
        try:
            assert count_vllm_tokens("alpha beta gamma", vllm_base_url=base_url) == 3
            assert "POST /tokenize" in seen

            counter, stats = make_vllm_token_counter(vllm_base_url=base_url)
            assert counter("one two") == 2
            assert counter("one two") == 2
            assert stats["backend"] == "vllm_tokenize"
            assert stats["remote_calls"] == 1
            assert stats["cache_hits"] == 1

            after_snap = scrape_vllm_metrics("", vllm_base_url=base_url)
            assert after_snap is not None
            before_snap = parse_prometheus_totals(
                'vllm:prompt_tokens_total{model_name="q"} 20.0\n'
                'vllm:generation_tokens_total{model_name="q"} 5.0\n'
                'vllm:prefix_cache_hits_total{model_name="q"} 10.0\n'
                'vllm:prefix_cache_queries_total{model_name="q"} 20.0\n'
                'vllm:num_preemptions_total{model_name="q"} 0.0\n'
            )
            delta = compute_metrics_delta(before_snap, after_snap)
            assert delta is not None
            assert delta["prompt_tokens"] == 100
            assert delta["generation_tokens"] == 40
            assert delta["prefix_cache_hits"] == 50
            assert delta["prefix_cache_queries"] == 80
            assert delta["prefix_cache_hit_rate"] == 0.625
            assert delta["preemptions"] == 1
        finally:
            server.shutdown()
            server.server_close()

        # Unreachable endpoint falls back cleanly
        offline_counter, offline_stats = make_vllm_token_counter(
            vllm_base_url="http://127.0.0.1:9/v1"
        )
        assert offline_counter("hello world") > 0
        assert offline_stats["backend"] == "heuristic_fallback"
        assert offline_stats["fallbacks"] == 1
        assert scrape_vllm_metrics("http://127.0.0.1:9/metrics") is None


class TestNeutralR1ContextAndGrader:
    def test_r1_context_is_neutral_and_obeys_budget(self, tmp_path: Path) -> None:
        ws = tmp_path / "repo"
        ws.mkdir()
        (ws / "calc.py").write_text(
            "import math\n\nclass Calculator:\n    def add(self, a, b):\n        return a + b\n",
            encoding="utf-8",
        )
        graph = build_graph(ws)
        block, meta = build_r1_structural_context_block(
            ws,
            graph,
            "Calculator.add returns wrong result",
            max_tokens=120,
            max_nodes=5,
            token_counter=lambda s: len(s.split()),
        )
        assert block.startswith("<repository_context ")
        assert block.endswith("</repository_context>")
        assert "patchwork" not in block.lower()
        assert "bm25f" not in block.lower()
        assert meta["total_r1_tokens"] <= 120

    def test_grader_strict_f2p_and_p2p_contract(self) -> None:
        payload = json.dumps(
            {"tests": [{"name": "t1", "status": "PASSED"}, {"name": "t2", "status": "PASSED"}]}
        )
        out = f"PW_V2_VERIFIER_RC=0\nPW_V2_OUTPUT_JSON_START\n{payload}\nPW_V2_OUTPUT_JSON_END\n"
        ok = parse_v2_grader_output(
            0,
            out,
            "",
            duration_s=1.2,
            fail_to_pass=("t1",),
            pass_to_pass=("t2",),
            image="img:1",
            patch_empty=False,
        )
        assert ok.resolved is True

        # Timeout or missing pass_to_pass must NOT mark resolved
        bad_timeout = parse_v2_grader_output(
            0,
            out,
            "",
            duration_s=10.0,
            fail_to_pass=("t1",),
            pass_to_pass=("t2",),
            image="img:1",
            patch_empty=False,
            timed_out=True,
            timeout_s=10.0,
        )
        assert bad_timeout.resolved is False

        bad_f2p_empty = parse_v2_grader_output(
            0,
            out,
            "",
            duration_s=1.0,
            fail_to_pass=(),
            pass_to_pass=("t2",),
            image="img:1",
            patch_empty=False,
        )
        assert bad_f2p_empty.resolved is False

        partial = json.dumps(
            {"tests": [{"name": "t1", "status": "PASSED"}, {"name": "t2", "status": "FAILED"}]}
        )
        out_p2p_fail = (
            f"PW_V2_VERIFIER_RC=1\nPW_V2_OUTPUT_JSON_START\n{partial}\nPW_V2_OUTPUT_JSON_END\n"
        )
        assert (
            parse_v2_grader_output(
                1,
                out_p2p_fail,
                "",
                duration_s=1.0,
                fail_to_pass=("t1",),
                pass_to_pass=("t2",),
                image="img:1",
                patch_empty=False,
            ).resolved
            is False
        )


class TestFactorialEffectsCheckpointAndRunner:
    def test_montgomery_factorial_and_checkpoint_invalidation(self, tmp_path: Path) -> None:
        summary = {
            "A1_react": {
                "n_instances": 2,
                "resolve_rate": 0.0,
                "total_tokens": 1000,
                "mean_tokens": 500,
                "mean_turns": 10,
                "mean_wall_s": 20,
            },
            "A5_context": {
                "n_instances": 2,
                "resolve_rate": 0.5,
                "total_tokens": 800,
                "mean_tokens": 400,
                "mean_turns": 8,
                "mean_wall_s": 16,
            },
            "A3_edit": {
                "n_instances": 2,
                "resolve_rate": 0.5,
                "total_tokens": 900,
                "mean_tokens": 450,
                "mean_turns": 9,
                "mean_wall_s": 18,
            },
            "A7_patchwork": {
                "n_instances": 2,
                "resolve_rate": 1.0,
                "total_tokens": 600,
                "mean_tokens": 300,
                "mean_turns": 6,
                "mean_wall_s": 12,
            },
        }
        fx = compute_factorial_effects(summary)
        assert fx["complete_2x2"] is True
        rr = fx["metrics"]["resolve_rate"]
        assert rr["delta_R"] == 0.5
        assert rr["delta_E"] == 0.5
        assert rr["did_RE"] == 0.0

        cfg_a = make_arm_cache_config(
            model_name="m1",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )
        cfg_b = make_arm_cache_config(
            model_name="m2",
            step_limit=30,
            reasoning_effort="medium",
            r1_max_tokens=2500,
            r1_max_nodes=15,
        )
        tdir = tmp_path / "traj"
        ep = tdir / "iid-1" / "A1_react.eval_result.json"
        ep.parent.mkdir(parents=True)
        ep.write_text(
            json.dumps(
                {
                    "arm": "A1_react",
                    "instance_id": "iid-1",
                    "regime": ARM_FACTORS["A1_react"],
                    "cache_config": cfg_a,
                    "wall_s": 1.0,
                    "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
                }
            ),
            encoding="utf-8",
        )
        assert load_valid_cached_arm(tdir, "iid-1", "A1_react", expected_config=cfg_a) is not None
        assert load_valid_cached_arm(tdir, "iid-1", "A1_react", expected_config=cfg_b) is None

        long_iid = (
            "instance_internetarchive__openlibrary-"
            "111347e9583372e8ef91c82e0612ea437ae3a9c9-v2d9a6c849c60ed19fd0858ce9e40b7cc8e097e59"
        )
        slug = short_instance_slug(long_iid)
        assert slug == "openlibrary-111347e9"
        short_ep = tdir / slug / "A1_react.eval.json"
        short_ep.parent.mkdir(parents=True)
        short_ep.write_text(
            json.dumps(
                {
                    "arm": "A1_react",
                    "instance_id": long_iid,
                    "regime": ARM_FACTORS["A1_react"],
                    "cache_config": cfg_a,
                    "wall_s": 2.0,
                    "grade": {"resolved": True, "sandbox_outcome": {"status": "passed"}},
                }
            ),
            encoding="utf-8",
        )
        assert load_valid_cached_arm(tdir, long_iid, "A1_react", expected_config=cfg_a) is not None

    def test_run_evaluation_sequential_with_vllm_telemetry(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ws = tmp_path / "repo"
        ws.mkdir()
        (ws / "foo.py").write_text("def x():\n    return 1\n", encoding="utf-8")
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        bundle = V2TaskBundle(
            instance_id="instance_org__repo-1-v1",
            base_commit="1",
            image="img:1",
            instruction_md="Fix x",
            pr_description="Fix x",
            workspace_dir=ws,
            tests_dir=tests_dir,
            fail_to_pass=("t1",),
            pass_to_pass=(),
            selected_test_files=(),
        )

        monkeypatch.setattr(
            runner_mod, "resolve_base_commit_map", lambda *a, **k: {bundle.instance_id: "1"}
        )
        monkeypatch.setattr(runner_mod, "ensure_v2_task_bundle", lambda *a, **k: bundle)
        monkeypatch.setattr(
            runner_mod,
            "ensure_v2_image",
            lambda img: {"image": img, "pulled": False, "pull_wall_s": 0.0, "size_bytes": 123},
        )
        monkeypatch.setattr(runner_mod, "DEFAULT_PYTHON", Path(runner_mod.sys.executable))

        seen_modes: list[str] = []

        def fake_subproc_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            out_idx = cmd.index("--out") + 1
            mode_idx = cmd.index("--editor-mode") + 1
            mode = cmd[mode_idx]
            seen_modes.append(mode)
            Path(cmd[out_idx]).write_text(
                json.dumps(
                    {
                        "exit_status": "Submitted",
                        "editor_mode": mode,
                        "turns": 3,
                        "prompt_tokens": 200,
                        "completion_tokens": 50,
                        "reasoning_tokens": 20,
                        "total_tokens": 250,
                        "agent_wall_s": 1.0,
                        "patch_diff": "diff --git a/foo.py b/foo.py\n",
                        "editor_telemetry": {
                            "edit_calls": 2,
                            "compile_gate_rejections": 1 if mode == "structured" else 0,
                        },
                    }
                ),
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        monkeypatch.setattr(runner_mod.subprocess, "run", fake_subproc_run)
        monkeypatch.setattr(
            runner_mod,
            "grade_patch_v2",
            lambda b, diff, timeout_s=240.0: grade_patch_v2_ok(b.image),
        )

        server, base_url, _ = _start_mock_vllm_server(
            'vllm:prompt_tokens_total{m="x"} 500\nvllm:generation_tokens_total{m="x"} 100\n'
        )
        try:
            out_report = tmp_path / "report.json"
            report = run_evaluation(
                [bundle.instance_id],
                arms=("A1_react", "A7_patchwork"),
                vllm_base_url=base_url,
                metrics_url=f"{vllm_root_url(base_url)}/metrics",
                python_exe=Path(runner_mod.sys.executable),
                trajectory_dir=tmp_path / "traj",
                out_path=out_report,
            )
        finally:
            server.shutdown()
            server.server_close()

        assert seen_modes == ["literal", "structured"]
        assert report["tokenizer_stats"]["backend"] == "vllm_tokenize"
        assert report["vllm_metrics_delta"] is not None
        assert (
            summarize_by_arm(report["instances"], ("A7_patchwork",))["A7_patchwork"][
                "editor_telemetry_totals"
            ]["compile_gate_rejections"]
            == 1
        )
        assert out_report.is_file()

    def test_run_agent_arm_threads_sampling_into_cmd_and_cache_config(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """dual-tool-v3 resolves ``temperature=None`` -> ``1.0`` and threads the
        sampling params into both the ``build_agent_cmd`` CLI and the cache
        config; the legacy ``dual-tool-v2`` contract stays greedy ``0.0`` and
        keeps the exact 6-key cache config."""
        import benchmarks.eval.runner as runner

        ws = tmp_path / "repo"
        ws.mkdir()
        (ws / "foo.py").write_text("def x():\n    return 1\n", encoding="utf-8")
        bundle = V2TaskBundle(
            instance_id="instance_org__repo-2-v1",
            base_commit="1",
            image="img:2",
            instruction_md="Fix x",
            pr_description="Fix x",
            workspace_dir=ws,
            tests_dir=tmp_path,
            fail_to_pass=("t1",),
            pass_to_pass=(),
            selected_test_files=(),
        )

        seen_cmds: list[list[str]] = []

        def fake_subproc_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            seen_cmds.append(cmd)
            out_idx = cmd.index("--out") + 1
            Path(cmd[out_idx]).write_text(
                json.dumps(
                    {
                        "exit_status": "Submitted",
                        "turns": 1,
                        "prompt_tokens": 10,
                        "completion_tokens": 5,
                        "reasoning_tokens": 3,
                        "total_tokens": 18,
                        "agent_wall_s": 0.5,
                        "patch_diff": "diff --git a/foo.py b/foo.py\n",
                        "editor_telemetry": {},
                    }
                ),
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        def fake_grade(b, diff, *, timeout_s=240.0):
            return grade_patch_v2_ok(b.image)

        monkeypatch.setattr(runner.subprocess, "run", fake_subproc_run)
        monkeypatch.setattr(runner, "grade_patch_v2", fake_grade)
        monkeypatch.setattr(runner, "DEFAULT_PYTHON", Path(runner.sys.executable))

        # dual-tool-v3 arms resolve the tokenizer backend before building the
        # cache config, so supply a counter that reports ``vllm_tokenize``.
        tok_stats = {"backend": "vllm_tokenize"}

        # --- dual-tool-v3: temperature=None must resolve to 1.0 ---
        out3 = runner.run_agent_arm(
            bundle,
            arm_name="A1_react",
            benchmark="swe-rebench",
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            token_counter=lambda s: 1,
            tok_stats=tok_stats,
            temperature=None,  # resolves to 1.0 under v3
        )
        cmd3 = seen_cmds[-1]
        assert cmd3[cmd3.index("--temperature") + 1] == "1.0"
        assert cmd3[cmd3.index("--top-p") + 1] == "0.95"
        assert cmd3[cmd3.index("--top-k") + 1] == "20"
        assert cmd3[cmd3.index("--seed") + 1] == "42"
        # The v3 cache config is stamped with the resolved sampling values.
        cc3 = out3["cache_config"]
        assert cc3["temperature"] == 1.0
        assert cc3["top_p"] == 0.95
        assert cc3["top_k"] == 20
        assert cc3["seed"] == 42
        assert cc3["tokenizer_backend"] == "vllm_tokenize"

        # --- legacy dual-tool-v2: temperature=None must resolve to 0.0 ---
        out2 = runner.run_agent_arm(
            bundle,
            arm_name="A1_react",
            bridge_contract=BRIDGE_CONTRACT_VERSION,
            token_counter=lambda s: 1,
            tok_stats=tok_stats,
            temperature=None,  # resolves to 0.0 under v2 (greedy)
        )
        cmd2 = seen_cmds[-1]
        assert cmd2[cmd2.index("--temperature") + 1] == "0.0"
        # v2 cache config must be the exact legacy 6-key schema (no sampling keys).
        for k in ("temperature", "top_p", "top_k", "seed", "benchmark", "v_factor"):
            assert k not in out2["cache_config"], f"{k} leaked into v2 cache_config"
        assert set(out2["cache_config"]) == {
            "bridge_contract",
            "model",
            "step_limit",
            "reasoning_effort",
            "r1_max_tokens",
            "r1_max_nodes",
        }

        # --- visible M3 arms (A3v_visible_edit / A7v_visible_patchwork) ---
        assert VISIBLE_ARMS == ("A3v_visible_edit", "A7v_visible_patchwork")
        assert resolve_arms_arg("visible") == VISIBLE_ARMS
        assert ARM_FACTORS["A3v_visible_edit"] == {
            "R": 0,
            "E": 2,
            "V": 0,
            "editor_mode": "visible",
        }
        assert ARM_FACTORS["A7v_visible_patchwork"] == {
            "R": 1,
            "E": 2,
            "V": 0,
            "editor_mode": "visible",
        }
        assert FACTORIAL_ARMS == ("A1_react", "A5_context", "A3_edit", "A7_patchwork")

        out_vis = runner.run_agent_arm(
            bundle,
            arm_name="A3v_visible_edit",
            benchmark="swe-rebench",
            bridge_contract=BRIDGE_CONTRACT_VERSION_V3,
            token_counter=lambda s: 1,
            tok_stats=tok_stats,
            temperature=None,
        )
        cmd_vis = seen_cmds[-1]
        assert cmd_vis[cmd_vis.index("--editor-mode") + 1] == "visible"
        assert out_vis["regime"] == ARM_FACTORS["A3v_visible_edit"]
        assert out_vis["cache_config"]["temperature"] == 1.0


def grade_patch_v2_ok(image: str) -> Any:
    payload = json.dumps({"tests": [{"name": "t1", "status": "PASSED"}]})
    return parse_v2_grader_output(
        0,
        f"PW_V2_VERIFIER_RC=0\nPW_V2_OUTPUT_JSON_START\n{payload}\nPW_V2_OUTPUT_JSON_END\n",
        "",
        duration_s=0.1,
        fail_to_pass=("t1",),
        pass_to_pass=(),
        image=image,
        patch_empty=False,
    )


# Ensure grade_patch_v2 itself rejects empty patch without Docker call
def test_grade_patch_v2_empty_patch(tmp_path: Path) -> None:
    bundle = V2TaskBundle(
        instance_id="id",
        base_commit="1",
        image="img:1",
        instruction_md="",
        pr_description="",
        workspace_dir=tmp_path,
        tests_dir=tmp_path,
        fail_to_pass=("t1",),
        pass_to_pass=(),
        selected_test_files=(),
    )
    res = grade_patch_v2(bundle, "   \n")
    assert res.resolved is False
    assert res.patch_empty is True
