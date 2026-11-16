"""Tests for M3 pre-write compile gate (FR-4.2)."""

from __future__ import annotations

import pytest

from patchwork.m3_editing import GateVerdict, compile_gate


@pytest.mark.parametrize(
    ("source", "expected_line", "expected_col", "reason_substring"),
    [
        pytest.param("x = 1 +", 1, 7, "invalid syntax", id="dangling_plus"),
        pytest.param(
            "if a:\n  x = 1\n   y = 2",
            3,
            2,
            "unexpected indent",
            id="mismatched_indent",
        ),
        pytest.param("f(1, 2", 1, 1, "'(' was never closed", id="unclosed_paren"),
        pytest.param("return 1", 1, 0, "'return' outside function", id="return_outside"),
        pytest.param('s = "abc', 1, 4, "unterminated string literal", id="unclosed_string"),
        pytest.param(
            "match x\n    case 1: pass",
            1,
            7,
            "expected ':'",
            id="match_missing_colon",
        ),
        pytest.param(
            "x = 1\0y",
            None,
            None,
            "source code string cannot contain null bytes",
            id="null_bytes",
        ),
        pytest.param("x = )", 1, 4, "unmatched ')'", id="unmatched_paren"),
    ],
)
def test_compile_gate_rejects_invalid_python(
    source: str,
    expected_line: int | None,
    expected_col: int | None,
    reason_substring: str,
) -> None:
    verdict = compile_gate(source)
    assert verdict.rejected is True
    assert verdict.line == expected_line
    assert verdict.col == expected_col
    assert verdict.reason is not None
    assert "<candidate>" in verdict.reason
    assert reason_substring in verdict.reason


def test_compile_gate_uses_custom_filename_in_diagnostic() -> None:
    verdict = compile_gate("def broken(:\n    pass\n", filename="pkg/mod.py")
    assert verdict.rejected is True
    assert verdict.line == 1
    assert verdict.col == 11
    assert verdict.reason is not None
    assert verdict.reason.startswith("pkg/mod.py:")


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("", id="empty"),
        pytest.param("x = 1", id="single_statement"),
        pytest.param(
            "def add(a: int, b: int) -> int:\n    total = a + b\n    return total\n",
            id="multiline",
        ),
        pytest.param("x = 1\r\ny = 2\r\n", id="crlf"),
        pytest.param('café = "🚀 世界"\n', id="unicode_id_and_string"),
        pytest.param(
            "async def fetch(url: str) -> str:\n    return url\n",
            id="async_def",
        ),
        pytest.param(
            "def classify(x: int) -> str:\n"
            "    match x:\n"
            "        case 0:\n"
            "            return 'zero'\n"
            "        case _:\n"
            "            return 'other'\n",
            id="match_case",
        ),
    ],
)
def test_compile_gate_accepts_valid_python(source: str) -> None:
    verdict = compile_gate(source)
    assert verdict == GateVerdict(rejected=False, reason=None, line=None, col=None)


def test_gate_verdict_to_dict_contract() -> None:
    accepted = compile_gate("x = 1")
    assert accepted.to_dict() == {
        "rejected": False,
        "reason": None,
        "line": None,
        "col": None,
    }

    rejected = compile_gate("return 1", filename="check.py")
    data = rejected.to_dict()
    assert data["rejected"] is True
    assert data["line"] == 1
    assert data["col"] == 0
    assert isinstance(data["reason"], str)
    assert "check.py" in data["reason"]
