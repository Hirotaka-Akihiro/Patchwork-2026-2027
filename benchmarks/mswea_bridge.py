"""4-arm mini-swe-agent runner for SWE-bench / SWE-rebench evaluation.

Clean, literature-faithful, prompt-neutral tool contract across four arms
(CodeStruct §4.3 / SWE-rebench §3.2 — zero arm-specific coaching, zero tool
advertising, one identical system + instance prompt for every arm):

* ``react``      — ``[bash]`` only (pure mini-swe-agent ReAct baseline).
* ``context``    — ``[bash, search_entity, traverse_graph]`` (M2 retrieval).
* ``codestruct`` — ``[bash, readCode, editCode]`` (CodeStruct ACL 2026 Alg. 1 & 2).
* ``full``       — ``[bash, search_entity, traverse_graph, readCode, editCode]``.

The host RPC bridge (``benchmarks.m3_bridge``) executes ``readCode``/``editCode``
via :mod:`patchwork.m3_editing.codestruct` and ``search_entity``/``traverse_graph``
via an :class:`patchwork.m2_retrieval.graph_tools.EntityIndex` built once from
``--repo-root``.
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
from benchmarks.bridge.worker import normalize_mode
from benchmarks.eval.rebench import (
    extract_bash_tracked_edits,
    extract_finish_length_hits,
)

__all__ = [
    "CANONICAL_MODES",
    "EDITCODE_TOOL",
    "MODE_ALIASES",
    "READCODE_TOOL",
    "SEARCH_ENTITY_TOOL",
    "TRAVERSE_GRAPH_TOOL",
    "UNIFIED_FORMAT_ERROR_TEMPLATE",
    "UNIFIED_INSTANCE_TEMPLATE",
    "UNIFIED_OBSERVATION_TEMPLATE",
    "UNIFIED_SYSTEM_TEMPLATE",
    "_executable_command",
    "build_unified_templates",
    "build_parser",
    "normalize_mode",
    "parse_tool_actions",
    "run_bridge",
]

#: The four canonical arms.
CANONICAL_MODES: tuple[str, ...] = ("react", "context", "codestruct", "full")

#: Legacy -> canonical alias map (kept so the frozen ``dual-tool`` harness —
#: which passes ``--editor-mode`` literal/structured/visible — still resolves).
MODE_ALIASES: dict[str, str] = {
    "react": "react",
    "context": "context",
    "codestruct": "codestruct",
    "full": "full",
    "literal": "react",
    "structured": "codestruct",
    "visible": "codestruct",
}

#: Tools advertised per canonical arm (in stable order).
_ARM_TOOLS: dict[str, tuple[str, ...]] = {
    "react": ("bash",),
    "context": ("bash", "search_entity", "traverse_graph"),
    "codestruct": ("bash", "readCode", "editCode"),
    "full": ("bash", "search_entity", "traverse_graph", "readCode", "editCode"),
}

# ---------------------------------------------------------------------------
# Neutral OpenAI tool JSON schemas (zero promotional language)
# ---------------------------------------------------------------------------

#: Upstream mini-swe-agent ``bash`` schema (mini-swe-agent ``BASH_TOOL``).
BASH_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Execute a bash command",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The bash command to execute"}
            },
            "required": ["command"],
        },
    },
}

SEARCH_ENTITY_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "search_entity",
        "description": "Search code entities by name or keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Entity name or keyword query."},
                "limit": {
                    "type": "integer",
                    "description": "Maximum results to return.",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    },
}

TRAVERSE_GRAPH_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "traverse_graph",
        "description": "Follow code relationships from a starting entity.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity": {"type": "string", "description": "Starting entity identifier."},
                "direction": {
                    "type": "string",
                    "enum": ["both", "forward", "backward"],
                    "default": "both",
                    "description": "Direction of traversal.",
                },
                "hops": {
                    "type": "integer",
                    "enum": [1, 2],
                    "default": 1,
                    "description": "Traversal depth.",
                },
                "relation_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional relation types to follow.",
                },
            },
            "required": ["entity"],
        },
    },
}

READCODE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "readCode",
        "description": "Read code from a file or directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File or directory path."},
                "selector": {"type": "string", "description": "Optional named symbol to read."},
                "start_line": {"type": "integer", "description": "Optional 1-based start line."},
                "end_line": {"type": "integer", "description": "Optional 1-based end line."},
            },
            "required": ["path"],
        },
    },
}

EDITCODE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "editCode",
        "description": "Modify code by name-matching a symbol.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Target file path."},
                "operation": {
                    "type": "string",
                    "enum": ["insert", "replace", "removal"],
                    "description": "Edit operation.",
                },
                "selector": {"type": "string", "description": "Target symbol to match."},
                "code": {
                    "type": "string",
                    "description": "New code (required for insert/replace).",
                },
            },
            "required": ["path", "operation", "selector"],
        },
    },
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "bash": BASH_TOOL,
    "search_entity": SEARCH_ENTITY_TOOL,
    "traverse_graph": TRAVERSE_GRAPH_TOOL,
    "readCode": READCODE_TOOL,
    "editCode": EDITCODE_TOOL,
}


def tools_for_mode(mode: str) -> list[dict[str, Any]]:
    """Return the ordered tool schemas for a canonical ``mode``."""
    canonical = normalize_mode(mode)
    if canonical is None:
        raise ValueError(f"unsupported mode {mode!r}; expected one of {list(CANONICAL_MODES)}")
    return [_TOOL_SCHEMAS[name] for name in _ARM_TOOLS[canonical]]


# ---------------------------------------------------------------------------
# Unified, arm-identical prompt templates
# ---------------------------------------------------------------------------

UNIFIED_SYSTEM_TEMPLATE = (
    "You are an autonomous software engineer solving a GitHub issue in a repository.\n"
    "Use the available tools to inspect the codebase, "
    "implement a fix, and verify it with tests.\n"
    "When your fix is complete and verified, "
    "run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` via bash."
)

UNIFIED_INSTANCE_TEMPLATE = (
    "Please solve the following issue:\n\n{{task}}\n\n"
    "Work directly in the repository root. Do not modify test files to bypass tests.\n"
    "When your fix is complete and verified, "
    "run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` via bash."
)

#: Upstream mini-swe-agent 10,000-char (5,000 head + 5,000 tail) truncation.
UNIFIED_OBSERVATION_TEMPLATE = """\
{% if output.exception_info -%}
<exception>{{output.exception_info}}</exception>
{% endif -%}
<returncode>{{output.returncode}}</returncode>
{% if output.output | length < 10000 -%}
<output>
{{ output.output -}}
</output>
{%- else -%}
<warning>
The output was truncated ({{ output.output | length }} chars).
</warning>
{%- set elided_chars = output.output | length - 10000 -%}
<output_head>
{{ output.output[:5000] }}
</output_head>
<elided_chars>
{{ elided_chars }} characters elided
</elided_chars>
<output_tail>
{{ output.output[-5000:] }}
</output_tail>
{%- endif -%}"""

UNIFIED_FORMAT_ERROR_TEMPLATE = (
    "Invalid tool call. Call one of the available tools with valid JSON arguments, "
    "or run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` via bash to submit."
)


def build_unified_templates() -> dict[str, str]:
    """Return the single identical prompt/observation template set for all arms."""
    return {
        "system_template": UNIFIED_SYSTEM_TEMPLATE,
        "instance_template": UNIFIED_INSTANCE_TEMPLATE,
        "observation_template": UNIFIED_OBSERVATION_TEMPLATE,
        "format_error_template": UNIFIED_FORMAT_ERROR_TEMPLATE,
    }


# ---------------------------------------------------------------------------
# Argument validation (neutral, per tool)
# ---------------------------------------------------------------------------


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _validate_tool_args(name: str, args: dict[str, Any]) -> str:
    """Return an empty string when ``args`` are valid for ``name``."""
    if name == "bash":
        return (
            ""
            if isinstance(args.get("command"), str) and args["command"]
            else ("Missing string 'command' argument for bash.")
        )

    if name == "search_entity":
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            return "Missing non-empty 'query' argument for search_entity."
        limit = args.get("limit")
        if limit is not None and not _is_int(limit):
            return "'limit' must be an integer for search_entity."
        return ""

    if name == "traverse_graph":
        entity = args.get("entity")
        if not isinstance(entity, str) or not entity.strip():
            return "Missing non-empty 'entity' argument for traverse_graph."
        direction = args.get("direction")
        if direction is not None and direction not in ("both", "forward", "backward"):
            return "'direction' must be one of ['both', 'forward', 'backward'] for traverse_graph."
        hops = args.get("hops")
        if hops is not None and hops not in (1, 2):
            return "'hops' must be 1 or 2 for traverse_graph."
        rt = args.get("relation_types")
        if rt is not None and (not isinstance(rt, list) or not all(isinstance(r, str) for r in rt)):
            return "'relation_types' must be a list of strings for traverse_graph."
        return ""

    if name == "readCode":
        path = args.get("path")
        if not isinstance(path, str) or not path.strip():
            return "Missing non-empty 'path' argument for readCode."
        for key in ("selector",):
            if args.get(key) is not None and not isinstance(args.get(key), str):
                return f"'{key}' must be a string for readCode."
        for key in ("start_line", "end_line"):
            if args.get(key) is not None and not _is_int(args.get(key)):
                return f"'{key}' must be an integer for readCode."
        return ""

    if name == "editCode":
        path = args.get("path")
        if not isinstance(path, str) or not path.strip():
            return "Missing non-empty 'path' argument for editCode."
        if args.get("operation") not in ("insert", "replace", "removal"):
            return "'operation' must be one of ['insert', 'replace', 'removal'] for editCode."
        selector = args.get("selector")
        if not isinstance(selector, str) or not selector.strip():
            return "Missing non-empty 'selector' argument for editCode."
        if args.get("code") is not None and not isinstance(args.get("code"), str):
            return "'code' must be a string for editCode."
        return ""

    return f"Unknown tool {name!r}."


def parse_tool_actions(
    tool_calls: Sequence[Any],
    *,
    format_error_template: str = UNIFIED_FORMAT_ERROR_TEMPLATE,
    template_kwargs: dict[str, Any] | None = None,
    allowed_tools: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Parse active tool calls or raise ``FormatError``.

    ``allowed_tools`` restricts the accepted tool names (defaults to all five).
    """
    from minisweagent.exceptions import FormatError  # type: ignore[import-not-found]

    extra_kw = template_kwargs or {}
    tmpl = Template(format_error_template, undefined=StrictUndefined)
    allowed_set = set(allowed_tools) if allowed_tools is not None else set(_TOOL_SCHEMAS)
    expected_desc = ", ".join(sorted(allowed_set))

    def _raise(error: str) -> None:
        raise FormatError(
            {
                "role": "user",
                "content": tmpl.render(
                    error=error,
                    actions=[],
                    has_tool_calls=True,
                    **extra_kw,
                ),
                "extra": {"interrupt_type": "FormatError"},
            }
        )

    if not tool_calls:
        _raise(f"No tool calls found in response. Expected one of: {expected_desc}.")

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
            else:
                err = _validate_tool_args(name, args)
        if err:
            _raise(err.strip())
        action: dict[str, Any] = {"tool": name, "arguments": dict(args), "tool_call_id": tc.id}
        if name == "bash":
            # mini-swe-agent's ``DockerEnvironment.execute`` (and the upstream
            # ``parse_toolcall_actions``) read the command from the TOP-LEVEL
            # ``"command"`` key, not from ``arguments``. Forward it explicitly
            # so the real command actually runs (a missing top-level ``command``
            # would silently execute ``bash -c ""`` and never reach
            # ``COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT``).
            action["command"] = args["command"]
        actions.append(action)
    return actions


