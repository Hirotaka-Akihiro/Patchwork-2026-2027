/*
 * Widget06_Architecture — Slide 6 · "M1–M5 Modular Architecture Flow"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1920×1080.
 *
 *  M1 Structural Retrieval → M2 Local Inference → M3 CST Edit →
 *  M4 Sandbox Gate → M5 GLMM/ANOVA
 *
 *  - Glowing conduits carry cyan packets (2 integer traversals per loop ⇒
 *    identical packet layout at t = 0 and t = 1).
 *  - A traveling sine wave lights each node in sequence (periodic).
 *  - M2 (Local Inference) is a toggleable arm: cycles ENABLED → BYPASSED → ENABLED,
 *    revealing a dashed detour arc around the node.
 *  - M4 (Sandbox Gate) is LOCKED ON — the one arm you never bypass.
 *  - Stratified run counter wraps 01→320 per loop.
 *
 * Zero-Blank Invariant: Fully populated at t = 0 (env = 1.0) with seamless periodic loops.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  pulse,
  toggleState,
  useLoop,
} from './widgetKit';

const PERIOD = 360; // 6 s @ 60 fps

interface Module {
  id: string;
  name: string;
  color: string;
  tint: string;
  sub1: string;
  sub2: string;
  x: number;
}

const MODULES: Module[] = [
  {
    id: 'M1',
    name: 'Structural Retrieval',
    color: PW.electric,
    tint: PW.tintIndigo,
    sub1: 'Tree-sitter AST · 1.2 s / 100k LOC',
    sub2: 'Personalized PageRank → top-15 subgraph',
    x: 240,
  },
  {
    id: 'M2',
    name: 'Local Inference',
    color: PW.blue,
    tint: PW.tintCyan,
    sub1: 'Qwen 3.8-27B local · 245K ctx',
    sub2: 'zero API calls · $0 / run',
    x: 600,
  },
  {
    id: 'M3',
    name: 'CST Edit',
    color: PW.cyan,
    tint: PW.tintCyan,
    sub1: 'LibCST lossless rewrite',
    sub2: 'compile gate before apply',
    x: 960,
  },
  {
    id: 'M4',
    name: 'Sandbox Gate',
    color: PW.emerald,
    tint: PW.tintEmerald,
    sub1: 'Docker + hidden Pytest suite',
    sub2: '4 GB cgroups · net --none',
    x: 1320,
  },
  {
    id: 'M5',
    name: 'GLMM / ANOVA',
    color: PW.violet,
    tint: PW.tintViolet,
    sub1: '2³ factorial · 320 stratified runs',
    sub2: 'β₁₂₃ interaction · H₀: β = 0',
    x: 1680,
  },
];

const NODE_Y = 150;
const NODE_R = 28;

/* ── Vector icons for the 5 modules ───────────────────────────────────────── */
const Icon: React.FC<{ m: Module }> = ({ m }) => {
  switch (m.id) {
    case 'M1':
      return (
        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={m.color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <circle cx={18} cy={5} r={3} />
          <circle cx={6} cy={12} r={3} />
          <circle cx={18} cy={19} r={3} />
          <line x1={8.59} y1={13.51} x2={15.42} y2={17.49} />
          <line x1={15.41} y1={6.51} x2={8.59} y2={10.49} />
        </svg>
      );
    case 'M2':
      return (
        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={m.color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <rect x={4} y={4} width={16} height={16} rx={2} />
          <rect x={9} y={9} width={6} height={6} />
          <line x1={9} y1={1} x2={9} y2={4} />
          <line x1={15} y1={1} x2={15} y2={4} />
          <line x1={9} y1={20} x2={9} y2={23} />
          <line x1={15} y1={20} x2={15} y2={23} />
          <line x1={20} y1={9} x2={23} y2={9} />
          <line x1={20} y1={15} x2={23} y2={15} />
          <line x1={1} y1={9} x2={4} y2={9} />
          <line x1={1} y1={15} x2={4} y2={15} />
        </svg>
      );
    case 'M3':
      return (
        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={m.color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <polyline points="16 18 22 12 16 6" />
          <polyline points="8 6 2 12 8 18" />
        </svg>
      );
    case 'M4':
      return (
        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={m.color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <polyline points="9 12 11 14 15 10" />
        </svg>
      );
    case 'M5':
      return (
        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={m.color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M18 20V10" />
          <path d="M12 20V4" />
          <path d="M6 20v-6" />
        </svg>
      );
    default:
      return null;
  }
};

/* ── Toggle component ─────────────────────────────────────────────────────── */
const Toggle: React.FC<{
  value: number;
  onColor: string;
  offColor: string;
  label: string;
  stateA: string;
  stateB: string;
}> = ({ value, onColor, offColor, label, stateA, stateB }) => {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
      <span style={{ fontSize: 11, fontWeight: 800, color: PW.faint, letterSpacing: '0.14em' }}>{label}</span>
      <div
        style={{
          position: 'relative',
          width: 46,
          height: 24,
          borderRadius: 12,
          background: value > 0.5 ? PW.tintEmerald : PW.tintAmber,
          border: `1px solid ${value > 0.5 ? onColor : offColor}44`,
          transition: 'background 0.2s ease',
        }}
      >
        <div
          style={{
            position: 'absolute',
            top: 2.5,
            left: value > 0.5 ? 25 : 3,
            width: 17,
            height: 17,
            borderRadius: 999,
            background: value > 0.5 ? onColor : offColor,
            border: '2px solid #FFFFFF',
            boxShadow: '0 1px 3px rgba(15,23,42,0.25)',
          }}
        />
      </div>
      <span
        style={{
          fontSize: 13,
          fontWeight: 800,
          color: value > 0.5 ? onColor : offColor,
          fontVariantNumeric: 'tabular-nums',
          width: 92,
          letterSpacing: '0.04em',
        }}
      >
        {value > 0.5 ? stateA : stateB}
      </span>
    </div>
  );
};

/* ── Conduit layer (SVG) ───────────────────────────────────────────────────── */
const ConduitLayer: React.FC<{ t: number; bypassM2: number }> = ({ t, bypassM2 }) => {
  const segs = [0, 1, 2, 3].map((i) => {
    const a = MODULES[i];
    const b = MODULES[i + 1];
    return { i, x1: a.x + NODE_R + 10, x2: b.x - NODE_R - 10, colorA: a.color, colorB: b.color };
  });

  return (
    <svg width={1920} height={330} style={{ position: 'absolute', left: 0, top: 30, opacity: 1.0 }}>
      <defs>
        {segs.map((s) => (
          <linearGradient key={s.i} id={`pwSeg${s.i}`} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor={s.colorA} />
            <stop offset="100%" stopColor={s.colorB} />
          </linearGradient>
        ))}
      </defs>

      {/* base conduits + active gradient strokes */}
      {segs.map((s) => (
        <g key={s.i}>
          <line x1={s.x1} y1={NODE_Y} x2={s.x2} y2={NODE_Y} stroke={PW.border} strokeWidth={6} strokeLinecap="round" />
          <line x1={s.x1} y1={NODE_Y} x2={s.x2} y2={NODE_Y} stroke={`url(#pwSeg${s.i})`} strokeWidth={2.8} strokeLinecap="round" opacity={0.9} />
        </g>
      ))}

      {/* traveling packets — 2 per segment, 2 traversals per loop (periodic) */}
      {segs.map((s) =>
        [0, 1].map((j) => {
          const p = (2 * t + s.i * 0.35 + j * 0.5) % 1;
          const x = s.x1 + (s.x2 - s.x1) * p;
          
          // Calculate y-coordinate: if passing M2 and M2 is bypassed, elevate along the bypass arc
          let y = NODE_Y;
          const arcX0 = MODULES[1].x - 130;
          const arcX1 = MODULES[1].x + 130;
          if (bypassM2 > 0.05 && x >= arcX0 && x <= arcX1) {
            const u = (x - arcX0) / (arcX1 - arcX0);
            y = NODE_Y - 4 * 78 * u * (1 - u) * bypassM2;
          }

          // Packet color: cyan during transit, emerald after passing M4 Sandbox Gate, ruby on occasional rejection
          let pktColor = PW.cyan;
          let pktGlow = PW.glowCyan;
          if (s.i === 3) {
            // Segment M4 -> M5: sandbox gate passed (emerald)
            const isFailing = j === 1 && t > 0.7 && t < 0.9;
            pktColor = isFailing ? PW.ruby : PW.emerald;
            pktGlow = isFailing ? PW.glowRuby : PW.glowEmerald;
          }

          return (
            <g key={`${s.i}-${j}`}>
              <circle cx={x} cy={y} r={9} fill={pktColor} opacity={0.2} />
              <circle cx={x} cy={y} r={5} fill={pktColor} style={{ filter: pktGlow }} />
            </g>
          );
        }),
      )}

      {/* M2 bypass detour arc (dashed amber) */}
      <path
        d={`M ${MODULES[1].x - 130} ${NODE_Y} C ${MODULES[1].x - 110} ${NODE_Y - 92}, ${MODULES[1].x + 110} ${NODE_Y - 92}, ${MODULES[1].x + 130} ${NODE_Y}`}
        fill="none"
        stroke={PW.amber}
        strokeWidth={3.5}
        strokeDasharray="8 7"
        strokeLinecap="round"
        opacity={0.95 * bypassM2}
      />
      {bypassM2 > 0.05 ? (
        <text
          x={MODULES[1].x}
          y={NODE_Y - 72}
          textAnchor="middle"
          fontSize={14}
          fontWeight={900}
          letterSpacing="2"
          fill={PW.amberDeep}
          opacity={bypassM2}
        >
          BYPASSED
        </text>
      ) : null}

      {/* nodes with traveling glow wave (integer cycles ⇒ periodic) */}
      {MODULES.map((m, i) => {
        const wave = 0.5 + 0.5 * Math.sin(TAU * (2 * t - i / 5));
        const dimmed = m.id === 'M2' ? 1 - 0.45 * bypassM2 : 1;
        return (
          <g key={m.id} opacity={dimmed}>
            <circle cx={m.x} cy={NODE_Y} r={NODE_R + 5 + 4 * wave} fill="none" stroke={m.color} strokeWidth={1.5} opacity={0.3 + 0.4 * wave} />
            <circle cx={m.x} cy={NODE_Y} r={NODE_R} fill={PW.white} stroke={m.color} strokeWidth={3} style={{ filter: `drop-shadow(0 3px 8px rgba(15,23,42,0.12))` }} />
            <text x={m.x} y={NODE_Y + 6} textAnchor="middle" fontSize={18} fontWeight={900} fill={m.color}>
              {m.id}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

/* ── Module Card ──────────────────────────────────────────────────────────── */
const ModuleCard: React.FC<{
  m: Module;
  t: number;
  toggle: 'bypass' | 'locked' | null;
  bypassValue: number;
}> = ({ m, t, toggle, bypassValue }) => {
  const dim = m.id === 'M2' ? 1 - 0.45 * bypassValue : 1;

  return (
    <div
      style={{
        position: 'absolute',
        left: m.x - 150,
        top: 300,
        width: 300,
        height: 330,
        background: PW.white,
        border: `1.5px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: '22px 24px',
        boxSizing: 'border-box',
        opacity: dim,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div
          style={{
            width: 44,
            height: 44,
            borderRadius: 12,
            background: m.tint,
            border: `1px solid ${m.color}33`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <Icon m={m} />
        </div>
        <div>
          <div style={{ fontSize: 13, fontWeight: 800, color: m.color, letterSpacing: '0.12em' }}>{m.id} MODULE</div>
          <div style={{ fontSize: 20, fontWeight: 800, color: PW.ink, marginTop: 1 }}>{m.name}</div>
        </div>
      </div>

      <div style={{ marginTop: 16, fontSize: 15.5, color: PW.ink2, fontWeight: 600, lineHeight: 1.6 }}>
        <div>· {m.sub1}</div>
        <div>· {m.sub2}</div>
      </div>

      <div style={{ height: 1, background: PW.border, margin: '18px 0 14px' }} />

      {toggle === 'bypass' ? (
        <Toggle
          value={1 - bypassValue}
          onColor={PW.emerald}
          offColor={PW.amber}
          label="ARM"
          stateA="ENABLED"
          stateB="BYPASSED"
        />
      ) : toggle === 'locked' ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ fontSize: 11, fontWeight: 800, color: PW.faint, letterSpacing: '0.14em' }}>GATE</span>
          <div
            style={{
              position: 'relative',
              width: 46,
              height: 24,
              borderRadius: 12,
              background: PW.tintEmerald,
              border: `1px solid ${PW.emerald}44`,
              boxShadow: `0 0 ${10 * (0.5 + 0.5 * pulse(t, 2, 0.25))}px rgba(5,150,105,0.35)`,
            }}
          >
            <div
              style={{
                position: 'absolute',
                top: 2.5,
                left: 25,
                width: 17,
                height: 17,
                borderRadius: 999,
                background: PW.emerald,
                border: '2px solid #FFFFFF',
              }}
            />
          </div>
          <span style={{ fontSize: 13, fontWeight: 800, color: PW.emerald, letterSpacing: '0.04em' }}>LOCKED ON</span>
        </div>
      ) : null}
    </div>
  );
};

/* ── Composition ───────────────────────────────────────────────────────────── */
export const Widget06_Architecture: React.FC = () => {
  const { t } = useLoop(PERIOD);
  // M2 arm toggles: enabled → bypass (0.38–0.44) → hold → re-enable (0.78–0.84)
  const bypassM2 = toggleState(t, 0.38, 0.44, 0.78, 0.84);
  const run = (Math.floor(t * 320) % 320) + 1;

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 06 · Architecture"
      title="M1 → M5: a conduit pipeline of independently toggleable arms"
      subtitle="one fixed Qwen 3.8-27B local model · every module can run, bypass, or be analyzed in isolation"
      rightBadge="6.0s · 60 FPS"
    >
      <ConduitLayer t={t} bypassM2={bypassM2} />

      {/* run counter */}
      <div
        style={{
          position: 'absolute',
          right: 88,
          top: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          opacity: 1.0,
        }}
      >
        <span style={{ fontSize: 11.5, fontWeight: 800, color: PW.faint, letterSpacing: '0.14em' }}>M5 HARNESS</span>
        <span
          style={{
            fontSize: 15,
            fontWeight: 800,
            color: PW.violet,
            background: PW.tintViolet,
            border: `1px solid ${PW.violet}55`,
            borderRadius: 999,
            padding: '4px 14px',
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          RUN {String(run).padStart(3, '0')} / 320
        </span>
      </div>

      {MODULES.map((m) => (
        <ModuleCard
          key={m.id}
          m={m}
          t={t}
          toggle={m.id === 'M2' ? 'bypass' : m.id === 'M4' ? 'locked' : null}
          bypassValue={bypassM2}
        />
      ))}

      {/* bottom legend strip */}
      <div
        style={{
          position: 'absolute',
          left: 88,
          right: 88,
          bottom: 44,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          opacity: 1.0,
        }}
      >
        <span style={{ fontSize: 16.5, color: PW.ink2, fontWeight: 700 }}>
          Every module is a standalone arm — same 27B local model, independent GLMM / ANOVA analysis.
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: 20, fontSize: 13, fontWeight: 700, color: PW.muted }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 8, height: 8, borderRadius: 999, background: PW.cyan, boxShadow: PW.glowCyan }} />
            data in flight
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 8, height: 8, borderRadius: 999, background: PW.emerald }} />
            gate passing
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 8, height: 8, borderRadius: 999, background: PW.ruby }} />
            gate failing
          </span>
        </span>
      </div>

      {/* bypass note (contextual, only visible while M2 is bypassed) */}
      <div
        style={{
          position: 'absolute',
          left: 450,
          top: 200,
          opacity: bypassM2,
          transform: `scale(${0.8 + 0.2 * bypassM2})`,
        }}
      >
        <Pill label="M2 off → M1 output feeds M3 directly" color={PW.amberDeep} tint={PW.tintAmber} border={PW.amber} size={13} />
      </div>
    </WidgetCanvas>
  );
};
