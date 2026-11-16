"""Structured outcome model for Dockerized M3 sandbox test runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

SandboxStatus = Literal["passed", "failed", "timeout", "oom", "crash", "unavailable"]


@dataclass(frozen=True)
class SandboxOutcome:
    """Outcome of executing a test suite inside an isolated sandbox container."""

    status: SandboxStatus
    pass_count: int = 0
    fail_count: int = 0
    failure_summary: str = ""
    exit_code: int | None = None
    duration_s: float = 0.0
    stdout: str = ""
    stderr: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "pass_count": self.pass_count,
            "fail_count": self.fail_count,
            "failure_summary": self.failure_summary,
            "exit_code": self.exit_code,
            "duration_s": self.duration_s,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }
