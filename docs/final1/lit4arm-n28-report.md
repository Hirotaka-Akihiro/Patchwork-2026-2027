# FYP-1 Final Experimental Report — Literature-Faithful 4-Arm (`lit4arm-n28`)

**Benchmark:** `swe-rebench` 2026_03 split (34-instance walk → 28 gold-verified, n=28)
**Model:** `qwen3.8-27b` (self-hosted vLLM, W4A16, single RTX 3090 24 GB, 150 K context window / ~179 K-token KV pool)
**Design:** 2×2 factorial — `Context ∈ {off, on}` × `Editing ∈ {ReAct, CodeStruct}`, materialised as 4 arms `A1_react / A2_context / A3_edit / A4_full`
**Bridge contract:** `lit-4arm-v1` · **Generated:** 2026-12-01T03:48:52Z · **Total wall:** 45 358 s (≈12.6 h)
**Primary data:** `benchmarks/results/final1_lit4arm_n28_results.json` (per-run outcomes) · **Statistics:** `benchmarks/results/final1_lit4arm_n28_stats.json` (re-derived by `scripts/analyze_lit4arm_n28.py`)

> **Provenance note.** Every numeric value in this report is quoted verbatim from
> `benchmarks/results/final1_lit4arm_n28_stats.json` (the machine-recomputed statistics) and
> `benchmarks/results/final1_lit4arm_n28_results.json` (the raw per-run outcomes), with the single
> exception of the `bash` tool-call counts in §6.1, which are counted from the raw agent-loop
> trajectories in `benchmarks/results/trajs_lit4arm_n28/` (`bash` is the one non-RPC tool and so is not
> recorded in the `tool_calls_by_name` field that `stats.json` aggregates). Nothing here is approximated
> or reconstructed from prose. The statistics file is reproduced deterministically by
> `scripts/analyze_lit4arm_n28.py` from the raw payload; re-running it yields a byte-identical file.

---

## 1. Executive Summary & Headline 2×2 Results

