#!/usr/bin/env bash
# Fetch corpus-b (qutebrowser, GPL-3.0) into a TEMP directory.
#
# qutebrowser is NOT vendored into this repo (GPL-3.0; we do not redistribute
# it). This script clones a pinned SWE-bench Pro base commit at depth 1 into a
# temporary directory, records the sha + fetch date, and prints the path.
# The temp clone is never committed to this repository.
#
# Usage:
#   bash benchmarks/fetch_corpora.sh [sha]
#
# The default sha is the first qutebrowser base_commit of the SWE-bench Pro
# public split (ScaleAI/SWE-bench_Pro, version 2.0.0, fetched 2026-09-26).
set -euo pipefail

SHA="${1:-03fa9383833c6262b08a5f7c4930143e39327173}"
REPO="https://github.com/qutebrowser/qutebrowser.git"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/qutebrowser-corpus-b.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

echo "cloning $REPO @ $SHA (depth 1) into $TMP"
git init -q "$TMP"
git -C "$TMP" remote add origin "$REPO"
git -C "$TMP" fetch -q --depth 1 origin "$SHA"
git -C "$TMP" checkout -q FETCH_HEAD

# Record provenance (sha + date) post-clone; never committed to this repo.
{
  echo "corpus: qutebrowser/qutebrowser"
  echo "license: GPL-3.0 (not vendored; temp clone only)"
  echo "sha: $(git -C "$TMP" rev-parse HEAD)"
  echo "fetched: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "py_files: $(find "$TMP" -name '*.py' -not -path '*/.git/*' | wc -l)"
} > "$TMP/.corpus-b-provenance.txt"
cat "$TMP/.corpus-b-provenance.txt"

echo "path: $TMP"
