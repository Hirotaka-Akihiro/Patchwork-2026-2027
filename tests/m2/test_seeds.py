"""M2 seed mapping: issue-text -> scored seeds + unresolved-token report."""

from __future__ import annotations

import dataclasses

import pytest

from patchwork.m2_retrieval import map_seeds, sanitize_issue_text, tokenize

from ._fixtures import build_seed_graph


def test_tokenize_splits_camel_and_snake() -> None:
    assert tokenize("parseJSON") == ["parse", "json"]
    assert tokenize("handle_401") == ["handle", "401"]
    # de-duplicated, order preserved
    assert tokenize("greet greet greeting") == ["greet", "greeting"]


def test_exact_name_hit_scores_highest() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "greet")
    # "greet" is the short name of User.greet and must rank first.
    top = res.seeds[0]
    assert top.node_id == "src/app.py#User.greet"
    assert top.score > 0.0
    assert res.unresolved == []


def test_camelcase_split_match() -> None:
    g = build_seed_graph()
    # "parse" matches because the camelCase short name parseJSON is split into
    # tokens (parse, json); it is part of the short name.
    res = map_seeds(g, "parse")
    by_id = {s.node_id: s for s in res.seeds}
    assert "src/lib.py#parseJSON" in by_id
    assert by_id["src/lib.py#parseJSON"].score > 0.0


def test_qualname_part_match() -> None:
    g = build_seed_graph()
    # "user" is a dotted part of User.greet (not its short name) -> WEIGHT_QUALNAME
    res = map_seeds(g, "user")
    by_id = {s.node_id: s for s in res.seeds}
    assert "src/app.py#User.greet" in by_id
    assert by_id["src/app.py#User.greet"].score > 0.0


def test_docstring_hit() -> None:
    g = build_seed_graph()
    # "payload" appears only in parseJSON's docstring -> WEIGHT_DOCSTRING (1.0)
    res = map_seeds(g, "payload")
    by_id = {s.node_id: s for s in res.seeds}
    assert "src/lib.py#parseJSON" in by_id
    assert by_id["src/lib.py#parseJSON"].score > 0.0


def test_source_body_terms_are_indexed() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "status code")
    assert res.seeds[0].node_id == "src/lib.py#handle_401"


def test_explicit_symbol_mention_gets_strong_boost() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "Failure in handle_401 while processing a response")
    assert res.seeds[0].node_id == "src/lib.py#handle_401"


def test_stop_words_are_ignored_not_unresolved() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "the greeting is for the user")
    assert "the" not in res.unresolved
    assert "is" not in res.unresolved
    assert "for" not in res.unresolved


def test_unresolved_token_reported() -> None:
    g = build_seed_graph()
    # "greet" resolves; "zzz" matches no node -> reported as unresolved
    res = map_seeds(g, "greet zzz")
    assert "greet" not in res.unresolved
    assert "zzz" in res.unresolved


def test_seeds_sorted_descending_with_id_tiebreak() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "greet parse payload")
    scores = [s.score for s in res.seeds]
    assert scores == sorted(scores, reverse=True)
    # every returned seed has a positive score
    assert all(s.score > 0.0 for s in res.seeds)


def test_no_match_yields_empty_seeds_and_all_unresolved() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "completely unrelated words")
    assert res.seeds == []
    assert len(res.unresolved) == len(tokenize("completely unrelated words"))


def test_seed_result_is_frozen() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "greet")
    with pytest.raises(dataclasses.FrozenInstanceError):
        res.seeds[0].score = 0.0  # type: ignore[misc]


def test_bm25f_penalizes_giant_docstring() -> None:
    # A node with a huge docstring and a node with a tiny docstring both
    # contain the same distinctive token. BM25F length normalization must
    # keep the small-docstring node's docstring hit from being drowned out by
    # the giant one, so the small node scores at least as high.
    from patchwork.m1_graph import Graph, Node, NodeKind, Span

    def _span(path: str) -> Span:
        return Span(path, 0, 10, 1, 0, 1, 0)

    g = Graph()
    # Giant docstring: 'widget' plus 200 distinct filler tokens.
    big_doc = "widget " + " ".join(f"filler{i}" for i in range(200))
    g.add_node(
        Node(
            "src/big.py#Big",
            NodeKind.FUNCTION,
            _span("src/big.py"),
            docstring=big_doc,
        )
    )
    g.add_node(
        Node(
            "src/small.py#Small",
            NodeKind.FUNCTION,
            _span("src/small.py"),
            docstring="widget",  # tiny docstring, same token
        )
    )
    res = map_seeds(g, "widget")
    by_id = {s.node_id: s for s in res.seeds}
    # Small node outranks giant-docstring node under BM25F length normalization.
    assert by_id["src/small.py#Small"].score > by_id["src/big.py#Big"].score


