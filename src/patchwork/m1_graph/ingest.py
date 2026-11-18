"""M1: source-tree ingestion.

Walks a tree, filters files by registered language extension, and reads
them with encoding tolerance. Undecodable files are reported in
``IngestResult.skipped`` and never raise.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .language import language_for_extension

_ENCODINGS = ("utf-8", "utf-8-sig", "utf-16")
_SKIP_DIRS = {"venv", "node_modules", "__pycache__"}


@dataclass(frozen=True)
class IngestedFile:
    path: str  # repo-relative, posix separators
    language: str
    text: str
    encoding: str


@dataclass(frozen=True)
class SkippedFile:
    path: str
    reason: str


@dataclass
class IngestResult:
    files: list[IngestedFile] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)

    def read_text(self, path: str) -> str | None:
        for f in self.files:
            if f.path == path:
                return f.text
        return None


def _is_skipped(rel: Path) -> bool:
    return any(part.startswith(".") or part in _SKIP_DIRS for part in rel.parts)


def iter_source_files(root: Path) -> list[Path]:
    """All regular files under ``root`` with a registered language extension."""
    out: list[Path] = []
    for p in sorted(root.rglob("*")):
        try:
            is_reg = p.is_file()
        except OSError:
            continue
        if not is_reg or _is_skipped(p.relative_to(root)):
            continue
        if language_for_extension(p.suffix) is None:
            continue
        out.append(p)
    return out


def read_text_tolerant(path: Path) -> tuple[str, str] | None:
    """Decode ``path`` trying a strict encoding ladder; None if undecodable."""
    raw = path.read_bytes()
    for enc in _ENCODINGS:
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return None


def ingest(root: Path) -> IngestResult:
    """Ingest all source files under ``root``; never raises on bad files."""
    result = IngestResult()
    for p in iter_source_files(root):
        rel = p.relative_to(root).as_posix()
        try:
            decoded = read_text_tolerant(p)
        except OSError:
            result.skipped.append(SkippedFile(rel, "unreadable"))
            continue
        if decoded is None:
            result.skipped.append(SkippedFile(rel, "undecodable"))
            continue
        text, enc = decoded
        result.files.append(IngestedFile(rel, language_for_extension(p.suffix) or "", text, enc))
    return result
