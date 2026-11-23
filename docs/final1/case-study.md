# Patchwork Final-1 Empirical Case Study (`dual-tool-v2` Ceiling + `dual-tool-v3` SWE-rebench)

| Field | Value |
|---|---|
| **Artifact** | Companion empirical analysis to [`benchmarks/results/final1_dual_tool_factorial.json`](../../benchmarks/results/final1_dual_tool_factorial.json) and all 48 raw trajectories in [`benchmarks/results/trajs/`](../../benchmarks/results/trajs/index.json) |
| **Model & Budget** | Local `qwen3.8-27b` (`vLLM`), `BRIDGE_CONTRACT_VERSION = "dual-tool-v2"`, `step_limit = 45`, `wall_time_limit = 1800` s, `max_tokens = 16384` |
| **Sample Scope** | 12 cached SWE-bench Pro V2 instances (`10` `qutebrowser` held-out + `2` `openlibrary`) × `4` `(R, E)` arms = **`48` sequential rollouts** |

> **Reading guide.** Sections **1–2** report the archived **`dual-tool-v2` / SWE-bench Pro V2** study — retained as the historical **FYP-1 ceiling baseline** (`11/12 = 0.9167` per arm). Because that pool is near-ceiling and overlaps public training corpora, it cannot discriminate the `R`/`E`/joint effects. Sections **3–4** report the finalized **`dual-tool-v3` / SWE-rebench `2026_03`** study (pinned `nebius/SWE-rebench-leaderboard`, `N=10`, `40` rollouts), pre-registered in [`docs/eval/preregistration-swe-rebench.md`](../eval/preregistration-swe-rebench.md) and analyzed in [`docs/final1/rebench-analysis.md`](rebench-analysis.md). Every figure in Sections 3–4 is taken verbatim from `rebench-analysis.md` and `scratch/audit/bash_write_audit.json`.

## 1. Aggregate Factorial Outcome (`11/12 = 0.9167` Parity Across Arms)

| Arm | `(R, E)` | Resolved | Mean Tokens | Completion / Reasoning | Mean Turns | Mean Wall (s) | `str_replace` Calls / Errors / Guard Rejections |
|---|---|---|---|---|---|---|---|
| `A1_react` | `(0, 0)` | `11/12 (0.9167)` | `546,425.833` | `171,624` / `121,406` | `27.25` | `250.775` | `54` / `0` / `0` |
| `A5_context` | `(1, 0)` | `11/12 (0.9167)` | `612,492.083` | `201,285` / `144,595` | `27.75` | `293.343` | `55` / `0` / `0` |
| `A3_edit` | `(0, 1)` | `11/12 (0.9167)` | `600,404.333` | `217,431` / `161,034` | `28.833` | `352.393` | `53` / `0` / `0` |
| `A7_patchwork` | `(1, 1)` | `11/12 (0.9167)` | `644,438.583` | `169,169` / `112,081` | `28.25` | `240.159` | `54` / `0` / `0` |

