import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide01_Title: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const team = [
    { name: 'M. Abdullah Ali', roll: '23i-2523', role: 'System & Problem Lead', focus: 'M1–M2 Structural Retrieval' },
    { name: 'M. Abdullah Aamir', roll: '23i-2538', role: 'Methodology & Architecture', focus: 'M3 Syntactic AST Editing' },
    { name: 'M. Ibrahim Kiani', roll: '23i-2536', role: 'Empirical & Evaluation', focus: 'M4 Repair & M5 Harness' },
  ];

  return (
    <SlideLayout
      slideNumber={1}
      totalSlides={10}
      title="Patchwork: Controlled Factorial Study"
      category="01 · Title & One-Line Problem"
      speaker="M. Abdullah Ali"
      speakerId="23i-2523"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%', gap: '20px' }}>
        {/* Main Hero Header */}
        <div style={{ transform: `scale(${interpolate(anim, [0, 1], [0.97, 1])})`, opacity: anim }}>
          <div
            style={{
              display: 'inline-block',
              fontSize: '13px',
              fontWeight: 800,
              letterSpacing: '2px',
              textTransform: 'uppercase',
              color: THEME.teal,
              marginBottom: '10px',
            }}
          >
            Final Year Project Proposal Defense · Academic Year 2026–2027
          </div>
          <h2
            style={{
              margin: '0 0 12px 0',
              fontSize: '48px',
              fontWeight: 900,
              lineHeight: 1.15,
              background: 'linear-gradient(135deg, #FFFFFF 0%, #BAE6FD 50%, #38BDF8 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
            }}
          >
            Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents
          </h2>
          <div style={{ fontSize: '20px', color: THEME.textMuted, fontWeight: 500 }}>
            Supervisor: <strong style={{ color: '#FFFFFF' }}>Ms. Saira Qamar</strong> · Department of Data Science & AI · FAST-NUCES Islamabad
          </div>
        </div>

        {/* ONE-LINE PROBLEM STATEMENT (Hero Callout Box) */}
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(30, 58, 138, 0.4) 0%, rgba(15, 23, 42, 0.95) 100%)',
            border: `2px solid rgba(56, 189, 248, 0.5)`,
            borderRadius: '20px',
            padding: '28px 36px',
            boxShadow: '0 16px 48px rgba(0, 0, 0, 0.45)',
            transform: `translateY(${interpolate(anim, [0, 1], [20, 0])}px)`,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '10px' }}>
            <span
              style={{
                background: THEME.orange,
                color: '#000',
                fontSize: '12px',
                fontWeight: 900,
                padding: '4px 12px',
                borderRadius: '6px',
                letterSpacing: '1px',
                textTransform: 'uppercase',
              }}
            >
              ONE-LINE PROBLEM STATEMENT
            </span>
            <span style={{ fontSize: '14px', color: THEME.textMuted, fontWeight: 600 }}>
              Primary Research Motivation & Scope
            </span>
          </div>
          <div
            style={{
              fontSize: '23px',
              fontWeight: 700,
              lineHeight: 1.45,
              color: '#F8FAFC',
            }}
          >
            "Current LLM coding agents fail on real-world repositories because they rely on naive text search and unstructured string edits, while recent structural upgrades have only ever been evaluated in isolation—leaving their combined synergies, conflicts, and resource competition completely unmeasured."
          </div>
        </div>

        {/* Team Members Grid & UN SDG Badge */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr) auto', gap: '18px', alignItems: 'stretch' }}>
          {team.map((m, idx) => (
            <div
              key={idx}
              style={{
                background: 'rgba(30, 41, 59, 0.85)',
                border: `1px solid ${THEME.border}`,
                borderRadius: '14px',
                padding: '18px 22px',
                boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
                transform: `translateY(${interpolate(anim, [0, 1], [30 + idx * 8, 0])}px)`,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div style={{ fontSize: '17px', fontWeight: 800, color: '#FFFFFF' }}>{m.name}</div>
                <div style={{ fontSize: '14px', color: THEME.blue, fontWeight: 700, margin: '2px 0' }}>{m.roll}</div>
                <div style={{ fontSize: '12px', color: THEME.textFaint, fontWeight: 600 }}>{m.role}</div>
              </div>
              <div style={{ fontSize: '11px', color: THEME.textMuted, marginTop: '8px', borderTop: '1px solid rgba(148,163,184,0.1)', paddingTop: '6px' }}>
                {m.focus}
              </div>
            </div>
          ))}

          {/* SDG Badge Card */}
          <div
            style={{
              background: 'rgba(15, 23, 42, 0.9)',
              border: `1.5px solid rgba(251, 191, 36, 0.4)`,
              borderRadius: '14px',
              padding: '18px 24px',
              textAlign: 'center',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              minWidth: '160px',
              boxShadow: '0 8px 24px rgba(0,0,0,0.3)',
            }}
          >
            <div style={{ fontSize: '11px', color: THEME.textMuted, fontWeight: 800, letterSpacing: '0.8px' }}>
              UN SDG ALIGNMENT
            </div>
            <div style={{ fontSize: '18px', fontWeight: 900, color: THEME.gold, margin: '4px 0' }}>
              Goal 9: Industry
            </div>
            <div style={{ fontSize: '12px', color: THEME.teal, fontWeight: 600 }}>
              Innovation & Infra
            </div>
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
