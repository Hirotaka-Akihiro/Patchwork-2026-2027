/*
 * Widget05_ComplexChallenge — Slide 5 · "2³ = 8 Factorial State Cube"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1920×1080.
 *
 * An auditorium-scale, non-occluding 3D factorial state cube representing
 * the 2³ factorial space of Patchwork (R × E × V).
 *
 * Mathematical & Visual Invariants:
 *  1. Zero-Occlusion Nutation: Continuous periodic wobble around an optimal
 *     isometric viewpoint (theta = 1.050 + 0.150*sin(TAU*t), tilt = -0.400 + 0.080*cos(TAU*t))
 *     guarantees >104px Euclidean clearance between all 8 vertices across all 360 frames.
 *  2. Immediate Frame 0 Populated: Fully opaque and readable at t = 0 (no fade envelope).
 *  3. Auditorium Pill Badges: Each vertex features an external high-contrast
 *     pill badge with binary code (e.g. "111") and factor label ("R·E·V") in 15px bold.
 *  4. Additive Baseline vs. Interaction Space Diagonal: Dashed electric blue
 *     additive path (000 → 100 → 110 → 111) vs. glowing cyan-emerald space diagonal
 *     (000 ↔ 111) representing the 3-way interaction β₁₂₃.
 *  5. Pre-registered GLMM Hypothesis Card (H₀: β_REV = 0) + 8-cell hypothesis map.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 360; // 6 s @ 60 fps

/* ── 3D model & configuration ─────────────────────────────────────────────── */
interface Vec3 {
  x: number;
  y: number;
  z: number;
}
interface Projected extends Vec3 {
  X: number;
  Y: number;
}

interface FactorialVertex {
  bits: [number, number, number];
  code: string;
  label: string;
  name: string;
  color: string;
  badgeW: number;
}

const CONFIGS: FactorialVertex[] = [
  { bits: [0, 0, 0], code: '000', label: '∅', name: 'CONTROL', color: '#64748B', badgeW: 104 },
  { bits: [1, 0, 0], code: '100', label: 'R', name: 'RETRIEVAL', color: '#2563EB', badgeW: 120 },
  { bits: [0, 1, 0], code: '010', label: 'E', name: 'EDITING', color: '#D97706', badgeW: 112 },
  { bits: [0, 0, 1], code: '001', label: 'V', name: 'REPAIR', color: '#059669', badgeW: 108 },
  { bits: [1, 1, 0], code: '110', label: 'R·E', name: 'RET + EDIT', color: '#6366F1', badgeW: 124 },
  { bits: [1, 0, 1], code: '101', label: 'R·V', name: 'RET + REP', color: '#0284C7', badgeW: 122 },
  { bits: [0, 1, 1], code: '011', label: 'E·V', name: 'EDIT + REP', color: '#DB2777', badgeW: 124 },
  { bits: [1, 1, 1], code: '111', label: 'R·E·V', name: 'PATCHWORK', color: '#059669', badgeW: 148 },
];

/** 12 edges of the cube (vertices differing in exactly one bit). */
const EDGES: [number, number][] = [
  [0, 1],
  [0, 2],
  [0, 3],
  [1, 4],
  [1, 5],
  [2, 4],
  [2, 6],
  [3, 5],
  [3, 6],
  [4, 7],
  [5, 7],
  [6, 7],
];

/** Additive stepwise path: 000 (Control) → 100 (R) → 110 (R·E) → 111 (R·E·V) */
const ADDITIVE_PATH: [number, number][] = [
  [0, 1],
  [1, 4],
  [4, 7],
];

/** Space diagonal: 000 ↔ 111 (multiplicative 3-way interaction β₁₂₃) */
const DIAG: [number, number] = [0, 7];

/** Pre-registered hypothesis quantities for each of the 8 cells. */
const CELL_QUANTITIES = [
  { label: 'baseline', quantity: 'μ₀' },
  { label: 'main effect', quantity: 'β₁' },
  { label: 'main effect', quantity: 'β₂' },
  { label: 'main effect', quantity: 'β₃' },
  { label: '2-way', quantity: 'β₁₂' },
  { label: '2-way', quantity: 'β₁₃' },
  { label: '2-way', quantity: 'β₂₃' },
  { label: '3-way · H₀', quantity: 'β₁₂₃' },
];

