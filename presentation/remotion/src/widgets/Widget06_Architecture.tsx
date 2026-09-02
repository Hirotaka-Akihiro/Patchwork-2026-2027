/*
 * Widget06_Architecture — Slide 6 · "The Patchwork Modular Architecture"
 *
 * 360 frames (6.0 s @ 60 fps) · 1200 × 1000 · 100% seamless loop.
 *
 * ICONIC BALANCED 4 × 2 ARCHITECTURAL GRID (ZERO DEAD SPACE):
 * - Top Tier (Forward Pipeline, L → R):
 *     [ ISSUE INTAKE ] → [ M1 RETRIEVAL ] → [ M2 LOCAL POLICY ] → [ M3 AST SURGERY ]
 * - Bottom Tier (Closed-Loop Verification & Repair, R → L):
 *     [ VERIFIED COMMIT ] ← [ M5 HARNESS ] ← [ M4 TRACE REPAIR ] ← [ DOCKER SANDBOX ]
 * - Vertical Closed-Loop Feedback Conduit: M4 loops directly UP into M2 in the same column!
 * - Large 240 × 165 px architectural cards with 18px bold titles and 14px mono specs.
 * - Dynamic failure (Ruby) and pass (Emerald) event states.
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

const c01 = clamp01;
const eIn = easeInOutSine;
const eOut = easeOutExpo;

const win = (t: number, a: number, b: number, f = 0.02): number =>
  eIn(c01((t - a) / f)) * (1 - eIn(c01((t - (b - f)) / f)));

const activity = (t: number): number => win(t, 0.02, 0.985, 0.03);

interface Phase {
  name: string;
  short: string;
  color: string;
  start: number;
  end: number;
  cap: string;
  log: string;
}

const PHASES: Phase[] = [
  {
    name: 'FORWARD SYNTHESIS',
    short: '1 · SYNTHESIS',
    color: PW.blue,
    start: 0.0,
    end: 0.3,
    cap: 'Forward Synthesis: Slicing SWE-bench #402 → M1 retrieval → M2 Qwen policy → M3 LibCST edit',
    log: 'FORWARD PIPELINE: Issue #402 → Tree-sitter CodeKG (1.2s) → Qwen-27B diff → LibCST AST validated',
  },
  {
    name: 'SANDBOX EXECUTION',
    short: '2 · VERIFY / FAIL',
    color: PW.ruby,
    start: 0.3,
    end: 0.55,
    cap: 'Sandbox Verification: Patch enters Docker (4GB cgroups) → Pytest FAIL: AssertionError 15.00 != 15.002',
    log: 'DOCKER SANDBOX: pytest executed in 740ms → FAIL: AssertionError at tax_service.py:91',
  },
  {
    name: 'CLOSED LOOPBACK REPAIR',
    short: '3 · LOOPBACK REPAIR',
    color: PW.amber,
    start: 0.55,
    end: 0.8,
    cap: 'Closed-Loop Repair: M4 isolates failure frame → routes feedback UP to M2 for targeted re-synthesis',
    log: 'TRACEBACK REPAIR: tax_service.py:91 mapped to CodeKG node → M2 re-synthesizes float rounding fix',
  },
  {
    name: 'VERIFIED PASS & COMMIT',
    short: '4 · PASS & COMMIT',
    color: PW.emerald,
    start: 0.8,
    end: 1.0,
    cap: 'Verified Pass: Re-evaluated in Docker → 14/14 PASS → M5 logs Condition 111 → Atomic Git Commit',
    log: 'FACTORIAL HARNESS: 14/14 tests pass → Condition 111 (R·E·V) logged to SQLite → Git commit emitted',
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
  { id: 'ISSUE', col: 0, row: 0, badge: 'IN', sub: 'ISSUE INTAKE', title: 'SWE-bench #402', tech: 'Defect Specification', color: '#64748B' },
  { id: 'M1', col: 1, row: 0, badge: 'M1', sub: 'RETRIEVAL', title: 'CodeKG Subgraph', tech: 'Tree-sitter · PPR top-15', color: PW.blue },
  { id: 'M2', col: 2, row: 0, badge: 'M2', sub: 'INFERENCE', title: 'Local Policy Model', tech: 'Qwen-27B · 245K Context', color: PW.indigo },
  { id: 'M3', col: 3, row: 0, badge: 'M3', sub: 'AST SURGERY', title: 'LibCST Scalpel', tech: 'Lossless AST · Compile Gate', color: PW.cyan },

  // Bottom Row (Tier 2: Verification, Repair & Harness, Right to Left)
  { id: 'DOCKER', col: 3, row: 1, badge: 'SBX', sub: 'VERIFICATION', title: 'Docker Sandbox', tech: '4GB Cgroups · Pytest Gate', color: PW.emerald },
  { id: 'M4', col: 2, row: 1, badge: 'M4', sub: 'SELF-REPAIR', title: 'Traceback Repair', tech: 'Stack Frame → CodeKG Map', color: PW.amber },
  { id: 'M5', col: 1, row: 1, badge: 'M5', sub: 'HARNESS', title: 'Factorial Harness', tech: '2³ Orchestrator · SQLite', color: PW.violet },
  { id: 'COMMIT', col: 0, row: 1, badge: 'GIT', sub: 'OUTPUT', title: 'Verified Commit', tech: 'Atomic Patch · Clean Tree', color: PW.emerald },
];

const COL_X = [60, 340, 620, 900];
const ROW_Y = [160, 480];
const NODE_W = 240;
const NODE_H = 170;

const getNodeCenter = (def: NodeDef): { x: number; y: number } => ({
  x: COL_X[def.col] + NODE_W / 2,
  y: ROW_Y[def.row] + NODE_H / 2,
});

export const Widget06_Architecture: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const t = (frame % PERIOD) / PERIOD;

  const phase = t < 0.3 ? 0 : t < 0.55 ? 1 : t < 0.8 ? 2 : 3;
  const P = PHASES[phase];
  const act = activity(t);

  // Packet animation along route
  // Phase 1: ISSUE (0,0) → M1 (1,0) → M2 (2,0) → M3 (3,0)
  // Phase 2: M3 (3,0) → DOCKER (3,1) → M4 (2,1)
  // Phase 3: M4 (2,1) → M2 (2,0) [UP] → M3 (3,0) → DOCKER (3,1)
  // Phase 4: DOCKER (3,1) → M5 (1,1) → COMMIT (0,1)
  let packetX = 0;
  let packetY = 0;
  let activeNodeId = 'ISSUE';

  if (phase === 0) {
    const prog = (t - 0.0) / 0.3;
    if (prog < 0.33) {
      const p = prog / 0.33;
      packetX = COL_X[0] + NODE_W / 2 + p * (COL_X[1] - COL_X[0]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'ISSUE' : 'M1';
    } else if (prog < 0.66) {
      const p = (prog - 0.33) / 0.33;
      packetX = COL_X[1] + NODE_W / 2 + p * (COL_X[2] - COL_X[1]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'M1' : 'M2';
    } else {
      const p = (prog - 0.66) / 0.34;
      packetX = COL_X[2] + NODE_W / 2 + p * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'M2' : 'M3';
    }
  } else if (phase === 1) {
    const prog = (t - 0.3) / 0.25;
    if (prog < 0.5) {
      const p = prog / 0.5;
      packetX = COL_X[3] + NODE_W / 2;
      packetY = ROW_Y[0] + NODE_H / 2 + p * (ROW_Y[1] - ROW_Y[0]);
      activeNodeId = p < 0.5 ? 'M3' : 'DOCKER';
    } else {
      const p = (prog - 0.5) / 0.5;
      packetX = COL_X[3] + NODE_W / 2 - p * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'DOCKER' : 'M4';
    }
  } else if (phase === 2) {
    const prog = (t - 0.55) / 0.25;
    if (prog < 0.4) {
      const p = prog / 0.4;
      packetX = COL_X[2] + NODE_W / 2;
      packetY = ROW_Y[1] + NODE_H / 2 - p * (ROW_Y[1] - ROW_Y[0]); // Up from M4 to M2!
      activeNodeId = p < 0.5 ? 'M4' : 'M2';
    } else if (prog < 0.7) {
      const p = (prog - 0.4) / 0.3;
      packetX = COL_X[2] + NODE_W / 2 + p * (COL_X[3] - COL_X[2]);
      packetY = ROW_Y[0] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'M2' : 'M3';
    } else {
      const p = (prog - 0.7) / 0.3;
      packetX = COL_X[3] + NODE_W / 2;
      packetY = ROW_Y[0] + NODE_H / 2 + p * (ROW_Y[1] - ROW_Y[0]);
      activeNodeId = p < 0.5 ? 'M3' : 'DOCKER';
    }
  } else {
    const prog = (t - 0.8) / 0.2;
    if (prog < 0.5) {
      const p = prog / 0.5;
      packetX = COL_X[3] + NODE_W / 2 - p * (COL_X[3] - COL_X[1]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'DOCKER' : 'M5';
    } else {
      const p = (prog - 0.5) / 0.5;
      packetX = COL_X[1] + NODE_W / 2 - p * (COL_X[1] - COL_X[0]);
      packetY = ROW_Y[1] + NODE_H / 2;
      activeNodeId = p < 0.5 ? 'M5' : 'COMMIT';
    }
  }

  return (
    <WidgetCanvas
      t={t}
      title="The Patchwork Modular Architecture: Two Tiers, Five Modules"
      badge="Autonomous Closed-Loop Pipeline"
      badgeColor={PW.indigo}
    >
      <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
        {/* ── TOP PHASE PROGRESS BAR ─────────────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 36,
            right: 36,
            top: 14,
            display: 'grid',
            gridTemplateColumns: 'repeat(4, 1fr)',
            gap: 12,
            zIndex: 10,
          }}
        >
          {PHASES.map((p, i) => {
            const isCur = i === phase;
            const isDone = i < phase;
            return (
              <div
                key={p.name}
                style={{
                  background: isCur ? p.color : isDone ? PW.white : PW.elevated,
                  border: `1.5px solid ${isCur ? p.color : isDone ? PW.border : PW.border}`,
                  borderRadius: 10,
                  padding: '8px 12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  boxShadow: isCur ? `0 4px 14px ${p.color}44` : 'none',
                  transition: 'all 0.15s ease',
                }}
              >
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 900,
                    fontFamily: PW.mono,
                    color: isCur ? PW.white : isDone ? p.color : PW.muted,
                  }}
                >
                  0{i + 1}
                </span>
                <span
                  style={{
                    fontSize: 13,
                    fontWeight: 800,
                    color: isCur ? PW.white : isDone ? PW.ink : PW.muted,
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                  }}
                >
                  {p.name}
                </span>
              </div>
            );
          })}
        </div>

        {/* ── CONDUIT NETWORK SVG (BACKGROUND) ───────────────────────────── */}
        <svg
          width={1200}
          height={720}
          style={{ position: 'absolute', top: 0, left: 0, pointerEvents: 'none' }}
        >
          <defs>
            <marker id="arrow-blue" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
              <path d="M 0 0 L 8 4 L 0 8 z" fill={PW.blue} />
            </marker>
            <marker id="arrow-amber" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
              <path d="M 0 0 L 8 4 L 0 8 z" fill={PW.amber} />
            </marker>
            <marker id="arrow-emerald" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
              <path d="M 0 0 L 8 4 L 0 8 z" fill={PW.emerald} />
            </marker>
          </defs>

          {/* Tier 1 Horizontal Conduit: Col 0 → Col 1 → Col 2 → Col 3 */}
          <line
            x1={COL_X[0] + NODE_W}
            y1={ROW_Y[0] + NODE_H / 2}
            x2={COL_X[3]}
            y2={ROW_Y[0] + NODE_H / 2}
            stroke={PW.border}
            strokeWidth={3}
            strokeDasharray="6 6"
          />

          {/* Forward Drop: M3 (Col 3, Row 0) ↓ DOCKER (Col 3, Row 1) */}
          <line
            x1={COL_X[3] + NODE_W / 2}
            y1={ROW_Y[0] + NODE_H}
            x2={COL_X[3] + NODE_W / 2}
            y2={ROW_Y[1]}
            stroke={PW.border}
            strokeWidth={3}
            strokeDasharray="6 6"
          />

          {/* Failure Feed: DOCKER (Col 3, Row 1) ← M4 (Col 2, Row 1) */}
          <line
            x1={COL_X[3]}
            y1={ROW_Y[1] + NODE_H / 2}
            x2={COL_X[2] + NODE_W}
            y2={ROW_Y[1] + NODE_H / 2}
            stroke={phase >= 1 ? PW.ruby : PW.border}
            strokeWidth={3}
            strokeDasharray={phase >= 1 ? 'none' : '6 6'}
          />

          {/* ── HERO LOOPBACK CONDUIT: M4 (Col 2, Row 1) ↑ M2 (Col 2, Row 0) ── */}
          <g opacity={phase === 2 ? 1.0 : 0.45}>
            <line
              x1={COL_X[2] + NODE_W / 2}
              y1={ROW_Y[1]}
              x2={COL_X[2] + NODE_W / 2}
              y2={ROW_Y[0] + NODE_H}
              stroke={PW.amber}
              strokeWidth={phase === 2 ? 4 : 2.5}
              strokeDasharray={phase === 2 ? '8 6' : '4 4'}
              strokeDashoffset={-frame * 3}
            />
            {/* Illuminated loopback badge in center */}
            <g transform={`translate(${COL_X[2] + NODE_W / 2 - 80}, ${ROW_Y[0] + NODE_H + 35})`}>
              <rect
                x={0}
                y={0}
                width={160}
                height={32}
                rx={16}
                fill={PW.white}
                stroke={PW.amber}
                strokeWidth={2}
                filter="drop-shadow(0 4px 10px rgba(217,119,6,0.22))"
              />
              <text x={80} y={20} textAnchor="middle" fontSize={11.5} fontWeight={900} fill={PW.amber} fontFamily={PW.mono}>
                ↺ SELF-REPAIR LOOP
              </text>
            </g>
          </g>

          {/* Verified Pass Conduit: DOCKER (Col 3, Row 1) ← M5 (Col 1, Row 1) ← COMMIT (Col 0, Row 1) */}
          <line
            x1={COL_X[2]}
            y1={ROW_Y[1] + NODE_H / 2}
            x2={COL_X[0] + NODE_W}
            y2={ROW_Y[1] + NODE_H / 2}
            stroke={phase === 3 ? PW.emerald : PW.border}
            strokeWidth={3}
            strokeDasharray={phase === 3 ? 'none' : '6 6'}
          />

          {/* Moving Energy Packet (Hero) */}
          {act > 0.05 && (
            <g transform={`translate(${packetX}, ${packetY})`}>
              <circle r={14} fill={P.color} opacity={0.25} />
              <circle r={9} fill={PW.white} stroke={P.color} strokeWidth={3} filter="drop-shadow(0 0 10px rgba(79,70,229,0.6))" />
            </g>
          )}
        </svg>

        {/* ── 4 × 2 BALANCED ARCHITECTURAL NODES ─────────────────────────── */}
        {NODES_DEF.map((node) => {
          const isTarget = node.id === activeNodeId;
          const x = COL_X[node.col];
          const y = ROW_Y[node.row];

          // Dynamic status overlays
          const isDockerFail = node.id === 'DOCKER' && phase === 1;
          const isDockerPass = node.id === 'DOCKER' && phase === 3;
          const isM4Active = node.id === 'M4' && phase === 2;
          const isCommitActive = node.id === 'COMMIT' && phase === 3;

          const cardBorder = isDockerFail
            ? PW.ruby
            : isDockerPass || isCommitActive
            ? PW.emerald
            : isM4Active
            ? PW.amber
            : isTarget
            ? node.color
            : PW.border;

          return (
            <div
              key={node.id}
              style={{
                position: 'absolute',
                left: x,
                top: y,
                width: NODE_W,
                height: NODE_H,
                background: PW.white,
                border: `${isTarget || isDockerFail || isDockerPass || isM4Active ? 2.5 : 1.5}px solid ${cardBorder}`,
                borderRadius: 16,
                boxShadow: isTarget ? `0 8px 24px ${node.color}33` : PW.shadowCard,
                padding: '14px 16px',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                transition: 'all 0.15s ease',
              }}
            >
              {/* Node Header Row */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 900,
                    fontFamily: PW.mono,
                    color: PW.white,
                    background: node.color,
                    padding: '3px 10px',
                    borderRadius: 6,
                  }}
                >
                  {node.badge}
                </span>
                <span style={{ fontSize: 11, fontWeight: 800, color: PW.muted, letterSpacing: '0.05em' }}>
                  {node.sub}
                </span>
              </div>

              {/* Node Content */}
              <div>
                <div style={{ fontSize: 18, fontWeight: 900, color: PW.ink, marginBottom: 4 }}>
                  {node.title}
                </div>
                <div style={{ fontSize: 13, fontWeight: 700, color: PW.ink2, fontFamily: PW.mono }}>
                  {node.tech}
                </div>
              </div>

              {/* Node Footer State Pill */}
              <div
                style={{
                  background: isDockerFail
                    ? PW.tintRuby
                    : isDockerPass
                    ? PW.tintEmerald
                    : isM4Active
                    ? PW.tintAmber
                    : isTarget
                    ? `${node.color}15`
                    : PW.inset,
                  borderRadius: 8,
                  padding: '5px 10px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                }}
              >
                <span
                  style={{
                    fontSize: 11.5,
                    fontWeight: 800,
                    color: isDockerFail
                      ? PW.ruby
                      : isDockerPass
                      ? PW.emeraldDeep
                      : isM4Active
                      ? PW.amber
                      : isTarget
                      ? node.color
                      : PW.muted,
                  }}
                >
                  {isDockerFail && '⚠ PYTEST ASSERT FAIL'}
                  {isDockerPass && '✓ 14/14 PASS VERIFIED'}
                  {isM4Active && '↺ RE-PROMPT LOCAL M2'}
                  {isCommitActive && '✓ ATOMIC COMMIT'}
                  {!isDockerFail && !isDockerPass && !isM4Active && !isCommitActive && (isTarget ? 'PROCESSING' : 'READY')}
                </span>
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: 4,
                    background: isDockerFail
                      ? PW.ruby
                      : isDockerPass
                      ? PW.emerald
                      : isM4Active
                      ? PW.amber
                      : isTarget
                      ? node.color
                      : PW.muted,
                  }}
                />
              </div>
            </div>
          );
        })}

        {/* ── BOTTOM LIVE EXECUTION TELEMETRY & CONSOLE ──────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 36,
            right: 36,
            bottom: 20,
            background: PW.elevated,
            border: `1.5px solid ${PW.border}`,
            borderRadius: 16,
            padding: '14px 24px',
            boxShadow: PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span
                style={{
                  width: 10,
                  height: 10,
                  borderRadius: 5,
                  background: P.color,
                  boxShadow: `0 0 10px ${P.color}`,
                }}
              />
              <span style={{ fontSize: 13, fontWeight: 900, fontFamily: PW.mono, color: P.color }}>
                LIVE RUNTIME TELEMETRY
              </span>
            </div>
            <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, fontFamily: PW.mono }}>
              SWE-BENCH PRO ISSUE #402 · REPO: TAX-CORE
            </span>
          </div>

          <div
            style={{
              fontSize: 15.5,
              fontWeight: 800,
              color: PW.ink,
              fontFamily: PW.mono,
              background: PW.white,
              border: `1px solid ${PW.border}`,
              borderRadius: 10,
              padding: '10px 16px',
            }}
          >
            {P.log}
          </div>
        </div>
      </div>
    </WidgetCanvas>
  );
};
