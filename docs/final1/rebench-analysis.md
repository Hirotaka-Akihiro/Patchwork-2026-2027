# SWE-rebench (`2026_03`) `dual-tool-v3` Empirical & Forensic Analysis

- **Artifacts**: [`benchmarks/results/final1_rebench_factorial.json`](../../benchmarks/results/final1_rebench_factorial.json), [`benchmarks/results/final1_rebench_stats.json`](../../benchmarks/results/final1_rebench_stats.json), [`benchmarks/results/trajs_rebench/`](../../benchmarks/results/trajs_rebench/)
- **Preregistration**: [`docs/eval/preregistration-swe-rebench.md`](../eval/preregistration-swe-rebench.md)
- **Model & Serving**: `qwen3.8-27b` (`T=1.0`, `top_p=0.95`, `top_k=20`, `max_tokens=16384`, `step_limit=45`, `seed=42`, `V=0`, exact `/tokenize` budgets)
- **Execution Wall Time**: `11,074.093 s` (~3.08 hours runner wall; `12,816.4 s` summed arm wall across 40 rollouts)

## 1. Confirmatory Aggregate Results ($N=10$ Instances, $40$ Rollouts)

Evaluating strictly on the pre-registered `N=10`, `seed=42` pool reveals sharp variance between arms without reaching statistical significance under small-sample multiple testing:

| Arm | Factors | Resolved | Wilson 95% CI | F2P Sum (Micro) | F2P Mean (Macro) | P2P Sum | Mean Turns | Mean Tokens | Mean Wall (s) |
|---|---|---|---|---|---|---|---|---|---|
| `A1_react` | `(R=0, E=0)` | **3/10 (30.0%)** | `[0.108, 0.603]` | **32/49 (65.31%)** | `0.5739` | `278/287 (96.86%)` | `37.3` | `1,001,108.8` | `321.55` |
| `A5_context` | `(R=1, E=0)` | **6/10 (60.0%)** | `[0.313, 0.832]` | **41/49 (83.67%)** | `0.7650` | `278/287 (96.86%)` | `41.5` | `1,334,764.0` | `332.24` |
| `A3_edit` | `(R=0, E=1)` | **4/10 (40.0%)** | `[0.168, 0.687]` | **38/49 (77.55%)** | `0.7239` | `278/287 (96.86%)` | `37.7` | `1,051,249.6` | `296.19` |
| `A7_patchwork` | `(R=1, E=1)` | **4/10 (40.0%)** | `[0.168, 0.687]` | **32/49 (65.31%)** | `0.5993` | `230/287 (80.14%)` | `40.1` | `1,285,457.4` | `331.66` |

### Factorial Contrast & Hypothesis Testing Summary