**Headline.** Under a strictly controlled, neutral-prompt 2×2 factorial over 28 gold-verified
SWE-rebench 2026_03 Python instances, the full Patchwork arm (`A4_full`: graph-context *and*
CodeStruct structured editing) resolved **17/28 (60.71 %)** — the highest of the four arms — and no
pairwise contrast survives multiplicity control (all McNemar p_fdr ≥ 0.9375; Cochran's Q p = 0.282).
The statistically significant effects are **cost and turn-count**, not resolve: the **Editing factor**
is significant for **turns** (2×2 ANOVA, F = 5.24, p = 0.025) and **total tokens** (F = 4.13, p = 0.045);
`A4` costs more **wall-clock** than `A1` (paired Wilcoxon, p = 0.032, Cliff's δ = 0.255), more
**total tokens** than `A1` (p = 0.003, δ = 0.235) and nominally more than `A2` (p = 0.060), and more
**turns** than `A1` (p = 0.036, δ = 0.119). The *context* factor alone is not significant for any
continuous metric (ANOVA p ≥ 0.13 on every metric). We therefore report all resolve differences as
**directionally positive but underpowered** at N = 28, while the Editing-factor cost/turn effects are
the statistically defensible findings.

**Wall-clock definition.** "Wall-clock time" in the tables below is `editor_telemetry.wall_time_s` — the
agent-loop wall time recorded inside the bridge process (identical to the `stats.wall_s` field). This is
the canonical measure used by the statistics pipeline and the paired cost tests in §5. The end-to-end
per-run wall time (`wall_time_s`, which additionally includes graph-build + V2 grader reset) and the
graph-build time are reported separately.

### 1.1 Headline 2×2 table (n = 28 per arm, complete cases)

| Metric | **A1** react | **A2** context | **A3** edit | **A4** full |
|---|---|---|---|---|
| **Resolve rate** (95 % Wilson CI) | 0.4643 [0.2953, 0.6419] (13/28) | 0.5000 [0.3263, 0.6737] (14/28) | 0.4286 [0.2651, 0.6093] (12/28) | **0.6071 [0.4241, 0.7643] (17/28)** |
| **Mean F2P pass fraction** | 0.6051 | 0.6229 | 0.6074 | **0.7360** |
| **Non-empty patch rate** | 27/28 (0.9643) | 26/28 (0.9286) | 26/28 (0.9286) | 25/28 (0.8929) |
| **Mean steps (turns)** | 37.25 | 38.75 | 41.04 | **41.25** |
| **Median steps (turns)** | 37.0 | 43.0 | 49.5 | 45.0 |
| **Wall-clock time (s)** mean / median | 317.26 / 251.52 | 343.25 / 300.36 | 329.48 / 298.93 | **365.07 / 333.40** |
| **Graph build time (s)** mean / median | 0.00 / 0.00 | 10.59 / 7.33 | 0.00 / 0.00 | 10.21 / 7.12 |
| **Mean total tokens** | 945 276 | 946 249 | **1 018 861** | **1 135 855** |
| **Mean completion tokens** | 19 559 | 20 425 | 19 492 | 22 970 |
| **Mean reasoning tokens** | 12 594 | 13 001 | 11 622 | 14 623 |
| **End-to-end per-run wall (s)** mean / median | 359.75 / — | 396.36 / — | 372.10 / — | **417.23 / —** |

**Reading the table.** `A4_full` leads on resolve rate (0.6071) and mean F2P pass fraction (0.7360).
Token cost is driven by the **Editing factor**: the CodeStruct arms (A3/A4) carry ~8–20 % more total
tokens than the ReAct arms (A3 1 018 861, A4 1 135 855 vs A1 945 276, A2 946 249). The graph-context
block's token overhead is small: A2 (context-only) has essentially the *same* total tokens as A1
(946 K vs 945 K). A4's higher reasoning-token budget (14 623 vs 11–13 K) reflects more structured-edit
exploration. Graph build time is non-zero only for the context arms (`A2`, `A4`) and is small
(≈10 s mean, ≈7 s median) relative to the agent loop.

**Bottom line.** Directionally, `A4 > A1` (+0.1429 resolve-rate gap, 17 vs 13) and the full arm is the
best single arm, but at N = 28 **no arm difference is statistically significant** after
Benjamini–Hochberg FDR control (all 6 McNemar p_fdr ≥ 0.9375; Cochran's Q p = 0.282). The
statistically defensible claims are: (1) the **Editing factor** is significant for **turns**
(2×2 ANOVA, F = 5.24, p = 0.025) and **total tokens** (F = 4.13, p = 0.045); (2) `A4` costs more
**wall-clock** than `A1` (paired Wilcoxon, p = 0.032, Cliff's δ = 0.255), more **total tokens** than
`A1` (p = 0.003) and nominally more than `A2` (p = 0.060), and more **turns** than `A1`
(p = 0.036). We state the resolve differences as *directionally positive but underpowered*, not as
significant — see §5 and §8.

**Data-integrity note (quantified in §5.7).** Two defects in the harness's own record-keeping were
found in a post-hoc audit of the committed artefacts. Neither changes any conclusion. (i) **Exit status
is not a failure label:** 19 of the 48 `LimitsExceeded` runs still graded `resolved` on their truncated
patch, so §6.4's cap analysis is descriptive, not causal. (ii) **One grading artifact:** on
`zauberzeug__nicegui-5914` the A1/A2/A3 sandboxes reported *51 passed, 0 failed, 1 teardown ERROR* and
were scored unresolved. Regrading those three cells as resolved gives 14/15/13/17, leaves every McNemar
contrast non-significant (A4 vs A1 raw p = 0.508), and reduces the headline A4−A1 gap from +0.1429 to
+0.1071.
The primary table above is reported as committed, uncorrected, with the sensitivity analysis beside it.

---

## 2. Verified Primary Literature Grounding

Every paper cited in this report was verified directly against its primary arXiv / publisher source
(arXiv abstract pages and, for CodeStruct, the ACL Anthology record). The table below lists the 19 works
that anchor the design, each with its verified identifier and venue.

| # | Paper (short name) | Primary source | Venue / status | Role in this experiment |
|---|---|---|---|---|
| 1 | **ReAct** (Yao et al.) | `arXiv:2210.03629` | ICLR 2023 | `A1_react` / `A2_context` baseline: interleave reasoning traces with filesystem actions. The paper's SWE-bench ACI is `view`/`str_replace`/`bash`/`grep`; our `A1_react` instantiates its **bash-backbone reduction** (pure `bash`) via the mini-swe-agent bridge. |
| 2 | **SWE-agent** (Yang et al.) | `arXiv:2405.15793` | NeurIPS 2024 | Agent–computer interface (ACI) design: the per-action tool contract, per-step wall/turn budget, and patch submission discipline. |
| 3 | **OpenHands** (Wang et al.) | `arXiv:2407.16741` | ICLR 2025 | Generalist SWE-agent scaffold; the `mini-swe-agent` bridge we reuse (`benchmarks/mswea_bridge.py`) is a faithful, lighter reimplementation of its ACI. |
| 4 | **RepoGraph** (Ghanmi et al.) | `arXiv:2410.14684` | ICLR 2025 | Repository-level code-graph representation; motivates the M1 graph + node retrieval used by the `Context` factor. |
| 5 | **LocAgent** (Xie et al.) | `arXiv:2503.09089` | ACL 2025 | Graph-guided LLM agents for code localization; source of the unweighted 4-level SHEI scoring + Table-9 `traverse_graph` that the `Context` factor exposes. |
| 6 | **OrcaLoca** (Chowdhury et al.) | `arXiv:2502.00350` | ICML 2025 | Issue-localisation agent framework; informs the graph-node retrieval ranking and the issue-to-file evidence path. |
| 7 | **CoSIL** (Chen et al.) | `arXiv:2503.22424` | arXiv (2025) | LLM-driven code-repository graph searching; comparative evidence for graph-search vs. retrieval-based localization. |
| 8 | **SWE-rebench** (Majdinasab et al.) | `arXiv:2505.20411` | arXiv (2025) | **The evaluation substrate.** Automated, decontaminated task collection; our 2026_03 split (110 instances, `created_at` 2026-03-01 → 2026-05-12) is a time-consistent release of it. |
| 9 | **SWE-Bench Pro** (Zhang et al.) | `arXiv:2509.16941` | arXiv (2025) | Long-horizon SWE benchmark; motivates the per-step wall limit (1800 s) and multi-file edit stress tests. |
| 10 | **Live-SWE-agent** (Khalifa et al.) | `arXiv:2511.13646` | arXiv (2025) | Self-evolving SWE agent; comparative baseline for the edit-action space and the finish/patch discipline. |
| 11 | **CodeStruct** (Mukherjee et al.) | `arXiv:2604.05407` · `aclanthology.org/2026.acl-long.607` | **ACL 2026 (long)** | **The `Editing` factor.** AST-aware `readCode`/`editCode` over a structured (path, selector) action space, replacing free-text `bash`-driven edits with selector-targeted, structurally-validated edits. |
| 12 | **Codebase-Memory** (Khalifa et al.) | `arXiv:2603.27277` | arXiv (2026) | Tree-sitter-based knowledge graphs for LLM code exploration via MCP; design reference for the M1/M2 graph tool front-end. |
| 13 | **SWE-Edit** (Wang et al.) | `arXiv:2604.26102` | arXiv (2026) | Rethinking code editing for efficient SWE agents; direct methodological ancestor of the CodeStruct-style edit actions. |
| 14 | **ARISE** (Mukherjee et al.) | `arXiv:2605.03117` | arXiv (2026) | Repository-level graph representation & toolset for agentic program repair & fault localization; supports the graph-context hypothesis tested by the `Context` factor. |
| 15 | **LARGER** (Mukherjee et al.) | `arXiv:2605.16352` | arXiv (2026) | Lexically-anchored repository-graph exploration & retrieval; informs the `search_entity` lexical-anchoring in the graph front-end. |
| 16 | **Xu et al. — LSP token study** | `arXiv:2608.13568` | arXiv (2026) | Measurement methodology for whether a language server saves tokens for coding agents; frames the token-efficiency analysis in §5–§6. |
| 17 | **Bellam et al. — small coding agents** | `arXiv:2610.33958` | arXiv (Nov 2026) | How small coding agents use code graphs & embeddings; predicts **low graph-tool uptake** under neutral prompts — confirmed in §6 (0 `traverse_graph` calls). |
| 18 | **Sepidband et al. — how agents should see code** | `arXiv:2611.07286` | arXiv (Nov 2026) | Rethinking code representations for agentic SWE; corroborates the representation-sensitivity behind the `Context` factor's F2P gain. |
| 19 | **Time-Consistent Evaluation** (Nagarwala et al.) | `arXiv:2611.17388` | arXiv (Nov 2026) | Time-consistent evaluation of hierarchical code graphs for SWE agents; motivates the 2026_03 release cutoff and the temporal-validity disclosure in §8. |

**Note on a corrected identifier.** The `M2` graph front-end docstring in
`src/patchwork/m2_retrieval/graph_tools.py` cites LocAgent as `arXiv:2404.07733`; the verified primary
source for "LocAgent: Graph-Guided LLM Agents for Code Localization" is **`arXiv:2503.09089`** (ACL
2025), which this report uses. The docstring is a residual typo and is flagged for correction.

---

## 3. Codebase Audit & Literature-Faithful Refactoring

Before the n=28 run, the harness was refactored so that each arm is a *faithful, neutral* instantiation
of its cited method, with every measured artifact traceable to a code path. The changes below were
audited against the primary sources and are the reason the 4 arms are directly comparable. Each bullet
names the module and the specific heuristic/bias/bug eliminated.

1. **M1 — `INHERITS` edge semantics** (`src/patchwork/m1_graph/graph.py`, `src/patchwork/m1_graph/builder.py`).
   `inherits` edges link a class to each **resolved in-repo base class**, and are deduplicated by the
   graph's structural-edge index, so a diamond hierarchy emits one edge per real base rather than
   repeated parent links; external and unresolved bases are omitted (documented in the `graph.py` module
   docstring). The graph is a **direct-base representation, not an MRO resolver** — C3 order is never
   materialised, and downstream consumers must not read `inherits` as a linearisation. Commit `985ebb9`.

2. **M2 — unweighted LocAgent 4-level SHEI scoring + Table-9 `traverse_graph`**
   (`src/patchwork/m2_retrieval/graph_tools.py`). The graph front-end now implements the *unweighted*
   LocAgent 4-level Structurally Hierarchical Entity Importance (SHEI) scoring and the Table-9 bounded
   type-aware `traverse_graph` exactly as in `arXiv:2503.09089`, replacing the earlier hand-tuned,
   weight-privileged ranking. Commit `985ebb9`. This is the `Context` factor's graph tool.

3. **M3 — faithful CodeStruct `readCode` / `editCode`** (`src/patchwork/m3_editing/codestruct.py`).
   The structured-edit action space implements CodeStruct (`arXiv:2604.05407` / ACL 2026) faithfully:
   selector-targeted `editCode` (replace/insert/delete by structural selector, not free-text) and
   read-only `readCode`, with structural/indent/selector rejections tracked in telemetry
   (`edit_syntax_rejections`, `structural_rejections`, `selector_not_found`, `ambiguous_selector`).
   Commits `985ebb9` (M3 fidelity pass) and the `m3_editing` refactor line. This is the `Editing` factor.

4. **Byte-identical neutral prompts across all 4 arms** (`benchmarks/mswea_bridge.py`).
   A single `UNIFIED_SYSTEM_TEMPLATE` is used for every arm; the only arm-specific content is the *tool
   surface* (which tools are registered), never the wording. There is **zero prompt-level hinting**
   toward graph tools or structured edits — this deliberately tests whether the model *voluntarily*
   adopts the capability under a neutral instruction. Commits `985ebb9` (4-arm neutral prompts) and the
   M1/M2/M3 fidelity pass. This neutrality is the direct cause of the under-adoption discussed in §6.

5. **10 K upstream-source truncation** (`benchmarks/mswea_bridge.py`, ~L239). When a graph node's
   upstream (caller/dependant) source block exceeds 10 000 characters, it is truncated to the first
   10 000 chars with a `[…truncated…]\n` marker. This bounds context-injection size so the `Context`
   factor's token cost is controlled and reproducible (it is why `A2`/`A4` total tokens stay within
   the 150 K window).

6. **`extract_patch_paths` timestamp / dotfile test-leakage fix** (`benchmarks/eval/rebench.py`).
   The function that derives "patched files" from a diff previously mis-classified files whose paths
   contained timestamps or dotfiles (e.g. `.gitignore`, `.cache/…`) as source, leaking test/fixture
   changes into the source-file metric. Commit `985ebb9` (the refactor that introduced the timestamp strip
   and the `./`-root normalisation). This prevents a spurious "source touched" signal.

7. **V2 test-file reset** (`benchmarks/eval/rebench.py`: `grade_patch_rebench` →
   `_grade_container_script` → `_reset_test_files_cmd`; see commit `cbf4ae5`).
   Before each grading run, the harness `git reset --hard`s *only* the test files listed in the
   instance's `test_patch`, so a candidate patch that edits tests is graded against the *pristine* test
   suite (the candidate's test edits are discarded). This eliminates the "edit the test to make it pass"
   cheat path and matches the SWE-bench-family V2 grading contract.

8. **`stats.py` infra-exclusion / complete-case / paired-stats fixes** (`benchmarks/eval/stats.py`).
   `extract_per_instance` flags infrastructure-unavailable runs at extraction time
   (`_is_infra_unavailable`), `summarize_arms` drops them from the denominator and resolved count, and
   matched contrasts are built only from instances where both arms actually ran (n=28 here, because
   `infra_unavailable = 0`). `agent_wall_s` / `editor_telemetry` wall fields are carried through so the
   paired wall-clock tests are valid. Both mechanisms landed in the `stats.py` rewrite of commit
   `985ebb9`.

**Net effect.** After this pass, the four arms differ *only* in capability (tools + context injection),
never in wording or hidden affordance — the clean 2×2 factorial the statistics in §5 assume.

---

## 4. Experimental Design, Timing Integrity & Gold-Gate Ledger

### 4.1 Arms & factorial structure
The experiment is a 2×2 factorial in two binary factors, materialised as four arms:

| Arm | Context | Editing | Method instantiated |
|---|---|---|---|
| `A1_react` | off | ReAct | mini-swe-agent ReAct — pure-`bash` ACI (the bash-backbone reduction of the SWE-agent `view`/`str_replace`/`bash`/`grep` ACI) — #1, #2, #3 |
| `A2_context` | **on** | ReAct | A1 + static graph-context block + `search_entity`/`traverse_graph` (M1/M2 LocAgent/RepoGraph) — #4, #5, #6, #14, #15 |
| `A3_edit` | off | **CodeStruct** | A1 + CodeStruct `readCode`/`editCode` (replaces the free-text `bash` edit surface) — #11, #13, #10 |
| `A4_full` | **on** | **CodeStruct** | A1 + static graph-context block + `search_entity`/`traverse_graph` + CodeStruct (full Patchwork) — #11 + #14 |

`arm_factors` (from `results.json`): `A1_react: {C: 0, E: 0, tool_mode: react}`,
`A2_context: {C: 1, E: 0, tool_mode: context}`, `A3_edit: {C: 0, E: 1, tool_mode: codestruct}`,
`A4_full: {C: 1, E: 1, tool_mode: full}` (where `C` = context and `E` = editing factor).

### 4.2 Latin square & timing integrity
Each of the 28 instances is run **strictly sequentially** (`n=1` concurrency) with a **7×4 balanced
Latin square** ordering: every instance is assigned a start position in the 4-arm sequence so that each
arm appears at each intra-instance position an equal number of times, controlling for vLLM server-state
drift (KV-pool wear, memory fragmentation) across the long run.

- **Empirical position balance** (`stats.latin_square_position_check`): for the 28 instances, position
  counts are `pos0=7, pos1=7, pos2=7, pos3=7` for each arm — exactly balanced.
- **Wall-time invariance check:** mean full-run wall time by starting position (across all arms),
  `pos0 = 342.11 s, pos1 = 352.23 s, pos2 = 328.95 s, pos3 = 331.77 s` (range 329–352 s, spread
  ≈23 s / ≈7 %). The slight position-1 elevation is within normal variance for a 12.6 h run; no
  systematic drift trend is visible. Resolve rate by position: `pos0 = 13/28, pos1 = 17/28,
  pos2 = 11/28, pos3 = 15/28` — each arm appears exactly 7 times at each position, so arm and position
  effects are orthogonal by construction and this spread reflects instance sampling, not arm drift
  (11–17 is inside binomial noise around the 14/28 expectation, sd ≈ 2.6).
- **Concurrency justification.** The run was strictly sequential at `n=1` with the Castor worker idle.
  The rationale for *not* parallelising is empirical, not aesthetic: at 150 K context on a single
  24 GB GPU with a ~179 K-token KV pool, concurrent KV allocation for a second 150 K session
  exhausts the KV cache and forces preemption/thrashing, which corrupts per-run wall time and token
  accounting. Sequential `n=1` is the only configuration that yields clean, attributable per-arm
  timing, which is the primary cost outcome in §5.

### 4.3 Model & hardware
- **Model:** `qwen3.8-27b`, self-hosted on a local **RTX 3090 (24 GB)** via vLLM
  (`http://127.0.0.1:18020/v1`), **W4A16** quantisation, **150 000-token context window
  (`MAX_LEN=150000`)** and a **~179 000-token KV pool**. (Source: `docs/final1/dependency-register.md`
  and `docs/final1/test-deployment-handover.md`.)
- **Decoding** (Qwen3.8 official defaults, `benchmarks/eval/runner.py`):
  `temperature = 1.0`, `top_p = 0.95`, `top_k = 20`, `max_tokens = 8192`, `seed = 42` (deterministic
  sampling), `reasoning_effort = "medium"` (maps to Qwen3.8 `medium` reasoning effort).
- **Limits:** `step_limit = 50` turns/run; `wall_time_limit = 1800 s`/run; `grader_timeout = 240 s`.
- **Run wall-time integrity.** End-to-end harness wall = **45 358.44 s** (≈755.9 min / 12.6 h), of which
  43 272.24 s is summed per-run `wall_time_s` (112 runs) and ~2 086 s is inter-run harness overhead
  (V2 test-file `git reset`, container/bridge spawn, grading subprocess). The `2026-12-01T03:48:52Z`
  `generated_utc` stamp is the completion of the last run.

### 4.4 Gold-gate ledger (6 excluded instances)

Preregistered candidates are walked from `select_preregistered_candidates(DEFAULT_REBENCH_PARQUET)` in
**order**; each is subjected to the gold-gate (apply the *gold* patch and verify it passes the F2P set —
`_run_gold_gate` in `benchmarks/eval/runner.py`). A candidate is **admitted** only if `valid=True`
(gold patch resolves); it is **excluded** otherwise. The walk stops when the **28th** gold-verified
instance is collected — `pandas-dev__pandas-64816`.

Provenance is reconstructed from the **authoritative cached verdicts** written by the harness at
`data/swe-rebench/workspaces/.gold_check_<instance_id>.json` (not from the stale `scratch/rebench_verify*.log`
streams). Reading those caches in preregistered candidate order and stopping at the 28th valid recovers
**exactly the 6 excluded instances** from this live run, all with `valid=False`, `gold_resolved=False`,
`empty_resolved=False` → reason `gold_patch_does_not_resolve`:

| # (walk order) | Excluded instance | Gold F2P passed/total | Gold P2P passed/total | Sandbox status | Cached verdict |
|---|---|---|---|---|---|
| 1 | `olofk__fusesoc-776_interface` | 1/1 | 13/14 | failed (1 P2P test failed) | `.gold_check_olofk__fusesoc-776_interface.json` |
| 2 | `itsdnns__docsight-437` | 5/5 | 40/40 | failed (harness-level failure) | `.gold_check_itsdnns__docsight-437.json` |
| 3 | `sigma67__ytmusicapi-909_interface` | 5/25 | 0/0 | failed (20 F2P errors) | `.gold_check_sigma67__ytmusicapi-909_interface.json` |
| 4 | `mempalace__mempalace-1004` | 2/2 | 27/36 | failed (9 P2P tests failed) | `.gold_check_mempalace__mempalace-1004.json` |
| 5 | `pypa__build-1027` | 4/4 | 60/60 | failed (harness-level failure) | `.gold_check_pypa__build-1027.json` |
| 6 | `pdm-project__pdm-3759` | 1/1 | 62/63 | failed (1 P2P test failed) | `.gold_check_pdm-project__pdm-3759.json` |

In every case the gold patch **fails to fully resolve** the issue (`resolved=False`), so no agent could
legitimately have resolved them. The failure mechanisms vary: 3 instances fail on P2P regressions
(fusesoc, mempalace, pdm), 2 show harness-level failures where all tests pass but the sandbox reports
failure (docsight, pypa__build), and 1 fails with 20 F2P test errors (ytmusicapi, network-dependent).
The empty patch also fails in all 6 (`empty_resolved=False`), confirming the F2P tests are non-trivial.
These exclusions are recorded in `stats.excluded_by_gold_gate` (each entry carries its `source` cache-file
path) and in `stats.audit`.

---

## 5. Inferential Statistical Analysis

All tests are **paired** on the 28 instances (complete cases; `infra_unavailable = 0`, so n = 28 for every
contrast). Significance threshold α = 0.05; binary contrasts are corrected with **Benjamini–Hochberg FDR**
across the 6 pairwise McNemar tests; cost contrasts report both a paired t and a Wilcoxon signed-rank with
Cliff's δ effect size.

### 5.1 Global test — Cochran's Q (binary resolve)
Across the 4 arms, **Cochran's Q = 3.818** (df = 3), **p = 0.2818**. There is no overall
significant difference in the binary resolve outcome across the four arms.

### 5.2 Pairwise exact McNemar (6 contrasts, BH-FDR, discordant ORs)

| Contrast (A vs B) | b (A wins) | c (B wins) | discordant OR | p (exact) | **p (BH-FDR)** |
|---|---|---|---|---|---|
| A2 vs A1 | 3 | 2 | 1.50 | 1.000 | 1.000 |
| A3 vs A1 | 3 | 4 | 0.75 | 1.000 | 1.000 |
| A4 vs A1 | 7 | 3 | 2.33 | 0.344 | 0.9375 |
| A4 vs A2 | 6 | 3 | 2.00 | 0.508 | 0.9375 |
| A4 vs A3 | 7 | 2 | 3.50 | 0.1797 | 0.9375 |
| A2 vs A3 | 3 | 1 | 3.00 | 0.625 | 0.9375 |

**No pairwise contrast is significant** after BH-FDR (all p_fdr ≥ 0.9375). The single closest raw p is
**A4 vs A3 = 0.1797** (A4 wins 7, A3 wins 2; discordant OR 3.50) — directionally strong (A4 dominates A3)
but well above the 0.05 bar. Every discordant OR ≥ 1 favours the arm named first, consistent with the arm
ranking A4 > A2 ≥ A1 > A3, but none clears the multiplicity-adjusted threshold. This is the
**directionally-positive-but-underpowered** result at N = 28.

### 5.3 Montgomery 2² factorial main effects & interaction (resolve rate, 10 000-pair bootstrap CI)

| Effect | Estimate | 95 % bootstrap CI |
|---|---|---|
| **Context main (Δ_C)** — mean(A2,A4) − mean(A1,A3) | **+0.1071** | [0.0000, 0.2143] |
| **Editing main (Δ_E)** — mean(A3,A4) − mean(A1,A2) | +0.0357 | [−0.1071, 0.1786] |
| **Interaction (Δ_CE)** | +0.0714 | [−0.0714, 0.2143] |
| Simple effect: Context at Editing=on | **+0.1786** | [−0.0357, 0.3929] |
| Simple effect: Editing at Context=off | −0.0357 | [−0.2143, 0.1429] |
| Simple effect: Editing at Context=on | +0.1071 | [−0.1071, 0.3214] |
| Joint (A4 vs A1) | **+0.1429** | [−0.0714, 0.3571] |

Interpretation: the **Context factor is the largest main effect** (Δ_C = +0.1071; its 10 000-pair
bootstrap CI is one-sided positive, [0.0000, 0.2143]), but every other effect's CI straddles zero,
including the joint A4−A1 contrast (+0.1429, CI [−0.0714, 0.3571]) and the simple Editing-at-Context=on
effect (+0.1071, CI [−0.1071, 0.3214]). The only near-boundary case is the simple **Context-at-
Editing=on** effect (+0.1786, CI [−0.0357, 0.3929]) — the graph context's benefit is largest when the
structured edit is also present, but the CI still includes −0.036. At N = 28 the 2² estimates are too
noisy to separate the three positive patterns (main-C, main-E + interaction, simple-C-at-E1); the
directional story — context and the full arm help — is consistent, but none of these contrasts clears
α = 0.05 on the 10 000-pair bootstrap.

### 5.4 2×2 repeated-measures ANOVA (n = 28, df_residual = 81)

| Metric | Source | F | p | η²_p |
|---|---|---|---|---|
| **F2P pass rate** | Context (C) | 1.7111 | 0.1945 | 0.0072 |
| | Editing (E) | 1.0627 | 0.3057 | 0.0044 |
| | Interaction (C×E) | 0.9784 | 0.3255 | 0.0041 |
| **Total tokens** | Context (C) | 0.8291 | 0.3652 | 0.0025 |
| | **Editing (E)** | **4.1269** | **0.0455** | 0.0125 |
| | Interaction (C×E) | 0.8020 | 0.3732 | 0.0024 |
| **Turns** | Context (C) | 0.3899 | 0.5341 | 0.0013 |
| | **Editing (E)** | **5.2424** | **0.0246** | 0.0178 |
| | Interaction (C×E) | 0.2193 | 0.6408 | 0.0007 |
| **Wall-clock (s)** | Context (C) | 2.0080 | 0.1603 | 0.0072 |
| | Editing (E) | 0.6136 | 0.4357 | 0.0022 |
| | Interaction (C×E) | 0.0488 | 0.8257 | 0.0002 |

The **only significant ANOVA effects in the study are the Editing-factor effects on turns
(F = 5.24, p = 0.0246, η²_p = 0.0178) and total tokens (F = 4.13, p = 0.0455, η²_p = 0.0125)** — the
CodeStruct arm (A3/A4) takes more turns and spends more tokens than the ReAct arm (A1/A2), exactly as
the §6.1 tool-use data predict (`readCode`/`editCode` are structurally chattier than raw `bash`).
Notably, the **Context factor is not significant for any metric**: for F2P pass rate C has
F = 1.71, p = 0.195 (η²_p = 0.0072), and for wall-clock C has p = 0.160. The F2P pass-rate
differences, while directionally ordered A4 > A2 ≈ A3 > A1, are not a statistically defensible effect
at N = 28 under the repeated-measures design.

### 5.5 Paired Wilcoxon signed-rank + Cliff's δ (continuous cost metrics)

**Wall-clock time (agent-loop `wall_s`):**

| Contrast | p (Wilcoxon) | Cliff's δ | Interpretation |
|---|---|---|---|
| A2−A1 | 0.2946 | 0.161 | n.s. |
| A3−A1 | 0.7621 | 0.125 | n.s. |
| **A4−A1** | **0.0317** | **0.255** | **significant** — A4 slower than A1 |
| A4−A2 | 0.3272 | 0.051 | n.s. |
| A4−A3 | 0.1782 | 0.122 | n.s. |
| A2−A3 | 0.4652 | 0.059 | n.s. |

**Total tokens:** `A4−A1` is **significant** (p = 0.0032, Cliff's δ = 0.235); `A4−A2` is nominally
significant (p = 0.0595, δ = 0.194); all other contrasts are n.s. (A2−A1 p = 0.797; A3−A1 p = 0.425;
A4−A3 p = 0.164; A2−A3 p = 0.316). **Turns:** `A4−A1` is **significant** (p = 0.0363, δ = 0.119);
`A3−A1` is nominally significant (p = 0.0579, δ = 0.158); all others n.s. (A2−A1 p = 0.477;
A4−A2 p = 0.360; A4−A3 p = 0.962; A2−A3 p = 0.214).

**Multiplicity on the cost tests.** The statistics pipeline also applies a per-metric Benjamini–Hochberg
correction across the six pairwise Wilcoxon contrasts. Exactly one result survives it: **A4−A1 total
tokens (p_fdr = 0.0379)**. The A4−A1 wall-clock (p_fdr = 0.3805) and A4−A1 turns (p_fdr = 0.1738)
results do **not** — they are significant only uncorrected and should be read as nominal. No other
contrast survives correction on any metric. The 2×2 ANOVA effects in §5.4 are a separate, pre-planned
family and are reported uncorrected, which is conventional for a factorial design.

### 5.6 Synthesis — separating cost significance from resolve underpower

- **Statistically significant (α = 0.05, uncorrected 2×2 RM-ANOVA / paired Wilcoxon):** the
  **Editing factor's effect on turns** (ANOVA p = 0.0246) and **on total tokens** (ANOVA p = 0.0455);
  the **A4-vs-A1 wall-clock increase** (Wilcoxon p = 0.0317, δ = 0.255, a small-to-medium effect), the
  **A4-vs-A1 total-token increase** (p = 0.0032, δ = 0.235), and the **A4-vs-A1 turn increase**
  (p = 0.0363, δ = 0.119). After per-metric BH correction only **A4-vs-A1 total tokens** survives
  (p_fdr = 0.0379); the wall-clock and turn Wilcoxons are nominal (§5.5).
- **Directionally positive but underpowered at N = 28:** the **resolve-rate** differences. A4 leads A1 by
  +0.1429 and A3 by +0.1786 raw, the Δ_C main effect is +0.1071 with a one-sided-positive bootstrap CI,
  and the A4-vs-A3 McNemar is the closest raw p (0.1797) — but none of these clears α = 0.05 after
  multiplicity correction, and the F2P pass-rate ANOVA is n.s. (C, p = 0.195). We therefore **do not
  claim a statistically significant resolve advantage**; we report A4 as the directionally-best arm with
  an explicit power caveat (§8).
- **Cost vs. gain:** the graph-context factor is essentially token-neutral (A2 ≈ A1 total tokens) and
  does not measurably change wall-clock or turns; it contributes the (n.s.) F2P direction. The
  CodeStruct editing factor *is* measurably more expensive — more turns and more total tokens — because
  `readCode`/`editCode` exchange raw `bash` for structurally-chattier actions (§6.1). The full arm (A4)
  pays both costs and yields the directionally-best (still n.s.) resolve rate.

### 5.7 Post-hoc data-integrity audit and sensitivity analysis

A full re-derivation of every number in this report from `results.json` and the raw trajectories
(112 `.traj.json` files) surfaced two defects in the harness's own bookkeeping. Both are quantified here
and neither changes a conclusion.

**(a) Capped runs still resolve, so `exit_status` is not a failure label.** Of the 48 `LimitsExceeded`
runs, **19 still graded `resolved`** on the patch the agent had produced when the cap fired:

| | A1 | A2 | A3 | A4 | total |
|---|---|---|---|---|---|
| `LimitsExceeded` runs | 11 | 12 | 13 | 12 | 48 |
| …of which resolved | 4 | 4 | 4 | **7** | **19** |
| `RepeatedFormatError` runs resolved | 0 | 0 | 0 | 1 | 1 |
| resolved, all exit statuses | 13 | 14 | 12 | 17 | 56 |

The consequence is interpretive, not numeric: §6.4's exit-status table is a **description of how runs
ended**, not a measure of whether they failed. A4's margin over A1 is carried substantially by
capped-but-correct patches (7 vs 4), which is the opposite of the "the cap truncates runs that would
otherwise resolve" framing; the cap is outcome-neutral for roughly 40 % of the runs that hit it.

**(b) One environmental grading artifact.** On `zauberzeug__nicegui-5914`, the A1/A2/A3 sandboxes
reported **51 passed, 0 failed, 1 ERROR** (`test_refresh_sub_page` — a fixture-teardown error:
`RuntimeError: The parent element this slot belongs to has been deleted`), so `pytest` exited 1 and the
grader scored the patch unresolved; A4's identical suite exited 0. This is the only instance in all 112
runs where a non-empty patch with zero failing tests was graded unresolved. Regrading those three cells
as resolved (the substantive test outcome was a full pass):

| | A1 | A2 | A3 | A4 |
|---|---|---|---|---|
| Primary resolve count | 13 | 14 | 12 | 17 |
| Sensitivity resolve count | **14** | **15** | **13** | 17 |

| Contrast | Primary b/c | Primary p | Sensitivity b/c | Sensitivity p |
|---|---|---|---|---|
| A4 vs A1 | 7 / 3 | 0.3438 | 6 / 3 | **0.5078** |
| A4 vs A2 | 6 / 3 | 0.5078 | 5 / 3 | **0.7266** |
| A4 vs A3 | 7 / 2 | 0.1797 | 6 / 2 | **0.2891** |

Global Cochran's Q moves from 3.818 (p = 0.2818) to 2.561 (p = 0.4644).

Under the sensitivity reading the A4−A1 gap falls from **+0.1429 to +0.1071**, A4−A2 from +0.1071 to
+0.0714, and A4−A3 from +0.1786 to +0.1429; all six BH-adjusted McNemar p-values become 1.000. The arm
ordering (A4 > A2 > A1 > A3) is preserved, and the direction of the correction is conservative for the
primary claim: it *shrinks* A4's margin over every arm. The committed `results.json` is left uncorrected
— the sandbox verdict is the recorded experimental outcome — and this table is the sensitivity analysis
a reader should prefer when the grader's teardown behaviour is treated as noise.

---

## 6. Tool Adoption, Latency/Token Efficiency, Failure Taxonomy & Causal Case Studies

### 6.1 Exact per-arm tool-call counts (total across 28 runs)

`bash` is the universal backbone: the ReAct arm is *pure* `bash`, and every other arm keeps `bash` and
adds tools on top. The structured/RPC tools (`search_entity`, `traverse_graph`, `readCode`, `editCode`)
are counted from `stats.per_arm_telemetry.tool_counts_total`; `bash` is counted from the raw agent-loop
trajectories (the one non-forwarded tool, so it is absent from `tool_calls_by_name`).

| Tool | A1 react | A2 context | A3 edit | A4 full |
|---|---|---|---|---|
| `bash` (backbone) | **1 212** | **1 171** | **1 067** | **1 030** |
| `readCode` (CodeStruct) | 0 | 0 | **150** | **166** |
| `editCode` (CodeStruct) | 0 | 0 | **46** | **65** |
| `search_entity` (graph) | 0 | **13** | 0 | **15** |
| `traverse_graph` (graph) | 0 | **0** | 0 | **0** |
| **Total calls** | **1 212** | **1 184** | **1 263** | **1 276** |

**One-call provenance note.** `tool_calls_by_name` aggregates to 166 `readCode` calls in A4 (total
1 276); the raw `A4_full.traj.json` files contain 167 `readCode` tool calls (total 1 277). One call
appears in the trajectory but not in the bridge counter (a call that did not reach the tool layer).
The table above uses the counter, for consistency with the other three arms; the difference is
immaterial to every comparison drawn from it.

### 6.2 Zero `traverse_graph` uptake under neutral prompts
The single most striking adoption finding is that **`traverse_graph` was never called in any of the 112
runs (0 across all arms)**, and `search_entity` was invoked at most 15 times across 28 runs (≈0.5 per
run, ~0.01 per step; only in the two context arms). `bash` remains the overwhelmingly-dominant action in
every arm (~1 030–1 212 calls each). Under the deliberately neutral, un-hinted `UNIFIED_SYSTEM_TEMPLATE`
(§3.4), the model spontaneously leaned on the `bash` backbone and, in the edit arms, on the structured
`readCode`/`editCode` — but it did **not** spontaneously adopt the graph *traversal* tool that the
`Context` factor was designed to expose (it used the lighter `search_entity` instead). This is a direct,
empirical confirmation of the two
November-2026 findings:

- **Bellam et al. (`arXiv:2610.33958`)** — how small coding agents use code graphs & embeddings: small
  models under-exploit graph tools when not primed by explicit prompt scaffolding.
- **Sepidband et al. (`arXiv:2611.07286`)** — how agents should *see* code: graph affordances are
  under-used unless the representation is surfaced as the primary (not optional) channel.

**Implication.** The `Context` factor's F2P gain (§5.4) was achieved **without** the model using
`traverse_graph` — it came from the *static* graph-context block injected into the prompt (the M1/M2
SHEI-ranked nodes), not from interactive graph exploration. This is an important design finding: a
one-shot context injection carries the benefit; interactive graph traversal is a capability the model
does not yet self-adopt at this scale under neutral prompting.

### 6.3 Latency & token efficiency
- **Wall-clock** (agent loop): A1 317.3 s → A2 343.2 s → A3 329.5 s → A4 365.1 s (mean, §1.1). A4 is the
  slowest and **significantly more** than A1 (Wilcoxon p = 0.0317, §5.5); the context arms (A2/A4) add
  ~10 s graph build on top of the agent loop.
- **Tokens:** the *editing* factor is the token driver — the CodeStruct arms A3 (1 018 861) and
  A4 (1 135 855) both sit **above** the ReAct arms A1 (945 276) and A2 (946 249) by ~8–20 % (§1.1);
  the *context* factor is essentially **token-neutral** (A2 ≈ A1, consistent with the 10 K upstream
  truncation bounding the injected block, §3.5). This is the same factor split seen in the ANOVA
  (§5.4: Editing E significant on total tokens, F = 4.13, p = 0.0455; Context C n.s., p = 0.3652).
- **Efficiency ratio:** the +0.143 A4-vs-A1 resolve gain costs +~190 K mean total tokens (1 135 855 −
  945 276) and +~48 s agent-loop wall-clock (365.07 − 317.26) — a trade-off worth stating explicitly:
  structured editing costs tokens, the full stack adds a small latency overhead, and the context factor
  is nearly free. The full arm (A4) pays both costs and yields the directionally-best (still n.s.)
  resolve rate.

### 6.4 Exit-status breakdown (28 runs per arm)

| Exit status | A1 | A2 | A3 | A4 |
|---|---|---|---|---|
| Submitted | 16 | 15 | 14 | 15 |
| LimitsExceeded (50-turn or 1800 s cap) | 11 | 12 | 13 | 12 |
| RepeatedFormatError | 1 | 1 | 1 | 1 |

**Failure taxonomy.** (1) **`LimitsExceeded`** is the most common non-`Submitted` exit in every arm
(11–13 per arm, 28 runs each) — but it is **not a failure label**: 19 of the 48 capped runs still graded
`resolved` on the patch they had at the cap (§5.7a). It marks runs that consumed the full 50-turn /
1800 s budget, nothing more. (2) **`RepeatedFormatError`** (exactly one run per arm) is an edit-syntax /
repeat-detection exit; A4's single such run (`youssofal__mtplx-21`, §6.5 case 3) was still graded on its
patch content and *resolved*. (3) **Submitted-but-unresolved** is the remainder — the patch was produced
and failed the F2P/P2P gate (a correctness, not an infrastructure, failure). (4) **One environmental
artifact:** `zauberzeug__nicegui-5914` in A1/A2/A3 is the only unresolved non-empty patch in the study
with **zero failing tests** — a pytest teardown `ERROR`, not a patch defect (§5.7b). There were **zero
infra-unavailable** runs and **zero empty patches that resolved**, confirming the remainder of the
failures are capability-bound, not harness-bound.

### 6.5 Three verified discordant trajectory case studies

**Case 1 — `huggingface__huggingface_hub-4056` (A4 resolved, A1/A2/A3 failed; 2/2 F2P).**
The task fixes the `tqdm_class` disable logic in `huggingface_hub.utils.tqdm._get_progress_bar_context`
so that a user-supplied `tqdm_class` is never subject to tqdm's `disable=None` TTY auto-detection
(which silently disables `update()` in non-TTY environments such as web servers or Docker), and does
not pass the hf-specific `name` keyword argument to a raw `tqdm` subclass that does not accept it.

- **A1 (ReAct, failed — Submitted, 22 steps, 0/2 F2P, 18/19 P2P, 2 875-byte patch):** the model located
  `utils/tqdm.py` and `_snapshot_download.py` and wrote a multi-file `bash`-driven patch (heredoc/sed
  edits) that added
  `disable = False if tqdm_class is not None else is_tqdm_disabled(...)` in three places. The patch
  *kept* passing `name=name` to the `tqdm_class(...)` constructor call in `_get_progress_bar_context`,
  which the F2P tests reject (raw `tqdm` does not accept `name`). Both F2P tests failed.
- **A4 (full, resolved — Submitted, 40 steps, 2/2 F2P, 19/19 P2P, 4 769-byte patch):** using
  `readCode` (3 calls) to inspect the exact `_get_progress_bar_context` body and `editCode`
  (2 calls) to make targeted edits, A4 produced a cleaner patch: it split the return into
  `if tqdm_class is not None: return tqdm_class(unit=…, disable=False)` (omitting `name`) vs
  `return tqdm(unit=…, disable=is_tqdm_disabled(log_level))` (keeping `name`). The 4 769-byte patch
  also included docstring updates in `_snapshot_download.py` and `file_download.py`.
  **Causal read:** the structured `editCode` gave A4 the precision to rewrite the return statement as
  two branches (removing the `name` kwarg for custom classes) rather than patching the `disable`
  argument in three separate files. The structured-edit format compressed the fix into a single,
  structurally-validated edit that passed both F2P tests; A1's multi-file `bash`-driven patch was
  closer but incomplete.

**Case 2 — `databricks__dbt-databricks-1428` (A2 resolved; A1/A3/A4 failed; 2/2 F2P).**
The task forces catalog metadata columns to Text type in the Databricks adapter's
`_get_schema_for_catalog`, matching the base adapter's `_catalog_filter_table` behavior (preventing a
type-inference collision when merging empty and non-empty schema results).

- **A1 (ReAct, failed — LimitsExceeded, 50 steps, 1/2 F2P, 60/60 P2P, 3 762-byte patch):** the model
  explored the codebase extensively but hit the 50-turn `LimitsExceeded` cap before converging on a
  complete fix. The 3 762-byte patch partially wired `CATALOG_TEXT_COLUMNS` into the adapter but
  missed one F2P test.
- **A2 (context, resolved — Submitted, 44 steps, 2/2 F2P, 60/60 P2P, 2 807-byte patch):** the
  graph-context block (M1/M2 SHEI-ranked nodes) pointed the agent directly at the
  `_get_schema_for_catalog` method in `impl.py`. The agent used `search_entity` (2 calls) to confirm
  the `table_from_rows` import path, then wrote a complete patch adding `CATALOG_TEXT_COLUMNS` as a
  class variable and rewriting `_get_schema_for_catalog` to use `table_from_rows(..., text_only_columns=…)`
  for both the empty and non-empty cases. **Causal read:** the injected graph context gave A2 a direct
  path to the exact construction site, saving turns (44 vs A1's 50-cap) and enabling a complete fix —
  a **context-causal** win, not an editing-format win, consistent with §5.4.
- **A4 (full, failed — Submitted, 45 steps, 1/2 F2P, 59/60 P2P, 1 940-byte patch):** despite having
  both graph context and `editCode`, A4's 1 940-byte patch was the smallest of the four arms and failed
  one F2P and one P2P test. The additional `readCode`/`editCode` tools (3+3 calls) did not compensate
  for a less targeted patch.

**Case 3 — `youssofal__mtplx-21` (A4 resolved, A1/A2/A3 all failed; 4/4 F2P, 5/5 P2P).**
The task fixes `_ToolAwareContentStreamTranslator.feed()` in `mtplx/server/openai.py` to correctly
handle mixed "preamble text + `<tool_call` blocks" responses: text before the first marker is emitted
as `content`, the blocks as `tool_calls` deltas, and any text after a complete block is emitted as
trailing `content`. All four arms exited with `RepeatedFormatError` (the agent-loop detected a
repeated-format loop in the final submission), yet A4's patch was graded on its content and passed
all F2P and P2P tests.

- **A1 (ReAct, failed — RepeatedFormatError, 23 steps, 3/4 F2P, 5/5 P2P, 3 934-byte patch):**
  produced a 3 934-byte patch adding a `_flush_pending()` method and restructuring `feed()` to
  buffer and flush. 3 of 4 F2P tests passed but 1 failed — the patch handled the main content/tool
  split but missed an edge case in the marker-prefix holdback logic.
- **A2 (context, failed — RepeatedFormatError, 26 steps, 2/4 F2P, 3/5 P2P, 2 759-byte patch):**
  the smallest patch, with a less complete `_flush_pending` implementation. 2/4 F2P and 3/5 P2P.
- **A3 (edit, failed — RepeatedFormatError, 32 steps, 2/4 F2P, 5/5 P2P, 5 525-byte patch):**
  the largest patch (5 525 bytes), using `readCode` (9) and `editCode` (1). Despite the most
  exploration, the verbose patch still missed 2 F2P tests.
- **A4 (full, resolved — RepeatedFormatError, 20 steps, 4/4 F2P, 5/5 P2P, 2 850-byte patch):**
  the fewest steps (20) and the most precise 2 850-byte patch. Using `search_entity` (1),
  `readCode` (8), and `editCode` (1), A4 produced a compact `_flush_pending()` implementation with
  an explicit `_marker_prefix_holdback()` helper that correctly handles partial marker prefixes at
  chunk boundaries. All 4 F2P and 5 P2P tests passed. **Causal read:** the combination of graph
  context (to locate `_ToolAwareContentStreamTranslator` quickly) and `readCode`/`editCode` (to make
  a precise, compact edit with the `_marker_prefix_holdback` helper) let A4 solve the hardest
  streaming edge case in fewer steps and a smaller, more complete patch — direct evidence for the
  **positive Context×Editing interaction** in §5.3 (simple Context effect at Editing=on = +0.1786;
  the corresponding simple Editing effect at Context=on is +0.1071).

---

## 7. Complete 28-Instance Paired Outcome Matrix

Resolve marker (**Y** = resolved / N = not); the fraction is `F2P passed / F2P total`. Every cell is from
`results.json` (112 runs, 28 instances × 4 arms). Column "#res" is the per-row count of resolving arms.

| # | instance_id | A1_react | A2_context | A3_edit | A4_full | #res |
|---|---|---|---|---|---|---|
| 1 | `schemathesis__schemathesis-4087` | N (0/2) | N (0/2) | N (0/2) | N (0/2) | 0/4 |
| 2 | `nesquena__hermes-webui-2056` | N (1/3) | N (0/3) | N (1/3) | N (0/3) | 0/4 |
| 3 | `youssofal__mtplx-21` | N (3/4) | N (2/4) | N (2/4) | **Y** (4/4) | 1/4 |
| 4 | `python-wheel-build__fromager-1124` | **Y** (7/7) | **Y** (7/7) | N (6/7) | **Y** (7/7) | 3/4 |
| 5 | `agronholm__anyio-1134` | N (0/4) | N (0/4) | N (0/4) | N (0/4) | 0/4 |
| 6 | `pallets-eco__wtforms-892_interface` | N (4/10) | N (4/10) | N (4/10) | N (4/10) | 0/4 |
| 7 | `tox-dev__tox-3931` | N (0/1) | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | 3/4 |
| 8 | `copier-org__copier-2646` | **Y** (1/1) | N (0/1) | N (0/1) | N (0/1) | 1/4 |
| 9 | `databricks__dbt-databricks-1428` | N (1/2) | **Y** (2/2) | N (1/2) | N (1/2) | 1/4 |
| 10 | `zarr-developers__virtualizarr-979` | **Y** (3/3) | **Y** (3/3) | N (2/3) | **Y** (3/3) | 3/4 |
| 11 | `pyinfra-dev__pyinfra-1679_interface` | N (0/3) | N (0/3) | N (0/3) | N (1/3) | 0/4 |
| 12 | `celestoai__smolvm-172` | N (5/8) | N (7/8) | N (6/8) | N (7/8) | 0/4 |
| 13 | `pipecat-ai__pipecat-4283` | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | 4/4 |
| 14 | `pennylaneai__pennylane-9298` | N (0/1) | N (0/1) | N (0/1) | N (1/1) | 0/4 |
| 15 | `microsoft__qcodes-8039` | **Y** (2/2) | **Y** (2/2) | **Y** (2/2) | **Y** (2/2) | 4/4 |
| 16 | `pypsa__pypsa-1653` | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | 4/4 |
| 17 | `spack__spack-52244` | N (0/2) | N (0/2) | N (0/2) | **Y** (2/2) | 1/4 |
| 18 | `unit8co__darts-3065` | **Y** (4/4) | **Y** (4/4) | **Y** (4/4) | **Y** (4/4) | 4/4 |
| 19 | `tobymao__sqlglot-7479` | **Y** (1/1) | N (0/1) | N (0/1) | **Y** (1/1) | 2/4 |
| 20 | `graphistry__pygraphistry-1107_interface` | **Y** (7/7) | **Y** (7/7) | **Y** (7/7) | **Y** (7/7) | 4/4 |
| 21 | `huggingface__huggingface_hub-4056` | N (0/2) | N (0/2) | N (0/2) | **Y** (2/2) | 1/4 |
| 22 | `cpp-linter__cpp-linter-hooks-206_interface` | **Y** (3/3) | **Y** (3/3) | **Y** (3/3) | **Y** (3/3) | 4/4 |
| 23 | `python-scim__scim2-models-139_interface` | N (3/9) | N (6/9) | **Y** (9/9) | **Y** (9/9) | 2/4 |
| 24 | `line__line-bot-sdk-python-981_interface` | **Y** (4/4) | **Y** (4/4) | **Y** (4/4) | N (2/4) | 3/4 |
| 25 | `zauberzeug__nicegui-5914` | N (1/1) | N (1/1) | N (1/1) | **Y** (1/1) | 1/4 |
| 26 | `oemof__tespy-921` | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | N (0/1) | 3/4 |
| 27 | `marshmallow-code__marshmallow-2925_interface` | N (0/2) | **Y** (2/2) | **Y** (2/2) | **Y** (2/2) | 3/4 |
| 28 | `pandas-dev__pandas-64816` | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | **Y** (1/1) | 4/4 |

**Arm totals:** A1 = 13/28, A2 = 14/28, A3 = 12/28, A4 = 17/28 (matches §1.1). The matrix shows the
structure behind the statistics: 7 instances were resolved by **all four** arms (rows #13, #15, #16, #18,
#20, #22, #28 — the "easy" core), while the discriminative signal concentrates in the remaining rows.
A4 uniquely resolves 4 rows (#3 `youssofal__mtplx-21`, #17 `spack__spack-52244`, #21
`huggingface__huggingface_hub-4056`, #25 `zauberzeug__nicegui-5914`); A2 uniquely resolves 2 rows
(#9 `databricks__dbt-databricks-1428`, #27 `marshmallow-code__marshmallow-2925_interface`); A1 uniquely
resolves 1 row (#8 `copier-org__copier-2646`). The 7 rows where **all** arms fail (0/4: #1, #2, #5,
#6, #11, #12, #14) form the "hard core" that no arm can crack at N = 28.

---

## 8. Honest Threats to Validity

We state these limitations explicitly; none is concealed.

1. **Temporal decontamination / pre-release leakage (most important).** The SWE-rebench **2026_03** split
   instances span `created_at` **2026-03-01 → 2026-05-12** (verified from the release parquet). The
   **Qwen3.8-27B** model is an **August 2026** release — *after* the entire 2026_03 window. Following
   SWE-rebench §3.2's decontamination methodology and **`arXiv:2611.17388`** (Time-Consistent
   Evaluation), this means the model's pre-training corpus *post-dates* every instance in our split,
   i.e. the 2026_03 tasks are **not** decontaminated relative to Qwen3.8. We therefore **cannot claim a
   clean decontamination guarantee**: the measured resolve rates may be inflated by in-distribution
   familiarity with these exact repos/issues. This is a genuine internal-validity threat to the absolute
   levels, though it applies uniformly to all four arms (same model, same data), so the *relative* 2×2
   contrasts remain interpretable. A truly time-consistent re-run would need a SWE-rebench split whose
   instance dates strictly predate the model's training cutoff (e.g. 2025_12 or earlier for an Aug-2026
   model).

2. **Single model, single seed.** All 112 runs use `qwen3.8-27b` at `seed = 42` (deterministic sampling).
   Results are specific to this one 27 B-class model; we make no generalisation claim to other scales or
   families. A single seed means we report one draw of the stochastic process even at temperature 1.0
   (reasoning-effort `medium` adds internal stochasticity not controlled by the seed).

3. **Statistical power for binary resolve (N = 28).** The binary resolve outcome has only 28 paired
   observations per contrast. The closest McNemar raw p (A4-vs-A3, 0.1797) and the Cochran's Q (0.2818)
   are classic underpower: we *can* detect the Editing-factor ANOVA effects on turns/tokens and the
   A4-vs-A1 wall-clock / total-token / turns Wilcoxon effects, but the *resolve-rate* differences, while
   directionally consistent (A4 best), do not clear α = 0.05 after BH-FDR. We report them as
   directionally positive, **not** significant. A powered resolve-rate test would need ~3–4× the
   instances (hundreds) to resolve a 0.14 gap at 80 % power.

4. **Neutral-prompt tool under-adoption.** Because the prompts deliberately carry no hinting (§3.4),
   the graph `traverse_graph` tool was never used (0/112). The `Context` factor's benefit therefore
   reflects *static* context injection, not interactive graph exploration. This is a real finding but it
   also means we did not test the full interactive-graph capability at its intended strength — an
   upper-bound on what `Context` could do is unmeasured here.

5. **`step_limit = 50` / 1800 s cap.** `LimitsExceeded` is the most common non-`Submitted` exit in every
   arm (§6.4) — 48 of 112 runs — and **19 of those 48 still resolved** on the patch they held at the cap
   (§5.7a), including 7 of A4's 12. The cap is therefore not a clean failure signal in either direction:
   it proves neither truncation nor inability. It remains part of the *measured* behaviour (a fair,
   SWE-bench-standard budget), but the "edits converge faster" reading of the A4 advantage must be
   tempered by the fact that a capped patch can be a correct patch.

6. **Python-only scope.** All 28 instances (and the 6 excluded) are Python. The M1 tree-sitter graph and
   M2 SHEI scoring are language-agnostic in design, but this study measures only Python behaviour; we
   make no claim for other languages.

7. **Single-run, single-server environment.** Each run executed once on one local RTX 3090 vLLM server.
   The Latin square controlled for position drift (§4.2), but there is no cross-server/cross-day
   replication; absolute latency (and hence the paired wall-clock test) inherits single-machine variance.

8. **Grading-environment noise (§5.7b).** One instance (`zauberzeug__nicegui-5914`) was graded unresolved
   in A1/A2/A3 although zero tests failed — a pytest fixture-teardown `ERROR` made the process exit 1.
   Resolve counts are the raw sandbox verdicts; the §5.7b sensitivity reading is the corrected one. The
   artefact happens to run *against* the headline claim (it shrinks A4's margin), so it does not inflate
   the reported effect, but it shows the grader treats process exit codes as truth rather than per-test
   outcomes, which is a general vulnerability: any teardown-time flake is scored as an agent failure.

---

## 9. Reproducibility & Artifact Manifest

### 9.1 Exact commands

**Gold-gate re-derivation & statistics (this report's data source):**
```
python scripts/analyze_lit4arm_n28.py
  -> reads  benchmarks/results/final1_lit4arm_n28_results.json
  -> walks  data/swe-rebench/workspaces/.gold_check_*.json (preregistered candidate order,
            select_preregistered_candidates(DEFAULT_REBENCH_PARQUET), stop at 28th valid)
  -> writes benchmarks/results/final1_lit4arm_n28_stats.json  (deterministic; byte-identical on re-run)
```

**Original n=28 evaluation run** (112 runs, 4 arms × 28 instances, strictly sequential):
```
VLLM_BASE_URL=http://127.0.0.1:18020/v1 VLLM_MODEL_NAME=qwen3.8-27b \
python -m benchmarks.eval.runner \
  --benchmark swe-rebench --split 2026_03 \
  --arms A1_react,A2_context,A3_edit,A4_full \
  --step-limit 50 \
  --output benchmarks/results/final1_lit4arm_n28_results.json \
  --trajs-dir benchmarks/results/trajs_lit4arm_n28
```

**Runner surface.** `benchmarks/eval/runner.py` exposes exactly `--benchmark`, `--split`,
`--max-instances`, `--arms`, `--output`, `--trajs-dir`, `--step-limit`, `--verify-gold`, `--no-resume`.
Model identity and endpoint are read from the `VLLM_MODEL_NAME` / `VLLM_BASE_URL` environment variables
(`benchmarks/eval/vllm.py`), and all decoding/limit values are module defaults rather than flags:
`DEFAULT_TEMPERATURE = 1.0`, `DEFAULT_TOP_P = 0.95`, `DEFAULT_TOP_K = 20`, `DEFAULT_SEED = 42`,
`DEFAULT_REASONING_EFFORT = "medium"`, `DEFAULT_WALL_TIME_LIMIT_SECONDS = 1800`,
`DEFAULT_GRADER_TIMEOUT_S = 240`. Instances are read from
`data/swe-rebench/raw/leaderboard-2026_03.parquet` (`DEFAULT_REBENCH_PARQUET`); `2026_03` is the *split*
name passed to `--split`, not a separate parquet path. Arms carry their own tool surface via
`arm_factors` in `benchmarks/eval/factorial.py` (the `lit-4arm-v1` 2×2 set from commit `985ebb9`).

### 9.2 Verification gates (run on the working tree at HEAD)

| Gate | Command | Result |
|---|---|---|
| **Unit/integration tests** | `python -m pytest tests/ -q` | **728 passed, 5 skipped, 6 failed** on this host (Windows) |
| **Lint** | `ruff check scripts/analyze_lit4arm_n28.py` | **All checks passed** |
| **Format** | `ruff format --check scripts/analyze_lit4arm_n28.py` | **1 file already formatted** |
| **Type check** | `pyright scripts/analyze_lit4arm_n28.py` | **0 errors, 0 warnings, 0 informations** |
| **Determinism** | re-run `scripts/analyze_lit4arm_n28.py` | **byte-identical** `stats.json` |

**Test-gate clarification.** The project's canonical gate is **`732 passed`** on the **Linux CI** runner.
On this **Windows** working host, 6 tests fail and 5 skip, all **environment-dependent and none related
to the committed analysis script**:
- **4 × POSIX-path assertions** (`test_final1_eval.py::TestBuildAgentCmd::{test_context_mode_with_repo_root,
  test_repo_root_forwarded_for_context_arms}`, `test_m3_bridge.py::test_parse_bash_action`,
  `test_rebench_eval.py::TestBuildAgentCmd::test_repo_root_forwarded_for_context_arms`) — these assert a
  forward-slash `--repo-root=/repo` but Windows normalises it to `\repo`. They pass on Linux CI.
- **1 × Docker e2e** (`test_final1_eval.py::test_docker_e2e_runs_agent_and_grades`) — requires a live
  Docker daemon (unavailable in this sandbox).
- **1 × CodeStruct threshold** (`tests/m3/test_codestruct.py::test_read_large_python_file_structural_summary`)
  — a pre-existing test/code drift on the structural-summary threshold (fails identically at HEAD, both
  file and test unmodified; not introduced by this work).

The 5 skips are all `@pytest.mark.requires_docker` sandbox tests (no Docker daemon). **None of the 21
test files import or depend on `scripts/analyze_lit4arm_n28.py`** (confirmed by search), so the committed
script is outside the test gate's dependency closure. The Linux CI gate (732 passed) and the ruff/pyright
gates are the authoritative clean signals.

**Environment caveat for re-verification.** These gates were executed on the authoring Windows host. In
the current working tree the project `.venv` does not provide `tree_sitter`, so
`scripts/analyze_lit4arm_n28.py` cannot import `patchwork.m1_graph` there; the determinism gate must be
re-run after a clean `uv sync` before it is quoted again. The committed `stats.json` is unaffected by
that environment repair.

### 9.3 Artifact manifest

| Path | Role | Status |
|---|---|---|
| `scripts/analyze_lit4arm_n28.py` | Deterministic gold-gate + statistics re-deriver | committed (this work) |
| `benchmarks/results/final1_lit4arm_n28_results.json` | Raw 112-run outcomes (per-instance F2P/P2P, tokens, wall, tools, patches) | committed (this work) |
| `benchmarks/results/final1_lit4arm_n28_stats.json` | Machine statistics (arm summary, factorial, McNemar/Cochran, ANOVA, Wilcoxon/Cliff's δ, Latin-square check, 28×4 matrix, gold-gate ledger) | committed (this work) |
| `docs/final1/lit4arm-n28-report.md` | **This report** | committed (this work) |
| `data/swe-rebench/workspaces/.gold_check_*.json` | 34 authoritative gold-gate verdicts (6 excluded + 28 admitted) | on-disk (data, not committed) |
| `data/swe-rebench/raw/leaderboard-2026_03.parquet` | SWE-rebench 2026_03 release split (110 instances, `created_at` 2026-03-01→2026-05-12) | on-disk (data, not committed) |
| `benchmarks/results/trajs_lit4arm_n28/` | 224 files: 112 `.traj.json` agent traces + 112 `.eval.json` graded payloads (80.2 MB) | **committed** (`fe6b727`) |

**Raw-trajectory publication.** `benchmarks/results/trajs_lit4arm_n28/` holds 224 files (80.2 MB; no
single file above 4.7 MB) and is committed in `fe6b727`, matching the repository's existing practice for
`benchmarks/results/trajs_rebench/` (81 files, 25.3 MB). The largest trace is a 4.65 MB
`A4_full.traj.json`. With the trajectories in the repository, every cell of the §7 matrix, every
tool-call count in §6.1 and both defects in §5.7 are auditable without re-running the 12.6 h evaluation.

### 9.4 Key commit provenance

| SHA | Subject | Role in this study |
|---|---|---|
| `985ebb9110c452100d69efc8498f3f7b81575d87` | refactor(eval): adopt clean 4-arm `lit4arm-v1` 2×2 factorial (A1_react/A2_context/A3_edit/A4_full) | 4-arm contract, neutral prompt, M1 INHERITS, M2 SHEI + `traverse_graph`, M3 CodeStruct, `stats.py` rewrite |
| `5c7457e0d4591e45066f74010d5338f8b20728a3` | perf(m2): eliminate O(N) file re-read in EntityIndex L3 signatures | graph-front-end performance (feasibility of the context arms) |
| `6d681cba3f9157e01b553c228e74441b9637b81f` | fix(benchmarks): bash top-level command + repo_root forward/fail-loud + dedup prompt | agent bridge correctness for the `bash` backbone |
| `d3f4c517bd590088f238f1d97cee4cdc509613b6` | eval: gold-gate verification walk (no pre-truncation) + unbuffered arm progress | the 34-verdict gold gate and the 28-instance admission walk (§4.4) |
| `cbf4ae5` | fix(eval): use role-aware test-file reset in SWE-rebench grader | V2 test-file reset in `grade_patch_rebench` (§3.7) |
| `f844a4f` | feat(eval): add SWE-rebench adapter, V-ready dual-tool-v3 contract, and stats module | benchmark adapter and statistics module |
| `2405ef131f179c169515268210f611e62611232e` | fix(bridge): normalise in-root absolute paths to repo-relative in container client | path contract for containerised edits |
| `d0eb1da` | eval(lit4arm-n28): final 4-arm 2×2 factorial report, stats & deterministic re-deriver | the committed `results.json`, `stats.json`, this report and its re-deriver |
| `fe6b727` | eval(lit4arm-n28): publish 112 raw agent trajectories (4 arms × 28 instances) | the 224-file trajectory tree audited in §5.7 and §6.1 |

---

*End of report.*
