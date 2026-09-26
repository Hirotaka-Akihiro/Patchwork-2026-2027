/*
 * Widget06_Architecture — Slide 6 · "System Architecture and Research Objectives"
 *
 * 360 frames (6.0 s @ 60 fps) · 1200 × 1000 · 100% seamless loop.
 *
 * EXECUTIVE, ULTRA-LEGIBLE REDESIGN FOR 30-SECOND CLASSROOM PROJECTION:
 * - Clean 2-Tier Modular Grid (4 × 2):
 *     Tier 1 (Forward Pipeline, L → R):
 *       [ ISSUE INTAKE ] → [ M1 RETRIEVAL ] → [ M2 LOCAL POLICY ] → [ M3 AST SURGERY ]
 *     Tier 2 (Closed-Loop Verification & Repair, R → L):
 *       [ VERIFIED COMMIT ] ← [ M5 HARNESS ] ← [ M4 TRACE REPAIR ] ← [ DOCKER SANDBOX ]
 * - Prominent Vertical Closed-Loop Feedback Conduit: M4 loops directly UP into M2!
 * - Large 240 × 170 px architectural cards with 18px bold titles and high-contrast badges.
 * - Bold, prominent bottom state banner (20px bold) replacing microtext console logs.
 */
import React from 'react';
import {
  PW,
  WidgetCanvas,
  clamp01,
  easeInOutSine,
  easeOutExpo,
  useLoop,
} from './widgetKit';

const PERIOD = 360;

interface Phase {
  name: string;
  badge: string;
  color: string;
  start: number;
  end: number;
  stateText: string;
  statusTag: string;
}

const PHASES: Phase[] = [
  {
    name: 'FORWARD SYNTHESIS',
    badge: 'STAGE 1 · FORWARD PIPELINE',
    color: PW.blue,
    start: 0.0,
    end: 0.3,
    stateText: 'M1 CodeKG Retrieval → M2 Local Policy (Qwen-27B) → M3 AST Surgery',
    statusTag: 'SYNTHESIZING PATCH',
  },
  {
    name: 'SANDBOX VERIFICATION',
    badge: 'STAGE 2 · DOCKER VERIFY',
    color: PW.ruby,
    start: 0.3,
    end: 0.55,
    stateText: 'Docker Sandbox Execution (4GB Cgroups) → Pytest Failure Captured',
    statusTag: 'PYTEST ASSERTION FAIL',
  },
  {
    name: 'CLOSED LOOPBACK REPAIR',
    badge: 'STAGE 3 · SELF-REPAIR LOOP',
    color: PW.amber,
    start: 0.55,
    end: 0.8,
    stateText: 'M4 Maps Failure Frame to CodeKG Node → Direct Loopback to M2',
    statusTag: 'TARGETED RE-SYNTHESIS',
  },
  {
    name: 'VERIFIED COMMIT & LOG',
    badge: 'STAGE 4 · HARNESS & PASS',
    color: PW.emerald,
    start: 0.8,
    end: 1.0,
    stateText: 'Re-Evaluation Passes 100% Tests → M5 Logs Arm 111 → Atomic Git Commit',
    statusTag: 'VERIFIED REPAIR COMMITTED',
  },
];

interface NodeDef {
  id: string;
  col: number;
  row: number;
  badge: string;
  sub: string;
  title: string;
  tech: string;
  color: string;
}

