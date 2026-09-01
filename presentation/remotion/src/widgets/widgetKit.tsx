/*
 * widgetKit — shared kit for the four looping Remotion widgets (Turn 2.2a).
 *
 * Canonical tokens from docs/slide_design_system.md §6 (Executive Light).
 * Motion grammar: expo-out entries, sine pulses with INTEGER cycles per loop
 * (sin(2π(k·t + φ)) is identical at t=0 and t=1 → 100% periodic), and a
 * master loop envelope that is exactly 0 at t=0 and t=1, so the rendered
 * frame at the end of the loop is bit-identical to the first frame.
 */
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';

/* ── Design tokens (100% parity with slide_design_system.md §6) ─────────── */
export const PW = {
  bg: '#FFFFFF',
  elevated: '#F8FAFC',
  inset: '#F1F5F9',

  ink: '#0F172A',
  ink2: '#334155',
  muted: '#64748B',
  faint: '#94A3B8',

  border: '#E2E8F0',
  borderCard: '#CBD5E1',

  indigo: '#4F46E5',
  electric: '#6366F1',
  cyan: '#0EA5E9',
  blue: '#2563EB',
  violet: '#7C3AED',
  emerald: '#059669',
  emeraldDeep: '#047857',
  ruby: '#DC2626',
  rubyDeep: '#B91C1C',
  amber: '#D97706',
  amberDeep: '#B45309',

  tintIndigo: '#EEF2FF',
  tintEmerald: '#ECFDF5',
  tintRuby: '#FEF2F2',
  tintAmber: '#FFFBEB',
  tintCyan: '#E0F2FE',
  tintViolet: '#F5F3FF',

  white: '#FFFFFF',

  shadowCard: '0 6px 30px -3px rgba(15,23,42,0.06), 0 3px 9px -1.5px rgba(15,23,42,0.03)',
  shadowElevated: '0 18px 48px -6px rgba(15,23,42,0.08), 0 6px 18px -3px rgba(15,23,42,0.04)',
  glowIndigo: '0 0 21px rgba(99,102,241,0.40)',
  glowEmerald: '0 0 18px rgba(5,150,105,0.40)',
  glowCyan: '0 0 18px rgba(14,165,233,0.45)',
  glowRuby: '0 0 18px rgba(220,38,38,0.40)',
  glowAmber: '0 0 16px rgba(217,119,6,0.35)',

  font: "'Inter','Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif",
  mono: "'JetBrains Mono','Fira Code','SFMono-Regular',Consolas,monospace",
};

/* ── Math helpers (all pure & periodic-safe) ─────────────────────────────── */
export const TAU = Math.PI * 2;

export const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);

/** Expo-out — the master easing from the motion grammar (§5). */
export const easeOutExpo = (t: number): number => {
  const x = clamp01(t);
  if (x >= 1) return 1;
  return 1 - Math.pow(2, -10 * x);
};

export const easeInOutSine = (t: number): number =>
  -(Math.cos(Math.PI * clamp01(t)) - 1) / 2;

/** Eased progress of t in [a, b] → [0, 1]. */
export const prog = (t: number, a: number, b: number, ease = easeOutExpo): number =>
  ease(clamp01((t - a) / (b - a)));

/** Linear progress of t in [a, b] → [0, 1]. */
export const lerpProg = (t: number, a: number, b: number): number =>
  clamp01((t - a) / (b - a));

/**
 * Master loop envelope: 0 at t=0, smooth rise, hold, smooth fall, 0 at t=1.
 * Multiplying any one-shot animation by this makes the loop seamless: the
 * boundary frames are identical (static chrome only, orbit dot at same angle).
 */
export const loopEnvelope = (t: number, fadeIn = 0.05, fadeOut = 0.05): number => {
  if (t <= 0 || t >= 1) return 0;
  if (t < fadeIn) return easeInOutSine(t / fadeIn);
  if (t > 1 - fadeOut) return easeInOutSine((1 - t) / fadeOut);
  return 1;
};

/** Periodic pulse in [0,1]. Integer `cycles` ⇒ identical at t=0 and t=1. */
export const pulse = (t: number, cycles = 1, phase = 0): number =>
  0.5 + 0.5 * Math.sin(TAU * (cycles * t + phase));

/** 0/1 blink with integer cycles (for carets & dots). */
export const blink = (t: number, cycles = 3, phase = 0): number =>
  Math.sin(TAU * (cycles * t + phase)) > 0 ? 1 : 0;

/** Integer-valued counter from 0 to target over [a, b], held at target. */
export const countTo = (t: number, a: number, b: number, target: number, ease = easeOutExpo): number =>
  Math.round(ease(clamp01((t - a) / (b - a))) * target);

/**
 * Smooth toggle value in [0,1]: ramps a→b up, holds, c→d down, holds.
 * Because the ramp ends at exactly 0, the state at t=1 equals the state at t=0.
 */
export const toggleState = (
  t: number,
  onA: number,
  onB: number,
  offA: number,
  offB: number,
): number => {
  const v = easeInOutSine(clamp01((t - onA) / (onB - onA))) - easeInOutSine(clamp01((t - offA) / (offB - offA)));
  return clamp01(v);
};

