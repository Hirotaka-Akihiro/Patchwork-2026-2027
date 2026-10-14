"""Evaluation corpus infrastructure (SWE-bench Pro pin-gated loader + labels).

Public API:

* :class:`ProInstance` — one SWE-bench Pro instance as exposed by the loader.
* :class:`PinRecord` — the machine-readable pin (dataset id, revision, raw
  parquet sha256, partition counts).
* :class:`PinError` — fail-loud pin precondition violation.
* :func:`load_pin` — parse the machine-readable pin block from the
  pre-registration document.
* :func:`load_corpus` — hash-then-parse corpus loader with count assertions.
* :class:`PatchFileSet` — file-level classification of a parsed gold patch
  (modified / added / deleted / renamed_from).
* :class:`LabelRecord` — one instance's gold-file labels or exclusion entry
  (the published exclusion ledger).
* :func:`parse_patch_files` — parse a unified diff into a :class:`PatchFileSet`.
* :func:`is_test_file` — the frozen pre-registered test-file rule.
* :func:`is_eligible_gold` — the Addendum A gold-file eligibility rule
  (non-test AND ``.py``).
* :func:`build_labels` — per-instance label records with exclusions.
* :func:`write_labels_jsonl` — deterministic JSONL writer for label records.
* :func:`hunk_pre_ranges` — per-hunk pre-image line intervals of a parsed patch.
* :func:`extract_gold_functions` — M1-format function node ids whose spans
  intersect any pre-image interval (structural gold-function labels).
"""

from .corpus import PinError, PinRecord, ProInstance, load_corpus, load_pin
from .functions import extract_gold_functions, hunk_pre_ranges
from .labels import (
    LabelRecord,
    PatchFileSet,
    build_labels,
    is_eligible_gold,
    is_test_file,
    parse_patch_files,
    write_labels_jsonl,
)

__all__ = [
    "LabelRecord",
    "PatchFileSet",
    "PinError",
    "PinRecord",
    "ProInstance",
    "build_labels",
    "extract_gold_functions",
    "hunk_pre_ranges",
    "is_eligible_gold",
    "is_test_file",
    "load_corpus",
    "load_pin",
    "parse_patch_files",
    "write_labels_jsonl",
]
