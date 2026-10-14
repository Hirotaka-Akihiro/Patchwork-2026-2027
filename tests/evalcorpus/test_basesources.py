"""E4a base-repo tarball fetch + per-commit workspace cache: red-first tests.

No real network in this slice: the fetcher is injectable, and every archive
is a tiny tar.gz built in-test with ``tarfile`` (a fake repo tree with two
nested files under a single GitHub-style top-level directory).

Covered:

a. happy path — workspace created under the cache root, returned root
   contains the fake tree, marker written;
b. cache reuse — second call returns the same root and does NOT invoke
   the fetcher (invocation count stays 1);
c. marker tampered away — refetch happens (invocation count goes to 2);
d. malicious archive (``..`` traversal or absolute member) is rejected
   with a safety error and extracts nothing;
e. archive with more than one top-level directory raises
   ``SourceLayoutError``;
f. failing fetcher — ``SourceFetchError`` propagates, no marker and no
   partial workspace left behind;
g. slug sanitization — ``org/repo`` maps to a directory containing no
   slash.
"""

from __future__ import annotations

import shutil
import tarfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest

from patchwork.evalcorpus.basesources import (
    SourceFetchError,
    SourceLayoutError,
    extract_tarball,
    prepare_workspace,
)

FetchFn = Callable[[str, str, Path], Path]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_tar(archive: Path, top: str, files: dict[str, bytes]) -> None:
    """Build a gzipped tar with a single top-level directory ``top``."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tf:
        for rel, content in files.items():
            info = tarfile.TarInfo(f"{top}/{rel}")
            info.size = len(content)
            tf.addfile(info, fileobj=BytesIO(content))


def _build_malicious_tar(archive: Path, evil_name: str) -> None:
    """Build a gzipped tar containing a single unsafe member."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tf:
        info = tarfile.TarInfo(evil_name)
        info.size = 4
        tf.addfile(info, fileobj=BytesIO(b"evil"))


def _make_fetcher(archive: Path, calls: list[int]) -> FetchFn:
    """Fake fetcher: copies a prepared archive to ``dest``, records the call."""

    def fetcher(repo_slug: str, commit: str, dest: Path) -> Path:
        calls.append(1)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(archive, dest)
        return dest

    return fetcher


def _fail_fetcher(error: Exception) -> FetchFn:
    def fetcher(repo_slug: str, commit: str, dest: Path) -> Path:
        raise error

    return fetcher


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

FAKE_TOP = "fake-repo-abc1234"
FAKE_FILES = {"a/mod.py": b"x = 1\n", "sub/deep.txt": b"y\n"}


@pytest.fixture()
def good_archive(tmp_path: Path) -> Path:
    archive = tmp_path / "prepared.tar.gz"
    _build_tar(archive, FAKE_TOP, FAKE_FILES)
    return archive


# ---------------------------------------------------------------------------
# (a) happy path
# ---------------------------------------------------------------------------


def test_happy_path_creates_workspace(tmp_path: Path, good_archive: Path) -> None:
    calls: list[int] = []
    root = prepare_workspace(
        "acme/fakerepo",
        "abc1234",
        tmp_path / "cache",
        fetcher=_make_fetcher(good_archive, calls),
    )
    assert len(calls) == 1
    assert root == tmp_path / "cache" / "acme__fakerepo" / "abc1234" / FAKE_TOP
    assert (root / "a" / "mod.py").read_bytes() == b"x = 1\n"
    assert (root / "sub" / "deep.txt").read_bytes() == b"y\n"
    assert (tmp_path / "cache" / "acme__fakerepo" / "abc1234" / ".patchwork-ready").is_file()


# ---------------------------------------------------------------------------
# (b) cache reuse
# ---------------------------------------------------------------------------


def test_cache_reuse_skips_fetcher(tmp_path: Path, good_archive: Path) -> None:
    calls: list[int] = []
    fetcher = _make_fetcher(good_archive, calls)
    root1 = prepare_workspace("acme/fakerepo", "abc1234", tmp_path / "cache", fetcher=fetcher)
    root2 = prepare_workspace("acme/fakerepo", "abc1234", tmp_path / "cache", fetcher=fetcher)
    assert len(calls) == 1
    assert root2 == root1


# ---------------------------------------------------------------------------
# (c) marker tampered away -> refetch
# ---------------------------------------------------------------------------


def test_tampered_marker_triggers_refetch(tmp_path: Path, good_archive: Path) -> None:
    calls: list[int] = []
    fetcher = _make_fetcher(good_archive, calls)
    root = prepare_workspace("acme/fakerepo", "abc1234", tmp_path / "cache", fetcher=fetcher)
    assert len(calls) == 1
    workspace = root.parent
    workspace.joinpath(".patchwork-ready").unlink()
    root_again = prepare_workspace("acme/fakerepo", "abc1234", tmp_path / "cache", fetcher=fetcher)
    assert len(calls) == 2
    assert root_again == root
    assert workspace.joinpath(".patchwork-ready").is_file()


# ---------------------------------------------------------------------------
# (d) malicious archives are rejected
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("evil", ["../evil.py", "/abs-evil.py"])
def test_malicious_archive_rejected(tmp_path: Path, evil: str) -> None:
    archive = tmp_path / "evil.tar.gz"
    _build_malicious_tar(archive, evil)
    workspace = tmp_path / "ws"
    with pytest.raises((SourceLayoutError, SourceFetchError)):
        extract_tarball(archive, workspace)
    # Nothing was extracted: no stray file, no lingering partial workspace.
    assert not (tmp_path / "evil.py").exists()
    if workspace.exists():
        assert list(workspace.iterdir()) == []
    assert not (tmp_path / "abs-evil.py").exists()


# ---------------------------------------------------------------------------
# (e) multi-top-level archive -> SourceLayoutError
# ---------------------------------------------------------------------------


def test_multi_top_dir_layout_rejected(tmp_path: Path) -> None:
    archive = tmp_path / "multi.tar.gz"
    with tarfile.open(archive, "w:gz") as tf:
        for top in ("one", "two"):
            info = tarfile.TarInfo(f"{top}/f.txt")
            info.size = 1
            tf.addfile(info, fileobj=BytesIO(b"1"))
    workspace = tmp_path / "ws"
    with pytest.raises(SourceLayoutError):
        extract_tarball(archive, workspace)
    if workspace.exists():
        assert list(workspace.iterdir()) == []


# ---------------------------------------------------------------------------
# (f) failing fetcher leaves no partial workspace
# ---------------------------------------------------------------------------


def test_fetch_failure_leaves_nothing(tmp_path: Path) -> None:
    fetcher = _fail_fetcher(SourceFetchError("boom"))
    cache = tmp_path / "cache"
    with pytest.raises(SourceFetchError):
        prepare_workspace("acme/fakerepo", "abc1234", cache, fetcher=fetcher)
    commit_dir = cache / "acme__fakerepo" / "abc1234"
    assert not commit_dir.exists() or not list(commit_dir.iterdir())
    assert not (commit_dir / ".patchwork-ready").exists()


# ---------------------------------------------------------------------------
# (g) slug sanitization
# ---------------------------------------------------------------------------


def test_slug_sanitization(tmp_path: Path, good_archive: Path) -> None:
    calls: list[int] = []
    root = prepare_workspace(
        "org/repo", "deadbeef", tmp_path / "cache", fetcher=_make_fetcher(good_archive, calls)
    )
    dir_name = root.parent.parent.name
    assert "/" not in dir_name
    assert dir_name == "org__repo"
    assert root == tmp_path / "cache" / "org__repo" / "deadbeef" / FAKE_TOP
