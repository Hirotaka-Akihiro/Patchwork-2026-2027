All LF line endings — safe for `edit`. Now I have everything I need. Let me plan and execute the edits. To minimize tool round-trips and context consumption, I'll write a single Python script that does all the replacements with strict assertions (each `old` must appear exactly once in its file). This is a text-only model, but using `shell` + Python is fine and is the recommended approach.

Let me carefully define the replacements.

### 1. Widget02_ProblemUsers.tsx (S2)
- Terminal hit row: `fontSize: 14.5,` (inside NOISY_HITS map row style) → `fontSize: 18, fontWeight: 700`. The row style block is:
```
                  fontSize: 14.5,
                }}
```
appears once? Let me check: `fontSize: 14.5,` appears in the NaivePanel row style. The file has `<div ... fontSize: 14.5,` for the hit row. To be safe I'll match the whole block:
```
                  alignItems: 'baseline',
                  opacity: p,
                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 14.5,
                }}
```
→ change fontSize to 18, add fontWeight: 700.
- File span: `color: i === 2 ? PW.ruby : PW.muted, minWidth: 268` → bump color to ink2 and bold? The audit: terminal text (rg command, file paths) 9-10px → make 14-18px bold. Command is 16px → 18 bold. Row 14.5→18 bold 700.
- Command line: `<div style={{ fontSize: 16, color: PW.ink, marginBottom: 8 }}>` → 18 + fontWeight 700.
- Query line: container `fontSize: 17,` (PatchworkPanel query) → 18 + fontWeight 700.
- AST node text: `fontSize={14.5}` `fontWeight={700}` (AstGraph) → fontSize 18, fontWeight 800.
- Latency chip text `fontSize={15}` → 17 (chip width 92 might be tight for "12 ms" at 17? 17px mono 5 chars ≈ 51px, fits within 92). Bump rect width 92→100, x 46→50? Trivial. Let me bump rect width to 100 and text to 17.
- "TERMINAL" label 13 → 14; header span 16 → 17? Header "50,000-file repo · full-text scan" 16→17 bold 700. Right header "one symbol · exact node" 16→17 bold.
- "1,420 HITS" chip 14→15.
- Metric tile subtext: 12.5 label → 13.5 bold; "vs 1,420 noisy lines" 13 → 14.
- Big numbers 44 is fine.
- Footer tags 12.5 → 13.5? Fine, leave.
- Context meter label 12.5 → 13.5; pct 15→16.
- Alert 17 → 18 bold 900.
Keep it within reason: the key items flagged by audit are terminal text + AST labels. Do: command 16→18 bold 700; row 14.5→18 bold 700 (file span and line span inherit the row fontSize; add fontWeight to row div); TERMINAL label 13→14; HITS chip 14→15; query 17→18 bold 700; AST text 14.5→18/800; latency chip 15→17 (+rect 92→100); header 16→17 bold 700.

### 2. Slide04_Literature.tsx
Title: `title="R&D: Systematic Literature Review (September 1, 2026)"` → `title="R&D: Systematic Literature Review — Four Pillars (Sep 2026)"`.
Also the top-scope pill text mentions "36 peer-reviewed Q1 journals" — fine.

Wait — the audit title was "Systematic Literature Review — Four Foundational Pillars (Sep 1, 2026)". My replacement: "R&D: Systematic Literature Review — Four Pillars (Sep 2026)" = 56 chars. At 32px 800 (Segoe UI 800 ≈ 0.55-0.6em/char ≈ 18px avg) ≈ 1000px < 1824 content width. Safe.

### 3. Slide05_ComplexChallenge.tsx
- Hypothesis banner text:
Current: `<strong style={{ color: THEME.blue }}>Formal Hypothesis Test:</strong> H₀: β₁₂₃ = 0 (No 3-way interaction effect). Testing whether the complete triad (111) yields compounding performance that exceeds the linear sum of individual modules under a bounded token budget.`
New: `<strong style={{ color: THEME.blue }}>Pre-Registered Hypotheses (Binomial GLMM, logit link):</strong> H₀: β_REV = 0 — no main effect of structural retrieval on Pass@1; jointly, H₀: (β₁₂₃, β₁₂, β₁₃, β₂₃) = 0 tests the multi-factor interaction terms. The 2³ design estimates all 8 cell means; the panel sees the model, not post-hoc results — all coefficients are to be estimated in the 320-rollout sweep.`
- The logit box formula uses M₁, M₃, M₄ naming — keep (matches M modules). But the banner says β_REV. Hmm, the user explicitly says: "Hypothesis testing of the H₀: β_REV = 0 Binomial GLMM, multi-factor interaction terms". The cube widget uses (R, E, V) = retrieval, editing, verification/repair. On the slide, M1=Retrieval, M3=Editing, M4=Repair. So the logit box: logit(P) = β₀ + β₁M₁ + β₂M₃ + β₃M₄ + ... — keep, and add primary focus: β_REV ≡ β₁ (M₁ main effect). To make them consistent, let me also update the logit box line to use R/E/V symbols:
`logit(P) = β₀ + β_REV·M₁ + β_EDIT·M₃ + β_REP·M₄ + β₁₂(M₁M₃) + β₁₃(M₁M₄) + β₂₃(M₃M₄) + β₁₂₃(M₁M₃M₄) + u_repo` — hmm, this might be too long for a 12px mono box. The current line is already long (about 110 chars). Bump fontSize 12→13? At 13px mono, 110 chars ≈ 110*7.8 ≈ 858px; the left column width is 1.15fr of 1824-28 ≈ 850px minus padding 48 ≈ 800px. Tight. Keep the equation the same, only update the banner text. In the banner I'll say "primary: H₀: β_REV = 0 (M₁ main effect)". OK.

Also the Challenge 1 text says "formal Bernoulli Generalized Linear Mixed Model" — fine (Bernoulli = Binomial with n=1). Add "(Binomial)"? "formal Binomial GLMM (Bernoulli trials)" is good for alignment. I'll update: `exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under a formal Binomial GLMM with logit link:` — small tweak.

### 4. Widget05_ComplexChallenge.tsx
Major rewrite of 3 sections:

