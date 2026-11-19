"""Discriminator tests for the Final-1 live demo walkthrough."""

from __future__ import annotations

import json
from pathlib import Path

from benchmarks.final1_demo import main, run_final1_demo


def test_final1_demo_executes_guards_and_resilience_offline(tmp_path: Path) -> None:
    report = run_final1_demo(run_docker=False)

    # M1: C3 diamond resolves Left.ping and skips broken syntax + bad encoding.
    skipped_reasons = {item["reason"] for item in report["m1"]["fixture_files_skipped"]}
    assert {"syntax-error", "undecodable"}.issubset(skipped_reasons)
    assert any(
        c["dst"] == "diamond.py#Left.ping" and c["resolution"] == "resolved"
        for c in report["m1"]["c3_diamond_calls"]
    )
    assert report["m1"]["requests_nodes"] == 1273
    assert report["m1"]["requests_edges"] == 3921
    assert report["m1"]["deterministic_repeat_hash_match"] is True

    # M2: issue-6628 ranks exceptions.py targets and respects the 1200-token budget.
    assert report["m2"]["top_5_ranked"]
    assert any("exceptions.py" in item["node_id"] for item in report["m2"]["top_5_ranked"])
    assert report["m2"]["context_total_tokens_est"] <= 1200

    # M3: parity discrimination + compile gate + LibCST scope guard + F6 mutate.
    m3 = report["m3"]
    assert m3["literal_mode_miss"]["ok"] is False
    assert m3["literal_mode_miss"]["error_kind"] == "target_not_found"
    assert m3["structured_indent_rescue"]["ok"] is True
    assert m3["structured_indent_rescue"]["match_strategy"] == "indent_normalized"
    assert m3["structured_indent_rescue"]["preserved_bom_crlf"] is True
    assert m3["compile_gate_rejection"]["gate_rejected"] is True
    assert m3["compile_gate_rejection"]["disk_unchanged"] is True
    assert m3["sibling_scope_guard_rejection"]["structural_rejected"] is True
    assert m3["sibling_scope_guard_rejection"]["disk_unchanged"] is True
    assert m3["f6_node_mutate"]["applied"] is True
    assert m3["f6_node_mutate"]["stale_span_rejected"] is True

    # Evaluation summary includes recorded 48-rollout data + CLI JSON export works.
    out_file = tmp_path / "walkthrough.json"
    exit_code = main(["--out", str(out_file)])
    assert exit_code == 0
    written = json.loads(out_file.read_text(encoding="utf-8"))
    assert written["m1"]["requests_hash"] == report["m1"]["requests_hash"]


def test_final1_demo_docker_probe_handles_mocked_outcome(monkeypatch: object) -> None:
    import benchmarks.final1_demo as demo_mod
    import pytest

    from patchwork.m3_editing import SandboxOutcome

    mp = monkeypatch
    assert isinstance(mp, pytest.MonkeyPatch)
    mp.setattr(demo_mod, "is_docker_available", lambda: (True, "mock"))
    mp.setattr(
        demo_mod,
        "run_sandbox",
        lambda *_args, **_kwargs: SandboxOutcome(status="passed", pass_count=1, exit_code=0),
    )
    report = demo_mod.run_final1_demo(run_docker=True)
    probe = report["evaluation"]["sandbox_probe"]
    assert probe["executed"] is True
    assert probe["outcome"]["status"] == "passed"
    assert probe["outcome"]["pass_count"] == 1