def test_title_token_scores_higher_than_body_only_token() -> None:
    g = build_seed_graph()
    res_title = map_seeds(g, "greet\n\nfailure occurred")
    res_body = map_seeds(g, "failure occurred\n\ngreet")
    assert res_title.seeds[0].score > res_body.seeds[0].score


# --- sanitize_issue_text: query boilerplate removal ----------------------


def test_sanitize_empty_text_is_noop() -> None:
    assert sanitize_issue_text("") == ""


def test_sanitize_clean_text_is_unchanged() -> None:
    # No system-info / help / traceback blocks -> returned unchanged (trimmed).
    text = "A bug in the greeting handler.\n\nIt fails on empty input."
    assert sanitize_issue_text(text) == text


def test_sanitize_removes_system_information_section() -> None:
    text = (
        "Content-Length is wrong for unicode data.\n"
        "\n"
        "## System Information\n"
        "\n"
        "    $ python -m requests.help\n"
        "\n"
        "```json\n"
        '{\n  "chardet": {"version": null},\n  "implementation": {"name": "CPython"}\n}\n'
        "```\n"
        "\n"
        "## Reproduction Steps\n"
        "\n"
        "```python\n"
        "import requests\n"
        "```\n"
    )
    out = sanitize_issue_text(text)
    # Diagnostic metadata tokens are gone...
    assert "chardet" not in out
    assert "implementation" not in out
    assert "requests.help" not in out
    # ...but the bug's own vocabulary and the following section survive.
    assert "Content-Length" in out
    assert "Reproduction Steps" in out
    assert "import requests" in out


def test_sanitize_removes_help_command_outside_section() -> None:
    # The diagnostic command line is removed even without a System Info header.
    text = "It broke.\n\n    $ python -m requests.help\n\nSee the log above."
    out = sanitize_issue_text(text)
    assert "requests.help" not in out
    assert "It broke." in out
    assert "See the log above." in out


def test_sanitize_removes_help_command_for_any_module() -> None:
    # The sanitizer must drop a ``python -m <module>.help`` diagnostic line for a
    # NON-requests module too. This is the no-corpus-specific-blacklist mandate:
    # the pattern is structural (any dotted module ending in ``.help``), not a
    # hard-coded ``requests`` literal.
    text = (
        "Credentials are rejected on every call.\n"
        "\n"
        "    $ python -m botocore.help --service s3\n"
        "\n"
        "It fails before any request is made."
    )
    out = sanitize_issue_text(text)
    # The diagnostic help line (and its corpus-specific tokens) is removed...
    assert "botocore.help" not in out
    # ...while the bug's own vocabulary survives.
    assert "Credentials" in out
    assert "It fails before any request is made." in out


def test_sanitize_removes_traceback_block() -> None:
    text = (
        "The request raised an error.\n"
        "\n"
        "```python\n"
        "Traceback (most recent call last):\n"
        '  File "requests/sessions.py", line 100, in send\n'
        "    return self.request(...)\n"
        "requests.exceptions.HTTPError: 407\n"
        "```\n"
        "\n"
        "This happens on every proxy request."
    )
    out = sanitize_issue_text(text)
    # The traceback frames and the exception line are removed...
    assert "Traceback" not in out
    assert "HTTPError" not in out
    # ...but the surrounding prose is preserved.
    assert "The request raised an error." in out
    assert "This happens on every proxy request." in out


def test_sanitize_multiline_fenced_json_dump() -> None:
    # A multi-line fenced JSON dump inside a System Information section is
    # removed in its entirety, including the fence markers.
    text = (
        "Bug title line.\n"
        "\n"
        "## System Information\n"
        "\n"
        "```json\n"
        "{\n"
        '  "urllib3": {"version": "2.1.0"},\n'
        '  "platform": {"system": "Darwin"}\n'
        "}\n"
        "```\n"
    )
    out = sanitize_issue_text(text)
    assert "urllib3" not in out
    assert "platform" not in out
    assert "Bug title line." in out


