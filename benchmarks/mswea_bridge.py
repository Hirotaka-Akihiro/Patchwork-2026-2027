"""Standalone mini-swe-agent bridge executed inside ``/tmp/mswea-venv``.

Runs ``mini-swe-agent`` with ``DockerEnvironment`` (``--network none``,
``--memory 4g``) against a local OpenAI-compatible vLLM endpoint in either
baseline ``E=0`` mode (``sed``/``cat`` editing) or ``E=1`` mode (Patchwork
M1+M3 AST-scoped compile-gated editing over a host ``/pw`` RPC bridge), keeping
Patchwork's production wheel free of ``litellm`` / ``minisweagent`` dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_M3_EDIT_SECTION = """\
### Edit Python AST nodes with Patchwork M3:

Use `patchwork m3 mutate` for Python source edits so every edit is AST-scoped and compile-checked
before writing to disk (`sed`/`cat` remain available for non-Python edits if needed).

Available operations:
1. `replace_body`: replace the body statements of one function/method
   (target `path/to/file.py#Class.method`).
2. `insert_statement`: insert statement(s) at `--position before|after|body_start|body_end`.
3. `update_signature`: change one function's signature
   (`--position name|returns --source VAL`, or `--position parameters --new-name "p1, p2"`).
4. `remove_statement`: delete statement at `--index N` (0-based body index) or `--source "stmt"`.
5. `rebind_attribute`: rename symbol/attribute reference (`--old-name X --new-name Y`).
6. `replace_node`: replace an entire AST node (uniformly dedented from column 0).

```bash
# List top-level imports and AST node IDs in a Python file
patchwork m1 nodes path/to/file.py

# Replace one method body (surgical: the def line is kept)
patchwork m3 mutate path/to/file.py#Class.method --op replace_body <<'EOF'
return arg + 1
EOF

# Insert statement(s) at module or body start/end
patchwork m3 mutate path/to/file.py --op insert_statement --position body_start <<'EOF'
import os
EOF

# Replace an AST node
patchwork m3 mutate path/to/file.py#Class.method --op replace_node <<'EOF'
def method(self, arg):
    return arg + 1
EOF
```

Tool Usage Notes:
* Target the most specific AST operation available (e.g. prefer `replace_body` over `replace_node`).
* Keep edits localized to the targeted AST node to avoid unintended regressions in surrounding code.

"""

_M3_INVISIBLE_EDIT_SECTION = """\
### Edit Python files with Patchwork guarded edit:

Use `patchwork edit` for Python source edits (`sed`/`cat` remain available for non-Python edits
if needed). Every edit is checked in-memory by Python's syntax compiler before touching disk;
edits with syntax errors are rejected with diagnostics.

Usage:
```bash
# In-line string replacement (old string must be unique in file unless --all is passed)
patchwork edit path/to/file.py --old "old_code" --new "new_code" [--all]

# Multiline replacement via heredocs/files (recommended for indented or multi-line blocks)
cat <<'EOF' > /tmp/old.py
    def target(self):
        return 1
EOF
cat <<'EOF' > /tmp/new.py
    def target(self):
        return 2
EOF
patchwork edit path/to/file.py --old @/tmp/old.py --new @/tmp/new.py
```

Tool Usage Notes:
* Include enough unique surrounding lines in `--old` to avoid ambiguity (or pass `--all`).
* Maintain exact whitespace and indentation matching the surrounding module.
* Syntax and indentation are compiler-verified; invalid edits are rejected for adjustment.

"""


def build_m3_instance_template(base_template: str, *, mode: str = "visible") -> str:
    """Replace only the ``### Edit files with sed:`` section in ``mini.yaml``."""
    if mode == "none":
        return base_template
    start_marker = "### Edit files with sed:"
    end_marker = "### View file content:"
    try:
        start_idx = base_template.index(start_marker)
    except ValueError as exc:
        raise ValueError(f"missing expected marker {start_marker!r} in instance_template") from exc
    try:
        end_idx = base_template.index(end_marker, start_idx)
    except ValueError as exc:
        raise ValueError(f"missing expected marker {end_marker!r} in instance_template") from exc

    edit_section = _M3_INVISIBLE_EDIT_SECTION if mode == "invisible" else _M3_EDIT_SECTION
    return base_template[:start_idx] + edit_section + base_template[end_idx:]