/* ── Loop hook ───────────────────────────────────────────────────────────── */
export interface LoopState {
  /** Normalized loop phase 0..1 (wraps, so any multiple-of-period length loops). */
  t: number;
  frame: number;
  fps: number;
  seconds: number;
}

export const useLoop = (period: number): LoopState => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = (frame % period) / period;
  return { t, frame, fps, seconds: t * (period / fps) };
};

/* ── Shared canvas chrome (static ⇒ loop-safe) ───────────────────────────── */
export interface WidgetCanvasProps {
  /** Loop phase 0..1 — drives the orbit dot (full 360° per loop). */
  t: number;
  kicker: string;
  kickerColor?: string;
  title: string;
  subtitle?: string;
  rightBadge?: string;
  children?: React.ReactNode;
}

const cornerTick = (x: number, y: number, sx: number, sy: number): React.ReactNode => (
  <path
    d={`M ${x + 30 * sx} ${y} L ${x} ${y} L ${x} ${y + 30 * sy}`}
    fill="none"
    stroke={PW.border}
    strokeWidth={2}
  />
);

export const WidgetCanvas: React.FC<WidgetCanvasProps> = ({
  t,
  kicker,
  kickerColor,
  title,
  subtitle,
  rightBadge,
  children,
}) => {
  const angle = TAU * t - Math.PI / 2; // one full orbit per loop
  const dotX = 22 + 16 * Math.cos(angle);
  const dotY = 22 + 16 * Math.sin(angle);

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        position: 'relative',
        background: PW.bg,
        fontFamily: PW.font,
        overflow: 'hidden',
        boxSizing: 'border-box',
      }}
    >
      {/* Static dot-grid ground plane */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage: 'radial-gradient(circle, rgba(100,116,139,0.16) 1.1px, transparent 1.1px)',
          backgroundSize: '44px 44px',
          backgroundPosition: '22px 22px',
        }}
      />
      {/* Corner registration ticks */}
      <svg style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }} pointerEvents="none">
        {cornerTick(24, 24, 1, 1)}
        {cornerTick(1896, 24, -1, 1)}
        {cornerTick(24, 1056, 1, -1)}
        {cornerTick(1896, 1056, -1, -1)}
      </svg>

      {/* Header */}
      <div
        style={{
          position: 'absolute',
          top: 44,
          left: 88,
          right: 88,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
        }}
      >
        <div>
          <div
            style={{
              fontSize: 15,
              fontWeight: 800,
              letterSpacing: '0.18em',
              textTransform: 'uppercase',
              color: kickerColor ?? PW.electric,
            }}
          >
            {kicker}
          </div>
          <div
            style={{
              fontSize: 40,
              fontWeight: 800,
              color: PW.ink,
              marginTop: 6,
              letterSpacing: '-0.01em',
            }}
          >
            {title}
          </div>
          {subtitle ? (
            <div style={{ fontSize: 19, color: PW.muted, marginTop: 6 }}>{subtitle}</div>
          ) : null}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, paddingTop: 8 }}>
          {rightBadge ? (
            <span
              style={{
                fontSize: 13,
                fontWeight: 700,
                color: PW.muted,
                letterSpacing: '0.08em',
              }}
            >
              {rightBadge}
            </span>
          ) : null}
          <svg width={44} height={44} viewBox="0 0 44 44">
            <circle cx={22} cy={22} r={16} fill="none" stroke={PW.border} strokeWidth={2} />
            <circle cx={dotX} cy={dotY} r={3.6} fill={PW.electric} />
            <circle cx={22} cy={22} r={2} fill={PW.faint} />
          </svg>
        </div>
      </div>

      {/* Header hairline */}
      <div style={{ position: 'absolute', left: 88, right: 88, top: 124, height: 1, background: PW.border }} />

      {/* Stage */}
      <div style={{ position: 'absolute', left: 0, right: 0, top: 132, bottom: 46 }}>{children}</div>

      {/* Footer */}
      <div
        style={{
          position: 'absolute',
          left: 88,
          right: 88,
          bottom: 16,
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: 12.5,
          color: PW.faint,
          letterSpacing: '0.06em',
          fontWeight: 600,
        }}
      >
        <span>Patchwork · Executive Light · Loop Widget</span>
        <span>1920 × 1080 · 60 FPS · SEAMLESS LOOP</span>
      </div>
    </div>
  );
};

/* ── Small shared primitives ─────────────────────────────────────────────── */
export interface PillProps {
  label: string;
  color: string;
  tint: string;
  border: string;
  opacity?: number;
  size?: number;
  pop?: number; // 0..1 spring-like scale-in
}

/** Full-radius pill tag (§4 primitive). `pop` scales the tag in. */
export const Pill: React.FC<PillProps> = ({ label, color, tint, border, opacity = 1, size = 14, pop = 1 }) => (
  <span
    style={{
      display: 'inline-block',
      fontSize: size,
      fontWeight: 800,
      color,
      background: tint,
      border: `1px solid ${border}`,
      borderRadius: 999,
      padding: `${size * 0.42}px ${size * 0.9}px`,
      letterSpacing: '0.06em',
      textTransform: 'uppercase',
      opacity,
      transform: `scale(${0.6 + 0.4 * pop})`,
      whiteSpace: 'nowrap',
    }}
  >
    {label}
  </span>
);
