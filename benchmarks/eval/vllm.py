"""vLLM client, prompt instruction composition, and mswea agent command builder."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import EvalHarnessError

DEFAULT_VLLM_BASE_URL = os.environ.get("VLLM_BASE_URL", "http://127.0.0.1:18020/v1")
DEFAULT_MODEL_NAME = os.environ.get("VLLM_MODEL_NAME", "qwen3.8-27b")


@dataclass(frozen=True)
class VllmChatResult:
    """Raw vLLM ``/v1/chat/completions`` response with exact usage telemetry."""

    content: str
    reasoning: str
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    total_tokens: int
    finish_reason: str | None
    wall_s: float
    request_metrics: dict[str, Any] = field(default_factory=dict)


def call_vllm_chat(
    messages: list[dict[str, str]],
    *,
    vllm_base_url: str = DEFAULT_VLLM_BASE_URL,
    model_name: str = DEFAULT_MODEL_NAME,
    temperature: float = 0.0,
    max_tokens: int = 32768,
    reasoning_effort: str = "medium",
    timeout_s: float = 420.0,
) -> VllmChatResult:
    """Call an OpenAI-compatible vLLM ``/chat/completions`` endpoint directly."""
    url = f"{vllm_base_url.rstrip('/')}/chat/completions"
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort and reasoning_effort != "default":
        payload["chat_template_kwargs"] = {"reasoning_effort": reasoning_effort}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise EvalHarnessError(f"vLLM HTTP {exc.code} from {url}: {body[:1000]}") from exc
    wall_s = round(time.monotonic() - t0, 6)

    choices = data.get("choices") or []
    choice0 = choices[0] if choices else {}
    msg = choice0.get("message") or {}
    usage = data.get("usage") or {}
    comp_details = usage.get("completion_tokens_details") or {}
    return VllmChatResult(
        content=str(msg.get("content") or ""),
        reasoning=str(msg.get("reasoning") or msg.get("reasoning_content") or ""),
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        reasoning_tokens=int(comp_details.get("reasoning_tokens") or 0),
        total_tokens=int(usage.get("total_tokens") or 0),
        finish_reason=choice0.get("finish_reason"),
        wall_s=wall_s,
        request_metrics=dict(data.get("metrics") or {}),
    )


def compose_instruction_for_arm(
    base_instruction_md: str,
    *,
    r1_context_block: str | None,
) -> str:
    """Append the ``R=1`` structural context block verbatim when provided."""
    if not r1_context_block:
        return base_instruction_md
    return f"{base_instruction_md}\n\n{r1_context_block}\n"


def _build_agent_cmd(
    *,
    mswea_python: Path,
    bridge: Path,
    image: str,
    instruction_file: Path,
    out_json: Path,
    vllm_base_url: str,
    model_name: str,
    step_limit: int,
    command_timeout_s: int,
    reasoning_effort: str,
    enable_m3: bool,
    m3_mode: str = "visible",
    trajectory_out: Path | None = None,
) -> list[str]:
    """Construct the ``benchmarks/mswea_bridge.py`` CLI command for any factorial arm.

    When ``trajectory_out`` is given, every turn, token, and tool observation of
    the arm is persisted to ``<trajectory-dir>/<instance_id>/<arm_name>.trajectory.json``
    by mini-swe-agent (``--trajectory-out`` -> ``agent_cfg["output_path"]``) for
    offline audit.
    """
    cmd = [
        str(mswea_python),
        str(bridge),
        "--image",
        image,
        "--instruction-file",
        str(instruction_file),
        "--out",
        str(out_json),
        "--vllm-base-url",
        vllm_base_url,
        "--model",
        model_name,
        "--step-limit",
        str(step_limit),
        "--command-timeout",
        str(command_timeout_s),
        "--reasoning-effort",
        reasoning_effort,
    ]
    if trajectory_out is not None:
        cmd.extend(["--trajectory-out", str(trajectory_out)])
    if enable_m3:
        cmd.append("--enable-m3")
        if m3_mode and m3_mode != "visible":
            cmd.extend(["--m3-mode", m3_mode])
    return cmd
