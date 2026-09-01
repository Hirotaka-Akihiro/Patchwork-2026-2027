import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { LIGHT_THEME } from '../lightTheme';

export const Widget02_ProblemNoiseLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  // Normalized loop progress [0, 1)
  const progress = (frame % durationInFrames) / durationInFrames;
  const pulse = Math.sin(progress * Math.PI * 2);

  // Counter values interpolating smoothly
  const matchCount = Math.min(142, Math.floor(interpolate(progress, [0, 0.45], [1, 142])));
  const tokenCount = Math.min(184200, Math.floor(interpolate(progress, [0, 0.55], [4200, 184200])));

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: LIGHT_THEME.canvasBg,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif",
        display: 'grid',
        gridTemplateColumns: '1.05fr 1fr',
        gap: '28px',
        padding: '24px 32px',
        boxSizing: 'border-box',
        overflow: 'hidden',
        alignItems: 'center',
      }}
    >
      {/* Left Panel: The Naive Grep Noise Explosion */}
      <div
        style={{
          background: '#FFF5F5',
          border: `1.5px solid ${LIGHT_THEME.roseBorder}`,
          borderRadius: '16px',
          padding: '24px 28px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
          height: '100%',
          boxSizing: 'border-box',
          position: 'relative',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span
            style={{
              fontSize: '12px',
              fontWeight: 800,
              color: LIGHT_THEME.rose,
              letterSpacing: '1px',
              textTransform: 'uppercase',
            }}
          >
            NAIVE RIPGREP EXPLORATION
          </span>
          <span
            style={{
              fontSize: '11px',
              background: LIGHT_THEME.roseLight,
              color: LIGHT_THEME.rose,
              border: `1px solid ${LIGHT_THEME.roseBorder}`,
              padding: '3px 10px',
              borderRadius: '999px',
              fontWeight: 700,
            }}
          >
            CONTEXT SATURATION TRAP
          </span>
        </div>

        {/* Terminal Box */}
        <div
          style={{
            background: '#0F172A',
            borderRadius: '10px',
            padding: '16px 20px',
            fontFamily: "'Consolas', monospace",
            fontSize: '13px',
            color: '#F8FAFC',
            boxShadow: 'inset 0 2px 4px rgba(0,0,0,0.3)',
          }}
        >
          <div style={{ color: '#94A3B8', marginBottom: '8px' }}>
            $ ripgrep --fixed-strings "resolve_dispatch" --json
          </div>
          <div style={{ color: '#FB7185', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ display: 'inline-block', width: '8px', height: '8px', borderRadius: '50%', background: '#FB7185' }} />
            Match count: <strong>{matchCount} matches across 38 files</strong>
          </div>
          <div style={{ color: '#FCD34D', marginTop: '6px' }}>
            Tokens injected: <strong>{tokenCount.toLocaleString()} tokens</strong> (75.1% of context)
          </div>
          <div style={{ color: '#E2E8F0', marginTop: '6px', fontSize: '11px' }}>
            ⚠️ Warning: "Lost in the Middle" attention degradation triggered
          </div>
        </div>

        {/* Diagnostic Breakdown */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginTop: 'auto' }}>
          <div
            style={{
              background: '#FFFFFF',
              border: `1px solid ${LIGHT_THEME.roseBorder}`,
              borderRadius: '10px',
              padding: '12px 14px',
            }}
          >
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, fontWeight: 700 }}>FALSE POSITIVE RATE</div>
            <div style={{ fontSize: '24px', fontWeight: 900, color: LIGHT_THEME.rose, marginTop: '2px' }}>99.3%</div>
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textFaint }}>Unstructured noise</div>
          </div>
          <div
            style={{
              background: '#FFFFFF',
              border: `1px solid ${LIGHT_THEME.roseBorder}`,
              borderRadius: '10px',
              padding: '12px 14px',
            }}
          >
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, fontWeight: 700 }}>PASS@1 IMPACT</div>
            <div style={{ fontSize: '24px', fontWeight: 900, color: '#DC2626', marginTop: '2px' }}>&lt; 18.6%</div>
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textFaint }}>SWE-bench Pro baseline</div>
          </div>
        </div>
      </div>

      {/* Right Panel: Patchwork M1-M2 Precision Graph Retrieval */}
      <div
        style={{
          background: '#F0F9FF',
          border: `1.5px solid ${LIGHT_THEME.blueBorder}`,
          borderRadius: '16px',
          padding: '24px 28px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
          height: '100%',
          boxSizing: 'border-box',
          position: 'relative',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span
            style={{
              fontSize: '12px',
              fontWeight: 800,
              color: LIGHT_THEME.blue,
              letterSpacing: '1px',
              textTransform: 'uppercase',
            }}
          >
            PATCHWORK M1–M2: THE MAP-MAKER
          </span>
          <span
            style={{
              fontSize: '11px',
              background: LIGHT_THEME.blueLight,
              color: LIGHT_THEME.blue,
              border: `1px solid ${LIGHT_THEME.blueBorder}`,
              padding: '3px 10px',
              borderRadius: '999px',
              fontWeight: 700,
            }}
          >
            PERSONALIZED PAGERANK
          </span>
        </div>

        {/* Structural Subgraph Graph Display */}
        <div
          style={{
            background: '#FFFFFF',
            border: `1px solid ${LIGHT_THEME.blueBorder}`,
            borderRadius: '10px',
            padding: '16px 20px',
            fontFamily: "'Segoe UI', sans-serif",
            fontSize: '13px',
            boxShadow: 'inset 0 1px 3px rgba(37,99,235,0.05)',
          }}
        >
          <div style={{ color: LIGHT_THEME.textMuted, fontSize: '11px', fontWeight: 700, letterSpacing: '0.5px' }}>
            SUBGRAPH TOP-K EXTRACTION (PPR RESTART α = 0.85)
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', margin: '10px 0' }}>
            <div
              style={{
                width: '42px',
                height: '42px',
                borderRadius: '10px',
                background: `linear-gradient(135deg, ${LIGHT_THEME.blue} 0%, ${LIGHT_THEME.indigo} 100%)`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#FFFFFF',
                fontWeight: 900,
                fontSize: '18px',
                transform: `scale(${1 + pulse * 0.04})`,
                boxShadow: '0 4px 12px rgba(37,99,235,0.25)',
              }}
            >
              15
            </div>
            <div>
              <div style={{ fontSize: '15px', fontWeight: 800, color: LIGHT_THEME.textHeading }}>
                Key Symbol Nodes Isolated
              </div>
              <div style={{ fontSize: '12px', color: LIGHT_THEME.emerald, fontWeight: 700 }}>
                100% Target Definition Retained at Recency Boundary
              </div>
            </div>
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>
            Context cost: <strong>&lt; 3,200 tokens</strong> (just 1.3% of 245K budget)
          </div>
        </div>

        {/* Diagnostic Breakdown */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginTop: 'auto' }}>
          <div
            style={{
              background: '#FFFFFF',
              border: `1px solid ${LIGHT_THEME.blueBorder}`,
              borderRadius: '10px',
              padding: '12px 14px',
            }}
          >
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, fontWeight: 700 }}>CONTEXT EFFICIENCY</div>
            <div style={{ fontSize: '24px', fontWeight: 900, color: LIGHT_THEME.blue, marginTop: '2px' }}>98.7%</div>
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textFaint }}>Tokens preserved</div>
          </div>
          <div
            style={{
              background: '#FFFFFF',
              border: `1px solid ${LIGHT_THEME.blueBorder}`,
              borderRadius: '10px',
              padding: '12px 14px',
            }}
          >
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, fontWeight: 700 }}>LOCALIZATION GAIN</div>
            <div style={{ fontSize: '24px', fontWeight: 900, color: LIGHT_THEME.emerald, marginTop: '2px' }}>+32.8%</div>
            <div style={{ fontSize: '11px', color: LIGHT_THEME.textFaint }}>RepoGraph verified gain</div>
          </div>
        </div>
      </div>
    </div>
  );
};