def extract_token_details(messages: Sequence[dict[str, Any]]) -> tuple[int, int, int, int]:
    """Sum prompt, completion, reasoning, and total tokens deduplicated by response ID."""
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
    timeout_s: float = 180.0,
    stderr_fh: Any = None,
) -> None:
    """Wait until the bridge worker writes ``worker.ready``.

    The default 180.0s ceiling accommodates arms that build an M2 ``EntityIndex``
    from a real repository on startup (tree-sitter parsing over a WSL ``/mnt``
    mount can take well over a minute on large repos). If the worker exits
    early or never becomes ready, the captured worker stderr is included in the
    raised :class:`RuntimeError` so failures are always self-diagnosing.

    ``stderr_fh`` is the caller's open handle to the worker's stderr log; it is
    flushed before the log is read so any buffered content is included in the
    error message.
    """
    ready_path = bridge_dir / "worker.ready"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if ready_path.is_file():
            return
        if worker_proc.poll() is not None:
            if stderr_fh is not None:
                try:
                    stderr_fh.flush()
                except (OSError, ValueError):
                    pass
            err_log = bridge_dir / "worker.stderr.log"
            err_text = (
                err_log.read_text(encoding="utf-8", errors="replace") if err_log.is_file() else ""
            )
            raise RuntimeError(
                f"Bridge worker exited early (rc={worker_proc.returncode}): {err_text.strip()}"
            )
        time.sleep(0.01)
    if stderr_fh is not None:
        try:
            stderr_fh.flush()
        except (OSError, ValueError):
            pass
    err_log = bridge_dir / "worker.stderr.log"
    err_text = err_log.read_text(encoding="utf-8", errors="replace") if err_log.is_file() else ""
    raise RuntimeError(
        f"Bridge worker did not become ready within {timeout_s:.1f}s"
        f"{' — worker stderr: ' + err_text.strip() if err_text.strip() else ''}"
    )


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


