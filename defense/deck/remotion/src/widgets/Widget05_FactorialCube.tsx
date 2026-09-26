import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { THEME } from '../types';

export const Widget05_FactorialCube: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // 180 frames = 6 seconds loop at 30fps
  const loopFrame = frame % 180;
  const t = loopFrame / 180;

  // Configuration cycling every 22 frames
  const activeCfgIdx = Math.floor(t * 8) % 8;

  const configs = [
    { code: '000', label: 'Naive Baseline', type: 'Baseline', color: '#94A3B8', x: 80, y: 220, pass: '18.6%' },
    { code: '100', label: 'M1: Retrieval Only', type: 'Main Effect', color: THEME.blue, x: 220, y: 220, pass: '27.4%' },
    { code: '010', label: 'M3: Editing Only', type: 'Main Effect', color: THEME.orange, x: 80, y: 90, pass: '24.1%' },
    { code: '110', label: 'M1 + M3 Interaction', type: '2-Way Synergy', color: THEME.purple, x: 220, y: 90, pass: '33.8%' },
    { code: '001', label: 'M4: Repair Only', type: 'Main Effect', color: THEME.gold, x: 140, y: 280, pass: '22.9%' },
    { code: '101', label: 'M1 + M4 Interaction', type: '2-Way Synergy', color: THEME.teal, x: 280, y: 280, pass: '31.5%' },
    { code: '011', label: 'M3 + M4 Interaction', type: '2-Way Synergy', color: THEME.rose, x: 140, y: 150, pass: '29.2%' },
    { code: '111', label: 'Patchwork (All Three)', type: '3-Way Compound', color: THEME.emerald, x: 280, y: 150, pass: '41.2%' },
  ];

  const currentCfg = configs[activeCfgIdx];

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: '#FFFFFF',
        display: 'flex',
        flexDirection: 'column',
        borderRadius: '16px',
        border: `1.5px solid ${THEME.border}`,
        boxShadow: THEME.shadowCard,
        padding: '24px 28px',
        boxSizing: 'border-box',
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', sans-serif",
        overflow: 'hidden',
        position: 'relative',
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
        <div>
          <span style={{ fontSize: '12px', fontWeight: 800, color: THEME.purple, letterSpacing: '1px', textTransform: 'uppercase' }}>
            Factorial Parameter Space (2³ = 8 Permutations)
          </span>
          <div style={{ fontSize: '18px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>
            Non-Linear Multi-Factor Interaction & Budget Dynamics
          </div>
        </div>
        <div
          style={{
            fontSize: '12px',
            fontWeight: 800,
            color: THEME.blue,
            background: THEME.blueLight,
            padding: '4px 12px',
            borderRadius: '999px',
            border: `1px solid rgba(37, 99, 235, 0.25)`,
          }}
        >
          GLMM & ANOVA POWER: N=320 ROLLOUTS
        </div>
      </div>

      {/* Main Content: Left SVG Factorial Cube, Right Active Configuration Card */}
      <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '24px', flex: 1, alignItems: 'center' }}>
        {/* Isometric SVG Factorial Cube */}
        <div
          style={{
            background: THEME.bgCardAlt,
            borderRadius: '12px',
            border: `1px solid ${THEME.border}`,
            height: '100%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            position: 'relative',
            padding: '12px',
          }}
        >
          <svg width="360" height="340" viewBox="0 0 360 340" style={{ overflow: 'visible' }}>
            {/* Background connecting edges */}
            <g stroke="#CBD5E1" strokeWidth="2" strokeDasharray="4 3">
              {/* Bottom square */}
              <line x1="80" y1="220" x2="220" y2="220" />
              <line x1="80" y1="220" x2="140" y2="280" />
              <line x1="220" y1="220" x2="280" y2="280" />
              <line x1="140" y1="280" x2="280" y2="280" />

              {/* Top square */}
              <line x1="80" y1="90" x2="220" y2="90" />
              <line x1="80" y1="90" x2="140" y2="150" />
              <line x1="220" y1="90" x2="280" y2="150" />
              <line x1="140" y1="150" x2="280" y2="150" />

              {/* Vertical pillars */}
              <line x1="80" y1="220" x2="80" y2="90" />
              <line x1="220" y1="220" x2="220" y2="90" />
              <line x1="140" y1="280" x2="140" y2="150" />
              <line x1="280" y1="280" x2="280" y2="150" />
            </g>

            {/* Dimension Labels */}
            <text x="235" y="240" fill={THEME.blue} fontSize="11" fontWeight="800">M1: Retrieval →</text>
            <text x="35" y="150" fill={THEME.orange} fontSize="11" fontWeight="800">↑ M3: Edit</text>
            <text x="180" y="315" fill={THEME.gold} fontSize="11" fontWeight="800">↘ M4: Repair</text>

            {/* 8 Node Points */}
            {configs.map((cfg, idx) => {
              const isActive = idx === activeCfgIdx;
              return (
                <g key={cfg.code}>
                  {isActive && (
                    <circle
                      cx={cfg.x}
                      cy={cfg.y}
                      r={18 + Math.sin(loopFrame * 0.2) * 3}
                      fill={cfg.color}
                      opacity="0.25"
                    />
                  )}
                  <circle
                    cx={cfg.x}
                    cy={cfg.y}
                    r={isActive ? 12 : 8}
                    fill={isActive ? cfg.color : '#FFFFFF'}
                    stroke={cfg.color}
                    strokeWidth={isActive ? 3 : 2}
                  />
                  <text
                    x={cfg.x}
                    y={cfg.y + (isActive ? 4 : 3)}
                    textAnchor="middle"
                    fill={isActive ? '#FFFFFF' : cfg.color}
                    fontSize={isActive ? '10' : '8'}
                    fontWeight="800"
                  >
                    {cfg.code}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Active Configuration Deep Dive */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', height: '100%', justifyContent: 'center' }}>
          <div
            style={{
              background: THEME.bgCardAlt,
              borderRadius: '12px',
              border: `1.5px solid ${currentCfg.color}`,
              padding: '18px 22px',
              boxShadow: THEME.shadowSubtle,
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span
                style={{
                  fontSize: '11px',
                  fontWeight: 800,
                  textTransform: 'uppercase',
                  color: currentCfg.color,
                  letterSpacing: '0.8px',
                }}
              >
                {currentCfg.type}
              </span>
              <span
                style={{
                  fontSize: '14px',
                  fontWeight: 900,
                  color: '#FFFFFF',
                  background: currentCfg.color,
                  padding: '3px 10px',
                  borderRadius: '6px',
                }}
              >
                [{currentCfg.code}]
              </span>
            </div>

            <div style={{ fontSize: '20px', fontWeight: 800, color: THEME.textMain, marginTop: '8px' }}>
              {currentCfg.label}
            </div>

            <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', margin: '10px 0 6px 0' }}>
              <span style={{ fontSize: '32px', fontWeight: 900, color: currentCfg.color }}>
                {currentCfg.pass}
              </span>
              <span style={{ fontSize: '13px', fontWeight: 600, color: THEME.textMuted }}>
                SWE-bench Pro Pass@1
              </span>
            </div>

            {/* Toggle Status Matrix */}
            <div style={{ display: 'flex', gap: '8px', marginTop: '8px' }}>
              <span style={{ fontSize: '11px', fontWeight: 700, padding: '3px 8px', borderRadius: '4px', background: currentCfg.code[0] === '1' ? THEME.blueLight : '#F1F5F9', color: currentCfg.code[0] === '1' ? THEME.blue : '#94A3B8' }}>
                M1: {currentCfg.code[0] === '1' ? 'Graph' : 'Grep'}
              </span>
              <span style={{ fontSize: '11px', fontWeight: 700, padding: '3px 8px', borderRadius: '4px', background: currentCfg.code[1] === '1' ? THEME.orangeLight : '#F1F5F9', color: currentCfg.code[1] === '1' ? THEME.orange : '#94A3B8' }}>
                M3: {currentCfg.code[1] === '1' ? 'LibCST' : 'Diff'}
              </span>
              <span style={{ fontSize: '11px', fontWeight: 700, padding: '3px 8px', borderRadius: '4px', background: currentCfg.code[2] === '1' ? THEME.goldLight : '#F1F5F9', color: currentCfg.code[2] === '1' ? THEME.gold : '#94A3B8' }}>
                M4: {currentCfg.code[2] === '1' ? 'Trace' : 'Blind'}
              </span>
            </div>
          </div>

          {/* Context Ceiling Constraint Callout */}
          <div
            style={{
              background: '#F8FAFC',
              borderRadius: '12px',
              border: `1px solid ${THEME.border}`,
              padding: '14px 18px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '12px', fontWeight: 700, color: THEME.textMuted }}>Fixed Context Ceiling</span>
              <span style={{ fontSize: '12px', fontWeight: 800, color: THEME.blue }}>245K Budget Constant</span>
            </div>
            <p style={{ fontSize: '12px', color: THEME.textMuted, margin: '6px 0 0 0', lineHeight: 1.4 }}>
              Degree-discounted top-k pruning guarantees all 8 configurations run under strictly identical token capacity.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
