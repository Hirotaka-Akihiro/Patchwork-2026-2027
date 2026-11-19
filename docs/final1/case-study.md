# Patchwork Final-1 Empirical Case Study (`dual-tool-v2`, 48 Rollouts)

| Field | Value |
|---|---|
| **Artifact** | Companion empirical analysis to [`benchmarks/results/final1_dual_tool_factorial.json`](../../benchmarks/results/final1_dual_tool_factorial.json) and all 48 raw trajectories in [`benchmarks/results/trajectories/final1_dual_tool_factorial/`](../../benchmarks/results/trajectories/final1_dual_tool_factorial/) |
| **Model & Budget** | Local `qwen3.8-27b` (`vLLM`), `BRIDGE_CONTRACT_VERSION = "dual-tool-v2"`, `step_limit = 45`, `wall_time_limit = 1800` s, `max_tokens = 16384` |
| **Sample Scope** | 12 cached SWE-bench Pro V2 instances (`10` `qutebrowser` held-out + `2` `openlibrary`) × `4` `(R, E)` arms = **`48` sequential rollouts** |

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