def _executable_command(action: dict[str, Any], *, forwarded_tools: frozenset[str]) -> str:
    """Return the top-level ``command`` string ``DockerEnvironment.execute`` needs.

    mini-swe-agent's ``DockerEnvironment.execute(action)`` reads the command from
    the TOP-LEVEL ``action["command"]`` key (and runs it via
    ``<interpreter> <command>``); it knows nothing about the 4-arm ``tool`` /
    ``arguments`` envelope.  Two cases:

    * ``bash`` actions already carry a top-level ``command`` (set by
      :func:`parse_tool_actions`) and pass through unchanged.
    * every other 4-arm tool (``search_entity`` / ``traverse_graph`` / ``readCode`` /
      ``editCode``) is an RPC forwarded to the host worker through the container
      ``/pw/editor_client.py`` script, so the command is that client invocation
      with the base64-encoded tool payload; the tool's stdout is the agent's
      observation.
    """
    tool_name = str(action.get("tool") or "")
    if tool_name in forwarded_tools:
        encoded = base64.b64encode(json.dumps(action["arguments"]).encode("utf-8")).decode("ascii")
        return (
            f"if command -v python3 >/dev/null 2>&1; then "
            f"python3 /pw/editor_client.py --tool {tool_name} --payload-b64 '{encoded}'; "
            f"else python /pw/editor_client.py --tool {tool_name} "
            f"--payload-b64 '{encoded}'; fi"
        )
    # ``bash`` (and any action already carrying a top-level ``command``) passthrough.
    return str(action.get("command") or "")


