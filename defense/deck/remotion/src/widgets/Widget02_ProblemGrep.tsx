import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { THEME } from '../types';

export const Widget02_ProblemGrep: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // 150 frames = 5 seconds loop at 30fps
  const loopFrame = frame % 150;

  // Typing animation for command
  const commandText = 'ripgrep --fixed-strings "resolve_dispatch" --json';
  const charsShown = Math.min(
    commandText.length,
    Math.floor(interpolate(loopFrame, [10, 45], [0, commandText.length], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }))
  );

  // Match counter explosion
  const matchCount = Math.floor(
    interpolate(loopFrame, [48, 80], [0, 142], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  );
  const fileCount = Math.floor(
    interpolate(loopFrame, [48, 80], [0, 38], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  );
  const tokenCount = Math.floor(
    interpolate(loopFrame, [60, 95], [0, 184200], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  );

  // Warning pulse
  const warningOpacity = interpolate(loopFrame, [85, 100, 115, 130, 145], [0, 1, 0.4, 1, 0.8], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // Attention collapse indicator
  const collapseWidth = interpolate(loopFrame, [90, 135], [0, 75], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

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
        padding: '28px 32px',
        boxSizing: 'border-box',
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', sans-serif",
        overflow: 'hidden',
        position: 'relative',
      }}
    >
      {/* Widget Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#EF4444' }} />
          <div style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#F59E0B' }} />
          <div style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#10B981' }} />
          <span style={{ marginLeft: '12px', fontSize: '13px', fontWeight: 700, color: THEME.textMuted, letterSpacing: '1px', textTransform: 'uppercase' }}>
            Diagnostic Terminal · Context Saturation Telemetry
          </span>
        </div>
        <div
          style={{
            fontSize: '12px',
            fontWeight: 800,
            color: THEME.rose,
            background: THEME.roseLight,
            padding: '4px 12px',
            borderRadius: '999px',
            border: `1px solid rgba(225, 29, 72, 0.2)`,
          }}
        >
          SWE-BENCH PRO LIVE TRACE
        </div>
      </div>

      {/* Terminal Command Line */}
      <div
        style={{
          background: '#0F172A',
          borderRadius: '12px',
          padding: '16px 20px',
          fontFamily: "'Consolas', 'Courier New', monospace",
          fontSize: '16px',
          color: '#F8FAFC',
          display: 'flex',
          alignItems: 'center',
          gap: '12px',
          boxShadow: 'inset 0 2px 6px rgba(0,0,0,0.4)',
        }}
      >
        <span style={{ color: '#38BDF8', fontWeight: 800 }}>$</span>
        <span>{commandText.slice(0, charsShown)}</span>
        {loopFrame < 48 && <span style={{ opacity: loopFrame % 10 < 5 ? 1 : 0, color: '#38BDF8' }}>|</span>}
      </div>

      {/* Telemetry Metrics Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr 1.3fr',
          gap: '20px',
          marginTop: '24px',
          flex: 1,
        }}
      >
        {/* Match Count Metric */}
        <div
          style={{
            background: THEME.bgCardAlt,
            borderRadius: '12px',
            border: `1px solid ${THEME.border}`,
            padding: '20px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
          }}
        >
          <span style={{ fontSize: '12px', fontWeight: 700, color: THEME.textMuted, textTransform: 'uppercase', letterSpacing: '0.8px' }}>
            Unfiltered Matches
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', marginTop: '6px' }}>
            <span style={{ fontSize: '42px', fontWeight: 900, color: THEME.textMain }}>
              {matchCount}
            </span>
            <span style={{ fontSize: '14px', fontWeight: 600, color: THEME.textMuted }}>
              definitions
            </span>
          </div>
          <span style={{ fontSize: '13px', color: THEME.rose, fontWeight: 600, marginTop: '4px' }}>
            Scattered across {fileCount} files
          </span>
        </div>

        {/* Token Flood Metric */}
        <div
          style={{
            background: THEME.bgCardAlt,
            borderRadius: '12px',
            border: `1px solid ${THEME.border}`,
            padding: '20px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
          }}
        >
          <span style={{ fontSize: '12px', fontWeight: 700, color: THEME.textMuted, textTransform: 'uppercase', letterSpacing: '0.8px' }}>
            Context Window Injected
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', marginTop: '6px' }}>
            <span style={{ fontSize: '42px', fontWeight: 900, color: THEME.rose }}>
              {tokenCount.toLocaleString()}
            </span>
            <span style={{ fontSize: '14px', fontWeight: 600, color: THEME.textMuted }}>
              tokens
            </span>
          </div>
          <span style={{ fontSize: '13px', color: THEME.textMuted, fontWeight: 600, marginTop: '4px' }}>
            75% of 245K budget saturated
          </span>
        </div>

        {/* Failure Diagnostic & Attention Decay */}
        <div
          style={{
            background: THEME.roseLight,
            borderRadius: '12px',
            border: `1.5px solid rgba(225, 29, 72, 0.3)`,
            padding: '20px 24px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            opacity: warningOpacity,
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '12px', fontWeight: 800, color: THEME.rose, letterSpacing: '0.8px', textTransform: 'uppercase' }}>
                Catastrophic Failure
              </span>
              <span style={{ fontSize: '12px', fontWeight: 800, color: '#FFFFFF', background: THEME.rose, padding: '2px 8px', borderRadius: '4px' }}>
                99.3% NOISE
              </span>
            </div>
            <div style={{ fontSize: '17px', fontWeight: 800, color: THEME.textMain, marginTop: '8px' }}>
              "Lost in the Middle" Attention Collapse
            </div>
            <p style={{ fontSize: '13px', color: THEME.textMuted, margin: '6px 0 0 0', lineHeight: 1.4 }}>
              Ground-truth definition is submerged beneath 180k tokens of syntactic noise, forcing hallucinated mutations.
            </p>
          </div>

          {/* Context saturation gauge bar */}
          <div style={{ marginTop: '12px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', fontWeight: 700, color: THEME.rose, marginBottom: '4px' }}>
              <span>Context Saturation</span>
              <span>{collapseWidth.toFixed(0)}%</span>
            </div>
            <div style={{ width: '100%', height: '8px', background: 'rgba(225, 29, 72, 0.15)', borderRadius: '4px', overflow: 'hidden' }}>
              <div style={{ width: `${collapseWidth}%`, height: '100%', background: THEME.rose, borderRadius: '4px' }} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
