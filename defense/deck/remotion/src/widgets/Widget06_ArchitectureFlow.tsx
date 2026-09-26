import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { THEME } from '../types';

export const Widget06_ArchitectureFlow: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // 180 frames = 6 seconds loop at 30fps
  const loopFrame = frame % 180;
  const t = loopFrame / 180;

  // Packet animation along Tier 1 and Tier 2
  // Stage 0 -> 1: Repo to M12 (t: 0.0 -> 0.2)
  // Stage 1 -> 2: M12 to Policy (t: 0.2 -> 0.4)
  // Stage 2 -> 3: Policy to M3 (t: 0.4 -> 0.6)
  // Stage 3 -> 4: M3 to Docker (t: 0.6 -> 0.75)
  // Stage 4 -> 5: Docker down to M4 (t: 0.75 -> 0.88)
  // Stage 5 -> 6: M4 feedback to Policy (t: 0.88 -> 1.0)

  const packetX = interpolate(
    t,
    [0.0, 0.2, 0.4, 0.6, 0.75, 0.76, 0.88, 1.0],
    [50, 200, 360, 520, 680, 680, 680, 360],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
  );

  const packetY = interpolate(
    t,
    [0.0, 0.75, 0.76, 0.88, 0.89, 1.0],
    [100, 100, 100, 220, 220, 100],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
  );

  const activeStage = t < 0.2 ? 'M12' : t < 0.4 ? 'POLICY' : t < 0.6 ? 'M3' : t < 0.76 ? 'DOCKER' : t < 0.89 ? 'M4' : 'REPAIR';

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
          <span style={{ fontSize: '12px', fontWeight: 800, color: THEME.blue, letterSpacing: '1px', textTransform: 'uppercase' }}>
            Two-Tier Modular System Architecture & Feedback Telemetry
          </span>
          <div style={{ fontSize: '18px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>
            Orthogonal Conduits & Traceback-to-AST Localization Loop
          </div>
        </div>
        <div
          style={{
            fontSize: '12px',
            fontWeight: 800,
            color: THEME.emerald,
            background: THEME.emeraldLight,
            padding: '4px 12px',
            borderRadius: '999px',
            border: `1px solid rgba(5, 150, 105, 0.25)`,
          }}
        >
          245K CONTEXT · $0 INFERENCE
        </div>
      </div>

      {/* Interactive Conduit Canvas */}
      <div style={{ position: 'relative', flex: 1, background: THEME.bgCardAlt, borderRadius: '12px', border: `1px solid ${THEME.border}`, overflow: 'hidden' }}>
        <svg width="100%" height="100%" viewBox="0 0 780 300" style={{ position: 'absolute', top: 0, left: 0 }}>
          {/* Conduit Pipes */}
          {/* Tier 1 Horizontal Conduit */}
          <line x1="50" y1="100" x2="680" y2="100" stroke="#CBD5E1" strokeWidth="6" strokeLinecap="round" />
          {/* Docker to M4 Vertical Conduit */}
          <line x1="680" y1="100" x2="680" y2="220" stroke="#CBD5E1" strokeWidth="6" strokeLinecap="round" />
          {/* M4 Feedback to Policy L-Conduit */}
          <path d="M 680 220 L 360 220 L 360 140" fill="none" stroke="#FDE047" strokeWidth="4" strokeDasharray="6 4" />

          {/* Active Flow Pulse Line */}
          <line x1="50" y1="100" x2={Math.min(680, packetX)} y2="100" stroke={THEME.blue} strokeWidth="6" strokeLinecap="round" opacity="0.6" />

          {/* Animated Energy Packet */}
          <circle cx={packetX} cy={packetY} r="9" fill="#2563EB" />
          <circle cx={packetX} cy={packetY} r="16" fill="#3B82F6" opacity="0.3" />
        </svg>

        {/* Modular Node Cards */}
        {/* 1. Repo & Task */}
        <div style={{ position: 'absolute', left: '16px', top: '50px', width: '100px', background: '#FFFFFF', border: `1.5px solid ${THEME.border}`, borderRadius: '10px', padding: '10px', boxShadow: THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '10px', fontWeight: 800, color: THEME.textMuted }}>INPUT</div>
          <div style={{ fontSize: '12px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>Repo & Task</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>SWE-bench</div>
        </div>

        {/* 2. M1-M2 Retrieval */}
        <div style={{ position: 'absolute', left: '150px', top: '42px', width: '120px', background: '#FFFFFF', border: `1.5px solid ${activeStage === 'M12' ? THEME.blue : THEME.border}`, borderRadius: '10px', padding: '10px', boxShadow: activeStage === 'M12' ? THEME.shadowElevated : THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '9px', fontWeight: 800, color: THEME.blue }}>M1–M2 RETRIEVAL</div>
          <div style={{ fontSize: '12px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>The Map-Maker</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>PPR Subgraph &lt;3.5k</div>
        </div>

        {/* 3. Agent Policy */}
        <div style={{ position: 'absolute', left: '300px', top: '38px', width: '130px', background: '#FFFFFF', border: `2px solid ${activeStage === 'POLICY' ? THEME.purple : THEME.border}`, borderRadius: '10px', padding: '12px', boxShadow: activeStage === 'POLICY' ? THEME.shadowElevated : THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '9px', fontWeight: 800, color: THEME.purple }}>CORE REASONER</div>
          <div style={{ fontSize: '13px', fontWeight: 900, color: THEME.textMain, marginTop: '2px' }}>Qwen3.8-27B</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>245K Local · $0</div>
        </div>

        {/* 4. M3 Editing */}
        <div style={{ position: 'absolute', left: '460px', top: '42px', width: '120px', background: '#FFFFFF', border: `1.5px solid ${activeStage === 'M3' ? THEME.orange : THEME.border}`, borderRadius: '10px', padding: '10px', boxShadow: activeStage === 'M3' ? THEME.shadowElevated : THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '9px', fontWeight: 800, color: THEME.orange }}>M3 EDITING</div>
          <div style={{ fontSize: '12px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>The Scalpel</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>LibCST + Gate</div>
        </div>

        {/* 5. Docker Sandbox */}
        <div style={{ position: 'absolute', left: '620px', top: '42px', width: '130px', background: '#FFFFFF', border: `1.5px solid ${activeStage === 'DOCKER' ? THEME.teal : THEME.border}`, borderRadius: '10px', padding: '10px', boxShadow: activeStage === 'DOCKER' ? THEME.shadowElevated : THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '9px', fontWeight: 800, color: THEME.teal }}>EXECUTION</div>
          <div style={{ fontSize: '12px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>Docker Sandbox</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>Pytest · 4GB cgroups</div>
        </div>

        {/* 6. M4 Trace Repair (Tier 2 Loop) */}
        <div style={{ position: 'absolute', left: '620px', top: '185px', width: '130px', background: '#FFFFFF', border: `1.5px solid ${activeStage === 'M4' ? THEME.gold : THEME.border}`, borderRadius: '10px', padding: '10px', boxShadow: activeStage === 'M4' ? THEME.shadowElevated : THEME.shadowSubtle, textAlign: 'center' }}>
          <div style={{ fontSize: '9px', fontWeight: 800, color: THEME.gold }}>M4 REPAIR</div>
          <div style={{ fontSize: '12px', fontWeight: 800, color: THEME.textMain, marginTop: '2px' }}>The Mechanic</div>
          <div style={{ fontSize: '9px', color: THEME.textMuted, marginTop: '2px' }}>Traceback-to-AST</div>
        </div>

        {/* Live Status Callout at Bottom Left */}
        <div style={{ position: 'absolute', left: '16px', bottom: '16px', background: '#FFFFFF', border: `1px solid ${THEME.border}`, borderRadius: '8px', padding: '6px 14px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: THEME.emerald }} />
          <span style={{ fontSize: '11px', fontWeight: 700, color: THEME.textMain }}>
            Active Conduit: {activeStage} · Low-latency AST round-trip
          </span>
        </div>
      </div>
    </div>
  );
};