def _build_tool_classes(mode: str) -> tuple[type[Any], type[Any]]:
    """Build ``ToolLitellmModel`` and ``ToolEnvironment`` for a canonical ``mode``."""
    import litellm  # type: ignore[import-not-found]
    from minisweagent.environments.docker import DockerEnvironment  # type: ignore[import-not-found]
    from minisweagent.models.litellm_model import LitellmModel  # type: ignore[import-not-found]

    canonical = normalize_mode(mode)
    assert canonical is not None
    tools_spec = tools_for_mode(canonical)
    allowed_tools = _ARM_TOOLS[canonical]
    forwarded_tools = frozenset(t for t in allowed_tools if t != "bash")

    class ToolLitellmModel(LitellmModel):  # type: ignore[misc]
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
            return parse_tool_actions(
                tool_calls,
                format_error_template=self.config.format_error_template,
                template_kwargs={"finish_reason": response.choices[0].finish_reason},
                allowed_tools=allowed_tools,
            )

    class ToolEnvironment(DockerEnvironment):  # type: ignore[misc]
        def execute(
            self, action: dict[str, Any], cwd: str = "", *, timeout: int | None = None
        ) -> dict[str, Any]:
            # Always hand ``DockerEnvironment.execute`` an action with a TOP-LEVEL
            # ``command`` key (matching its real signature). ``bash`` forwards its
            # real command verbatim; other 4-arm tools become an ``editor_client.py``
            # RPC so their stdout reaches the agent.
            return super().execute(
                {"command": _executable_command(action, forwarded_tools=forwarded_tools)},
                cwd=cwd,
                timeout=timeout,
            )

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

    return ToolLitellmModel, ToolEnvironment


