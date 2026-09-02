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
 *  - M2 (Local Inference) is a toggleable arm: the bypass switch cycles
 *    ENABLED → BYPASSED → ENABLED, revealing a dashed detour arc around the
 *    node. M4 (Sandbox Gate) is LOCKED ON — the one arm you never bypass.
 *  - A stratified run counter wraps 01→320 exactly once per loop.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  loopEnvelope,
  prog,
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
const NODE_R = 30;

/* ── small geometric icon glyphs ──────────────────────────────────────────── */
const Icon: React.FC<{ m: Module }> = ({ m }) => {
  const c = m.color;
  switch (m.id) {
    case 'M1': // little tree
      return (
        <svg width={28} height={28} viewBox="0 0 28 28">
          <line x1={14} y1={5} x2={7} y2={13} stroke={c} strokeWidth={2} />
          <line x1={14} y1={5} x2={21} y2={13} stroke={c} strokeWidth={2} />
          <line x1={14} y1={5} x2={14} y2={23} stroke={c} strokeWidth={2} />
          <circle cx={14} cy={4} r={3.5} fill={c} />
          <circle cx={7} cy={15} r={3} fill={c} opacity={0.8} />
          <circle cx={21} cy={15} r={3} fill={c} opacity={0.8} />
          <circle cx={14} cy={24} r={3} fill={c} opacity={0.8} />
        </svg>
      );
    case 'M2': // chip
      return (
        <svg width={28} height={28} viewBox="0 0 28 28">
          <rect x={7} y={7} width={14} height={14} rx={2.5} fill="none" stroke={c} strokeWidth={2} />
          {[10, 14, 18].map((x) => (
            <g key={x} stroke={c} strokeWidth={2} strokeLinecap="round">
              <line x1={x} y1={2} x2={x} y2={7} />
              <line x1={x} y1={21} x2={x} y2={26} />
              <line x1={2} y1={x} x2={7} y2={x} />
              <line x1={21} y1={x} x2={26} y2={x} />
            </g>
          ))}
          <rect x={11} y={11} width={6} height={6} fill={c} />
        </svg>
      );
    case 'M3':
      return (
        <span style={{ fontFamily: PW.mono, fontSize: 19, fontWeight: 700, color: c }}>
          {`{ }`}
        </span>
      );
    case 'M4': // shield
      return (
        <svg width={28} height={28} viewBox="0 0 28 28">
          <path d="M14 2 L24 6 V14 C24 20 19 24.5 14 26 C9 24.5 4 20 4 14 V6 Z" fill="none" stroke={c} strokeWidth={2} />
          <path d="M9.5 13.5 L13 17 L19 10.5" fill="none" stroke={c} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    default: // M5 bell curve
      return (
        <svg width={28} height={28} viewBox="0 0 28 28">
          <line x1={2} y1={22} x2={26} y2={22} stroke={c} strokeWidth={2} opacity={0.5} />
          <path d="M2 22 C7 22 9 5 14 5 C19 5 21 22 26 22" fill="none" stroke={c} strokeWidth={2.4} strokeLinecap="round" />
        </svg>
      );
  }
};

/* ── toggle switch (animated) ──────────────────────────────────────────────── */
interface ToggleProps {
  /** 1 = knob at right (enabled/locked); 0 = knob at left (bypassed). */
  value: number;
  onColor: string;
  offColor: string;
  label: string;
  stateA: string; // shown when value→1
  stateB: string; // shown when value→0
}
const Toggle: React.FC<ToggleProps> = ({ value, onColor, offColor, label, stateA, stateB }) => {
  const knobX = 6 + (1 - value) * 22;
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
      <span style={{ fontSize: 11, fontWeight: 800, color: PW.faint, letterSpacing: '0.14em' }}>{label}</span>
      <div
        style={{
          position: 'relative',
          width: 46,
          height: 24,
          borderRadius: 12,
          background: PW.inset,
          border: `1px solid ${PW.border}`,
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 0,
            borderRadius: 12,
            background: offColor,
            opacity: value * 0.25,
          }}
        />
        <div
          style={{
            position: 'absolute',
            inset: 0,
            borderRadius: 12,
            background: onColor,
            opacity: (1 - value) * 0.25,
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 2.5,
            left: knobX,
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
const ConduitLayer: React.FC<{ t: number; env: number; bypassM2: number }> = ({ t, env, bypassM2 }) => {
  const segs = [0, 1, 2, 3].map((i) => {
    const a = MODULES[i];
    const b = MODULES[i + 1];
    return { i, x1: a.x + NODE_R + 10, x2: b.x - NODE_R - 10, colorA: a.color, colorB: b.color };
  });

  return (
    <svg width={1920} height={330} style={{ position: 'absolute', left: 0, top: 30, opacity: env }}>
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
          <line x1={s.x1} y1={NODE_Y} x2={s.x2} y2={NODE_Y} stroke={`url(#pwSeg${s.i})`} strokeWidth={2.5} strokeLinecap="round" opacity={0.9} />
        </g>
      ))}

      {/* traveling packets — 2 per segment, 2 traversals per loop (periodic) */}
      {segs.map((s) =>
        [0, 1].map((j) => {
          const p = (2 * t + s.i * 0.35 + j * 0.5) % 1;
          const x = s.x1 + (s.x2 - s.x1) * p;
          return (
            <g key={`${s.i}-${j}`}>
              <circle cx={x} cy={NODE_Y} r={9} fill={PW.cyan} opacity={0.18} />
              <circle cx={x} cy={NODE_Y} r={5} fill={PW.cyan} style={{ filter: PW.glowCyan }} />
            </g>
          );
        }),
      )}

      {/* M2 bypass detour arc (dashed amber) */}
      <path
        d={`M ${MODULES[1].x - 130} ${NODE_Y} C ${MODULES[1].x - 110} ${NODE_Y - 92}, ${MODULES[1].x + 110} ${NODE_Y - 92}, ${MODULES[1].x + 130} ${NODE_Y}`}
        fill="none"
        stroke={PW.amber}
        strokeWidth={3}
        strokeDasharray="8 7"
        strokeLinecap="round"
        opacity={0.9 * bypassM2}
      />
      {bypassM2 > 0.05 ? (
        <text
          x={MODULES[1].x}
          y={NODE_Y - 72}
          textAnchor="middle"
          fontSize={13}
          fontWeight={800}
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
            <circle cx={m.x} cy={NODE_Y} r={NODE_R + 5 + 4 * wave} fill="none" stroke={m.color} strokeWidth={1.5} opacity={0.25 + 0.4 * wave} />
            <circle cx={m.x} cy={NODE_Y} r={NODE_R} fill={PW.white} stroke={m.color} strokeWidth={3} style={{ filter: `drop-shadow(0 3px 8px rgba(15,23,42,0.10))` }} />
            <text x={m.x} y={NODE_Y + 6} textAnchor="middle" fontSize={18} fontWeight={900} fill={m.color}>
              {m.id}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

/* ── Module cards ──────────────────────────────────────────────────────────── */
const ModuleCard: React.FC<{
  m: Module;
  t: number;
  env: number;
  toggle: 'bypass' | 'locked' | null;
  bypassValue: number;
}> = ({ m, t, env, toggle, bypassValue }) => {
  const pop = prog(t, 0.06 + MODULES.findIndex((x) => x.id === m.id) * 0.03, 0.06 + MODULES.findIndex((x) => x.id === m.id) * 0.03 + 0.08);
  const dim = m.id === 'M2' ? 1 - 0.5 * bypassValue : 1;

  return (
    <div
      style={{
        position: 'absolute',
        left: m.x - 150,
        top: 300,
        width: 300,
        height: 320,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: '22px 24px',
        boxSizing: 'border-box',
        opacity: env * pop * dim,
        transform: `translateY(${(1 - pop) * 14}px)`,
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
          <div style={{ fontSize: 21, fontWeight: 800, color: PW.ink, marginTop: 1 }}>{m.name}</div>
        </div>
      </div>

      <div style={{ marginTop: 16, fontSize: 15.5, color: PW.ink2, fontWeight: 600, lineHeight: 1.6 }}>
        <div>· {m.sub1}</div>
        <div>· {m.sub2}</div>
      </div>

      <div style={{ height: 1, background: PW.border, margin: '16px 0 14px' }} />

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
  const env = loopEnvelope(t, 0.04, 0.04);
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
      <ConduitLayer t={t} env={env} bypassM2={bypassM2} />

      {/* run counter */}
      <div
        style={{
          position: 'absolute',
          right: 88,
          top: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          opacity: env,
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
          env={env}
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
          opacity: env * prog(t, 0.2, 0.3),
        }}
      >
        <span style={{ fontSize: 16.5, color: PW.ink2, fontWeight: 700 }}>
          Every module is a standalone arm — same 27B local model, independent GLMM / ANOVA analysis.
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: 20, fontSize: 12.5, fontWeight: 700, color: PW.muted }}>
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
          opacity: env * bypassM2,
          transform: `scale(${0.8 + 0.2 * bypassM2})`,
        }}
      >
        <Pill label="M2 off → M1 output feeds M3 directly" color={PW.amberDeep} tint={PW.tintAmber} border={PW.amber} size={12.5} />
      </div>
    </WidgetCanvas>
  );
};
