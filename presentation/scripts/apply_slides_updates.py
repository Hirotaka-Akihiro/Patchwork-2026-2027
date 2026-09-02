"""
apply_slides_updates.py
Synchronizes presentation/remotion/src/slides/ with the updated academic framing:
- Slide 4: Title tightened to avoid orphan wrap
- Slide 5: Binomial GLMM hypothesis framing (no post-hoc results)
- Slide 7: Honest feasibility spike framing (removes unmeasured 78%, adds [TODO: 320-run sweep])
- Slide 8: FAST §14 Core-Assist & Replacement Test
- Slide 10: Grounded in authentic RTX 3090 telemetry
"""

import os

BASE_DIR = os.path.abspath("presentation/remotion/src/slides")

# 1. Slide04_Literature.tsx
s4_path = os.path.join(BASE_DIR, "Slide04_Literature.tsx")
with open(s4_path, "r", encoding="utf-8") as f:
    s4 = f.read()
s4 = s4.replace(
    'title="R&D: Systematic Literature Review (September 1, 2026)"',
    'title="R&D: Systematic Literature Review — Four Foundational Pillars"'
)
with open(s4_path, "w", encoding="utf-8") as f:
    f.write(s4)
print("Updated Slide04_Literature.tsx")


# 2. Slide05_ComplexChallenge.tsx
s5_path = os.path.join(BASE_DIR, "Slide05_ComplexChallenge.tsx")
with open(s5_path, "r", encoding="utf-8") as f:
    s5 = f.read()

s5 = s5.replace(
    'Course projects simply wire components sequentially. Patchwork isolates whether structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under a formal Bernoulli Generalized Linear Mixed Model:',
    'Course projects simply wire components sequentially. Patchwork tests, in a formal Binomial GLMM with logit link, whether the structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under pre-registered hypotheses:'
)
s5 = s5.replace(
    '''            <strong style={{ color: THEME.blue }}>Formal Hypothesis Test:</strong> H₀: β₁₂₃ = 0 (No 3-way interaction effect). Testing whether the complete triad (111) yields compounding performance that exceeds the linear sum of individual modules under a bounded token budget.''',
    '''            <strong style={{ color: THEME.blue }}>Pre-Registered Hypotheses (Binomial GLMM, logit link, u<sub>repo</sub> random intercept):</strong> H₀: β<sub>REV</sub> = 0 — no main effect of structural retrieval on Pass@1 — plus joint tests of multi-factor interaction terms (β₁₂, β₁₃, β₂₃, β₁₂₃). The 2³ design estimates all 8 cell means; no post-hoc results are claimed at proposal stage.'''
)
with open(s5_path, "w", encoding="utf-8") as f:
    f.write(s5)
print("Updated Slide05_ComplexChallenge.tsx")


# 3. Slide07_POCFeasibility.tsx
s7_path = os.path.join(BASE_DIR, "Slide07_POCFeasibility.tsx")
with open(s7_path, "r", encoding="utf-8") as f:
    s7 = f.read()

s7 = s7.replace("badge: 'VERIFIED EMPIRICALLY',", "badge: 'SPIKE · MICRO-BENCHMARKED',")
s7 = s7.replace("badge: 'LATENCY VERIFIED',", "badge: 'SPIKE · MICRO-BENCHMARKED',")
s7 = s7.replace("badge: 'SYNTAX GUARANTEED',", "badge: 'SPIKE · GATE FUNCTIONAL',")
s7 = s7.replace("badge: 'DETERMINISTIC SANDBOX',", "badge: 'SPIKE · PROTOTYPE RUN',")

s7 = s7.replace(
    "snippet: 'Resolved 1,840 symbol definitions & 9,210 reference edges',",
    "snippet: 'Spike run: 1,840 symbol defs & 9,210 reference edges resolved',"
)
s7 = s7.replace(
    "snippet: 'Pruned 142 noisy hits → top-15 symbol nodes (<3.2K tokens)',",
    "snippet: 'Spike run: 142 noisy hits → top-15 symbol nodes (<3.2K tokens)',"
)
s7 = s7.replace(
    "snippet: 'Caught all AST malformations; 78% fixed on Tier-1 retry',",
    "snippet: 'Spike sample: all malformed patches caught · Tier-1 retry in dev',"
)
s7 = s7.replace(
    "snippet: '4.0GB cgroup memory limit, --network none, 60s watchdog',",
    "snippet: 'Spike run: 4GB cgroups · --network none · 60s watchdog',"
)

s7 = s7.replace(
    "Proposal-defense milestone evidence validating all four core technological pillars on authentic Python repositories.",
    "Active engineering spike: four micro-benchmarks measured on our local workstation. The full SWE-bench Pro sweep is a pre-registered milestone — targets, not results."
)
s7 = s7.replace(
    "STAGE: FUNCTIONAL PROTOTYPE VERIFIED",
    "STAGE: SPIKE IN PROGRESS · [TODO: 320-RUN SWEEP]"
)
s7 = s7.replace(
    '''            <strong>Risk Experiment Milestone Complete:</strong> AST parsing latency, sparse PageRank convergence, syntactic AST transformation fidelity, and container sandboxing are empirically validated to scale smoothly within our target 20–36 GPU-hour sweep on SWE-bench Pro.''',
    '''            <strong>Spike Status (Proposal Stage):</strong> 4/4 micro-benchmarks measured on local workstation hardware. The full 320-rollout SWE-bench Pro sweep (20–36 GPU-hours) is a pre-registered next milestone — reported as engineering targets, not completed results.'''
)

