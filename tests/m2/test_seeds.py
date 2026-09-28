"""M2 seed mapping: issue-text -> scored seeds + unresolved-token report."""

from __future__ import annotations

import dataclasses

import pytest

from patchwork.m2_retrieval import map_seeds, tokenize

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
    # "user" is a dotted part of User.greet (not its short name) -> QUALNAME_PART
    res = map_seeds(g, "user")
    by_id = {s.node_id: s for s in res.seeds}
    assert "src/app.py#User.greet" in by_id
    assert by_id["src/app.py#User.greet"].score > 0.0


def test_docstring_hit() -> None:
    g = build_seed_graph()
    # "payload" appears only in parseJSON's docstring -> DOCSTRING (1.0)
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
