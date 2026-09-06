import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide09_WorkDivision: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const members = [
    {
      name: 'M. Abdullah Ali',
      roll: '23i-2523',
      role: 'System & Problem Lead',
      focus: 'M1–M2 Structural Retrieval Pipeline',
      badge: 'LEAD: M1–M2',
      color: THEME.teal,
      tasks: [
        'Tree-sitter AST extraction & symbol parsing engine',
        'Directed Property Graph construction (call/type/ref edges)',
        'Personalized PageRank & degree-discounted pruning',
        'SWE-bench Pro repository ingestion and slicing',
        'System architecture & baseline profiling',
      ],
    },
    {
      name: 'M. Abdullah Aamir',
      roll: '23i-2538',
      role: 'Methodology & Architecture Lead',
      focus: 'M3 Syntactic AST Code Editing',
      badge: 'LEAD: M3',
      color: THEME.orange,
      tasks: [
        'LibCST concrete syntax tree surgical transformation',
        'Lossless whitespace, comment, and formatting round-tripping',
        'Immediate compile(code) AST syntax verification gate',
        'Two-tier error traceback re-prompting & diff fallback engine',
        'Empirical methodology & literature review synthesis',
      ],
    },
    {
      name: 'M. Ibrahim Kiani',
      roll: '23i-2536',
      role: 'Empirical & Evaluation Lead',
      focus: 'M4 Repair & M5 Factorial Orchestration',
      badge: 'LEAD: M4–M5',
      color: THEME.gold,
      tasks: [
        'Pytest exception traceback parser to CodeKG node mapping',
        'Docker sandbox multi-container orchestration with OverlayFS CoW',
        'M5 CLI/MCP 8-configuration factorial execution harness',
        'SQLite Results DB telemetry logging & schema design',
        'GLMM and 3-way ANOVA statistical analysis pipeline',
      ],
    },
  ];

  const milestones = [
    {
      name: 'Mid-1 Milestone',
      date: 'October 2026',
      deliverable: 'M1–M2 verified in the committed POC (3-issue retrieval benchmark, true-fix ranks 1/4/8 of 787); M3 compile gate micro-benchmarked.',
      status: 'ON TRACK (POC Verified)',
      color: THEME.teal,
    },
    {
      name: 'Mid-2 Milestone',
      date: 'December 2026',
      deliverable: 'M4 trace repair integrated; M5 8-config harness complete; smoke tests across all 8 configurations validated in Docker.',
      status: 'SCHEDULED',
      color: THEME.blue,
    },
    {
      name: 'Final Defense',
      date: 'May 2027',
      deliverable: 'Execution of all 320 rollouts on SWE-bench Pro; full GLMM + 3-way ANOVA statistical analysis; publication report & code release.',
      status: 'TARGET DELIVERABLE',
      color: THEME.emerald,
    },
  ];

  return (
    <SlideLayout
      slideNumber={9}
      totalSlides={10}
      title="Work Division & Iteration Plan (3 Group Members)"
      category="09 · Work Division & Milestones"
      speaker="M. Ibrahim Kiani"
      speakerId="23i-2536"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%', gap: '18px' }}>
        {/* 3 Members Responsibility Cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '18px', flex: 1 }}>
          {members.map((m, idx) => (
            <div
              key={idx}
              style={{
                background: 'rgba(30, 41, 59, 0.85)',
                border: `1px solid ${THEME.border}`,
                borderTop: `4px solid ${m.color}`,
                borderRadius: '16px',
                padding: '20px 22px',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.25)',
                transform: `translateY(${interpolate(anim, [0, 1], [20 + idx * 8, 0])}px)`,
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '4px' }}>
                  <span style={{ fontSize: '17px', fontWeight: 800, color: '#FFFFFF' }}>{m.name}</span>
                  <span style={{ fontSize: '13px', fontWeight: 700, color: m.color }}>{m.roll}</span>
                </div>
                <div style={{ fontSize: '12px', color: THEME.textFaint, fontWeight: 600, marginBottom: '8px' }}>
                  {m.role}
                </div>
                <div
                  style={{
                    fontSize: '11px',
                    fontWeight: 800,
                    color: m.color,
                    background: `${m.color}18`,
                    border: `1px solid ${m.color}44`,
                    padding: '4px 10px',
                    borderRadius: '6px',
                    marginBottom: '12px',
                    display: 'inline-block',
                  }}
                >
                  {m.focus}
                </div>
                <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '12.5px', color: THEME.textMuted, lineHeight: 1.45 }}>
                  {m.tasks.map((t, tIdx) => (
                    <li key={tIdx} style={{ marginBottom: '6px' }}>{t}</li>
                  ))}
                </ul>
              </div>

              <div
                style={{
                  background: 'rgba(15, 23, 42, 0.8)',
                  padding: '8px 12px',
                  borderRadius: '8px',
                  fontSize: '11px',
                  color: THEME.textFaint,
                  border: '1px solid rgba(255,255,255,0.06)',
                  textAlign: 'center',
                }}
              >
                Accountable Lead for Milestone Delivery
              </div>
            </div>
          ))}
        </div>

        {/* Milestone Timeline Banner across the Bottom */}
        <div
          style={{
            background: 'rgba(15, 23, 42, 0.95)',
            border: `1px solid ${THEME.border}`,
            borderRadius: '16px',
            padding: '16px 24px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
            transform: `translateY(${interpolate(anim, [0, 1], [30, 0])}px)`,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
            <span style={{ fontSize: '13px', fontWeight: 800, color: THEME.blue, textTransform: 'uppercase', letterSpacing: '1px' }}>
              Iteration Milestones & Staged Evaluation Timeline
            </span>
            <span style={{ fontSize: '11px', color: THEME.textMuted }}>
              Academic Year 2026–2027
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '22px' }}>
            {milestones.map((ms, idx) => (
              <div key={idx} style={{ borderLeft: `3px solid ${ms.color}`, paddingLeft: '14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '14px', fontWeight: 800, color: '#FFFFFF' }}>{ms.name}</span>
                  <span style={{ fontSize: '12px', color: THEME.gold, fontWeight: 700 }}>{ms.date}</span>
                </div>
                <div style={{ fontSize: '10px', fontWeight: 800, color: ms.color, margin: '2px 0 4px 0' }}>
                  {ms.status}
                </div>
                <div style={{ fontSize: '12px', color: THEME.textMuted, lineHeight: 1.4 }}>
                  {ms.deliverable}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
