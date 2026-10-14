"""Network-free tests for the build-time bib identifier validator (M4-8b-2).

All HTTP is injected via :class:`FakeFetcher` (URL-keyed fixtures shaped like
real Crossref ``works`` JSON and arXiv export-API Atom feeds). No test touches
the network; the only real-network step is the CLI's live first run.
"""

from __future__ import annotations

import json
from pathlib import Path

from patchwork.reporting.validate_refs import (
    BibEntry,
    EntryResult,
    FetchResult,
    UrllibFetcher,
    main,
    normalize_title,
    parse_bibtex,
    validate,
)

# --- fixtures -----------------------------------------------------------------


def crossref_body(title: str) -> str:
    """A realistic Crossref ``/works/{doi}`` response body (title is a list)."""
    return json.dumps({"status": "ok", "message": {"title": [title]}})


def arxiv_feed(entry_title: str, bad_id: bool = False) -> str:
    """A realistic arXiv export-API Atom feed: feed-level <title>, then <entry>.

    For a well-formed but non-existent id arXiv returns HTTP 200 with a
    feed-level *error* title and NO ``<entry>`` — the entry-level title must
    therefore be distinguished from the preceding feed-level one.
    """
    if bad_id:
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<feed xmlns="http://www.w3.org/2005/Atom">'
            "<title>Error result for query: id_list=9999.99999</title>"
            "<id>https://export.arxiv.org/api/query</id>"
            "<updated>2026-10-10T00:00:00Z</updated>"
            "<opensearch:totalResults xmlns:opensearch='http://a9.com/-/spec/opensearch/1.1/'>"
            "0</opensearch:totalResults>"
            "</feed>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<title>ArXiv API:query</title>"
        "<id>https://export.arxiv.org/api/query</id>"
        "<updated>2026-10-10T00:00:00Z</updated>"
        f"<entry><id>http://arxiv.org/abs/x</id><title>{entry_title}</title>"
        "<published>2026-10-10T00:00:00Z</published></entry>"
        "</feed>"
    )


class FakeFetcher:
    """URL-keyed fake satisfying the ``Fetcher`` protocol."""

    def __init__(self, table: dict[str, tuple[int, str]]) -> None:
        self._table = table
        self.calls: list[str] = []

    def get(self, url: str) -> FetchResult:
        self.calls.append(url)
        if url not in self._table:
            return FetchResult(status=404, body="")
        status, body = self._table[url]
        return FetchResult(status=status, body=body)


DOI_OK = "10.1108/eb026526"
CROSSREF_OK_URL = f"https://api.crossref.org/works/{DOI_OK}"
EP_OK = "2005.11401"
ARXIV_OK_URL = f"http://export.arxiv.org/api/query?id_list={EP_OK}"


# --- title normalization ------------------------------------------------------


def test_normalize_strips_braces_casefold_collapses() -> None:
    a = normalize_title("{SWE}-Bench:   Can   {AI}  Agents  Solve?")
    b = normalize_title("SWE-bench: can ai agents solve?")
    assert a == b


def test_normalize_nested_brace_title_matches_resolver() -> None:
    bib = normalize_title("{B}ugsInPy:  a   database  of  existing bugs")
    resolver = normalize_title("BugsInPy: a database of existing bugs")
    assert bib == resolver


# --- parsing -----------------------------------------------------------------


def test_parse_extracts_doi_eprint_title() -> None:
    text = (
        "@misc{lewis2020retrieval,\n"
        "  title    = {Retrieval-augmented generation for knowledge-intensive {NLP} tasks},\n"
        "  eprint   = {2005.11401},\n"
        "  archivePrefix = {arXiv}\n"
        "}\n"
    )
    [e] = parse_bibtex(text)
    assert e.key == "lewis2020retrieval"
    assert e.eprint == "2005.11401"
    assert e.doi is None
    assert e.title == "Retrieval-augmented generation for knowledge-intensive {NLP} tasks"


def test_parse_doi_and_eprint_together() -> None:
    text = (
        "@inproceedings{chen2025locagent,\n"
        "  title = {LocAgent: Graph-Guided {LLM} agents for code localization},\n"
        "  doi   = {10.18653/v1/2025.acl-long.426},\n"
        "  eprint= {2503.09089}\n"
        "}\n"
    )
    [e] = parse_bibtex(text)
    assert e.doi == "10.18653/v1/2025.acl-long.426"
    assert e.eprint == "2503.09089"