def run_bridge(args: argparse.Namespace) -> dict[str, Any]:
    os.environ["MSWEA_COST_TRACKING"] = "ignore_errors"

    from minisweagent.agents.default import DefaultAgent  # type: ignore[import-not-found]

    raw_mode = str(getattr(args, "mode", None) or getattr(args, "editor_mode", "codestruct"))
    mode = normalize_mode(raw_mode)
    if mode is None:
        raise ValueError(
            f"unsupported mode {raw_mode!r}; expected one of {list(CANONICAL_MODES)}"
            f" (legacy aliases: {list(MODE_ALIASES)})"
        )

    ToolLitellmModel, ToolEnvironment = _build_tool_classes(mode)
    templates = build_unified_templates()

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

    # Host-side repo root for building the M2 EntityIndex (context/full arms).
    # These arms REQUIRE a valid host repo root: running without one would
    # silently serve ``search_entity``/``traverse_graph`` errors (repo_root=None),
    # so fail loudly instead of degrading.
    host_repo_root = Path(args.repo_root) if getattr(args, "repo_root", None) else None
    need_graph = mode in ("context", "full")
    if need_graph:
        if host_repo_root is None or not host_repo_root.is_dir():
            raise ValueError(
                f"mode {mode!r} requires a valid host-side --repo-root directory "
                f"for the M2 EntityIndex (got {host_repo_root!r}); "
                f"context/full arms cannot run without a repository index."
            )
        if not (host_repo_root / ".git").exists() and not any(host_repo_root.iterdir()):
            raise ValueError(f"host-side --repo-root is empty: {host_repo_root}")

    bridge_dir: Path | None = None
    worker_proc: subprocess.Popen[str] | None = None
    stderr_log_fh: Any = None
    env: Any = None
    edit_telemetry: dict[str, Any] | None = None

    try:
        bridge_dir = Path(tempfile.mkdtemp(prefix=f"pw-bridge-{uuid.uuid4().hex[:8]}-"))
        write_container_client(bridge_dir / "editor_client.py")

        stderr_log_fh = (bridge_dir / "worker.stderr.log").open("w", encoding="utf-8")
        worker_cmd = [
            sys.executable,
            "-m",
            "benchmarks.m3_bridge",
            "serve",
            "--bridge-dir",
            str(bridge_dir),
            "--mode",
            mode,
        ]
        if need_graph:
            worker_cmd += ["--repo-root", str(host_repo_root)]
        worker_proc = subprocess.Popen(
            worker_cmd,
            cwd=str(repo_root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=stderr_log_fh,
            text=True,
        )
        _wait_for_worker_ready(worker_proc, bridge_dir, stderr_fh=stderr_log_fh)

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

        env = ToolEnvironment(
            image=args.image,
            cwd="/",
            env=env_vars,
            interpreter=["bash", "-c"],
            timeout=args.command_timeout,
            run_args=run_args,
        )
        t0 = time.monotonic()
        # Probe the repo root (SWE-bench Pro: /app or /testbed; SWE-rebench: /repo).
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

        model = ToolLitellmModel(**model_cfg)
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

        finish_length_hits = extract_finish_length_hits(agent.messages)
        bash_tracked_edits = extract_bash_tracked_edits(agent.messages)

        edit_telemetry = _shutdown_worker(worker_proc, bridge_dir)
        worker_proc = None

        return {
            "exit_status": result.get("exit_status"),
            "mode": mode,
            "editor_mode": mode,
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
            try:
                stderr_log_fh.close()
            except OSError:
                pass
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
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help=(
            "Host-side repository root for building the M2 EntityIndex. "
            "REQUIRED for context/full arms (the bridge fails loudly otherwise)."
        ),
    )
    # Canonical arm selector.
    parser.add_argument(
        "--mode",
        choices=tuple(CANONICAL_MODES),
        default=None,
        help="Arm: react, context, codestruct, full.",
    )
    # Legacy alias (frozen dual-tool harness passes literal/structured/visible).
    parser.add_argument(
        "--editor-mode",
        choices=tuple(MODE_ALIASES),
        default=None,
        dest="editor_mode",
        help="Legacy arm alias (literal->react, structured/visible->codestruct).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # --mode wins over --editor-mode when both are supplied.
    if args.mode is None:
        args.mode = args.editor_mode
    payload = run_bridge(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
