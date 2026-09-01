import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { LIGHT_THEME } from '../lightTheme';

export const Widget07_POCFeasibilityLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const progress = (frame % durationInFrames) / durationInFrames;
  const pulse = Math.sin(progress * Math.PI * 2);

  // Animated tickers
  const astSymbols = Math.min(1840, Math.floor(interpolate(progress, [0, 0.4], [1200, 1840])));
  const astEdges = Math.min(9210, Math.floor(interpolate(progress, [0, 0.45], [5000, 9210])));
  const pprMs = (11.4 + pulse * 0.3).toFixed(1);
  const containerMs = Math.floor(740 + pulse * 15);

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: LIGHT_THEME.canvasBg,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif",
        padding: '20px 28px',
        boxSizing: 'border-box',
        overflow: 'hidden',
        display: 'grid',
        gridTemplateColumns: 'repeat(4, 1fr)',
        gap: '18px',
        alignItems: 'center',
      }}
    >
      {/* Telemetry Card 1: Tree-sitter AST Parser */}
      <div
        style={{
          background: '#F0F9FF',
          border: `1.5px solid ${LIGHT_THEME.blueBorder}`,
          borderRadius: '16px',
          padding: '20px 18px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <div style={{ fontSize: '10px', fontWeight: 800, color: LIGHT_THEME.blue, letterSpacing: '0.8px', textTransform: 'uppercase' }}>
            BENCHMARK 01 · AST PARSER
          </div>
          <div style={{ fontSize: '14px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '4px' }}>
            Tree-sitter Extractor
          </div>
        </div>

        <div style={{ margin: '10px 0' }}>
          <div style={{ fontSize: '32px', fontWeight: 900, color: LIGHT_THEME.blue, lineHeight: 1 }}>
            1.2s
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, marginTop: '4px' }}>
            across 100,000 LOC Python
          </div>
        </div>

        <div style={{ background: '#FFFFFF', borderRadius: '10px', padding: '10px 12px', border: `1px solid ${LIGHT_THEME.blueBorder}` }}>
          <div style={{ fontSize: '12px', fontWeight: 700, color: LIGHT_THEME.textHeading }}>
            {astSymbols.toLocaleString()} Symbols
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>
            {astEdges.toLocaleString()} Reference Edges
          </div>
        </div>

        <div style={{ fontSize: '10px', color: LIGHT_THEME.emerald, fontWeight: 700, display: 'flex', alignItems: 'center', gap: '4px' }}>
          ● 100% Deterministic Parsing
        </div>
      </div>

      {/* Telemetry Card 2: Personalized PageRank Subgraph Engine */}
      <div
        style={{
          background: '#F5F3FF',
          border: `1.5px solid ${LIGHT_THEME.purpleBorder}`,
          borderRadius: '16px',
          padding: '20px 18px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <div style={{ fontSize: '10px', fontWeight: 800, color: LIGHT_THEME.purple, letterSpacing: '0.8px', textTransform: 'uppercase' }}>
            BENCHMARK 02 · RETRIEVAL
          </div>
          <div style={{ fontSize: '14px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '4px' }}>
            PageRank Convergence
          </div>
        </div>

        <div style={{ margin: '10px 0' }}>
          <div style={{ fontSize: '32px', fontWeight: 900, color: LIGHT_THEME.purple, lineHeight: 1 }}>
            {pprMs} ms
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, marginTop: '4px' }}>
            Power iteration convergence
          </div>
        </div>

        <div style={{ background: '#FFFFFF', borderRadius: '10px', padding: '10px 12px', border: `1px solid ${LIGHT_THEME.purpleBorder}` }}>
          <div style={{ fontSize: '12px', fontWeight: 700, color: LIGHT_THEME.textHeading }}>
            142 Grep Hits → Top-15
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>
            &lt; 3,200 tokens (98.7% saved)
          </div>
        </div>

        <div style={{ fontSize: '10px', color: LIGHT_THEME.purple, fontWeight: 700, display: 'flex', alignItems: 'center', gap: '4px' }}>
          ● Degree-Discounted Pruning
        </div>
      </div>

      {/* Telemetry Card 3: LibCST Compile Gate */}
      <div
        style={{
          background: '#FFF7ED',
          border: `1.5px solid ${LIGHT_THEME.orangeBorder}`,
          borderRadius: '16px',
          padding: '20px 18px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <div style={{ fontSize: '10px', fontWeight: 800, color: LIGHT_THEME.orange, letterSpacing: '0.8px', textTransform: 'uppercase' }}>
            BENCHMARK 03 · EDITING
          </div>
          <div style={{ fontSize: '14px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '4px' }}>
            LibCST Compile Gate
          </div>
        </div>

        <div style={{ margin: '10px 0' }}>
          <div style={{ fontSize: '32px', fontWeight: 900, color: LIGHT_THEME.orange, lineHeight: 1 }}>
            100%
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, marginTop: '4px' }}>
            Syntax errors intercepted
          </div>
        </div>

        <div style={{ background: '#FFFFFF', borderRadius: '10px', padding: '10px 12px', border: `1px solid ${LIGHT_THEME.orangeBorder}` }}>
          <div style={{ fontSize: '12px', fontWeight: 700, color: LIGHT_THEME.textHeading }}>
            78.4% Tier-1 Recovery
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>
            0 malformed AST edits leaked
          </div>
        </div>

        <div style={{ fontSize: '10px', color: LIGHT_THEME.orange, fontWeight: 700, display: 'flex', alignItems: 'center', gap: '4px' }}>
          ● Compile Check Validation
        </div>
      </div>

      {/* Telemetry Card 4: Docker Sandbox */}
      <div
        style={{
          background: '#ECFDF5',
          border: `1.5px solid ${LIGHT_THEME.emeraldBorder}`,
          borderRadius: '16px',
          padding: '20px 18px',
          boxShadow: LIGHT_THEME.shadowCard,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          boxSizing: 'border-box',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <div style={{ fontSize: '10px', fontWeight: 800, color: LIGHT_THEME.emerald, letterSpacing: '0.8px', textTransform: 'uppercase' }}>
            BENCHMARK 04 · EXECUTION
          </div>
          <div style={{ fontSize: '14px', fontWeight: 800, color: LIGHT_THEME.textHeading, marginTop: '4px' }}>
            Docker CoW Sandbox
          </div>
        </div>

        <div style={{ margin: '10px 0' }}>
          <div style={{ fontSize: '32px', fontWeight: 900, color: LIGHT_THEME.emerald, lineHeight: 1 }}>
            {containerMs} ms
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted, marginTop: '4px' }}>
            Container spawning latency
          </div>
        </div>

        <div style={{ background: '#FFFFFF', borderRadius: '10px', padding: '10px 12px', border: `1px solid ${LIGHT_THEME.emeraldBorder}` }}>
          <div style={{ fontSize: '12px', fontWeight: 700, color: LIGHT_THEME.textHeading }}>
            4.0 GB Cgroups Pin
          </div>
          <div style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>
            --network none · 60s Watchdog
          </div>
        </div>

        <div style={{ fontSize: '10px', color: LIGHT_THEME.emerald, fontWeight: 700, display: 'flex', alignItems: 'center', gap: '4px' }}>
          ● Hermetic SWE-bench Isolation
        </div>
      </div>
    </div>
  );
};
