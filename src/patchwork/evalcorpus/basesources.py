"""Base-repo tarball fetching and per-commit workspace cache (E4a).

Evaluation instances run against the repo tree at their ``base_commit``.
For every (repo, commit) pair this module materializes an *immutable
workspace* under a git-ignored cache root::

    {cache_root}/{slug-sanitized}/{commit}/.patchwork-ready   (marker)
    {cache_root}/{slug-sanitized}/{commit}/{repo}-{commit-ish}/   (the tree)

Workspaces hold a full qutebrowser tree per commit (~10-15 MB compressed
each), so the cache root must live on a scratch partition and is never
committed. ``prepare_workspace`` is idempotent: a ready workspace is
returned without invoking the fetcher, so a cache hit costs nothing.

The download is injectable (``fetcher``), so this layer is testable without
any real network access; the production default is :func:`fetch_tarball`
against GitHub's ``codeload`` endpoint. This module is import-light
(stdlib only) and performs no I/O at import.
"""

from __future__ import annotations

import shutil
import tarfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

__all__ = [
    "SOURCE_FETCH_ATTEMPTS",
    "SOURCE_FETCH_BACKOFF_S",
    "SourceFetchError",
    "SourceLayoutError",
    "extract_tarball",
    "fetch_tarball",
    "prepare_workspace",
    "sanitize_slug",
]

#: Total attempts for :func:`fetch_tarball` before raising
#: :class:`SourceFetchError`.
SOURCE_FETCH_ATTEMPTS = 3

#: Base backoff (seconds) between retries; the actual pause grows
#: linearly with the attempt number.
SOURCE_FETCH_BACKOFF_S = 2.0

#: Filename of the per-workspace readiness marker.
READY_MARKER_NAME = ".patchwork-ready"


class SourceFetchError(Exception):
    """The base-repo tarball could not be fetched (after all retries)."""


class SourceLayoutError(Exception):
    """The tarball is unsafe or does not have the single-top-level layout."""


def sanitize_slug(repo_slug: str) -> str:
    """Map a ``org/repo`` slug to a single filesystem-safe directory name."""
    return repo_slug.replace("/", "__")


def fetch_tarball(repo_slug: str, commit: str, dest: Path) -> Path:
    """Download ``https://codeload.github.com/{repo_slug}/tar.gz/{commit}``.

    Uses stdlib ``urllib`` with a bounded retry (up to
    :data:`SOURCE_FETCH_ATTEMPTS` attempts, short linear backoff); on final
    failure raises :class:`SourceFetchError` wrapping the last underlying
    error. ``dest``'s parent directories are created as needed and the
    downloaded archive path is returned.
    """
    url = f"https://codeload.github.com/{repo_slug}/tar.gz/{commit}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, SOURCE_FETCH_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(url) as response, dest.open("wb") as out:
                shutil.copyfileobj(response, out)
            return dest
        except (urllib.error.URLError, OSError) as error:
            last_error = error
            if attempt < SOURCE_FETCH_ATTEMPTS:
                time.sleep(SOURCE_FETCH_BACKOFF_S * attempt)
    detail = f"{last_error!r}" if last_error else "unknown fetch failure"
    raise SourceFetchError(
        f"failed to fetch {url} after {SOURCE_FETCH_ATTEMPTS} attempts: {detail}"
    )


def _validate_member(member: tarfile.TarInfo) -> None:
    """Raise :class:`SourceLayoutError` for a member we refuse to extract.

    Refused: absolute paths, ``..`` traversal components, symlinks, and
    hardlinks.
    """
    name = member.name
    if name.startswith("/") or ".." in name.split("/"):
        raise SourceLayoutError(f"refusing unsafe tar member path: {name!r}")
    if member.issym() or member.islnk():
        raise SourceLayoutError(f"refusing link tar member: {name!r}")


