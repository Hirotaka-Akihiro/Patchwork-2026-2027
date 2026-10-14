"""Pin-gated SWE-bench Pro corpus loader.

Implements the pre-registered mechanical pin precondition
(``docs/eval/preregistration-swebench-pro.md``, "Data pinning"): the raw
snapshot's sha256 is verified against the machine-readable pin block
*before* any row is read (hash-then-parse), and the Python-subset /
held-out / reserve counts are recomputed from the data and asserted equal
to the pin. Any unfilled, missing, or mismatched pin raises
:class:`PinError` — the loader refuses to execute, fail-loud.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


class PinError(Exception):
    """Fail-loud pin precondition violation (unfilled, missing, or mismatched)."""


@dataclass(frozen=True, slots=True)
class PinRecord:
    """Machine-readable pin: dataset identity, raw snapshot sha256, counts."""

    dataset_id: str
    revision: str
    raw_parquet_sha256: str
    python_subset: int
    held_out_qutebrowser: int
    reserve: int


@dataclass(frozen=True, slots=True)
class ProInstance:
    """One SWE-bench Pro instance, exactly as the loader exposes it."""

    instance_id: str
    repo: str
    base_commit: str
    problem_statement: str
    patch: str
    test_patch: str
    fail_to_pass: tuple[str, ...]
    repo_language: str


#: Version of the machine-readable pin block schema.
PIN_SCHEMA_VERSION = 1

# Fences may carry up to 2 spaces of indent (stays a markdown code fence inside
# an indented list item); the opening and closing fences match symmetrically.
_PIN_BLOCK_RE = re.compile(r"[ \t]{0,2}```json[ \t]*\r?\n(.*?)\r?\n[ \t]{0,2}```", re.DOTALL)
_PLACEHOLDER_MARKERS = ("placeholder", "pending", "tbd", "todo")

_REQUIRED_PIN_FIELDS: tuple[str, ...] = (
    "pin_schema",
    "dataset_id",
    "revision",
    "raw_parquet_sha256",
    "python_subset",
    "held_out_qutebrowser",
    "reserve",
)


def _extract_pin_block(doc_text: str) -> dict[str, Any]:
    """Return the parsed machine-readable pin block, or raise :class:`PinError`."""
    match = _PIN_BLOCK_RE.search(doc_text)
    if match is None:
        raise PinError(
            "pin unfilled — pre-registration forbids execution "
            "(no machine-readable pin block in pre-registration doc)"
        )
    try:
        block = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise PinError(
            f"pin unfilled — pre-registration forbids execution "
            f"(pin block is not valid JSON: {exc})"
        ) from exc
    if not isinstance(block, dict):
        raise PinError(
            "pin unfilled — pre-registration forbids execution (pin block is not a JSON object)"
        )
    missing = [f for f in _REQUIRED_PIN_FIELDS if f not in block]
    if missing:
        raise PinError(
            f"pin unfilled — pre-registration forbids execution "
            f"(missing pin fields: {', '.join(missing)})"
        )
    for field in _REQUIRED_PIN_FIELDS:
        value = block[field]
        if isinstance(value, str) and value.strip().lower() in _PLACEHOLDER_MARKERS:
            raise PinError(
                f"pin unfilled — pre-registration forbids execution "
                f"(field {field!r} holds placeholder {value!r})"
            )
    return block


def load_pin(doc_path: Path) -> PinRecord:
    """Parse the machine-readable pin block of a pre-registration document.

    Raises :class:`PinError` if the block is missing, malformed, or contains
    placeholder markers — the pre-registration forbids execution in that state.
    """
    block = _extract_pin_block(doc_path.read_text(encoding="utf-8"))
    if block["pin_schema"] != PIN_SCHEMA_VERSION:
        raise PinError(
            f"pin unfilled — pre-registration forbids execution "
            f"(pin_schema {block['pin_schema']!r} != {PIN_SCHEMA_VERSION})"
        )
    return PinRecord(
        dataset_id=block["dataset_id"],
        revision=block["revision"],
        raw_parquet_sha256=block["raw_parquet_sha256"],
        python_subset=int(block["python_subset"]),
        held_out_qutebrowser=int(block["held_out_qutebrowser"]),
        reserve=int(block["reserve"]),
    )


def _row_to_instance(row: dict[str, Any]) -> ProInstance:
    return ProInstance(
        instance_id=row["instance_id"],
        repo=row["repo"],
        base_commit=row["base_commit"],
        problem_statement=row["problem_statement"],
        patch=row["patch"],
        test_patch=row["test_patch"],
        fail_to_pass=tuple(row["fail_to_pass"]),
        repo_language=row["repo_language"],
    )


def load_corpus(raw_path: Path, pin: PinRecord) -> list[ProInstance]:
    """Load the Python subset of the pinned SWE-bench Pro raw snapshot.

    Hash-then-parse order: the raw file's sha256 is verified against the pin
    BEFORE any row is read. The Python-subset / held-out / reserve counts are
    recomputed from the data and asserted equal to the pin; any mismatch (or a
    sha mismatch) raises :class:`PinError`. Instances are returned sorted by
    ``instance_id`` for determinism.
    """
    raw_sha = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    if raw_sha != pin.raw_parquet_sha256:
        raise PinError(
            "pin mismatch — pre-registration forbids execution "
            f"(raw parquet sha256 {raw_sha} != pinned {pin.raw_parquet_sha256})"
        )

    # SHA verified; the parquet may now be read (any parse failure here is a
    # genuine I/O error, not a pin violation).
    rows = pq.read_table(raw_path).to_pylist()

    python_subset = [r for r in rows if r["repo_language"] == "python"]
    held_out = [r for r in python_subset if r["repo"] == "qutebrowser/qutebrowser"]
    reserve = len(python_subset) - len(held_out)

    counts = (
        ("python_subset", len(python_subset), pin.python_subset),
        ("held_out_qutebrowser", len(held_out), pin.held_out_qutebrowser),
        ("reserve", reserve, pin.reserve),
    )
    mismatches = [
        f"{name}: data {data_n} != pin {pin_n}" for name, data_n, pin_n in counts if data_n != pin_n
    ]
    if mismatches:
        raise PinError(
            "pin mismatch — pre-registration forbids execution "
            f"(count mismatch: {'; '.join(mismatches)})"
        )

    return sorted((_row_to_instance(r) for r in python_subset), key=lambda i: i.instance_id)