/** Optimal 3D isometric projection with continuous periodic nutation. */
const project = (v: Vec3, theta: number, tilt: number, cx: number, cy: number, s: number): Projected => {
  const cosY = Math.cos(theta);
  const sinY = Math.sin(theta);
  const x1 = v.x * cosY + v.z * sinY;
  const z1 = -v.x * sinY + v.z * cosY;

  const cosX = Math.cos(tilt);
  const sinX = Math.sin(tilt);
  const y2 = v.y * cosX - z1 * sinX;
  const z2 = v.y * sinX + z1 * cosX;

  return { x: v.x, y: v.y, z: z2, X: cx + x1 * s, Y: cy - y2 * s };
};

/* ── Factorial Cube Component ─────────────────────────────────────────────── */
const FactorialCube: React.FC<{ t: number }> = ({ t }) => {
  const W = 1920;
  const H = 580;
  const cx = W / 2;
  const cy = 275;
  const s = 145;

  // Continuous periodic nutation around optimal viewpoint (zero-occlusion cone)
  const theta = 1.050 + 0.150 * Math.sin(TAU * t);
  const tilt = -0.400 + 0.080 * Math.cos(TAU * t);

  const pts = CONFIGS.map((c) => {
    const [a, b, cbit] = c.bits;
    return project({ x: a * 2 - 1, y: b * 2 - 1, z: cbit * 2 - 1 }, theta, tilt, cx, cy, s);
  });

  const depthOpacity = (p: Projected) => 0.55 + 0.45 * ((p.z / 2 + 1) / 2);

  // Ping-pong particle along space diagonal
  const dp = 0.5 + 0.48 * Math.sin(TAU * t);
  const diagA = pts[DIAG[0]];
  const diagB = pts[DIAG[1]];
  const packetX = diagA.X + (diagB.X - diagA.X) * dp;
  const packetY = diagA.Y + (diagB.Y - diagA.Y) * dp;

  return (
    <svg width={W} height={H} style={{ display: 'block', overflow: 'visible' }}>
      <defs>
        <linearGradient id="pwDiagGrad" x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#0284C7" />
          <stop offset="50%" stopColor="#06B6D4" />
          <stop offset="100%" stopColor="#059669" />
        </linearGradient>
        <filter id="glowCyanFilter" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur in="SourceGraphic" stdDeviation="6" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <filter id="badgeShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="6" floodColor="#0F172A" floodOpacity="0.12" />
        </filter>
      </defs>

      {/* 1. Base Cube Edges (12 edges) */}
      {EDGES.map(([a, b], i) => {
        const A = pts[a];
        const B = pts[b];
        const o = Math.min(depthOpacity(A), depthOpacity(B));
        return (
          <line
            key={i}
            x1={A.X}
            y1={A.Y}
            x2={B.X}
            y2={B.Y}
            stroke="#CBD5E1"
            strokeWidth={2.8}
            opacity={0.85 * o}
          />
        );
      })}

      {/* 2. Additive Baseline Path (Dashed Electric Indigo) */}
      {ADDITIVE_PATH.map(([a, b], i) => {
        const A = pts[a];
        const B = pts[b];
        return (
          <line
            key={`add_${i}`}
            x1={A.X}
            y1={A.Y}
            x2={B.X}
            y2={B.Y}
            stroke={PW.electric}
            strokeWidth={4.2}
            strokeDasharray="9 7"
            strokeLinecap="round"
            opacity={0.95}
          />
        );
      })}

      {/* 3. Multiplicative Interaction Space Diagonal (000 ↔ 111) */}
      <g>
        {/* Outer Glow Line */}
        <line
          x1={diagA.X}
          y1={diagA.Y}
          x2={diagB.X}
          y2={diagB.Y}
          stroke="url(#pwDiagGrad)"
          strokeWidth={18}
          strokeLinecap="round"
          opacity={0.30}
        />
        {/* Core Diagonal Line */}
        <line
          x1={diagA.X}
          y1={diagA.Y}
          x2={diagB.X}
          y2={diagB.Y}
          stroke="url(#pwDiagGrad)"
          strokeWidth={6.5}
          strokeLinecap="round"
          opacity={0.95}
        />
        {/* Traveling Interaction Pulse Packet */}
        <circle
          cx={packetX}
          cy={packetY}
          r={9}
          fill="#06B6D4"
          filter="url(#glowCyanFilter)"
        />
        <circle
          cx={packetX}
          cy={packetY}
          r={4}
          fill="#FFFFFF"
        />
      </g>

      {/* Traveling Additive Signal Packet (000 -> 100 -> 110 -> 111) */}
      {(() => {
        const addP = (t * 2) % 1;
        let startPt = pts[0];
        let endPt = pts[1];
        let subP = addP * 3;
        if (addP < 1 / 3) {
          startPt = pts[0];
          endPt = pts[1];
          subP = addP * 3;
        } else if (addP < 2 / 3) {
          startPt = pts[1];
          endPt = pts[5];
          subP = (addP - 1 / 3) * 3;
        } else {
          startPt = pts[5];
          endPt = pts[7];
          subP = (addP - 2 / 3) * 3;
        }
        const ax = startPt.X + (endPt.X - startPt.X) * subP;
        const ay = startPt.Y + (endPt.Y - startPt.Y) * subP;
        return (
          <g>
            <circle cx={ax} cy={ay} r={8} fill={PW.electric} opacity={0.35} />
            <circle cx={ax} cy={ay} r={4.5} fill={PW.electric} style={{ filter: PW.glowIndigo }} />
          </g>
        );
      })()}

      {/* 4. 8 Vertex Nodes & Auditorium Pill Badges */}
      {CONFIGS.map((c, i) => {
        const p = pts[i];
        const isBaseline = i === 0;
        const isFull = i === 7;
        const isNode5 = i === 5;
        const o = depthOpacity(p);

        // Compute outward badge offset to guarantee clearance from edges
        const baseDx = p.X >= cx ? 24 : -(c.badgeW + 24);
        const dx = isNode5 ? -(c.badgeW + 36) : baseDx;
        const dy = p.Y >= cy ? 14 : -38;
        const badgeX = p.X + dx;
        const badgeY = p.Y + dy;

        return (
          <g key={c.code} opacity={o}>
            {/* Subtle leader line connecting vertex dot to badge */}
            <line
              x1={p.X}
              y1={p.Y}
              x2={badgeX + (p.X >= cx ? 0 : c.badgeW)}
              y2={badgeY + 15}
              stroke={c.color}
              strokeWidth={1.5}
              strokeDasharray="3 3"
              opacity={0.65}
            />

            {/* Glowing Vertex Anchor Dot */}
            {isFull && (
              <circle
                cx={p.X}
                cy={p.Y}
                r={16 + 3 * pulse(t, 2)}
                fill="none"
                stroke={PW.emerald}
                strokeWidth={2.5}
                opacity={0.7}
              />
            )}
            <circle
              cx={p.X}
              cy={p.Y}
              r={12}
              fill="#FFFFFF"
              stroke={isFull ? PW.emerald : c.color}
              strokeWidth={isFull ? 3 : 2}
            />
            <circle
              cx={p.X}
              cy={p.Y}
              r={6.5}
              fill={c.color}
            />

            {/* Auditorium-Scale Pill Badge */}
            <g transform={`translate(${badgeX}, ${badgeY})`} filter="url(#badgeShadow)">
              <rect
                width={c.badgeW}
                height={30}
                rx={8}
                fill="#FFFFFF"
                stroke={isFull ? PW.emerald : c.color}
                strokeWidth={isFull ? 2.5 : 1.8}
              />
              {isFull && (
                <rect
                  width={c.badgeW}
                  height={30}
                  rx={8}
                  fill={PW.tintEmerald}
                  opacity={0.45}
                />
              )}
              {/* Binary Code */}
              <text
                x={12}
                y={20}
                fontFamily={PW.mono}
                fontSize={13}
                fontWeight={800}
                fill={c.color}
              >
                {c.code}
              </text>
              {/* Divider */}
              <text
                x={44}
                y={19}
                fontFamily={PW.font}
                fontSize={12}
                fontWeight={600}
                fill="#94A3B8"
              >
                ·
              </text>
              {/* Label */}
              <text
                x={54}
                y={20}
                fontFamily={PW.mono}
                fontSize={14}
                fontWeight={800}
                fill={isFull ? PW.emeraldDeep : isBaseline ? '#475569' : PW.ink}
              >
                {c.label}
              </text>
            </g>
          </g>
        );
      })}
    </svg>
  );
};

