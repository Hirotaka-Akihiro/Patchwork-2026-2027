# k=3 Replication of the Literature-Faithful 4-Arm Study (`lit4arm-n28`, seeds 42/43/44)

**Data:** `benchmarks/results/final1_lit4arm_n28_results.json` (seed 42),
`..._seed43_results.json`, `..._seed44_results.json` — 28 instances x 4 arms x 3 seeds = **336 rollouts**.
**Trajectories:** `benchmarks/results/trajs_lit4arm_n28/` (seed 42), `..._seed43/`, `..._seed44/` — 672 files (`.traj.json` + `.eval.json`).
**Statistics:** `benchmarks/results/final1_lit4arm_k3_stats.json`, re-derived deterministically by
`scripts/analyze_k3.py`. **Per-run table:** `benchmarks/results/final1_lit4arm_k3_runs.csv`.
**Design, prompts, model, budgets:** unchanged from `lit4arm-n28-report.md` (neutral `UNIFIED_SYSTEM_TEMPLATE`,
`qwen3.8-27b` W4A16 at 150 K, 50-turn / 1800 s caps, `temperature=1.0`, Latin-square arm order).
Seeds 43 and 44 were run on 2026-12-01/02 with the same harness; the only harness change between seeds 42 and
43/44 is a grader I/O fix (`bb36263`: decode container output as UTF-8), which cannot alter agent behaviour.

---

## 1. Headline: the single-seed result does not replicate

| Arm | seed 42 | seed 43 | seed 44 | **pooled (n=84)** | 95 % Wilson CI |
|---|---|---|---|---|---|
| `A1_react` | 13/28 | 11/28 | 16/28 | **40/84 (47.6 %)** | [37.3, 58.2] |
| `A2_context` | 14/28 | **20/28** | 12/28 | **46/84 (54.8 %)** | [44.1, 65.0] |
| `A3_edit` | 12/28 | 12/28 | 13/28 | **37/84 (44.0 %)** | [33.9, 54.7] |
| `A4_full` | **17/28** | 15/28 | 14/28 | **46/84 (54.8 %)** | [44.1, 65.0] |

The seed-42 headline — `A4` best at 60.7 %, +4 over `A1` — does not survive replication.
Pooled over three seeds, `A4` and `A2` are tied at 46/84, `A1` sits 6 resolves below them, and `A3`
(the editing-only arm) is **below** the `bash`-only baseline. The solve-rate ordering changes with
the seed: `A4 > A2 > A1 > A3` (42), `A2 > A4 > A3 > A1` (43), `A1 > A4 > A3 > A2` (44).

Majority-of-seeds outcome (an instance counts for an arm if ≥2/3 seeds resolved it), n=28:

| Arm | majority | rate |
|---|---|---|
| `A1_react` | 13 | 46.4 % |
| `A2_context` | 17 | **60.7 %** |
| `A3_edit` | 13 | 46.4 % |
| `A4_full` | 15 | 53.6 % |

## 2. Seed variance and ICC

Per-arm, across the three seeds:

| Arm | rates | range | sd | ICC(1) | instances flipping |
|---|---|---|---|---|---|
| `A1_react` | .464 / .393 / .571 | 17.9 pp | .073 | 0.39 | 13/28 |
| `A2_context` | .500 / .714 / .429 | **28.6 pp** | .121 | 0.48 | 11/28 |
| `A3_edit` | .429 / .429 / .464 | 3.6 pp | .017 | 0.62 | 8/28 |
| `A4_full` | .607 / .536 / .500 | 10.7 pp | .045 | 0.48 | 11/28 |

Two things follow.

1. **The treatment effect is smaller than the seed noise.** `A2` moves 28.6 percentage points across
   seeds — from best arm (seed 43, 71.4 %) to worst (seed 44, 42.9 %). Any single-seed ranking of these
   arms is a draw from that distribution, which is why the seed-42 ranking did not hold.
2. **Instance identity dominates.** ICC 0.39–0.62 means roughly half the variance in resolve is *which
   instance*, not which seed or arm. Adding seeds tightens the estimate of a quantity whose variance is
   between-instance; it does not buy power on resolve. The informative sample remains the 14
   non-unanimous instances, not 84.

## 3. Inferential tests (pooled)

**Pairwise, majority-of-seeds outcome (exact McNemar, BH-FDR over 6):**

| Contrast | b (A) | c (B) | raw p | p (FDR) |
|---|---|---|---|---|
| A2 vs A1 | 6 | 2 | 0.289 | 0.825 |
| A2 vs A3 | 4 | 0 | 0.125 | 0.750 |
| A4 vs A1 | 4 | 2 | 0.688 | 0.825 |
| A4 vs A2 | 1 | 3 | 0.625 | 0.825 |
| A4 vs A3 | 3 | 1 | 0.625 | 0.825 |
| A3 vs A1 | 3 | 3 | 1.000 | 1.000 |

