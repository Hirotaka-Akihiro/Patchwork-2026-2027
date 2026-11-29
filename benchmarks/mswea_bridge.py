"""Dual-tool (``bash`` + ``str_replace_editor``) mini-swe-agent runner for SWE-bench evaluation.

Provides an identical tool schema, prompt contract, Docker environment, and host
RPC transport across both ``E=0`` (``literal``) and ``E=1`` (``structured``)
arms. In ``structured`` mode, CodeStruct AST/CST matching guards and pre-write
CPython compilation run invisibly inside ``str_replace_editor`` on the host
bridge, returning compiler diagnostics on rejection without exposing custom AST
DSLs to the model.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from jinja2 import StrictUndefined, Template

from benchmarks.bridge.container_client import write_container_client
from benchmarks.eval.rebench import (
    extract_bash_tracked_edits,
    extract_finish_length_hits,
)

__all__ = [
    "DUAL_TOOL_FORMAT_ERROR_TEMPLATE",
    "DUAL_TOOL_INSTANCE_TEMPLATE",
    "DUAL_TOOL_OBSERVATION_TEMPLATE",
    "DUAL_TOOL_SYSTEM_TEMPLATE",
    "EDIT_UNIT_TOOL",
    "READ_UNIT_TOOL",
    "STR_REPLACE_EDITOR_TOOL",
    "VISIBLE_FORMAT_ERROR_TEMPLATE",
    "VISIBLE_INSTANCE_TEMPLATE",
    "VISIBLE_SYSTEM_TEMPLATE",
    "build_dual_tool_templates",
    "build_parser",
    "build_visible_tool_templates",
    "extract_token_details",
    "main",
    "parse_dual_tool_actions",
    "run_bridge",
]

STR_REPLACE_EDITOR_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "str_replace_editor",
        "description": (
            "File viewing and editing tool.\n"
            "* `view`: Read a file with 1-indexed line numbers (use `view_range` for slices) "
            "or list a directory up to 2 levels deep.\n"
            "* `create`: Create a new file with `file_text` (fails if `path` already exists).\n"
            "* `str_replace`: Replace a unique exact `old_str` block in `path` with `new_str`.\n"
            "* `insert`: Insert `new_str` immediately after 0-indexed `insert_line` "
            "(use 0 to insert at the top of the file)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "enum": ["view", "create", "str_replace", "insert"],
                    "description": "Editor operation to perform.",
                },
                "path": {
                    "type": "string",
                    "description": (
                        "Path to file or directory (relative to repository root or absolute)."
                    ),
                },
                "file_text": {
                    "type": "string",
                    "description": "Required file content when `command` is `create`.",
                },
                "view_range": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": (
                        "Optional [start_line, end_line] 1-indexed inclusive line range for `view` "
                        "(use -1 for end_line to read through EOF)."
                    ),
                },
                "old_str": {
                    "type": "string",
                    "description": (
                        "Existing code block to replace when `command` is `str_replace` "
                        "(include enough surrounding lines to match uniquely)."
                    ),
                },
                "new_str": {
                    "type": "string",
                    "description": (
                        "Replacement text for `str_replace` (empty string to delete) or "
                        "inserted text for `insert`."
                    ),
                },
                "insert_line": {
                    "type": "integer",
                    "description": "0-indexed line number after which `insert` adds `new_str`.",
                },
            },
            "required": ["command", "path"],
        },
    },
}

READ_UNIT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "read_unit",
        "description": (
            "Structure-aware code reading tool.\n"
            "* Pass a directory `path` to list entries up to 2 levels deep.\n"
            "* Pass a file `path` without `selector` or `line_range` to read compact files "
            "(<= 400 lines) in full or inspect a structural outline of larger Python files.\n"
            "* Pass `selector` (e.g. `func`, `ClassName.method`, `CONSTANT`, or `__imports__`) "
            "to retrieve complete Python AST units with exact or fuzzy matching.\n"
            "* Pass `line_range` `[start_line, end_line]` for an explicit 1-indexed line slice."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Path to file or directory (relative to repository root or absolute)."
                    ),
                },
                "selector": {
                    "type": "string",
                    "description": (
                        "Optional Python AST entity name (`func`, `ClassName.method`, "
                        "`CONSTANT`, or `__imports__`)."
                    ),
                },
                "line_range": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": (
                        "Optional [start_line, end_line] 1-indexed inclusive line range "
                        "(use -1 for end_line to read through EOF)."
                    ),
                },
            },
            "required": ["path"],
        },
    },
}

EDIT_UNIT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "edit_unit",
        "description": (
            "Structure-aware AST editing tool with automatic indentation and pre-write syntax "
            "verification.\n"
            "* `replace`: Replace the full AST unit named by `selector` (signature + body) with "
            "`new_source`.\n"
            "* `replace_body`: Replace only the suite body inside `selector`, preserving signature "
            "and decorators.\n"
            "* `insert_before` / `insert_after`: Insert `new_source` immediately before or after "
            "`selector` at its scope indentation.\n"
            "* `append_member`: Append `new_source` inside the body of a class/function "
            "`selector`.\n"
            "* `remove`: Remove the AST unit named by `selector`.\n"
            "* `add_import`: Insert import statement(s) in `new_source` at module import scope.\n"
            "* `create`: Create a new file with `file_text` (fails if `path` already exists)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": [
                        "replace",
                        "replace_body",
                        "insert_before",
                        "insert_after",
                        "append_member",
                        "remove",
                        "add_import",
                        "create",
                    ],
                    "description": "AST or file operation to perform.",
                },
                "path": {
                    "type": "string",
                    "description": "Target Python or new file path.",
                },
                "selector": {
                    "type": "string",
                    "description": (
                        "Target AST entity selector (`ClassName.method`, `func`, `CONSTANT`) "
                        "required for entity operations."
                    ),
                },
                "new_source": {
                    "type": "string",
                    "description": (
                        "Replacement or inserted Python source code (auto-indented to match target "
                        "scope)."
                    ),
                },
                "file_text": {
                    "type": "string",
                    "description": "Required file content when `operation` is `create`.",
                },
            },
            "required": ["operation", "path"],
        },
    },
}

DUAL_TOOL_SYSTEM_TEMPLATE = (
    "You are an autonomous software engineer interacting with a computer environment via:\n"
    "1. `bash`: Execute shell commands for repository search, running tests, and submitting.\n"
    "2. `str_replace_editor`: View files/directories, create files, insert lines, or apply exact\n"
    "   string replacements.\n\n"
    "Think carefully before acting, inspect code before modifying it, verify changes with tests,\n"
    "and submit only clean source fixes."
)

DUAL_TOOL_INSTANCE_TEMPLATE = """\
{{task}}