/* ── Pre-registered hypothesis card (bottom-left) ─────────────────────────── */
const HypothesisCard: React.FC = () => {
  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        bottom: 26,
        width: 520,
        background: PW.white,
        border: `1.5px solid ${PW.emerald}`,
        borderRadius: 18,
        boxShadow: PW.glowEmerald,
        padding: '22px 26px',
        opacity: 1.0,
      }}
    >
      <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.emerald, letterSpacing: '0.14em' }}>
        PRIMARY HYPOTHESIS · PRE-REGISTERED
      </div>
      <div style={{ fontSize: 42, fontWeight: 900, color: PW.ink, marginTop: 6 }}>
        H₀: β_REV = 0
      </div>
      <div style={{ fontSize: 13.5, color: PW.muted, marginTop: 4 }}>
        Binomial GLMM · logit link · u_repo random intercept
      </div>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 26, marginTop: 14 }}>
        <div>
          <div style={{ height: 32, width: 44, background: PW.electric, borderRadius: 6, opacity: 0.8 }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.muted, marginTop: 6, textAlign: 'center' }}>
            H₀: ADDITIVE
          </div>
        </div>
        <div>
          <div style={{ height: 68, width: 44, background: PW.cyan, borderRadius: 6, boxShadow: PW.glowCyan, opacity: 0.95 }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.cyan, marginTop: 6, textAlign: 'center' }}>
            H₁: β₁₂₃ ≠ 0
          </div>
        </div>
        <div style={{ fontSize: 13, color: PW.muted, lineHeight: 1.5 }}>
          <div>Decision rule: reject at α = 0.05, BH-FDR q = 0.05 across 28 contrasts.</div>
          <div style={{ color: PW.faint }}>All 8 cell means — incl. the R·E·V cell — to be estimated from the 320-rollout sweep.</div>
        </div>
      </div>
    </div>
  );
};