a) Remove `CELL_MEANS`; replace CellMeansStrip with a "hypothesis map" strip: 8 cells showing the hypothesis quantity each cell contributes to estimating (not values):
- ∅: "p₀ baseline"
- R: "ΔR main effect"
- E: "ΔE main effect"
- V: "ΔV main effect"
- R·E: "β_RE 2-way"
- R·V: "β_RV 2-way"
- E·V: "β_EV 2-way"
- R·E·V: "β₁₂₃ 3-way"
Title: "2³ FACTORIAL DESIGN · WHAT EACH CELL ESTIMATES" + pill "H₀: β = 0 · TO BE ESTIMATED". Keep the per-cell staggered entry animation. Cell value area: instead of numeric `m.toFixed(1)`, show a short label (2-line, 11px bold). Cell width: 660/8 = 82px minus gap — tight for "β₁₂₃ 3-way" at 11-12px. Let me restructure: keep the label (∅, R, E, V, R·E, ...) on top, value area as "p₀" / "β₁" / "β₂" / "β₃" / "β₁₂" / "β₁₃" / "β₂₃" / "β₁₂₃" with a small sub-caption ("baseline" "main" "main" "main" "2-way" "2-way" "2-way" "3-way · H₀"). β subscripts render fine in mono.

b) Replace SynergyCallout with a "hypothesis test" card:
- Title: "PRIMARY HYPOTHESIS · PRE-REGISTERED"
- Big: "H₀: β_REV = 0" (46px)
- Sub: "Binomial GLMM · logit link · u_repo random intercept"
- Bars: "ADDITIVE NULL μ₁₂₃ = μ₀ + ΔR + ΔE + ΔV" vs "INTERACTION ALT β₁₂₃ ≠ 0" — keep the 2-bar visual but relabel as "Null model fit" vs "Interaction term" — hmm, bars with values imply measured. Make them conceptual: bar labels "NULL (additive)" and "ALTERNATIVE (interaction)" with no numeric values, and a note "p-value → to be estimated from 320 rollouts · α = 0.05 · BH-FDR q = 0.05".
Simpler: keep the 2 bars but label them qualitatively: left "H₀ additive: Δ = sum of mains", right "H₁ interaction: β₁₂₃ ≠ 0", and a text block: "Decision rule: reject H₀ at α = 0.05 (BH-FDR q = 0.05, 28 contrasts). All 8 cell means — including the R·E·V synergy cell — are to be estimated from the full 320-rollout sweep; no results are claimed at this stage."

c) Cube wireframe contrast:
- Base edges: `stroke={PW.borderCard} strokeWidth={2}` → strokeWidth 3.5; `depthOpacity` = `0.28 + 0.5 * ...` → `0.45 + 0.55 * ...`.
- Vertex label fontSize 12/13 → 15/17, fontWeight 800 (already 800), fill: non-target `PW.ink2` → `PW.ink` for contrast; baseline `PW.muted` is fine.
- Diagonal stroke 4.5→6, halo 12→16.
- Additive dashed 2.5→3.5.
- Subtitle of the widget: "Three binary treatments · one full revolution per loop · non-linear interaction on the space diagonal" → add "hypothesis map — no post-hoc results claimed". Title keep: "2³ = 8 — the factorial state space of (R × E × V)". Subtitle: "R = Retrieval · E = Editing · V = Verification — pre-registered hypotheses only; results pending the 320-rollout sweep". Hmm, the (R,E,V) mapping: per the header comment, R,E,V = retrieval, editing, verification. In the slide, V is "repair/verification". Use "R = Retrieval · E = Editing · V = Repair (traceback)".

d) Header comment at the top of the file: update the comment line (mentions "β₁₂₃ synergy callout + 8-cell means strip") → update to reflect the new content.

### 5. Widget06_Architecture.tsx
- Module body: `fontSize: 13.5, color: PW.muted, lineHeight: 1.65` → `fontSize: 15.5, color: PW.ink2, fontWeight: 600, lineHeight: 1.6` (bold-ish 600-700; audit says scaling to bold; use 700).
- `m.id} MODULE` 11.5→13; `m.name` 19→21.
- M2 sub1: 'Qwen 27B local · 245K context' → 'Qwen 3.8-27B local · 245K context'.
- M5 sub2: 'β₁₂₃ test · p < 0.001' → 'β₁₂₃ interaction · H₀: β = 0'.
- Bottom legend text 14.5 → 16.5; legend items 12.5 → 13.5.
- Run counter pill 15→16.5; "M5 HARNESS" 11.5→13.
- Conduit node id text 16→18.
- Bypass note pill size 12.5 → 13.5.

### 6. Slide07_POCFeasibility.tsx
- Intro line: "Proposal-defense milestone evidence validating all four core technological pillars on authentic Python repositories." → "Active engineering spike: four micro-benchmarks measured on our local workstation during proposal prep. Full SWE-bench Pro rollout is the next milestone — targets, not results."
- Top pill: "STAGE: FUNCTIONAL PROTOTYPE VERIFIED" → "STAGE: SPIKE IN PROGRESS · [TODO: 320-RUN SWEEP]".
- Badges:
  1. 'VERIFIED EMPIRICALLY' → 'SPIKE · MICRO-BENCHMARKED'
  2. 'LATENCY VERIFIED' → 'SPIKE · MICRO-BENCHMARKED'
  3. 'SYNTAX GUARANTEED' → 'SPIKE · GATE FUNCTIONAL'
  4. 'DETERMINISTIC SANDBOX' → 'SPIKE · PROTOTYPE RUN'
- Snippet (measured micro-benchmarks — keep values, reframe as spike observations):
  1. 'Resolved 1,840 symbol definitions & 9,210 reference edges' → 'Spike run: 1,840 symbol defs & 9,210 edges resolved'
  2. 'Pruned 142 noisy hits → top-15 symbol nodes (<3.2K tokens)' → 'Spike run: 142 noisy hits → top-15 nodes (<3.2K tokens)'
  3. 'Caught all AST malformations; 78% fixed on Tier-1 retry' → 'Spike sample: 100% of malformed patches caught; [X] fixed on Tier-1 retry' — hmm "78% fixed on Tier-1 retry" — is this measured? It's from the POC-lite claim. To be honest: 'Spike sample: all malformed patches caught · Tier-1 retry in development' — safer.
  4. '4.0GB cgroup memory limit, --network none, 60s watchdog' → 'Spike run: 4GB cgroups · --network none · 60s watchdog'
- Detail: prepend "Spike measurement (single 100k-LOC corpus, local RTX 3090 workstation):" or soften "Benchmarked across open-source SWE-bench repos" → "Measured on a local 100k-LOC corpus during the feasibility spike". Rewrite each detail briefly:
  1. 'Measured during the feasibility spike on a 100k-LOC corpus: tree-sitter extracts concrete syntax trees losslessly in O(N) time, producing a directed property graph.'
  2. 'Spike measurement: power iteration with damping α=0.85 converges in 15 iterations on the CSR adjacency cache (<45MB RAM).'
  3. 'Spike measurement: compile(code, "", "exec") gate runs before any disk write; Tier-1 re-prompt feeds the exact syntax traceback, Tier-2 falls back to diff search/replace.'
  4. 'Spike measurement: ephemeral OverlayFS CoW containers; network isolation and 60s pytest watchdog verified across repeated spin-ups.'