No contrast is significant. The closest is **A2 vs A3 (4–0, raw p = 0.125)** — context-only beats
editing-only — but it does not clear the FDR bar. Note that `A4 vs A2` points the *other* way (1–3):
the full arm does not dominate the context-only arm on the majority outcome.

**2×2 factorial (pooled):**

| Effect | run-level (n=84) | majority (n=28) |
|---|---|---|
| Context main (`A2+A4` − `A1+A3`) | **+0.089** | **+0.107** |
| Editing main (`A3+A4` − `A1+A2`) | −0.018 | −0.036 |
| Interaction | +0.036 | −0.071 |

The only factor that is directionally positive under both codings is **Context**. The Editing factor is
negative at both codings — structured editing, as delivered here, did not help and if anything cost a
little. The interaction is not stable in sign.

## 4. Cost

| Arm | mean total tokens | vs A1 |
|---|---|---|
| `A1_react` | 951 236 | — |
| `A2_context` | 1 010 811 | +6.3 % |
| `A3_edit` | 1 074 750 | +13.0 % |
| `A4_full` | 1 136 140 | **+19.4 %** |

The cost ordering is stable across seeds (A4 > A3 > A2 > A1 in all three), unlike resolve. The graph
context block is cheap (+6 %); the structured-edit tool surface is what costs tokens (+19 % for the full
arm), consistent with the seed-42 analysis.

## 5. Dose: the treatment was still not adopted

Tool calls summed over each seed's 28 runs (per-run mean in brackets):

| Tool | seed 42 | seed 43 | seed 44 | per run |
|---|---|---|---|---|
| `bash` (A1) | 1146 | 1177 | 1126 | 41.1 |
| `bash` (A4) | 979 | 958 | 912 | 33.9 |
| `readCode` (A3) | 150 | 139 | 119 | 4.9 |
| `editCode` (A3) | 46 | 90 | 78 | 2.5 |
| `readCode` (A4) | 166 | 197 | 186 | 6.5 |
| `editCode` (A4) | 65 | 51 | 54 | 2.0 |
| `search_entity` (A2) | 13 | 20 | 12 | 0.5 |
| `search_entity` (A4) | 15 | 17 | 19 | 0.6 |
| `traverse_graph` (all) | 0 | 1 | 0 | 0.004 |

`bash` remains the dominant action in every arm. The structured editor is used ~2 times per run against
~34–41 `bash` calls. **`traverse_graph` was called exactly once in 336 rollouts** (seed 43, A2, one
instance) — the earlier "0/112" becomes "1/336", and the conclusion is unchanged: under neutral
prompting the graph traversal tool is not adopted.

## 6. What this changes in the FYP-1 report

- The headline "A4 resolves 17/28 (60.7 %), the highest of the four arms" must be replaced by the pooled
  numbers: **A2 = A4 = 46/84; A1 40/84; A3 37/84**, no significant contrast.
- The directionally-positive reading moves from the **Editing** arm to the **Context** arm. The
  CodeStruct-style editing factor is not supported by this design at this model scale; the graph-context
  factor is positive but not significant.
- The seed-42 sensitivity analyses (capped-run regrade, nicegui teardown) remain valid for seed 42 only;
  they are not pooled here.
- The correct statistical statement is now "no arm difference survives at n=84 across three seeds;
  context is +0.09 directionally; editing is ~0; the study is variance-dominated," not
  "A4 is best but underpowered."

## 7. Threats to validity (unchanged, plus one)

1. **Instance-level contamination.** Instances were created 2026-03-01 → 2026-05-12; the model is an
   August 2026 release. Absolute resolve rates are not admissible as benchmark numbers; the 2×2
   contrasts are within-model and unaffected.
2. **Effective n = 14.** Seven instances resolve under all four arms and seven under none; only the
   remaining 14 carry signal. Pooling seeds does not create independent instances.
3. **Dose.** `editCode` ≈ 2/run and `traverse_graph` ≈ 0.003/run: the study measures *availability*
   of structured tools, not a forced structured-editing regime. Any claim about CodeStruct's mechanism
   requires a dose-gated arm (bash read-only, or a selector grammar documented in the schema).
4. **Budget binding.** ~43 % of runs hit the 50-turn/1800 s cap; 19 of 48 capped runs in seed 42 still
   resolved, so the cap is not a failure label, but it does bound what any arm can show.

## 8. Reproduce

```
python scripts/analyze_k3.py            # -> k3_stats.json + k3_runs.csv, identical on re-run
python -m benchmarks.eval.runner --benchmark swe-rebench --split 2026_03 \
  --arms A1_react,A2_context,A3_edit,A4_full --step-limit 50 --seed 44 \
  --max-instances 28 --verify-gold \
  --output benchmarks/results/final1_lit4arm_n28_seed44_results.json \
  --trajs-dir benchmarks/results/trajs_lit4arm_n28_seed44
```

Per-seed JSONs are committed; the runner resumes from the per-arm cache, so an interrupted seed
continues where it stopped.
