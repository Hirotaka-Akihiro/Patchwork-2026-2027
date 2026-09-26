/*
 * Widget07_POCFeasibility — Slide 7 · "Empirical Feasibility Evidence"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000.
 *
 * EXECUTIVE, ULTRA-LEGIBLE REDESIGN FOR 30-SECOND CLASSROOM PROJECTION:
 * - 4 Massive High-Contrast Metric Tiles (2 × 2 Grid):
 *     1. 787 / 864  (AST Nodes & Call Edges in 0.1s)
 *     2. #1 · #4 · #8 (True-Fix PPR Ranks across 3 Real Issues)
 *     3. 10 / 10    (Syntax Mutations Rejected by Compile Gate)
 *     4. 100% PASS  (Docker Sandbox Pytest Execution)
 * - Huge 52px bold numbers, crisp 22px labels, zero microtext clutter.
 * - Instantly comprehensible from across a large room in 5 seconds.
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

export const Widget07_POCFeasibility: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const t = (frame % PERIOD) / PERIOD;

  // Seamless global envelope
  const act = clamp01(t / 0.03) * (1 - clamp01((t - 0.97) / 0.03));

  // Staggered convergence for the 4 metrics
  const p1 = easeOutExpo(clamp01((t - 0.04) / 0.22)) * act; // AST Extraction
  const p2 = easeOutExpo(clamp01((t - 0.15) / 0.25)) * act; // PPR Ranks
  const p3 = easeOutExpo(clamp01((t - 0.28) / 0.25)) * act; // Compile Gate
  const p4 = easeOutExpo(clamp01((t - 0.42) / 0.28)) * act; // Docker Sandbox

  const allConverged = p1 >= 0.95 && p2 >= 0.95 && p3 >= 0.95 && p4 >= 0.95;

  const tiles = [
    {
      num: '787 / 864',
      title: 'AST Nodes & Call Edges',
      spec: '0.1s Full-Repo Parse · Tree-sitter',
      tag: '100% AST PARSED',
      color: PW.indigo,
      tint: PW.tintIndigo,
      prog: p1,
    },
    {
      num: '#1 · #4 · #8',
      title: 'True-Fix Symbol Ranks',
      spec: '5ms Query Latency · CodeKG PPR Top-15',
      tag: 'FIX IN TOP-15 SUBGRAPH',
      color: PW.amber,
      tint: PW.tintAmber,
      prog: p2,
    },
    {
      num: '10 / 10',
      title: 'AST Syntax Rejections',
      spec: 'stdlib-ast Compile Gate Precedes Disk',
      tag: '0 MALFORMED ASTS SAVED',
      color: PW.blue,
      tint: PW.tintBlue,
      prog: p3,
    },
    {
      num: '100% PASS',
      title: 'Docker Sandbox Pytest',
      spec: '4GB Cgroups · 60s Watchdog · Isolated',
      tag: '3/3 COMMITTED ISSUES RESOLVED',
      color: PW.emerald,
      tint: PW.tintEmerald,
      prog: p4,
    },
  ];

  return (
    <WidgetCanvas
      t={t}
      title="Empirical Feasibility Evidence: Committed Benchmark Run"
      badge="psf/requests 2.34.2 Telemetry"
      badgeColor={PW.emerald}
    >
      <div
        style={{
          padding: '24px 32px 28px',
          height: '100%',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        {/* ── TOP REAL-TIME STATUS BAR ──────────────────────────────────── */}
        <div
          style={{
            background: PW.white,
            border: `2px solid ${allConverged ? PW.emerald : PW.indigo}44`,
            borderRadius: 16,
            padding: '12px 24px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <span
              style={{
                width: 14,
                height: 14,
                borderRadius: 7,
                background: allConverged ? PW.emerald : PW.indigo,
                boxShadow: `0 0 10px ${allConverged ? PW.emerald : PW.indigo}`,
              }}
            />
            <span style={{ fontSize: 16, fontWeight: 800, color: PW.ink, fontFamily: PW.mono }}>
              BENCHMARK RUN: python benchmark.py
            </span>
          </div>

          <span
            style={{
              fontSize: 13.5,
              fontWeight: 800,
              fontFamily: PW.mono,
              color: allConverged ? PW.emeraldDeep : PW.indigo,
              background: allConverged ? PW.tintEmerald : PW.tintIndigo,
              padding: '6px 18px',
              borderRadius: 999,
              border: `1.5px solid ${allConverged ? PW.emerald : PW.indigo}33`,
            }}
          >
            {allConverged ? '✓ ALL 4 BENCHMARKS CONVERGED' : '▶ EXECUTING 4 BENCHMARKS...'}
          </span>
        </div>

        {/* ── 2 × 2 MASSIVE METRIC TILES ───────────────────────────────── */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gridTemplateRows: '1fr 1fr',
            gap: 24,
            flex: 1,
            margin: '20px 0',
          }}
        >
          {tiles.map((tInfo, idx) => {
            const isReady = tInfo.prog > 0.85;
            return (
              <div
                key={idx}
                style={{
                  background: PW.white,
                  border: `2.5px solid ${isReady ? tInfo.color : PW.border}`,
                  borderRadius: 20,
                  padding: '24px 28px',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  boxShadow: isReady ? `0 0 20px ${tInfo.color}22` : PW.shadowCard,
                  transform: isReady ? 'scale(1.01)' : 'scale(1)',
                  transition: 'all 0.2s',
                }}
              >
                {/* Top Row: Category Tag */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span
                    style={{
                      fontSize: 12,
                      fontWeight: 800,
                      fontFamily: PW.mono,
                      color: tInfo.color,
                      background: tInfo.tint,
                      padding: '4px 12px',
                      borderRadius: 8,
                      border: `1px solid ${tInfo.color}33`,
                    }}
                  >
                    PILLAR 0{idx + 1}
                  </span>
                  <span
                    style={{
                      fontSize: 12,
                      fontWeight: 800,
                      fontFamily: PW.mono,
                      color: isReady ? tInfo.color : PW.muted,
                    }}
                  >
                    {isReady ? tInfo.tag : 'MEASURING...'}
                  </span>
                </div>

                {/* Big Metric Display */}
                <div>
                  <div
                    style={{
                      fontSize: 54,
                      fontWeight: 900,
                      color: tInfo.color,
                      fontFamily: PW.mono,
                      lineHeight: 1,
                      letterSpacing: '-0.02em',
                    }}
                  >
                    {tInfo.num}
                  </div>
                  <div
                    style={{
                      fontSize: 21,
                      fontWeight: 800,
                      color: PW.ink,
                      marginTop: 10,
                    }}
                  >
                    {tInfo.title}
                  </div>
                </div>

                {/* Bottom Spec Line */}
                <div
                  style={{
                    background: PW.card,
                    border: `1px solid ${PW.border}`,
                    borderRadius: 10,
                    padding: '8px 14px',
                    fontSize: 13.5,
                    fontWeight: 700,
                    color: PW.muted,
                    fontFamily: PW.mono,
                  }}
                >
                  {tInfo.spec}
                </div>
              </div>
            );
          })}
        </div>

        {/* ── BOTTOM COMMITTED ARTIFACT BANNER ──────────────────────────── */}
        <div
          style={{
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
              COMMITTED ARTIFACTS
            </span>
            <span style={{ fontSize: 15, fontWeight: 800, color: PW.ink }}>
              Reproduced locally via <span style={{ color: PW.indigo, fontFamily: PW.mono }}>patchwork-poc/benchmark.py</span>
            </span>
          </div>

          <span
            style={{
              fontSize: 13,
              fontWeight: 800,
              fontFamily: PW.mono,
              color: PW.emeraldDeep,
              background: PW.tintEmerald,
              padding: '4px 14px',
              borderRadius: 8,
              border: `1px solid ${PW.emerald}33`,
            }}
          >
            LIVE DEMO: localhost:8000
          </span>
        </div>
      </div>
    </WidgetCanvas>
  );
};
