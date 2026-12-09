"""Black-box ground-truth and static consistency tests for Final-1 trace annotations."""

from __future__ import annotations

import ast
import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from web import server

ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS_PATH = ROOT / "web" / "trace_annotations.json"
ANNOTATIONS_MD_PATH = ROOT / "docs" / "final1" / "demo" / "trace_annotations.md"
CSV_PATH = ROOT / "benchmarks" / "results" / "final1_lit4arm_k3_runs.csv"
REPORT_NUMBERS_PATH = ROOT / "benchmarks" / "results" / "final1_report_numbers.json"
INDEX_HTML_PATH = ROOT / "web" / "static" / "index.html"
APP_JS_PATH = ROOT / "web" / "static" / "app.js"

RUN_SPECS: list[tuple[str, str, str, str]] = [
    ("42", "microsoft__qcodes-8039", "A4_full", "trajs_lit4arm_n28"),
    ("43", "celestoai__smolvm-172", "A4_full", "trajs_lit4arm_n28_seed43"),
    ("43", "nesquena__hermes-webui-2056", "A3_edit", "trajs_lit4arm_n28_seed43"),
]

VALID_PHASES = {
    "M2 Graph Search",
    "M3 Guarded Read",
    "M3 Compile Gate",
    "M3 Selector Defect",
    "Verification",
    "Termination",
}


def _load_csv_rows() -> dict[tuple[str, str, str], dict[str, str]]:
    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        return {(r["seed"], r["instance_id"], r["arm"]): r for r in csv.DictReader(fh)}


def _load_traj_steps(traj_path: Path) -> tuple[list[dict[str, Any]], Counter[str]]:
    traj = json.loads(traj_path.read_text(encoding="utf-8"))
    outputs = {
        m.get("tool_call_id"): m.get("content") or ""
        for m in traj["messages"]
        if m.get("role") == "tool"
    }
    tool_counts: Counter[str] = Counter()
    steps: list[dict[str, Any]] = []
    for msg in traj["messages"]:
        if msg.get("role") != "assistant":
            continue
        calls: list[dict[str, Any]] = []
        for tc in msg.get("tool_calls") or []:
            name = tc["function"]["name"]
            tool_counts[name] += 1
            raw_args = tc["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = {"raw": raw_args}
            calls.append(
                {
                    "tool": name,
                    "args": args,
                    "output": str(outputs.get(tc.get("id"), "")),
                }
            )
        steps.append(
            {
                "step": len(steps) + 1,
                "text": str(msg.get("content") or ""),
                "calls": calls,
            }
        )
    return steps, tool_counts


def test_trace_annotations_json_schema_and_keys() -> None:
    data = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    assert data["version"] == "final1-v2.4"
    expected_keys = {f"{seed}/{task}/{arm}" for seed, task, arm, _ in RUN_SPECS}
    assert set(data["runs"].keys()) == expected_keys
    for run_key, entry in data["runs"].items():
        assert entry["headline"], f"Missing headline for {run_key}"
        assert entry["final1_takeaway"], f"Missing final1_takeaway for {run_key}"
        assert isinstance(entry["tool_summary"], dict)
        assert entry["key_steps"], f"Missing key_steps for {run_key}"
        for step_k, step_meta in entry["key_steps"].items():
            assert step_k.isdigit() and int(step_k) >= 1
            assert step_meta["phase"] in VALID_PHASES
            assert step_meta["badge"]
            assert step_meta["note"]


@pytest.mark.parametrize(("seed", "task", "arm", "seed_dir"), RUN_SPECS)
def test_tool_summary_matches_eval_traj_and_csv(
    seed: str, task: str, arm: str, seed_dir: str
) -> None:
    annotations = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))["runs"]
    run_key = f"{seed}/{task}/{arm}"
    tool_summary = annotations[run_key]["tool_summary"]

    run_dir = ROOT / "benchmarks" / "results" / seed_dir / task
    ev = json.loads((run_dir / f"{arm}.eval.json").read_text(encoding="utf-8"))
    _, traj_counts = _load_traj_steps(run_dir / f"{arm}.traj.json")
    csv_row = _load_csv_rows()[(seed, task, arm)]

    assert tool_summary["bash"] == traj_counts["bash"] == int(csv_row["bash"])
    for rpc_tool, count in ev["tool_calls_by_name"].items():
        assert tool_summary[rpc_tool] == count == traj_counts[rpc_tool] == int(csv_row[rpc_tool])
    for tool_name, count in tool_summary.items():
        assert count == traj_counts[tool_name]


