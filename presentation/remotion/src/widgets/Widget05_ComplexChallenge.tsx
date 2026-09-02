/*
 * Widget05_ComplexChallenge — Slide 5 · "3D Factorial Response Space"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000.
 *
 * EXPANDED ICONIC 3D FACTORIAL VOLUME (DE-CLUTTERED):
 * - Removes cluttered unverified decimal box at the bottom.
 * - Expands 3D parameter volume to fill full canvas with substantial 28px-wide response columns.
 * - Conceptual experimental arms clearly labeled: Baseline, Main Effects, 2-Way Pairs, 3-Way Synergy.
 * - Distinct, illuminated Additive Null plane (H₀: Linear Independence, No Interaction).
 * - Pre-Registered Hypothesis H₁ Callout Card (β_REV > 0, GLMM with u_repo random intercepts).
 * - Large, legible typography matching main presentation font sizes.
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
  { bits: '000', name: 'Baseline Control', factor: 'Naive Grep', category: 'CONTROL', color: '#64748B', targetH: 120 },
  { bits: '100', name: 'Structural Retrieval', factor: '+ CodeKG PPR', category: 'MAIN (R)', color: PW.blue, targetH: 165 },
  { bits: '010', name: 'AST Node Surgery', factor: '+ LibCST', category: 'MAIN (E)', color: PW.amber, targetH: 175 },
  { bits: '001', name: 'Traceback Repair', factor: '+ Pytest Loop', category: 'MAIN (V)', color: PW.cyan, targetH: 160 },
  { bits: '110', name: 'Pairwise R × E', factor: 'Ret + Edit', category: '2-WAY', color: PW.indigo, targetH: 225 },
  { bits: '101', name: 'Pairwise R × V', factor: 'Ret + Repair', category: '2-WAY', color: '#0D9488', targetH: 220 },
  { bits: '011', name: 'Pairwise E × V', factor: 'Edit + Repair', category: '2-WAY', color: '#DB2777', targetH: 215 },
  { bits: '111', name: 'Full Patchwork', factor: 'R × E × V', category: '3-WAY SYNERGY', color: PW.emerald, targetH: 340 },
];

const NULL_H = 240; // H0 Additive Null ceiling height

// Origin and vector directions for 3 independent factors
const OX = 460;
const OY = 640;

// Calculate 3D base coordinates:
// R vector: (+340, +50)
// E vector: (+180, -100)
// V vector: (-220, -70)
const calcBase = (r: number, e: number, v: number): { x: number; y: number } => ({
  x: OX + r * 340 + e * 180 + v * (-220),
  y: OY + r * 50 + e * (-100) + v * (-70),
});

const CORNERS = [
  calcBase(0, 0, 0), // 0: 000 (460, 640)
  calcBase(1, 0, 0), // 1: 100 (800, 690)
  calcBase(0, 1, 0), // 2: 010 (640, 540)
  calcBase(0, 0, 1), // 3: 001 (240, 570)
  calcBase(1, 1, 0), // 4: 110 (980, 590)
  calcBase(1, 0, 1), // 5: 101 (580, 620)
  calcBase(0, 1, 1), // 6: 011 (420, 470)
  calcBase(1, 1, 1), // 7: 111 (760, 520)
];

// Draw order (back to front by base y)
const DRAW_ORDER = [6, 2, 7, 3, 4, 0, 5, 1];

// Rise timing windows for 360 frames
const RISE: [number, number][] = [
  [0, 45],    // 000
  [45, 85],   // 100
  [80, 120],  // 010
  [115, 155], // 001
  [150, 195], // 110
  [185, 230], // 101
  [220, 265], // 011
  [260, 320], // 111 (surge)
];

const cl = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);
const riseEase = (f: number, a: number, b: number): number => easeOutExpo(cl((f - a) / (b - a)));
const fadeEase = (f: number, a: number, b: number): number => easeInOutSine(cl((f - a) / (b - a)));

export const Widget05_ComplexChallenge: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const f = frame % PERIOD;

  // Global activity envelope (seamless loop at wrap)
  const act = fadeEase(f, 0, 10) * (1 - fadeEase(f, 350, 359));

  // Compute individual pillar growth (0 to 1)
  const grows = ARMS.map((_, i) => {
    const [ra, rb] = RISE[i];
    const up = riseEase(f, ra, rb);
    const down = 1 - fadeEase(f, 345, 358);
    return up * down * act;
  });

  // Additive null plane reveal (appears after 2-way arms at f = 230, holds until reset)
  const nullReveal = fadeEase(f, 220, 260) * (1 - fadeEase(f, 346, 357)) * act;

  // 111 Synergy surge bracket and label reveal
  const surgeReveal = fadeEase(f, 285, 325) * (1 - fadeEase(f, 344, 356)) * act;

  // Spotlight active arm in timeline
  const activeArm = f < 45 ? 0 : f < 85 ? 1 : f < 120 ? 2 : f < 155 ? 3 : f < 195 ? 4 : f < 230 ? 5 : f < 265 ? 6 : 7;

  // Calculate top point of each response pillar
  const pillarTops = CORNERS.map((c, i) => ({
    x: c.x,
    y: c.y - ARMS[i].targetH * grows[i],
  }));

  // Additive null plane corners (interpolated at NULL_H = 240px)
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
      title="3D Factorial Parameter Space: 2³ Experimental Lattice"
      badge="Seoul Accord Multi-Factor Complexity Surface"
      badgeColor={PW.indigo}
    >
      <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
        {/* ── TOP NARRATION & HYPOTHESIS BAR ─────────────────────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 36,
            right: 36,
            top: 14,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            zIndex: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span
              style={{
                fontSize: 14,
                fontWeight: 900,
                color: PW.white,
                background: ARMS[activeArm].color,
                padding: '6px 14px',
                borderRadius: 8,
                letterSpacing: '0.04em',
              }}
            >
              PHASE {activeArm < 1 ? '1' : activeArm < 4 ? '2' : activeArm < 7 ? '3' : '4'}
            </span>
            <span style={{ fontSize: 17, fontWeight: 800, color: PW.ink }}>
              {activeArm === 0 && 'Arm 000 — Naive agent baseline control (No structural tooling)'}
              {activeArm >= 1 && activeArm <= 3 && `Main Effects — Testing isolated intervention: ${ARMS[activeArm].name}`}
              {activeArm >= 4 && activeArm <= 6 && `2-Way Interactions — Pairwise combinations test for interference`}
              {activeArm === 7 && '3-Way Synergy — Testing H₁: Compounding interaction β_REV > 0'}
            </span>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              background: surgeReveal > 0.5 ? PW.tintEmerald : PW.tintIndigo,
              border: `1.5px solid ${surgeReveal > 0.5 ? PW.emerald : PW.indigo}44`,
              borderRadius: 999,
              padding: '6px 18px',
            }}
          >
            <span
              style={{
                width: 10,
                height: 10,
                borderRadius: 5,
                background: surgeReveal > 0.5 ? PW.emerald : PW.indigo,
                boxShadow: `0 0 8px ${surgeReveal > 0.5 ? PW.emerald : PW.indigo}`,
              }}
            />
            <span
              style={{
                fontSize: 14,
                fontWeight: 800,
                fontFamily: PW.mono,
                color: surgeReveal > 0.5 ? PW.emeraldDeep : PW.indigo,
              }}
            >
              {surgeReveal > 0.5 ? 'HYPOTHESIS H₁: β_REV > 0 (COMPOUNDING)' : 'TESTING H₀: β_REV = 0 (INDEPENDENCE)'}
            </span>
          </div>
        </div>

        {/* ── 3D SVG FACTORIAL VOLUME ────────────────────────────────────── */}
        <svg
          width={1200}
          height={860}
          style={{ position: 'absolute', top: 25, left: 0 }}
          overflow="visible"
        >
          {/* Base Wireframe Floor Facets */}
          <polygon
            points={`${CORNERS[0].x},${CORNERS[0].y} ${CORNERS[1].x},${CORNERS[1].y} ${CORNERS[4].x},${CORNERS[4].y} ${CORNERS[2].x},${CORNERS[2].y}`}
            fill={PW.inset}
            fillOpacity={0.6}
            stroke={PW.border}
            strokeWidth={1.5}
          />
          <polygon
            points={`${CORNERS[0].x},${CORNERS[0].y} ${CORNERS[2].x},${CORNERS[2].y} ${CORNERS[6].x},${CORNERS[6].y} ${CORNERS[3].x},${CORNERS[3].y}`}
            fill={PW.inset}
            fillOpacity={0.4}
            stroke={PW.border}
            strokeWidth={1.5}
          />
          <polygon
            points={`${CORNERS[0].x},${CORNERS[0].y} ${CORNERS[1].x},${CORNERS[1].y} ${CORNERS[5].x},${CORNERS[5].y} ${CORNERS[3].x},${CORNERS[3].y}`}
            fill={PW.inset}
            fillOpacity={0.5}
            stroke={PW.border}
            strokeWidth={1.5}
          />

          {/* 3D Coordinate Axis Guides */}
          <g strokeWidth={2.5} strokeLinecap="round">
            {/* R Axis (Retrieval) */}
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[1].x + 45} y2={CORNERS[1].y + 7} stroke={PW.blue} strokeDasharray="6 4" />
            <text x={CORNERS[1].x + 55} y={CORNERS[1].y + 12} fill={PW.blue} fontSize={15} fontWeight={900} fontFamily={PW.mono}>
              FACTOR R: STRUCTURAL RETRIEVAL →
            </text>

            {/* E Axis (Editing) */}
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[2].x + 40} y2={CORNERS[2].y - 22} stroke={PW.amber} strokeDasharray="6 4" />
            <text x={CORNERS[2].x + 48} y={CORNERS[2].y - 28} fill={PW.amber} fontSize={15} fontWeight={900} fontFamily={PW.mono}>
              FACTOR E: AST SURGERY ↗
            </text>

            {/* V Axis (Verification) */}
            <line x1={CORNERS[0].x} y1={CORNERS[0].y} x2={CORNERS[3].x - 45} y2={CORNERS[3].y - 14} stroke={PW.cyan} strokeDasharray="6 4" />
            <text x={CORNERS[3].x - 52} y={CORNERS[3].y - 18} fill={PW.cyan} fontSize={15} fontWeight={900} fontFamily={PW.mono} textAnchor="end">
              ↖ FACTOR V: TRACE REPAIR
            </text>
          </g>

          {/* ── TRANSLUCENT ADDITIVE NULL PLANE (H0 CEILING) ──────────────── */}
          {nullReveal > 0.01 && (
            <g opacity={nullReveal}>
              {/* Null plane polygons */}
              <polygon
                points={`${nullCorners[0].x},${nullCorners[0].y} ${nullCorners[1].x},${nullCorners[1].y} ${nullCorners[4].x},${nullCorners[4].y} ${nullCorners[2].x},${nullCorners[2].y}`}
                fill="rgba(79, 70, 229, 0.08)"
                stroke={PW.indigo}
                strokeWidth={2}
                strokeDasharray="8 6"
              />
              <polygon
                points={`${nullCorners[0].x},${nullCorners[0].y} ${nullCorners[2].x},${nullCorners[2].y} ${nullCorners[6].x},${nullCorners[6].y} ${nullCorners[3].x},${nullCorners[3].y}`}
                fill="rgba(79, 70, 229, 0.05)"
                stroke={PW.indigo}
                strokeWidth={1.5}
                strokeDasharray="8 6"
              />
              <polygon
                points={`${nullCorners[0].x},${nullCorners[0].y} ${nullCorners[1].x},${nullCorners[1].y} ${nullCorners[5].x},${nullCorners[5].y} ${nullCorners[3].x},${nullCorners[3].y}`}
                fill="rgba(79, 70, 229, 0.06)"
                stroke={PW.indigo}
                strokeWidth={1.5}
                strokeDasharray="8 6"
              />

              {/* Dedicated Null Ceiling Banner (Clear open space on left wing) */}
              <g transform={`translate(80, 200)`}>
                <rect x={0} y={0} width={290} height={42} rx={12} fill={PW.white} stroke={PW.indigo} strokeWidth={2} filter="drop-shadow(0 4px 14px rgba(79,70,229,0.22))" />
                <text x={16} y={26} fontSize={13.5} fontWeight={900} fill={PW.indigo} fontFamily={PW.mono}>
                  H₀ NULL CEILING: NO SYNERGY
                </text>
              </g>
            </g>
          )}

          {/* ── 8 SOLID 3D RESPONSE PILLARS (BACK-TO-FRONT DRAW ORDER) ─────── */}
          {DRAW_ORDER.map((i) => {
            const c = CORNERS[i];
            const h = ARMS[i].targetH * grows[i];
            if (h < 2) return null;
            const topY = c.y - h;
            const w = 28; // substantial pillar width
            const isHero = i === 7;

            return (
              <g key={i}>
                {/* 3D Pillar Body: Left Facet (Darker shading) */}
                <rect
                  x={c.x - w / 2}
                  y={topY}
                  width={w / 2}
                  height={h}
                  fill={ARMS[i].color}
                  opacity={isHero ? 0.95 : 0.82}
                />
                {/* 3D Pillar Body: Right Facet (Lighter shading) */}
                <rect
                  x={c.x}
                  y={topY}
                  width={w / 2}
                  height={h}
                  fill={ARMS[i].color}
                  opacity={isHero ? 1.0 : 0.92}
                />
                {/* 3D Elliptical Top Cap */}
                <ellipse
                  cx={c.x}
                  cy={topY}
                  rx={w / 2}
                  ry={6}
                  fill={PW.white}
                  stroke={ARMS[i].color}
                  strokeWidth={2.5}
                />

                {/* High-Contrast Pill Badge Above Pillar */}
                <g transform={`translate(${c.x}, ${topY - 24})`}>
                  <rect
                    x={-56}
                    y={-14}
                    width={112}
                    height={28}
                    rx={14}
                    fill={PW.white}
                    stroke={ARMS[i].color}
                    strokeWidth={i === activeArm || isHero ? 2.5 : 1.5}
                    filter="drop-shadow(0 3px 8px rgba(0,0,0,0.12))"
                  />
                  <text
                    x={0}
                    y={5}
                    textAnchor="middle"
                    fontSize={13.5}
                    fontWeight={900}
                    fill={isHero ? PW.emeraldDeep : PW.ink}
                    fontFamily={PW.mono}
                  >
                    {ARMS[i].bits} · {ARMS[i].category}
                  </text>
                </g>

                {/* Base Factor Label Card */}
                <g transform={`translate(${c.x}, ${c.y + 14})`}>
                  <rect
                    x={-34}
                    y={0}
                    width={68}
                    height={24}
                    rx={6}
                    fill={PW.white}
                    stroke={PW.border}
                    strokeWidth={1}
                  />
                  <text
                    x={0}
                    y={16}
                    textAnchor="middle"
                    fontSize={12.5}
                    fontWeight={800}
                    fill={ARMS[i].color}
                    fontFamily={PW.mono}
                  >
                    {ARMS[i].bits}
                  </text>
                </g>
              </g>
            );
          })}

          {/* ── 111 SYNERGY SURGE MEASUREMENT & HERO CALLOUT ─────────────── */}
          {surgeReveal > 0.01 && (
            <g opacity={surgeReveal}>
              {/* Vertical measurement bracket from H0 ceiling to 111 peak */}
              <line
                x1={c111.x + 44}
                y1={null111Y}
                x2={c111.x + 44}
                y2={top111.y}
                stroke={PW.emerald}
                strokeWidth={3.5}
                strokeLinecap="round"
              />
              <line x1={c111.x + 32} y1={null111Y} x2={c111.x + 56} y2={null111Y} stroke={PW.indigo} strokeWidth={3} />
              <line x1={c111.x + 32} y1={top111.y} x2={c111.x + 56} y2={top111.y} stroke={PW.emerald} strokeWidth={3} />

              {/* Pre-Registered Hypothesis Callout Card (Placed in open right space) */}
              <g transform={`translate(${c111.x + 64}, ${top111.y - 20})`}>
                <rect
                  x={0}
                  y={0}
                  width={340}
                  height={94}
                  rx={16}
                  fill={PW.white}
                  stroke={PW.emerald}
                  strokeWidth={2.5}
                  filter="drop-shadow(0 8px 24px rgba(5,150,105,0.28))"
                />
                <rect x={0} y={0} width={340} height={94} rx={16} fill={PW.tintEmerald} fillOpacity={0.65} />
                <text x={18} y={28} fontSize={13} fontWeight={900} fill={PW.emeraldDeep} letterSpacing="0.06em">
                  PRE-REGISTERED HYPOTHESIS H₁
                </text>
                <text x={18} y={54} fontSize={20} fontWeight={900} fill={PW.ink}>
                  Compounding 3-Way Synergy
                </text>
                <text x={18} y={76} fontSize={13} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>
                  β_REV &gt; 0 · GLMM (u_repo random intercepts)
                </text>
              </g>
            </g>
          )}
        </svg>

        {/* ── SLEEK FOOTER LEGEND (CLEAN, NO TINY CLUTTER) ───────────────── */}
        <div
          style={{
            position: 'absolute',
            left: 36,
            right: 36,
            bottom: 18,
            background: PW.elevated,
            border: `1.5px solid ${PW.border}`,
            borderRadius: 14,
            padding: '12px 24px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: PW.shadowCard,
          }}
        >
          <span style={{ fontSize: 13.5, fontWeight: 800, color: PW.ink, letterSpacing: '0.03em' }}>
            2³ FACTORIAL SPACE (8 ARMS) · 320 STRATIFIED SWE-BENCH PRO RUNS · MATCHED 245K CONTEXT PARITY
          </span>

          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: '#64748B' }} />
              <span style={{ fontSize: 12.5, fontWeight: 700, color: PW.ink2 }}>000 Baseline</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: PW.blue }} />
              <span style={{ fontSize: 12.5, fontWeight: 700, color: PW.ink2 }}>Main Effects</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: PW.indigo }} />
              <span style={{ fontSize: 12.5, fontWeight: 700, color: PW.ink2 }}>2-Way Pairs</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: PW.emerald }} />
              <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.emeraldDeep }}>111 Synergy</span>
            </div>
          </div>
        </div>
      </div>
    </WidgetCanvas>
  );
};
