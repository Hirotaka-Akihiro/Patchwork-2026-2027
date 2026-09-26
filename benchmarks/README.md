# Benchmarks: M1 corpora

Frozen source corpora used for M1 (code-graph) acceptance and later M2/M5 retrieval
benchmarks. This directory is the single home for the benchmark evidence: the
version-pinned corpora, the labeled evaluation set, and the recorded acceptance
results.

## corpus-a: `corpora/requests` (vendored, Apache-2.0)

`psf/requests` **2.34.2** snapshot, vendored verbatim into this repository
(`corpora/requests`). 37 `.py` files. Vendored under its original Apache-2.0
license (`corpora/requests/LICENSE`).

**Version pin:** the corpus is pinned to `psf/requests` **2.34.2** in this README.
The snapshot is frozen; do not re-copy it from a moving upstream branch. Any
re-baseline must bump this pin and re-record the acceptance results.

**Contamination threat (declared):** requests 2.34.2 is a widely-seen codebase; LLM
training corpora almost certainly contain it. Corpus-a results are therefore framed
as *component diagnostics* (does the graph builder produce a stable, well-formed
graph of the expected size on a known input?), never as claims about
generalization or about any end-to-end task. The contamination statement is carried
into the M5 pre-registration and the panel dossier.

## corpus-b: qutebrowser (NOT vendored — temp clone only)

`qutebrowser/qutebrowser` is **GPL-3.0** and is deliberately **not** vendored into
this repository (no GPL code is redistributed with the MIT-licensed package). It is
the SWE-bench Pro public-split corpus (73 instances, `ScaleAI/SWE-bench_Pro` v2.0.0,
fetched 2026-09-26).

To obtain it for a local acceptance run:

```bash
bash benchmarks/fetch_corpora.sh            # default pinned sha
bash benchmarks/fetch_corpora.sh <sha>      # any SWE-bench Pro base commit
```

The script clones `--depth 1` at the pinned sha into a **temporary directory**
(removed on exit), writes a `.corpus-b-provenance.txt` inside it recording the
resolved sha and fetch date, and prints the path. The temp clone is never committed
to this repository.

Pinned default sha: `03fa9383833c6262b08a5f7c4930143e39327173`
(first qutebrowser base_commit of the SWE-bench Pro public split).

## Labeled evaluation set: `E1.md`

`E1.md` is the labeled evaluation set for M2/M5 retrieval: three real
`psf/requests` issues (#6628, #3772, #1084), each labeled with its upstream fix
commit and the touched symbols. The labels are dataset facts verified against the
upstream git history and are independent of any prior tooling in this repository.

## Recorded results: `results/`

`results/m1-acceptance.json` is the machine-readable record of the M1 acceptance
run (2026-09-26): per-corpus node/edge counts, resolution statistics, and wall
times. These are **component diagnostics** — they document that the M1 graph
builder produces a stable, well-formed graph of the expected size on each frozen
corpus. They are not parity, end-to-end, or generalization numbers.

## Usage

```bash
uv run patchwork m1 build benchmarks/corpora/requests --out graph.json --report report.json
```