def _extract_token_usage(messages: Sequence[dict[str, Any]]) -> tuple[int, int, int]:
    """Sum exact prompt, completion, and total tokens from LiteLLM response payloads."""
    prompt_total, completion_total, _reasoning_total, grand_total = _extract_token_details(messages)
    return prompt_total, completion_total, grand_total


def _extract_token_details(messages: Sequence[dict[str, Any]]) -> tuple[int, int, int, int]:
    """Sum prompt, completion, reasoning, and total tokens from LiteLLM response payloads."""
    prompt_total = 0
    completion_total = 0
    reasoning_total = 0
    grand_total = 0
    seen_ids: set[str] = set()

    for msg in messages:
        if msg.get("role") != "assistant":
            continue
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
    """Block until ``worker.ready`` appears or fail fast if the worker exits early."""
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
                f"M3 bridge worker exited early (rc={worker_proc.returncode}): {err_text.strip()}"
            )
        time.sleep(0.01)
    raise RuntimeError(f"M3 bridge worker did not become ready within {timeout_s:.1f}s")


def _shutdown_m3_worker(
    worker_proc: subprocess.Popen[str] | None,
    bridge_dir: Path | None,
) -> dict[str, Any] | None:
    """Signal worker shutdown, await clean exit, and load ``telemetry.json``."""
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


