"""M2: issue-text → seed-node mapping.

Tokenizes free issue text into identifier tokens (splitting on
non-alphanumeric boundaries and camelCase / snake_case transitions) and
scores every graph node by token overlap with its name, qualified-name
parts, and docstring.

Scoring weights (per matched token, summed over the node's matched tokens):

* ``EXACT_NAME``  — the token equals the node's short name (the part after
  the last ``.`` / ``#``).
* ``QUALNAME_PART`` — the token equals a dotted part of the node's
  qualified name (but not the short name).
* ``DOCSTRING`` — the token appears in the node's docstring (but not in
  its name or qualified name).

Tokens that match no node are reported as *unresolved* so callers can
surface them (M2 acceptance: "unresolved seeds are reported, not
dropped"). No issue text is hardcoded; the mapping is purely a function of
the supplied text and graph.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from patchwork.m1_graph import Graph

# Per-token match weights, ordered strongest → weakest.
EXACT_NAME = 3.0
QUALNAME_PART = 2.0
DOCSTRING = 1.0

# Splits on any run of non-alphanumerics and on camelCase / snake_case
# boundaries, so ``parseJSON`` -> ``("parse", "json")`` and
# ``handle_401`` -> ``("handle", "401")``.
_TOKEN_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")


@dataclass(frozen=True)
class Seed:
    """A graph node selected as a retrieval seed, with its overlap score."""

    node_id: str
    score: float


@dataclass(frozen=True)
class SeedResult:
    """Scored seeds (descending) plus the tokens that matched no node."""

    seeds: list[Seed]
    unresolved: list[str]


def tokenize(text: str) -> list[str]:
    """Lowercase identifier tokens from free text, de-duplicated in order."""
    seen: set[str] = set()
    out: list[str] = []
    for m in _TOKEN_RE.finditer(text):
        tok = m.group(0).lower()
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _node_tokens(node) -> tuple[set[str], set[str], set[str]]:
    """Return (name_tokens, qualname_part_tokens, docstring_tokens).

    ``name_tokens`` is the short name (after the last ``.`` / ``#``) split
    into identifier tokens; ``qualname_part_tokens`` are the dotted parts of
    the full id; ``docstring_tokens`` come from the docstring.
    """
    short = node.id.split("#")[-1]
    name_part = short.split(".")[-1]
    name_tokens = set(tokenize(name_part))
    qual_parts = set()
    for piece in short.split("."):
        qual_parts.update(tokenize(piece))
    doc_tokens = set(tokenize(node.docstring)) if node.docstring else set()
    return name_tokens, qual_parts, doc_tokens


def map_seeds(graph: Graph, issue_text: str) -> SeedResult:
    """Map issue text to scored seed nodes over ``graph``.

    Returns a :class:`SeedResult` with seeds sorted by descending score
    (ties broken by node id) and the list of issue tokens that matched no
    node.
    """
    tokens = tokenize(issue_text)
    scores: dict[str, float] = {}
    matched: set[str] = set()
    for node in graph.nodes():
        name_tokens, qual_parts, doc_tokens = _node_tokens(node)
        score = 0.0
        for tok in tokens:
            if tok in name_tokens:
                score += EXACT_NAME
                matched.add(tok)
            elif tok in qual_parts:
                score += QUALNAME_PART
                matched.add(tok)
            elif tok in doc_tokens:
                score += DOCSTRING
                matched.add(tok)
        if score > 0.0:
            scores[node.id] = score
    seeds = [
        Seed(node_id, score)
        for node_id, score in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    unresolved = [tok for tok in tokens if tok not in matched]
    return SeedResult(seeds=seeds, unresolved=unresolved)
