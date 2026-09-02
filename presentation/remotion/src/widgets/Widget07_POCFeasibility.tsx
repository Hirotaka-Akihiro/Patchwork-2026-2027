/*
 * Widget07_POCFeasibility — Slide 7 · "Feasibility Spike Benchmark Console"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000.
 *
 * EXECUTIVE, ULTRA-LEGIBLE REDESIGN:
 * - High-contrast, large typography (18-24px titles, 22-26px monospace numbers).
 * - Zero tiny microtext. Every element is readable from across the room.
 * - Parallel real-time execution across all 4 pillars.
 */
import React from 'react';
import {
  PW,
  WidgetCanvas,
  clamp01,
  useLoop,
} from './widgetKit';

const PERIOD = 360;

export const Widget07_POCFeasibility: React.FC = () => {
  const { t } = useLoop(PERIOD);

  // Global activity envelope (0 at boundaries for seamless looping)
  const act = clamp01(t / 0.03) * (1 - clamp01((t - 0.97) / 0.03));

  // PARALLEL PROGRESS: All 4 start at t = 0.04 simultaneously, finishing at their respective durations
  const p3 = clamp01((t - 0.04) / 0.18) * act; // LibCST: finishes first at t = 0.22
  const p2 = clamp01((t - 0.04) / 0.36) * act; // PageRank: finishes second at t = 0.40
  const p4 = clamp01((t - 0.04) / 0.60) * act; // Docker: finishes third at t = 0.64
  const p1 = clamp01((t - 0.04) / 0.78) * act; // Tree-sitter: finishes fourth at t = 0.82

  const allPassed = p1 >= 0.99 && p2 >= 0.99 && p3 >= 0.99 && p4 >= 0.99;
  const testsPassedCount = Math.round(14 * p4);

  return (
    <WidgetCanvas
      t={t}
      title="Live Feasibility Console: 4/4 Pillars Micro-Benchmarked"
      badge="Empirical Evidence · Parallel Benchmark"
      badgeColor={PW.emerald}
    >
      <div
        style={{
          padding: '24px 32px',
          height: '100%',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        {/* ── TOP STATUS BAR ─────────────────────────────────────────────── */}
        <div
          style={{
            background: PW.white,
            border: `2px solid ${allPassed ? PW.emerald : PW.indigo}44`,
            borderRadius: 16,
            padding: '12px 24px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span
              style={{
                width: 14,
                height: 14,
                borderRadius: 7,
                background: allPassed ? PW.emerald : PW.indigo,
                boxShadow: `0 0 10px ${allPassed ? PW.emerald : PW.indigo}`,
              }}
            />
            <span style={{ fontSize: 16, fontWeight: 800, color: PW.ink, fontFamily: PW.mono }}>
              BENCHMARK RUNNER · LOCAL RTX 3090 · PARALLEL EXECUTION
            </span>
          </div>
          <span
            style={{
              fontSize: 13.5,
              fontWeight: 800,
              fontFamily: PW.mono,
              color: allPassed ? PW.emeraldDeep : PW.indigo,
              background: allPassed ? PW.tintEmerald : PW.tintIndigo,
              padding: '5px 16px',
              borderRadius: 999,
              border: `1px solid ${allPassed ? PW.emerald : PW.indigo}33`,
            }}
          >
            {allPassed ? '✓ ALL 4 BENCHMARKS CONVERGED' : '▶ 4 WORKERS ACTIVE...'}
          </span>
        </div>

        {/* ── PILLAR 1: Tree-sitter AST Graph Extraction ─────────────────── */}
        <div
          style={{
            background: p1 >= 0.99 ? PW.tintIndigo : PW.white,
            border: `2px solid ${p1 >= 0.99 ? PW.indigo : PW.border}`,
            borderRadius: 18,
            padding: '18px 24px',
            boxShadow: p1 >= 0.99 ? PW.glowIndigo : PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  background: PW.indigo,
                  color: PW.white,
                  padding: '4px 12px',
                  borderRadius: 8,
                }}
              >
                PILLAR 1
              </span>
              <span style={{ fontSize: 18.5, fontWeight: 800, color: PW.ink }}>
                Tree-sitter Full-Repo AST Extraction
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <span style={{ fontFamily: PW.mono, fontSize: 22, fontWeight: 800, color: PW.indigo }}>
                {(1.2 * p1).toFixed(2)} s
              </span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  color: p1 >= 0.99 ? PW.emeraldDeep : PW.indigo,
                  background: p1 >= 0.99 ? PW.tintEmerald : PW.tintIndigo,
                  padding: '4px 14px',
                  borderRadius: 8,
                  border: `1.5px solid ${p1 >= 0.99 ? PW.emerald : PW.indigo}44`,
                }}
              >
                {p1 >= 0.99 ? '✓ 100K LOC PARSED' : 'PARSING REPO...'}
              </span>
            </div>
          </div>

          <div style={{ height: 8, background: PW.border, borderRadius: 4, marginTop: 12, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: `${p1 * 100}%`, background: PW.indigo, borderRadius: 4 }} />
          </div>

          <div style={{ marginTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 14, fontWeight: 700, color: PW.ink2, fontFamily: PW.mono }}>
              Target: 100,000 LOC Python Repository
            </span>
            <span style={{ fontSize: 14, fontWeight: 800, color: PW.indigo, fontFamily: PW.mono }}>
              {Math.round(1840 * p1).toLocaleString()} symbols · {Math.round(9210 * p1).toLocaleString()} reference edges
            </span>
          </div>
        </div>

        {/* ── PILLAR 2: Personalized PageRank Subgraph Pruning ───────────── */}
        <div
          style={{
            background: p2 >= 0.99 ? PW.tintCyan : PW.white,
            border: `2px solid ${p2 >= 0.99 ? PW.cyan : PW.border}`,
            borderRadius: 18,
            padding: '18px 24px',
            boxShadow: p2 >= 0.99 ? PW.glowCyan : PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  background: PW.cyan,
                  color: PW.white,
                  padding: '4px 12px',
                  borderRadius: 8,
                }}
              >
                PILLAR 2
              </span>
              <span style={{ fontSize: 18.5, fontWeight: 800, color: PW.ink }}>
                Personalized PageRank Subgraph Pruning
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <span style={{ fontFamily: PW.mono, fontSize: 22, fontWeight: 800, color: PW.cyan }}>
                {(11.4 * p2).toFixed(1)} ms
              </span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  color: p2 >= 0.99 ? PW.emeraldDeep : PW.cyan,
                  background: p2 >= 0.99 ? PW.tintEmerald : PW.tintCyan,
                  padding: '4px 14px',
                  borderRadius: 8,
                  border: `1.5px solid ${p2 >= 0.99 ? PW.emerald : PW.cyan}44`,
                }}
              >
                {p2 >= 0.99 ? '✓ CONVERGED' : 'RANKING NODES...'}
              </span>
            </div>
          </div>

          <div style={{ height: 8, background: PW.border, borderRadius: 4, marginTop: 12, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: `${p2 * 100}%`, background: PW.cyan, borderRadius: 4 }} />
          </div>

          <div style={{ marginTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 14, fontWeight: 700, color: PW.ink2, fontFamily: PW.mono }}>
              Graph Diffusion: α = 0.85
            </span>
            <span style={{ fontSize: 14, fontWeight: 800, color: PW.cyan, fontFamily: PW.mono }}>
              142 raw hits pruned to Top-15 nodes (&lt; 3.2K tokens) · 97.7% noise cut
            </span>
          </div>
        </div>

        {/* ── PILLAR 3: LibCST Lossless AST Surgery & Compile Gate ───────── */}
        <div
          style={{
            background: p3 >= 0.99 ? PW.tintAmber : PW.white,
            border: `2px solid ${p3 >= 0.99 ? PW.amber : PW.border}`,
            borderRadius: 18,
            padding: '18px 24px',
            boxShadow: p3 >= 0.99 ? PW.glowAmber : PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  background: PW.amber,
                  color: PW.white,
                  padding: '4px 12px',
                  borderRadius: 8,
                }}
              >
                PILLAR 3
              </span>
              <span style={{ fontSize: 18.5, fontWeight: 800, color: PW.ink }}>
                LibCST Lossless AST Surgery &amp; Compile Gate
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <span style={{ fontFamily: PW.mono, fontSize: 22, fontWeight: 800, color: PW.amber }}>
                {(0.8 * p3).toFixed(1)} ms
              </span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  color: p3 >= 0.99 ? PW.emeraldDeep : PW.amber,
                  background: p3 >= 0.99 ? PW.tintEmerald : PW.tintAmber,
                  padding: '4px 14px',
                  borderRadius: 8,
                  border: `1.5px solid ${p3 >= 0.99 ? PW.emerald : PW.amber}44`,
                }}
              >
                {p3 >= 0.99 ? '✓ 100% LOSSLESS' : 'VALIDATING AST...'}
              </span>
            </div>
          </div>

          <div style={{ height: 8, background: PW.border, borderRadius: 4, marginTop: 12, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: `${p3 * 100}%`, background: PW.amber, borderRadius: 4 }} />
          </div>

          <div style={{ marginTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 14, fontWeight: 700, color: PW.ink2, fontFamily: PW.mono }}>
              Syntax Transformation &amp; Pre-Execution Gate
            </span>
            <span style={{ fontSize: 14, fontWeight: 800, color: PW.amber, fontFamily: PW.mono }}>
              0 bytes lost · 100% syntax errors caught pre-disk
            </span>
          </div>
        </div>

        {/* ── PILLAR 4: Isolated Docker Sandbox Execution ─────────────────── */}
        <div
          style={{
            background: p4 >= 0.99 ? PW.tintEmerald : PW.white,
            border: `2px solid ${p4 >= 0.99 ? PW.emerald : PW.border}`,
            borderRadius: 18,
            padding: '18px 24px',
            boxShadow: p4 >= 0.99 ? PW.glowEmerald : PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  background: PW.emerald,
                  color: PW.white,
                  padding: '4px 12px',
                  borderRadius: 8,
                }}
              >
                PILLAR 4
              </span>
              <span style={{ fontSize: 18.5, fontWeight: 800, color: PW.ink }}>
                Isolated Docker Sandbox Execution
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <span style={{ fontFamily: PW.mono, fontSize: 22, fontWeight: 800, color: PW.emeraldDeep }}>
                {Math.round(740 * p4)} ms
              </span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  color: PW.emeraldDeep,
                  background: PW.tintEmerald,
                  padding: '4px 14px',
                  borderRadius: 8,
                  border: `1.5px solid ${PW.emerald}44`,
                }}
              >
                {p4 >= 0.99 ? '✓ 14/14 PASS' : 'EXECUTING PYTEST...'}
              </span>
            </div>
          </div>

          <div style={{ height: 8, background: PW.border, borderRadius: 4, marginTop: 12, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: `${p4 * 100}%`, background: PW.emerald, borderRadius: 4 }} />
          </div>

          <div style={{ marginTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
              <span style={{ fontFamily: PW.mono, fontSize: 13.5, color: PW.ink2, marginRight: 6 }}>pytest:</span>
              {Array.from({ length: 14 }).map((_, i) => (
                <span
                  key={i}
                  style={{
                    fontSize: 12,
                    fontWeight: 800,
                    color: i < testsPassedCount ? PW.emeraldDeep : PW.faint,
                    background: i < testsPassedCount ? PW.tintEmerald : PW.elevated,
                    padding: '2px 6px',
                    borderRadius: 4,
                    border: `1px solid ${i < testsPassedCount ? PW.emerald : PW.border}44`,
                  }}
                >
                  ✓
                </span>
              ))}
            </div>
            <span style={{ fontSize: 14, fontWeight: 800, color: PW.emeraldDeep, fontFamily: PW.mono }}>
              4 GB cgroups · net --none · 0 host contamination
            </span>
          </div>
        </div>

        {/* ── BOTTOM VERIFICATION BANNER ─────────────────────────────────── */}
        <div
          style={{
            background: PW.white,
            border: `2px solid ${allPassed ? PW.emerald : PW.border}`,
            borderRadius: 18,
            padding: '14px 26px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            boxShadow: allPassed ? PW.glowEmerald : PW.shadowCard,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <div
              style={{
                width: 14,
                height: 14,
                borderRadius: 7,
                background: allPassed ? PW.emerald : PW.indigo,
                boxShadow: `0 0 12px ${allPassed ? PW.emerald : PW.indigo}`,
              }}
            />
            <span style={{ fontSize: 15.5, fontWeight: 800, color: PW.ink }}>
              Spike Result: 4/4 Engineering Targets Verified Concurrently on Local Workstation
            </span>
          </div>
          <span
            style={{
              fontSize: 13,
              fontWeight: 800,
              color: PW.emeraldDeep,
              background: PW.tintEmerald,
              padding: '6px 16px',
              borderRadius: 8,
              letterSpacing: '0.04em',
            }}
          >
            READY FOR 320-ROLLOUT SWEEP
          </span>
        </div>
      </div>
    </WidgetCanvas>
  );
};
