"""Build-time bibliography identifier validator (Crossref + arXiv export API).

This is a *minimal, honest* BibTeX reader for the specific shape of
``docs/mid1/report/references/references.bib`` — it is NOT a general BibTeX
parser. It extracts, per entry, the key, ``title``, ``doi`` and ``eprint``
(arXiv id) fields. It is brace-aware enough to keep nested ``{...}`` groups
inside a value intact (e.g. ``{B}ugsInPy``-style case protection), and it
preserves an empty-but-present value (``doi = {}``) as the empty string so
the validator can fail loudly rather than silently skip it.

Verification semantics
----------------------
For each entry, *every* machine-readable identifier present must verify (AND):

* ``doi``    → GET ``https://api.crossref.org/works/{doi}``; pass requires
  HTTP 200 and a normalized match of ``message.title``.
* ``eprint`` → GET ``http://export.arxiv.org/api/query?id_list={id}``; pass
  requires HTTP 200 and a normalized match of the ``<entry><title>`` (the
  feed-level ``<title>`` that precedes entries is ignored; a well-formed but
  nonexistent id returns 200 with a feed-level *error* title and no
  ``<entry>`` — that is a failure, never a skip).

An entry with no identifier at all is *skipped* and counted (the gate stays
green). The resolver record is authoritative: a live mismatch means the bib
transcription is wrong, so the comparator is never loosened — a mismatch is
always reported as a failure with both strings printed verbatim.

Gate / exit codes
-----------------
* ``0`` — every present identifier verified (skips allowed).
* ``1`` — any verification failure, any malformed/unparseable entry, or zero
  parseable entries (vacuity guard: an empty or wrong-path bib must not pass).
* ``2`` — usage or IO error (e.g. the bib file cannot be read).

Only the standard library is used; HTTP is isolated behind the
:class:`Fetcher` protocol so tests can inject fakes and stay network-free.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

CROSSREF_URL = "https://api.crossref.org/works/{doi}"
ARXIV_URL = "http://export.arxiv.org/api/query?id_list={id}"


@dataclass(frozen=True, slots=True)
class FetchResult:
    """A single HTTP response: numeric status and the raw body text."""

    status: int
    body: str


class Fetcher(Protocol):
    """HTTP fetch abstraction. The default implementation uses ``urllib``."""

    def get(self, url: str) -> FetchResult:
        """Fetch ``url`` and return its status and body (or raise on error)."""
        ...


class UrllibFetcher:
    """Default :class:`Fetcher` built on the stdlib ``urllib.request``.

    Non-2xx responses are *not* raised: HTTP-level failures are verification
    outcomes the validator must reason about, so they are returned as a
    :class:`FetchResult` with the status code. Only genuine I/O or URL errors
    (e.g. DNS failure) propagate as exceptions and surface as a gate failure.
    """

    def get(self, url: str) -> FetchResult:
        req = urllib.request.Request(url, headers={"User-Agent": "patchwork-ref-validator"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return FetchResult(status=resp.status, body=resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:  # non-2xx: return, don't raise
            return FetchResult(status=e.code, body=e.read().decode("utf-8", "replace"))


@dataclass(frozen=True, slots=True)
class BibEntry:
    """One bib entry reduced to the fields the validator needs.

    ``doi`` / ``eprint`` are ``None`` when the field is absent, and ``""`` when
    the field is present but empty (a defect that must fail loudly).
    """

    key: str
    title: str | None
    doi: str | None
    eprint: str | None


@dataclass(frozen=True, slots=True)
class EntryResult:
    """Per-entry validation verdict.

    ``status`` is ``"ok"`` (all identifiers verified), ``"skip"`` (no
    identifier to check), or ``"fail"`` (at least one identifier failed, or a
    malformed/empty identifier). ``detail`` explains the outcome.
    """

    key: str
    status: str
    detail: str


def normalize_title(s: str) -> str:
    """Normalize a title for comparison against a resolver's recording.

    Strips TeX group braces and backslash escapes, casefolds, and collapses
    internal whitespace to single spaces. Both the bib and the resolver titles
    pass through this function before an exact compare, so a ``{B}ugsInPy``
    transcription matches a plain ``BugsInPy`` recording.
    """
    out = re.sub(r"[{}\\]", "", s)
    out = out.casefold()
    out = re.sub(r"\s+", " ", out)
    return out.strip()


def _strip_outer_braces(raw: str) -> str:
    """Remove one layer of surrounding braces, respecting nested groups.

    ``"{B}ugs {x} y}"`` → ``"B}ugs {x} y"``? No — it only removes a matching
    *outermost* pair when the whole value is brace-wrapped, keeping inner
    groups intact. For a value like ``{B}ugsInPy`` (leading group not wrapping
    the whole value) the outermost-pair test fails and the value is returned
    as-is, which is what we want.
    """
    s = raw.strip()
    if len(s) >= 2 and s.startswith("{") and s.endswith("}") and _brace_depth_zero_before_end(s):
        return s[1:-1]
    return s


def _brace_depth_zero_before_end(s: str) -> bool:
    """True if the first ``{`` in ``s`` closes exactly at the final ``}``.

    This distinguishes a fully-brace-wrapped value (``{Hello world}``) from a
    value that merely *starts* with a group (``{B}ugsInPy``).
    """
    if not s.startswith("{"):
        return False
    depth = 0
    for i, ch in enumerate(s):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i == len(s) - 1
    return False


_ENTRY_RE = re.compile(r"@\w+\s*\{")


def parse_bibtex(text: str) -> list[BibEntry]:
    """Parse a bib file into :class:`BibEntry` records for *our* bib's shape.

    Not a general parser: it locates each ``@type{key, ...}`` block (braces
    matched so nested groups don't terminate early) and reads the ``title``,
    ``doi`` and ``eprint`` fields. A block that cannot be parsed raises
    :class:`ValueError`, which the caller turns into a loud gate failure.
    """
    entries: list[BibEntry] = []
    for m in _ENTRY_RE.finditer(text):
        # The ``{`` is at m.end() - 1
        open_idx = m.end() - 1
        key = _read_key(text, open_idx)
        close_idx = _find_matching_brace(text, open_idx)
        body = text[open_idx + 1 : close_idx]
        entries.append(_parse_body(key, body))
    return entries


def _read_key(text: str, open_idx: int) -> str:
    """Read the entry key: the text between the opening ``{`` and the next `,`."""
    rest = text[open_idx + 1 :]
    comma = rest.find(",")
    key = rest[:comma] if comma != -1 else rest
    return key.strip()


def _find_matching_brace(text: str, open_idx: int) -> int:
    """Index of the ``}`` that closes the entry opened at ``open_idx``."""
    depth = 0
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError(f"unbalanced braces for entry opened at {open_idx}")


_FIELD_RE = re.compile(r"^\s*([A-Za-z][A-Za-z-]*)\s*=\s*", re.MULTILINE)


def _parse_body(key: str, body: str) -> BibEntry:
    """Parse one entry body into its title/doi/eprint fields.

    Fields are matched line-anchored (``name =`` at line start) so a ``doi``
    mention inside another field's value (e.g. a ``howpublished = {...}`` URL)
    cannot be mistaken for a real field.
    """
    fields: dict[str, str] = {}
    lines = body.splitlines()
    for i, line in enumerate(lines):
        m = _FIELD_RE.match(line)
        if not m:
            continue
        name = m.group(1).lower()
        rest = line[m.end() :]
        # A value may span multiple lines for a brace-wrapped field; consume
        # until the brace depth returns to zero.
        value, consumed = _consume_value(rest, lines, i)
        fields[name] = value
        # Drop any lines consumed by a multi-line brace value so a later field
        # line is not mistaken for the value's continuation.
        if consumed:
            del lines[i + 1 : i + 1 + consumed]

    title = _field_present(fields, "title")
    doi = _field_present(fields, "doi")
    eprint = _field_present(fields, "eprint")
    return BibEntry(key=key, title=title, doi=doi, eprint=eprint)


def _consume_value(rest: str, lines: list[str], idx: int) -> tuple[str, int]:
    """Return ``(value, extra_lines_consumed)`` for a field value starting
    at ``rest`` (the text on the current line after ``=``).

    Handles three forms: quoted ``"..."``, brace-wrapped ``{...}`` (possibly
    multi-line), and a bare literal. The value is returned with its outer
    quotes/braces removed (nested groups preserved).
    """
    s = rest.strip()
    if s.startswith('"'):
        # Quoted value on this line (we assume it does not span lines for our
        # bib, which never quotes across lines).
        end = s.find('"', 1)
        if end == -1:
            value = s[1:]
        else:
            value = s[1:end]
        return value, 0

    if s.startswith("{"):
        # Walk the value (and any continuation lines) char by char, stopping at
        # the first point where the brace depth returns to zero — the matching
        # closing brace. This keeps nested groups (e.g. ``{B}ugsInPy``) intact
        # and drops a trailing comma.
        depth = 0
        buf = ""
        consumed = 0
        pending = s
        while True:
            for ch in pending:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                buf += ch
                if depth == 0:
                    return _strip_outer_braces(buf), consumed
            if idx + 1 + consumed >= len(lines):
                raise ValueError("unterminated brace value")
            pending = lines[idx + 1 + consumed]
            consumed += 1
            buf += "\n"

    # Bare literal (e.g. a year) — stop at a trailing comment.
    value = s.split("%", 1)[0].strip().rstrip(",").strip()
    return value, 0


def _field_present(fields: dict[str, str], name: str) -> str | None:
    """``None`` if the field is absent, else its value (possibly ``""``)."""
    if name not in fields:
        return None
    return fields[name]


def _check_doi(entry: BibEntry, fetch: Fetcher) -> str | None:
    """Verify a DOI. Returns ``None`` on success, else a failure message."""
    if entry.doi is None:
        return None
    if entry.doi == "":
        return "doi field present but empty (doi = {})"
    res = fetch.get(CROSSREF_URL.format(doi=entry.doi))
    if res.status != 200:
        return f"doi {entry.doi}: Crossref HTTP {res.status}"
    try:
        msg = json.loads(res.body)
    except json.JSONDecodeError:
        return f"doi {entry.doi}: Crossref returned non-JSON body"
    remote = _crossref_title(msg)
    if remote is None:
        return f"doi {entry.doi}: Crossref response had no message.title"
    if entry.title is None or normalize_title(entry.title) != normalize_title(remote):
        return (
            f"doi {entry.doi}: title mismatch\n  bib:      {entry.title!r}\n  crossref: {remote!r}"
        )
    return None


def _crossref_title(msg: object) -> str | None:
    """Extract the first title from a Crossref ``/works`` response.

    The title lives under ``message.title`` and is recorded as a *list* of
    strings in the Crossref schema (e.g. ``{"message": {"title": [...]}}``).
    """
    if not isinstance(msg, Mapping):
        return None
    message = msg.get("message")
    if not isinstance(message, Mapping) or "title" not in message:
        return None
    t = message["title"]
    if isinstance(t, list):
        return t[0] if t else None
    return t if isinstance(t, str) else None


def _check_eprint(entry: BibEntry, fetch: Fetcher) -> str | None:
    """Verify an arXiv id. Returns ``None`` on success, else a failure message."""
    if entry.eprint is None:
        return None
    if entry.eprint == "":
        return "eprint field present but empty (eprint = {})"
    res = fetch.get(ARXIV_URL.format(id=entry.eprint))
    if res.status != 200:
        return f"eprint {entry.eprint}: arXiv HTTP {res.status}"
    entry_title = _arxiv_entry_title(res.body)
    if entry_title is None:
        # No <entry>: a well-formed but nonexistent id (feed-level error).
        return f"eprint {entry.eprint}: arXiv returned no <entry> (bad id?)"
    if entry.title is None or normalize_title(entry.title) != normalize_title(entry_title):
        return (
            f"eprint {entry.eprint}: title mismatch\n"
            f"  bib:  {entry.title!r}\n"
            f"  arxiv: {entry_title!r}"
        )
    return None


_ARXIV_ATOM = "{http://www.w3.org/2005/Atom}"


def _arxiv_entry_title(body: str) -> str | None:
    """Return the first ``<entry><title>`` in an arXiv Atom feed.

    The feed-level ``<title>`` (present on *both* success and error
    responses) must not be confused with an entry's title, so we parse the
    tree and only read ``entry/title``.
    """
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None
    for entry in root.iter(f"{_ARXIV_ATOM}entry"):
        for title in entry.iter(f"{_ARXIV_ATOM}title"):
            return (title.text or "").strip()
    return None


def validate(entries: list[BibEntry], fetch: Fetcher) -> list[EntryResult]:
    """Validate every entry; each present identifier must verify (AND).

    ``fetch`` is anything satisfying the :class:`Fetcher` protocol (a
    :class:`UrllibFetcher` in production, a fake in tests).
    """
    results: list[EntryResult] = []
    for entry in entries:
        checks: list[str | None] = [
            _check_doi(entry, fetch),
            _check_eprint(entry, fetch),
        ]
        failures = [c for c in checks if c is not None]
        if failures:
            detail = f"[{entry.key}] " + "; ".join(failures)
            results.append(EntryResult(key=entry.key, status="fail", detail=detail))
        elif entry.doi is None and entry.eprint is None:
            results.append(
                EntryResult(
                    key=entry.key,
                    status="skip",
                    detail="unverifiable (no machine-readable identifier)",
                )
            )
        else:
            results.append(
                EntryResult(key=entry.key, status="ok", detail="all identifiers verified")
            )
    return results


def _validate_file(path: str) -> int:
    """Read ``path``, validate, print per-entry verdicts, return exit code."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        print(f"error: cannot read {path}: {e}", file=sys.stderr)
        return 2

    try:
        entries = parse_bibtex(text)
    except ValueError as e:
        print(f"malformed bib: {e}", file=sys.stderr)
        return 1

    if not entries:
        print(f"vacuous: {path} contains zero parseable entries", file=sys.stderr)
        return 1

    results = validate(entries, UrllibFetcher())

    for r in results:
        if r.status == "ok":
            print(f"  [ok]   {r.key}")
        elif r.status == "skip":
            print(f"  [skip] {r.key} — {r.detail}")
        else:
            # ``r.detail`` already carries the ``[key]`` prefix.
            print(f"  [FAIL] {r.detail}")

    n_ok = sum(1 for r in results if r.status == "ok")
    n_skip = sum(1 for r in results if r.status == "skip")
    n_fail = sum(1 for r in results if r.status == "fail")
    print(f"\n{path}: {n_ok} verified, {n_skip} skipped (no identifier), {n_fail} failed")
    return 0 if n_fail == 0 else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: ``python -m patchwork.reporting.validate_refs <bib>``."""
    parser = argparse.ArgumentParser(
        prog="patchwork.reporting.validate_refs",
        description="Verify machine-readable identifiers (DOI/arXiv) in a .bib file.",
    )
    parser.add_argument("bib", help="path to the .bib file to validate")
    args = parser.parse_args(argv)
    return _validate_file(args.bib)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
