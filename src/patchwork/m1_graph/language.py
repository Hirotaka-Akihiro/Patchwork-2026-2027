"""M1: language registry (v1: python via tree-sitter-python)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import tree_sitter
import tree_sitter_python


class LanguageError(KeyError):
    """Raised for unknown language names."""


@dataclass(frozen=True)
class LanguageSpec:
    name: str
    extensions: frozenset[str]
    _language_factory: Callable[[], tree_sitter.Language]


def _python_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_python.language())


_REGISTRY: dict[str, LanguageSpec] = {
    "python": LanguageSpec("python", frozenset({".py", ".pyi"}), _python_language),
}


def languages() -> list[str]:
    return sorted(_REGISTRY)


def spec_for(lang: str) -> LanguageSpec:
    try:
        return _REGISTRY[lang]
    except KeyError:
        known = ", ".join(languages())
        raise LanguageError(f"unknown language: {lang!r} (known: {known})") from None


def language_for_extension(ext: str) -> str | None:
    """Map a file extension (e.g. ``.py``) to a registered language name."""
    ext = ext.lower()
    for name, spec in _REGISTRY.items():
        if ext in spec.extensions:
            return name
    return None


def get_parser(lang: str) -> tree_sitter.Parser:
    """Return a tree-sitter parser for the registered language."""
    return tree_sitter.Parser(spec_for(lang)._language_factory())