def _assert_single_top_dir(members: list[tarfile.TarInfo]) -> None:
    """Raise :class:`SourceLayoutError` unless the archive has exactly one
    top-level directory.

    Checks the *names* before extraction so a bad layout extracts nothing.
    """
    tops: set[str] = set()
    for member in members:
        tops.add(member.name.split("/", 1)[0])
    if len(tops) != 1:
        raise SourceLayoutError(
            f"archive does not unpack to exactly one top-level "
            f"directory (found: {sorted(tops) or '<none>'})"
        )


def extract_tarball(archive: Path, workspace: Path) -> Path:
    """Safely extract ``archive`` into ``workspace``; return the repo root.

    Every member is validated *before* anything is written (absolute
    paths, ``..`` components, and symlink/hardlink members are refused
    with :class:`SourceLayoutError`, so a malicious archive extracts
    nothing). The layout is checked before extraction too: GitHub
    codeload archives unpack into exactly one top-level directory
    (``{repo}-{commit-ish}``), and an archive that would not is rejected
    with :class:`SourceLayoutError` before any member is written. On
    Python >= 3.12 the tarfile *data filter* is additionally applied
    during extraction; on older Pythons the explicit validation above
    stands in. The returned path is the single top-level directory inside
    ``workspace``.
    """
    workspace.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(archive, "r:*") as tf:
            members = tf.getmembers()
            for member in members:
                _validate_member(member)
            _assert_single_top_dir(members)
            if hasattr(tarfile, "data_filter"):  # Python >= 3.12
                tf.extractall(workspace, filter="data")
            else:  # pragma: no cover - guarded by explicit validation above
                tf.extractall(workspace)
    except tarfile.TarError as error:
        raise SourceLayoutError(f"cannot parse tarball {archive.name!r}: {error}") from error
    tops = {p.name for p in workspace.iterdir()}
    if len(tops) != 1:
        raise SourceLayoutError(
            f"tarball {archive.name!r} does not unpack to exactly one top-level "
            f"directory (found: {sorted(tops) or '<none>'})"
        )
    top_dir = next(p for p in workspace.iterdir())
    if not top_dir.is_dir():
        raise SourceLayoutError(
            f"tarball {archive.name!r} top-level entry {top_dir.name!r} is not a directory"
        )
    return top_dir


def _write_marker_atomic(marker: Path) -> None:
    """Write the readiness marker atomically (temp file + rename)."""
    tmp = marker.with_name(marker.name + ".tmp")
    tmp.write_text("ready\n", encoding="utf-8")
    tmp.replace(marker)


def prepare_workspace(
    repo_slug: str,
    commit: str,
    cache_root: Path,
    fetcher: Callable[[str, str, Path], Path] = fetch_tarball,
) -> Path:
    """Materialize (or reuse) the immutable workspace for ``(repo_slug, commit)``.

    Idempotent: if ``{cache_root}/{slug-sanitized}/{commit}/.patchwork-ready``
    exists, the cached extracted root is returned without invoking
    ``fetcher``. Otherwise the tarball is fetched (by ``fetcher``) to a
    temp location, safely extracted, and the marker is written atomically;
    the tarball is removed afterwards. Returns the extracted repo-root
    directory.

    ``fetcher`` is injectable (default :func:`fetch_tarball`) so tests run
    with no network. A fetch failure leaves no partial workspace and no
    marker behind; the slug is sanitized for filesystem use (``/`` →
    ``__``).
    """
    workspace = cache_root / sanitize_slug(repo_slug) / commit
    marker = workspace / READY_MARKER_NAME
    if marker.is_file():
        tops = [p for p in workspace.iterdir() if p.is_dir()]
        if len(tops) != 1:
            raise SourceLayoutError(
                f"cached workspace {workspace} has no single top-level directory "
                f"(found: {[p.name for p in tops]})"
            )
        return tops[0]
    archive = cache_root / ".tmp" / f"{sanitize_slug(repo_slug)}-{commit}.tar.gz"
    try:
        fetcher(repo_slug, commit, archive)
        root = extract_tarball(archive, workspace)
    finally:
        archive.unlink(missing_ok=True)
    _write_marker_atomic(marker)
    return root
