# Benchmarks: M1 corpora

Frozen source corpora used for M1 (code-graph) acceptance and later
M2/M5 retrieval benchmarks.

## corpus-a: `corpora/requests` (vendored, Apache-2.0)

`psf/requests` **2.34.2** snapshot, copied verbatim from the frozen POC
evidence (`defense/poc/patchwork-poc/requests`, untouched). 37 `.py` files.
Vendored under its original Apache-2.0 license (`corpora/requests/LICENSE`).

**Contamination threat (declared):** requests 2.34.2 is a widely-seen
codebase; LLM training corpora almost certainly contain it. Corpus-a results
are therefore framed as *pipeline-parity diagnostics* (POC parity: ≥787
nodes / ≥864 edges), never as claims about generalization. The contamination
statement is carried into the M5 pre-registration and the panel dossier.

## corpus-b: qutebrowser (NOT vendored — temp clone only)

`qutebrowser/qutebrowser` is **GPL-3.0** and is deliberately **not** vendored
into this repository (no GPL code is redistributed with the MIT-licensed
package). It is the SWE-bench Pro public-split corpus (73 instances,
`ScaleAI/SWE-bench_Pro` v2.0.0, fetched 2026-09-26).

To obtain it for a local acceptance run:

```bash
bash benchmarks/fetch_corpora.sh            # default pinned sha
bash benchmarks/fetch_corpora.sh <sha>      # any SWE-bench Pro base commit
```

The script clones `--depth 1` at the pinned sha into a **temporary
directory** (removed on exit), writes a `.corpus-b-provenance.txt` inside it
recording the resolved sha and fetch date, and prints the path. The temp
clone is never committed to this repository.

Pinned default sha: `03fa9383833c6262b08a5f7c4930143e39327173`
(first qutebrowser base_commit of the SWE-bench Pro public split).

## Usage

```bash
uv run patchwork m1 build benchmarks/corpora/requests --out graph.json --report report.json
```