@pytest.mark.parametrize(("seed", "task", "arm", "seed_dir"), RUN_SPECS)
def test_key_steps_match_exact_trajectory_steps(
    seed: str, task: str, arm: str, seed_dir: str
) -> None:
    annotations = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))["runs"]
    run_key = f"{seed}/{task}/{arm}"
    key_steps = annotations[run_key]["key_steps"]

    run_dir = ROOT / "benchmarks" / "results" / seed_dir / task
    traj_steps, _ = _load_traj_steps(run_dir / f"{arm}.traj.json")
    api_steps = server.api_run({"seed": seed, "task": task, "configuration": arm})["steps"]
    assert len(api_steps) == len(traj_steps)

    for step_key, meta in key_steps.items():
        idx = int(step_key)
        assert 1 <= idx <= len(api_steps), f"{run_key} step {idx} out of range 1..{len(api_steps)}"
        assert api_steps[idx - 1]["step"] == idx

        raw_step = traj_steps[idx - 1]
        called_tools = [c["tool"] for c in raw_step["calls"]]
        outputs_joined = "\n".join(c["output"] for c in raw_step["calls"])
        note = meta["note"]
        phase = meta["phase"]
        assert called_tools, f"{run_key} step {idx} has no tool calls"

        for tool_name in ("readCode", "search_entity", "editCode", "bash"):
            if tool_name in note:
                assert tool_name in called_tools or tool_name in raw_step["text"], (
                    f"{run_key} step {idx}: note mentions {tool_name!r}, "
                    f"actual_calls={called_tools}"
                )

        if phase == "M3 Compile Gate":
            assert "editCode" in called_tools
            assert "Invalid syntax" in outputs_joined
        elif phase == "M3 Selector Defect":
            assert "editCode" in called_tools
            assert "Selector not found" in outputs_joined


def test_key_steps_exact_step_discriminators() -> None:
    """Pin each annotated step to exact ground-truth events (catches off-by-one shifts)."""
    step_expectations: dict[tuple[str, str, str, str], list[tuple[int, str, str, str]]] = {
        ("42", "microsoft__qcodes-8039", "A4_full", "trajs_lit4arm_n28"): [
            (1, "readCode", "attribute_helpers.py", "lines 1-186 of 186"),
            (2, "search_entity", "DelegateAttributes", "src/qcodes/station.py"),
            (5, "readCode", "test_delegate_attribues.py", "lines 1-182 of 182"),
            (7, "editCode", "__getattr__", "Invalid syntax"),
            (8, "readCode", "attribute_helpers.py", "lines 38-90 of 186"),
            (9, "bash", "object.__getattribute__", "SYNTAX_OK"),
            (16, "bash", "pytest tests/", "1346 passed"),
            (18, "bash", "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT", ""),
        ],
        ("43", "celestoai__smolvm-172", "A4_full", "trajs_lit4arm_n28_seed43"): [
            (4, "readCode", "src/smolvm/cli/main.py", "2069 lines, structural summary"),
            (16, "editCode", "SetupOptions", "Applied replace to SetupOptions"),
            (17, "editCode", "_add_ui_args", "Selector not found"),
            (45, "bash", "test_setup.py", "121 passed"),
            (50, "editCode", "packaged_asset_root", "Applied replace to packaged_asset_root"),
        ],
        ("43", "nesquena__hermes-webui-2056", "A3_edit", "trajs_lit4arm_n28_seed43"): [
            (3, "readCode", "_custom_slug_rest_looks_like_host_port", "lines 1444-1479"),
            (16, "editCode", "_custom_provider_slug_from_name", "Invalid syntax"),
            (18, "editCode", "_custom_provider_slug_from_name", "Applied replace"),
            (33, "editCode", "provider_hint = 'custom:'", "Selector not found"),
            (34, "bash", "sed -i", "provider_hint = _custom_provider_slug_from_name"),
            (50, "bash", "pytest", "57 passed"),
        ],
    }

    annotations = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))["runs"]
    for (seed, task, arm, seed_dir), checks in step_expectations.items():
        run_key = f"{seed}/{task}/{arm}"
        traj_steps, _ = _load_traj_steps(
            ROOT / "benchmarks" / "results" / seed_dir / task / f"{arm}.traj.json"
        )
        annotated_indices = sorted(int(k) for k in annotations[run_key]["key_steps"])
        expected_indices = sorted(c[0] for c in checks)
        assert annotated_indices == expected_indices

        for step_num, tool_name, arg_needle, out_needle in checks:
            step = traj_steps[step_num - 1]
            matching_calls = [
                c
                for c in step["calls"]
                if c["tool"] == tool_name
                and arg_needle in json.dumps(c["args"])
                and out_needle in c["output"]
            ]
            assert matching_calls, (
                f"{run_key} step {step_num} missing {tool_name}({arg_needle!r}) -> {out_needle!r}"
            )


