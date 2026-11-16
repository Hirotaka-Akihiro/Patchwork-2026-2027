"""Module 3: node-level LibCST editing with a mandatory pre-write compile gate.

``mutate`` applies one :class:`EditInstruction` to the node addressed by an
M1 F6 :class:`~patchwork.m1_graph.graph.Span` (1-based line / 0-based
code-point column — SDS-DECISION-F6: M1 and LibCST share node identities and
translated source locations, not a single parse tree) and returns a
:class:`EditResult`. The candidate is always compile-gated with the CPython
standard library (:func:`compile_gate`) before any disk write, and the
edited node's F6 span is refreshed (``EditResult.post_span``) so edits chain.

Public API: :func:`mutate`, :func:`compile_gate`, :class:`EditInstruction`,
:class:`EditResult`, :class:`GateVerdict`, :class:`InsertPosition`,
:class:`TransformError`, :class:`TargetNotFoundError`,
:data:`DEFAULT_SANDBOX_IMAGE`, :class:`SandboxOutcome`,
:func:`ensure_sandbox_image`, :func:`is_docker_available`, :func:`run_sandbox`.
"""

from .compile_gate import GateVerdict, compile_gate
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
    "GateVerdict",
    "InsertPosition",
    "SandboxOutcome",
    "TargetNotFoundError",
    "TransformError",
    "compile_gate",
    "ensure_sandbox_image",
    "is_docker_available",
    "mutate",
    "run_sandbox",
]