def run_bridge(args: argparse.Namespace) -> dict[str, Any]:
    os.environ["MSWEA_COST_TRACKING"] = "ignore_errors"

    import yaml  # type: ignore[import-not-found]
    from minisweagent.agents.default import DefaultAgent  # type: ignore[import-not-found]
    from minisweagent.config import get_config_path  # type: ignore[import-not-found]
    from minisweagent.environments.docker import DockerEnvironment  # type: ignore[import-not-found]
    from minisweagent.models.litellm_model import LitellmModel  # type: ignore[import-not-found]

    config = yaml.safe_load(get_config_path("mini").read_text(encoding="utf-8"))
    agent_cfg = dict(config.get("agent") or {})
    agent_cfg.pop("mode", None)
    agent_cfg["step_limit"] = args.step_limit
    agent_cfg["cost_limit"] = 0.0
    agent_cfg["wall_time_limit_seconds"] = args.wall_time_limit
    if args.trajectory_out is not None:
        agent_cfg["output_path"] = args.trajectory_out

    m3_mode = str(getattr(args, "m3_mode", "visible") or "visible")
    enable_m3 = bool(getattr(args, "enable_m3", False)) and (m3_mode != "none")
    if enable_m3:
        agent_cfg["instance_template"] = build_m3_instance_template(
            str(agent_cfg.get("instance_template") or ""), mode=m3_mode
        )

    env_cfg = dict(config.get("environment") or {})
    env_vars = dict(env_cfg.get("env") or {})
    env_vars["TMPDIR"] = "/tmp"

    model_cfg = dict(config.get("model") or {})
    model_kwargs = dict(model_cfg.get("model_kwargs") or {})
    extra_body: dict[str, Any] = {}
    if args.reasoning_effort and args.reasoning_effort != "default":
        extra_body["chat_template_kwargs"] = {"reasoning_effort": args.reasoning_effort}
    model_kwargs.update(
        {
            "custom_llm_provider": "openai",
            "api_base": args.vllm_base_url,
            "api_key": "EMPTY",
            "drop_params": True,
            "temperature": 0.0,
            "max_tokens": args.max_tokens,
        }
    )
    if extra_body:
        model_kwargs["extra_body"] = extra_body
    model_cfg["model_name"] = args.model
    model_cfg["cost_tracking"] = "ignore_errors"
    model_cfg["model_kwargs"] = model_kwargs

    instruction = args.instruction_file.read_text(encoding="utf-8")

    bridge_dir: Path | None = None
    worker_proc: subprocess.Popen[str] | None = None
    stderr_log_fh: Any = None
    env: Any = None
    m3_telemetry: dict[str, Any] | None = None
    run_args = ["--rm", "--network", "none", "--memory", "4g", "--cpus", "2"]

    try:
        if enable_m3:
            repo_root = Path(__file__).resolve().parents[1]
            venv_python = repo_root / ".venv" / "bin" / "python"
            if not venv_python.is_file():
                raise FileNotFoundError(f"Patchwork venv python not found: {venv_python}")

            bridge_parent = Path("/tmp") if Path("/tmp").is_dir() else Path(tempfile.gettempdir())
            bridge_dir = bridge_parent / f"pw-bridge-{uuid.uuid4().hex}"
            bridge_dir.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(bridge_dir, 0o777)
            except OSError:
                pass

            stderr_log_fh = (bridge_dir / "worker.stderr.log").open("w", encoding="utf-8")
            worker_proc = subprocess.Popen(
                [
                    str(venv_python),
                    "-m",
                    "benchmarks.m3_bridge",
                    "serve",
                    "--bridge-dir",
                    str(bridge_dir),
                ],
                cwd=str(repo_root),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=stderr_log_fh,
                text=True,
            )
            _wait_for_worker_ready(worker_proc, bridge_dir, timeout_s=10.0)

            subprocess.run(
                [
                    str(venv_python),
                    "-m",
                    "benchmarks.m3_bridge",
                    "write-cli",
                    "--out",
                    str(bridge_dir / "patchwork"),
                ],
                cwd=str(repo_root),
                check=True,
                capture_output=True,
                text=True,
                timeout=30.0,
            )

            run_args.extend(["-v", f"{bridge_dir}:/pw"])
            env_vars["PATCHWORK_BRIDGE_DIR"] = "/pw"
            env_vars["PATCHWORK_REPO_ROOT"] = "/app"

        env = DockerEnvironment(
            image=args.image,
            cwd="/",
            env=env_vars,
            timeout=args.command_timeout,
            run_args=run_args,
        )
        t0 = time.monotonic()
        probe = env.execute(
            {"command": "cd /app 2>/dev/null || cd /testbed 2>/dev/null || cd /; pwd"}
        )
        probe_lines = (probe.get("output") or "").strip().splitlines()
        repo_cwd = probe_lines[-1].strip() if probe_lines else "/app"
        if not repo_cwd.startswith("/"):
            repo_cwd = "/app"
        env.config.cwd = repo_cwd

        if enable_m3:
            env.config.env["PATCHWORK_BRIDGE_DIR"] = "/pw"
            env.config.env["PATCHWORK_REPO_ROOT"] = repo_cwd
            install_res = env.execute(
                {
                    "command": (
                        "cp /pw/patchwork /usr/local/bin/patchwork "
                        "&& chmod 755 /usr/local/bin/patchwork"
                    )
                }
            )
            if int(install_res.get("returncode", -1)) != 0:
                raise RuntimeError(
                    "failed to install /usr/local/bin/patchwork inside container: "
                    f"{install_res.get('output') or install_res}"
                )

        model = LitellmModel(**model_cfg)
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
        prompt_tok, completion_tok, reasoning_tok, total_tok = _extract_token_details(
            agent.messages
        )

        if enable_m3:
            m3_telemetry = _shutdown_m3_worker(worker_proc, bridge_dir)
            worker_proc = None

        return {
            "exit_status": result.get("exit_status"),
            "turns": int(agent.n_calls),
            "prompt_tokens": prompt_tok,
            "completion_tokens": completion_tok,
            "reasoning_tokens": reasoning_tok,
            "total_tokens": total_tok,
            "agent_wall_s": agent_wall_s,
            "repo_cwd": repo_cwd,
            "patch_diff": patch_diff,
            "m3_bridge_telemetry": m3_telemetry,
        }
    finally:
        if env is not None:
            env.cleanup()
        if worker_proc is not None:
            _shutdown_m3_worker(worker_proc, bridge_dir)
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
    parser.add_argument("--step-limit", type=int, default=30)
    parser.add_argument("--command-timeout", type=int, default=60)
    parser.add_argument("--wall-time-limit", type=int, default=1200)
    parser.add_argument("--max-tokens", type=int, default=32768)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--enable-m3", action="store_true", default=False)
    parser.add_argument(
        "--m3-mode",
        choices=["visible", "invisible", "none"],
        default="visible",
        help="M3 tool interface: visible AST surgery or invisible compile gate",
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
