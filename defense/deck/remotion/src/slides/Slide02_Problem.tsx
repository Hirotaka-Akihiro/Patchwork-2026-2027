import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide02_Problem: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const failures = [
    {
      num: '01',
      title: 'Retrieval Blindness (99.3% Noise)',
      tag: 'CONTEXT SATURATION',
      tagColor: THEME.orange,
      desc: 'Lexical ripgrep/embeddings return 142 matches across 38 files for a single helper symbol. This floods the 245K context window with irrelevant tokens, causing "Lost in the Middle" attention collapse.',
      metric: '99.3% False Positive Tokens',
      consequence: 'Crucial definition lost in prompt noise',
    },
    {
      num: '02',
      title: 'Fragile String Surgery (Diff Drift)',
      tag: 'SYNTAX FAILURE',
      tagColor: THEME.rose,
      desc: 'Unified diffs (git apply) and SEARCH/REPLACE blocks rely on exact line context matching. Minor whitespace drift, duplicate function signatures, or formatting differences cause silent patch rejections.',
      metric: '35% Apply Failure Rate',
      consequence: 'Valid algorithmic logic rejected as invalid patch',
    },
    {
      num: '03',
      title: 'Unlocalized Repair Loops',
      tag: 'TOKEN EXHAUSTION',
      tagColor: THEME.gold,
      desc: 'When pytest fails in the sandbox, naive agents re-prompt the entire raw issue text. Lacking stack-trace-to-AST mapping, the agent guesses blind across repeated turns until the token budget is exhausted.',
      metric: 'Zero Frame Localization',
      consequence: 'Repeats the same failing mutation 3+ times',
    },
  ];

  return (
    <SlideLayout
      slideNumber={2}
      totalSlides={10}
      title="Problem & Users: Why Naive Coding Agents Fail on Large Repositories"
      category="02 · Problem & Users"
      speaker="M. Abdullah Ali"
      speakerId="23i-2523"
    >
      <div style={{ flex: 1, display: 'grid', gridTemplateColumns: '1.05fr 1.25fr', gap: '28px', height: '100%' }}>
        {/* Left Column: Target Users & Empirical Reality */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', height: '100%' }}>
          {/* Target Users Card */}
          <div
            style={{
              background: 'rgba(30, 41, 59, 0.85)',
              border: `1px solid ${THEME.border}`,
              borderRadius: '16px',
              padding: '24px 28px',
              transform: `translateY(${interpolate(anim, [0, 1], [20, 0])}px)`,
              boxShadow: '0 8px 24px rgba(0,0,0,0.25)',
            }}
          >
            <div style={{ fontSize: '13px', fontWeight: 800, color: THEME.blue, letterSpacing: '1.5px', textTransform: 'uppercase' }}>
              Target Users & Operating Environment
            </div>
            <div style={{ fontSize: '22px', fontWeight: 800, color: '#FFFFFF', marginTop: '6px' }}>
              Autonomous SE Systems & Enterprise DevOps
            </div>
            <p style={{ fontSize: '15px', color: THEME.textMuted, lineHeight: 1.5, margin: '10px 0 0 0' }}>
              Software engineering platforms, automated security patchers, and developer copilots tasked with autonomously diagnosing and fixing issues in complex multi-file codebases (100k+ LOC).
            </p>
          </div>

          {/* Current Workflow Reality with Live Diagnostic Terminal */}
          <div
            style={{
              background: 'rgba(15, 23, 42, 0.9)',
              border: `1.5px solid rgba(251, 113, 133, 0.45)`,
              borderRadius: '16px',
              padding: '24px 28px',
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxShadow: '0 12px 32px rgba(0,0,0,0.35)',
            }}
          >
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '13px', fontWeight: 800, color: THEME.rose, letterSpacing: '1px', textTransform: 'uppercase' }}>
                  The Empirical Failure Baseline
                </span>
                <span style={{ fontSize: '12px', background: 'rgba(251, 113, 133, 0.2)', color: THEME.rose, padding: '3px 10px', borderRadius: '6px', fontWeight: 700 }}>
                  SWE-bench Pro
                </span>
              </div>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '14px', margin: '12px 0 6px 0' }}>
                <span style={{ fontSize: '56px', fontWeight: 900, color: '#FFFFFF', lineHeight: 1 }}>
                  &lt; 18.6%
                </span>
                <span style={{ fontSize: '16px', color: THEME.rose, fontWeight: 700 }}>
                  Pass@1 Resolution Rate
                </span>
              </div>
              <div style={{ fontSize: '14px', color: THEME.textMuted, lineHeight: 1.4 }}>
                Over 81% of realistic GitHub issues fail. Naive agents waste thousands of tokens churning on incorrect files.
              </div>
            </div>

            {/* Diagnostic Terminal Graphic */}
            <div
              style={{
                background: '#020617',
                borderRadius: '10px',
                padding: '16px 20px',
                fontFamily: 'Consolas, "Fira Code", monospace',
                fontSize: '13px',
                border: '1px solid rgba(255, 255, 255, 0.12)',
                marginTop: '16px',
              }}
            >
              <div style={{ color: THEME.textFaint }}># Naive Agent Execution Trace:</div>
              <div style={{ color: '#F8FAFC', marginTop: '4px' }}>
                $ ripgrep --fixed-strings "resolve_dispatch" --json
              </div>
              <div style={{ color: THEME.gold, marginTop: '4px' }}>
                ▶ Match Count: 142 definitions across 38 files
              </div>
              <div style={{ color: THEME.rose, marginTop: '2px' }}>
                ✖ Warning: 184,200 tokens injected (75% of context window)
              </div>
              <div style={{ color: THEME.textMuted, marginTop: '2px' }}>
                ✖ Result: Attention dispersed; hallucinated edit to wrong file.
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: 3 Fatal Bottlenecks (Expanded) */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '16px' }}>
          {failures.map((f, idx) => (
            <div
              key={idx}
              style={{
                background: 'rgba(30, 41, 59, 0.85)',
                border: `1px solid ${THEME.border}`,
                borderLeft: `5px solid ${f.tagColor}`,
                borderRadius: '16px',
                padding: '22px 26px',
                transform: `translateX(${interpolate(anim, [0, 1], [30 + idx * 15, 0])}px)`,
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.25)',
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <span style={{ fontSize: '16px', fontWeight: 900, color: f.tagColor }}>{f.num}</span>
                    <span style={{ fontSize: '18px', fontWeight: 800, color: '#FFFFFF' }}>{f.title}</span>
                  </div>
                  <span
                    style={{
                      background: `${f.tagColor}22`,
                      color: f.tagColor,
                      border: `1px solid ${f.tagColor}55`,
                      fontSize: '11px',
                      fontWeight: 800,
                      padding: '3px 10px',
                      borderRadius: '6px',
                    }}
                  >
                    {f.tag}
                  </span>
                </div>
                <p style={{ fontSize: '14px', color: THEME.textMuted, lineHeight: 1.5, margin: '10px 0 0 0' }}>
                  {f.desc}
                </p>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '10px', borderTop: '1px solid rgba(148,163,184,0.1)' }}>
                <div style={{ fontSize: '13px', fontWeight: 700, color: f.tagColor }}>
                  Empirical Impact: {f.metric}
                </div>
                <div style={{ fontSize: '12px', color: THEME.textFaint, fontStyle: 'italic' }}>
                  {f.consequence}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </SlideLayout>
  );
};
