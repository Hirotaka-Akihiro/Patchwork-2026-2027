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

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath

from patchwork.m1_graph import Graph

# Per-token match weights, ordered strongest → weakest.
EXACT_NAME = 3.0
QUALNAME_PART = 2.0
DOCSTRING = 1.0
SOURCE = 0.35
TITLE_BOOST = 2.5
EXPLICIT_SYMBOL_BOOST = 50.0
EXPLICIT_FILE_BOOST = 20.0
NAME_COVERAGE_BOOST = 10.0

# Closed-class prose terms carry little localization signal. They are not
# reported as unresolved because they are deliberately ignored, not unknown.
_STOP_WORDS = frozenset(
    "a an and are as at be been but by can could did do does for from has have if in into is "
    "it its may of on or our should so than that the their then there these they this to was "
    "were when where which while will with without would you your re s t".split()
)
_CODE_MENTION_RE = re.compile(
    r"(?<![\w])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|[A-Za-z]\w*_[A-Za-z_]\w*)(?![\w])"
)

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


def _canonical(token: str) -> str:
    """Light identifier-oriented normalization without a language stemmer."""
    if len(token) > 5 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 4 and token.endswith("ed"):
        return token[:-2]
    if len(token) > 4 and token.endswith("es"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s"):
        return token[:-1]
    return token


def _node_tokens(node) -> tuple[set[str], set[str], set[str], set[str]]:
    """Return name, qualified-name, docstring, and source tokens.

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
    source_tokens = set(tokenize(node.source)) if node.source else set()
    return name_tokens, qual_parts, doc_tokens, source_tokens


def map_seeds(graph: Graph, issue_text: str) -> SeedResult:
    """Map issue text to scored seed nodes over ``graph``.

    Returns a :class:`SeedResult` with seeds sorted by descending score
    (ties broken by node id) and the list of issue tokens that matched no
    node.
    """
    all_tokens = tokenize(issue_text)
    tokens = [token for token in all_tokens if token not in _STOP_WORDS]
    title = issue_text.splitlines()[0] if issue_text.splitlines() else issue_text
    title_tokens = set(tokenize(title)) - _STOP_WORDS
    explicit_mentions = {match.lower() for match in _CODE_MENTION_RE.findall(issue_text)}

    nodes = graph.nodes()
    features = {node.id: _node_tokens(node) for node in nodes}
    document_frequency: Counter[str] = Counter()
    for name_tokens, qual_parts, doc_tokens, source_tokens in features.values():
        document_frequency.update(name_tokens | qual_parts | doc_tokens | source_tokens)

    scores: dict[str, float] = {}
    matched: set[str] = set()
    for node in nodes:
        name_tokens, qual_parts, doc_tokens, source_tokens = features[node.id]
        canonical_name = {_canonical(token) for token in name_tokens}
        canonical_qual = {_canonical(token) for token in qual_parts}
        canonical_doc = {_canonical(token) for token in doc_tokens}
        canonical_source = {_canonical(token) for token in source_tokens}
        score = 0.0
        title_name_hits: set[str] = set()
        for tok in tokens:
            canonical = _canonical(tok)
            rarity = math.log((len(nodes) + 1) / (document_frequency[tok] + 1)) + 1.0
            query_weight = TITLE_BOOST if tok in title_tokens else 1.0
            if canonical in canonical_name:
                score += EXACT_NAME * rarity * query_weight
                matched.add(tok)
                if tok in title_tokens:
                    title_name_hits.add(canonical)
            elif canonical in canonical_qual:
                score += QUALNAME_PART * rarity * query_weight
                matched.add(tok)
            elif canonical in canonical_doc:
                score += DOCSTRING * rarity * query_weight
                matched.add(tok)
            elif canonical in canonical_source:
                score += SOURCE * rarity * query_weight
                matched.add(tok)

        # Matching multiple components of a compound identifier is much
        # stronger evidence than independent prose overlap. The quadratic
        # term rewards e.g. "proxy" + "header" -> proxy_headers.
        if title_name_hits:
            score += NAME_COVERAGE_BOOST * len(title_name_hits) ** 2
            if title_name_hits == canonical_name:
                score += NAME_COVERAGE_BOOST

        short_name = node.id.split("#")[-1].lower()
        leaf_name = short_name.split(".")[-1]
        path_stem = PurePosixPath(node.span.path).stem.lower()
        for mention in explicit_mentions:
            mention_stem = mention.removesuffix(".py").split(".")[-1]
            if mention in (short_name, leaf_name):
                score += EXPLICIT_SYMBOL_BOOST
            elif mention_stem == path_stem:
                score += EXPLICIT_FILE_BOOST
        if score > 0.0:
            scores[node.id] = score
    seeds = [
        Seed(node_id, score)
        for node_id, score in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    unresolved = [tok for tok in tokens if tok not in matched]
    return SeedResult(seeds=seeds, unresolved=unresolved)
