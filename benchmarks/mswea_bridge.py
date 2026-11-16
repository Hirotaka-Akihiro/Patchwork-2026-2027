"""Standalone mini-swe-agent bridge executed inside ``/tmp/mswea-venv``.

Runs ``A1_react`` (``R=0, E=0, V=0``) using ``mini-swe-agent`` with
``DockerEnvironment`` (``--network none``, ``--memory 4g``) against a local
OpenAI-compatible vLLM endpoint, keeping Patchwork's production wheel free of
``litellm`` / ``minisweagent`` dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any


def _extract_token_usage(messages: Sequence[dict[str, Any]]) -> tuple[int, int, int]:
    """Sum exact prompt, completion, and total tokens from LiteLLM response payloads."""
    prompt_total = 0
    completion_total = 0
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
        grand_total += int(usage.get("total_tokens") or 0)
    return prompt_total, completion_total, grand_total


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

    env = DockerEnvironment(
        image=args.image,
        cwd="/",
        env=env_vars,
        timeout=args.command_timeout,
        run_args=["--rm", "--network", "none", "--memory", "4g", "--cpus", "2"],
    )
    t0 = time.monotonic()
    try:
        probe = env.execute(
            {"command": "cd /app 2>/dev/null || cd /testbed 2>/dev/null || cd /; pwd"}
        )
        repo_cwd = (probe.get("output") or "/app").strip().splitlines()[-1].strip() or "/app"
        env.config.cwd = repo_cwd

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
                    "rm -rf .pytest_cache 2>/dev/null || true; "
                    "git add -A >/dev/null 2>&1 || true; "
                    "git diff --cached"
                )
            }
        )
        patch_diff = str(diff_out.get("output") or "")
        prompt_tok, completion_tok, total_tok = _extract_token_usage(agent.messages)
        return {
            "exit_status": result.get("exit_status"),
            "turns": int(agent.n_calls),
            "prompt_tokens": prompt_tok,
            "completion_tokens": completion_tok,
            "total_tokens": total_tok,
            "agent_wall_s": agent_wall_s,
            "repo_cwd": repo_cwd,
            "patch_diff": patch_diff,
        }
    finally:
        env.cleanup()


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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    payload = run_bridge(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
