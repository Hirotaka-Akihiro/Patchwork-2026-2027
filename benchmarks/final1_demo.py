"""Reproducible offline Final-1 live-demo and case-study walkthrough.

Executes M1 -> M2 -> M3 beyond the happy path (bad syntax/encoding/unreadable
input skips, C3 diamond MRO resolution, seeded-PPR + 4-channel RRF + bounded
context packing, literal vs structured indentation rescue, pre-write CPython
compile-gate rejection, LibCST sibling-scope-shift guard rejection, exact F6
node mutation, optional Docker sandbox check, and SWE-bench Pro V2 telemetry).

Usage::

    uv run python benchmarks/final1_demo.py --out docs/final1/demo/demo_walkthrough.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from patchwork.m1_graph import CallResolution, EdgeKind, Span, build_graph, build_report
from patchwork.m2_retrieval import assemble_context, map_seeds, rank
from patchwork.m3_editing import (
    EditInstruction,
    TargetNotFoundError,
    execute_editor_command,
    is_docker_available,
    mutate,
    run_sandbox,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_m1_stage(work_dir: Path, requests_root: Path) -> dict[str, Any]:
    """Demonstrate C3 MRO resolution, fault-skip resilience, and Requests baseline."""
    m1_dir = work_dir / "m1_fixture"
    m1_dir.mkdir(parents=True, exist_ok=True)
    (m1_dir / "diamond.py").write_text(
        (
            "class Base:\n"
            "    def ping(self) -> str:\n"
            "        return 'base'\n\n"
            "class Left(Base):\n"
            "    def ping(self) -> str:\n"
            "        return 'left'\n\n"
            "class Right(Base):\n"
            "    def ping(self) -> str:\n"
            "        return 'right'\n\n"
            "class Child(Left, Right):\n"
            "    def run(self) -> str:\n"
            "        return self.ping()\n"
        ),
        encoding="utf-8",
    )
    (m1_dir / "broken_syntax.py").write_text("def incomplete(:\n    pass\n", encoding="utf-8")
    (m1_dir / "bad_encoding.py").write_bytes(b"\xff\xfe\x00not_utf8")

    fixture_graph = build_graph(m1_dir)
    fixture_report = build_report(m1_dir)
    c3_calls = [
        {
            "src": e.src,
            "dst": e.dst,
            "resolution": e.resolution.value if e.resolution is not None else None,
        }
        for e in fixture_graph.edges()
        if (
            e.kind == EdgeKind.CALLS
            and e.src == "diamond.py#Child.run"
            and e.resolution == CallResolution.RESOLVED
        )
    ]

    req_graph_a = build_graph(requests_root)
    req_graph_b = build_graph(requests_root)
    return {
        "fixture_files_skipped": [
            {"path": path, "reason": reason} for path, reason in fixture_report.files_skipped
        ],
        "c3_diamond_calls": c3_calls,
        "requests_nodes": len(list(req_graph_a.nodes())),
        "requests_edges": len(list(req_graph_a.edges())),
        "requests_hash": req_graph_a.sha256(),
        "deterministic_repeat_hash_match": req_graph_a.sha256() == req_graph_b.sha256(),
    }


def run_m2_stage(requests_root: Path, issue_file: Path) -> dict[str, Any]:
    """Demonstrate issue seed mapping, 4-channel RRF ranking, and context packing."""
    graph = build_graph(requests_root)
    issue_text = issue_file.read_text(encoding="utf-8")
    seed_result = map_seeds(graph, issue_text)
    ranked = rank(graph, seed_result, top_k=5)
    assembled = assemble_context(graph, ranked, max_tokens=1200, max_nodes=5)
    return {
        "issue_file": issue_file.relative_to(REPO_ROOT).as_posix(),
        "seed_count": len(seed_result.seeds),
        "top_5_ranked": [
            {"rank": r.rank, "node_id": r.node_id, "score": round(r.score, 6)} for r in ranked
        ],
        "context_total_tokens_est": assembled.total_tokens_est,
        "context_nodes_included": [n.node_id for n in assembled.nodes],
        "context_dropped_count": assembled.dropped_count,
    }


def run_m3_stage(work_dir: Path) -> dict[str, Any]:
    """Demonstrate parity indent rescue, compile gate, scope guard, and F6 mutation."""
    m3_dir = work_dir / "m3_fixture"
    m3_dir.mkdir(parents=True, exist_ok=True)

    calc_src = (
        "class Calc:\n"
        "    def add(self, a: int, b: int) -> int:\n"
        "        total = a + b\n"
        "        return total\n"
    )
    (m3_dir / "lit_calc.py").write_text(calc_src, encoding="utf-8")
    (m3_dir / "str_calc.py").write_bytes(
        b"\xef\xbb\xbf" + calc_src.replace("\n", "\r\n").encode("utf-8")
    )

    dedented_old = "total = a + b\nreturn total"
    dedented_new = "total = a + b + 1\nreturn total"
    lit_miss = execute_editor_command(
        m3_dir,
        "str_replace",
        "lit_calc.py",
        mode="literal",
        old_str=dedented_old,
        new_str=dedented_new,
    )
    str_rescue = execute_editor_command(
        m3_dir,
        "str_replace",
        "str_calc.py",
        mode="structured",
        old_str=dedented_old,
        new_str=dedented_new,
    )
    preserved_bom_crlf = (m3_dir / "str_calc.py").read_bytes().startswith(b"\xef\xbb\xbf") and (
        b"\r\n        total = a + b + 1\r\n" in (m3_dir / "str_calc.py").read_bytes()
    )

    gate_file = m3_dir / "gate_target.py"
    gate_src = "def inc(x: int) -> int:\n    return x + 1\n"
    gate_file.write_text(gate_src, encoding="utf-8")
    gate_hash_before = _sha256_bytes(gate_file.read_bytes())
    gate_reject = execute_editor_command(
        m3_dir,
        "str_replace",
        "gate_target.py",
        mode="structured",
        old_str="    return x + 1",
        new_str="    return x +",
    )
    gate_hash_after = _sha256_bytes(gate_file.read_bytes())

    box_file = m3_dir / "box.py"
    box_src = (
        "class Box:\n"
        "    def first(self) -> int:\n"
        "        return 1\n\n"
        "    def second(self) -> int:\n"
        "        return 2\n"
    )
    box_file.write_text(box_src, encoding="utf-8")
    box_hash_before = _sha256_bytes(box_file.read_bytes())
    scope_reject = execute_editor_command(
        m3_dir,
        "str_replace",
        "box.py",
        mode="structured",
        old_str="class Box:\n    def first(self) -> int:\n        return 1",
        new_str="if True:\n    def first(self) -> int:\n        return 1",
    )
    box_hash_after = _sha256_bytes(box_file.read_bytes())

    f6_graph = build_graph(m3_dir)
    target_node = f6_graph.node("gate_target.py#inc")
    mut_ok = mutate(
        gate_file,
        target_node.span,
        EditInstruction(op="replace_body", source="return x + 10"),
        write=True,
    )
    bad_span = Span(
        path=target_node.span.path,
        start_byte=target_node.span.start_byte,
        end_byte=target_node.span.end_byte,
        start_line=target_node.span.start_line + 50,
        end_line=target_node.span.end_line + 50,
        start_col=target_node.span.start_col,
        end_col=target_node.span.end_col,
    )
    stale_span_rejected = False
    try:
        mutate(
            gate_file,
            bad_span,
            EditInstruction(op="replace_body", source="return x"),
            write=False,
        )
    except TargetNotFoundError:
        stale_span_rejected = True

    return {
        "literal_mode_miss": {"ok": lit_miss.ok, "error_kind": lit_miss.error_kind},
        "structured_indent_rescue": {
            "ok": str_rescue.ok,
            "match_strategy": str_rescue.match_strategy,
            "touched_nodes": list(str_rescue.touched_nodes),
            "post_nodes": list(str_rescue.post_nodes),
            "preserved_bom_crlf": preserved_bom_crlf,
        },
        "compile_gate_rejection": {
            "ok": gate_reject.ok,
            "gate_rejected": gate_reject.gate_rejected,
            "error_kind": gate_reject.error_kind,
            "disk_unchanged": gate_hash_before == gate_hash_after,
        },
        "sibling_scope_guard_rejection": {
            "ok": scope_reject.ok,
            "structural_rejected": scope_reject.structural_rejected,
            "error_kind": scope_reject.error_kind,
            "disk_unchanged": box_hash_before == box_hash_after,
        },
        "f6_node_mutate": {
            "applied": mut_ok.applied,
            "changed": mut_ok.changed,
            "post_span_line_range": (
                [mut_ok.post_span.start_line, mut_ok.post_span.end_line]
                if mut_ok.post_span is not None
                else None
            ),
            "stale_span_rejected": stale_span_rejected,
        },
    }


def summarize_factorial_and_sandbox(
    work_dir: Path,
    factorial_json: Path,
    *,
    run_docker: bool,
) -> dict[str, Any]:
    """Summarize cached factorial telemetry and optionally probe Docker sandbox."""
    docker_ok, docker_reason = is_docker_available()
    sandbox_probe: dict[str, Any] = {
        "docker_available": docker_ok,
        "detail": docker_reason,
        "executed": False,
    }
    if run_docker:
        sbx_dir = work_dir / "sandbox_probe"
        sbx_dir.mkdir(parents=True, exist_ok=True)
        (sbx_dir / "test_ok.py").write_text("def test_pass() -> None:\n    assert 1 + 1 == 2\n")
        outcome = run_sandbox(sbx_dir, test_command=("pytest", "-q"))
        sandbox_probe["executed"] = True
        sandbox_probe["outcome"] = {
            "status": outcome.status,
            "pass_count": outcome.pass_count,
            "fail_count": outcome.fail_count,
            "exit_code": outcome.exit_code,
            "failure_summary": outcome.failure_summary,
        }

    factorial_summary: dict[str, Any] = {}
    if factorial_json.is_file():
        raw = json.loads(factorial_json.read_text(encoding="utf-8"))
        case_ids = ("6b320dc", "35168ad", "111347e")
        cases: list[dict[str, Any]] = []
        for inst in raw.get("instances", []):
            iid = str(inst.get("instance_id", ""))
            if not any(tag in iid for tag in case_ids):
                continue
            arms = inst.get("arms", {})
            cases.append(
                {
                    "instance_id": iid,
                    "arm_outcomes": {
                        arm_name: {
                            "resolved": arm_val.get("grade", {}).get("resolved"),
                            "turns": arm_val.get("turns"),
                            "total_tokens": arm_val.get("total_tokens"),
                            "wall_s": arm_val.get("wall_s"),
                            "r1_ranked_files": (arm_val.get("r1_context_meta") or {}).get(
                                "ranked_files"
                            ),
                        }
                        for arm_name, arm_val in arms.items()
                    },
                }
            )
        factorial_summary = {
            "bridge_contract": raw.get("bridge_contract"),
            "model": raw.get("model"),
            "summary_by_arm": raw.get("summary_by_arm"),
            "case_studies": cases,
        }

    return {
        "sandbox_probe": sandbox_probe,
        "factorial": factorial_summary,
    }


def run_final1_demo(
    *,
    requests_root: Path = REPO_ROOT / "benchmarks" / "corpora" / "requests",
    issue_file: Path = REPO_ROOT / "benchmarks" / "e1" / "issue-6628.txt",
    factorial_json: Path = REPO_ROOT / "benchmarks" / "results" / "final1_dual_tool_factorial.json",
    run_docker: bool = False,
) -> dict[str, Any]:
    """Execute the full Final-1 live demo pipeline inside a throwaway directory."""
    with tempfile.TemporaryDirectory(prefix="patchwork-final1-demo-") as tmp:
        work_dir = Path(tmp)
        return {
            "m1": run_m1_stage(work_dir, requests_root),
            "m2": run_m2_stage(requests_root, issue_file),
            "m3": run_m3_stage(work_dir),
            "evaluation": summarize_factorial_and_sandbox(
                work_dir, factorial_json, run_docker=run_docker
            ),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Patchwork Final-1 offline live demo")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write the JSON walkthrough report",
    )
    parser.add_argument(
        "--docker",
        action="store_true",
        default=False,
        help="Also run an isolated Docker sandbox probe via patchwork-sandbox:final1",
    )
    args = parser.parse_args(argv)
    report = run_final1_demo(run_docker=args.docker)
    payload = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    sys.stdout.write(payload + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
