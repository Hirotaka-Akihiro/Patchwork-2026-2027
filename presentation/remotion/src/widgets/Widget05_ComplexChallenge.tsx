/*
 * Widget05_ComplexChallenge — Slide 5 · "2³ = 8 Factorial State Cube"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1920×1080.
 *
 * An elegant rotating 3D cube whose 8 vertices are the 2³ configurations of
 * the factorial treatment (R, E, V). The cube performs exactly ONE full
 * 360° revolution per loop, so the final frame is bit-identical to frame 0.
 *
 *  - Dashed indigo path  ∅ → R → R·E → R·E·V  : additive (linear) baseline.
 *  - Glowing cyan→indigo space diagonal ∅ ↔ R·E·V : the non-linear
 *    interaction; a packet ping-pongs along it (sin phase ⇒ periodic).
 *  - β₁₂₃ synergy callout + 8-cell means strip.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  countTo,
  loopEnvelope,
  prog,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 360; // 6 s @ 60 fps

/* ── 3D model ──────────────────────────────────────────────────────────────── */
interface Vec3 {
  x: number;
  y: number;
  z: number;
}
interface Projected extends Vec3 {
  X: number;
  Y: number;
}

const CONFIGS: { bits: [number, number, number]; label: string }[] = [
  { bits: [0, 0, 0], label: '∅' },
  { bits: [1, 0, 0], label: 'R' },
  { bits: [0, 1, 0], label: 'E' },
  { bits: [0, 0, 1], label: 'V' },
  { bits: [1, 1, 0], label: 'R·E' },
  { bits: [1, 0, 1], label: 'R·V' },
  { bits: [0, 1, 1], label: 'E·V' },
  { bits: [1, 1, 1], label: 'R·E·V' },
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

/**
 * Hypothesis map for the 2³ design — WHAT each cell's mean is used to
 * estimate (pre-registered quantities only; no post-hoc values are shown).
 */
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

const project = (v: Vec3, theta: number, cx: number, cy: number, s: number): Projected => {
  const cosY = Math.cos(theta);
  const sinY = Math.sin(theta);
  const x1 = v.x * cosY + v.z * sinY;
  const z1 = -v.x * sinY + v.z * cosY;
  const tilt = -0.42; // fixed isometric tilt (~ -24°)
  const cosX = Math.cos(tilt);
  const sinX = Math.sin(tilt);
  const y2 = v.y * cosX - z1 * sinX;
  const z2 = v.y * sinX + z1 * cosX;
  return { x: v.x, y: v.y, z: z2, X: cx + x1 * s, Y: cy - y2 * s };
};

/* ── The cube ──────────────────────────────────────────────────────────────── */
const FactorialCube: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const W = 1920;
  const H = 560;
  const cx = W / 2;
  const cy = H / 2;
  const s = 150;

  // One full revolution per loop ⇒ identical orientation at t = 0 and t = 1.
  const theta = TAU * t + Math.PI / 4;

  const pts = CONFIGS.map((c) => {
    const [a, b, cbit] = c.bits;
    return project({ x: a * 2 - 1, y: b * 2 - 1, z: cbit * 2 - 1 }, theta, cx, cy, s);
  });

  const depthOpacity = (p: Projected) => 0.45 + 0.55 * ((p.z / 2 + 1) / 2);
  const depthScale = (p: Projected) => 0.8 + 0.2 * ((p.z / 2 + 1) / 2);

  const additive: [number, number][] = [
    [0, 1],
    [1, 4],
    [4, 7],
  ];
  const diag: [number, number] = [0, 7];

  // packet ping-pong along the space diagonal (sin ⇒ periodic)
  const dp = 0.5 + 0.45 * Math.sin(TAU * t);

  return (
    <svg width={W} height={H} style={{ display: 'block', opacity: env }}>
      <defs>
        <linearGradient id="pwDiag" x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor={PW.cyan} />
          <stop offset="100%" stopColor={PW.electric} />
        </linearGradient>
      </defs>

      {/* base edges */}
      {EDGES.map(([a, b], i) => {
        const A = pts[a];
        const B = pts[b];
        const o = Math.min(depthOpacity(A), depthOpacity(B)) * 0.8;
        return (
          <line key={i} x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke={PW.borderCard} strokeWidth={3.5} opacity={o} />
        );
      })}

      {/* additive (linear baseline) path — dashed */}
      {additive.map(([a, b], i) => {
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
            stroke={PW.electric}
            strokeWidth={2.5}
            strokeDasharray="7 7"
            strokeLinecap="round"
            opacity={0.85 * o}
          />
        );
      })}

      {/* multiplicative interaction — space diagonal ∅ ↔ R·E·V */}
      {(() => {
        const A = pts[diag[0]];
        const B = pts[diag[1]];
        const o = (depthOpacity(A) + depthOpacity(B)) / 2;
        const px = A.X + (B.X - A.X) * dp;
        const py = A.Y + (B.Y - A.Y) * dp;
        return (
          <g>
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={6} strokeLinecap="round" opacity={0.95 * o} />
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={16} strokeLinecap="round" opacity={0.25 * o} />
            <circle cx={px} cy={py} r={7} fill={PW.cyan} style={{ filter: PW.glowCyan }} />
          </g>
        );
      })()}

      {/* vertex dots + labels */}
      {CONFIGS.map((c, i) => {
        const p = pts[i];
        const isBaseline = i === 0;
        const isFull = i === 7;
        const r = 10 * depthScale(p);
        return (
          <g key={i} opacity={0.45 + 0.55 * depthScale(p)}>
            {isFull ? (
              <circle cx={p.X} cy={p.Y} r={r + 6 + 3 * pulse(t, 2)} fill="none" stroke={PW.emerald} strokeWidth={2} opacity={0.65} />
            ) : null}
            <circle
              cx={p.X}
              cy={p.Y}
              r={r}
              fill={isFull ? PW.tintEmerald : isBaseline ? PW.inset : PW.white}
              stroke={isFull ? PW.emerald : isBaseline ? PW.borderCard : PW.electric}
              strokeWidth={2}
            />
            <text
              x={p.X}
              y={p.Y + 4.5}
              textAnchor="middle"
              fontSize={isFull ? 13 : 12}
              fontWeight={800}
              fontFamily={PW.mono}
              fill={isFull ? PW.emeraldDeep : isBaseline ? PW.muted : PW.ink2}
            >
              {c.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

/* ── Pre-registered hypothesis card (bottom-left) ─────────────────────────── */
const HypothesisCard: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const reveal = prog(t, 0.2, 0.3);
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
        opacity: env * prog(t, 0.1, 0.18),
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
          <div style={{ height: 32, width: 44, background: PW.electric, opacity: 0.5 * reveal + 0.3, borderRadius: 6 }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.muted, marginTop: 6, textAlign: 'center' }}>
            H₀: ADDITIVE
          </div>
        </div>
        <div>
          <div style={{ height: 68, width: 44, background: PW.cyan, borderRadius: 6, boxShadow: PW.glowCyan, opacity: 0.35 + 0.65 * reveal }} />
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
const HypothesisStrip: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const lit = prog(t, 0.2, 0.3);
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
        opacity: env * prog(t, 0.14, 0.22),
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          2³ DESIGN · WHAT EACH CELL ESTIMATES
        </div>
        <Pill label="pre-registered · sweep pending" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} opacity={lit} />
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
                opacity: lit,
                transform: `translateY(${(1 - prog(t, 0.2 + i * 0.02, 0.2 + i * 0.02 + 0.05)) * 8}px)`,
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
const Legend: React.FC<{ t: number; env: number }> = ({ t, env }) => (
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
      opacity: env * prog(t, 0.16, 0.24),
    }}
  >
    <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <svg width={30} height={8}>
        <line x1={0} y1={4} x2={30} y2={4} stroke={PW.electric} strokeWidth={2.5} strokeDasharray="5 4" />
      </svg>
      additive path
    </span>
    <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <svg width={30} height={8}>
        <line x1={0} y1={4} x2={30} y2={4} stroke={PW.cyan} strokeWidth={4} strokeLinecap="round" />
      </svg>
      interaction (β₁₂₃)
    </span>
  </div>
);

/* ── Composition ───────────────────────────────────────────────────────────── */
export const Widget05_ComplexChallenge: React.FC = () => {
  const { t } = useLoop(PERIOD);
  const env = loopEnvelope(t, 0.04, 0.04);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 05 · Complexity Challenge"
      title="2³ = 8 — the factorial state space of (R × E × V)"
      subtitle="R = Retrieval · E = Editing · V = Repair — pre-registered hypotheses only; results await the 320-rollout sweep"
      rightBadge="6.0s · 60 FPS"
    >
      <div style={{ position: 'absolute', left: 0, right: 0, top: 20 }}>
        <FactorialCube t={t} env={env} />
      </div>
      <HypothesisCard t={t} env={env} />
      <HypothesisStrip t={t} env={env} />
      <Legend t={t} env={env} />
    </WidgetCanvas>
  );
};
