import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SlideLayout } from '../components/SlideLayout';
import { THEME } from '../types';

export const Slide10_EthicsLegal: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const anim = spring({ frame, fps, config: { damping: 180, mass: 0.9 } });

  const statements = [
    {
      title: '1. Diversity, Equity & Inclusion (DEI) Statement',
      badge: 'OPEN SCIENCE & ACCESSIBILITY',
      badgeColor: THEME.teal,
      body: 'State-of-the-art software engineering research with LLMs is increasingly monopolized by well-funded corporate labs with $10,000s in cloud API credits. By designing Patchwork to run entirely on consumer hardware (a single 24GB GPU) with quantized open-weights models (Qwen3.8-27B) at $0 marginal inference cost, we democratize autonomous SE research for students, independent developers, and low-resource academic institutions globally. 780,454 tokens processed locally at $0.00 marginal cost during our feasibility spike.',
      impact: 'Zero cloud API paywalls · 100% reproducible on commodity workstation hardware',
    },
    {
      title: '2. Environmental Ethics & Green Computing',
      badge: 'CARBON FOOTPRINT REDUCTION',
      badgeColor: THEME.emerald,
      body: 'Grounded in verified local telemetry (RTX 3090): 41.4 tok/s sustained decode (94.9 peak), 3,588 tok/s warm prefill (10,064 prefix peak), 45.5% DFlash2 draft acceptance (4.2 tokens/step), 24.1% avg KV cache, >13.5GB free VRAM headroom inside 24GB footprint, 780,454 tokens processed at $0.00 marginal cost, and <350W peak TDP — single-workstation footprint vs kilowatts per node in cloud datacenters.',
      impact: '<350W peak TDP · 780,454 tokens @ $0.00 · 41.4 tok/s sustained decode on one RTX 3090',
    },
    {
      title: '3. Legal Compliance & Intellectual Property Integrity',
      badge: 'CLEAN-ROOM REIMPLEMENTATION',
      badgeColor: THEME.orange,
      body: 'All benchmark instances are sourced from SWE-bench Pro under verified copyleft and GPL open-source licenses with pristine provenance. To strictly respect Amazon Science’s CC-BY-NC license on the original CodeStruct repository, M3 is an independent, clean-room reimplementation of the published AST surgery methodology from scratch, released under Apache-2.0.',
      impact: 'Zero IP/license contamination · Verified commercial-safe Apache-2.0 academic release',
    },
  ];

  return (
    <SlideLayout
      slideNumber={10}
      totalSlides={10}
      title="DEI, Environmental Ethics & Legal Statement"
      category="10 · DEI, Ethics & Legal"
      speaker="M. Ibrahim Kiani"
      speakerId="23i-2536"
    >
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%', gap: '18px' }}>
        {/* 3 Large Statements */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '16px', flex: 1 }}>
          {statements.map((s, idx) => (
            <div
              key={idx}
              style={{
                background: 'rgba(30, 41, 59, 0.85)',
                border: `1px solid ${THEME.border}`,
                borderLeft: `5px solid ${s.badgeColor}`,
                borderRadius: '16px',
                padding: '20px 24px',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.25)',
                transform: `translateY(${interpolate(anim, [0, 1], [20 + idx * 8, 0])}px)`,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '17px', fontWeight: 800, color: '#FFFFFF' }}>{s.title}</span>
                  <span
                    style={{
                      background: `${s.badgeColor}22`,
                      color: s.badgeColor,
                      fontSize: '11px',
                      fontWeight: 800,
                      padding: '3px 10px',
                      borderRadius: '6px',
                      letterSpacing: '0.8px',
                    }}
                  >
                    {s.badge}
                  </span>
                </div>
                <p style={{ fontSize: '13.5px', color: THEME.textMuted, lineHeight: 1.5, margin: '8px 0 0 0' }}>
                  {s.body}
                </p>
              </div>

              <div style={{ borderTop: '1px solid rgba(148,163,184,0.12)', paddingTop: '8px', marginTop: '8px', fontSize: '12px', color: s.badgeColor, fontWeight: 700 }}>
                ✓ {s.impact}
              </div>
            </div>
          ))}
        </div>

        {/* Defense Conclusion & Q&A Transition Bar */}
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(30, 58, 138, 0.45) 0%, rgba(15, 23, 42, 0.98) 100%)',
            border: `1.5px solid rgba(56, 189, 248, 0.5)`,
            borderRadius: '16px',
            padding: '16px 28px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            boxShadow: '0 12px 32px rgba(0,0,0,0.3)',
            transform: `scale(${interpolate(anim, [0, 1], [0.98, 1])})`,
          }}
        >
          <div>
            <div style={{ fontSize: '18px', fontWeight: 900, color: '#FFFFFF' }}>
              Thank You for Your Time & Consideration
            </div>
            <div style={{ fontSize: '13px', color: THEME.blue, marginTop: '2px', fontWeight: 600 }}>
              Patchwork: Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents
            </div>
          </div>
          <div
            style={{
              background: THEME.emerald,
              color: '#000',
              fontWeight: 900,
              fontSize: '13px',
              padding: '10px 20px',
              borderRadius: '8px',
              letterSpacing: '1px',
              boxShadow: `0 0 16px rgba(52, 211, 153, 0.4)`,
            }}
          >
            READY FOR 7–10 MINUTE Q&A DEFENSE
          </div>
        </div>
      </div>
    </SlideLayout>
  );
};