<instructions>
## Workspace & Workflow Guidelines

- You are working inside the repository root inside a Linux container (`bash` commands run in a
  fresh subshell; prefix with `cd ...` if needed).
- Use `str_replace_editor` (`view`, `str_replace`, `insert`, `create`) to inspect and edit
  repository source files cleanly.
- Keep temporary reproduction scripts, debug logs, and scratch files under `/tmp/` so they do
  not pollute the repository `git diff`.
- Do NOT modify existing test suites, packaging metadata, or CI/config files unless specifically
  required by the issue.
- Do not leave edits in `git stash` or unapplied patches; keep intended fixes in the working tree.

## Recommended Workflow

1. Inspect the relevant source files (`str_replace_editor` `view` and `bash` search commands such
   as `grep`/`rg`/`find`).
2. Reproduce the reported issue using existing tests or a temporary script under `/tmp/`.
3. Apply focused fixes to the source code using `str_replace_editor`.
4. Re-run relevant tests and edge cases to verify correctness without regressions.
5. Check `git status` and `git diff` to confirm only intended source changes exist.

## Submission

When finished and verified, submit by running this exact standalone `bash` command (do not chain it
with other commands):

```bash
echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT
```

After executing that command, you cannot continue working on the task.
</instructions>"""

DUAL_TOOL_OBSERVATION_TEMPLATE = """\
{% if output.exception_info -%}
<exception>{{output.exception_info}}</exception>
{% endif -%}
<returncode>{{output.returncode}}</returncode>
{% if output.output | length < 12000 -%}
<output>
{{ output.output -}}
</output>
{%- else -%}
<warning>
The output was truncated ({{ output.output | length }} chars). Narrow line ranges or filter output.
</warning>
{%- set elided_chars = output.output | length - 12000 -%}
<output_head>
{{ output.output[:6000] }}
</output_head>
<elided_chars>
{{ elided_chars }} characters elided
</elided_chars>
<output_tail>
{{ output.output[-6000:] }}
</output_tail>
{%- endif -%}"""

DUAL_TOOL_FORMAT_ERROR_TEMPLATE = """\
{% if finish_reason is defined and (finish_reason == "length" or
   (finish_reason == "tool_calls" and not has_tool_calls)) -%}