with open(s7_path, "w", encoding="utf-8") as f:
    f.write(s7)
print("Updated Slide07_POCFeasibility.tsx")


# 4. Slide08_EvaluationRisks.tsx
s8_path = os.path.join(BASE_DIR, "Slide08_EvaluationRisks.tsx")
with open(s8_path, "r", encoding="utf-8") as f:
    s8 = f.read()

s8 = s8.replace(
    '''    {
      risk: '4. GenAI vs Deterministic Code Boundary',
      severity: 'VERIFIED',
      color: THEME.emerald,
      mitigation: 'GenAI is strictly confined to candidate patch generation; all AST parsing, PageRank math, compile gates, and test executions are 100% deterministic code.',
    },''',
    '''    {
      risk: '4. External Assistance — FAST §14 Disclosure',
      severity: 'CORE-ASSIST · PASSED',
      color: THEME.emerald,
      mitigation: 'Qwen 3.8-27B (open-weights, local) is Core-Assist: it assists the complex computing problem but does not supply the contribution. Replacement Test passed — swap in DeepSeek or Llama and the M1–M5 pipeline, AST compile gate, traceback repair, and 2³ GLMM framework survive 100% intact.',
    },'''
)
s8 = s8.replace(
    '''            <strong style={{ color: THEME.blue }}>Boundary Invariant:</strong> The LLM performs probabilistic candidate generation; compilers and test suites deterministically enforce all ground-truth correctness gates.''',
    '''            <strong style={{ color: THEME.blue }}>FAST §14 Replacement Test:</strong> Replace the LLM backbone with any comparable alternative and our claimed contribution — the verified M1–M5 pipeline and 2³ factorial evaluation framework — survives 100% intact. The model is Core-Assist; it is never the contribution.'''
)
s8 = s8.replace(
    '''              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '8px', lineHeight: 1.4 }}>
                Directly models the Bernoulli pass/fail distribution without violating linear ANOVA normality assumptions. u_repo captures repository clustering.
              </div>''',
    '''              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '8px', lineHeight: 1.4 }}>
                Binomial GLMM (logit link) — models the Bernoulli Pass@1 distribution without violating ANOVA normality assumptions. u_repo captures repository clustering.
              </div>
              <div style={{ fontSize: '12px', color: '#FFFFFF', marginTop: '6px', fontFamily: 'Consolas, monospace' }}>
                Primary: H₀: β_REV = 0 · Joint: (β₁₂, β₁₃, β₂₃, β₁₂₃) = 0 · BH-FDR q = 0.05
              </div>'''
)

with open(s8_path, "w", encoding="utf-8") as f:
    f.write(s8)
print("Updated Slide08_EvaluationRisks.tsx")


# 5. Slide10_EthicsLegal.tsx
s10_path = os.path.join(BASE_DIR, "Slide10_EthicsLegal.tsx")
with open(s10_path, "r", encoding="utf-8") as f:
    s10 = f.read()

s10 = s10.replace(
    "we democratize autonomous SE research for students, independent developers, and low-resource academic institutions globally.",
    "we democratize autonomous SE research for students, independent developers, and low-resource academic institutions globally. 780,454 tokens processed locally at $0.00 marginal cost during our feasibility spike."
)
s10 = s10.replace(
    "Continuous multi-agent reasoning over frontier closed models burns megawatts in hyperscaler data centers. Patchwork utilizes W4A16 AutoRound weight quantization and KVarN KV-cache compression, pulling <350 Watts peak power on local silicon. Strict 60s timeout watchdogs prevent runaway compute loops, strictly adhering to IEEE Green AI sustainability principles.",
    "Grounded in verified local telemetry (RTX 3090): 41.4 tok/s sustained decode (94.9 peak), 3,588 tok/s warm prefill (10,064 prefix peak), 45.5% DFlash2 draft acceptance (4.2 tokens/step), 24.1% avg KV cache, >13.5GB free VRAM headroom inside 24GB footprint, 780,454 tokens processed at $0.00 marginal cost, and <350W peak TDP — single-workstation footprint vs kilowatts per node in cloud datacenters."
)
s10 = s10.replace(
    "Peak power < 350W · Orders of magnitude lower carbon emissions than cloud clusters",
    "<350W peak TDP · 780,454 tokens @ $0.00 · 41.4 tok/s sustained decode on one RTX 3090"
)

with open(s10_path, "w", encoding="utf-8") as f:
    f.write(s10)
print("Updated Slide10_EthicsLegal.tsx")

print("All Remotion slide components synchronized successfully.")
