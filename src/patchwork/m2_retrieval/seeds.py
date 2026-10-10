"""M2: issue-text → seed-node mapping.

Extracts identifier tokens from free issue text (splitting on non-alphanumeric
boundaries and camelCase / snake_case transitions) and computes field-weighted
TF-IDF relevance scores over the M1 property graph nodes.

Theoretical Foundation
----------------------
* Term Specificity & Inverse Document Frequency:
  Spärck Jones, K. (1972). "A statistical interpretation of term specificity
  and its application in retrieval". Journal of Documentation, 28(1), 11–21.
  DOI: 10.1108/eb026526

Field weighting reflects document zones (short name, qualified name parts,
docstrings, and source body), prioritizing high-specificity identifier matches.
The two variable-length prose zones (docstring, source) are length-normalized
with the BM25F per-field form (Robertson, S., Zaragoza, H., & Taylor, M. (2004),
"Simple BM25 extension to multiple weighted fields", Proc. 13th ACM CIKM,
pp. 42-49, DOI: 10.1145/1031171.1031181) so that a giant node (e.g. a 141-token
docstring) cannot act as a lexical sponge: its per-field term weight is divided
by ``1 - b_f + b_f * (len_f / avg_len_f)``. The specific ``b_doc = b_source =
0.75`` value is the standard BM25 length-normalization default (Okapi
lineage), retained as a spec constant rather than a CIKM-2004 parameter.
Unresolved tokens (tokens matching no node) are reported for caller inspection.
Explicit identifier mentions (dotted paths, snake_case) are extracted as
candidate mention targets for reciprocal rank fusion.

Before tokenization, :func:`sanitize_issue_text` removes environment-diagnostics
boilerplate (``python -m requests.help`` JSON dumps, "System Information"
sections) and Python tracebacks. These blocks carry library-version and
platform tokens that are diagnostic metadata, not the bug's vocabulary, and
would otherwise create false lexical attractors. The removal is a scale-free,
weight-free text normalization (standard query boilerplate removal).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from patchwork.m1_graph import Graph

# Closed-class prose terms carrying little localization signal. Pre-registered
# spec constant, fixed before the E1 gate runs (issue #2 pre-registration,
# 2026-09-26); frozen -- retuning requires re-registration.
_STOP_WORDS = frozenset(
    "a an and are as at be been but by can could did do does for from has have if in into is "
    "it its may of on or our should so than that the their then there these they this to was "
    "were when where which while will with without would you your re s t".split()
)

# Regex matching explicit code identifiers (e.g., `requests.auth.HTTPDigestAuth`, `handle_401`).
_CODE_MENTION_RE = re.compile(
    r"(?<![\w])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|[A-Za-z]\w*_[A-Za-z_]\w*)(?![\w])"
)

# Splits on non-alphanumerics and on camelCase / snake_case boundaries.
_TOKEN_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")

# --- Query boilerplate sanitization -------------------------------------
#
# Issue trackers routinely append *environment-diagnostics* blocks
# (``python -m requests.help`` JSON dumps, "System Information" sections)
# and Python *exception tracebacks* to bug reports. These blocks carry
# library-version and platform tokens (``chardet``, ``urllib3``,
# ``implementation``, ``platform``, ...) that are diagnostic metadata, not
# the bug's vocabulary, and they create false lexical attractors (e.g.
# pulling a Content-Length bug toward ``help.py``). Removing them is
# standard query boilerplate removal: a scale-free, weight-free text
# normalization applied before tokenization.

# ATX markdown header, capturing the leading ``#`` run.
_HEADER_RE = re.compile(r"^\s*(#{1,6})\s+(.*)$")
# "System Information" / "System Info" section headers (any level).
_SYSTEM_INFO_HEADER_RE = re.compile(r"^\s*#{1,6}\s+system\s+info(?:rmation)?\b", re.IGNORECASE)
# The ``python -m <module>.help`` diagnostic command line. The pattern is
# structural (any dotted module ending in ``.help``) rather than a corpus-
# specific literal, so it generalizes across libraries without a blacklist.
_HELP_CMD_RE = re.compile(r"python\s+-m\s+[\w.]+\.help\b", re.IGNORECASE)
# Python traceback opener line.
_TRACEBACK_OPEN_RE = re.compile(r"^\s*Traceback \(most recent call last\):")

# Standard IR field weights across AST node document zones.
# Pre-registered spec constant, fixed before the E1 gate runs (issue #2
# pre-registration, 2026-09-26); frozen -- retuning requires re-registration.
WEIGHT_NAME = 3.0
WEIGHT_QUALNAME = 2.0
WEIGHT_DOCSTRING = 1.0
WEIGHT_SOURCE = 1.0
TITLE_MULTIPLIER = 1.5

# BM25F per-field length penalties (Robertson, S., Zaragoza, H., & Taylor, M.
# (2004), "Simple BM25 extension to multiple weighted fields", Proc. 13th ACM
# CIKM, pp. 42-49, DOI: 10.1145/1031171.1031181).
# B_NAME / B_QUAL: pre-registered spec constants, fixed before the E1 gate
# runs (issue #2 pre-registration, 2026-09-26); frozen -- retuning requires
# re-registration. Rationale: short identifier zones -- no length penalty.
# B_DOC / B_SOURCE: standard BM25 length-normalization default (Okapi
# lineage), retained as spec constants for the variable-length prose zones,
# so a giant node (e.g. a 141-token docstring) is penalized relative to the
# corpus average to stop it acting as a lexical sponge.
B_NAME = 0.0
B_QUAL = 0.0
B_DOC = 0.75
B_SOURCE = 0.75

# Backward-compatible aliases for public API
EXACT_NAME = WEIGHT_NAME
QUALNAME_PART = WEIGHT_QUALNAME
DOCSTRING = WEIGHT_DOCSTRING


@dataclass(frozen=True)
class Seed:
    """A graph node selected as a retrieval seed, with its lexical TF-IDF score."""

    node_id: str
    score: float


@dataclass(frozen=True)
class SeedResult:
    """Scored seeds (descending), unresolved tokens, and explicit code mentions."""

    seeds: list[Seed]
    unresolved: list[str]
    explicit_mentions: list[str] = field(default_factory=list)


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
    """Light identifier-oriented suffix normalization.

    Closed-class suffix-stripping heuristic; pre-registered spec constant,
    fixed before the E1 gate runs (issue #2 pre-registration, 2026-09-26);
    frozen -- retuning requires re-registration.
    """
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
    """Extract name, qualified-name, docstring, and source tokens."""
    short = node.id.split("#")[-1]
    name_part = short.split(".")[-1]
    name_tokens = set(tokenize(name_part))
    qual_parts = set()
    for piece in short.split("."):
        qual_parts.update(tokenize(piece))
    doc_tokens = set(tokenize(node.docstring)) if node.docstring else set()
    source_tokens = set(tokenize(node.source)) if node.source else set()
    return name_tokens, qual_parts, doc_tokens, source_tokens


def _bm25f_weight(weight: float, b: float, field_len: int, avg_len: float) -> float:
    """BM25F per-field length normalization (Robertson, Zaragoza, & Taylor,
    2004, Proc. 13th ACM CIKM, DOI: 10.1145/1031171.1031181).

    ``norm_tf = weight / (1 - b + b * (field_len / avg_len))``. With ``b = 0``
    the field is unpenalized (short identifier zones); with ``b > 0`` a field
    longer than the corpus average is penalized, so a giant docstring/source
    cannot act as a lexical sponge.
    """
    if b == 0.0:
        return weight
    ratio = field_len / avg_len if avg_len else 0.0
    return weight / (1.0 - b + b * ratio)


def sanitize_issue_text(text: str) -> str:
    """Remove environment-diagnostics and traceback boilerplate from issue text.

    This is a scale-free, weight-free text normalization applied *before*
    tokenization. It drops three classes of diagnostic noise that are
    metadata about the reporter's environment, not about the bug:

    1. **System-information sections** — any markdown section whose header
       matches ``System Information`` / ``System Info`` (e.g. the
       ``python -m requests.help`` JSON dump). The section runs from its
       header to the next header of equal-or-higher level, or to end of text.
    2. **The ``python -m requests.help`` command line** — removed wherever it
       appears, even outside a fenced block.
    3. **Python tracebacks** — from a ``Traceback (most recent call last):``
       opener to the next blank line that is followed by non-traceback prose,
       or to end of text.

    The function is purely structural (header levels, blank-line delimiters,
    the fixed command string); it introduces no tuned weights or magic
    constants. Text that contains none of these blocks is returned unchanged
    (modulo a trailing-newline trim), so clean issues are unaffected.
    """
    if not text:
        return text

    lines = text.splitlines()
    n = len(lines)
    keep = [True] * n

    # 1. System-information sections: drop from the header to the next
    #    header of equal-or-higher level (fewer or equal ``#``) or EOF.
    i = 0
    while i < n:
        m_head = _HEADER_RE.match(lines[i])
        if _SYSTEM_INFO_HEADER_RE.match(lines[i]) and m_head:
            level = len(m_head.group(1))
            j = i + 1
            while j < n:
                m = _HEADER_RE.match(lines[j])
                if m and len(m.group(1)) <= level:
                    break
                j += 1
            for k in range(i, j):
                keep[k] = False
            i = j
        else:
            i += 1

    # 2. The ``python -m requests.help`` command line, wherever it appears.
    for i in range(n):
        if _HELP_CMD_RE.search(lines[i]):
            keep[i] = False

    # 3. Python tracebacks: from the opener to the next blank line that is
    #    followed by non-traceback prose, or to EOF.
    i = 0
    while i < n:
        if _TRACEBACK_OPEN_RE.match(lines[i]):
            j = i + 1
            while j < n:
                if lines[j].strip() == "":
                    # A blank line ends the traceback only if the following
                    # line is not a continuation (indented) traceback frame.
                    if j + 1 >= n or not lines[j + 1].startswith((" ", "\t")):
                        break
                j += 1
            for k in range(i, j):
                keep[k] = False
            i = j
        else:
            i += 1

    out_lines = [line for line, k in zip(lines, keep, strict=True) if k]
    # Collapse runs of 3+ blank lines left by removals down to a single blank.
    cleaned: list[str] = []
    blank_run = 0
    for line in out_lines:
        if line.strip() == "":
            blank_run += 1
            if blank_run <= 1:
                cleaned.append(line)
        else:
            blank_run = 0
            cleaned.append(line)
    return "\n".join(cleaned).strip()


def map_seeds(graph: Graph, issue_text: str) -> SeedResult:
    """Map issue text to scored seed nodes over ``graph`` via field-weighted TF-IDF.

    Returns a :class:`SeedResult` with seeds sorted by descending score
    (ties broken by node id), unresolved issue tokens, and explicit code mentions.
    """
    # Strip environment-diagnostics / traceback boilerplate before any
    # tokenization so diagnostic metadata cannot create false attractors.
    sanitized = sanitize_issue_text(issue_text)
    all_tokens = tokenize(sanitized)
    tokens = [tok for tok in all_tokens if tok not in _STOP_WORDS]
    title = sanitized.splitlines()[0] if sanitized.splitlines() else sanitized
    title_tokens = set(tokenize(title)) - _STOP_WORDS
    explicit_mentions = [match.lower() for match in _CODE_MENTION_RE.findall(sanitized)]

    nodes = graph.nodes()
    features = {node.id: _node_tokens(node) for node in nodes}
    document_frequency: Counter[str] = Counter()
    for name_tokens, qual_parts, doc_tokens, source_tokens in features.values():
        document_frequency.update(name_tokens | qual_parts | doc_tokens | source_tokens)

    # BM25F: corpus-average field lengths (in tokens) for the two
    # variable-length prose zones. name/qual are short identifier zones and
    # carry no length penalty, so their averages are not needed.
    num_nodes = len(nodes)
    if num_nodes:
        avg_doc = sum(len(features[n.id][2]) for n in nodes) / num_nodes
        avg_source = sum(len(features[n.id][3]) for n in nodes) / num_nodes
    else:
        avg_doc = 0.0
        avg_source = 0.0

    scores: dict[str, float] = {}
    matched: set[str] = set()

    for node in nodes:
        name_tokens, qual_parts, doc_tokens, source_tokens = features[node.id]
        canonical_name = {_canonical(tok) for tok in name_tokens}
        canonical_qual = {_canonical(tok) for tok in qual_parts}
        canonical_doc = {_canonical(tok) for tok in doc_tokens}
        canonical_source = {_canonical(tok) for tok in source_tokens}

        # BM25F length-normalized field weights for this node's prose zones.
        doc_len = len(doc_tokens)
        source_len = len(source_tokens)
        w_doc = _bm25f_weight(WEIGHT_DOCSTRING, B_DOC, doc_len, avg_doc)
        w_source = _bm25f_weight(WEIGHT_SOURCE, B_SOURCE, source_len, avg_source)

        score = 0.0
        for tok in tokens:
            canonical = _canonical(tok)
            # Lucene-style smoothed IDF: ln(1 + N/(df+1)) (Lucene classic
            # similarity); term-specificity concept: Spärck Jones (1972),
            # DOI 10.1108/eb026526.
            idf = math.log(1.0 + num_nodes / (document_frequency[tok] + 1.0))
            q_weight = TITLE_MULTIPLIER if tok in title_tokens else 1.0

            tf = 0.0
            hit = False
            if canonical in canonical_name:
                tf += WEIGHT_NAME
                hit = True
            elif canonical in canonical_qual:
                tf += WEIGHT_QUALNAME
                hit = True
            elif canonical in canonical_doc:
                tf += w_doc
                hit = True
            elif canonical in canonical_source:
                tf += w_source
                hit = True

            if hit:
                matched.add(tok)
                score += tf * idf * q_weight

        # Check direct mention match
        short_name = node.id.split("#")[-1].lower()
        leaf_name = short_name.split(".")[-1]
        path_stem = PurePosixPath(node.span.path).stem.lower()
        for mention in explicit_mentions:
            mention_stem = mention.removesuffix(".py").split(".")[-1]
            if mention in (short_name, leaf_name) or mention_stem == path_stem:
                # Add base mention term to lexical score
                score += WEIGHT_NAME * math.log(1.0 + num_nodes)

        if score > 0.0:
            scores[node.id] = score

    seeds = [
        Seed(node_id, score)
        for node_id, score in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    unresolved = [tok for tok in tokens if tok not in matched]
    return SeedResult(seeds=seeds, unresolved=unresolved, explicit_mentions=explicit_mentions)
