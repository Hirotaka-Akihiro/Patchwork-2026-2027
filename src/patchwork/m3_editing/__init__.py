"""Module 3: LibCST & structure-backed editing with a pre-write compile gate.

Exposes both node-level F6 transformations (:func:`mutate`) and the
structure-backed ``str_replace_editor`` interface (:func:`execute_editor_command`)
wired over CPython's pre-write :func:`compile_gate`, M1/F6 span tracking, and
Docker sandbox verification (:func:`run_sandbox`).
"""

from .compile_gate import GateVerdict, compile_gate
from .editor import EditorMode, EditorResult, execute_editor_command
from .sandbox import (
    DEFAULT_SANDBOX_IMAGE,
    SandboxOutcome,
    ensure_sandbox_image,
    is_docker_available,
    run_sandbox,
)
from .transform import (
    EditInstruction,
    EditResult,
    InsertPosition,
    TargetNotFoundError,
    TransformError,
    mutate,
)

__all__ = [
    "DEFAULT_SANDBOX_IMAGE",
    "EditInstruction",
    "EditResult",
    "EditorMode",
    "EditorResult",
    "GateVerdict",
    "InsertPosition",
    "SandboxOutcome",
    "TargetNotFoundError",
    "TransformError",
    "compile_gate",
    "ensure_sandbox_image",
    "execute_editor_command",
    "is_docker_available",
    "mutate",
    "run_sandbox",
]