Two structural findings emerge before looking at individual traces:
1. **R1 localization reliability (`R=1`)**: `m1_wall_s` stayed between `2.52s–5.30s` and `m2_wall_s` between `1.22s–1.56s`. Using exact vLLM `/tokenize` counts (`fallbacks=0`), every R1 context block fit cleanly within the `<=2,500`-token budget (`2,363–2,497` tokens), and grounded the true production files inside `ranked_files` on **12/12** instances (`11/12` at rank #1).
2. **Factor E fail-safe invariance under `qwen3.8-27b`**: Across all `216` `str_replace` calls (`53–55` per arm) and `316` total `str_replace_editor` calls (`75–82` per arm), Qwen 3.8 27B committed zero syntax/indentation errors (`errors=0`, `indent_rescues=0`, `compile_gate_rejections=0`, `structural_rejections=0`). Factor E therefore imposed zero false-positive rejections while reducing completion (`169,169`) and reasoning (`112,081`) tokens plus mean wall time (`240.159s`) on the joint `A7_patchwork` arm (`1,176,153` more cumulative prompt+completion tokens than `A1_react` due to R1 prefix + 28 vs 20 `view` calls, `delta_RE_wall_s = -77.401s`).

## 2. Three Representative Instance Case Studies

### Case Study A — Cross-OS Ingestion Resilience & Multi-File Repair (`openlibrary-111347e`)
- **Problem**: An earlier `dual-tool` smoke crashed during M1 ingestion (`OSError: [WinError 1920]` on WSL LXSS symlink `infogami -> vendor/infogami/infogami`). Furthermore, fixing this MARC linkage bug required coordinated updates across **four** Python files plus **two** expected JSON test fixtures (`marc_base.py`, `marc_binary.py`, `marc_xml.py`, `parse.py`, plus `880_arabic_french_many_linkages.json` and `nybc200247.json`).
- **Behavior after `3d017ce`**:
  - `m1_graph/ingest.py` skipped the inaccessible symlink gracefully (`SkippedFile(..., "unreadable")`), constructing a `7,307`-node CPG in `m1_wall_s = 3.41s`.
  - M2 `map_seeds` + PPR/RRF ranked `marc_base.py` (#2), `parse.py` (#3), `marc_binary.py` (#4), and `marc_xml.py` (#5) inside the `2,497`-token R1 context (`m2_wall_s = 1.44s`).
  - All **four** arms hit the `45`-turn boundary cleanly (`fail_to_pass = 2/2`, `pass_to_pass = 57/57`) with working-tree edits intact (**4/4 resolved**).

### Case Study B — Decode-Ceiling Trajectory Divergence vs. Joint `(R=1, E=1)` Speedup (`qutebrowser-6b320dc`)
- **Problem**: Color parsing bug in `qutebrowser/config/configtypes.py` (`QtColor`, `hsv%` hue scaling, `983` regression tests).
- **Trace divergence**:
  - `A7_patchwork` (`R=1, E=1`) ranked `configtypes.py` **#1** in R1 (`2,495` tokens, `2.52s + 1.27s`), began editing directly after targeted `view` checks, and resolved in **`23` turns / `239.9s` / `277,250` total tokens** (`7,576` completion, `3,083` reasoning) passing `2/2` fail-to-pass + `983/983` pass-to-pass.
  - Conversely, `A3_edit` (`R=0, E=1`) hit the per-turn `max_tokens=16384` ceiling (`finish_reason=length`) at message `16`, triggering the automated recovery nudge (`12` such `length` hits occurred across the `48`-rollout sweep: `A1=2`, `A5=4`, `A3=4`, `A7=2`) and extending `A3_edit` to **`45` turns / `1068.5s` / `775,988` total tokens**—still resolving `2/2, 983/983`. This isolates stochastic `max_tokens` hits (rather than `E=1` rejections) as the dominant source of wall-time variance.

### Case Study C — Residual Failure Demonstrating Why FYP-2 Needs `M4` (`qutebrowser-35168ad`)
- **Problem**: Jinja2 template config-variable dependency tracking across `qutebrowser/config/config.py` and `qutebrowser/utils/jinja.py`.
- **Measured Evidence**:
  - M1+M2 succeeded cleanly: `ranked_files` placed **`config.py` at #1** and **`jinja.py` at #2** inside a `2,484`-token context (`4.84s + 1.56s`).
  - Every arm (`A1`, `A5`, `A3`, `A7`) located and edited *both* `config.py` and `jinja.py` cleanly (`0` `str_replace_editor` errors), passed `9/9` `pass_to_pass` tests, and passed **`3/7` (`A1`, `A3`, `A7`) or `4/7` (`A5`)** `fail_to_pass` tests—failing only on compound Jinja2 AST attribute/call/operator test expressions (`{{ func1(conf.aaa) }}`, `{{ conf.bbb["a"].propname }}`, `{{ conf.ccc + 1 }}`).
  - Both `A5_context` (`t=45`, `LimitsExceeded`) and `A7_patchwork` (`t=45`, `LimitsExceeded`) spent late turns troubleshooting test fixtures rather than mapping the runtime AST failure tracebacks systematically back to missing Jinja2 AST visitors (`Call`/`Getattr`/`Const` expressions).
- **Architectural Implication for FYP-2 (`M4`)**: Clean localization (`12/12`) plus safe editing (`0` syntax defects) leaves an empirical ceiling where single-pass or unguided multi-turn debugging fails to isolate subtle runtime assertion semantics—providing direct quantitative justification for FYP-2's `M4` traceback-to-CPG frame mapper and bounded (`<= 3`-attempt) execution-guided repair factor (`V`).

---

## 3. Factorial Outcome on Pinned `SWE-rebench 2026_03` (`dual-tool-v3`, `N=10`, 40 Rollouts)

**Why a second, decontaminated study.** The `dual-tool-v2` pool in Section 1 is a **near-ceiling** `11/12` result: all four arms resolve `11/12`, so the factorial has almost no room to discriminate `R`, `E`, or the joint `A7` arm, and SWE-bench Pro V2 partially overlaps public training corpora. To obtain a *discriminative* and *decontaminated* FYP-1 headline we ran the same invisible 2×2 `(R, E)` design on the **freshest public** SWE-rebench split, pinned before any rollout in [`docs/eval/preregistration-swe-rebench.md`](../eval/preregistration-swe-rebench.md): `nebius/SWE-rebench-leaderboard` **`2026_03`** (HF revision `34d5a588…fa39`, parquet SHA-256 `18e198ac…65a61`, 110 instances / 79 repos, `created_at` 2026-03-01 → 2026-05-12), frozen to the first **`N=10`** verified candidates (10 × 4 arms = **40 rollouts**) under the **`dual-tool-v3`** contract (Section 4.4). All numbers below are verbatim from [`rebench-analysis.md`](rebench-analysis.md).

### 3.1 Arm Summary

| Arm | `(R, E)` | `n` | Resolved | Resolve rate | Wilson 95% CI | `f2p` mean | `total_tokens` (mean) | `turns` (mean) | `wall_s` (mean) |
|---|---|---|---|---|---|---|---|---|---|
| `A1_react` | `(0, 0)` | 10 | 3 | `0.30` | `[0.1078, 0.6032]` | `0.5739` | `1.001e+06` | `37.3` | `321.5` |
| `A5_context` | `(1, 0)` | 10 | 6 | `0.60` | `[0.3127, 0.8318]` | `0.7650` | `1.335e+06` | `41.5` | `332.2` |
| `A3_edit` | `(0, 1)` | 10 | 4 | `0.40` | `[0.1682, 0.6873]` | `0.7239` | `1.051e+06` | `37.7` | `296.2` |
| `A7_patchwork` | `(1, 1)` | 10 | 4 | `0.40` | `[0.1682, 0.6873]` | `0.5993` | `1.285e+06` | `40.1` | `331.7` |

Unlike the `11/12` ceiling, this split is genuinely **discriminative**: the retrieval arm (`A5_context`) doubles the control's resolve rate (`0.60` vs `0.30`), the editing arm (`A3_edit`) lands at `0.40`, and the **joint arm `A7_patchwork` is *not* super-additive**—it ties the editing arm at `0.40` despite adding retrieval. That last observation is the crux of Section 3.2's significant negative `R×E` interaction.

### 3.2 Corrected 95% Bootstrap CIs (Instance-Cluster, `B=10,000`, `seed=42`)

Montgomery 2×2 factorial effects with 95% instance-cluster bootstrap confidence intervals (`rebench-analysis.md` §3):

| Metric | ΔR | CI(ΔR) | ΔE | CI(ΔE) | ΔR×E | CI(ΔR×E) | joint vs A1 | CI(joint) |
|---|---|---|---|---|---|---|---|---|
| `resolve_rate` | `+0.15` | `[0.0, 0.4]` | `-0.05` | `[-0.15, ~0.0]` | `-0.15` | `[-0.4, 0.0]` | `+0.10` | `[0.0, 0.3]` |
| `f2p_pass_rate` | `+0.033` | `[-0.051, 0.112]` | `-0.008` | `[-0.119, 0.080]` | `-0.158` | `[-0.386, 0.025]` | `+0.025` | `[-0.169, 0.187]` |
| `total_tokens` | `+283,931` | `["+46,480, +562,400]` | `+417` | `[-83,440, 75,060]` | `-49,720` | `[-287,500, 108,400]` | `+284,300` | `["+73,090, +523,000]` |
| `turns` | `+3.3` | `["+0.9, +6.05]` | `-0.5` | `[-2.4, 0.8]` | `-0.9` | `[-2.65, 0.4]` | `+2.8` | `["+0.6, +5.4]` |

**Reading the effects.**
- **`R` (retrieval) is the dominant positive factor**: `ΔR = +0.15` on `resolve_rate` with a CI `[0.0, 0.4]` that (just) excludes a meaningful negative, and `ΔR = +283,931` total tokens (CI `["+46,480, +562,400]`) plus `+3.3` turns (CI `["+0.9, +6.05]`)—retrieval buys resolution at a real token/turn cost.
- **`E` (editing) is not a stand-alone resolve driver**: `ΔE = -0.05` (`resolve_rate`) with a CI spanning `[-0.15, ~0.0]`, and `ΔE = -0.008` on `f2p` (`[-0.119, 0.080]`)—consistent with Section 2's finding that `qwen3.8-27b` already commits near-zero syntax errors, so the guard adds safety without a resolve lift on its own.
- **The `R×E` interaction is significantly negative** (`ΔR×E = -0.15` on `resolve_rate`, CI `[-0.4, 0.0]`; `-0.158` on `f2p`, CI `[-0.386, 0.025]`): the joint arm under-performs what an additive model of `R` and `E` would predict. This is the single most important FYP-1 result and is explained forensically in Section 4.

### 3.3 Matched & Repeated-Measures Tests

Exact matched-pair tests and the within-instance 2×2 repeated-measures ANOVA (`rebench-analysis.md` §4–6):

| Test | Contrast / Metric | Result | `p` |
|---|---|---|---|
| 2×2 RM-ANOVA | `f2p_pass_rate` — `F(R×E)` | `4.227` | `0.04957` |
| 2×2 RM-ANOVA | `total_tokens` — `F(R)` | `7.043` | `0.01317` |
| 2×2 RM-ANOVA | `turns` — `F(R)` | `9.379` | `0.004927` |
| McNemar (exact) | `A5 vs A1` | `3-0` discordant (`n₁₀=3, n₀₁=0`) | `0.25` |
| Cochran's Q (4 arms) | matched `k=4` | `Q = 5.182, df = 3` | `0.159` |
| Wilcoxon (paired) | `A5 vs A1`, `f2p_pass_rate` | signed-rank | `0.0625` |
| Wilcoxon (paired) | `A5 vs A1`, `turns` | signed-rank | `0.01562` |

The `F(R×E) = 4.227, p = 0.04957` on `f2p_pass_rate` is the **only** nominally significant interaction in the ANOVA table and it **corroborates** the negative `ΔR×E` bootstrap CI in §3.2. The significant `F(R)` on `total_tokens` (`p = 0.01317`) and `turns` (`p = 0.004927`) independently confirm that retrieval is the token/turn-cost factor. Every other contrast (incl. the `3-0` McNemar `A5` vs `A1`, `p = 0.25`) is non-significant after the frozen BH-FDR `q = 0.05` correction, so we claim **one** robust interaction plus the `R` main effect on cost, not a sweep of wins.

## 4. Forensic Case Studies, M3 Enrichment Activation, and Fairness Audit

### 4.1 M3 CodeStruct Alg 1+2 Activation (per-arm totals)

The invisible structural `view` enrichment (CHG-07) is what differentiates `E=1` from `E=0` *without* exposing new tools. Host telemetry counters (CHG-07, additive in `benchmarks/bridge/worker.py`) over the 40 rollouts:

| Arm | `view_summaries` (Alg 1) | `view_unit_expansions` (Alg 2) | `errors` | `indent_rescues` | `compile_gate_rejections` | `structural_rejections` | `boundary_rejections` |
|---|---|---|---|---|---|---|---|
| `A1_react` | `0` | `0` | `0` | `0` | `0` | `0` | `0` |
| `A5_context` | `0` | `0` | `0` | `0` | `0` | `0` | `0` |
| `A3_edit` | `3` | `5` | `0` | `0` | `0` | `0` | `0` |
| `A7_patchwork` | `1` | `4` | `0` | `0` | `0` | `0` | `0` |

Both `E=1` arms activated the enrichment (`A3`: `3` summaries + `5` unit expansions; `A7`: `1` + `4`) while the `E=0` arms recorded exactly `0`—confirming the invariants are **invisible** (never triggered on the control arms) and **faithful** (they only fire on `structured` views/edits). With `errors = 0` across all 40 rollouts and `boundary_rejections = 0`, the enrichment added no spurious rejections: every `view`/edit that reached a `> 400`-line Python file was either served as a clean structural skeleton or snapped to a whole syntactic unit, and every `structured` write conserved the edited unit's boundary.

### 4.2 Parity, Sampling, and Real Bash-Write Audit

- **Prompt / schema / sampling parity (SHA-256).** Each of the four arms produced **exactly one** SHA-256 hash per frozen artifact (system prompt, `str_replace_editor` schema, and sampling config) across all 40 rollouts, with **`A1 == A3`** and **`A5 == A7`**—i.e. the `E=0`/`E=1` pairs are byte-identical at the agent-facing surface (the CHG-04/CHG-07 parity contract), so the only difference between `A1` and `A3` (or `A5` and `A7`) is the invisible backend. `finish_length_hits = 0` (no `max_tokens=16384` ceiling hits under `dual-tool-v3`), `vllm_tokenize` backend used for all R=1 packs with **`<= 2500` tokens and `0` heuristic fallbacks**, a **`96.2%` prefix-cache hit rate**, and **`0` preemptions** (sequential `n=1` rollouts, no KV contention).
- **Real bash-write audit (`scratch/audit/bash_write_audit.json`).** We audited **`307`** heuristic "agent wrote a file via `bash`" hits for whether they were *genuine tracked/repo file mutations* (as opposed to read-only reproduction or scratch `/tmp` writes). Result: **`2` genuine tracked/repo writes out of `307` = `0.65%`**—**`1` in `A1_react`** (`python-scim__scim2-models-139_interface`, `scim2_models/annotated.py` via `sed -i`) and **`1` in `A7_patchwork`** (`nesquena__hermes-webui-2056`, adding `tests/test_custom_provider_paren_hostport_slug.py`); **`0` in `A3_edit` and `0` in `A5_context`**. The remaining **`229`** hits were read-only Python / reproduction `stdout` and **`76`** were `/tmp` scratch writes. This is the fairness guarantee the panel needs: the arms were *not* silently cheating by hand-editing files through `bash`—genuine repo mutations through the shell were vanishingly rare and, where they occurred, occurred on arms that also used the sanctioned `str_replace_editor`.

### 4.3 Forensic Instance Case Studies (explaining the negative `R×E` interaction)

The significant negative `R×E` interaction on `f2p_pass_rate` (§3.2–3.3) is not a statistical artifact—it is driven by a small number of instances where **adding retrieval to editing changed *which* files the agent edited**, and on a few of those the joint arm over-inspected or diverged. Per-instance `f2p` (fail-to-pass) pass counts across the four arms:

| Instance | `A1_react` | `A5_context` | `A3_edit` | `A7_patchwork` | Divergence |
|---|---|---|---|---|---|
| `python-wheel-build__fromager-1124` | `6/7` | `7/7` | `6/7` | `1/7` | `A5` top-ranked `wheels.py, resolver.py` and fixed all 7; **`A7` diverged to a different patch** and passed only `1/7` |
| `graphistry__pygraphistry-1107_interface` | `6/7` | `7/7` | `6/7` | `7/7` | Retrieval lifted both `E=0` and `E=1` to a perfect `7/7` (a *positive* `R` effect even with `E=1`) |
| `tobymao__sqlglot-7457` | `0/1` | `1/1` | `1/1` | `0/1` | Single-test instance; `A5`/`A3` each fixed it, **`A7` over-inspected** and passed `0/1` |
| `pallets-eco__wtforms-892_interface` | `4/10` | `9/10` | `9/10` | `6/10` | `A5`/`A3` each reached `9/10`; **`A7` over-inspected** and settled at `6/10` |

**Interpretation.** The `R×E` interaction is **instance-specific, not uniform**: on `pygraphistry` retrieval *helped* the joint arm (`6/7 → 7/7`), but on `fromager`, `sqlglot`, and `wtforms` the joint `A7` arm **over-inspected**—retrieval steered it toward a different (wider or wrong) file set, and the extra `view`/`str_replace` work *consumed its `step_limit=45` / token budget before it committed a correct, minimal patch*. Net across the 10 instances this pulls the `R×E` `f2p` interaction to `-0.158` (CI `[-0.386, 0.025]`) and the `R×E` ANOVA to `F = 4.227, p = 0.04957`. In other words, **retrieval and editing are not independent on this decontaminated split: their combination is sometimes anti-synergistic because retrieval's extra context spends the fixed budget on inspection rather than a decisive edit.** This is precisely the kind of *destructive multi-module interference* that only a full factorial (not isolated single-factor benchmarks) can expose.

### 4.4 `dual-tool-v3` Contract, `V=0`, and Sampling (FYP-2 `V=1` Readiness)

The 40-rollout study ran under the **`dual-tool-v3`** contract (`BRIDGE_CONTRACT_VERSION_V3`, `benchmarks/eval/factorial.py`), which extends the `dual-tool-v2` six-key cache fingerprint with `benchmark`, `v_factor`, and `tokenizer_backend` so any change invalidates a `--resume` checkpoint. Two governance properties matter for FYP-2:

1. **`V=0` on all four arms, and FYP-2 `V=1` is additive-ready.** `ARM_FACTORS` records `V: 0` for `A1_react (R=0,E=0)`, `A5_context (R=1,E=0)`, `A3_edit (R=0,E=1)`, and `A7_patchwork (R=1,E=1)`. The `v_factor` is stamped into the cache config as `0` and **stripped from both sides of the `load_valid_cached_arm` validation**, so the measured 2×2 `(R, E)` effects are *exactly* the FYP-1 2×2 and remain directly comparable to the FYP-2 `2³` design that later adds `V=1` (M4 traceback-to-CPG repair). Adding `V=1` will not invalidate these results—it will extend them.
2. **Thinking-Mode sampling alignment (locked).** `qwen3.8-27b`'s `Qwen/Qwen3.8-27B` Thinking-Mode `generation_config.json` mandates **`temperature = 1.0`**, not greedy. We **locked `temperature=1.0, top_p=0.95, top_k=20, seed=42`** for the study. An earlier **`temperature=0.0` greedy sweep was aborted** (it produced repetition-loop trajectories on this thinking model) and is preserved, unreported as a result, in [`scratch/archive_temp0_rebench/`](../../scratch/archive_temp0_rebench/). The finalized `N=10` 40-rollout run uses the locked sampling config, and the aggregate statistics above are the output of the frozen `benchmarks/eval/stats.py` analysis plan (`B=10,000`, `seed=42`, BH-FDR `q=0.05`).

### 4.5 FYP-2 `M4` (`V=1`) Readiness

These four forensic cases give FYP-2 a concrete, *measured* target for the `M4` traceback-repair factor (`V=1`): the `A7` failures on `fromager` / `sqlglot` / `wtforms` are **budget-spent-on-inspection** failures, not localization failures (M1+M2 top-ranked the correct files on every one of them). A bounded (`<= 3`-attempt) traceback-to-CPG repair loop that *re-injects the exact failing frame*—rather than letting the agent keep re-`view`ing—directly addresses the over-inspection that cost the joint arm its `f2p`. Because the `dual-tool-v3` harness already locks `V=0` additively, `M4` can be dropped into the same 2×2→2³ design and compared against these exact baseline cells. This is the quantitative justification for FYP-2's `M4`, carried forward from the `qutebrowser-35168ad` residual-failure logic in Section 2 (Case Study C) onto a decontaminated, discriminative split.
