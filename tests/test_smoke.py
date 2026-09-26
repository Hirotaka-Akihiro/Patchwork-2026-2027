"""Offline smoke tests: package import, version, and CLI."""

import subprocess
import sys

import patchwork


def test_version() -> None:
    assert patchwork.__version__ == "0.1.0"


def test_cli_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "patchwork.cli", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "patchwork" in result.stdout
