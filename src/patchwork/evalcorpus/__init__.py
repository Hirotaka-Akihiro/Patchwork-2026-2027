"""Evaluation corpus infrastructure (SWE-bench Pro pin-gated loader).

Public API:

* :class:`ProInstance` — one SWE-bench Pro instance as exposed by the loader.
* :class:`PinRecord` — the machine-readable pin (dataset id, revision, raw
  parquet sha256, partition counts).
* :class:`PinError` — fail-loud pin precondition violation.
* :func:`load_pin` — parse the machine-readable pin block from the
  pre-registration document.
* :func:`load_corpus` — hash-then-parse corpus loader with count assertions.
"""

from .corpus import PinError, PinRecord, ProInstance, load_corpus, load_pin

__all__ = [
    "PinError",
    "PinRecord",
    "ProInstance",
    "load_corpus",
    "load_pin",
]