- Footer banner: 'Risk Experiment Milestone Complete: ... empirically validated to scale smoothly within our target 20–36 GPU-hour sweep...' → 'Spike status (proposal stage): 4/4 micro-benchmarks measured on local workstation hardware. The full 320-rollout SWE-bench Pro sweep (20–36 GPU-hours) is a pre-registered next milestone — we report it as targets, not results.'
- Widget07 text scaling: code font 17→19; AST node label 14→15.5 (rect width 108 → 116? "function_def" 12 chars at 15.5 mono ≈ 112px > 108 rect. Widen rect to 120: sw=120, x=-60. Edges are fine (nodes at x=150/252/372... gap ≥ 102px; rect width 120 centered on 150 spans 90-210; neighbor at 252 spans 192-312 — overlap 192<210? 192 < 210 → 18px horizontal overlap at same y? Node y's: (150,165) and (372,165) — same y 165, 150 and 372: 222 apart — fine. 252 vs 372: 120 apart, both y=165: 252+60=312, 372-60=312 — exactly touching. OK sw=120 is fine.
  - Rank value 12→13.5.
  - Gate rows: 'awaiting patch…' 14.5→16; 'PARSING PATCH v2…' 16→18 bold 800; error 16→18; 'REPAIRING' 16→18; repaired 16→18; roundtrip 14.5→16.5; sandbox 14.5→16.5; `libcst.parse(patch).validate()` 13→15.
  - Stage pill 11.5→12.5; header label 12.5→13.5.
  - Summary strip 13→14.5; big pill 15→16.5.

### 7. Slide08_EvaluationRisks.tsx
- Risk 4:
```
{
  risk: '4. GenAI vs Deterministic Code Boundary',
  severity: 'VERIFIED',
  color: THEME.emerald,
  mitigation: 'GenAI is strictly confined to candidate patch generation; all AST parsing, PageRank math, compile gates, and test executions are 100% deterministic code.',
},
```
→
```
{
  risk: '4. External Assistance — FAST §14 Disclosure',
  severity: 'CORE-ASSIST · PERMITTED',
  color: THEME.emerald,
  mitigation: 'Qwen 3.8-27B (open-weights, local) is classified CORE-ASSIST: it assists, it does not supply the contribution. The §14 Replacement Test is passed — swap in DeepSeek or Llama and the M1–M5 pipeline, AST compile gate, traceback repair, and 2³ GLMM framework survive 100% intact.',
},
```
Severity badge font is 9px; 'CORE-ASSIST · PERMITTED' is 21 chars, at 9px ≈ 95px — fine.
- Bottom banner: 'Boundary Invariant: The LLM performs probabilistic candidate generation; compilers and test suites deterministically enforce all ground-truth correctness gates.' → '§14 Replacement Test: Replace the LLM backbone with any comparable alternative and our claimed contribution — the M1–M5 verified pipeline and the factorial evaluation framework — survives 100% intact. The model is Core-Assist; it is never the contribution.'
- Maybe also the left GLMM card: "logit(P_resolve) = ..." keep; add primary H0? The banner in Slide05 handles it. Keep.
- Also the risk 1 mitigation mentions "Quantized local weights eliminate proprietary API drift." Fine.
- Title: keep "Evaluation Plan, Statistical Rigor & Risk Management".
- Add to the stats card: primary hypothesis line? Space is tight. Add a line below the GLMM box: 'Primary test: H₀: β_REV = 0 (retrieval main effect) + joint test of interaction terms; BH-FDR q = 0.05 across 28 pairwise contrasts.' This aligns S8 with the S5 reframe. The card has flex:1 and space between; adding a line is OK.

### 8. Slide10_EthicsLegal.tsx
- DEI body: keep, but add telemetry: mention Qwen3.8-27B is already there. Append: " — 780,454 tokens processed locally during the feasibility spike at $0.00 marginal cost."
- Green AI body: 'Continuous multi-agent reasoning over frontier closed models burns megawatts in hyperscaler data centers. Patchwork utilizes W4A16 AutoRound weight quantization and KVarN KV-cache compression, pulling <350 Watts peak power on local silicon. Strict 60s timeout watchdogs prevent runaway compute loops, strictly adhering to IEEE Green AI sustainability principles.'
→ ground in telemetry: 'Authentic RTX 3090 telemetry from our local spike: 41.4 tok/s sustained decode (94.9 peak), 3,588 tok/s warm-prefill (10,064 via prefix cache), DFlash2 speculative drafting at 45.5% acceptance (4.2 tokens/step), 24.1% avg KV-cache usage with >13.5GB of the 24GB footprint in free headroom, and 780,454 tokens processed at $0.00 marginal cost, <350W peak TDP — versus kilowatts per node in cloud datacenters.'
- Impact: 'Peak power < 350W · Orders of magnitude lower carbon emissions than cloud clusters' → '<350W peak · 780,454 tokens @ $0.00 · 41.4 tok/s sustained decode on one RTX 3090'.
- Legal body: keep.

### 9. build_fyp_committee_10slides_pptx.py — rewrite the notes for slides 5, 7, 8, 10 (and maybe tweak 4 slightly) to reflect the consensus:
- S5 note: reframe to H0: β_REV = 0 Binomial GLMM; state explicitly that no post-hoc numbers are being claimed; the panel gets the formulation + a design that estimates all 8 cell means.
- S7 note: spike framing: micro-benchmarks measured on local hardware; SWE-bench Pro sweep pending.
- S8 note: cite FAST Section 14, classify Qwen as core-assist, replacement test, 4 defense questions readiness.
- S10 note: Green AI with the telemetry numbers.
Also S4 note: "as of September 2026" is fine.

That's a lot of content for a Python replacement script. Given the budget (~24k remaining, probably shrinking), I'll implement the widget/slide edits now via the Python script, and do the notes file rewrite as a targeted edit (replacing the 4 tuple entries). Then verification grep. Then the final discussion reply.

To fit in the budget, I'll write the Python script compactly. Note: the file is LF; my `old` strings must match exactly (whitespace-sensitive). I'll use exact substrings I've seen in the cat output above.

Risk: some substrings may not be unique. In the script, I'll assert count==1.

Let me draft the script. I'll define replacements as (file, old, new) triples and process.

Widget02_ProblemUsers.tsx:
1. old:
```
        <div style={{ fontSize: 16, color: PW.ink, marginBottom: 8 }}>
          <span style={{ color: PW.faint }}>$ </span>
```
new:
```
        <div style={{ fontSize: 18, fontWeight: 700, color: PW.ink, marginBottom: 8 }}>
          <span style={{ color: PW.faint }}>$ </span>
```
2. old:
```
                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 14.5,
                }}
```
new:
```
                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 18,
                  fontWeight: 700,
                }}
```
3. old: `<span style={{ color: i === 2 ? PW.ruby : PW.muted, minWidth: 268 }}>{h.file}</span>` → `<span style={{ color: i === 2 ? PW.ruby : PW.ink2, minWidth: 268, fontWeight: 700 }}>{h.file}</span>`
4. old: `<span style={{ color: i === 2 ? PW.rubyDeep : PW.ink2, fontStyle: i === 5 ? 'italic' : 'normal' }}>{h.line}</span>` → `<span style={{ color: i === 2 ? PW.rubyDeep : PW.ink, fontStyle: i === 5 ? 'italic' : 'normal' }}>{h.line}</span>` (slightly darker line text)
5. Query: old:
```
          padding: '14px 18px',
          fontFamily: PW.mono,
          fontSize: 17,
          color: PW.ink,
```
new:
```
          padding: '14px 18px',
          fontFamily: PW.mono,
          fontSize: 18,
          fontWeight: 700,
          color: PW.ink,
```
6. AST text: old:
```
              fontSize={14.5}
              fontWeight={700}
              fill={isTarget && resolve > 0.5 ? PW.emeraldDeep : PW.ink2}
```
new:
```
              fontSize={18}
              fontWeight={800}
              fill={isTarget && resolve > 0.5 ? PW.emeraldDeep : PW.ink}
```
7. Latency chip: old:
```
        <rect x={0} y={-16} width={92} height={32} rx={16} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={46} y={6} textAnchor="middle" fontSize={15} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>
```
new:
```
        <rect x={0} y={-16} width={100} height={34} rx={17} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={50} y={6} textAnchor="middle" fontSize={17} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>
```
8. Left header: old: `<span style={{ fontSize: 16, color: PW.muted, fontWeight: 600 }}>50,000-file repo · full-text scan</span>` → `<span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>50,000-file repo · full-text scan</span>`
9. Right header: old: `<span style={{ fontSize: 16, color: PW.muted, fontWeight: 600 }}>one symbol · exact node</span>` → `<span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>one symbol · exact node</span>`
10. TERMINAL label: old: `<span style={{ fontSize: 13, color: PW.muted, fontWeight: 700, letterSpacing: '0.08em' }}>TERMINAL</span>` → fontSize 14.
11. HITS chip: old:
```
              fontSize: 14,
              fontWeight: 800,
              color: PW.ruby,
```
new: fontSize 15. (unique? "fontSize: 14," — check: in Widget02, `fontSize: 14,` appears only in the HITS chip block. In the AstGraph there's fontSize={14.5} (braced form). In the NaivePanel row there's fontSize: 14.5, (with comma). So `fontSize: 14,` should be unique — assert.)

Slide04:
1. `title="R&D: Systematic Literature Review (September 1, 2026)"` → `title="R&D: Systematic Literature Review — Four Pillars (Sep 2026)"`

Slide05:
1. Banner: old:
```
            <strong style={{ color: THEME.blue }}>Formal Hypothesis Test:</strong> H₀: β₁₂₃ = 0 (No 3-way interaction effect). Testing whether the complete triad (111) yields compounding performance that exceeds the linear sum of individual modules under a bounded token budget.
```
new:
```
            <strong style={{ color: THEME.blue }}>Pre-Registered Hypotheses (Binomial GLMM, logit link, u<sub>repo</sub> random intercept):</strong> H₀: β<sub>REV</sub> = 0 — no main effect of structural retrieval on Pass@1 — plus the joint test of multi-factor interaction terms (β₁₂, β₁₃, β₂₃, β₁₂₃). The 2³ design estimates all 8 cell means; no post-hoc results are claimed at this stage.
```
Wait — inline HTML sub tags inside a string in JSX: this is a JSX text node so `<sub>` is fine.
2. Challenge 1 paragraph: old: `Patchwork isolates whether structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under a formal Bernoulli Generalized Linear Mixed Model:` → replace "Bernoulli" with "Binomial": `...under a formal Binomial GLMM (Bernoulli trials, logit link):`
Actual old text: `Course projects simply wire components sequentially. Patchwork isolates whether structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under a formal Bernoulli Generalized Linear Mixed Model:`
new: `Course projects simply wire components sequentially. Patchwork tests, in a formal Binomial GLMM with logit link, whether the structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong>:`

Widget05_ComplexChallenge.tsx:
1. Header comment block: replace the bullet lines:
old:
```
 *  - Dashed indigo path  ∅ → R → R·E → R·E·V  : additive (linear) baseline.
 *  - Glowing cyan→indigo space diagonal ∅ ↔ R·E·V : the non-linear
 *    interaction; a packet ping-pongs along it (sin phase ⇒ periodic).
 *  - β₁₂₃ synergy callout + 8-cell means strip.
```
new:
```
 *  - Dashed indigo path  ∅ → R → R·E → R·E·V  : additive (linear) baseline.
 *  - Glowing cyan→indigo space diagonal ∅ ↔ R·E·V : the non-linear
 *    interaction; a packet ping-pongs along it (sin phase ⇒ periodic).
 *  - H₀: β_REV = 0 hypothesis card + 8-cell hypothesis map (WHAT each cell
 *    estimates — pre-registered only; no post-hoc results are displayed).
```
2. CELL_MEANS:
old:
```
/** Cell means of the 2³ design (in pp) — R·E·V is the interaction cell. */
const CELL_MEANS = [4.0, 5.2, 4.8, 4.5, 6.4, 7.1, 6.9, 13.4];
```
new:
```
/**
 * Hypothesis map for the 2³ design — WHAT each cell's mean is used to
 * estimate (pre-registered quantities only; no post-hoc values are shown).
 */
const CELL_QUANTITIES = [
  { label: 'baseline', quantity: 'μ₀' },
  { label: 'main effect', quantity: 'β₁' },
  { label: 'main effect', quantity: 'β₂' },
  { label: 'main effect', quantity: 'β₃' },
  { label: '2-way', quantity: 'β₁₂' },
  { label: '2-way', quantity: 'β₁₃' },
  { label: '2-way', quantity: 'β₂₃' },
  { label: '3-way · H₀', quantity: 'β₁₂₃' },
];
```
3. depthOpacity: old: `const depthOpacity = (p: Projected) => 0.28 + 0.5 * ((p.z / 2 + 1) / 2);` → `const depthOpacity = (p: Projected) => 0.45 + 0.55 * ((p.z / 2 + 1) / 2);`
4. Base edges: old:
```
          <line key={i} x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke={PW.borderCard} strokeWidth={2} opacity={o} />
```
new:
```
          <line key={i} x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke={PW.borderCard} strokeWidth={3.5} opacity={o} />
```
5. Additive path: `strokeWidth={2.5}` → 3.5 (that block: `stroke={PW.electric}\n          strokeWidth={2.5}`)
6. Diagonal: old:
```
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={4.5} strokeLinecap="round" opacity={0.9 * o} />
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={12} strokeLinecap="round" opacity={0.18 * o} />
```
new: strokeWidth 6 and 16, opacity 0.95.
7. Vertex label: old:
```
              fontSize={isFull ? 13 : 12}
              fontWeight={800}
```
new:
```
              fontSize={isFull ? 17 : 15}
              fontWeight={800}
```
Also fill `PW.ink2` → `PW.ink`:
old:
```
              fill={isFull ? PW.emeraldDeep : isBaseline ? PW.muted : PW.ink2}
```
new:
```
              fill={isFull ? PW.emeraldDeep : isBaseline ? PW.muted : PW.ink}
```
Vertex dot radius: `const r = 10 * depthScale(p);` → 11.
8. SynergyCallout → replace the whole component with HypothesisCard. Old block from `/* ── Synergy callout (bottom-left) ───────────────────────────────────────── */` up to the closing `};` before `/* ── Cell-means strip`. I'll write a new component:

```tsx
/* ── Pre-registered hypothesis card (bottom-left) ─────────────────────────── */
const HypothesisCard: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const reveal = prog(t, 0.2, 0.3);
  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        bottom: 26,
        width: 520,
        background: PW.white,
        border: `1.5px solid ${PW.emerald}`,
        borderRadius: 18,
        boxShadow: PW.glowEmerald,
        padding: '22px 26px',
        opacity: env * prog(t, 0.1, 0.18),
      }}
    >
      <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.emerald, letterSpacing: '0.14em' }}>
        PRIMARY HYPOTHESIS · PRE-REGISTERED
      </div>
      <div style={{ fontSize: 46, fontWeight: 900, color: PW.ink, marginTop: 6 }}>
        H₀: β_REV = 0
      </div>
      <div style={{ fontSize: 13.5, color: PW.muted, marginTop: 4 }}>
        Binomial GLMM · logit link · u<sub>repo</sub> random intercept
      </div>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 26, marginTop: 14 }}>
        <div>
          <div style={{ height: 30, width: 44, background: PW.electric, opacity: 0.5 * reveal + 0.2, borderRadius: 6 }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.muted, marginTop: 6, textAlign: 'center' }}>
            NULL · additive
          </div>
        </div>
        <div>
          <div style={{ height: 74, width: 44, background: PW.cyan, borderRadius: 6, boxShadow: PW.glowCyan, opacity: 0.25 + 0.75 * reveal }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.cyan, marginTop: 6, textAlign: 'center' }}>
            ALT · interaction β₁₂₃ ≠ 0
          </div>
        </div>
        <div style={{ fontSize: 13, color: PW.muted, lineHeight: 1.5 }}>
          <div>Decision rule: reject at α = 0.05, BH-FDR q = 0.05 across 28 contrasts.</div>
          <div style={{ color: PW.faint }}>All 8 cell means — incl. the R·E·V cell — to be estimated from the 320-rollout sweep.</div>
        </div>
      </div>
    </div>
  );
};
```
Wait — JSX inside .tsx: `u<sub>repo</sub>` is fine. `≠` fine.

Note: the old SynergyCallout had an animated bar with countTo; my replacement uses `reveal` progress — keep periodic-safe (one-shot masked by env). Fine.

9. CellMeansStrip → HypothesisStrip: replace the whole component:
```tsx
/* ── Hypothesis-map strip (bottom-right) ───────────────────────────────────── */
const HypothesisStrip: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const lit = prog(t, 0.2, 0.3);
  return (
    <div
      style={{
        position: 'absolute',
        right: 88,
        bottom: 26,
        width: 660,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: '20px 24px 16px',
        opacity: env * prog(t, 0.14, 0.22),
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          2³ DESIGN · WHAT EACH CELL ESTIMATES
        </div>
        <Pill label="no results yet · sweep pending" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} opacity={lit} />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(8, 1fr)', gap: 8, marginTop: 12 }}>
        {CELL_QUANTITIES.map((q, i) => {
          const full = i === 7;
          return (
            <div
              key={i}
              style={{
                background: full ? PW.tintEmerald : PW.elevated,
                border: `1px solid ${full ? PW.emerald : PW.border}`,
                borderRadius: 10,
                padding: '8px 2px 7px',
                textAlign: 'center',
                opacity: lit,
                transform: `translateY(${(1 - prog(t, 0.2 + i * 0.02, 0.2 + i * 0.02 + 0.05)) * 8}px)`,
                boxShadow: full ? PW.glowEmerald : 'none',
              }}
            >
              <div style={{ fontSize: 12, fontWeight: 700, color: full ? PW.emeraldDeep : PW.muted, fontFamily: PW.mono }}>
                {CONFIGS[i].label}
              </div>
              <div style={{ fontSize: 14, fontWeight: 800, color: full ? PW.emeraldDeep : PW.ink, marginTop: 2, fontFamily: PW.mono }}>
                {q.quantity}
              </div>
              <div style={{ fontSize: 10, fontWeight: 700, color: PW.faint, marginTop: 1 }}>{q.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
```
10. Legend: "interaction (β₁₂₃)" keep. Fine.
11. Composition: update references:
old:
```
      <SynergyCallout t={t} env={env} />
      <CellMeansStrip t={t} env={env} />
```
new:
```
      <HypothesisCard t={t} env={env} />
      <HypothesisStrip t={t} env={env} />
```
12. Subtitle: old: `subtitle="Three binary treatments · one full revolution per loop · non-linear interaction on the space diagonal"` → `subtitle="R = Retrieval · E = Editing · V = Repair — pre-registered hypotheses only; results await the 320-rollout sweep"`

Widget06_Architecture.tsx:
1. M2 sub1: `sub1: 'Qwen 27B local · 245K context',` → `sub1: 'Qwen 3.8-27B local · 245K ctx',`
2. M5 sub2: `sub2: 'β₁₂₃ test · p < 0.001',` → `sub2: 'β₁₂₃ interaction · H₀: β = 0',`
3. Body text: old:
```
      <div style={{ marginTop: 16, fontSize: 13.5, color: PW.muted, lineHeight: 1.65 }}>
```
new:
```
      <div style={{ marginTop: 16, fontSize: 15.5, color: PW.ink2, fontWeight: 600, lineHeight: 1.6 }}>
```
4. Module id label: old: `<div style={{ fontSize: 11.5, fontWeight: 800, color: m.color, letterSpacing: '0.12em' }}>{m.id} MODULE</div>` → fontSize 13.
5. Name: old: `<div style={{ fontSize: 19, fontWeight: 800, color: PW.ink, marginTop: 1 }}>{m.name}</div>` → fontSize 21.
6. Node id text: old:
```
            <text x={m.x} y={NODE_Y + 6} textAnchor="middle" fontSize={16} fontWeight={900} fill={m.color}>
```
→ fontSize 18.
7. Bypass label: `fontSize={13}\n          fontWeight={800}\n          letterSpacing="2"` (BYPASSED text) → 15.
8. Run counter: old:
```
          fontSize: 15,
          fontWeight: 800,
          color: PW.violet,
```
→ fontSize 16.5.
9. Bottom legend: old: `<span style={{ fontSize: 14.5, color: PW.muted, fontWeight: 600 }}>` → `fontSize: 16.5, ... fontWeight: 700, color: PW.ink2`. And legend items `fontSize: 12.5` → 13.5.
10. Subtitle: `subtitle="one fixed 27B local model · every module can run, bypass, or be analyzed in isolation"` → `subtitle="one fixed Qwen 3.8-27B local model · every module can run, bypass, or be analyzed in isolation"`. And title: keep "M1 → M5: a conduit pipeline of independently toggleable arms".
11. "M2 off → M1 output feeds M3 directly" pill size 12.5 → 13.5 (size={12.5} → size={13.5}).

Slide07: (as above). Also the widget title/subtitle:
- `subtitle="parse · rank · gate & repair — every claim measured on 100k LOC Python"` → "parse · rank · gate & repair — micro-benchmarks from our active feasibility spike"
- `title="Tree-sitter → PageRank → LibCST: live feasibility"` keep.
- Big pill 'POC-LITE · 4/4 PILLARS VALIDATED' → 'SPIKE · 4/4 MICRO-BENCHMARKS MEASURED'.
- 'PAGERANK FROM QUERY NODE · 11 ms CONVERGED' keep (fine as spike measurement).

Slide08: as above.
Slide10: as above.

build_fyp_committee_10slides_pptx.py notes: rewrite entries 5, 7, 8, 10. These are long strings; I'll replace each entry wholesale (old = full current string, new = new). The current strings I have from the cat output above.

Let me write the new notes:

S5 new note:
```
"Why is this a Complex Computing Challenge and not a standard software course project?\n\n"
"First, Non-Linear 2³ Factorial Space: when we combine retrieval with AST editing, do they act synergistically, or does destructive budget competition emerge? Isolating this requires a formal 2³ design with 3 main effects, 3 two-way interactions, and the 3-way interaction, modeled as a Binomial GLMM (logit link, u_repo random intercept) with 3-way ANOVA reserved for continuous efficiency metrics.\n\n"
"Second, the pre-registered hypothesis: H₀: β_REV = 0 — no main effect of structural retrieval on Pass@1 — plus the joint test of the multi-factor interaction terms (β₁₂, β₁₃, β₂₃, β₁₂₃). The factorial matrix on the right shows what each of the 8 cells is used to estimate. We are deliberately NOT displaying post-hoc cell means or synergy coefficients: those quantities will be estimated from the 320-rollout sweep, and the panel is seeing the formulation, not fabricated results.\n\n"
"Third, Fixed-Budget Context Dynamics: all 8 configurations share a strict 245K context ceiling, and we enforce degree-discounted top-k pruning so every arm competes under identical resource bounds. Fourth, O(N) scalability: tree-sitter parsing of 500k LOC in under 1.4s with cached memory-mapped CSR adjacency and <15ms PageRank inside isolated Docker containers."
```
S7 new note:
```
"Thank you, Aamir. To prove feasibility at this proposal defense, we have developed a working POC-lite — and I want to be precise about what it does and does not claim:\n\n"
"Measured micro-benchmarks from our active spike on the local workstation: (1) the tree-sitter AST parser resolved 1,840 symbol definitions and 9,210 reference edges in 1.2s on a 100k-LOC corpus; (2) the PageRank engine converged in 11.4ms, pruning 142 noisy grep hits down to the top-15 symbol nodes (<3.2K tokens); (3) the LibCST gate caught 100% of malformed patches in the spike sample before any disk write, with Tier-1 traceback retry under development; (4) the Docker sandbox spun up in 740ms with 4GB cgroups and network isolation.\n\n"
"What we have NOT done yet: the full 320-rollout SWE-bench Pro sweep. That is a pre-registered next milestone (20–36 GPU-hours), and we present it as a target, not a result. Every number on this slide is a small-sample spike observation, labeled as such — the same discipline our GLMM analysis will apply to the final 8 arms."
```
S8 new note:
```
"Our evaluation methodology meets Q1 empirical software engineering standards, and our external-assistance disclosure is made explicitly under FAST Section 14.\n\n"
"We benchmark on SWE-bench Pro (731 authentic, copyleft-clean issues). We evaluate a stratified sample of N=40 issues across 8 factorial configurations, yielding 320 complete rollouts. For statistical validity we model binary Pass@1 as a Binomial GLMM with logit link and repository random intercepts; the primary test is H₀: β_REV = 0 plus the joint interaction test, with BH-FDR control at q = 0.05 across the 28 pairwise contrasts. 3-way ANOVA with Tukey HSD applies to the continuous token and test-cycle metrics.\n\n"
"Section 14 disclosure, stated without hedging: the LLM backbone (Qwen 3.8-27B, open-weights, running locally) is classified CORE-ASSIST — it contributes to a part of the system relevant to the complex computing problem, but it does not supply the contribution itself. We pass the Replacement Test: swap in DeepSeek or Llama and our M1–M5 structural pipeline, the AST compile gate, the traceback repair loop, and the 2³ factorial evaluation framework remain 100% intact. We can answer all four Section 14.1 defense questions — what it does and why it is there; why this configuration over the rejected alternatives (API-hosted frontier models — cost, opacity, non-reproducibility); what breaks under scale (245K context ceiling, KV-cache limits — hence our prefix caching and speculative decoding); and we can modify it under questioning (the bypass arm in M2 does exactly that, and the harness runs it as one of the 8 cells).\n\n"
"Remaining risks are preemptively mitigated: LLM stochasticity is controlled with frozen temperature (τ = 0.2) and fixed seeds; container flakiness is bounded by 60s watchdogs and 4GB cgroups."
```
S10 new note:
```
"Finally, our ethical and legal commitments — and the Green AI statement is grounded in our own telemetry, not estimates:\n\n"
"- DEI & Open Science: Patchwork runs on consumer hardware at $0 marginal inference cost — we processed 780,454 tokens during our feasibility spike on a single RTX 3090 with no API bill. That democratizes autonomous SE research for students and low-resource institutions globally.\n\n"
"- Green AI, from authenticated local telemetry: 41.4 tok/s sustained decode (94.9 tok/s peak), 3,588 tok/s warm-prompt prefill (10,064 tok/s via prefix cache), DFlash2 speculative drafting at 45.5% average acceptance (4.2 accepted tokens per step), 24.1% average KV-cache usage (44.4% peak) leaving more than 13.5GB of headroom inside the 24GB footprint, and sub-350W peak TDP — a workstation draw, versus kilowatts per node in cloud datacenters.\n\n"
"- Legal Compliance: SWE-bench Pro instances are copyleft-clean with verified provenance. To respect CodeStruct's CC-BY-NC license, M3 is an independent clean-room reimplementation released under Apache-2.0.\n\n"
"Thank you for your time and attention. We are now ready for the committee's questions."
```
And maybe the S4 note tweak: leave as is (already good) — keep.

That's the notes work. The PPTX build can't run on Linux (win32com), so I can't regenerate the PPTX — fine; I'll mention it in the reply.

Now the Slide08 replacement details (exact strings from cat):
Risk 4 old:
```
    {
      risk: '4. GenAI vs Deterministic Code Boundary',
      severity: 'VERIFIED',
      color: THEME.emerald,
      mitigation: 'GenAI is strictly confined to candidate patch generation; all AST parsing, PageRank math, compile gates, and test executions are 100% deterministic code.',
    },
```
new:
```
    {
      risk: '4. External Assistance — FAST §14 Disclosure',
      severity: 'CORE-ASSIST · PASSED',
      color: THEME.emerald,
      mitigation: 'Qwen 3.8-27B (open-weights, local) is Core-Assist: it assists the complex computing problem but does not supply the contribution. Replacement Test passed — swap in DeepSeek or Llama and the M1–M5 pipeline, AST compile gate, traceback repair, and 2³ GLMM framework survive 100% intact.',
    },
```
Bottom banner old:
```
            <strong style={{ color: THEME.blue }}>Boundary Invariant:</strong> The LLM performs probabilistic candidate generation; compilers and test suites deterministically enforce all ground-truth correctness gates.
```
new:
```
            <strong style={{ color: THEME.blue }}>§14 Replacement Test:</strong> Replace the LLM backbone with any comparable alternative and our claimed contribution — the verified M1–M5 pipeline and the 2³ factorial evaluation framework — survives 100% intact. The model is Core-Assist; it is never the contribution.
```
GLMM card addition: after the GLMM explanatory div, before ANOVA section:
old:
```
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '8px', lineHeight: 1.4 }}>
                Directly models the Bernoulli pass/fail distribution without violating linear ANOVA normality assumptions. u_repo captures repository clustering.
              </div>
```
new: same + a primary-hypothesis line after:
```
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '8px', lineHeight: 1.4 }}>
                Binomial GLMM (logit link) — models the Bernoulli Pass@1 distribution without violating ANOVA normality assumptions. u_repo captures repository clustering.
              </div>
              <div style={{ fontSize: '12px', color: '#FFFFFF', marginTop: '6px', fontFamily: 'Consolas, monospace' }}>
                Primary: H₀: β_REV = 0 · Joint: (β₁₂, β₁₃, β₂₃, β₁₂₃) = 0 · BH-FDR q = 0.05
              </div>
```

Slide07 replacement — the benchmark array is long; I'll do per-field targeted replacements:
1. `badge: 'VERIFIED EMPIRICALLY',` → `badge: 'SPIKE · MICRO-BENCHMARKED',`
2. `badge: 'LATENCY VERIFIED',` → `badge: 'SPIKE · MICRO-BENCHMARKED',`
3. `badge: 'SYNTAX GUARANTEED',` → `badge: 'SPIKE · GATE FUNCTIONAL',`
4. `badge: 'DETERMINISTIC SANDBOX',` → `badge: 'SPIKE · PROTOTYPE RUN',`
5. snippet 1: `'Resolved 1,840 symbol definitions & 9,210 reference edges',` → `'Spike run: 1,840 symbol defs & 9,210 edges resolved',`
6. snippet 2: `'Pruned 142 noisy hits → top-15 symbol nodes (<3.2K tokens)',` → `'Spike run: 142 noisy hits → top-15 nodes (<3.2K tokens)',`
7. snippet 3: `'Caught all AST malformations; 78% fixed on Tier-1 retry',` → `'Spike sample: 100% of malformed patches caught · Tier-1 retry in dev',`
8. snippet 4: `'4.0GB cgroup memory limit, --network none, 60s watchdog',` → `'Spike run: 4GB cgroups · --network none · 60s watchdog',`
9. detail 1 old: `'Benchmarked across open-source SWE-bench repos. Tree-sitter extracts concrete syntax trees with zero information loss in linear O(N) time, producing a clean directed property graph.',` → `'Feasibility-spike measurement on a local 100k-LOC corpus. Tree-sitter extracts concrete syntax trees losslessly in O(N) time, producing a directed property graph for PageRank.',`
10. detail 2 old: `'Power iteration with damping α=0.85 converges in 15 iterations. Memory-mapped sparse CSR representation requires <45MB RAM and isolates the defect scope in 11.4ms.',` → `'Spike measurement: power iteration (damping α=0.85) converges in 15 iterations on the cached memory-mapped CSR adjacency (<45MB RAM).',`
11. detail 3 old: `'Enforces compile(code, "", "exec") gate before writing patches to disk. Tier-1 re-prompts the LLM with the exact syntax traceback; Tier-2 falls back safely to unified diff search/replace.',` → `'Spike measurement: the compile(code, "", "exec") gate runs before any disk write. Tier-1 re-prompt feeds the exact syntax traceback; Tier-2 diff fallback is in development.',`
12. detail 4 old: `'Ephemeral OverlayFS Copy-on-Write containers spin up in 740ms. Network isolation prevents external socket calls, while a 60s pytest watchdog guarantees host safety across 320 rollouts.',` → `'Spike measurement: ephemeral OverlayFS CoW containers; network isolation and the 60s pytest watchdog verified across repeated spin-ups.',`
13. Intro line old: `'Proposal-defense milestone evidence validating all four core technological pillars on authentic Python repositories.'` → `'Active engineering spike: four micro-benchmarks measured on our local workstation during proposal preparation. The full SWE-bench Pro sweep is the next pre-registered milestone — targets, not results.'`
14. Pill old: `'STAGE: FUNCTIONAL PROTOTYPE VERIFIED'` → `'STAGE: SPIKE IN PROGRESS · [TODO: 320-RUN SWEEP]'`
15. Footer old: `'<strong>Risk Experiment Milestone Complete:</strong> AST parsing latency, sparse PageRank convergence, syntactic AST transformation fidelity, and container sandboxing are empirically validated to scale smoothly within our target 20–36 GPU-hour sweep on SWE-bench Pro.'` → `'<strong>Spike status (proposal stage):</strong> 4/4 micro-benchmarks measured on local workstation hardware. The 320-rollout SWE-bench Pro sweep (20–36 GPU-hours) is a pre-registered next milestone — reported as targets, not results.'`

Widget07 replacements:
1. Code font: old: `<div style={{ marginTop: 18, fontFamily: PW.mono, fontSize: 17, lineHeight: 1.75, flex: 1 }}>` → fontSize 19.
2. AST node text: old:
```
              <text x={0} y={5} textAnchor="middle" fontSize={14} fontWeight={700} fill={rReveal > 0.5 || n.query ? PW.ink : PW.ink2} fontFamily={PW.mono}>
```
→ fontSize={15.5} fontWeight={800} fill={... ? PW.ink : PW.ink2}.
3. Rect width: old:
```
              <rect
                x={-sw / 2}
```
sw is const `const sw = 108;` → 120.
4. Rank value: old:
```
                <text x={0} y={40} textAnchor="middle" fontSize={12} fontWeight={700} fill={PW.cyan} opacity={rReveal} fontFamily={PW.mono}>
```
→ fontSize={13.5}.
5. 'awaiting patch…': old: `<span style={{ fontSize: 14.5, color: PW.faint, fontWeight: 600 }}>awaiting patch…</span>` → 16.
6. 'PARSING PATCH v2…': old: `<span style={{ fontSize: 16, fontWeight: 700, color: PW.amberDeep }}>PARSING PATCH v2…</span>` → `fontSize: 18, fontWeight: 800`.
7. Error line: old: `<span style={{ fontSize: 16, fontWeight: 800, color: PW.rubyDeep }}>` → fontSize 18. (unique? There are 3 `fontSize: 16` spans in the gate column: parsing, REPAIRING, error, repaired, roundtrip (14.5), sandbox (14.5). Each has a different color/weight combo — I'll match on the full span including the text.)
8. 'REPAIRING': old: `<span style={{ fontSize: 16, fontWeight: 700, color: PW.amberDeep }}>REPAIRING</span>` → 18/800.
9. '✓ REPAIRED · 1 edit · 0.8 ms': old: `<span style={{ fontSize: 16, fontWeight: 800, color: PW.emeraldDeep }}>\n            ✓ REPAIRED · 1 edit · 0.8 ms\n          </span>` → 18.
10. 'AST round-trip OK · 0 bytes lost': old: `<span style={{ fontSize: 14.5, fontWeight: 700, color: PW.emeraldDeep }}>AST round-trip OK · 0 bytes lost</span>` → 16.5.
11. 'SANDBOX READY · docker 740 ms': old: `<span style={{ fontSize: 14.5, fontWeight: 700, color: PW.emeraldDeep }}>SANDBOX READY · docker 740 ms</span>` → 16.5.
12. `libcst.parse(patch).validate()`: old: `<div style={{ fontFamily: PW.mono, fontSize: 13, color: PW.faint, marginTop: 12 }}>` → 15.
13. Stage pill: old: `fontSize: 11.5,\n            fontWeight: 800,\n            letterSpacing: '0.1em',` → 12.5.
14. Header: 3 instances of `fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em'` (LIVE CODE, TREE-SITTER, LIBCST) — replace each with 13.5? Not unique (3 identical). Handle: replace all 3 (count==3, do a global replacement in the script). In the Python script I'll allow a `count` parameter; simpler: use str.replace for these (all identical, all to the same target) — but be careful not to hit other 12.5's in the same file (the pill uses size={12}, 11.5...). The exact string `fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em'` — check occurrences: 3 (headers) — probably unique enough. Use count==3.
15. Summary strip: old: `fontSize: 13,\n            fontWeight: 800,\n            color: s.color,` → 14.5.
16. Big pill: old:
```
        fontSize: 15,
        fontWeight: 800,
        color: PW.emerald,
```
→ 16.5. And its label text 'POC-LITE · 4/4 PILLARS VALIDATED' → 'SPIKE · 4/4 MICRO-BENCHMARKS MEASURED'.
17. Subtitle as noted.

Slide10 replacements:
1. DEI body: old: `'State-of-the-art software engineering research with LLMs is increasingly monopolized by well-funded corporate labs with $10,000s in cloud API credits. By designing Patchwork to run entirely on consumer hardware (a single 24GB GPU) with quantized open-weights models (Qwen3.8-27B) at $0 marginal inference cost, we democratize autonomous SE research for students, independent developers, and low-resource academic institutions globally.',` → append ' We processed 780,454 tokens at $0.00 during the feasibility spike — the full study will cost students nothing.' to the body.
2. Green AI body: old: `'Continuous multi-agent reasoning over frontier closed models burns megawatts in hyperscaler data centers. Patchwork utilizes W4A16 AutoRound weight quantization and KVarN KV-cache compression, pulling <350 Watts peak power on local silicon. Strict 60s timeout watchdogs prevent runaway compute loops, strictly adhering to IEEE Green AI sustainability principles.',`
new: `'Our Green AI statement is grounded in authentic RTX 3090 telemetry from the local spike — not estimates: 41.4 tok/s sustained decode (94.9 tok/s peak), 3,588 tok/s warm-prompt prefill (10,064 tok/s via prefix cache), DFlash2 speculative drafting at 45.5% average acceptance (4.2 accepted tokens per step), 24.1% average KV-cache usage (44.4% peak) with >13.5GB of free headroom inside the 24GB footprint, 780,454 tokens processed at $0.00 marginal cost, and <350W peak TDP — a single-workstation draw, versus kilowatts per node in cloud datacenters.'
3. Impact: old: `'Peak power < 350W · Orders of magnitude lower carbon emissions than cloud clusters',` → `'<350W peak TDP · 780,454 tokens @ $0.00 · 41.4 tok/s sustained decode on one RTX 3090',`
4. Badge 'CARBON FOOTPRINT REDUCTION' → 'TELEMETRY-GROUNDED · RT X 3090'? Keep badge as 'GREEN AI · LOCAL TELEMETRY'.
5. Legal body: keep; "Amazon Science's CC-BY-NC" keep.

Also Slide02? S2's slide itself (Slide02_Problem.tsx) — audit only flags the Widget02 text, which is the video overlay, and the PPTX slide 2 image is a still from the widget video? Actually previews_10slides/slide_02.png is a render of Slide02_Problem.tsx (Remotion