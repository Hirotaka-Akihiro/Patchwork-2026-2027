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
- **M3 — Structure-backed editor & sandbox** (complete): invisible `literal` vs
  `structured` `str_replace_editor` backend + 6 exact-coordinate LibCST
  transforms, mandatory CPython `ast.parse`+`compile` pre-write gate, sibling
  scope-shift guard, and `--network none` Docker verification sandbox.
- **M4 — Traceback-driven repair** *(FYP-2)*: maps failing runtime frames back to
  graph nodes for localized self-repair loops (`<= 3` iterations).
- **M5 — Evaluation harness**: sequential 2×2 `(R, E)` SWE-bench Pro V2 parity
  baseline complete (`48` rollouts, `11/12` per arm in
  `benchmarks/results/final1_dual_tool_factorial.json`); full `N=40` `2^3`
  GLMM/ANOVA study scheduled in FYP-2.

## Repository map

```
src/patchwork/          # core package (M1, M2, M3, CLI, visualizer)
  m1_graph/             #   M1: tree-sitter CPG, C3 MRO, ingest & spans
  m2_retrieval/         #   M2: seed mapping, PPR + 4-channel RRF, context packing
  m3_editing/           #   M3: str_replace_editor backend, LibCST transforms, compile gate & Docker sandbox
  cli.py                #   `patchwork` CLI (m1 build, m2 rank/eval, m3 mutate/edit, visualize)
tests/                  # pytest suite (384+ offline tests incl. mutation adequacy)
benchmarks/             # frozen corpora, E1 set, dual-tool factorial eval & Final-1 demo
docs/final1/            # Versioned Final-1 specs, case study, demo artifacts & Report v2.0
docs/mid1/              # FROZEN archival Week-8 Mid-1 submission set (do not edit)
defense/                # FROZEN defense artifacts — do not modify
```

## Quickstart

```bash
uv sync --frozen --all-extras
uv run patchwork m1 build benchmarks/corpora/requests --out graph.json --report report.json
uv run python benchmarks/final1_demo.py --out docs/final1/demo/demo_walkthrough.json
uv run pytest -q
```

`m1 build` prints file/node/edge counts, resolution counts, and wall time;
`benchmarks/final1_demo.py` runs an offline end-to-end M1–M3 walkthrough.

## Status

- **M1 complete** (tag `m1-complete`, hardened at Final-1 with C3 MRO + symlink `OSError` skips): `requests` `1,273` nodes / `3,921` edges (`1,282` / `3,900` in `m1-acceptance.json`); `qutebrowser` `9,658` nodes / `41,720` edges.
- **M2 complete** (tag `m2-complete`): E1 passes `file@1=0.70` (`>=2/3`) and `func-MRR=0.525` (`>=0.50`); held-out `n=79` SWE-bench Pro achieves `file@10=0.7848`; exact vLLM `/tokenize` packing verified on SWE-bench Pro V2.
- **M3 & Iteration-2 2×2 baseline complete** (PR #33 / PR #34): 12 SWE-bench Pro V2 instances × 4 arms (`48` sequential rollouts on `qwen3.8-27b`, `dual-tool-v2`) resolved `11/12` (`0.9167`) per arm with `0` `str_replace_editor` errors.
- Roadmap and milestone tracking: Issue [#3](https://github.com/Hirotaka-Akihiro/Patchwork-2026-2027/issues/3). Active institutional docs live under `docs/final1/` (`docs/mid1/` is frozen at Week 8).
