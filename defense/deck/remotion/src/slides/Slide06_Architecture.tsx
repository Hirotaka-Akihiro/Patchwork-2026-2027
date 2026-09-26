import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide06_Architecture: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const tier1 = [
    {
      id: 'M1–M2',
      name: 'The Map-Maker',
      role: 'Structural Retrieval',
      badge: 'T1 CONDUIT',
      color: THEME.teal,
      details: [
        'Tree-sitter AST extraction across repo',
        'Directed Property Graph (call/ref/type)',
        'Personalized PageRank subgraph pruning',
        'Injects top-15 symbol nodes (<3.5K tokens)',
      ],
    },
    {
      id: 'POLICY',
      name: 'Agent Backbone',
      role: 'Local Policy (Qwen3.8-27B)',
      badge: 'FIXED INVARIANT',
      color: THEME.purple,
      details: [
        'Open-weights 27B model (Apache-2.0)',
        'AutoRound W4A16 + KVarN 245K context',
        'DFlash2 speculative decode (77–130 tok/s)',
        '$0 marginal inference cost on 24GB GPU',
      ],
    },
    {
      id: 'M3',
      name: 'The Scalpel',
      role: 'AST Code Editing',
      badge: 'T2 CONDUIT',
      color: THEME.orange,
      details: [
        'LibCST concrete syntax tree transformations',
        'Lossless whitespace/comment round-trip',
        'Mandatory compile(code) syntax check gate',
        'Two-tier syntax error & diff fallback',
      ],
    },
  ];

  const tier2 = [
    {
      id: 'SANDBOX',
      name: 'Docker Sandbox',
      role: 'Evaluation Environment',
      badge: 'CONTAINER ISOLATION',
      color: THEME.blue,
      details: [
        'Ephemeral OverlayFS Copy-on-Write mounts',
        'Strict 4.0 GB memory cgroup limit',
        '--network none prevents external leakage',
        '60s pytest execution timeout watchdog',
      ],
    },
    {
      id: 'M4',
      name: 'The Mechanic',
      role: 'Traceback Repair Loop',
      badge: 'T3 CONDUIT',
      color: THEME.gold,
      details: [
        'Parses pytest exception stack tracebacks',
        'Maps failing frames to CodeKG AST nodes',
        'Re-injects localized failing scope only',
        'Replaces naive whole-prompt replay loops',
      ],
    },
    {
      id: 'M5',
      name: 'The Harness',
      role: 'Factorial Orchestrator',
      badge: 'FACTORIAL ENGINE',
      color: THEME.emerald,
      details: [
        'Independent CLI/MCP toggling of M1, M3, M4',
        'Executes 320 rollouts across 8 configs',
        'Persists runs to SQLite Results Database',
        'Powers 3-way ANOVA & GLMM analysis',
      ],
    },
  ];

  return (
    <SlideLayout
      slideNumber={6}
      totalSlides={10}
      title="Proposed Solution: The Patchwork Modular Architecture"
      category="06 · Proposed Solution & Contribution"
      speaker="M. Abdullah Aamir"
      speakerId="23i-2538"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%', gap: '16px' }}>
        {/* Tier 1 Header */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '13px', fontWeight: 800, color: THEME.teal, textTransform: 'uppercase', letterSpacing: '1px' }}>
              ▲ Tier 1: Forward Retrieval, Reasoning & Syntactic Editing Pipeline
            </span>
            <span style={{ fontSize: '11px', color: THEME.textMuted }}>
              Input: SWE-bench Pro Issue + Codebase AST
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px' }}>
            {tier1.map((m, idx) => (
              <div
                key={idx}
                style={{
                  background: 'rgba(30, 41, 59, 0.85)',
                  border: `1px solid ${THEME.border}`,
                  borderTop: `4px solid ${m.color}`,
                  borderRadius: '14px',
                  padding: '16px 20px',
                  boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
                  transform: `translateY(${interpolate(anim, [0, 1], [15 + idx * 6, 0])}px)`,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                  <span style={{ fontSize: '14px', fontWeight: 900, color: m.color }}>{m.id}</span>
                  <span style={{ fontSize: '10px', fontWeight: 800, background: `${m.color}22`, color: m.color, padding: '2px 8px', borderRadius: '4px' }}>
                    {m.badge}
                  </span>
                </div>
                <div style={{ fontSize: '16px', fontWeight: 800, color: '#FFFFFF' }}>{m.name}</div>
                <div style={{ fontSize: '12px', color: THEME.textFaint, fontWeight: 600, marginBottom: '8px' }}>{m.role}</div>
                <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '12px', color: THEME.textMuted, lineHeight: 1.4 }}>
                  {m.details.map((d, dIdx) => (
                    <li key={dIdx} style={{ marginBottom: '2px' }}>{d}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        {/* Tier 2 Header */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '13px', fontWeight: 800, color: THEME.gold, textTransform: 'uppercase', letterSpacing: '1px' }}>
              ▼ Tier 2: Sandboxed Verification, Trace Feedback & Factorial Harness
            </span>
            <span style={{ fontSize: '11px', color: THEME.textMuted }}>
              Feedback: Docker Container Traces → AST Node Relocalization
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px' }}>
            {tier2.map((m, idx) => (
              <div
                key={idx}
                style={{
                  background: 'rgba(30, 41, 59, 0.85)',
                  border: `1px solid ${THEME.border}`,
                  borderTop: `4px solid ${m.color}`,
                  borderRadius: '14px',
                  padding: '16px 20px',
                  boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
                  transform: `translateY(${interpolate(anim, [0, 1], [25 + idx * 6, 0])}px)`,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                  <span style={{ fontSize: '14px', fontWeight: 900, color: m.color }}>{m.id}</span>
                  <span style={{ fontSize: '10px', fontWeight: 800, background: `${m.color}22`, color: m.color, padding: '2px 8px', borderRadius: '4px' }}>
                    {m.badge}
                  </span>
                </div>
                <div style={{ fontSize: '16px', fontWeight: 800, color: '#FFFFFF' }}>{m.name}</div>
                <div style={{ fontSize: '12px', color: THEME.textFaint, fontWeight: 600, marginBottom: '8px' }}>{m.role}</div>
                <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '12px', color: THEME.textMuted, lineHeight: 1.4 }}>
                  {m.details.map((d, dIdx) => (
                    <li key={dIdx} style={{ marginBottom: '2px' }}>{d}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        {/* Clear Contribution Statement Card */}
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(30, 58, 138, 0.35) 0%, rgba(15, 23, 42, 0.98) 100%)',
            border: `1.5px solid rgba(56, 189, 248, 0.5)`,
            borderRadius: '14px',
            padding: '16px 24px',
            display: 'flex',
            alignItems: 'center',
            gap: '24px',
            boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
          }}
        >
          <div
            style={{
              background: THEME.blue,
              color: '#000',
              fontWeight: 900,
              fontSize: '12px',
              padding: '8px 14px',
              borderRadius: '8px',
              letterSpacing: '1px',
              textTransform: 'uppercase',
              flexShrink: 0,
            }}
          >
            Core Contribution
          </div>
          <div style={{ fontSize: '14px', color: '#F8FAFC', lineHeight: 1.45 }}>
            <strong>1. Unified Matched Architecture:</strong> First framework uniting structural retrieval (M1), AST surgery (M3), and trace repair (M4) as modular, toggleable conduits under one fixed local model.<br />
            <strong>2. Formal Empirical Discovery:</strong> First controlled 2³ factorial ablation on SWE-bench Pro measuring multi-factor interaction terms and token competition via 3-way ANOVA.
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
