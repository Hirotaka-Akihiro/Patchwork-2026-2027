"""M2: issue-text → seed-node mapping.

Extracts identifier tokens from free issue text (splitting on non-alphanumeric
boundaries and camelCase / snake_case transitions) and computes field-weighted
binary-TF IDF relevance scores with BM25F prose-zone length normalization over
the M1 property graph nodes.

Theoretical Foundation
----------------------
* Term Specificity & Inverse Document Frequency:
  Spärck Jones, K. (1972). "A statistical interpretation of term specificity
  and its application in retrieval". Journal of Documentation, 28(1), 11–21.
  DOI: 10.1108/eb026526

Field weighting reflects document zones (short name, qualified name parts,
docstrings, and source body) using binary per-zone term presence (``WEIGHT_*``)
rather than multi-count TF. The two variable-length prose zones (docstring,
source) are length-normalized with BM25F per-field normalization (Robertson,
Zaragoza, & Taylor, 2004, Proc. 13th ACM CIKM, pp. 42–49,
DOI: 10.1145/1031171.1031181) with ``b_doc = b_source = 0.75``.

Before tokenization, :func:`sanitize_issue_text` drops environment-diagnostics
metadata ("System Information" sections, ``python -m <mod>.help`` lines) and
Python tracebacks while preserving markdown fence integrity.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from patchwork.m1_graph import Graph

# Closed-class prose terms carrying little localization signal. Frozen spec
# constant: retuning requires a fresh E1 pre-registration.
_STOP_WORDS = frozenset(
    "a an and are as at be been but by can could did do does for from has have if in into is "
    "it its may of on or our should so than that the their then there these they this to was "
    "were when where which while will with without would you your re s t".split()
)

# Regex matching explicit code identifiers (e.g., `requests.auth.HTTPDigestAuth`, `handle_401`).
_CODE_MENTION_RE = re.compile(
    r"(?<![\w])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|[A-Za-z]\w*_[A-Za-z_]\w*)(?![\w])"
)
_URL_RE = re.compile(r"https?://\S+")

# Splits on non-alphanumerics and on camelCase / snake_case boundaries.
_TOKEN_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")

# --- Query boilerplate sanitization -------------------------------------
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADER_RE = re.compile(r"^\s*(#{1,6})\s+(.*)$")
_SYSTEM_INFO_HEADER_RE = re.compile(r"^\s*#{1,6}\s+system\s+info(?:rmation)?\b", re.IGNORECASE)
_HELP_CMD_RE = re.compile(r"python\s+-m\s+[\w.]+\.help\b", re.IGNORECASE)
_TRACEBACK_OPEN_RE = re.compile(r"^\s*Traceback \(most recent call last\):")

# Standard IR field weights across AST node document zones. Frozen spec
# constants: retuning requires a fresh E1 pre-registration.
WEIGHT_NAME = 3.0
WEIGHT_QUALNAME = 2.0
WEIGHT_DOCSTRING = 1.0
WEIGHT_SOURCE = 1.0
TITLE_MULTIPLIER = 1.5

# BM25F per-field length penalties (Robertson, S., Zaragoza, H., & Taylor, M.
# (2004), "Simple BM25 extension to multiple weighted fields", Proc. 13th ACM
# CIKM, pp. 42-49, DOI: 10.1145/1031171.1031181).
# B_NAME / B_QUAL: frozen spec constants (no length penalty on the short
# identifier zones); retuning requires a fresh E1 pre-registration.
# B_DOC / B_SOURCE: standard BM25 length-normalization default (Okapi
# lineage), retained as spec constants for the variable-length prose zones,
# so a giant node (e.g. a 141-token docstring) is penalized relative to the
# corpus average to stop it acting as a lexical sponge.
B_NAME = 0.0
B_QUAL = 0.0
B_DOC = 0.75
B_SOURCE = 0.75


@dataclass(frozen=True)
class Seed:
    """A graph node selected as a retrieval seed, with its lexical score."""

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

    Closed-class suffix-stripping heuristic; frozen spec constant, so retuning
    requires a fresh E1 pre-registration.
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

    # Track fenced code blocks so `# comment` inside a fence never closes a
    # System Info section, and tracebacks inside fences preserve the closing fence.
    fence_char_at: list[str | None] = [None] * n
    active_fence: str | None = None
    for idx, line in enumerate(lines):
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if active_fence is None:
                active_fence = marker
                fence_char_at[idx] = active_fence
            elif marker[0] == active_fence[0]:
                fence_char_at[idx] = active_fence
                active_fence = None
            else:
                fence_char_at[idx] = active_fence
        else:
            fence_char_at[idx] = active_fence

    # 1. System-information sections: drop from the header to the next
    #    outside-fence header of equal-or-higher level (fewer or equal ``#``) or EOF.
    i = 0
    while i < n:
        m_head = _HEADER_RE.match(lines[i]) if fence_char_at[i] is None else None
        if m_head and _SYSTEM_INFO_HEADER_RE.match(lines[i]):
            level = len(m_head.group(1))
            j = i + 1
            while j < n:
                if fence_char_at[j] is None:
                    m = _HEADER_RE.match(lines[j])
                    if m and len(m.group(1)) <= level:
                        break
                j += 1
            for k in range(i, j):
                keep[k] = False
            i = j
        else:
            i += 1

    # 2. The ``python -m <module>.help`` command line, wherever it appears.
    for i in range(n):
        if _HELP_CMD_RE.search(lines[i]):
            keep[i] = False

    # 3. Python tracebacks: drop from the opener to the next blank line
    #    followed by non-indented prose, or before a closing code fence.
    i = 0
    while i < n:
        if _TRACEBACK_OPEN_RE.match(lines[i]):
            opener_fence = fence_char_at[i]
            j = i + 1
            while j < n:
                if opener_fence is not None and _FENCE_RE.match(lines[j]):
                    break
                if lines[j].strip() == "":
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
    """Map issue text to scored seed nodes via field-weighted binary-TF IDF + BM25F.

    Constants (``WEIGHT_*``, ``B_*``, ``_canonical``) and raw-token
    ``document_frequency`` follow the frozen E1/pre-registered specification.
    """
    sanitized = sanitize_issue_text(issue_text)
    all_tokens = tokenize(sanitized)
    tokens = [tok for tok in all_tokens if tok not in _STOP_WORDS]
    title = sanitized.splitlines()[0] if sanitized.splitlines() else sanitized
    title_tokens = set(tokenize(title)) - _STOP_WORDS
    mention_text = _URL_RE.sub(" ", sanitized)
    explicit_mentions = [match.lower() for match in _CODE_MENTION_RE.findall(mention_text)]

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
