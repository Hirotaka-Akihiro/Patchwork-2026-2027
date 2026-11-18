"""Shared atomic file I/O, UTF-8 BOM, and line-ending helpers for M3."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

UTF8_BOM = "\ufeff"
UTF8_BOM_BYTES = b"\xef\xbb\xbf"


def split_bom(text: str) -> tuple[bool, str]:
    """Return ``(has_bom, body_without_bom)``."""
    if text.startswith(UTF8_BOM):
        return True, text[1:]
    return False, text


def detect_newline(text: str) -> str:
    """Detect dominant line ending in ``text`` (``\\r\\n``, ``\\r``, or ``\\n``)."""
    if "\r\n" in text:
        return "\r\n"
    if "\r" in text and "\n" not in text:
        return "\r"
    return "\n"


def normalize_newlines(text: str, newline: str) -> str:
    """Normalize line endings in ``text`` to ``newline``."""
    unified = text.replace("\r\n", "\n").replace("\r", "\n")
    return unified if newline == "\n" else unified.replace("\n", newline)


def atomic_write_bytes(path: Path, payload: bytes) -> None:
    """Write ``payload`` to ``path`` atomically via a same-directory temp file.

    Resolves symlinks first so the target file is updated and the link itself
    is preserved. On any failure, removes the temporary file and leaves the
    original file bytes untouched.
    """
    real = path.resolve()
    real.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=real.parent, prefix=f".{real.name}.", suffix=".m3tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        if real.exists():
            os.chmod(tmp, real.stat().st_mode)
        os.replace(tmp, real)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