Your previous response hit the output token limit (finish_reason={{ finish_reason }}) before
completing a tool call. Respond more concisely and emit a `bash` or `str_replace_editor` call.
{%- else -%}
Tool call error:

<error>
{{error}}
</error>

Valid tool calls:
- `bash`: `{"command": "..."}`
- `str_replace_editor`: `{"command": "view|create|str_replace|insert", "path": "...", ...}`

When finished, submit using standalone `bash`: `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`.
{%- endif %}"""


def build_dual_tool_templates() -> dict[str, str]:
    """Return identical literature-grounded prompt/observation templates for E=0 and E=1."""
    return {
        "system_template": DUAL_TOOL_SYSTEM_TEMPLATE,
        "instance_template": DUAL_TOOL_INSTANCE_TEMPLATE,
        "observation_template": DUAL_TOOL_OBSERVATION_TEMPLATE,
        "format_error_template": DUAL_TOOL_FORMAT_ERROR_TEMPLATE,
    }


VISIBLE_SYSTEM_TEMPLATE = (
    "You are an autonomous software engineer interacting with a computer environment via:\n"
    "1. `bash`: Execute shell commands for repository search, running tests, and submitting.\n"
    "2. `read_unit`: View directories, file outlines, line ranges, or named Python AST entities.\n"
    "3. `edit_unit`: Create files or apply syntax-validated AST edits (`replace`,\n"
    "   `replace_body`, `insert_before`, `insert_after`, `append_member`, `remove`,\n"
    "   `add_import`) by symbol name.\n\n"
    "Think carefully before acting, inspect code before modifying it, verify changes with tests,\n"
    "and submit only clean source fixes."
)

VISIBLE_INSTANCE_TEMPLATE = """\
{{task}}

<instructions>
## Workspace & Workflow Guidelines

- You are working inside the repository root inside a Linux container (`bash` commands run in a
  fresh subshell; prefix with `cd ...` if needed).
- Use `read_unit` and `edit_unit` to inspect and edit repository source files cleanly.
- Keep temporary reproduction scripts, debug logs, and scratch files under `/tmp/` so they do
  not pollute the repository `git diff`.
- Do NOT modify existing test suites, packaging metadata, or CI/config files unless specifically
  required by the issue.
- Do not leave edits in `git stash` or unapplied patches; keep intended fixes in the working tree.

## Recommended Workflow

1. Inspect the relevant source files (`read_unit` and `bash` search commands such as
   `grep`/`rg`/`find`).
2. Reproduce the reported issue using existing tests or a temporary script under `/tmp/`.
3. Apply focused fixes to the source code using `edit_unit`.
4. Re-run relevant tests and edge cases to verify correctness without regressions.
5. Check `git status` and `git diff` to confirm only intended source changes exist.

## Submission

When finished and verified, submit by running this exact standalone `bash` command (do not chain it
with other commands):

```bash
echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT
```

After executing that command, you cannot continue working on the task.
</instructions>"""

VISIBLE_FORMAT_ERROR_TEMPLATE = """\
{% if finish_reason is defined and (finish_reason == "length" or
   (finish_reason == "tool_calls" and not has_tool_calls)) -%}
Your previous response hit the output token limit (finish_reason={{ finish_reason }}) before
completing a tool call. Respond more concisely and emit a `bash`, `read_unit`, or `edit_unit` call.
{%- else -%}
Tool call error:

<error>
{{error}}
</error>

Valid tool calls:
- `bash`: `{"command": "..."}`
- `read_unit`: `{"path": "...", "selector": "..."}`
- `edit_unit`: `{"operation": "replace|replace_body|insert_before|...", "path": "...", ...}`