const NODES_DEF: NodeDef[] = [
  // Top Row (Tier 1: Forward Pipeline, Left to Right)
  { id: 'ISSUE', col: 0, row: 0, badge: 'IN', sub: 'DEFECT INTAKE', title: 'SWE-bench Pro', tech: 'Task Specification', color: '#64748B' },
  { id: 'M1', col: 1, row: 0, badge: 'M1', sub: 'RETRIEVAL', title: 'CodeKG Graph', tech: 'Tree-sitter · PPR Top-15', color: PW.blue },
  { id: 'M2', col: 2, row: 0, badge: 'M2', sub: 'LOCAL POLICY', title: 'Qwen3.8-27B', tech: '245K Budget · $0 Cost', color: PW.indigo },
  { id: 'M3', col: 3, row: 0, badge: 'M3', sub: 'AST SURGERY', title: 'LibCST Scalpel', tech: 'Lossless · Compile Gate', color: PW.cyan },

  // Bottom Row (Tier 2: Verification & Repair, Right to Left)
  { id: 'DOCKER', col: 3, row: 1, badge: 'SBX', sub: 'VERIFICATION', title: 'Docker Sandbox', tech: '4GB Cgroups · 60s Watchdog', color: PW.ruby },
  { id: 'M4', col: 2, row: 1, badge: 'M4', sub: 'TRACE REPAIR', title: 'Traceback Repair', tech: 'Frame → Node Mapping', color: PW.amber },
  { id: 'M5', col: 1, row: 1, badge: 'M5', sub: 'FACTORIAL HARNESS', title: '8-Arm Harness', tech: '2³ Sweep · SQLite DB', color: PW.violet },
  { id: 'COMMIT', col: 0, row: 1, badge: 'GIT', sub: 'OUTPUT', title: 'Verified Commit', tech: 'Atomic Patch · Clean Tree', color: PW.emerald },
];

const COL_X = [60, 340, 620, 900];
const ROW_Y = [160, 480];
const NODE_W = 240;
const NODE_H = 175;

