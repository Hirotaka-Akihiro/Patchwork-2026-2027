import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide03_PriorArt: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const systems = [
    {
      name: 'SWE-agent (ICLR 2024)',
      retrieval: 'Unstructured grep / find',
      editing: 'Unified diff string match',
      repair: 'None (Blind re-prompt)',
      factorial: 'No (Single naive arm)',
      role: 'Canonical Naive Baseline',
      isOurs: false,
    },
    {
      name: 'RepoGraph (ICLR 2025)',
      retrieval: 'Knowledge Graph PPR',
      editing: 'Unstructured diff string',
      repair: 'None (Unlocalized)',
      factorial: 'No (Isolated retrieval)',
      role: 'Editing & repair held naive',
      isOurs: false,
    },
    {
      name: 'CodeStruct (ACL 2026)',
      retrieval: 'Unstructured grep search',
      editing: 'AST Node Surgery (LibCST)',
      repair: 'None (Blind re-prompt)',
      factorial: 'No (Isolated editing)',
      role: 'Retrieval & repair held naive',
      isOurs: false,
    },
    {
      name: 'TraceCoder (ICSE 2026)',
      retrieval: 'Unstructured grep search',
      editing: 'Unstructured diff string',
      repair: 'Traceback-to-AST mapping',
      factorial: 'No (Isolated repair)',
      role: 'Retrieval & editing held naive',
      isOurs: false,
    },
    {
      name: 'Patchwork (Our FYP)',
      retrieval: 'M1–M2: Property Graph + PPR',
      editing: 'M3: LibCST + Compile Gate',
      repair: 'M4: Traceback-to-Node',
      factorial: 'YES: 2³ = 8 Factorial + ANOVA',
      role: 'Unified Factorial Architecture',
      isOurs: true,
    },
  ];

  return (
    <SlideLayout
      slideNumber={3}
      totalSlides={10}
      title="Existing Solutions & The Isolated-Evaluation Gap"
      category="03 · Prior Art & Real Gap"
      speaker="M. Abdullah Ali"
      speakerId="23i-2523"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '20px' }}>
        {/* Comparison Matrix Table */}
        <div
          style={{
            background: 'rgba(30, 41, 59, 0.85)',
            border: `1px solid ${THEME.border}`,
            borderRadius: '16px',
            overflow: 'hidden',
            boxShadow: '0 12px 32px rgba(0,0,0,0.35)',
            transform: `translateY(${interpolate(anim, [0, 1], [20, 0])}px)`,
          }}
        >
          {/* Table Header */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '2fr 1.6fr 1.6fr 1.6fr 1.5fr',
              background: 'rgba(15, 23, 42, 0.95)',
              padding: '16px 24px',
              borderBottom: `1px solid ${THEME.border}`,
              fontSize: '13px',
              fontWeight: 800,
              letterSpacing: '1px',
              textTransform: 'uppercase',
              color: THEME.textMuted,
            }}
          >
            <div>System & Benchmark Year</div>
            <div>Pillar 1: Retrieval</div>
            <div>Pillar 2: Editing</div>
            <div>Pillar 3: Repair Loop</div>
            <div>Factorial Design (2³)</div>
          </div>

          {/* Table Rows */}
          {systems.map((s, idx) => (
            <div
              key={idx}
              style={{
                display: 'grid',
                gridTemplateColumns: '2fr 1.6fr 1.6fr 1.6fr 1.5fr',
                padding: '16px 24px',
                alignItems: 'center',
                borderBottom: idx === systems.length - 1 ? 'none' : `1px solid rgba(148, 163, 184, 0.1)`,
                background: s.isOurs
                  ? 'linear-gradient(90deg, rgba(56, 189, 248, 0.18) 0%, rgba(30, 41, 59, 0.95) 100%)'
                  : 'transparent',
                fontSize: '14px',
              }}
            >
              <div>
                <div style={{ fontWeight: s.isOurs ? 900 : 700, color: s.isOurs ? THEME.blue : '#FFFFFF', fontSize: '15px' }}>
                  {s.name}
                </div>
                <div style={{ fontSize: '11px', color: s.isOurs ? THEME.emerald : THEME.textFaint, marginTop: '2px' }}>
                  {s.role}
                </div>
              </div>

              <div style={{ color: s.retrieval.includes('PPR') || s.retrieval.includes('M1') ? THEME.teal : THEME.textFaint, fontWeight: 600 }}>
                {s.retrieval}
              </div>

              <div style={{ color: s.editing.includes('AST') || s.editing.includes('M3') ? THEME.orange : THEME.textFaint, fontWeight: 600 }}>
                {s.editing}
              </div>

              <div style={{ color: s.repair.includes('Trace') || s.repair.includes('M4') ? THEME.gold : THEME.textFaint, fontWeight: 600 }}>
                {s.repair}
              </div>

              <div>
                <span
                  style={{
                    background: s.isOurs ? 'rgba(52, 211, 153, 0.2)' : 'rgba(148, 163, 184, 0.1)',
                    color: s.isOurs ? THEME.emerald : THEME.textFaint,
                    border: `1.5px solid ${s.isOurs ? THEME.emerald : THEME.border}`,
                    padding: '4px 10px',
                    borderRadius: '6px',
                    fontSize: '12px',
                    fontWeight: 800,
                  }}
                >
                  {s.factorial}
                </span>
              </div>
            </div>
          ))}
        </div>

        {/* The Real Research Gap Banner (Expanded with 3 Confound Callouts) */}
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.95) 0%, rgba(15, 23, 42, 0.98) 100%)',
            border: `1.5px solid rgba(251, 146, 60, 0.5)`,
            borderRadius: '16px',
            padding: '20px 28px',
            boxShadow: '0 12px 36px rgba(0,0,0,0.3)',
            transform: `translateY(${interpolate(anim, [0, 1], [30, 0])}px)`,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '10px' }}>
            <span
              style={{
                background: THEME.orange,
                color: '#000',
                fontWeight: 900,
                fontSize: '12px',
                padding: '4px 12px',
                borderRadius: '6px',
                letterSpacing: '1px',
                textTransform: 'uppercase',
              }}
            >
              THE REAL SCIENTIFIC GAP
            </span>
            <span style={{ fontSize: '15px', fontWeight: 700, color: '#FFFFFF' }}>
              Why One-Factor-At-A-Time Evaluations Deceive the Literature:
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '18px', marginTop: '12px' }}>
            <div style={{ borderLeft: `3px solid ${THEME.blue}`, paddingLeft: '12px' }}>
              <div style={{ fontSize: '13px', fontWeight: 700, color: THEME.blue }}>1. Redundant Signal Confound</div>
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '3px', lineHeight: 1.4 }}>
                If M1 retrieves an exact subgraph, does M3 AST editing still add value, or is standard diffing already sufficient?
              </div>
            </div>

            <div style={{ borderLeft: `3px solid ${THEME.rose}`, paddingLeft: '12px' }}>
              <div style={{ fontSize: '13px', fontWeight: 700, color: THEME.rose }}>2. Token Budget Competition</div>
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '3px', lineHeight: 1.4 }}>
                All three modules consume context space. Their combined footprint can crowd out repair headroom under fixed 245K budgets.
              </div>
            </div>

            <div style={{ borderLeft: `3px solid ${THEME.emerald}`, paddingLeft: '12px' }}>
              <div style={{ fontSize: '13px', fontWeight: 700, color: THEME.emerald }}>3. First 2³ Factorial Study</div>
              <div style={{ fontSize: '12px', color: THEME.textMuted, marginTop: '3px', lineHeight: 1.4 }}>
                Patchwork delivers the first controlled 8-configuration testbed on SWE-bench Pro to isolate the true 3-way ANOVA interaction term.
              </div>
            </div>
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