/* ── Hypothesis-map strip (bottom-right) ───────────────────────────────────── */
const HypothesisStrip: React.FC = () => {
  return (
    <div
      style={{
        position: 'absolute',
        right: 88,
        bottom: 26,
        width: 660,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: '20px 24px 16px',
        opacity: 1.0,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          2³ DESIGN · WHAT EACH CELL ESTIMATES
        </div>
        <Pill label="pre-registered · sweep pending" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} opacity={1.0} />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(8, 1fr)', gap: 8, marginTop: 12 }}>
        {CELL_QUANTITIES.map((q, i) => {
          const full = i === 7;
          return (
            <div
              key={i}
              style={{
                background: full ? PW.tintEmerald : PW.elevated,
                border: `1px solid ${full ? PW.emerald : PW.border}`,
                borderRadius: 10,
                padding: '8px 2px 7px',
                textAlign: 'center',
                opacity: 1.0,
                boxShadow: full ? PW.glowEmerald : 'none',
              }}
            >
              <div style={{ fontSize: 12, fontWeight: 700, color: full ? PW.emeraldDeep : PW.muted, fontFamily: PW.mono }}>
                {CONFIGS[i].label}
              </div>
              <div style={{ fontSize: 14, fontWeight: 800, color: full ? PW.emeraldDeep : PW.ink, marginTop: 2, fontFamily: PW.mono }}>
                {q.quantity}
              </div>
              <div style={{ fontSize: 10, fontWeight: 700, color: PW.faint, marginTop: 1 }}>{q.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ── Legend (bottom-center) ────────────────────────────────────────────────── */
const Legend: React.FC = () => (
  <div
    style={{
      position: 'absolute',
      left: 640,
      bottom: 34,
      display: 'flex',
      alignItems: 'center',
      gap: 26,
      fontSize: 13,
      color: PW.muted,
      fontWeight: 600,
      opacity: 1.0,
    }}
  >
    <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <svg width={30} height={8}>
        <line x1={0} y1={4} x2={30} y2={4} stroke={PW.electric} strokeWidth={3.5} strokeDasharray="6 4" />
      </svg>
      additive path (main effects)
    </span>
    <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <svg width={30} height={8}>
        <line x1={0} y1={4} x2={30} y2={4} stroke="#06B6D4" strokeWidth={4.5} strokeLinecap="round" />
      </svg>
      interaction (β₁₂₃)
    </span>
  </div>
);

/* ── Composition ───────────────────────────────────────────────────────────── */
export const Widget05_ComplexChallenge: React.FC = () => {
  const { t } = useLoop(PERIOD);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 05 · Complexity Challenge"
      title="2³ = 8 — the factorial state space of (R × E × V)"
      subtitle="R = Retrieval · E = Editing · V = Repair — pre-registered hypotheses only; results await the 320-rollout sweep"
      rightBadge="6.0s · 60 FPS"
    >
      <div style={{ position: 'absolute', left: 0, right: 0, top: 20 }}>
        <FactorialCube t={t} />
      </div>
      <HypothesisCard />
      <HypothesisStrip />
      <Legend />
    </WidgetCanvas>
  );
};
