"""Patchwork host bridge package: container CLI, node discovery, AST mutations, and RPC worker."""

from benchmarks.bridge.ast_mutations import apply_m3_invisible_edit, apply_m3_mutation
from benchmarks.bridge.container_cli import CONTAINER_CLI_SCRIPT, write_container_cli
from benchmarks.bridge.nodes import list_file_nodes, normalize_rel_path
from benchmarks.bridge.worker import PatchworkM3Worker

__all__ = [
    "CONTAINER_CLI_SCRIPT",
    "PatchworkM3Worker",
    "apply_m3_invisible_edit",
    "apply_m3_mutation",
    "list_file_nodes",
    "normalize_rel_path",
    "write_container_cli",
]