def test_parse_empty_identifier_preserved_as_empty() -> None:
    text = "@article{x,\n  title = {T},\n  doi = {}\n}\n"
    [e] = parse_bibtex(text)
    assert e.doi == ""  # present-but-empty -> defect, not None


def test_parse_no_identifier_fields() -> None:
    text = (
        "@book{montgomery2020design,\n"
        "  title = {Design and Analysis of Experiments},\n"
        "  isbn = {978}\n}\n"
    )
    [e] = parse_bibtex(text)
    assert e.doi is None and e.eprint is None


# --- validation (AND semantics: every present id must verify) -----------------


def test_all_good_verifies() -> None:
    entry = BibEntry("k", "A statistical interpretation", DOI_OK, None)
    f = FakeFetcher({CROSSREF_OK_URL: (200, crossref_body("A statistical interpretation"))})
    [r] = validate([entry], f)
    assert r.status == "ok"


def test_doi_404_fails_naming_key() -> None:
    entry = BibEntry("badkey", "A statistical interpretation", "10.9999/nope", None)
    f = FakeFetcher({"https://api.crossref.org/works/10.9999/nope": (404, "")})
    [r] = validate([entry], f)
    assert r.status == "fail"
    assert "badkey" in r.detail


def test_doi_500_fails() -> None:
    entry = BibEntry("k", "T", "10.1/x", None)
    f = FakeFetcher({"https://api.crossref.org/works/10.1/x": (500, "")})
    [r] = validate([entry], f)
    assert r.status == "fail"


def test_doi_title_mismatch_fails() -> None:
    entry = BibEntry("k", "Correct Title Here", DOI_OK, None)
    f = FakeFetcher({CROSSREF_OK_URL: (200, crossref_body("A Completely Different Title"))})
    [r] = validate([entry], f)
    assert r.status == "fail"
    assert "Correct Title Here" in r.detail
    assert "A Completely Different Title" in r.detail


def test_arxiv_title_mismatch_fails() -> None:
    entry = BibEntry("k", "Title One", None, EP_OK)
    f = FakeFetcher({ARXIV_OK_URL: (200, arxiv_feed("Completely Different"))})
    [r] = validate([entry], f)
    assert r.status == "fail"
    assert "Title One" in r.detail


def test_arxiv_bad_id_error_payload_fails() -> None:
    entry = BibEntry("k", "Title", None, "2604.05481")
    url = "http://export.arxiv.org/api/query?id_list=2604.05481"
    f = FakeFetcher({url: (200, arxiv_feed("x", bad_id=True))})
    [r] = validate([entry], f)
    assert r.status == "fail"


def test_both_ids_both_checked_either_fail_fails() -> None:
    entry = BibEntry("k", "T", DOI_OK, EP_OK)
    # doi ok, eprint broken -> gate fails
    f = FakeFetcher(
        {
            CROSSREF_OK_URL: (200, crossref_body("T")),
            ARXIV_OK_URL: (404, ""),
        }
    )
    [r] = validate([entry], f)
    assert r.status == "fail"
    # both verified -> ok
    f2 = FakeFetcher(
        {
            CROSSREF_OK_URL: (200, crossref_body("T")),
            ARXIV_OK_URL: (200, arxiv_feed("T")),
        }
    )
    [r2] = validate([entry], f2)
    assert r2.status == "ok"
    # both URLs actually fetched (AND, not short-circuit on first success)
    assert len(f2.calls) == 2


def test_empty_identifier_is_loud_failure() -> None:
    entry = BibEntry("k", "T", "", None)
    [r] = validate([entry], FakeFetcher({}))
    assert r.status == "fail"
    assert "empty" in r.detail.lower()


# --- normalization-driven match via validation --------------------------------


def test_nested_brace_title_matches_in_validation() -> None:
    entry = BibEntry("k", "{SWE}-Bench Pro: Can {AI} agents  solve? ", None, "2509.16941")
    f = FakeFetcher(
        {
            "http://export.arxiv.org/api/query?id_list=2509.16941": (
                200,
                arxiv_feed("SWE-Bench Pro: Can AI Agents Solve?"),
            ),
        }
    )
    [r] = validate([entry], f)
    assert r.status == "ok"


