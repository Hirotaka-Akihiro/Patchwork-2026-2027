import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide05_ComplexChallenge: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const configs = [
    { code: '000', label: 'Naive Baseline (ReAct + Grep + Diff)', color: THEME.textFaint, tag: 'CONTROL' },
    { code: '100', label: 'M1 Structural Retrieval Only', color: THEME.teal, tag: 'RETRIEVAL' },
    { code: '010', label: 'M3 AST Code Editing Only', color: THEME.orange, tag: 'EDITING' },
    { code: '001', label: 'M4 Traceback Repair Only', color: THEME.gold, tag: 'REPAIR' },
    { code: '110', label: 'M1 (Ret) + M3 (Edit)', color: THEME.blue, tag: 'PAIRWISE' },
    { code: '101', label: 'M1 (Ret) + M4 (Repair)', color: THEME.purple, tag: 'PAIRWISE' },
    { code: '011', label: 'M3 (Edit) + M4 (Repair)', color: THEME.rose, tag: 'PAIRWISE' },
    { code: '111', label: 'Patchwork (All 3 Modules Active)', color: THEME.emerald, tag: 'FULL HARNESS' },
  ];

  return (
    <SlideLayout
      slideNumber={5}
      totalSlides={10}
      title="Complex Computing Challenge: Why Not a Course Project?"
      category="05 · Complex Challenge"
      speaker="M. Abdullah Aamir"
      speakerId="23i-2538"
    >
      <div style={{ flex: 1, display: 'grid', gridTemplateColumns: '1.15fr 1.1fr', gap: '28px', height: '100%' }}>
        {/* Left Column: The 3 Core Theoretical & Systems Challenges */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '16px', height: '100%' }}>
          {/* Challenge 1 */}
          <div
            style={{
              background: 'rgba(30, 41, 59, 0.85)',
              border: `1px solid ${THEME.border}`,
              borderLeft: `5px solid ${THEME.blue}`,
              borderRadius: '16px',
              padding: '20px 24px',
              transform: `translateY(${interpolate(anim, [0, 1], [20, 0])}px)`,
              boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
            }}
          >
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '16px', fontWeight: 800, color: THEME.blue }}>
                  1. Non-Linear 2³ Factorial Interaction Modeling
                </span>
                <span style={{ fontSize: '11px', background: 'rgba(56, 189, 248, 0.2)', color: THEME.blue, padding: '2px 8px', borderRadius: '4px', fontWeight: 700 }}>
                  GLMM & 3-WAY ANOVA
                </span>
              </div>
              <p style={{ fontSize: '13px', color: THEME.textMuted, lineHeight: 1.45, margin: '8px 0 0 0' }}>
                Course projects simply wire components sequentially. Patchwork tests, in a formal Binomial GLMM with logit link, whether the structural modules exhibit <strong>sub-additive interference</strong> or <strong>positive synergy</strong> under pre-registered hypotheses:
              </p>
            </div>
            <div
              style={{
                background: '#020617',
                padding: '10px 14px',
                borderRadius: '8px',
                fontSize: '12px',
                fontFamily: 'Consolas, monospace',
                color: THEME.emerald,
                border: '1px solid rgba(255,255,255,0.1)',
                marginTop: '6px',
              }}
            >
              logit(P) = β₀ + β₁M₁ + β₂M₃ + β₃M₄ + β₁₂(M₁M₃) + β₁₃(M₁M₄) + β₂₃(M₃M₄) + β₁₂₃(M₁M₃M₄) + u_repo
            </div>
          </div>

          {/* Challenge 2 */}
          <div
            style={{
              background: 'rgba(30, 41, 59, 0.85)',
              border: `1px solid ${THEME.border}`,
              borderLeft: `5px solid ${THEME.orange}`,
              borderRadius: '16px',
              padding: '20px 24px',
              transform: `translateY(${interpolate(anim, [0, 1], [30, 0])}px)`,
              boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
              flex: 1,
            }}
          >
            <div style={{ fontSize: '16px', fontWeight: 800, color: THEME.orange }}>
              2. Fixed-Budget Context Dynamics & Token Competition
            </div>
            <p style={{ fontSize: '13px', color: THEME.textMuted, lineHeight: 1.5, margin: '8px 0 0 0' }}>
              All 8 configurations share a strict 245K context ceiling. If M1 injects an unpruned subgraph, it limits the token budget left for M4 traceback re-injection. We enforce degree-discounted top-k pruning (&le;15 symbol nodes) and KVarN KV-cache bounds so the 8 arms compete under <strong>strictly identical resource budgets</strong>.
            </p>
          </div>

          {/* Challenge 3 */}
          <div
            style={{
              background: 'rgba(30, 41, 59, 0.85)',
              border: `1px solid ${THEME.border}`,
              borderLeft: `5px solid ${THEME.gold}`,
              borderRadius: '16px',
              padding: '20px 24px',
              transform: `translateY(${interpolate(anim, [0, 1], [40, 0])}px)`,
              boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
              flex: 1,
            }}
          >
            <div style={{ fontSize: '16px', fontWeight: 800, color: THEME.gold }}>
              3. O(N) Subgraph Scalability & Sandboxed Execution
            </div>
            <p style={{ fontSize: '13px', color: THEME.textMuted, lineHeight: 1.5, margin: '8px 0 0 0' }}>
              Parsing 500,000 LOC of real Python via tree-sitter in &lt;1.4s, caching memory-mapped CSR adjacency indices, and running Personalized PageRank in &lt;15ms. Combined with ephemeral Docker OverlayFS CoW containers enforcing 4GB memory limits and 60s watchdogs for 320 rollouts.
            </p>
          </div>
        </div>

        {/* Right Column: 2³ = 8 Factorial Matrix & Hypothesis */}
        <div
          style={{
            background: 'rgba(15, 23, 42, 0.95)',
            border: `1px solid ${THEME.border}`,
            borderRadius: '18px',
            padding: '24px 28px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            boxShadow: '0 12px 32px rgba(0,0,0,0.35)',
            height: '100%',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <span style={{ fontSize: '15px', fontWeight: 900, color: '#FFFFFF', textTransform: 'uppercase', letterSpacing: '1px' }}>
                  The 2³ = 8 Factorial Matrix
                </span>
                <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '2px' }}>
                  Ablation arms: M1 (Retrieval) × M3 (Editing) × M4 (Repair)
                </div>
              </div>
              <span style={{ fontSize: '12px', background: 'rgba(45, 212, 191, 0.15)', color: THEME.teal, padding: '4px 10px', borderRadius: '6px', fontWeight: 800 }}>
                320 Controlled Rollouts
              </span>
            </div>

            {/* 8 Configs List */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '16px' }}>
              {configs.map((c, idx) => (
                <div
                  key={idx}
                  style={{
                    background: c.code === '111'
                      ? 'linear-gradient(90deg, rgba(52, 211, 153, 0.2) 0%, rgba(30, 41, 59, 0.8) 100%)'
                      : 'rgba(30, 41, 59, 0.7)',
                    border: `1px solid ${c.code === '111' ? THEME.emerald : THEME.border}`,
                    borderRadius: '10px',
                    padding: '10px 14px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <span
                      style={{
                        fontFamily: 'Consolas, monospace',
                        fontWeight: 900,
                        fontSize: '13px',
                        color: c.color,
                        background: '#020617',
                        padding: '3px 8px',
                        borderRadius: '6px',
                        border: '1px solid rgba(255,255,255,0.08)',
                      }}
                    >
                      {c.code}
                    </span>
                    <span style={{ fontSize: '13px', color: '#FFFFFF', fontWeight: c.code === '111' ? 800 : 600 }}>
                      {c.label}
                    </span>
                  </div>
                  <span style={{ fontSize: '10px', fontWeight: 800, color: c.color }}>
                    {c.tag}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Scientific Hypothesis Banner */}
          <div
            style={{
              background: 'rgba(56, 189, 248, 0.1)',
              border: `1.5px dashed rgba(56, 189, 248, 0.5)`,
              borderRadius: '12px',
              padding: '14px 18px',
              fontSize: '13px',
              color: THEME.textMuted,
              lineHeight: 1.45,
              marginTop: '16px',
            }}
          >
            <strong style={{ color: THEME.blue }}>Pre-Registered Hypotheses (Binomial GLMM, logit link, u<sub>repo</sub> random intercept):</strong> H₀: β<sub>REV</sub> = 0 — no main effect of structural retrieval on Pass@1 — plus joint tests of multi-factor interaction terms (β₁₂, β₁₃, β₂₃, β₁₂₃). The 2³ design estimates all 8 cell means; no post-hoc results are claimed at proposal stage.
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
