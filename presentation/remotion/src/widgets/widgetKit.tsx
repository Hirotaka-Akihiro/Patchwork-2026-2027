/*
 * widgetKit — shared design system tokens and primitives for Patchwork widgets.
 *
 * Designed for 1200 × 1000 (1.2000 aspect ratio) high-fidelity loop widgets.
 * Strict Zero-Clutter Invariant: No debug frames, no FPS watermarks, no corner ticks,
 * no duplicate slide titles. 100% purposeful domain visualization.
 */
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';

/* ── Design tokens ──────────────────────────────────────────────────────── */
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

  shadowCard: '0 4px 24px -2px rgba(15,23,42,0.06), 0 2px 8px -1px rgba(15,23,42,0.03)',
  shadowElevated: '0 12px 36px -4px rgba(15,23,42,0.08), 0 4px 12px -2px rgba(15,23,42,0.04)',
  glowIndigo: '0 0 21px rgba(99,102,241,0.35)',
  glowEmerald: '0 0 18px rgba(5,150,105,0.35)',
  glowCyan: '0 0 18px rgba(14,165,233,0.40)',
  glowRuby: '0 0 18px rgba(220,38,38,0.35)',
  glowAmber: '0 0 16px rgba(217,119,6,0.30)',

  font: "'Inter','Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif",
  mono: "'JetBrains Mono','Fira Code','SFMono-Regular',Consolas,monospace",
};

/* ── Math helpers ────────────────────────────────────────────────────────── */
export const TAU = Math.PI * 2;

export const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);

export const easeOutExpo = (t: number): number => {
  const x = clamp01(t);
  if (x >= 1) return 1;
  return 1 - Math.pow(2, -10 * x);
};

export const easeInOutSine = (t: number): number =>
  -(Math.cos(Math.PI * clamp01(t)) - 1) / 2;

export const prog = (t: number, a: number, b: number, ease = easeOutExpo): number =>
  ease(clamp01((t - a) / (b - a)));

export const lerpProg = (t: number, a: number, b: number): number =>
  clamp01((t - a) / (b - a));

export const pulse = (t: number, cycles = 1, phase = 0): number =>
  0.5 + 0.5 * Math.sin(TAU * (cycles * t + phase));

export const blink = (t: number, cycles = 3, phase = 0): number =>
  Math.sin(TAU * (cycles * t + phase)) > 0 ? 1 : 0;

export const countTo = (t: number, a: number, b: number, target: number, ease = easeOutExpo): number =>
  Math.round(ease(clamp01((t - a) / (b - a))) * target);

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

/* ── Clean Executive Card Canvas ─────────────────────────────────────────── */
export interface WidgetCanvasProps {
  t?: number;
  title?: string;
  badge?: string;
  badgeColor?: string;
  children?: React.ReactNode;
}

export const WidgetCanvas: React.FC<WidgetCanvasProps> = ({
  title,
  badge,
  badgeColor = PW.indigo,
  children,
}) => {
  return (
    <div
      style={{
        width: 1200,
        height: 1000,
        position: 'relative',
        background: PW.bg,
        fontFamily: PW.font,
        overflow: 'hidden',
        boxSizing: 'border-box',
        border: `1.5px solid ${PW.border}`,
        borderRadius: 24,
        boxShadow: PW.shadowCard,
      }}
    >
      {/* Background dot pattern */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage: 'radial-gradient(circle, rgba(148,163,184,0.18) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
          backgroundPosition: '14px 14px',
          pointerEvents: 'none',
        }}
      />

      {/* Header bar (only rendered if title is provided) */}
      {title ? (
        <div
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            right: 0,
            height: 64,
            padding: '0 32px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            borderBottom: `1px solid ${PW.border}`,
            background: 'rgba(255,255,255,0.92)',
            backdropFilter: 'blur(8px)',
            zIndex: 10,
          }}
        >
          <div style={{ fontSize: 20, fontWeight: 700, color: PW.ink, letterSpacing: '-0.01em' }}>
            {title}
          </div>
          {badge ? (
            <span
              style={{
                fontSize: 13,
                fontWeight: 700,
                color: badgeColor,
                background: `${badgeColor}12`,
                border: `1px solid ${badgeColor}33`,
                padding: '4px 12px',
                borderRadius: 999,
                letterSpacing: '0.04em',
                textTransform: 'uppercase',
              }}
            >
              {badge}
            </span>
          ) : null}
        </div>
      ) : null}

      {/* Main Content Area */}
      <div
        style={{
          position: 'absolute',
          top: title ? 64 : 0,
          left: 0,
          right: 0,
          bottom: 0,
          overflow: 'hidden',
        }}
      >
        {children}
      </div>
    </div>
  );
};

/* ── Pill Tag Primitive ──────────────────────────────────────────────────── */
export interface PillProps {
  label: string;
  color: string;
  tint: string;
  border: string;
  opacity?: number;
  size?: number;
  pop?: number;
}

export const Pill: React.FC<PillProps> = ({
  label,
  color,
  tint,
  border,
  opacity = 1,
  size = 14,
  pop = 1,
}) => (
  <span
    style={{
      display: 'inline-block',
      fontSize: size,
      fontWeight: 700,
      color,
      background: tint,
      border: `1px solid ${border}`,
      borderRadius: 999,
      padding: `${size * 0.38}px ${size * 0.85}px`,
      letterSpacing: '0.04em',
      opacity,
      transform: `scale(${0.7 + 0.3 * pop})`,
      whiteSpace: 'nowrap',
    }}
  >
    {label}
  </span>
);