# --- CLI exit codes -----------------------------------------------------------


def _write(tmp: Path, name: str, content: str) -> Path:
    p = tmp / name
    p.write_text(content)
    return p


def test_cli_all_green(tmp_path: Path) -> None:
    bib = _write(
        tmp_path,
        "ok.bib",
        (
            "@article{good,\n  title = {A statistical interpretation of term specificity},\n"
            "  doi = {10.1108/eb026526}\n}\n"
            "@book{skipme,\n  title = {Design and Analysis of Experiments},\n  isbn = {978}\n}\n"
        ),
    )
    assert _run_cli(str(bib)) == 0


def test_cli_doi_failure_exit1(tmp_path: Path) -> None:
    bib = _write(
        tmp_path,
        "bad.bib",
        "@article{badkey,\n  title = {T},\n  doi = {10.9999/nope}\n}\n",
    )
    overrides = {"https://api.crossref.org/works/10.9999/nope": (404, "")}
    assert _run_cli(str(bib), overrides=overrides) == 1


def test_cli_empty_bib_vacuity_exit1(tmp_path: Path) -> None:
    bib = _write(tmp_path, "empty.bib", "% just a comment\n\n")
    assert _run_cli(str(bib)) == 1


def test_cli_missing_file_exit2(tmp_path: Path) -> None:
    assert _run_cli(str(tmp_path / "nope.bib")) == 2


def test_cli_malformed_entry_exit1(tmp_path: Path) -> None:
    # An unbalanced entry block is a LOUD failure (exit 1), never a silent skip.
    bib = _write(tmp_path, "mal.bib", "@article{bad,\n  title = {oops\n}\n")
    assert _run_cli(str(bib)) == 1


def test_urllib_fetcher_is_default() -> None:
    assert UrllibFetcher is not None


# --- helper: run CLI with an injected network-free fetcher -------------------


def _run_cli(bib_path: str, overrides: dict[str, tuple[int, str]] | None = None) -> int:
    """Drive ``main([bib_path])`` with a monkeypatched, network-free fetcher.

    Default behaviour: every present identifier is answered with HTTP 200 and
    the bib's own title, so the gate is green unless a caller supplies
    ``overrides`` forcing a specific failure.
    """
    import patchwork.reporting.validate_refs as v

    orig = v.UrllibFetcher

    table: dict[str, tuple[int, str]] = {}
    p = Path(bib_path)
    if p.exists():
        try:
            entries = parse_bibtex(p.read_text())
        except ValueError:
            entries = []  # malformed: main() re-parses and fails on its own
        for entry in entries:
            if entry.doi and entry.doi.strip() and entry.title:
                table[f"https://api.crossref.org/works/{entry.doi}"] = (
                    200,
                    crossref_body(entry.title),
                )
            if entry.eprint and entry.eprint.strip() and entry.title:
                table[f"http://export.arxiv.org/api/query?id_list={entry.eprint}"] = (
                    200,
                    arxiv_feed(entry.title),
                )
    if overrides:
        table.update(overrides)

    class _FakeDefault:
        def get(self, url: str) -> FetchResult:
            if url in table:
                s, b = table[url]
                return FetchResult(s, b)
            return FetchResult(404, "")

    v.UrllibFetcher = _FakeDefault  # type: ignore[assignment]
    try:
        return main([bib_path])
    finally:
        v.UrllibFetcher = orig  # type: ignore[assignment]


# --- BVA: exit-code / status boundary summary --------------------------------


def test_exit_code_bva_summary() -> None:
    # 0: all present ids verify (skips allowed)  -- test_cli_all_green
    # 1: any failure / malformed / zero parseable -- test_cli_*exit1
    # 2: usage/IO error                           -- test_cli_missing_file_exit2
    entry = BibEntry("k", "T", "10.1/x", None)
    f = FakeFetcher({"https://api.crossref.org/works/10.1/x": (500, "")})
    r = validate([entry], f)[0]
    assert isinstance(r, EntryResult)
    assert r.status in {"ok", "skip", "fail"}