def test_trace_annotations_md_matches_ground_truth_and_quarantine() -> None:
    md_text = ANNOTATIONS_MD_PATH.read_text(encoding="utf-8")
    json_text = ANNOTATIONS_PATH.read_text(encoding="utf-8")

    # Quarantine invariant (AGENTS.md §2)
    assert "defense/poc" not in md_text.lower()
    assert "defense\\poc" not in md_text.lower()
    assert "defense/poc" not in json_text.lower()
    assert "defense\\poc" not in json_text.lower()

    # Cross-check per-run metrics in trace_annotations.md against raw eval + CSV
    csv_rows = _load_csv_rows()
    for seed, task, arm, seed_dir in RUN_SPECS:
        ev = json.loads(
            (ROOT / "benchmarks" / "results" / seed_dir / task / f"{arm}.eval.json").read_text(
                encoding="utf-8"
            )
        )
        row = csv_rows[(seed, task, arm)]
        assert f"{seed}/{task}/{arm}" in md_text
        assert f"{ev['total_tokens']:,}" in md_text
        assert f"{ev['patch_bytes']:,}" in md_text
        assert f"{row['f2p_passed']}/{row['f2p_total']} F2P" in md_text
        assert f"{row['p2p_passed']}/{row['p2p_total']} P2P" in md_text
        assert str(ev["steps"]) in md_text
        if ev["graph_build_s"] > 0:
            assert f"{ev['graph_build_s']:.2f}" in md_text

    # Cross-check cited aggregate Final-1 metrics against final1_report_numbers.json
    report = json.loads(REPORT_NUMBERS_PATH.read_text(encoding="utf-8"))
    selector_not_found = report["guarded_editor"]["outcomes"]["selector_not_found"]
    edit_calls = report["guarded_editor"]["edit_calls"]
    limits_exceeded = report["termination"]["exit_status_counts"]["LimitsExceeded"]
    n_runs = report["protocol"]["n_runs"]
    changed_all = report["failure_analysis"]["failed_by_category"]["changed_all_needed_files"]
    missed_file = report["failure_analysis"]["failed_by_category"]["missed_a_needed_file"]

    assert selector_not_found == 127
    assert edit_calls == 385
    assert limits_exceeded == 139
    assert n_runs == 336
    assert changed_all == 87
    assert changed_all + missed_file == 104

    assert re.search(r"127[^0-9]+385|127\s*\(33\.0%\)", md_text)
    assert "19" in md_text
    assert "139/336" in md_text
    assert "87/104" in md_text
    assert "1/336" in md_text


def test_web_frontend_preserves_views_navigation_and_renders_annotations() -> None:
    html = INDEX_HTML_PATH.read_text(encoding="utf-8")
    js = APP_JS_PATH.read_text(encoding="utf-8")

    # Step 1-4 live views and recorded views remain intact in index.html
    for view_name in ("build", "find", "edit", "test", "runs", "results"):
        assert f'id="view-{view_name}"' in html
        assert f'data-view="{view_name}"' in html
    assert 'src="/static/app.js"' in html
    assert 'href="/static/app.css"' in html

    # ?show= URL navigation remains intact in app.js
    assert "openFromAddress" in js
    assert 'params.get("show")' in js
    assert "show(view)" in js

    # #view-runs renders data.annotation cleanly
    assert "data.annotation" in js
    assert "key_steps" in js
    assert "run-annotation" in js


def test_render_demo_video_derives_scene2_telemetry_from_traj_and_eval() -> None:
    """Regression test: terminal clip telemetry must come from traj+eval, not fake literals."""
    script_path = ROOT / "scripts" / "render_demo_video.py"
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))

    fns = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name in {"_load_qcodes_ground_truth", "_build_terminal_script"}
    }
    assert set(fns.keys()) == {"_load_qcodes_ground_truth", "_build_terminal_script"}

    load_consts = {
        n.value for n in ast.walk(fns["_load_qcodes_ground_truth"]) if isinstance(n, ast.Constant)
    }
    for key in ("messages", "tool_call_id", "search_entity", "editCode"):
        assert key in load_consts, f"_load_qcodes_ground_truth missing traj/eval key {key!r}"

    script_consts = {
        n.value for n in ast.walk(fns["_build_terminal_script"]) if isinstance(n, ast.Constant)
    }
    for key in ("graph_build_s", "total_tokens", "wall_time_s", "steps"):
        assert key in script_consts, f"_build_terminal_script missing derived field {key!r}"

    all_int_consts = {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, int)
        and not isinstance(n.value, bool)
    }
    forbidden_fake_tokens = {6840, 24120, 43600, 78900, 184200}
    assert all_int_consts.isdisjoint(forbidden_fake_tokens)
    for fake in forbidden_fake_tokens:
        assert str(fake) not in source

    qcodes_dir = ROOT / "benchmarks" / "results" / "trajs_lit4arm_n28" / "microsoft__qcodes-8039"
    traj = json.loads((qcodes_dir / "A4_full.traj.json").read_text(encoding="utf-8"))
    ev = json.loads((qcodes_dir / "A4_full.eval.json").read_text(encoding="utf-8"))

    cum_tokens_by_step: list[int] = []
    running = 0
    for msg in traj["messages"]:
        if msg.get("role") != "assistant":
            continue
        running += int(msg["extra"]["response"]["usage"]["total_tokens"])
        cum_tokens_by_step.append(running)

    assert len(cum_tokens_by_step) == 18
    assert running == ev["total_tokens"] == 212834

    target_steps = (1, 2, 5, 7, 9, 16, 18)
    actual_tuple = tuple(cum_tokens_by_step[s - 1] for s in target_steps)
    assert actual_tuple == (1330, 7418, 27799, 50967, 76230, 179349, 212834)