When finished, submit using standalone `bash`: `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`.
{%- endif %}"""


def build_visible_tool_templates() -> dict[str, str]:
    """Return symmetric CodeStruct prompt/observation templates for visible M3 arms."""
    return {
        "system_template": VISIBLE_SYSTEM_TEMPLATE,
        "instance_template": VISIBLE_INSTANCE_TEMPLATE,
        "observation_template": DUAL_TOOL_OBSERVATION_TEMPLATE,
        "format_error_template": VISIBLE_FORMAT_ERROR_TEMPLATE,
    }


def _validate_editor_args(args: dict[str, Any]) -> str:
    cmd = args.get("command")
    path = args.get("path")
    if cmd not in ("view", "create", "str_replace", "insert"):
        return (
            "Invalid or missing 'command' for str_replace_editor "
            "(expected 'view', 'create', 'str_replace', or 'insert')."
        )
    if not isinstance(path, str) or not path.strip():
        return "Missing non-empty 'path' argument for str_replace_editor."
    if cmd == "view" and args.get("view_range") is not None:
        vr = args["view_range"]
        if (
            not isinstance(vr, list)
            or len(vr) != 2
            or not all(isinstance(x, int) and not isinstance(x, bool) for x in vr)
        ):
            return "'view_range' must be a 2-element integer list [start_line, end_line]."
    if cmd == "create" and not isinstance(args.get("file_text"), str):
        return "Missing string 'file_text' argument for str_replace_editor command='create'."
    if cmd == "str_replace":
        if not isinstance(args.get("old_str"), str):
            return "Missing string 'old_str' argument for str_replace_editor command='str_replace'."
        if args.get("new_str") is not None and not isinstance(args.get("new_str"), str):
            return "'new_str' must be a string when provided."
    if cmd == "insert":
        line = args.get("insert_line")
        if not isinstance(line, int) or isinstance(line, bool):
            return "Missing integer 'insert_line' argument for str_replace_editor command='insert'."
        if not isinstance(args.get("new_str"), str):
            return "Missing string 'new_str' argument for str_replace_editor command='insert'."
    return ""


def _validate_read_unit_args(args: dict[str, Any]) -> str:
    path = args.get("path")
    if not isinstance(path, str) or not path.strip():
        return "Missing non-empty 'path' argument for read_unit."
    sel = args.get("selector")
    if sel is not None and not isinstance(sel, str):
        return "'selector' must be a string when provided."
    lr = args.get("line_range")
    if lr is not None:
        if (
            not isinstance(lr, list)
            or len(lr) != 2
            or not all(isinstance(x, int) and not isinstance(x, bool) for x in lr)
        ):
            return "'line_range' must be a 2-element integer list [start_line, end_line]."
    return ""


def _validate_edit_unit_args(args: dict[str, Any]) -> str:
    op = args.get("operation")
    valid_ops = (
        "replace",
        "replace_body",
        "insert_before",
        "insert_after",
        "append_member",
        "remove",
        "add_import",
        "create",
    )
    if op not in valid_ops:
        return f"Invalid or missing 'operation' for edit_unit (expected one of {list(valid_ops)})."
    path = args.get("path")
    if not isinstance(path, str) or not path.strip():
        return "Missing non-empty 'path' argument for edit_unit."
    if op == "create":
        if not isinstance(args.get("file_text"), str) and not isinstance(
            args.get("new_source"), str
        ):
            return "Missing string 'file_text' argument for edit_unit operation='create'."
        return ""
    if op == "add_import":
        if not isinstance(args.get("new_source"), str) or not args["new_source"].strip():
            return "Missing non-empty 'new_source' argument for edit_unit operation='add_import'."
        return ""
    sel = args.get("selector")
    if not isinstance(sel, str) or not sel.strip():
        return f"Missing non-empty 'selector' argument for edit_unit operation={op!r}."
    if op != "remove" and not isinstance(args.get("new_source"), str):
        return f"Missing string 'new_source' argument for edit_unit operation={op!r}."
    return ""


def parse_dual_tool_actions(
    tool_calls: Sequence[Any],
    *,
    format_error_template: str = DUAL_TOOL_FORMAT_ERROR_TEMPLATE,
    template_kwargs: dict[str, Any] | None = None,
    allowed_tools: Sequence[str] = ("bash", "str_replace_editor"),
) -> list[dict[str, Any]]:
    """Parse active tool calls or raise ``FormatError``."""
    from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

    extra_kw = template_kwargs or {}
    tmpl = Template(format_error_template, undefined=StrictUndefined)
    allowed_set = set(allowed_tools)
    expected_desc = ", ".join(repr(t) for t in allowed_tools)
    if not tool_calls:
        raise FormatError(
            {
                "role": "user",
                "content": tmpl.render(
                    error=f"No tool calls found in response. Expected one of: {expected_desc}.",
                    actions=[],
                    has_tool_calls=False,
                    **extra_kw,
                ),
                "extra": {"interrupt_type": "FormatError"},
            }
        )

    actions: list[dict[str, Any]] = []
    for tc in tool_calls:
        fn = tc.function
        name = str(fn.name or "")
        err = ""
        args: Any = {}
        try:
            args = json.loads(fn.arguments)
        except Exception as exc:
            err = f"Error parsing tool call arguments: {exc}."

        if not err and not isinstance(args, dict):
            err = f"Tool arguments must decode to a JSON object, got {type(args).__name__}."
        elif not err:
            if name not in allowed_set:
                err = f"Unknown tool {name!r}; expected one of: {expected_desc}."
            elif name == "bash":
                if not isinstance(args.get("command"), str):
                    err = "Missing string 'command' argument in bash tool call."
                else:
                    actions.append(
                        {"tool": "bash", "command": args["command"], "tool_call_id": tc.id}
                    )
            elif name == "str_replace_editor":
                err = _validate_editor_args(args)
                if not err:
                    actions.append(
                        {
                            "tool": "str_replace_editor",
                            "arguments": dict(args),
                            "tool_call_id": tc.id,
                        }
                    )
            elif name == "read_unit":
                err = _validate_read_unit_args(args)
                if not err:
                    actions.append(
                        {
                            "tool": "read_unit",
                            "arguments": dict(args),
                            "tool_call_id": tc.id,
                        }
                    )
            elif name == "edit_unit":
                err = _validate_edit_unit_args(args)
                if not err:
                    actions.append(
                        {
                            "tool": "edit_unit",
                            "arguments": dict(args),
                            "tool_call_id": tc.id,
                        }
                    )
            else:
                err = f"Unknown tool {name!r}; expected one of: {expected_desc}."

        if err:
            raise FormatError(
                {
                    "role": "user",
                    "content": tmpl.render(
                        actions=[],
                        error=err.strip(),
                        has_tool_calls=True,
                        **extra_kw,
                    ),
                    "extra": {"interrupt_type": "FormatError"},
                }
            )
    return actions


def extract_token_details(messages: Sequence[dict[str, Any]]) -> tuple[int, int, int, int]:
    """Sum prompt, completion, reasoning, and total tokens deduplicated by response ID.

    Reads ``extra["response"]`` from all message roles (including ``user``
    messages generated for ``FormatError`` retries) so billed tokens are never
    dropped.
    """
    prompt_total = 0
    completion_total = 0
    reasoning_total = 0
    grand_total = 0
    seen_ids: set[str] = set()
    for msg in messages:
        extra = msg.get("extra") or {}
        resp = extra.get("response")
        if not isinstance(resp, dict):
            continue
        resp_id = resp.get("id")
        if isinstance(resp_id, str) and resp_id:
            if resp_id in seen_ids:
                continue
            seen_ids.add(resp_id)
        usage = resp.get("usage")
        if not isinstance(usage, dict):
            continue
        prompt_total += int(usage.get("prompt_tokens") or 0)
        completion_total += int(usage.get("completion_tokens") or 0)
        comp_details = usage.get("completion_tokens_details") or {}
        if isinstance(comp_details, dict):
            reasoning_total += int(comp_details.get("reasoning_tokens") or 0)
        grand_total += int(usage.get("total_tokens") or 0)
    return prompt_total, completion_total, reasoning_total, grand_total


def _wait_for_worker_ready(
    worker_proc: subprocess.Popen[str],
    bridge_dir: Path,
    *,
    timeout_s: float = 10.0,
) -> None:
    ready_path = bridge_dir / "worker.ready"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if ready_path.is_file():
            return
        if worker_proc.poll() is not None:
            err_log = bridge_dir / "worker.stderr.log"
            err_text = (
                err_log.read_text(encoding="utf-8", errors="replace") if err_log.is_file() else ""
            )
            raise RuntimeError(
                f"Editor bridge worker exited early (rc={worker_proc.returncode}): "
                f"{err_text.strip()}"
            )
        time.sleep(0.01)
    raise RuntimeError(f"Editor bridge worker did not become ready within {timeout_s:.1f}s")


def _shutdown_worker(
    worker_proc: subprocess.Popen[str] | None,
    bridge_dir: Path | None,
) -> dict[str, Any] | None:
    if bridge_dir is None:
        return None
    if worker_proc is not None:
        try:
            (bridge_dir / "shutdown").write_text("1\n", encoding="utf-8")
        except OSError:
            pass
        try:
            worker_proc.wait(timeout=10.0)
        except subprocess.TimeoutExpired:
            worker_proc.terminate()
            try:
                worker_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                worker_proc.kill()
                worker_proc.wait(timeout=5.0)
    telemetry_path = bridge_dir / "telemetry.json"
    if telemetry_path.is_file():
        return dict(json.loads(telemetry_path.read_text(encoding="utf-8")))
    return None


def _build_dual_tool_classes(*, editor_mode: str = "structured") -> tuple[type[Any], type[Any]]:
    """Build ``DualToolLitellmModel`` and ``DualToolEnvironment`` dynamically."""
    import litellm  # type: ignore[import-not-found]
    from minisweagent.environments.docker import DockerEnvironment  # type: ignore[import-not-found]
    from minisweagent.models.litellm_model import LitellmModel  # type: ignore[import-not-found]
    from minisweagent.models.utils.actions_toolcall import (
        BASH_TOOL,  # type: ignore[import-not-found]
    )

    is_visible = editor_mode == "visible"
    tools_spec = (
        [BASH_TOOL, READ_UNIT_TOOL, EDIT_UNIT_TOOL]
        if is_visible
        else [BASH_TOOL, STR_REPLACE_EDITOR_TOOL]
    )
    allowed_tools: tuple[str, ...] = (
        ("bash", "read_unit", "edit_unit") if is_visible else ("bash", "str_replace_editor")
    )
    forwarded_tools = frozenset({"str_replace_editor", "read_unit", "edit_unit"})

    class DualToolLitellmModel(LitellmModel):  # type: ignore[misc]
        def _query(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
            try:
                return litellm.completion(
                    model=self.config.model_name,
                    messages=messages,
                    tools=tools_spec,
                    **(self.config.model_kwargs | kwargs),
                )
            except litellm.exceptions.AuthenticationError as exc:
                exc.message += " You can set your API key cleanly via vLLM / OpenAI env vars."
                raise exc

        def _parse_actions(self, response: Any) -> list[dict[str, Any]]:
            tool_calls = response.choices[0].message.tool_calls or []
            return parse_dual_tool_actions(
                tool_calls,
                format_error_template=self.config.format_error_template,
                template_kwargs={"finish_reason": response.choices[0].finish_reason},
                allowed_tools=allowed_tools,
            )

    class DualToolEnvironment(DockerEnvironment):  # type: ignore[misc]
        def execute(
            self, action: dict[str, Any], cwd: str = "", *, timeout: int | None = None
        ) -> dict[str, Any]:
            tool_name = str(action.get("tool") or "")
            if tool_name in forwarded_tools:
                encoded = base64.b64encode(json.dumps(action["arguments"]).encode("utf-8")).decode(
                    "ascii"
                )
                cmd = (
                    f"if command -v python3 >/dev/null 2>&1; then "
                    f"python3 /pw/editor_client.py --tool {tool_name} --payload-b64 '{encoded}'; "
                    f"else python /pw/editor_client.py --tool {tool_name} "
                    f"--payload-b64 '{encoded}'; fi"
                )
                return super().execute({"command": cmd}, cwd=cwd, timeout=timeout)
            return super().execute(action, cwd=cwd, timeout=timeout)

        def cleanup(self) -> None:
            cid = getattr(self, "container_id", None)
            if cid is not None:
                try:
                    subprocess.run(
                        [self.config.executable, "rm", "-f", cid],
                        capture_output=True,
                        timeout=30.0,
                        check=False,
                    )
                except OSError:
                    pass
                self.container_id = None

    return DualToolLitellmModel, DualToolEnvironment


def run_bridge(args: argparse.Namespace) -> dict[str, Any]:
    os.environ["MSWEA_COST_TRACKING"] = "ignore_errors"

    from minisweagent.agents.default import DefaultAgent  # type: ignore[import-not-found]

    editor_mode = str(getattr(args, "editor_mode", "structured") or "structured")
    if editor_mode not in ("literal", "structured", "visible"):
        raise ValueError(
            f"unsupported editor_mode {editor_mode!r}; "
            "expected 'literal', 'structured', or 'visible'"
        )
    DualToolLitellmModel, DualToolEnvironment = _build_dual_tool_classes(editor_mode=editor_mode)
    templates = (
        build_visible_tool_templates() if editor_mode == "visible" else build_dual_tool_templates()
    )

    agent_cfg: dict[str, Any] = {
        "system_template": templates["system_template"],
        "instance_template": templates["instance_template"],
        "step_limit": args.step_limit,
        "cost_limit": 0.0,
        "wall_time_limit_seconds": args.wall_time_limit,
    }
    if args.trajectory_out is not None:
        agent_cfg["output_path"] = args.trajectory_out

    model_kwargs: dict[str, Any] = {
        "custom_llm_provider": "openai",
        "api_base": args.vllm_base_url,
        "api_key": "EMPTY",
        "drop_params": True,
        "temperature": args.temperature,
        "top_p": args.top_p,
        "max_tokens": args.max_tokens,
    }
    if args.seed is not None and args.seed >= 0:
        model_kwargs["seed"] = int(args.seed)
    extra_body: dict[str, Any] = {}
    if args.top_k is not None and args.top_k > 0:
        extra_body["top_k"] = int(args.top_k)
    if args.reasoning_effort and args.reasoning_effort != "default":
        extra_body["chat_template_kwargs"] = {"reasoning_effort": args.reasoning_effort}
    if extra_body:
        model_kwargs["extra_body"] = extra_body

    model_cfg: dict[str, Any] = {
        "model_name": args.model,
        "cost_tracking": "ignore_errors",
        "observation_template": templates["observation_template"],
        "format_error_template": templates["format_error_template"],
        "model_kwargs": model_kwargs,
    }

    env_vars: dict[str, str] = {
        "PAGER": "cat",
        "MANPAGER": "cat",
        "LESS": "-R",
        "PIP_PROGRESS_BAR": "off",
        "TQDM_DISABLE": "1",
        "BASH_ENV": "/root/.bashrc",
        "TMPDIR": "/tmp",
    }

    instruction = args.instruction_file.read_text(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[1]

    bridge_dir: Path | None = None
    worker_proc: subprocess.Popen[str] | None = None
    stderr_log_fh: Any = None
    env: Any = None
    edit_telemetry: dict[str, Any] | None = None

    try:
        bridge_dir = Path(tempfile.mkdtemp(prefix=f"pw-bridge-{uuid.uuid4().hex[:8]}-"))
        write_container_client(bridge_dir / "editor_client.py")

        stderr_log_fh = (bridge_dir / "worker.stderr.log").open("w", encoding="utf-8")
        worker_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "benchmarks.m3_bridge",
                "serve",
                "--bridge-dir",
                str(bridge_dir),
                "--mode",
                editor_mode,
            ],
            cwd=str(repo_root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=stderr_log_fh,
            text=True,
        )
        _wait_for_worker_ready(worker_proc, bridge_dir, timeout_s=10.0)

        run_args = [
            "--rm",
            "--network",
            "none",
            "--memory",
            "4g",
            "--cpus",
            "2",
            "-v",
            f"{bridge_dir}:/pw",
        ]
        env_vars["PW_BRIDGE_DIR"] = "/pw"
        env_vars["PW_REPO_ROOT"] = "/app"

        env = DualToolEnvironment(
            image=args.image,
            cwd="/",
            env=env_vars,
            interpreter=["bash", "-c"],
            timeout=args.command_timeout,
            run_args=run_args,
        )
        t0 = time.monotonic()
        # Probe the repo root: search /repo, /testbed, /app for a .git dir first,
        # then any existing candidate dir, falling back to "/". The last line of
        # output is the single `pwd` of the resolved root, stable across
        # SWE-bench Pro (typically /app or /testbed) and SWE-rebench (typically
        # /repo or /testbed) images.
        probe = env.execute(
            {
                "command": (
                    'target=""; '
                    "for d in /repo /testbed /app; do "
                    'if [ -d "$d/.git" ]; then target="$d"; break; fi; done; '
                    'if [ -z "$target" ]; then '
                    "for d in /repo /testbed /app; do "
                    'if [ -d "$d" ]; then target="$d"; break; fi; done; '
                    "fi; "
                    'if [ -z "$target" ]; then target="/"; fi; '
                    'cd "$target" 2>/dev/null || cd /; pwd'
                )
            }
        )
        probe_lines = [ln.strip() for ln in (probe.get("output") or "").strip().splitlines()]
        repo_cwd = next((ln for ln in reversed(probe_lines) if ln), "/app")
        if not repo_cwd.startswith("/"):
            repo_cwd = "/app"
        env.config.cwd = repo_cwd
        env.config.env["PW_REPO_ROOT"] = repo_cwd

        model = DualToolLitellmModel(**model_cfg)
        agent = DefaultAgent(model, env, **agent_cfg)
        result = agent.run(instruction)
        agent_wall_s = round(time.monotonic() - t0, 6)

        diff_out = env.execute(
            {
                "command": (
                    "find . -name '__pycache__' -type d -prune -exec rm -rf {} + "
                    "2>/dev/null || true; "
                    "find . -name '*.pyc' -delete 2>/dev/null || true; "
                    "find . -name '*.pw.*.tmp' -delete 2>/dev/null || true; "
                    "rm -rf .pytest_cache 2>/dev/null || true; "
                    "git add -A >/dev/null 2>&1 || true; "
                    "git --no-pager diff --cached"
                )
            }
        )
        patch_diff = str(diff_out.get("output") or "")
        prompt_tok, completion_tok, reasoning_tok, total_tok = extract_token_details(agent.messages)

        # M4 telemetry: count assistant turns that hit the output token limit
        # and audit bash tool calls that write outside /tmp (provenance check
        # that edits flowed through the editor tool rather than ad-hoc shell).
        finish_length_hits = extract_finish_length_hits(agent.messages)
        bash_tracked_edits = extract_bash_tracked_edits(agent.messages)

        edit_telemetry = _shutdown_worker(worker_proc, bridge_dir)
        worker_proc = None

        return {
            "exit_status": result.get("exit_status"),
            "editor_mode": editor_mode,
            "turns": int(agent.n_calls),
            "prompt_tokens": prompt_tok,
            "completion_tokens": completion_tok,
            "reasoning_tokens": reasoning_tok,
            "total_tokens": total_tok,
            "agent_wall_s": agent_wall_s,
            "repo_cwd": repo_cwd,
            "patch_diff": patch_diff,
            "editor_telemetry": edit_telemetry,
            "finish_length_hits": finish_length_hits,
            "bash_tracked_edits": bash_tracked_edits,
        }
    finally:
        if env is not None:
            env.cleanup()
        if worker_proc is not None:
            _shutdown_worker(worker_proc, bridge_dir)
        if stderr_log_fh is not None:
            stderr_log_fh.close()
        if bridge_dir is not None:
            shutil.rmtree(bridge_dir, ignore_errors=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--instruction-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--trajectory-out", type=Path, default=None)
    parser.add_argument("--vllm-base-url", default="http://127.0.0.1:18020/v1")
    parser.add_argument("--model", default="qwen3.8-27b")
    parser.add_argument("--step-limit", type=int, default=45)
    parser.add_argument("--command-timeout", type=int, default=60)
    parser.add_argument("--wall-time-limit", type=int, default=1800)
    parser.add_argument("--max-tokens", type=int, default=16384)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument(
        "--temperature",
        type=float,
        default=1.0,
        help="Sampling temperature (dual-tool-v3 Qwen3.8 Thinking-Mode default 1.0)",
    )
    parser.add_argument(
        "--top-p",
        type=float,
        default=0.95,
        help="Sampling nucleus threshold (default 0.95)",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=20,
        help="Sampling top-k cutoff (default 20; 0 or negative disables)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Sampling seed (default 42; negative disables seeding)",
    )
    parser.add_argument(
        "--editor-mode",
        choices=("literal", "structured", "visible"),
        default="structured",
        help=(
            "Backend mode: 'literal' (E=0), 'structured' (E=1), or 'visible' (CodeStruct AST tools)"
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    payload = run_bridge(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
