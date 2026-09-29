# Patchwork

**Repo-level retrieval and repair for LLM coding agents** — FYP 2026–27,
FAST School of Computing, NUCES Islamabad.

Patchwork takes a real-world issue in a large repository, retrieves the
relevant code subgraph, and applies localized structural repairs. The
pipeline is built in five modules (roadmap: issue #3):

- **M1 — Code graph** (complete): tree-sitter parses the source tree into a
  typed property graph with scope-aware call resolution (ambiguous calls are
  kept with `candidates[]`, never silently dropped).
- **M2 — Retrieval** (complete): BM25F-normalized lexical seeds plus
  Personalized PageRank over the M1 graph. Bounded context assembly (≤3.5K tokens)
  and F6 LibCST zero-drift span-translation contract test verified.
- **M3 — Structural editing**: node-level source edits with a mandatory
  compile-gate before any write.
- **M4 — Traceback-driven repair**: maps failing runtime frames back to
  graph nodes for localized self-repair loops.
- **M5 — Evaluation harness**: factorial ablation over SWE-bench Pro with
  pre-registered statistics.

## Repository map

```
src/patchwork/          # the product
  m1_graph/             #   M1: graph model, language registry, ingest, builder
  m2_retrieval/         #   M2: seed mapping, PPR ranking, E1 evaluation
  cli.py                #   `patchwork` entry point (m1 build, m2 rank/eval)
tests/                  # pytest suite (m1/ + smoke)
benchmarks/corpora/     # vendored benchmark corpora (requests; qutebrowser via fetch_corpora.sh)
docs/                   # Mid-1 submission set, research (SLR), handbooks, archive/
defense/                # FROZEN defense artifacts (defense-era evidence) — do not modify
```

## Quickstart

```bash
uv sync
uv run patchwork m1 build benchmarks/corpora/requests --out graph.json --report report.json
uv run pytest
```

`m1 build` prints file/node/edge counts, the resolution histogram, and wall
time; `--out` / `--report` write the graph and build report as JSON.

## Status

- **M1 complete** (tag `m1-complete`): corpora accepted —
  requests 1282 nodes / 3900 edges in 0.081 s; qutebrowser 9658 nodes /
  41720 edges in 0.907 s.
- **M2 complete** (PR #6): E1 (10 issues) passes file@1 = 0.70 (gate ≥ 2/3) and
  function-MRR = 0.5317 (gate ≥ 0.50); F6 LibCST span-translation contract test verified.
  Next step is M3 — Structural editing.
- Roadmap and milestone plan: issue #3. **Mid-1 = FYP-1 Week 8.**
