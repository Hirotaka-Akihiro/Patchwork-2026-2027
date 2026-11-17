"""M3 LibCST AST mutation execution and command construction."""

from __future__ import annotations

import difflib
import json
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import V2TaskBundle
from patchwork.m1_graph import Graph, Node, build_graph
from patchwork.m3_editing import (
    DEFAULT_SANDBOX_IMAGE,
    EditInstruction,
    TargetNotFoundError,
    TransformError,
    ensure_sandbox_image,
    is_docker_available,
    mutate,
)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def extract_edit_plan(raw_content: str) -> list[dict[str, Any]]:
    """Parse ``{"edits": [...]}`` (or bare JSON list) from an LLM response."""
    cleaned = _THINK_RE.sub("", raw_content).strip()
    if not cleaned:
        raise ValueError("empty model response (no JSON edit plan)")

    candidates: list[str] = []
    fenced = _FENCED_JSON_RE.findall(cleaned)
    candidates.extend(fenced)
    candidates.append(cleaned)

    decoder = json.JSONDecoder()
    for text in candidates:
        stripped = text.strip()
        for start_ch in ("{", "["):
            idx = stripped.find(start_ch)
            if idx == -1:
                continue
            try:
                obj, _ = decoder.raw_decode(stripped[idx:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and isinstance(obj.get("edits"), list):
                if all(isinstance(item, dict) for item in obj["edits"]):
                    return list(obj["edits"])
            if isinstance(obj, list) and all(isinstance(item, dict) for item in obj):
                return list(obj)
    raise ValueError(f"could not extract JSON edits list from response: {cleaned[:300]!r}")


def _build_m3_user_prompt(
    pr_description: str,
    context_text: str,
    nodes_meta: Sequence[dict[str, Any]],
) -> str:
    node_lines = "\n".join(
        f"- {n['node_id']} ({n['kind']} at {n['file_path']}:{n['start_line']}-{n['end_line']})"
        for n in nodes_meta
    )
    return (
        f"## Issue Description\n\n{pr_description}\n\n"
        f"## Available Target Node IDs (M2 Top-Ranked)\n\n{node_lines}\n\n"
        f"{context_text}\n"
        'Emit the JSON object `{"edits": [...]}` implementing the fix.'
    )


def _nodes_for_modified_file(work_tree: Path, rel_path: str) -> dict[str, Node]:
    """Re-parse a single modified ``.py`` file with M1 so subsequent M3 spans stay exact."""
    src_file = work_tree / rel_path
    with tempfile.TemporaryDirectory(prefix="pw-m1file-") as td:
        stage = Path(td)
        dest = stage / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest)
        sub_graph = build_graph(stage)
        return {node.id: node for node in sub_graph.nodes()}


def _compute_workspace_diff(orig_root: Path, mod_root: Path, rel_paths: Sequence[str]) -> str:
    chunks: list[str] = []
    for rel in sorted(set(rel_paths)):
        orig_file = orig_root / rel
        mod_file = mod_root / rel
        if not orig_file.is_file() or not mod_file.is_file():
            continue
        orig_text = orig_file.read_bytes().decode("utf-8", errors="replace")
        mod_text = mod_file.read_bytes().decode("utf-8", errors="replace")
        if orig_text == mod_text:
            continue
        diff_lines = list(
            difflib.unified_diff(
                orig_text.splitlines(keepends=True),
                mod_text.splitlines(keepends=True),
                fromfile=f"a/{rel}",
                tofile=f"b/{rel}",
            )
        )
        if diff_lines:
            chunks.append(f"diff --git a/{rel} b/{rel}\n" + "".join(diff_lines))
    return "".join(chunks)


def apply_edit_plan_with_m3(
    work_tree: Path,
    graph: Graph,
    edits: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Apply M3 ``EditInstruction`` list sequentially onto ``work_tree`` (``V=0``)."""
    file_node_cache: dict[str, dict[str, Node]] = {}
    touched_files: list[str] = []
    outcomes: list[dict[str, Any]] = []

    for idx, raw_edit in enumerate(edits):
        node_id = str(raw_edit.get("node_id") or "").strip()
        op = str(raw_edit.get("op") or "").strip()
        record: dict[str, Any] = {
            "edit_index": idx,
            "node_id": node_id,
            "op": op,
            "instruction": {
                "position": raw_edit.get("position"),
                "old_name": raw_edit.get("old_name"),
                "new_name": raw_edit.get("new_name"),
                "index": raw_edit.get("index"),
                "source": raw_edit.get("source"),
            },
            "status": "pending",
            "changed": False,
            "applied": False,
            "gate_verdict": None,
            "error": None,
        }
        if not node_id or "#" not in node_id:
            record["status"] = "unknown_node_id"
            record["error"] = f"invalid or empty node_id: {node_id!r}"
            outcomes.append(record)
            continue

        rel_path = node_id.split("#", 1)[0]
        target_node: Node | None = None
        if rel_path in file_node_cache:
            target_node = file_node_cache[rel_path].get(node_id)
        elif graph.has_node(node_id):
            target_node = graph.node(node_id)

        if target_node is None:
            record["status"] = "unknown_node_id"
            record["error"] = f"node_id not found in graph: {node_id}"
            outcomes.append(record)
            continue

        file_path = work_tree / target_node.span.path
        if not file_path.is_file():
            record["status"] = "target_not_found"
            record["error"] = f"target file missing: {target_node.span.path}"
            outcomes.append(record)
            continue

        raw_index = raw_edit.get("index")
        parsed_index: int | None = None
        if raw_index is not None:
            if isinstance(raw_index, int) and not isinstance(raw_index, bool):
                parsed_index = raw_index
            else:
                record["status"] = "transform_error"
                record["error"] = f"index must be an int or null, got {raw_index!r}"
                outcomes.append(record)
                continue

        instruction = EditInstruction(
            op=op,
            source=raw_edit.get("source"),
            position=raw_edit.get("position"),
            old_name=raw_edit.get("old_name"),
            new_name=raw_edit.get("new_name"),
            index=parsed_index,
        )
        try:
            res = mutate(file_path, target_node.span, instruction, write=True)
        except TargetNotFoundError as exc:
            record["status"] = "target_not_found"
            record["error"] = str(exc)
            outcomes.append(record)
            continue
        except (TransformError, OSError, UnicodeDecodeError) as exc:
            record["status"] = "transform_error"
            record["error"] = str(exc)
            outcomes.append(record)
            continue

        record["gate_verdict"] = res.gate_verdict.to_dict()
        record["applied"] = res.applied
        record["changed"] = res.changed
        if res.gate_verdict.rejected:
            record["status"] = "gate_rejected"
            record["error"] = res.gate_verdict.reason
        else:
            record["status"] = "applied" if res.changed else "noop"
            if res.changed:
                touched_files.append(target_node.span.path)
                file_node_cache[target_node.span.path] = _nodes_for_modified_file(
                    work_tree, target_node.span.path
                )
        outcomes.append(record)

    return outcomes, touched_files


def build_container_m3_command(
    sample_edit: dict[str, Any] | None, io_dir: Path | None = None
) -> str:
    """Build the shell command invoking ``patchwork m3 mutate`` inside the sandbox."""
    if not (sample_edit and sample_edit.get("node_id") and sample_edit.get("op")):
        return "patchwork m3 mutate --help >/dev/null && echo 'm3_cli: help_ok'"

    node_id = str(sample_edit["node_id"])
    rel_file = node_id.split("#", 1)[0]
    op = str(sample_edit["op"])
    parts: list[str] = [
        "patchwork",
        "m3",
        "mutate",
        f"/tmp/workspace/{rel_file}",
        "/issue_ro/issue.txt",
        "--graph",
        "/tmp/graph.json",
        "--node-id",
        node_id,
        "--op",
        op,
        "--write",
    ]
    source_sentinel = "__PW_SOURCE_FILE_REF__"
    if sample_edit.get("source") is not None:
        if io_dir is not None:
            (io_dir / "source.txt").write_text(str(sample_edit["source"]), encoding="utf-8")
        parts.extend(["--source", source_sentinel])
    if sample_edit.get("position") is not None:
        parts.extend(["--position", str(sample_edit["position"])])
    if sample_edit.get("old_name") is not None:
        parts.extend(["--old-name", str(sample_edit["old_name"])])
    if sample_edit.get("new_name") is not None:
        parts.extend(["--new-name", str(sample_edit["new_name"])])
    if sample_edit.get("index") is not None:
        parts.extend(["--index", str(sample_edit["index"])])
    return " ".join(
        '"$(cat /issue_ro/source.txt)"' if part == source_sentinel else shlex.quote(part)
        for part in parts
    )


def verify_patchwork_container(
    bundle: V2TaskBundle,
    *,
    sample_edit: dict[str, Any] | None = None,
    image: str = DEFAULT_SANDBOX_IMAGE,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    timeout_s: float = 180.0,
) -> dict[str, Any]:
    """Verify M1 -> M2 -> M3 CLI execution inside ``patchwork-sandbox:final1``."""
    available, detail = is_docker_available()
    if not available:
        return {"status": "unavailable", "detail": detail}
    ok_img, img_msg = ensure_sandbox_image(image)
    if not ok_img:
        return {"status": "unavailable", "detail": img_msg}

    docker_bin = shutil.which("docker") or "docker"
    cname = f"patchwork-cli-{uuid.uuid4().hex[:12]}"

    with tempfile.TemporaryDirectory(prefix="pw-cli-sbx-") as td:
        io_dir = Path(td)
        (io_dir / "issue.txt").write_text(bundle.pr_description + "\n", encoding="utf-8")
        m3_cmd = build_container_m3_command(sample_edit, io_dir=io_dir)

        container_script = (
            "set -eu\n"
            "rm -rf /tmp/workspace\n"
            "mkdir -p /tmp/workspace\n"
            "cp -a /src_ro/. /tmp/workspace/\n"
            "echo '=== STEP 1: M1 ==='\n"
            "patchwork m1 build /tmp/workspace --out /tmp/graph.json --report /tmp/report.json\n"
            "echo '=== STEP 2: M2 ==='\n"
            "patchwork m2 rank /issue_ro/issue.txt --graph /tmp/graph.json --top-k 15\n"
            "echo '=== STEP 3: M3 ==='\n"
            f"{m3_cmd}\n"
        )
        cmd = [
            docker_bin,
            "run",
            "--rm",
            "--name",
            cname,
            "--network",
            "none",
            "--memory",
            memory_limit,
            "--cpus",
            str(cpus),
            "-e",
            "TMPDIR=/tmp",
            "-v",
            f"{bundle.workspace_dir.resolve()}:/src_ro:ro",
            "-v",
            f"{io_dir.resolve()}:/issue_ro:ro",
            image,
            "/bin/sh",
            "-c",
            container_script,
        ]
        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            subprocess.run([docker_bin, "rm", "-f", cname], capture_output=True, check=False)
            return {
                "status": "timeout",
                "image": image,
                "wall_s": round(time.monotonic() - t0, 3),
            }

        wall_s = round(time.monotonic() - t0, 3)
        img_insp = subprocess.run(
            [docker_bin, "image", "inspect", image, "--format", "{{.Size}}"],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        size_bytes = int(img_insp.stdout.strip()) if img_insp.stdout.strip().isdigit() else None
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode,
            "image": image,
            "image_size_bytes": size_bytes,
            "wall_s": wall_s,
            "stdout_tail": proc.stdout[-3000:],
            "stderr_tail": proc.stderr[-1000:],
        }
