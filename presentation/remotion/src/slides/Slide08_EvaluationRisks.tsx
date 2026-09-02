import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide08_EvaluationRisks: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const risks = [
    {
      risk: '1. LLM Non-Determinism & Stochasticity',
      severity: 'CONTROLLED',
      color: THEME.teal,
      mitigation: 'Frozen sampling temperature (τ = 0.2), top-p = 0.95, and fixed seed states across all 8 arms. Quantized local weights eliminate proprietary API drift.',
    },
    {
      risk: '2. Context Window Overflow & Attention Collapse',
      severity: 'BOUNDED',
      color: THEME.blue,
      mitigation: 'Personalized PageRank degree-discounted pruning strictly caps injected subgraphs to ≤15 symbol nodes (<3,500 tokens), preventing "Lost in the Middle" decay.',
    },
    {
      risk: '3. Test Flakiness & Container Hangs',
      severity: 'ISOLATED',
      color: THEME.orange,
      mitigation: 'Ephemeral Docker containers with --network none, 4.0GB cgroup memory limits, and strict 60s pytest watchdogs to terminate infinite loops deterministically.',
    },
    {
      risk: '4. External Assistance — FAST §14 Disclosure',
      severity: 'CORE-ASSIST · PASSED',
      color: THEME.emerald,
      mitigation: 'Qwen 3.8-27B (open-weights, local) is Core-Assist: it assists the complex computing problem but does not supply the contribution. Replacement Test passed — swap in DeepSeek or Llama and the M1–M5 pipeline, AST compile gate, traceback repair, and 2³ GLMM framework survive 100% intact.',
    },
  ];

  return (
    <SlideLayout
      slideNumber={8}
      totalSlides={10}
      title="Evaluation Plan, Statistical Rigor & Risk Management"
      category="08 · Evaluation & Risks"
      speaker="M. Ibrahim Kiani"
      speakerId="23i-2536"
    >
      <div style={{ flex: 1, display: 'grid', gridTemplateColumns: '1.1fr 1.3fr', gap: '26px', height: '100%' }}>
        {/* Left Column: Experimental Corpus & Dual Statistical Model */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '16px', height: '100%' }}>
          {/* Benchmark & Sample Card */}
          <div
            style={{
              background: 'rgba(30, 41, 59, 0.85)',
              border: `1px solid ${THEME.border}`,
              borderRadius: '16px',
              padding: '20px 24px',
              transform: `translateY(${interpolate(anim, [0, 1], [20, 0])}px)`,
              boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '12px', fontWeight: 800, color: THEME.blue, textTransform: 'uppercase', letterSpacing: '1px' }}>
                Primary Evaluation Benchmark
              </span>
              <span style={{ fontSize: '11px', background: 'rgba(56, 189, 248, 0.2)', color: THEME.blue, padding: '3px 10px', borderRadius: '6px', fontWeight: 800 }}>
                SWE-bench Pro
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '12px', margin: '10px 0 4px 0' }}>
              <span style={{ fontSize: '44px', fontWeight: 900, color: '#FFFFFF', lineHeight: 1 }}>
                320
              </span>
              <span style={{ fontSize: '18px', fontWeight: 700, color: THEME.teal }}>
                Complete Factorial Rollouts
              </span>
            </div>
            <div style={{ fontSize: '13px', color: THEME.textMuted, lineHeight: 1.4 }}>
              Stratified sample of N=40 issues across 4 diverse repository domains × 8 factorial configurations under matched 245K token budgets.
            </div>
          </div>

          {/* Statistical Modeling Card */}
          <div
            style={{
              background: 'rgba(15, 23, 42, 0.95)',
              border: `1.5px solid rgba(52, 211, 153, 0.4)`,
              borderRadius: '16px',
              padding: '20px 24px',
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxShadow: '0 12px 32px rgba(0,0,0,0.3)',
            }}
          >
            <div>
              <div style={{ fontSize: '13px', fontWeight: 800, color: THEME.emerald, textTransform: 'uppercase', letterSpacing: '1px' }}>
                Dual Statistical Framework (Pure & Robust)
              </div>
              <div style={{ fontSize: '15px', fontWeight: 700, color: '#FFFFFF', margin: '6px 0' }}>
                1. Generalized Linear Mixed Model (GLMM):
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
                }}
              >
                logit(P_resolve) = β₀ + β₁M₁ + β₂M₃ + β₃M₄ + β₁₂(M₁M₃) + β₁₃(M₁M₄) + β₂₃(M₃M₄) + β₁₂₃(M₁M₃M₄) + u_repo
              </div>
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '8px', lineHeight: 1.4 }}>
                Binomial GLMM (logit link) — models the Bernoulli Pass@1 distribution without violating ANOVA normality assumptions. u_repo captures repository clustering.
              </div>
              <div style={{ fontSize: '12px', color: '#FFFFFF', marginTop: '6px', fontFamily: 'Consolas, monospace' }}>
                Primary: H₀: β_REV = 0 · Joint: (β₁₂, β₁₃, β₂₃, β₁₂₃) = 0 · BH-FDR q = 0.05
              </div>
            </div>

            <div style={{ borderTop: '1px solid rgba(148,163,184,0.15)', paddingTop: '10px', marginTop: '10px' }}>
              <div style={{ fontSize: '14px', fontWeight: 700, color: '#FFFFFF' }}>
                2. 3-Way ANOVA on Continuous Efficiency Metrics:
              </div>
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '2px' }}>
                Evaluates total tokens consumed (T_consumed), repair cycles to patch, and Docker execution latency with Tukey HSD post-hoc testing and partial η² effect sizes.
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: 4 Core Risks & GenAI Boundary */}
        <div
          style={{
            background: 'rgba(30, 41, 59, 0.85)',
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
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
              <span style={{ fontSize: '14px', fontWeight: 900, color: THEME.orange, textTransform: 'uppercase', letterSpacing: '1px' }}>
                Risk Analysis & Mitigation Matrix
              </span>
              <span style={{ fontSize: '11px', color: THEME.textFaint }}>
                Preemptive Defense
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {risks.map((r, idx) => (
                <div
                  key={idx}
                  style={{
                    background: 'rgba(15, 23, 42, 0.8)',
                    border: `1px solid rgba(148, 163, 184, 0.15)`,
                    borderRadius: '12px',
                    padding: '12px 16px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ fontSize: '14px', fontWeight: 800, color: '#FFFFFF' }}>{r.risk}</span>
                    <span
                      style={{
                        fontSize: '9px',
                        fontWeight: 800,
                        color: r.color,
                        background: `${r.color}22`,
                        padding: '2px 6px',
                        borderRadius: '4px',
                      }}
                    >
                      {r.severity}
                    </span>
                  </div>
                  <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '4px', lineHeight: 1.45 }}>
                    <strong style={{ color: r.color }}>Mitigation:</strong> {r.mitigation}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div
            style={{
              background: 'rgba(56, 189, 248, 0.12)',
              border: `1px solid rgba(56, 189, 248, 0.35)`,
              borderRadius: '10px',
              padding: '12px 16px',
              fontSize: '12px',
              color: '#F8FAFC',
              lineHeight: 1.45,
            }}
          >
            <strong style={{ color: THEME.blue }}>FAST §14 Replacement Test:</strong> Replace the LLM backbone with any comparable alternative and our claimed contribution — the verified M1–M5 pipeline and 2³ factorial evaluation framework — survives 100% intact. The model is Core-Assist; it is never the contribution.
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