- **Omnibus Binary Test (Cochran's $Q$)**: $Q = 5.182$, $\text{df} = 3$, $p = 0.1590$ (non-significant).
- **Pairwise McNemar Exact Tests**: Lowest raw contrast is `A5_context vs A1_react` (`3` vs `0` discordant pairs, $p = 0.25$, $p_{\text{FDR}} = 1.0$). All FDR-adjusted $p$-values equal `1.0`.
- **$2\times 2$ Repeated-Measures ANOVA**:
  - **`f2p_pass_rate`**: Main effect of $R$ ($F(1,27)=0.187$, $p=0.669$) and $E$ ($F(1,27)=0.010$, $p=0.919$) are non-significant; the interaction term shows $F(1,27)=4.227$, $p=0.0496$, $\eta_p^2=0.0381$ (`did_RE = -0.3157` on macro F2P pass rate, `-0.30` on resolve rate).
  - **`total_tokens` & `turns`**: $R=1$ reliably increases token usage ($+283{,}931.5$ mean tokens/rollout, $F(1,27)=7.043$, $p=0.0132$) and turn counts ($+3.30$ mean turns, $F(1,27)=9.379$, $p=0.0049$) due to injected `<repository_context>` blocks (`~2.5k` initial prompt tokens) and broader multi-file edits.
- **Note on P2P Drops (`278/287` vs `230/287`)**: Across all 35 non-empty patch rollouts, **100%** of executed P2P tests pass. The `0/9` P2P score on `spack-52244` (`A1`, `A5`, `A3`) and `0/57` on `sqlglot-7457` (`A7`) come from `patch_empty=True` (`patch_bytes=0` under `LimitsExceeded`), where the grader skips running pytest cleanly rather than regressions introduced by candidate patches.

## 2. Per-Instance F2P/P2P & Telemetry Matrix (`seed=42`)

| Instance ID | `A1_react` | `A5_context` | `A3_edit` | `A7_patchwork` | Exit Pattern (`LimitsExceeded`) |
|---|---|---|---|---|---|
| `nesquena__hermes-webui-2056` | `0` (`0/3`, `P54/54`) | `0` (`0/3`, `P54/54`) | `0` (`0/3`, `P54/54`) | `0` (`0/3`, `P54/54`) | `0/4` `LimitsExceeded` |
| `python-wheel-build__fromager-1124` | `0` (`6/7`, `P28/28`) | **`1` (`7/7`, `P28/28`)** | `0` (`6/7`, `P28/28`) | `0` (`1/7`, `P28/28`) | `0/4` `LimitsExceeded` |
| `pallets-eco__wtforms-892_interface` | `0` (`4/10`, `P0/0`) | `0` (`9/10`, `P0/0`) | `0` (`9/10`, `P0/0`) | `0` (`6/10`, `P0/0`) | `0/4` `LimitsExceeded` |
| `celestoai__smolvm-172` | `0` (`5/8`, `P94/94`) | `0` (`6/8`, `P94/94`) | `0` (`5/8`, `P94/94`) | `0` (`6/8`, `P94/94`) | `3/4` (`A5,A3,A7`) |
| `pipecat-ai__pipecat-4283` | `1` (`1/1`, `P20/20`) | `1` (`1/1`, `P20/20`) | `1` (`1/1`, `P20/20`) | `1` (`1/1`, `P20/20`) | `1/4` (`A5`) |
| `pypsa__pypsa-1653` | `1` (`1/1`, `P25/25`) | `1` (`1/1`, `P25/25`) | `1` (`1/1`, `P25/25`) | `1` (`1/1`, `P25/25`) | `4/4` `LimitsExceeded` |
| `spack__spack-52244` | `0` (`0/2`, empty) | `0` (`0/2`, empty) | `0` (`0/2`, empty) | `0` (`1/2`, `P9/9`) | `4/4` `LimitsExceeded` |
| `graphistry__pygraphistry-1107_interface` | `0` (`6/7`, `P0/0`) | **`1` (`7/7`, `P0/0`)** | `0` (`6/7`, `P0/0`) | **`1` (`7/7`, `P0/0`)** | `0/4` `LimitsExceeded` |
| `tobymao__sqlglot-7457` | `0` (`0/1`, `P57/57`) | **`1` (`1/1`, `P57/57`)** | **`1` (`1/1`, `P57/57`)** | `0` (`0/1`, empty) | `4/4` `LimitsExceeded` |
| `python-scim__scim2-models-139_interface` | `1` (`9/9`, `P0/0`) | `1` (`9/9`, `P0/0`) | `1` (`9/9`, `P0/0`) | `1` (`9/9`, `P0/0`) | `3/4` (`A5,A3,A7`) |

Overall, **`19/40` rollouts hit `LimitsExceeded`** at `step_limit=45`, showing that the step ceiling binds heavily on multi-file repositories (`smolvm`, `pypsa`, `spack`, `sqlglot`, `scim2-models`), even when edits are correct.

## 3. Forensic Root-Cause Findings: Why `A7_patchwork` Lagged `A5_context`

A direct inspection of all 40 serialized trajectories (`benchmarks/results/trajs_rebench/`) rules out structural editing regressions or context overflow as causes of the negative interaction (`did_RE = -0.30`):

1. **Zero Triggered `E=1` Guard Events**: Across all 20 `E=1` rollouts (`A3_edit` + `A7_patchwork`), `errors = 0`, `indent_rescues = 0`, `compile_gate_rejections = 0`, `structural_rejections = 0`, and `boundary_rejections = 0`. In fact, Alg 1 (`view` summaries/expansions) fired only **`4` summaries and `9` unit expansions** across 20 rollouts (`view_calls = 43` in `A3`, `45` in `A7`).
2. **`86.4%` `bash` Read Bypass**: Matching assistant `bash` tool calls containing file-reading commands (`sed -n`, `cat`, `head`, `tail`, `nl`) reveals **`1,043` bash reads vs. only `164` `str_replace_editor view` calls** (`86.4%` bypass) across all 40 rollouts. Because M3 CodeStruct Alg 1 executes only on `str_replace_editor view`, the agent routinely bypassed the structured viewer.
3. **Early Turn 1–2 Stochastic Divergence Under `T=1.0`, `n=1`**:
   - In every discordant `A5 vs A7` pair (`fromager-1124`, `wtforms-892`, `sqlglot-7457`), **system and initial user prompts were byte-identical**, and **divergence occurred at Turn 1 with `0` prior `str_replace_editor` calls and `0` prior tool output differences**.
   - On `fromager-1124` (`A7` `1/7` vs `A5` `7/7`) and `sqlglot-7457` (`A7` `0/1` empty vs `A5` `1/1`), **`A7_patchwork` recorded `view_calls = 0`**—the M3 code-struct viewer never executed once, meaning `E=1` code had zero causal exposure to the exploration failure.
   - Similarly, on `spack-52244`, `A1_react` and `A3_edit` produced **identical** 45-turn trajectories through turn 45 (`tot_tok = 1,011,414`, `0` edits), while `A7_patchwork` was the *only* arm to generate a working partial patch (`1/2` F2P, `9/9` P2P).
4. **No Context Saturation Collapse**: Maximum single-turn prompt tokens reached `31k–79k` across rollouts—well below `qwen3.8-27b`'s `150,000`-token context limit (`start_swarm.sh`).

## 4. Exploratory Multi-Seed Verification (`k=3`: Seeds `42, 43, 44`)

- **Protocol Status**: Per the deviation policy in [`docs/eval/preregistration-swe-rebench.md`](../eval/preregistration-swe-rebench.md), confirmatory `N=10, seed=42` statistics above remain unmodified. An exploratory `k=3` (`seeds 42, 43, 44`) paired sweep over the four discordant instances (`fromager-1124`, `wtforms-892_interface`, `spack-52244`, `sqlglot-7457`; `32` new rollouts across seeds `43`–`44` combined with seed `42` for `48` paired trajectories total) is recorded in [`benchmarks/results/final1_rebench_multiseed_verification.json`](../../benchmarks/results/final1_rebench_multiseed_verification.json).

### Pooled `k=3` Results (`12` Instance-Seed Pairs per Arm)

| Arm | Factors | Resolved (`12` pairs) | F2P Sum (Micro, `/60`) | F2P Mean (Macro) | P2P Sum (`/282`) | `view` Calls | `bash` Reads (`Bypass %`) | `E=1` Faults / Guards Fired |
|---|---|---|---|---|---|---|---|---|
| `A1_react` | `(0,0)` | `4/12` (`33.3%`) | `36/60` (`60.0%`) | `0.5881` | `273/282` | `40` | `347` (`89.7%`) | `1` editor error |
| `A5_context` | `(1,0)` | **`6/12` (`50.0%`)** | **`45/60` (`75.0%`)** | **`0.6583`** | `159/282` | `51` | `375` (`88.0%`) | `0` errors |
| `A3_edit` | `(0,1)` | `3/12` (`25.0%`) | `40/60` (`66.7%`) | `0.5464` | `216/282` | `43` | `333` (`88.6%`) | `0` errors, `0` rescues/rejects |
| `A7_patchwork` | `(1,1)` | `4/12` (`33.3%`) | `34/60` (`56.7%`) | `0.5036` | `168/282` | `41` | `381` (`90.3%`) | `0` errors, `0` rescues/rejects |

### Cross-Seed Per-Instance Outcomes (`seed 42 / 43 / 44`)

| Instance ID | `A1_react` | `A5_context` | `A3_edit` | `A7_patchwork` |
|---|---|---|---|---|
| `python-wheel-build__fromager-1124` | `6/7`, **`7/7`**, **`7/7`** (`2/3`) | **`7/7`**, **`7/7`**, **`7/7`** (`3/3`) | `6/7`, **`7/7`**, **`7/7`** (`2/3`) | `1/7`, **`7/7`**, **`7/7`** (`2/3`) |
| `pallets-eco__wtforms-892_interface` | `4/10`, `4/10`, `4/10` (`0/3`) | `9/10`, `4/10`, `6/10` (`0/3`) | `9/10`, `4/10`, `4/10` (`0/3`) | `6/10`, `4/10`, `4/10` (`0/3`) |
| `spack__spack-52244` | `0/2`, `1/2`, `1/2` (`0/3`) | `0/2`, **`2/2`**, **`2/2`** (`2/3`) | `0/2`, `1/2`, `1/2` (`0/3`) | `1/2`, **`2/2`**, **`2/2`** (`2/3`) |
| `tobymao__sqlglot-7457` | `0/1`, **`1/1`**, **`1/1`** (`2/3`) | **`1/1`**, `0/1`, `0/1` (`1/3`) | **`1/1`**, `0/1`, `0/1` (`1/3`) | `0/1`, `0/1`, `0/1` (`0/3`) |

### Verification Conclusions
1. **Confirmatory Signal Replicated**: Across 3 independent seeds, `A5_context` leads on both binary resolution (`6/12 = 50.0%`) and summed micro F2P tests (`45/60 = 75.0%`), ahead of `A1_react` (`4/12`, `36/60`), `A7_patchwork` (`4/12`, `34/60`), and `A3_edit` (`3/12`, `40/60`).
2. **Stochastic Outlier Confirmed on `fromager-1124` + Replicated `R=1` Lift on `spack-52244`**: On `seeds 43` and `44`, all four arms resolved `fromager-1124` (`7/7`), proving the `seed=42` `A7` `1/7` result was single-seed sampling noise. Conversely, on `spack-52244`, both `R=1` arms (`A5_context`, `A7_patchwork`) resolved **`2/2` cleanly on both `seed 43` and `seed 44`** (`2/3` overall), whereas both `R=0` arms solved **`0/3`** seeds.
3. **Invariant Telemetry Across All 48 Pooled Rollouts**: Non-empty candidate patches produced **0 P2P regressions** (`p2p_regression=[]`) across every rollout (lower P2P sums stem strictly from `patch_empty=True` short-circuits on `spack` `seed=42` and `sqlglot` `seeds 42–44`). Overall `bash` file reads totaled `1,436` vs. `175` `str_replace_editor view` calls (`89.1%` bypass), and `E=1` triggered `0` errors, rescues, compile rejections, scope rejections, or boundary rejections across all 24 `E=1` rollouts.
