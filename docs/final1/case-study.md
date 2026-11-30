# Empirical Case Studies: `dual-tool-v2` (SWE-bench Pro) & `dual-tool-v3` (SWE-rebench)

This document synthesizes mechanistic trace evidence across both Final-1 $2\times 2$ sweeps (`qwen3.8-27b`, local RTX 3090). Every behavioral claim traces directly to serialized JSON trajectories in `benchmarks/results/`.

---

## 1. `dual-tool-v2` Parity Sweep (SWE-bench Pro V2, `N=12`, `48` Rollouts)

Across the 12 cached SWE-bench Pro V2 instances (`qutebrowser`, `openlibrary`), all four arms (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`) resolved **`11/12` (`91.67%`)** issues identically, confirming strict ACI/prompt parity (`V=0`) while hitting a clean ceiling on `qutebrowser-35168ade`.

| Case ID | Outcome Pattern | `A1_react` | `A5_context` | `A3_edit` | `A7_patchwork` | Key Behavioral Observation |
|---|---|---|---|---|---|---|
| `qutebrowser-6b320dc` | `1 / 1 / 1 / 1` | `27` turns, `279.3k` tok | `28` turns, `488.0k` tok | `45` turns, `776.0k` tok | `23` turns, `277.3k` tok | `R=1` ranked `configtypes.py` directly at Rank 1; `A7` resolved in the fewest turns (`23`) and tokens (`277.3k`). |
| `openlibrary-111347e` | `1 / 1 / 1 / 1` | `45` turns, `2.27M` tok | `45` turns, `2.26M` tok | `45` turns, `2.26M` tok | `45` turns, `2.70M` tok | `R=1` surfaced all 5 core MARC parser files (`fast_parse.py`, `marc_base.py`, `parse.py`, `marc_binary.py`, `marc_xml.py`) before Turn 1. |
| `qutebrowser-35168ad` | `0 / 0 / 0 / 0` | `35` turns, `593.7k` tok | `45` turns, `1.14M` tok | `37` turns, `624.9k` tok | `45` turns, `1.14M` tok | Remaining cross-arm failure despite accurate `R=1` context (`config.py`, `jinja.py`, `configtypes.py`), motivating execution-guided traceback repair (`M4`, FYP-2). |

---

## 2. `dual-tool-v3` Discordant Trajectory Case Studies (`SWE-rebench 2026_03`, `seed=42`)

To overcome the `dual-tool-v2` ceiling (`11/12`), Patchwork was evaluated on `10` decontamination-clean `SWE-rebench 2026_03` Python issues under `T=1.0`, `step_limit=45`, `max_tokens=16384`, and strict `/tokenize` budget clamping. Resolve counts diverged strongly (`A1=3`, `A5=6`, `A3=4`, `A7=4`), and granular trace inspection isolates why:

### Case A — `python-wheel-build__fromager-1124` (`A1=6/7`, `A5=7/7` Resolved, `A3=6/7`, `A7=1/7`)
- **Divergence Point**: System and user prompts for `A5_context` and `A7_patchwork` are **byte-identical**. Both diverged at **Assistant Turn 1** (`0` prior `str_replace_editor` calls): `A5` searched `/workspace` for `resolve_package_cooldown`, whereas `A7` searched `/root` (`grep -rn ... /root`).
- **`E=1` Exposure Check**: `A7_patchwork` executed **`0` `str_replace_editor view` calls** across 44 turns, instead relying on `bash` file reads and issuing 3 `str_replace` edits that satisfied only `1/7` F2P tests (`28/28` P2P passed). By contrast, `A5_context` inspected `candidate.py`, `resolver.py`, `sources.py`, `wheels.py`, and tests systematically (`15` `view` calls) and resolved `7/7`.
- **Causal Attribution**: Pure `T=1.0` sampling divergence at Turn 1—not CodeStruct `view` interference.

### Case B — `tobymao__sqlglot-7457` (`A1=0/1`, `A5=1/1` Resolved, `A3=1/1` Resolved, `A7=0/1` Empty)
- **Divergence Point**: Identical `A5`/`A7` prompts diverged at **Assistant Turn 1** (`0` prior editor calls): `A5` immediately located the repository root, while `A7` switched to `/tmp` (`cd /tmp && python -c ...`) and ran diagnostic parses across 45 turns without writing any patch (`patch_bytes=0`, `patch_empty=True`, `LimitsExceeded`).
- **`E=1` Exposure Check**: Both `A3_edit` (resolved `1/1`) and `A7_patchwork` recorded **`0` `str_replace_editor view` calls** (`errors=0`, `indent_rescues=0`). Because `A7` emitted an empty patch, the grader short-circuited `P2P` (`0/57`), driving `A7`'s aggregate micro `P2P` drop from `278/287` to `230/287`.

### Case C — `pallets-eco__wtforms-892_interface` (`A1=4/10`, `A5=9/10`, `A3=9/10`, `A7=6/10`)
- **Partial Credit Mechanics**: All 4 arms emitted non-empty, regression-free patches within 29–33 turns, but none satisfied all 10 F2P interface assertions. `A5` and `A3` missed only a single edge-case assertion (`9/10` F2P), whereas `A1` (`4/10`) and `A7` (`6/10`) diverged at Turn 1 under `T=1.0` exploration paths before seeing any `E=1` viewer difference.

### Case D — `spack__spack-52244` (`A1=0/2`, `A5=0/2`, `A3=0/2`, `A7=1/2`)
- **Tool-Step Saturation (`LimitsExceeded`)**: All four arms hit the `45`-turn limit (`186.1 s`–`245.8 s`). `A1`, `A5`, and `A3` exhausted turns on exploratory directory/`view` calls with `0` edits (`patch_bytes=0`, `patch_empty=True`), whereas `A7_patchwork` reached edit submission (`3,943` patch bytes, `1/2` F2P, `9/9` P2P pass)—demonstrating that longer-horizon repository navigation, rather than `R`/`E` incompatibility, limits resolution at `step_limit=45`.

### Case E — `graphistry__pygraphistry-1107_interface` (`A1=6/7`, `A5=7/7` Resolved, `A3=6/7`, `A7=7/7` Resolved)
- **Clean `R=1` Context Lift**: Whenever the baseline exploration reached the same code region, injecting M1/M2 `<repository_context>` (`A5`, `A7`) resolved `7/7` F2P assertions, whereas both `R=0` arms (`A1`, `A3`) missed `1/7` edge assertions (`6/7`).

---

## 3. Synthesized Architectural & Methodology Takeaways for FYP-2

1. **Tool-Use Contract Asymmetric Bypass**: `86.4%` of file inspections (`1,043` `bash` reads vs `164` `str_replace_editor view`) circumvented `str_replace_editor`. Enforcing a symmetric prompt guideline preferring `str_replace_editor view` over raw `bash` `sed`/`cat` across all arms ensures `E=1` structural instrumentation is actually exercised cleanly.
2. **`k >= 3` Seed Control & Visible CodeStruct (`E=2`) Extension (`180` Rollouts)**: Under Qwen-recommended `T=1.0` sampling, single-seed ($n=1$) runs suffer Turn 1–2 trajectory splits across identically prompted arms. Across the classic `120`-rollout (`10 instances × 4 arms × 3 seeds [42, 43, 44]`) dataset (`benchmarks/results/final1_rebench_3seed_factorial.json`), the single-seed `-0.30` interaction vanishes to exact additive independence (`did_RE = +0.0000`, `delta_R = +0.1000`, `delta_E = -0.0667`): `A5_context` resolves `17/30` (`56.7%`, micro F2P `109/147`), `A7_patchwork` `15/30` (`50.0%`), `A1_react` `14/30` (`46.7%`), and `A3_edit` `12/30` (`40.0%`), with `89.9%` (`3,427` vs. `383`) overall `bash` read bypass. Evaluating CodeStruct-style visible `read_unit`/`edit_unit` tools (`60` additional rollouts, [`final1_rebench_6arm_3seed_comparison.json`](../../benchmarks/results/final1_rebench_6arm_3seed_comparison.json)) under a fair zero-hint contract cuts shell-read bypass to `72.1%` (`A3v`: `310` vs `802`, `156` `edit_unit`) and `72.9%` (`A7v`: `264` vs `710`, `191` `edit_unit`), catches `14` syntax errors pre-write, and gives `A7v_visible_patchwork` `0` empty patches, `861/861` P2P, and `110/147` (`74.8%`) micro F2P—versus `5` timeout empty patches (`edit_unit_calls = 0`) on `A3v`—yet leaves binary resolve flat (`A3v=13/30`, `A7v=14/30`, `0` P2P regressions across all `180` rollouts).
3. **Necessity of `M4` (`V=1`)**: Near-miss failures (`6/7` on `fromager`/`pygraphistry`, `9/10` on `wtforms`, `5/8`–`6/8` on `smolvm`) persist even under visible AST tools (`E=2`) and pass all P2P tests cleanly; closing these requires structured traceback-to-CPG (`Graph.node_at`) repair retries (`M4`) rather than static read/edit schemas alone.