export const Widget06_Architecture: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const t = (frame % PERIOD) / PERIOD;

  const phaseIdx = t < 0.3 ? 0 : t < 0.55 ? 1 : t < 0.8 ? 2 : 3;
  const P = PHASES[phaseIdx];

  // Route packet calculations
  let packetX = COL_X[0] + NODE_W / 2;
  let packetY = ROW_Y[0] + NODE_H / 2;
  let activeNodeId = 'ISSUE';

  if (phaseIdx === 0) {
    const p = (t - 0.0) / 0.3;
    if (p < 0.33) {
      const u = p / 0.33;
      packetX = COL_X[0] + NODE_W / 2 + u * (COL_X[1] - COL_X[0]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'ISSUE' : 'M1';
    } else if (p < 0.66) {
      const u = (p - 0.33) / 0.33;
      packetX = COL_X[1] + NODE_W / 2 + u * (COL_X[2] - COL_X[1]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'M1' : 'M2';
    } else {
      const u = (p - 0.66) / 0.34;
      packetX = COL_X[2] + NODE_W / 2 + u * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'M2' : 'M3';
    }
  } else if (phaseIdx === 1) {
    const p = (t - 0.3) / 0.25;
    if (p < 0.5) {
      const u = p / 0.5;
      packetX = COL_X[3] + NODE_W / 2;
      packetY = ROW_Y[0] + NODE_H / 2 + u * (ROW_Y[1] - ROW_Y[0]);
      activeNodeId = u < 0.5 ? 'M3' : 'DOCKER';
    } else {
      const u = (p - 0.5) / 0.5;
      packetX = COL_X[3] + NODE_W / 2 - u * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'DOCKER' : 'M4';
    }
  } else if (phaseIdx === 2) {
    // Loopback up from M4 to M2, then forward to M3 and DOCKER
    const p = (t - 0.55) / 0.25;
    if (p < 0.5) {
      const u = p / 0.5;
      packetX = COL_X[2] + NODE_W / 2;
      packetY = ROW_Y[1] + NODE_H / 2 - u * (ROW_Y[1] - ROW_Y[0]);
      activeNodeId = u < 0.5 ? 'M4' : 'M2';
    } else {
      const u = (p - 0.5) / 0.5;
      packetX = COL_X[2] + NODE_W / 2 + u * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'M2' : 'M3';
    }
  } else {
    // Pass and commit: DOCKER -> M5 -> COMMIT
    const p = (t - 0.8) / 0.2;
    if (p < 0.5) {
      const u = p / 0.5;
      packetX = COL_X[2] + NODE_W / 2 - u * (COL_X[2] - COL_X[1]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'M4' : 'M5';
    } else {
      const u = (p - 0.5) / 0.5;
      packetX = COL_X[1] + NODE_W / 2 - u * (COL_X[1] - COL_X[0]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = u < 0.5 ? 'M5' : 'COMMIT';
    }
  }

  const packetPulse = Math.sin(frame * 0.2) * 0.3 + 0.7;

  return (
    <WidgetCanvas
      t={t}
      title="System Architecture: Two-Tier Closed-Loop Pipeline"
      badge="M1–M5 Modular Orchestration"
      badgeColor={PW.indigo}
    >
      <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
        
        {/* ── TOP STAGE SELECTOR ────────────────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 32,
            right: 32,
            top: 14,
            display: 'flex',
            gap: 12,
            zIndex: 10,
          }}
        >
          {PHASES.map((p, idx) => {
            const isActive = idx === phaseIdx;
            return (
              <div
                key={p.name}
                style={{
                  flex: 1,
                  background: isActive ? p.color : PW.white,
                  border: `2px solid ${isActive ? p.color : PW.border}`,
                  borderRadius: 12,
                  padding: '10px 14px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 10,
                  boxShadow: isActive ? `0 0 16px ${p.color}44` : 'none',
                  transition: 'all 0.2s',
                }}
              >
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 900,
                    fontFamily: PW.mono,
                    color: isActive ? PW.white : PW.muted,
                  }}
                >
                  0{idx + 1}
                </span>
                <span
                  style={{
                    fontSize: 13,
                    fontWeight: 800,
                    color: isActive ? PW.white : PW.ink,
                    letterSpacing: '0.02em',
                  }}
                >
                  {p.name}
                </span>
              </div>
            );
          })}
        </div>

        {/* ── SVG CONDUITS AND CONNECTING BEAMS ─────────────────────────── */}
        <svg
          width="1200"
          height="1000"
          style={{ position: 'absolute', left: 0, top: 0, pointerEvents: 'none' }}
        >
          <defs>
            <filter id="glowPacket" x="-50%" y="-50%" width="200%" height="200%">
              <feDropShadow dx="0" dy="0" stdDeviation="12" floodColor={P.color} floodOpacity="0.8" />
            </filter>
          </defs>

          {/* Tier 1 Forward Conduit: (col 0 -> 1 -> 2 -> 3) */}
          <line
            x1={COL_X[0] + NODE_W / 2}
            y1={ROW_Y[0] + NODE_H / 2}
            x2={COL_X[3] + NODE_W / 2}
            y2={ROW_Y[0] + NODE_H / 2}
            stroke={PW.border}
            strokeWidth={4}
            strokeDasharray="6 6"
          />

          {/* Vertical Step-down: M3 -> DOCKER */}
          <line
            x1={COL_X[3] + NODE_W / 2}
            y1={ROW_Y[0] + NODE_H / 2}
            x2={COL_X[3] + NODE_W / 2}
            y2={ROW_Y[1] + NODE_H / 2}
            stroke={PW.border}
            strokeWidth={4}
            strokeDasharray="6 6"
          />

          {/* Tier 2 Return Conduit: DOCKER -> M4 -> M5 -> COMMIT */}
          <line
            x1={COL_X[3] + NODE_W / 2}
            y1={ROW_Y[1] + NODE_H / 2}
            x2={COL_X[0] + NODE_W / 2}
            y2={ROW_Y[1] + NODE_H / 2}
            stroke={PW.border}
            strokeWidth={4}
            strokeDasharray="6 6"
          />

          {/* Vertical Closed-Loop Feedback: M4 (col 2, row 1) UP TO M2 (col 2, row 0) */}
          <line
            x1={COL_X[2] + NODE_W / 2}
            y1={ROW_Y[1] + NODE_H / 2}
            x2={COL_X[2] + NODE_W / 2}
            y2={ROW_Y[0] + NODE_H / 2}
            stroke={phaseIdx === 2 ? PW.amber : PW.border}
            strokeWidth={phaseIdx === 2 ? 5 : 3}
            strokeDasharray={phaseIdx === 2 ? 'none' : '6 6'}
          />

          {/* Pulsing Active Packet */}
          <circle
            cx={packetX}
            cy={packetY}
            r={16 * packetPulse}
            fill={P.color}
            stroke={PW.white}
            strokeWidth={4}
            filter="url(#glowPacket)"
          />
        </svg>

        {/* ── 8 ARCHITECTURAL NODE CARDS ────────────────────────────────── */}
        {NODES_DEF.map((n) => {
          const isActive = n.id === activeNodeId;
          const isLoopbackActive = phaseIdx === 2 && (n.id === 'M4' || n.id === 'M2');
          const borderColor = isActive || isLoopbackActive ? n.color : PW.border;

          return (
            <div
              key={n.id}
              style={{
                position: 'absolute',
                left: COL_X[n.col],
                top: ROW_Y[n.row],
                width: NODE_W,
                height: NODE_H,
                background: PW.white,
                border: `2.5px solid ${borderColor}`,
                borderRadius: 18,
                padding: '16px 18px',
                boxSizing: 'border-box',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                boxShadow: isActive ? `0 0 24px ${n.color}44` : PW.shadowCard,
                transform: isActive ? 'scale(1.03)' : 'scale(1)',
                transition: 'all 0.2s',
                zIndex: isActive ? 5 : 2,
              }}
            >
              {/* Card Top: Badge & Category */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 900,
                    fontFamily: PW.mono,
                    color: PW.white,
                    background: n.color,
                    padding: '4px 10px',
                    borderRadius: 8,
                  }}
                >
                  {n.badge}
                </span>
                <span style={{ fontSize: 11.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.04em' }}>
                  {n.sub}
                </span>
              </div>

              {/* Card Middle: Title */}
              <div>
                <div style={{ fontSize: 19, fontWeight: 900, color: PW.ink, lineHeight: 1.2 }}>
                  {n.title}
                </div>
                <div
                  style={{
                    fontSize: 13,
                    fontWeight: 700,
                    color: n.color,
                    fontFamily: PW.mono,
                    marginTop: 6,
                  }}
                >
                  {n.tech}
                </div>
              </div>

              {/* Card Bottom: State Pill */}
              <div
                style={{
                  background: isActive ? `${n.color}18` : PW.card,
                  border: `1px solid ${isActive ? n.color : PW.border}`,
                  borderRadius: 8,
                  padding: '5px 10px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <span style={{ fontSize: 11, fontWeight: 800, color: isActive ? n.color : PW.muted }}>
                  {isActive ? '▶ ACTIVE' : 'STANDBY'}
                </span>
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: 4,
                    background: isActive ? n.color : PW.muted,
                  }}
                />
              </div>
            </div>
          );
        })}

        {/* ── CENTRAL CLOSED-LOOP CALLOUT BADGE ──────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: COL_X[2] + NODE_W / 2 - 85,
            top: (ROW_Y[0] + NODE_H + ROW_Y[1]) / 2 - 18,
            width: 170,
            height: 36,
            borderRadius: 18,
            background: phaseIdx === 2 ? PW.amber : PW.white,
            border: `2px solid ${PW.amber}`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 8,
            boxShadow: phaseIdx === 2 ? `0 0 16px ${PW.amber}55` : 'none',
            zIndex: 6,
          }}
        >
          <span style={{ fontSize: 14, color: phaseIdx === 2 ? PW.white : PW.amber }}>↺</span>
          <span
            style={{
              fontSize: 12,
              fontWeight: 900,
              fontFamily: PW.mono,
              color: phaseIdx === 2 ? PW.white : PW.amber,
              letterSpacing: '0.04em',
            }}
          >
            CLOSED-LOOP REPAIR
          </span>
        </div>

        {/* ── BOTTOM PROMINENT STATE BANNER ──────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 32,
            right: 32,
            bottom: 24,
            background: PW.white,
            border: `2px solid ${P.color}`,
            borderRadius: 18,
            padding: '16px 28px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: `0 0 20px ${P.color}22`,
            zIndex: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <span
              style={{
                width: 14,
                height: 14,
                borderRadius: 7,
                background: P.color,
                boxShadow: `0 0 10px ${P.color}`,
              }}
            />
            <span style={{ fontSize: 17, fontWeight: 800, color: PW.ink }}>
              {P.stateText}
            </span>
          </div>

          <span
            style={{
              fontSize: 13.5,
              fontWeight: 900,
              fontFamily: PW.mono,
              color: P.color,
              background: `${P.color}15`,
              padding: '6px 16px',
              borderRadius: 999,
              border: `1.5px solid ${P.color}44`,
            }}
          >
            {P.statusTag}
          </span>
        </div>
      </div>
    </WidgetCanvas>
  );
};
