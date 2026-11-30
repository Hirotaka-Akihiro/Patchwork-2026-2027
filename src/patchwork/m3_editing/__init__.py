"""Module 3: LibCST & structure-backed editing with a pre-write compile gate.

Exposes both node-level F6 transformations (:func:`mutate`) and the
structure-backed ``str_replace_editor`` interface (:func:`execute_editor_command`)
wired over CPython's pre-write :func:`compile_gate`, M1/F6 span tracking, and
Docker sandbox verification (:func:`run_sandbox`).
"""

from .codestruct import (
    CODESTRUCT_THRESHOLD_CHARS,
    CodeStructResult,
    edit_code,
    read_code,
)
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
from .visible import (
    EditUnitOp,
    VisibleToolResult,
    execute_edit_unit,
    execute_read_unit,
)

__all__ = [
    "CODESTRUCT_THRESHOLD_CHARS",
    "CodeStructResult",
    "DEFAULT_SANDBOX_IMAGE",
    "EditInstruction",
    "EditResult",
    "EditUnitOp",
    "EditorMode",
    "EditorResult",
    "GateVerdict",
    "InsertPosition",
    "SandboxOutcome",
    "TargetNotFoundError",
    "TransformError",
    "VisibleToolResult",
    "compile_gate",
    "edit_code",
    "ensure_sandbox_image",
    "execute_edit_unit",
    "execute_editor_command",
    "execute_read_unit",
    "is_docker_available",
    "mutate",
    "read_code",
    "run_sandbox",
]