def test_sanitize_removes_traceback_at_eof_without_trailing_blank_line() -> None:
    # Branch: the traceback extends to the very end of the text, so the loop's
    # ``j + 1 >= n`` terminator (no blank-line delimiter follows) closes the
    # block. The whole traceback must still be removed, not left dangling.
    text = (
        "The parser raised here.\n"
        "\n"
        "Traceback (most recent call last):\n"
        '  File "app/parser.py", line 12, in parse\n'
        "    return self.parse(body)\n"
        "app.errors.ParseError: bad token"
    )
    out = sanitize_issue_text(text)
    # The entire traceback (opener, frame line, exception) is removed...
    assert "Traceback" not in out
    assert "app/parser.py" not in out
    assert "ParseError" not in out
    # ...while the prose preceding it is preserved.
    assert "The parser raised here." in out


def test_sanitize_removes_abbreviated_system_info_header() -> None:
    # Branch: ``_SYSTEM_INFO_HEADER_RE`` also matches the abbreviated
    # lowercase "system info" form (not just "## System Information").
    text = (
        "Content-Length is wrong for unicode data.\n"
        "\n"
        "### system info\n"
        "\n"
        '    "chardet": {"version": null}\n'
        "\n"
        "## Reproduction\n"
        "\n"
        "```python\n"
        "import requests\n"
        "```\n"
    )
    out = sanitize_issue_text(text)
    assert "chardet" not in out
    assert "system info" not in out
    # The section that follows the removed one (lower level) survives.
    assert "Reproduction" in out
    assert "import requests" in out
    assert "Content-Length" in out


def test_sanitize_removes_help_command_with_irregular_whitespace_and_casing() -> None:
    # Branch: ``_HELP_CMD_RE`` is case-insensitive and tolerates extra
    # whitespace between tokens (``\s+``), so an irregular command line
    # ("Python -M   Some_Pkg.Help") is still recognized and removed.
    text = "Request hangs.\n\nPython -M   Some_Pkg.Help\n\nIt hangs before any response."
    out = sanitize_issue_text(text)
    assert "Some_Pkg.Help" not in out
    assert "Request hangs." in out
    assert "It hangs before any response." in out


def test_sanitize_system_info_section_stops_at_level_one_header() -> None:
    # Branch: a System Info section terminates at the next header of
    # equal-or-higher level. A level-1 ``# Heading`` closes a level-2 section
    # early; the heading and everything after it must be preserved.
    text = (
        "Bug in the parser.\n"
        "\n"
        "## System Info\n"
        "\n"
        '    "chardet": {"version": null}\n'
        "\n"
        "# Steps to reproduce\n"
        "\n"
        "The bug is in the parser."
    )
    out = sanitize_issue_text(text)
    # The section up to (and including) the level-1 header is removed...
    assert "chardet" not in out
    assert "System Info" not in out
    # ...but the level-1 header and the prose after it survive.
    assert "# Steps to reproduce" in out
    assert "The bug is in the parser." in out


def test_sanitize_clean_text_is_exact_round_trip() -> None:
    # Guard against over-removal: text containing none of the three
    # structural patterns must be returned byte-for-byte unchanged (after the
    # documented trailing-newline trim).
    text = "The response body is truncated on unicode.\n\nIt also drops the last byte."
    out = sanitize_issue_text(text)
    assert out == text


def test_map_seeds_ignores_system_info_tokens() -> None:
    # End-to-end: a system-info dump must not create a seed attractor.
    g = build_seed_graph()
    text = (
        "greet fails\n"
        "\n"
        "## System Information\n"
        "\n"
        "```json\n"
        '{\n  "chardet": {"version": null},\n  "implementation": {"name": "CPython"}\n}\n'
        "```\n"
    )
    res = map_seeds(g, text)
    # "greet" still resolves; diagnostic tokens are not treated as query terms.
    assert res.seeds[0].node_id == "src/app.py#User.greet"
    assert "chardet" not in res.unresolved
    assert "implementation" not in res.unresolved


def test_sanitize_preserves_fence_closing_after_traceback_and_ignores_in_fence_hashes() -> None:
    text = (
        "Bug report.\n\n"
        "```python\n"
        "Traceback (most recent call last):\n"
        '  File "app.py", line 1, in <module>\n'
        "    boom()\n"
        "RuntimeError: bad\n"
        "```\n\n"
        "## System Information\n\n"
        "```bash\n"
        "# comment inside fence must not stop System Info removal\n"
        "python_version=3.12\n"
        "```\n\n"
        "## Real Notes\n\nKeep this."
    )
    out = sanitize_issue_text(text)
    assert out.count("```") % 2 == 0
    assert "python_version" not in out
    assert "RuntimeError" not in out
    assert "Keep this." in out


def test_map_seeds_ignores_urls_in_explicit_mentions() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "See https://example.com/lib.py and User.greet fails")
    assert "example.com" not in res.explicit_mentions
    assert "user.greet" in res.explicit_mentions
