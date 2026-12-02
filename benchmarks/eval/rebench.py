"""SWE-rebench (nebius/SWE-rebench-leaderboard) Adapter + Grader for the dual-tool harness.

The SWE-rebench leaderboard rows expose a single Docker image per instance plus a
unified-diff ``patch``/``test_patch``, a ``problem_statement`` (with optional
``hints_text``/``interface`` leakage), ``FAIL_TO_PASS``/``PASS_TO_PASS`` node
lists, and an ``install_config`` (``test_cmd`` + ``log_parser``). This module
wraps those rows into a :class:`RebenchTaskBundle`, composes a neutral
agentic instruction (problem statement only), and grades candidate patches
inside the official instance container with a strict test-file reset.

Candidate selection is strictly outcome-independent: it ranks on the number of
files touched by the *gold* patch (a proxy for task complexity), the PR
``created_at`` timestamp, and the ``instance_id`` -- never on resolution
outcome, which would leak the answer to the selection process.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmarks.eval.bundle import EvalHarnessError
from benchmarks.eval.grader import V2GradeResult
from patchwork.m3_editing import SandboxOutcome, is_docker_available
from patchwork.m3_editing.sandbox.run import classify_outcome

_LOGGER = logging.getLogger("patchwork.eval.rebench")

DEFAULT_REBENCH_PARQUET = Path("data/swe-rebench/raw/leaderboard-2026_03.parquet")
DEFAULT_REBENCH_WORKSPACES = Path("data/swe-rebench/workspaces")
REBENCH_HF_REPO = "nebius/SWE-rebench-leaderboard"
REBENCH_REVISION = "main"
REBENCH_PARQUET_BASE = (
    f"https://huggingface.co/api/datasets/{REBENCH_HF_REPO}/parquet/{REBENCH_REVISION}"
)
REBENCH_REVISION_API = (
    f"https://huggingface.co/api/datasets/{REBENCH_HF_REPO}/revision/{REBENCH_REVISION}"
)

# Candidate-selection guard rails (preregistration-friendly, outcome-independent).
DEFAULT_MIN_MODIFIED_FILES = 2
DEFAULT_MAX_P2P = 400
DEFAULT_MIN_F2P = 1

# Container repo-root candidates probed in order inside SWE-rebench images.
_REBENCH_ROOT_CANDIDATES: tuple[str, ...] = ("/repo", "/testbed", "/app")

# ``a/`` / ``b/`` prefixes on diff headers; ``/dev/null`` marks (un)tracked files.
_DIFF_PREFIX_RE = re.compile(r"^[ab]/")
_UNTRACKED_MARKER = "/dev/null"
# A trailing tab- / space-separated git timestamp on a ``---``/``+++`` header
# (e.g. ``tests/t.py\t2026-03-01 12:00:01 +0000``). The path is everything
# before it, so the timestamp must be stripped or the reset snippet no-ops.
_GIT_HEADER_TS_RE = re.compile(
    r"\s+\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\s+[+-]\d{2}:?\d{2}|\s+[+-]\d{4}|\s+[A-Z]{2,4})?\s*$"
)

# ``bash`` tool-call file-mutation audit vocabulary (out-of-/tmp provenance check).
# ``patch`` / ``dd`` / ``install`` / ``rsync`` always mutate; ``mv``/``cp``/``rm``/
# ``rmdir``/``touch``/``ln``/``tee`` take a target path; ``git apply``/``checkout``/
# ``restore``/``reset``/``mv``/``rm`` mutate; ``sed -i`` mutates in place. Read-only
# verbs (``grep``/``rg``/``find``/``cat``/``sed -n``/``git status|log|diff``/
# ``pytest``/``git stash``) are never treated as file mutations.
_ALWAYS_MUTATING_VERBS = frozenset({"patch", "dd", "install", "rsync"})
_TARGET_VERBS = frozenset({"mv", "cp", "rm", "rmdir", "touch", "ln", "tee"})
_GIT_MUTATING_SUBCOMMANDS = frozenset({"apply", "checkout", "restore", "reset", "mv", "rm"})


def _output_redirect_targets(cmd: str) -> list[str]:
    """Return the target paths of genuine output redirects (``>``/``>>``).

    A redirect is *genuine* (a file write) only when the character immediately
    before the ``>`` is **not** a digit (``2>``/``3>`` file-descriptor redirects)
    and not ``&`` (``&>`` / ``&>>`` / ``2>&1``-style fd dups). Heredoc markers
    (``<<``) are never ``>`` and are ignored. This deliberately uses a manual
    preceding-character check rather than a variable-width lookbehind regex.
    """
    targets: list[str] = []
    for m in re.finditer(r">>?", cmd):
        s = m.start()
        prev = cmd[s - 1] if s > 0 else ""
        if prev.isdigit() or prev == "&":
            continue  # fd redirect / fd dup (2>, 2>&1, &>, &>>)
        rest = cmd[m.end() :].lstrip()
        if not rest:
            continue
        targets.append(rest.split()[0])
    return targets


def _under_tmp_or_dev(path: str) -> bool:
    """True if ``path`` is a temporary location (``/tmp``) or a device (``/dev``)."""
    p = path.lstrip()
    return p.startswith("/tmp/") or p == "/tmp" or p.startswith("/dev/")


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def download_rebench_split(
    split: str = "2026_03",
    dest: Path = DEFAULT_REBENCH_PARQUET,
    *,
    revision: str = REBENCH_REVISION,
    timeout_s: float = 600.0,
) -> dict[str, Any]:
    """Download a SWE-rebench leaderboard split parquet atomically.

    Returns a provenance record ``{path, sha256, hf_revision, rows}`` where
    ``hf_revision`` is the HuggingFace repo commit sha and ``rows`` the parquet
    row count. The file is written to a sibling temp path and moved into place
    so a partial download never clobbers a valid cached artifact.
    """
    url = f"{REBENCH_PARQUET_BASE}/{split}/0.parquet"
    req = urllib.request.Request(url, headers={"User-Agent": "patchwork-eval"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        payload = resp.read()

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".tmp")
    tmp_path.write_bytes(payload)
    tmp_path.replace(dest)

    return {
        "path": str(dest),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "hf_revision": _fetch_hf_revision(revision, timeout_s=timeout_s),
        "rows": _count_parquet_rows(dest),
    }


def _fetch_hf_revision(revision: str, *, timeout_s: float = 30.0) -> str:
    """Return the repo commit sha for ``revision`` (empty string if unavailable)."""
    req = urllib.request.Request(
        f"{REBENCH_REVISION_API}/{revision}", headers={"User-Agent": "patchwork-eval"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        sha = data.get("sha")
        return str(sha) if sha else ""
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return ""


def _count_parquet_rows(path: Path) -> int:
    import pyarrow.parquet as pq  # type: ignore[import-untyped]

    return int(pq.read_table(path, columns=["instance_id"]).num_rows)


# ---------------------------------------------------------------------------
# Task bundle
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class RebenchTaskBundle:
    """Resolved SWE-rebench task: identity, container image, patches, and tests."""

    instance_id: str
    repo: str
    base_commit: str
    created_at: str
    image: str
    instruction_md: str
    pr_description: str
    workspace_dir: Path
    patch: str
    test_patch: str
    fail_to_pass: tuple[str, ...]
    pass_to_pass: tuple[str, ...]
    test_cmd: str
    log_parser: str
    num_modified_files: int
    # Compatibility alias with ``V2TaskBundle`` so shared arm helpers type-check.
    selected_test_files: tuple[str, ...] = field(default=())


def compose_rebench_instruction(problem_statement: str) -> str:
    """Return a crisp, neutral instruction wrapping the ``problem_statement``.

    Workflow guidance (working directory, keeping scratch under ``/tmp``, and the
    ``COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`` submission protocol) is provided ONCE
    by the arm-identical ``UNIFIED_INSTANCE_TEMPLATE`` in
    ``benchmarks/mswea_bridge.py`` and is intentionally NOT duplicated here.
    ``hints_text`` / ``interface`` are answer-leaking metadata and never appear.
    """
    statement = (problem_statement or "").strip()
    return (
        "A code repository is available in the workspace. "
        "Resolve the following issue:\n\n"
        f"<problem_statement>\n{statement}\n</problem_statement>"
    )


def _read_parquet_rows(parquet_path: Path) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq  # type: ignore[import-untyped]

    if not parquet_path.is_file():
        raise EvalHarnessError(f"SWE-rebench parquet not found: {parquet_path}")
    return pq.read_table(parquet_path).to_pylist()


def _row_install_config(row: Mapping[str, Any]) -> Mapping[str, Any]:
    cfg = row.get("install_config")
    if isinstance(cfg, str):
        cfg = json.loads(cfg or "{}")
    return cfg if isinstance(cfg, Mapping) else {}


def _row_meta(row: Mapping[str, Any]) -> Mapping[str, Any]:
    meta = row.get("meta")
    if isinstance(meta, str):
        meta = json.loads(meta or "{}")
    return meta if isinstance(meta, Mapping) else {}


def _test_list(row: Mapping[str, Any], key: str) -> tuple[str, ...]:
    raw = row.get(key)
    if raw is None:
        return ()
    if isinstance(raw, str):
        raw = json.loads(raw) if raw.strip() else []
    if isinstance(raw, (list, tuple)):
        return tuple(str(item) for item in raw)
    return ()


def _num_modified_files(row: Mapping[str, Any]) -> int:
    """Count files the gold patch modifies.

    ``meta.num_modified_files`` is 0 for every leaderboard row, so the count is
    derived from the ``patch`` diff headers (the authoritative source).
    """
    meta_val = _row_meta(row).get("num_modified_files")
    if isinstance(meta_val, int) and meta_val > 0:
        return meta_val
    return len(extract_patch_paths(row.get("patch") or "")[0]) + len(
        extract_patch_paths(row.get("patch") or "")[1]
    )


def load_rebench_row(parquet_path: Path, instance_id: str) -> Mapping[str, Any]:
    """Return the single leaderboard row for ``instance_id`` or raise if absent."""
    rows = _read_parquet_rows(parquet_path)
    matches = [row for row in rows if str(row.get("instance_id") or "") == instance_id]
    if not matches:
        raise EvalHarnessError(f"SWE-rebench instance_id not found in parquet: {instance_id}")
    return matches[0]


def build_rebench_bundle(
    row: Mapping[str, Any],
    *,
    workspace_dir: Path,
) -> RebenchTaskBundle:
    """Build a :class:`RebenchTaskBundle` from one leaderboard row (pure, no I/O)."""
    cfg = _row_install_config(row)
    problem_statement = str(row.get("problem_statement") or "").strip()
    pr_description = _pr_description(row)

    modified, created = extract_patch_paths(row.get("test_patch") or "")
    test_files = tuple(sorted(set(modified) | set(created)))
    num_files = _num_modified_files(row)

    return RebenchTaskBundle(
        instance_id=str(row.get("instance_id") or ""),
        repo=str(row.get("repo") or ""),
        base_commit=str(row.get("base_commit") or ""),
        created_at=str(row.get("created_at") or ""),
        image=str(row.get("docker_image") or row.get("image_name") or ""),
        instruction_md=compose_rebench_instruction(problem_statement),
        pr_description=pr_description,
        workspace_dir=Path(workspace_dir),
        patch=str(row.get("patch") or ""),
        test_patch=str(row.get("test_patch") or ""),
        fail_to_pass=_test_list(row, "FAIL_TO_PASS"),
        pass_to_pass=_test_list(row, "PASS_TO_PASS"),
        test_cmd=str(cfg.get("test_cmd") or ""),
        log_parser=str(cfg.get("log_parser") or ""),
        num_modified_files=num_files,
        selected_test_files=test_files,
    )


def _pr_description(row: Mapping[str, Any]) -> str:
    """Best-effort human-readable issue description (neutral; no leakage).

    Prefers the raw ``problem_statement``; never returns ``hints_text`` or
    ``interface``.
    """
    statement = str(row.get("problem_statement") or "").strip()
    return statement


def select_preregistered_candidates(
    parquet_path: Path,
    *,
    include_interface: bool = False,
    min_modified_files: int = DEFAULT_MIN_MODIFIED_FILES,
    max_p2p: int = DEFAULT_MAX_P2P,
    min_f2p: int = DEFAULT_MIN_F2P,
    prefer_latest: bool = True,
) -> list[dict[str, Any]]:
    """Deterministic, strictly outcome-independent pre-registered candidate ranking.

    Filters to resolvable, in-scope rows (enough files changed, bounded
    ``PASS_TO_PASS``, at least one ``FAIL_TO_PASS``; optionally requiring a
    non-empty ``interface``) and keeps **one row per unique ``repo``**, then
    sorts by ``created_at`` descending (when ``prefer_latest``), then
    ``num_modified_files`` descending, then ``instance_id`` ascending. No
    field that could depend on a resolution outcome (the answer) is read.
    """
    rows = _read_parquet_rows(parquet_path)
    best_by_repo: dict[str, dict[str, Any]] = {}
    for row in rows:
        f2p = len(_test_list(row, "FAIL_TO_PASS"))
        p2p = len(_test_list(row, "PASS_TO_PASS"))
        nfiles = _num_modified_files(row)
        if f2p < min_f2p or p2p > max_p2p or nfiles < min_modified_files:
            continue
        if include_interface and not str(row.get("interface") or "").strip():
            continue
        repo = str(row.get("repo") or "")
        if not repo:
            continue
        cand = {
            "instance_id": str(row.get("instance_id") or ""),
            "repo": repo,
            "base_commit": str(row.get("base_commit") or ""),
            "created_at": str(row.get("created_at") or ""),
            "image": str(row.get("docker_image") or row.get("image_name") or ""),
            "num_modified_files": nfiles,
            "fail_to_pass_count": f2p,
            "pass_to_pass_count": p2p,
            "has_interface": bool(str(row.get("interface") or "").strip()),
            "test_cmd": str(_row_install_config(row).get("test_cmd") or ""),
            "log_parser": str(_row_install_config(row).get("log_parser") or ""),
        }
        cur = best_by_repo.get(repo)
        if cur is None or _candidate_sort_key(cand, prefer_latest) < _candidate_sort_key(
            cur, prefer_latest
        ):
            best_by_repo[repo] = cand

    ranked = list(best_by_repo.values())
    ranked.sort(key=lambda c: _candidate_sort_key(c, prefer_latest))
    return ranked


def _candidate_sort_key(
    cand: Mapping[str, Any], prefer_latest: bool
) -> tuple[tuple[int, ...], int, str]:
    """Deterministic ranking key: ``(created_at, num_modified_files, instance_id)``.

    ``created_at`` (ISO-ish ``YYYY-MM-DD HH:MM:SS``) is lexicographically
    sortable, so a per-character ordinal tuple gives the same order. It sorts
    descending (latest first) when ``prefer_latest`` by negating each ordinal;
    otherwise ascending. ``num_modified_files`` always sorts descending;
    ``instance_id`` ascending. Empty timestamps sort last when descending and
    first when ascending.
    """
    raw = str(cand.get("created_at") or "")
    if prefer_latest:
        created_key: tuple[int, ...] = tuple(-ord(c) for c in raw) if raw else (0,)
    else:
        created_key = tuple(ord(c) for c in raw) if raw else (-1,)
    return (
        created_key,
        -int(cand.get("num_modified_files") or 0),
        str(cand.get("instance_id") or ""),
    )


# ---------------------------------------------------------------------------
# Patch path extraction
# ---------------------------------------------------------------------------
def extract_patch_paths(patch_text: str) -> tuple[list[str], list[str]]:
    """Parse a unified diff into ``(modified_or_deleted, newly_created)`` paths.

    A path is "newly created" when its ``a/`` side is ``/dev/null`` (new file);
    it is "modified or deleted" otherwise (including ``b/ == /dev/null``
    deletions). Paths are returned repo-relative (``a/``/``b/`` prefixes
    stripped, leading ``./`` removed) in first-appearance order, de-duplicated.

    The ``a/`` and ``b/`` sides are read from the block's ``--- a/…`` /
    ``+++ b/…`` header lines (the canonical unified-diff form, where a new
    file's ``/dev/null`` marker lives on the ``---`` line, *not* the
    ``diff --git`` header), falling back to the ``diff --git`` operands when
    a header line is absent. Reading only the ``diff --git`` line misclassifies
    every created file (whose marker is on the ``---`` line) as a modification.
    """
    modified: list[str] = []
    created: list[str] = []
    seen_m: set[str] = set()
    seen_c: set[str] = set()

    def _clean(p: str) -> str:
        p = _DIFF_PREFIX_RE.sub("", p.strip())
        # Strip a trailing tab-separated git timestamp (``--- a/f.py 12:00:01
        # +0000``) so the path alone survives; without this the reset snippet
        # targets a bogus path and silently no-ops.
        p = _GIT_HEADER_TS_RE.sub("", p).strip()
        # Iteratively drop leading ``./`` segments (NOT ``lstrip("./")``, which
        # mangles root dotfiles: ``./.eslintrc`` must become ``.eslintrc``, not
        # ``eslintrc``).
        while p.startswith("./"):
            p = p.removeprefix("./")
        return p

    cur_a: str | None = None
    cur_b: str | None = None
    in_header = False

    def _flush() -> None:
        nonlocal cur_a, cur_b, in_header
        a = cur_a or ""
        b = cur_b or ""
        a_null = a == _UNTRACKED_MARKER
        b_null = b == _UNTRACKED_MARKER
        if a_null and not b_null:
            # new file (a-side /dev/null)
            if b and b not in seen_c:
                seen_c.add(b)
                created.append(b)
        elif not a_null and b_null:
            # deleted file (b-side /dev/null)
            if a and a not in seen_m:
                seen_m.add(a)
                modified.append(a)
        else:
            # modified (both sides real files)
            path = b or a
            if path and path not in seen_m:
                seen_m.add(path)
                modified.append(path)
        cur_a = None
        cur_b = None
        in_header = False

    for line in (patch_text or "").splitlines():
        if line.startswith("diff --git "):
            if cur_a is not None or cur_b is not None:
                _flush()
            parts = line.split()
            if len(parts) >= 4:
                cur_a = _clean(parts[2])
                cur_b = _clean(parts[3])
            in_header = True
        elif in_header:
            if line.startswith("--- "):
                cur_a = _clean(line[4:])
            elif line.startswith("+++ "):
                cur_b = _clean(line[4:])
            elif line.startswith("@@"):
                in_header = False
    if cur_a is not None or cur_b is not None:
        _flush()
    return modified, created


# ---------------------------------------------------------------------------
# Pytest status parsing
# ---------------------------------------------------------------------------
# pytest short-summary (``-rA``) and verbose per-test lines. The status keyword
# is either leading (``-rA``: ``FAILED path::node reason``) or trailing
# (verbose: ``path::node  PASSED``). Node ids may be parametrized with ``[...]``
# (which can contain spaces) and may be prefixed by a leading ``./``.
_STATUS_KEYWORDS: tuple[str, ...] = (
    "PASSED",
    "FAILED",
    "ERROR",
    "XFAIL",
    "XPASS",
    "SKIPPED",
    "WARNING",
)

# ``path::node`` where ``path`` is a filesystem path (may contain ``/``) and
# ``node`` is a test name optionally followed by parametrized brackets. Used to
# pull the node out of a verbose (status-trailing) line.
_VERBOSE_NODE_RE = re.compile(r"^(?:\./)?(?P<node>.+?)\s+(?P<status>\w+)\s*$")


def _collapse_bracket_spaces(node: str) -> str:
    """Normalize a node id so ``-rA``/verbose forms compare equal to a bundle node.

    Strips a leading ``./``, turns any internal newline into a space, collapses
    runs of whitespace to a single space, and normalises spacing immediately
    inside ``[...]``/``(...)`` brackets. This makes the ``-rA`` short-summary
    pretty-printing (extra spaces inside a parametrized ``[...]``) and a bundle
    node (single spaces) compare equal, while preserving meaningful spaces in
    ordinary (non-bracket) text such as a FAILED reason.
    """
    key = node
    if key.startswith("./"):
        key = key[2:]
    key = key.replace("\r", " ").replace("\n", " ")
    out: list[str] = []
    in_bracket = 0
    prev_space = False
    for ch in key:
        if ch in "[(":
            in_bracket += 1
            prev_space = False
            out.append(ch)
        elif ch in "])":
            if in_bracket:
                in_bracket -= 1
            prev_space = False
            out.append(ch)
        elif ch.isspace():
            if not prev_space:
                out.append(" ")
            prev_space = True
        else:
            prev_space = False
            out.append(ch)
    return "".join(out).strip()


def _line_leading_status(line: str) -> str | None:
    """Return the status keyword if ``line`` starts with one (``-rA`` form)."""
    for kw in _STATUS_KEYWORDS:
        if line == kw or line.startswith(kw + " "):
            return kw
    return None


def _line_trailing_status(line: str) -> str | None:
    """Return the status keyword if ``line`` ends with one (verbose form)."""
    m = _VERBOSE_NODE_RE.match(line)
    if m is None:
        return None
    if m.group("status") in _STATUS_KEYWORDS:
        return m.group("status")
    return None


def parse_rebench_pytest_statuses(
    stdout: str,
    stderr: str,
    *,
    bundle_nodes: Sequence[str] = (),
) -> dict[str, str]:
    """Parse pytest ``-rA`` and verbose per-test lines into ``{node: status}``.

    Matching is driven by the bundle node lists (``bundle_nodes`` = union of
    ``fail_to_pass`` and ``pass_to_pass``) so the parser only needs to classify
    the specific nodes the grader cares about, never enumerate every node.
    Both the ``-rA`` short-summary form (status leading) and the verbose
    per-test form (status trailing) are recognised; parametrized ``[...]``
    names (including embedded spaces and newlines) and a leading ``./`` are
    handled by bracket-space collapsing. A node is never downgraded from a
    ``PASSED`` status by a later weaker line.
    """
    statuses: dict[str, str] = {}
    combined = f"{stdout or ''}\n{stderr or ''}"

    def _record(key: str, status: str) -> None:
        prev = statuses.get(key)
        if prev is None or _status_rank(status) > _status_rank(prev):
            statuses[key] = status

    for raw_line in combined.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        leading = _line_leading_status(line)
        if leading is not None:
            body = line[len(leading) :].strip()
            body_c = _collapse_bracket_spaces(body)
            matched = False
            for bnode in bundle_nodes:
                norm = _collapse_bracket_spaces(bnode)
                # ``body`` is the node itself (PASSED) or the node followed by a
                # space-delimited reason (FAILED/ERROR); for ``ERROR`` lines the
                # node may trail an ``at setup of``-style prefix.
                if (
                    body_c == norm
                    or body_c.startswith(norm + " ")
                    or (leading == "ERROR" and body_c.endswith(norm))
                ):
                    _record(norm, leading)
                    matched = True
                    break
            if matched:
                continue

        trailing = _line_trailing_status(line)
        if trailing is not None:
            m = _VERBOSE_NODE_RE.match(line)
            node_c = _collapse_bracket_spaces(m.group("node")) if m else line
            for bnode in bundle_nodes:
                if _collapse_bracket_spaces(bnode) == node_c:
                    _record(node_c, trailing)
                    break

    return statuses


def _status_rank(status: str) -> int:
    """Ordering used so a stronger status is never downgraded by a weaker one."""
    return {"PASSED": 3, "XFAIL": 2, "FAILED": 2, "ERROR": 2, "XPASS": 1, "SKIPPED": 0}.get(
        status, -1
    )


def parse_rebench_grader_output(
    stdout: str,
    stderr: str,
    *,
    exit_code: int | None,
    duration_s: float,
    fail_to_pass: Sequence[str],
    pass_to_pass: Sequence[str],
    image: str,
    patch_empty: bool,
    timed_out: bool = False,
    timeout_s: float = 0.0,
) -> V2GradeResult:
    """Grade SWE-rebench pytest output into a :class:`V2GradeResult`.

    Resolution requires the container to have run cleanly (no timeout, exit 0,
    sandbox ``passed``) AND every ``fail_to_pass`` node to be ``PASSED`` AND
    every ``pass_to_pass`` node to be ``PASSED``.
    """
    bundle_nodes = tuple(list(fail_to_pass) + list(pass_to_pass))
    statuses = parse_rebench_pytest_statuses(stdout, stderr, bundle_nodes=bundle_nodes)

    f2p_total = len(fail_to_pass)
    p2p_total = len(pass_to_pass)
    # ``statuses`` is keyed by collapsed bundle node, so a direct lookup tells us
    # whether that specific node is PASSED (and thus in ``statuses`` at all).
    f2p_passed = sum(
        1 for n in fail_to_pass if statuses.get(_collapse_bracket_spaces(n)) == "PASSED"
    )
    p2p_passed = sum(
        1 for n in pass_to_pass if statuses.get(_collapse_bracket_spaces(n)) == "PASSED"
    )
    pass_count = sum(1 for st in statuses.values() if st == "PASSED")
    fail_count = sum(1 for st in statuses.values() if st in ("FAILED", "ERROR"))

    base_outcome = classify_outcome(
        exit_code,
        stdout,
        stderr,
        duration_s=duration_s,
        timed_out=timed_out,
        timeout_s=timeout_s,
    )
    outcome_status = base_outcome.status
    resolved = (
        not timed_out
        and exit_code == 0
        and base_outcome.status == "passed"
        and f2p_total > 0
        and f2p_passed == f2p_total
        and p2p_passed == p2p_total
    )
    if outcome_status == "passed" and not resolved:
        outcome_status = "failed"

    sandbox_outcome = SandboxOutcome(
        status=outcome_status,
        pass_count=pass_count,
        fail_count=fail_count,
        failure_summary="" if resolved else base_outcome.failure_summary,
        exit_code=exit_code,
        duration_s=round(duration_s, 6),
        stdout=stdout[-8000:],
        stderr=stderr[-4000:],
    )
    return V2GradeResult(
        resolved=resolved,
        sandbox_outcome=sandbox_outcome,
        fail_to_pass_passed=f2p_passed,
        fail_to_pass_total=f2p_total,
        pass_to_pass_passed=p2p_passed,
        pass_to_pass_total=p2p_total,
        image=image,
        patch_empty=patch_empty,
    )


def _ensure_pytest_rA(test_cmd: str) -> str:
    """Return ``test_cmd`` neutralised for grading with ``-rA`` guaranteed.

    Two defensive normalisations, applied only to pytest invocations (a
    non-pytest command is returned verbatim):

    * a leading ``cd <dir>`` prefix is dropped (``;``/``&&``-separated or
      bare). The grader ``cd``s into the detected ``$REPO_ROOT`` itself, so a
      hardcoded prefix such as ``cd /repo`` must not steer a test run into a
      different tree when the detected git root is ``/testbed`` or ``/app``.
    * ``-rA`` is appended when the command is a pytest invocation that does
      not already request the short summary, so the status parser always
      receives per-node lines.

    A command is treated as a pytest invocation only when ``pytest`` (or
    ``python -m pytest`` / ``python3 -m pytest``) is the executed command
    *token* after any leading ``cd`` prefix — a substring check would wrongly
    neutralise / rewrite a non-pytest command that merely mentions "pytest"
    (e.g. ``bash test.sh # pytest wrapper``) and hand it a stray ``-rA``.
    """
    cmd = (test_cmd or "").strip()
    if not cmd:
        return cmd

    tokens = cmd.split()
    if tokens[0] == "cd" and len(tokens) >= 3:
        remainder = " ".join(tokens[2:])
        if ";" in remainder or "&&" in remainder:
            parts = re.split(r"\s*(?:&&|;)\s*", remainder)
            rest = [part.strip() for part in parts if part.strip()]
        else:
            rest = [remainder.strip()]
        cmd = " ".join(rest)
        tokens = cmd.split()

    if not _is_pytest_cmd(tokens):
        return cmd

    if "-rA" in tokens or "-r" in tokens:
        return cmd
    return f"{cmd} -rA"


def _is_pytest_cmd(tokens: list[str]) -> bool:
    """True when the (post-``cd``) command tokens launch ``pytest``.

    Matches bare ``pytest``, ``python -m pytest``, and ``python3 -m pytest``
    (the ``-m`` value being ``pytest``). Never matches a command that merely
    contains "pytest" as a word somewhere else.
    """
    if not tokens:
        return False
    if tokens[0] in ("python", "python3") and len(tokens) >= 3:
        return tokens[1] == "-m" and tokens[2] == "pytest"
    return tokens[0] == "pytest"


# ---------------------------------------------------------------------------
# Workspace extraction from image
# ---------------------------------------------------------------------------
def extract_workspace_from_image(
    image: str,
    workspace_dir: Path,
    *,
    force: bool = False,
    timeout_s: float = 600.0,
) -> Path:
    """Extract a clean repo working tree from ``image`` into ``workspace_dir``.

    Probes ``/repo``, ``/testbed``, ``/app`` inside the container (via
    ``docker run --rm --entrypoint ""``) to find the git root, then copies the
    working tree (excluding ``.git``) to ``workspace_dir`` while preserving
    symlinks (safe on WSL/Windows without breaking M1 ``build_graph``) and drops
    a ``.patchwork-ready`` marker. Idempotent: returns the existing directory
    unless ``force`` is set.
    """
    marker = workspace_dir / ".patchwork-ready"
    if marker.is_file() and not force:
        return workspace_dir
    if force:
        if workspace_dir.is_symlink() or workspace_dir.is_file():
            workspace_dir.unlink()
        elif workspace_dir.exists():
            shutil.rmtree(workspace_dir, ignore_errors=True)
    elif workspace_dir.exists():
        raise EvalHarnessError(f"workspace exists without marker; pass force=True: {workspace_dir}")

    available, detail = is_docker_available()
    if not available:
        raise EvalHarnessError(f"Docker unavailable: {detail}")
    docker_bin = shutil.which("docker") or "docker"

    root = _probe_container_repo_root(docker_bin, image, timeout_s=60.0)
    _LOGGER.info("Extracting workspace for %s from container root %s", image, root)

    staging = workspace_dir.parent / f".staging-{uuid.uuid4().hex[:8]}"
    staging.mkdir(parents=True, exist_ok=True)
    try:
        res = subprocess.run(
            [
                docker_bin,
                "run",
                "--rm",
                "--entrypoint",
                "",
                "--network",
                "none",
                image,
                "/bin/tar",
                "--exclude=.git",
                "-cf",
                "-",
                "-C",
                root,
                ".",
            ],
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
        if res.returncode != 0:
            err = (res.stderr or b"").decode("utf-8", errors="replace")
            raise EvalHarnessError(f"container tar failed for {image}: {err[-500:]}")
        staging_path = staging / "payload.tar"
        staging_path.write_bytes(res.stdout)

        # Extract preserving symlinks (tar does this by default on extract).
        # Unreadable or broken symlink targets inside the image cannot be
        # materialised on Windows/WSL drives; tolerate those individual entries
        # but still fail on any other host-side error.
        workspace_dir.mkdir(parents=True, exist_ok=True)
        ext_env = dict(os.environ)
        ext_env.setdefault("TMPDIR", "/tmp")
        ext = subprocess.run(
            ["tar", "-xf", str(staging_path), "-C", str(workspace_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
            env=ext_env,
        )
        if ext.returncode != 0:
            err = ext.stderr or ""
            benign = "No such file or directory" in err or "Cannot stat" in err
            if not benign or not any(workspace_dir.iterdir()):
                raise EvalHarnessError(f"host tar extract failed: {err[-500:]}")
            _LOGGER.warning(
                "tolerated unreadable/broken symlink entries while extracting %s: %s",
                image,
                err[-200:],
            )
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    if not any(workspace_dir.iterdir()):
        raise EvalHarnessError(f"workspace extraction produced an empty tree: {workspace_dir}")
    marker.write_text(f"ok\nroot={root}\n", encoding="utf-8")
    return workspace_dir


def _probe_container_repo_root(docker_bin: str, image: str, *, timeout_s: float = 60.0) -> str:
    """Return the repo root of ``image``: first of ``/repo /testbed /app`` with ``.git``.

    Falls back to whichever candidate directory exists (not necessarily a git
    root) and, last, to ``/`` -- mirroring the grader's ``_detect_repo_root_cmd``
    chain so extraction and grading agree on the root.
    """

    def _probe(bash_cmd: str) -> str:
        res = subprocess.run(
            [
                docker_bin,
                "run",
                "--rm",
                "--entrypoint",
                "",
                "--network",
                "none",
                image,
                "/bin/bash",
                "-c",
                bash_cmd,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
        out = (res.stdout or "").strip()
        for cand in _REBENCH_ROOT_CANDIDATES:
            if out == cand:
                return cand
        return ""

    root = _probe(
        'for d in /repo /testbed /app; do if [ -d "$d/.git" ]; then echo "$d"; break; fi; done'
    )
    if root:
        return root
    root = _probe(
        'for d in /repo /testbed /app; do if [ -d "$d" ]; then echo "$d"; break; fi; done'
    )
    if root:
        return root
    return "/"


# ---------------------------------------------------------------------------
# Grading
# ---------------------------------------------------------------------------
def _detect_repo_root_cmd() -> str:
    """Shell snippet that sets ``REPO_ROOT`` to the first candidate with a ``.git`` dir.

    Probes ``/repo`` -> ``/testbed`` -> ``/app`` in order via an ``if``/``else if``
    chain (first match wins, only one branch executes). If none has a ``.git``
    directory it falls back to whichever candidate dir exists, else ``/``. The
    chain is ``;``-separated and each ``fi`` is prefixed by ``;`` so the snippet
    inlines cleanly and passes ``bash -n``.
    """
    chain_parts: list[str] = []
    for cand in _REBENCH_ROOT_CANDIDATES:
        chain_parts.append(f'if [ -d "{cand}/.git" ]; then REPO_ROOT="{cand}"; else')
    for cand in _REBENCH_ROOT_CANDIDATES:
        chain_parts.append(f'if [ -d "{cand}" ]; then REPO_ROOT="{cand}"; else')
    inner = " ".join(chain_parts) + ' REPO_ROOT="/"'
    inner += "; fi" * len(chain_parts)
    return 'REPO_ROOT=""; ' + inner


def _reset_test_files_cmd(test_patch: str) -> str:
    """Shell snippet that restores every test file to the state the ``test_patch`` expects.

    The reset must leave each test file in exactly the state the official
    ``test_patch`` will be applied from, so the candidate's edits to test files
    never leak into grading. The required action depends on the test file's
    role *in the test_patch* (recomputed via ``extract_patch_paths``):

    * **modified** (``a/`` side is a real file): the file exists at the base
      commit and the test_patch *changes* it. It must be restored to its base
      content (``git checkout --``) and any candidate copy cleaned
      (``git clean -f``) but **must survive**: deleting it makes the
      subsequent ``git apply``/``patch`` fail with "No such file or directory"
      (rc 124) — the exact failure this snippet used to cause.
    * **created** (``a/`` side is ``/dev/null``): the file does not exist at
      the base and the test_patch *adds* it. Any copy the candidate created
      must be removed (``rm -f``) so the create applies cleanly.

    (A ``b/``-side ``/dev/null`` entry — a file the test_patch *deletes* — is a
    "modified" entry and is correctly handled by the restore path above.)
    """
    modified, created = extract_patch_paths(test_patch)
    cmds: list[str] = []
    for p in modified:
        escaped = p.replace("'", "'\\''")
        cmds.append(f"git checkout -- '{escaped}' 2>/dev/null || true")
        cmds.append(f"git clean -f -- '{escaped}' 2>/dev/null || true")
    for p in created:
        escaped = p.replace("'", "'\\''")
        cmds.append(f"rm -f -- '{escaped}' 2>/dev/null || true")
    return " && ".join(cmds) if cmds else "true"


def _grade_container_script(bundle: RebenchTaskBundle, *, apply_candidate: bool = True) -> str:
    """Compose the container-side grading script for SWE-rebench.

    ``apply_candidate`` (default True) selects whether a candidate-patch step is
    emitted. The empty/verification leg calls it with ``apply_candidate=False``
    so the script resets the tree, applies only the ``test_patch``, and runs
    ``test_cmd`` — measuring the base+``test_patch`` outcome directly.

    The script reads a single stdin stream delimited by sentinel markers,
    splitting it into the candidate patch and the test patch. It then detects
    the repo root (``/repo`` -> ``/testbed`` -> ``/app`` where ``.git`` exists),
    resets the repo to a clean tree, optionally applies the candidate patch
    (``git apply --whitespace=nowarn`` else ``patch -p1``; skipped when
    ``apply_candidate`` is False), performs a role-aware test-file reset,
    applies the test patch, and runs ``test_cmd`` via ``/bin/bash -lc`` with
    ``set +u`` and guaranteed ``-rA``.
    """
    reset_cmd = _reset_test_files_cmd(bundle.test_patch)
    test_cmd = _ensure_pytest_rA(bundle.test_cmd)

    candidate_block = ""
    if apply_candidate:
        candidate_block = (
            "if ! git apply --whitespace=nowarn /pw/candidate.patch 2>/tmp/apply.err; then\n"
            "  if ! patch -p1 < /pw/candidate.patch 2>>/tmp/apply.err; then\n"
            "    cat /tmp/apply.err >&2\n"
            "    exit 125\n"
            "  fi\n"
            "fi\n"
        )

    return (
        "set +u\n"
        "set -o pipefail\n" + _detect_repo_root_cmd() + "\n"
        "cd \"$REPO_ROOT\" || { echo 'No repo root' >&2; exit 126; }\n"
        "mkdir -p /logs/verifier\n"
        "git checkout -- . 2>/dev/null || true\n"
        "git clean -fd 2>/dev/null || true\n" + candidate_block + f"{reset_cmd}\n"
        "if ! git apply --whitespace=nowarn /pw/test_patch.diff 2>/tmp/test_apply.err; then\n"
        "  if ! patch -p1 < /pw/test_patch.diff 2>>/tmp/test_apply.err; then\n"
        "    cat /tmp/test_apply.err >&2\n"
        "    exit 124\n"
        "  fi\n"
        "fi\n"
        "set +e\n"
        'bash -lc \'set +u; cd "$REPO_ROOT"; ' + _quote_shell(test_cmd) + "'\n"
        "rc=$?\n"
        'echo "PW_REBENCH_RC=$rc"\n'
        "exit $rc\n"
    )


def _quote_shell(cmd: str) -> str:
    """Quote a command for embedding inside a single-quoted ``bash -c`` body."""
    return cmd.replace("'", "'\\''")


def grade_patch_rebench(
    bundle: RebenchTaskBundle,
    patch_text: str,
    *,
    timeout_s: float = 240.0,
    memory_limit: str = "4g",
    cpus: float = 2.0,
    apply_candidate: bool = True,
) -> V2GradeResult:
    """Grade ``patch_text`` inside the official SWE-rebench instance container.

    Uses ``--rm -i --network none --memory <limit> --cpus <cpus>``. The script
    detects the repo root dynamically, optionally applies the candidate patch
    (``git apply --whitespace=nowarn`` falling back to ``patch -p1``; skipped
    when ``apply_candidate`` is False), performs a role-aware test-file reset,
    applies the bundle ``test_patch``, and runs ``test_cmd`` via ``/bin/bash -lc``
    with ``set +u`` and guaranteed ``-rA``.

    An empty ``patch_text`` with ``apply_candidate=False`` (the gold/empty
    verification "empty" leg) is still **run in the container** so the real
    base+``test_patch`` outcome is measured — not a short-circuited fabricated
    ``0``-count result.
    """
    if not patch_text.strip():
        if apply_candidate:
            # A candidate agent that produced no patch cannot resolve.
            return V2GradeResult(
                resolved=False,
                sandbox_outcome=SandboxOutcome(
                    status="failed",
                    failure_summary="empty patch diff generated by agent",
                ),
                fail_to_pass_passed=0,
                fail_to_pass_total=len(bundle.fail_to_pass),
                pass_to_pass_passed=0,
                pass_to_pass_total=len(bundle.pass_to_pass),
                image=bundle.image,
                patch_empty=True,
            )
        # ``apply_candidate=False`` with an empty patch is the explicit
        # base+test_patch verification run: fall through and execute the
        # container without any candidate-patch step.

    available, detail = is_docker_available()
    if not available:
        return V2GradeResult(
            resolved=False,
            sandbox_outcome=SandboxOutcome(status="unavailable", failure_summary=detail),
            fail_to_pass_passed=0,
            fail_to_pass_total=len(bundle.fail_to_pass),
            pass_to_pass_passed=0,
            pass_to_pass_total=len(bundle.pass_to_pass),
            image=bundle.image,
            patch_empty=not patch_text.strip(),
        )

    docker_bin = shutil.which("docker") or "docker"
    cname = f"pw-rebench-{uuid.uuid4().hex[:12]}"
    container_script = _grade_container_script(bundle, apply_candidate=apply_candidate)

    with tempfile.TemporaryDirectory(prefix="pw-rebench-") as td:
        td_path = Path(td)
        if apply_candidate:
            cand_file = td_path / "candidate.patch"
            cand_file.write_text(patch_text, encoding="utf-8")
        test_file = td_path / "test_patch.diff"
        test_file.write_text(bundle.test_patch, encoding="utf-8")

        proc = _run_docker_grade(
            docker_bin=docker_bin,
            cname=cname,
            image=bundle.image,
            container_script=container_script,
            mount_dir=td_path,
            timeout_s=timeout_s,
            memory_limit=memory_limit,
            cpus=cpus,
        )

    return parse_rebench_grader_output(
        proc.stdout,
        proc.stderr,
        exit_code=proc.returncode,
        duration_s=proc.duration_s,
        fail_to_pass=bundle.fail_to_pass,
        pass_to_pass=bundle.pass_to_pass,
        image=bundle.image,
        patch_empty=not patch_text.strip(),
        timed_out=proc.timed_out,
        timeout_s=timeout_s,
    )


class _GradeRunResult:
    __slots__ = ("stdout", "stderr", "returncode", "duration_s", "timed_out")

    def __init__(
        self,
        stdout: str,
        stderr: str,
        returncode: int | None,
        duration_s: float,
        timed_out: bool,
    ) -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.duration_s = duration_s
        self.timed_out = timed_out


def _run_docker_grade(
    *,
    docker_bin: str,
    cname: str,
    image: str,
    container_script: str,
    mount_dir: Path,
    timeout_s: float,
    memory_limit: str,
    cpus: float,
) -> _GradeRunResult:
    cmd = [
        docker_bin,
        "run",
        "--rm",
        "-i",
        "--name",
        cname,
        "--network",
        "none",
        "--memory",
        memory_limit,
        "--cpus",
        str(cpus),
        "-e",
        "TMPDIR=/tmp",
        "-v",
        f"{mount_dir.resolve()}:/pw:ro",
        image,
        "/bin/bash",
        "-c",
        container_script,
    ]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            input=None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
        return _GradeRunResult(
            proc.stdout,
            proc.stderr,
            proc.returncode,
            round(time.monotonic() - t0, 6),
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        duration_s = time.monotonic() - t0
        _force_remove(docker_bin, cname)
        stdout = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        return _GradeRunResult(stdout, stderr, None, duration_s, timed_out=True)


def _force_remove(docker_bin: str, cname: str) -> None:
    try:
        subprocess.run(
            [docker_bin, "rm", "-f", cname],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15.0,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


# ---------------------------------------------------------------------------
# Gold / empty verification
# ---------------------------------------------------------------------------
def verify_rebench_gold_and_empty(
    bundle: RebenchTaskBundle,
    *,
    timeout_s: float = 240.0,
) -> dict[str, Any]:
    """Verify gold-patch resolution and empty-patch rejection for a bundle.

    Confirms the task is well-formed for evaluation: the gold ``patch`` (plus
    ``test_patch``) must resolve (``resolved=True``) while the base commit with
    only the ``test_patch`` applied (no candidate patch — run for real, not
    short-circuited) must **fail** at least one ``FAIL_TO_PASS`` test
    (``empty_resolved=False``). Returns a structured verification dict.
    """
    gold_grade = grade_patch_rebench(bundle, bundle.patch, timeout_s=timeout_s)
    empty_grade = grade_patch_rebench(bundle, "", timeout_s=timeout_s, apply_candidate=False)

    return {
        "instance_id": bundle.instance_id,
        "image": bundle.image,
        "gold_resolved": bool(gold_grade.resolved),
        "empty_resolved": bool(empty_grade.resolved),
        "gold": gold_grade.to_dict(),
        "empty": empty_grade.to_dict(),
        "valid": bool(gold_grade.resolved) and (not empty_grade.resolved),
    }


# ---------------------------------------------------------------------------
# M4 telemetry: finish-length hits + out-of-/tmp bash edits
# ---------------------------------------------------------------------------
def extract_finish_length_hits(messages: Sequence[Mapping[str, Any]]) -> int:
    """Count assistant turns whose response ``finish_reason`` was ``"length"``."""
    hits = 0
    for msg in messages:
        if msg.get("role") != "assistant":
            continue
        extra = msg.get("extra") or {}
        resp = extra.get("response") or {}
        if resp.get("finish_reason") == "length":
            hits += 1
    return hits


def extract_bash_tracked_edits(
    messages: Sequence[Mapping[str, Any]],
) -> list[str]:
    """Return ``bash`` tool-call commands that genuinely mutate files outside ``/tmp/``.

    A command is flagged only when it performs a *real* file mutation targeting
    a path outside ``/tmp/``: ``sed -i``, ``patch``/``git apply``, an output
    redirect (``>``/``>>``; fd redirects such as ``2>&1`` and ``/dev/null`` are
    not writes), ``python``/``python3`` invoked with ``-c`` or a ``<<`` heredoc
    *and* an output redirect, or ``mv``/``cp``/``rm``/``rmdir``/``touch``/``ln``/
    ``tee`` with a path argument outside ``/tmp/``. Commands whose mutations all
    target ``/tmp/`` (or ``/dev/null``) are ignored, as are read-only commands
    (``pytest``, ``git status``/``log``/``diff``, ``git stash``, ``sed -n``,
    ``grep``/``rg``/``find``). This is a provenance audit for the dual-tool
    harness: it records out-of-``/tmp/`` mutations so a reviewer can confirm
    edits went through the editor tool rather than ad-hoc shell writes.
    """
    flagged: list[str] = []
    for msg in messages:
        for tc in msg.get("tool_calls") or []:
            if not isinstance(tc, Mapping):
                continue
            fn = tc.get("function") or {}
            if fn.get("name") != "bash":
                continue
            raw_args = fn.get("arguments") or ""
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except (ValueError, TypeError):
                args = {}
            cmd = str(args.get("command") or "") if isinstance(args, Mapping) else ""
            if cmd and _writes_outside_tmp(cmd):
                flagged.append(cmd)
    return flagged


def _writes_outside_tmp(cmd: str) -> bool:
    """Heuristic: does ``cmd`` genuinely mutate a file outside ``/tmp/``?

    Flags *file-mutating* commands only: (1) an output redirect (``>``/``>>``;
    fd redirects such as ``2>&1`` and writes to ``/dev/null`` are not writes);
    (2) ``sed -i`` / ``patch`` / ``git apply``; (3) ``mv``/``cp``/``rm``/``rmdir``/
    ``touch``/``ln``/``tee`` with a path argument outside ``/tmp/``; (4) ``dd`` /
    ``install`` / ``rsync`` invocations; (5) ad-hoc ``python``/``python3``
    execution (``-c`` inline code or a ``<<`` heredoc), which can only write
    files through the interpreter. Read-only commands (``pytest``, ``git
    status``/``log``/``diff``, ``git stash``, ``sed -n``, ``grep``/``rg``/
    ``find``, bare ``python /tmp/script.py``) and mutations that target only
    ``/tmp/`` are **not** flagged.
    """
    cmd = cmd.strip()
    if not cmd:
        return False

    tokens = cmd.split()

    # (1) output redirects: flag only if some target is outside /tmp/ and
    # /dev/ (fd redirects like ``2>&1`` and ``/dev/null`` writes are excluded
    # by ``_output_redirect_targets``; a command whose redirects all target
    # /tmp//dev/ does not mutate the repo).
    redirect_flags = [not _under_tmp_or_dev(t) for t in _output_redirect_targets(cmd)]
    if any(redirect_flags):
        return True

    has_heredoc = "<<" in cmd

    for i, tok in enumerate(tokens):
        base = tok.rsplit("/", 1)[-1]
        if base in _ALWAYS_MUTATING_VERBS:
            return True
        if base == "git":
            sub = next((t for t in tokens[i + 1 :] if not t.startswith("-")), "")
            if sub in _GIT_MUTATING_SUBCOMMANDS:
                return True
        if base == "sed":
            # ``-i`` / ``-i[.bak]`` are real in-place mutations; ``-n``/``-e``/
            # ``-E`` style options (read-only prints) stay unflagged.
            if any(t.startswith("-i") for t in tokens[i + 1 :]):
                return True
        if base in ("python", "python3"):
            # Ad-hoc script execution (``-c`` inline code or a ``<<`` heredoc) is
            # the tracked-edit pattern the audit targets: such code can only
            # write files via the interpreter, so any invocation is flagged.
            # A bare script-file invocation (``python /tmp/repro.py``) is not an
            # ad-hoc write and stays unflagged.
            if ("-c" in tokens[i + 1 :]) or has_heredoc:
                return True
        if base in _TARGET_VERBS:
            targets = [t for t in tokens[i + 1 :] if not t.startswith("-")]
            if any(not _under_tmp_or_dev(t) for t in targets):
                return True
    return False


# Re-export for convenience in tests / harness wiring.
__all__ = [
    "DEFAULT_MAX_P2P",
    "DEFAULT_MIN_F2P",
    "DEFAULT_MIN_MODIFIED_FILES",
    "DEFAULT_REBENCH_PARQUET",
    "DEFAULT_REBENCH_WORKSPACES",
    "RebenchTaskBundle",
    "build_rebench_bundle",
    "compose_rebench_instruction",
    "download_rebench_split",
    "extract_bash_tracked_edits",
    "extract_finish_length_hits",
    "extract_patch_paths",
    "extract_workspace_from_image",
    "grade_patch_rebench",
    "parse_rebench_grader_output",
    "parse_rebench_pytest_statuses",
    "select_preregistered_candidates",
    "verify_rebench_gold_and_empty",
]
