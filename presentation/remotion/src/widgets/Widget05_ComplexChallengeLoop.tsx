import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { LIGHT_THEME } from '../lightTheme';

export const Widget05_ComplexChallengeLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const progress = (frame % durationInFrames) / durationInFrames;
  const pulse = Math.sin(progress * Math.PI * 2);
  const pulseOffset = Math.sin(progress * Math.PI * 2) * 12;

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: LIGHT_THEME.canvasBg,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif",
        display: 'grid',
        gridTemplateColumns: '1fr 1.05fr',
        gap: '28px',
        padding: '24px 32px',
        boxSizing: 'border-box',
        overflow: 'hidden',
        alignItems: 'center',
      }}
    >
      {/* Panel 1: Null Hypothesis (Linear Additive Composition) */}
      <div
        style={{
          background: '#F8FAFC',
          border: `1.5px solid ${LIGHT_THEME.cardBorder}`,
          borderRadius: '16px',
          padding: '22px 26px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: LIGHT_THEME.textMuted,
              letterSpacing: '1px',
              textTransform: 'uppercase',
            }}
          >
            NULL HYPOTHESIS: H₀ (ADDITIVE)
          </span>
          <span
            style={{
              fontSize: '11px',
              background: '#F1F5F9',
              color: LIGHT_THEME.textMuted,
              border: '1px solid #E2E8F0',
              padding: '2px 8px',
              borderRadius: '999px',
              fontWeight: 700,
            }}
          >
            (αβ)ij = 0
          </span>
        </div>

        <div style={{ fontSize: '15px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '8px' }}>
          Main Effects Sum in Isolation
        </div>
        <div style={{ fontSize: '12px', color: LIGHT_THEME.textMuted, marginTop: '2px' }}>
          No synergy or conflict: factors operate independently without interaction.
        </div>

        {/* SVG Plot for Additive Curves */}
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '14px 0' }}>
          <svg width="340" height="150" viewBox="0 0 340 150">
            {/* Grid lines */}
            <line x1="40" y1="20" x2="40" y2="120" stroke="#CBD5E1" strokeWidth="1.5" />
            <line x1="40" y1="120" x2="310" y2="120" stroke="#CBD5E1" strokeWidth="1.5" />
            <line x1="40" y1="70" x2="310" y2="70" stroke="#F1F5F9" strokeWidth="1" strokeDasharray="4 4" />

            {/* Labels */}
            <text x="35" y="15" fill="#64748B" fontSize="10" fontWeight="700" textAnchor="end">Pass%</text>
            <text x="60" y="136" fill="#64748B" fontSize="10" fontWeight="700">M1 OFF [0]</text>
            <text x="230" y="136" fill="#64748B" fontSize="10" fontWeight="700">M1 ON [1]</text>

            {/* Parallel Lines */}
            <line x1="70" y1="105" x2="250" y2="75" stroke="#94A3B8" strokeWidth="2.5" />
            <circle cx="70" cy="105" r="4" fill="#94A3B8" />
            <circle cx="250" cy="75" r="4" fill="#94A3B8" />
            <text x="260" y="78" fill="#64748B" fontSize="10" fontWeight="700">M3 OFF</text>

            <line x1="70" y1="75" x2="250" y2="45" stroke="#2563EB" strokeWidth="2.5" />
            <circle cx="70" cy="75" r="4" fill="#2563EB" />
            <circle cx="250" cy="45" r="4" fill="#2563EB" />
            <text x="260" y="48" fill="#2563EB" fontSize="10" fontWeight="700">M3 ON</text>
          </svg>
        </div>

        <div style={{ fontSize: '11px', color: LIGHT_THEME.textFaint, background: '#FFFFFF', padding: '8px 12px', borderRadius: '8px', border: '1px solid #E2E8F0' }}>
          Statistical assumption in prior single-factor papers: slopes remain strictly parallel.
        </div>
      </div>

      {/* Panel 2: Alternative Empirical Synergies & Competition */}
      <div
        style={{
          background: '#F0FDF4',
          border: `1.5px solid ${LIGHT_THEME.emeraldBorder}`,
          borderRadius: '16px',
          padding: '22px 26px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: LIGHT_THEME.emerald,
              letterSpacing: '1px',
              textTransform: 'uppercase',
            }}
          >
            ALTERNATIVE: H₁ (NON-LINEAR FACTORIAL DYNAMICS)
          </span>
          <span
            style={{
              fontSize: '11px',
              background: LIGHT_THEME.emeraldLight,
              color: LIGHT_THEME.emerald,
              border: `1px solid ${LIGHT_THEME.emeraldBorder}`,
              padding: '2px 8px',
              borderRadius: '999px',
              fontWeight: 700,
            }}
          >
            GLMM + 3-WAY ANOVA
          </span>
        </div>

        <div style={{ fontSize: '15px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '8px' }}>
          Synergistic Divergence vs. Context Competition
        </div>
        <div style={{ fontSize: '12px', color: LIGHT_THEME.textMuted, marginTop: '2px' }}>
          Joint interventions trigger super-additive gains or compete for the 245K budget.
        </div>

        {/* SVG Plot for Diverging Non-Linear Curves */}
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '14px 0' }}>
          <svg width="340" height="150" viewBox="0 0 340 150">
            {/* Grid lines */}
            <line x1="40" y1="20" x2="40" y2="120" stroke="#CBD5E1" strokeWidth="1.5" />
            <line x1="40" y1="120" x2="310" y2="120" stroke="#CBD5E1" strokeWidth="1.5" />
            <line x1="40" y1="70" x2="310" y2="70" stroke="#DCFCE7" strokeWidth="1" strokeDasharray="4 4" />

            {/* Labels */}
            <text x="35" y="15" fill="#64748B" fontSize="10" fontWeight="700" textAnchor="end">Pass%</text>
            <text x="60" y="136" fill="#64748B" fontSize="10" fontWeight="700">M1 OFF [0]</text>
            <text x="230" y="136" fill="#64748B" fontSize="10" fontWeight="700">M1 ON [1]</text>

            {/* Diverging Non-Linear Synergistic Line */}
            <line x1="70" y1="100" x2="250" y2="85" stroke="#94A3B8" strokeWidth="2.5" />
            <circle cx="70" cy="100" r="4" fill="#94A3B8" />
            <circle cx="250" cy="85" r="4" fill="#94A3B8" />
            <text x="260" y="88" fill="#64748B" fontSize="10" fontWeight="700">M3 OFF</text>

            {/* Super-additive Slope pulsing */}
            <path
              d={`M 70 80 Q 160 55 250 ${30 - pulseOffset}`}
              fill="none"
              stroke="#059669"
              strokeWidth="3.5"
            />
            <circle cx="70" cy="80" r="4" fill="#059669" />
            <circle
              cx="250"
              cy={30 - pulseOffset}
              r={6 + pulse * 1.5}
              fill="#059669"
              stroke="#A7F3D0"
              strokeWidth="2"
            />
            <text x="265" y={32 - pulseOffset} fill="#059669" fontSize="11" fontWeight="800">
              M3 ON (Synergy!)
            </text>
          </svg>
        </div>

        {/* Mathematical Model Formula Badge */}
        <div
          style={{
            fontSize: '11px',
            color: '#0F172A',
            background: '#FFFFFF',
            padding: '8px 12px',
            borderRadius: '8px',
            border: `1px solid ${LIGHT_THEME.emeraldBorder}`,
            fontFamily: "'Consolas', monospace",
          }}
        >
          logit(P) = β₀ + β₁M₁ + β₂M₃ + β₃M₄ + <strong>β₁₂(M₁M₃) + β₁₂₃(M₁M₃M₄)</strong> + u_repo
        </div>
      </div>
    </div>
  );
};
