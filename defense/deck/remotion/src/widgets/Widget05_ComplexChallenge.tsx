/*
 * Widget05_ComplexChallenge — Slide 5 · "Complex Computing Problem Formulation"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000.
 *
 * EXECUTIVE, ULTRA-LEGIBLE REDESIGN FOR 30-SECOND CLASSROOM PROJECTION:
 * - Centered, bold 3D Factorial Volume with substantial 40px-wide pillars.
 * - Clear visual contrast:
 *     Control (000) & Single Arms (100, 010, 001)
 *     2-Way Pairwise Arms (110, 101, 011)
 *     Full Synergy Arm (111) soaring above the Additive Null plane (H0)
 * - Large, legible typography (20px - 38px), bold badges, zero microtext clutter.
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

interface Arm {
  bits: string;
  name: string;
  factor: string;
  category: string;
  color: string;
  targetH: number;
}

const ARMS: Arm[] = [
  { bits: '000', name: 'Baseline Control', factor: 'Naive Grep/Diff', category: 'CONTROL', color: '#64748B', targetH: 140 },
  { bits: '100', name: 'Structural Retrieval', factor: '+ CodeKG PPR', category: 'MAIN (R)', color: PW.blue, targetH: 200 },
  { bits: '010', name: 'AST Node Surgery', factor: '+ LibCST Gate', category: 'MAIN (E)', color: PW.amber, targetH: 215 },
  { bits: '001', name: 'Traceback Repair', factor: '+ Pytest Loop', category: 'MAIN (V)', color: PW.cyan, targetH: 195 },
  { bits: '110', name: 'Pairwise R × E', factor: 'Ret + Edit', category: '2-WAY', color: PW.indigo, targetH: 275 },
  { bits: '101', name: 'Pairwise R × V', factor: 'Ret + Repair', category: '2-WAY', color: '#0D9488', targetH: 265 },
  { bits: '011', name: 'Pairwise E × V', factor: 'Edit + Repair', category: '2-WAY', color: '#DB2777', targetH: 260 },
  { bits: '111', name: 'Full Patchwork', factor: 'R × E × V Joint', category: '3-WAY SYNERGY', color: PW.emerald, targetH: 430 },
];

const NULL_H = 300; // H0 Additive Null ceiling height

// Shift origin upward so volume fills the center of the canvas nicely
const OX = 480;
const OY = 720;

// Coordinate projection:
// R vector: (+330, +45)
// E vector: (+190, -110)
// V vector: (-230, -75)
const calcBase = (r: number, e: number, v: number): { x: number; y: number } => ({
  x: OX + r * 330 + e * 190 + v * (-230),
  y: OY + r * 45 + e * (-110) + v * (-75),
});

const CORNERS = [
  calcBase(0, 0, 0), // 0: 000
  calcBase(1, 0, 0), // 1: 100
  calcBase(0, 1, 0), // 2: 010
  calcBase(0, 0, 1), // 3: 001
  calcBase(1, 1, 0), // 4: 110
  calcBase(1, 0, 1), // 5: 101
  calcBase(0, 1, 1), // 6: 011
  calcBase(1, 1, 1), // 7: 111
];

// Draw order (back to front by projected y)
const DRAW_ORDER = [6, 2, 7, 3, 4, 0, 5, 1];

// Staggered rise timings across 360 frames
const RISE: [number, number][] = [
  [0, 40],    // 000
  [35, 75],   // 100
  [70, 110],  // 010
  [105, 145], // 001
  [140, 185], // 110
  [175, 220], // 101
  [210, 255], // 011
  [250, 310], // 111 (synergy surge)
];

const cl = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);
const riseEase = (f: number, a: number, b: number): number => easeOutExpo(cl((f - a) / (b - a)));
const fadeEase = (f: number, a: number, b: number): number => easeInOutSine(cl((f - a) / (b - a)));

export const Widget05_ComplexChallenge: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const f = frame % PERIOD;

  // Global seamless envelope
  const act = fadeEase(f, 0, 12) * (1 - fadeEase(f, 348, 359));

  // Compute pillar heights
  const grows = ARMS.map((_, i) => {
    const [ra, rb] = RISE[i];
    const up = riseEase(f, ra, rb);
    const down = 1 - fadeEase(f, 344, 357);
    return up * down * act;
  });

  // H0 Additive Null plane reveal (after pairwise arms at f = 210)
  const nullReveal = fadeEase(f, 210, 250) * (1 - fadeEase(f, 344, 356)) * act;

  // Synergy surge callout
  const surgeReveal = fadeEase(f, 280, 315) * (1 - fadeEase(f, 344, 356)) * act;

  // Active arm spotlight in timeline
  const isSynergyActive = f >= 250;

  // Calculate pillar top points
  const pillarTops = CORNERS.map((c, i) => ({
    x: c.x,
    y: c.y - ARMS[i].targetH * grows[i],
  }));

  // Additive null plane corners
  const nullCorners = CORNERS.map((c) => ({
    x: c.x,
    y: c.y - NULL_H * nullReveal,
  }));

  const c111 = CORNERS[7];
  const top111 = pillarTops[7];
  const null111Y = c111.y - NULL_H;

  return (
    <WidgetCanvas
      t={frame / PERIOD}
      title="Factorial Response Space: 2³ Experimental Matrix"
      badge="Seoul Accord Multi-Factor Complexity"
      badgeColor={PW.indigo}
    >
      <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
        
        {/* ── TOP STATUS & HYPOTHESIS BAR ───────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 32,
            right: 32,
            top: 16,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            zIndex: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <span
              style={{
                fontSize: 14,
                fontWeight: 800,
                fontFamily: PW.mono,
                color: isSynergyActive ? PW.emeraldDeep : PW.indigo,
                background: isSynergyActive ? PW.tintEmerald : PW.tintIndigo,
                padding: '6px 16px',
                borderRadius: 999,
                border: `1.5px solid ${isSynergyActive ? PW.emerald : PW.indigo}44`,
              }}
            >
              {isSynergyActive ? '★ 3-WAY SYNERGISTIC SURGE' : 'MEASURING 2³ FACTORIAL ARMS'}
            </span>
            <span style={{ fontSize: 16, fontWeight: 800, color: PW.ink }}>
              Binomial GLMM with Codebase Random Intercepts (u_repo)
            </span>
          </div>

          <div
            style={{
              background: PW.white,
              border: `1.5px solid ${PW.border}`,
              borderRadius: 10,
              padding: '6px 14px',
              fontSize: 13,
              fontWeight: 800,
              fontFamily: PW.mono,
              color: PW.muted,
            }}
          >
            H₀: β_REV = 0 vs. H₁: β_REV &gt; 0
          </div>
        </div>

        {/* ── 3D FACTORIAL SVG LATTICE ──────────────────────────────────── */}
        <svg
          width="1200"
          height="800"
          style={{ position: 'absolute', left: 0, top: 20, pointerEvents: 'none' }}
        >
          <defs>
            {/* Ambient drop shadows */}
            <filter id="shadowPillar" x="-30%" y="-10%" width="160%" height="130%">
              <feDropShadow dx="0" dy="12" stdDeviation="10" floodOpacity="0.16" />
            </filter>
            <filter id="glowSynergy" x="-40%" y="-20%" width="180%" height="150%">
              <feDropShadow dx="0" dy="0" stdDeviation="16" floodColor={PW.emerald} floodOpacity="0.5" />
            </filter>
          </defs>

          {/* 1. Base grid lines connecting ground corners */}
          <g stroke={PW.border} strokeWidth={2} strokeDasharray="5 5" opacity={0.8}>
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[1].x} y2={CORNERS[1].y} />
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[2].x} y2={CORNERS[2].y} />
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[3].x} y2={CORNERS[3].y} />
            <line x1={CORNERS[1].x} y1={CORNERS[1].y} x2={CORNERS[4].x} y2={CORNERS[4].y} />
            <line x1={CORNERS[1].x} y1={CORNERS[1].y} x2={CORNERS[5].x} y2={CORNERS[5].y} />
            <line x1={CORNERS[2].x} y1={CORNERS[2].y} x2={CORNERS[4].x} y2={CORNERS[4].y} />
            <line x1={CORNERS[2].x} y1={CORNERS[2].y} x2={CORNERS[6].x} y2={CORNERS[6].y} />
            <line x1={CORNERS[3].x} y1={CORNERS[3].y} x2={CORNERS[5].x} y2={CORNERS[5].y} />
            <line x1={CORNERS[3].x} y1={CORNERS[3].y} x2={CORNERS[6].x} y2={CORNERS[6].y} />
            <line x1={CORNERS[4].x} y1={CORNERS[4].y} x2={CORNERS[7].x} y2={CORNERS[7].y} />
            <line x1={CORNERS[5].x} y1={CORNERS[5].y} x2={CORNERS[7].x} y2={CORNERS[7].y} />
            <line x1={CORNERS[6].x} y1={CORNERS[6].y} x2={CORNERS[7].x} y2={CORNERS[7].y} />
          </g>

          {/* 2. Factor Axis Dimension Labels */}
          <text x={CORNERS[1].x + 36} y={CORNERS[1].y + 14} fontSize={16} fontWeight="800" fill={PW.blue} fontFamily={PW.mono}>
            FACTOR R: RETRIEVAL →
          </text>
          <text x={CORNERS[2].x + 14} y={CORNERS[2].y - 20} fontSize={16} fontWeight="800" fill={PW.amber} fontFamily={PW.mono}>
            FACTOR E: EDITING ↗
          </text>
          <text x={CORNERS[3].x - 170} y={CORNERS[3].y - 12} fontSize={16} fontWeight="800" fill={PW.cyan} fontFamily={PW.mono}>
            ← FACTOR V: REPAIR
          </text>

          {/* 3. Additive Null Plane (H0 ceiling) */}
          {nullReveal > 0.05 && (
            <g opacity={nullReveal * 0.9}>
              <polygon
                points={`
                  ${nullCorners[0].x},${nullCorners[0].y}
                  ${nullCorners[1].x},${nullCorners[1].y}
                  ${nullCorners[4].x},${nullCorners[4].y}
                  ${nullCorners[2].x},${nullCorners[2].y}
                `}
                fill={`${PW.indigo}12`}
                stroke={PW.indigo}
                strokeWidth={2}
                strokeDasharray="6 4"
              />
              <polygon
                points={`
                  ${nullCorners[0].x},${nullCorners[0].y}
                  ${nullCorners[2].x},${nullCorners[2].y}
                  ${nullCorners[6].x},${nullCorners[6].y}
                  ${nullCorners[3].x},${nullCorners[3].y}
                `}
                fill={`${PW.indigo}08`}
                stroke={PW.indigo}
                strokeWidth={1.5}
                strokeDasharray="6 4"
              />
              <polygon
                points={`
                  ${nullCorners[2].x},${nullCorners[2].y}
                  ${nullCorners[4].x},${nullCorners[4].y}
                  ${nullCorners[7].x},${nullCorners[7].y}
                  ${nullCorners[6].x},${nullCorners[6].y}
                `}
                fill={`${PW.indigo}16`}
                stroke={PW.indigo}
                strokeWidth={2}
                strokeDasharray="6 4"
              />
              {/* Additive plane label */}
              <rect
                x={nullCorners[2].x - 140}
                y={nullCorners[2].y - 32}
                width={280}
                height={28}
                rx={14}
                fill={PW.white}
                stroke={PW.indigo}
                strokeWidth={1.5}
              />
              <text
                x={nullCorners[2].x}
                y={nullCorners[2].y - 14}
                textAnchor="middle"
                fontSize={13}
                fontWeight="800"
                fill={PW.indigo}
                fontFamily={PW.mono}
              >
                H₀ ADDITIVE NULL PLANE (NO COUPLING)
              </text>
            </g>
          )}

          {/* 4. Pillars drawn back-to-front */}
          {DRAW_ORDER.map((idx) => {
            const arm = ARMS[idx];
            const base = CORNERS[idx];
            const top = pillarTops[idx];
            const is111 = idx === 7;
            const h = base.y - top.y;
            if (h <= 2) return null;

            const rad = is111 ? 22 : 18;
            const pw = rad * 2;

            return (
              <g key={arm.bits} filter={is111 ? 'url(#glowSynergy)' : 'url(#shadowPillar)'}>
                {/* Pillar Base Ellipse */}
                <ellipse
                  cx={base.x}
                  cy={base.y}
                  rx={rad}
                  ry={rad * 0.45}
                  fill={arm.color}
                  opacity={0.4}
                />

                {/* Pillar Column Body */}
                <rect
                  x={base.x - rad}
                  y={top.y}
                  width={pw}
                  height={h}
                  fill={arm.color}
                  opacity={is111 ? 0.95 : 0.85}
                  rx={3}
                />

                {/* Pillar Top Cap */}
                <ellipse
                  cx={base.x}
                  cy={top.y}
                  rx={rad}
                  ry={rad * 0.45}
                  fill={is111 ? PW.white : arm.color}
                  stroke={PW.white}
                  strokeWidth={2}
                />

                {/* Value / Bit Label above Cap */}
                {grows[idx] > 0.4 && (
                  <g>
                    <rect
                      x={base.x - 45}
                      y={top.y - 36}
                      width={90}
                      height={26}
                      rx={13}
                      fill={PW.white}
                      stroke={arm.color}
                      strokeWidth={2}
                    />
                    <text
                      x={base.x}
                      y={top.y - 19}
                      textAnchor="middle"
                      fontSize={13}
                      fontWeight="900"
                      fill={PW.ink}
                      fontFamily={PW.mono}
                    >
                      {arm.bits} · {arm.category.split(' ')[0]}
                    </text>
                  </g>
                )}

                {/* Ground Coordinate Chip */}
                <rect
                  x={base.x - 26}
                  y={base.y + 10}
                  width={52}
                  height={22}
                  rx={6}
                  fill={PW.card}
                  stroke={PW.border}
                  strokeWidth={1}
                />
                <text
                  x={base.x}
                  y={base.y + 25}
                  textAnchor="middle"
                  fontSize={12}
                  fontWeight="800"
                  fill={PW.muted}
                  fontFamily={PW.mono}
                >
                  {arm.bits}
                </text>
              </g>
            );
          })}

          {/* 5. Synergy Delta Bracket on Arm 111 */}
          {f >= 260 && (
            <g>
              {/* Vertical delta line from Additive Null to 111 Top */}
              <line
                x1={c111.x + 36}
                y1={null111Y}
                x2={c111.x + 36}
                y2={top111.y}
                stroke={PW.emerald}
                strokeWidth={3}
                strokeDasharray="4 3"
              />
              {/* Bracket hooks */}
              <line x1={c111.x + 28} y1={null111Y} x2={c111.x + 44} y2={null111Y} stroke={PW.emerald} strokeWidth={3} />
              <line x1={c111.x + 28} y1={top111.y} x2={c111.x + 44} y2={top111.y} stroke={PW.emerald} strokeWidth={3} />

              {/* Callout Card */}
              <rect
                x={c111.x + 50}
                y={top111.y + (null111Y - top111.y) / 2 - 36}
                width={270}
                height={72}
                rx={14}
                fill={PW.white}
                stroke={PW.emerald}
                strokeWidth={3}
                filter="url(#glowSynergy)"
              />
              <text
                x={c111.x + 66}
                y={top111.y + (null111Y - top111.y) / 2 - 10}
                fontSize={16}
                fontWeight="900"
                fill={PW.emeraldDeep}
              >
                ★ SUPER-ADDITIVE DELTA
              </text>
              <text
                x={c111.x + 66}
                y={top111.y + (null111Y - top111.y) / 2 + 18}
                fontSize={14}
                fontWeight="800"
                fill={PW.ink}
                fontFamily={PW.mono}
              >
                H₁: β_REV &gt; 0 (Synergy Confirmed)
              </text>
            </g>
          )}
        </svg>

        {/* ── BOTTOM STATISTICAL PROTOCOL STRIP ──────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 32,
            right: 32,
            bottom: 24,
            background: PW.white,
            border: `1.5px solid ${PW.border}`,
            borderRadius: 16,
            padding: '14px 28px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
            <span style={{ fontSize: 13, fontWeight: 800, color: PW.muted, letterSpacing: '0.06em' }}>
              PROTOCOL
            </span>
            <span style={{ fontSize: 14.5, fontWeight: 800, color: PW.ink }}>
              320 Rollouts (40 Issues × 8 Arms) · Matched 245K Budget Parity
            </span>
          </div>
          <div style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
            <span style={{ fontSize: 13, fontWeight: 800, color: '#64748B', fontFamily: PW.mono }}>
              ● 000 Control
            </span>
            <span style={{ fontSize: 13, fontWeight: 800, color: PW.blue, fontFamily: PW.mono }}>
              ● Main
            </span>
            <span style={{ fontSize: 13, fontWeight: 800, color: PW.indigo, fontFamily: PW.mono }}>
              ● 2-Way
            </span>
            <span style={{ fontSize: 14, fontWeight: 900, color: PW.emeraldDeep, fontFamily: PW.mono }}>
              ★ 111 Synergy
            </span>
          </div>
        </div>
      </div>
    </WidgetCanvas>
  );
};
