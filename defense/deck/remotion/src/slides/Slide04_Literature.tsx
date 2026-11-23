import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide04_Literature: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const pillars = [
    {
      pillar: 'Pillar 1 · Structural Repository Retrieval',
      venue: 'IEEE TSE · ACM TOSEM · ICLR 2024–2025',
      papers: 'RepoGraph (ICLR 2025), Aider (2024-25), LocAgent (ACL 2025), SWE-agent (ICLR 2024)',
      color: THEME.teal,
      finding: 'Tree-sitter AST symbol graphs with Personalized PageRank (PPR) prune 140+ noisy grep matches down to top-15 relevant subgraphs (<3.5K tokens), resolving "Lost in the Middle" attention decay.',
      gap: 'Prior retrieval papers tested on naive string diffs without execution trace feedback.',
    },
    {
      pillar: 'Pillar 2 · Structured AST-Level Code Editing',
      venue: 'ACM TOSEM · ACL · ICLR 2023–2026',
      papers: 'CodeStruct (ACL 2026), LibCST (Meta 2020), CodeAct (ICLR 2024), CodeEditor (ACL 2023)',
      color: THEME.orange,
      finding: 'Concrete Syntax Trees (LibCST) preserve formatting and comments losslessly. Immediate compile(code) gates block syntax malformations before disk write — CodeStruct (ACL 2026) measured -76.2% to -87.8% tool-error reductions on capable models (empty-patch 46.6% -> 7.2%).',
      gap: 'CodeStruct evaluation used naive grep retrieval, concealing whether AST editing still helps when retrieval is exact.',
    },
    {
      pillar: 'Pillar 3 · Execution-Guided Test & Repair Loops',
      venue: 'IEEE TSE · ICSE · NeurIPS · ICML 2023–2026',
      papers: 'TraceCoder (ICSE 2026), InterCode (ICML 2024), Reflexion (NeurIPS 2023), AutoCodeRover (2024)',
      color: THEME.gold,
      finding: 'Task-level pass/fail verbal reflections are too coarse; parsing pytest exception stack tracebacks directly into CodeKG nodes isolates the exact failing scope for surgical repair.',
      gap: 'TraceCoder re-ran naive grep retrieval on every repair loop; repair has never been tested with AST-level editing.',
    },
    {
      pillar: 'Pillar 4 · Empirical Factorial SE Methodology',
      venue: 'IEEE TSE · Empirical Software Engineering (EMSE) · Wiley',
      papers: 'Kitchenham (IEEE TSE 2008), Montgomery (Design & Analysis of Experiments 2020), SWE-bench Pro (2025)',
      color: THEME.purple,
      finding: '2³ full-factorial ablation designs analyzed via Generalized Linear Mixed Models (GLMM) and 3-way ANOVA rigorously quantify main effects and multi-factor interactions with family-wise error control.',
      gap: 'The LLM literature relies on informal ablation ladders that conceal destructive multi-module interference.',
    },
  ];

  return (
    <SlideLayout
      slideNumber={4}
      totalSlides={10}
      title="R&D: Systematic Literature Review — Four Foundational Pillars"
      category="04 · R&D & Literature"
      speaker="M. Abdullah Aamir"
      speakerId="23i-2538"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%', gap: '18px' }}>
        {/* Top Scope Pill */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ fontSize: '15px', color: THEME.textMuted }}>
            Systematic survey of 36 peer-reviewed Q1 journals (TSE, TOSEM, EMSE, JSS) and tier-1 conferences (ICSE, FSE, ASE, ICLR, ACL).
          </div>
          <div
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: THEME.blue,
              background: 'rgba(56, 189, 248, 0.15)',
              padding: '4px 14px',
              borderRadius: '999px',
              border: `1.5px solid rgba(56, 189, 248, 0.35)`,
              letterSpacing: '0.8px',
            }}
          >
            SYNTHESIS CORPUS: 2023–2026
          </div>
        </div>

        {/* 4 Pillars Cards (2x2 Grid with Full Vertical Fill) */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '18px', flex: 1 }}>
          {pillars.map((p, idx) => (
            <div
              key={idx}
              style={{
                background: 'rgba(30, 41, 59, 0.85)',
                border: `1px solid ${THEME.border}`,
                borderLeft: `5px solid ${p.color}`,
                borderRadius: '16px',
                padding: '20px 24px',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.25)',
                transform: `translateY(${interpolate(anim, [0, 1], [25 + idx * 8, 0])}px)`,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                  <span style={{ fontSize: '15px', fontWeight: 900, color: p.color }}>{p.pillar}</span>
                  <span style={{ fontSize: '10px', color: THEME.textFaint, fontWeight: 700 }}>{p.venue}</span>
                </div>
                <div style={{ fontSize: '12px', color: '#FFFFFF', fontWeight: 600, margin: '6px 0 8px 0' }}>
                  Anchor Works: {p.papers}
                </div>
                <div style={{ fontSize: '12.5px', color: THEME.textMuted, lineHeight: 1.45 }}>
                  <strong style={{ color: THEME.textMain }}>Empirical Finding:</strong> {p.finding}
                </div>
              </div>

              <div style={{ borderTop: '1px solid rgba(148,163,184,0.12)', paddingTop: '8px', marginTop: '8px', fontSize: '11.5px', color: THEME.orange, fontStyle: 'italic' }}>
                ✖ Isolated Evaluation Gap: {p.gap}
              </div>
            </div>
          ))}
        </div>

        {/* Core R&D Synthesis Footer */}
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(15, 23, 42, 0.95) 0%, rgba(30, 41, 59, 0.9) 100%)',
            border: `1px solid ${THEME.border}`,
            borderRadius: '14px',
            padding: '14px 24px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
          }}
        >
          <div style={{ fontSize: '13.5px', color: '#FFFFFF', lineHeight: 1.4 }}>
            <strong style={{ color: THEME.teal }}>Critical R&D Takeaway:</strong> Individual modules are peer-reviewed in top venues; Patchwork delivers their <strong>first matched reimplementation in a single budget-controlled harness</strong> to measure whether they compound or compete.
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
