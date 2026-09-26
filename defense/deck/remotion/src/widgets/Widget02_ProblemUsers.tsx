/*
 * Widget02_ProblemUsers — Slide 2 · "Failure Modes of Naive Coding Agents"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000.
 *
 * EXECUTIVE, ULTRA-LEGIBLE REDESIGN FOR 30-SECOND BACK-OF-CLASS PROJECTION:
 * - High-contrast split comparison:
 *     LEFT:  Naive Full-Text Grep -> 1,420 Matches / 38 Files -> 245K Context Saturation -> Attention Collapse
 *     RIGHT: Patchwork CodeKG -> Exact Symbol Node -> 1 Node (32 Tokens) -> 99.8% Noise Eliminated (2.1 ms)
 * - Large typography (20px - 64px), high contrast, zero tiny microtext terminal logs.
 * - Ample whitespace and instant visual comprehension.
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

export const Widget02_ProblemUsers: React.FC = () => {
  const { frame } = useLoop(PERIOD);
  const t = (frame % PERIOD) / PERIOD;

  // Seamless activity envelope
  const act = clamp01(t / 0.03) * (1 - clamp01((t - 0.97) / 0.03));

  // Animation timeline across 360 frames (0.0 -> 1.0)
  // Phase 1 (0.00 - 0.35): Grep fires, counter explodes to 1,420
  // Phase 2 (0.35 - 0.65): Context bar floods to 100%, triggers attention collapse
  // Phase 3 (0.65 - 0.95): CodeKG resolves exact AST node, 99.8% noise eliminated
  const grepProgress = easeOutExpo(clamp01((t - 0.05) / 0.28)) * act;
  const matchCount = Math.round(1420 * grepProgress);

  const floodProgress = easeInOutSine(clamp01((t - 0.30) / 0.25)) * act;
  const isCollapsed = floodProgress > 0.85;

  const astProgress = easeOutExpo(clamp01((t - 0.45) / 0.28)) * act;
  const nodePulsing = Math.sin(frame * 0.12) * 0.5 + 0.5;

  return (
    <WidgetCanvas
      t={t}
      title="Symbol Resolution: Full-Text Grep vs. Structural CodeKG"
      badge="Root Failure Mode · SWE-bench Pro"
      badgeColor={PW.ruby}
    >
      <div
        style={{
          padding: '24px 32px 32px',
          height: '100%',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        {/* ── TOP SPLIT VIEW ────────────────────────────────────────────── */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 28, flex: 1 }}>
          
          {/* ── LEFT PANEL: NAIVE FULL-TEXT GREP ──────────────────────────── */}
          <div
            style={{
              background: PW.white,
              border: `2px solid ${isCollapsed ? PW.ruby : PW.border}`,
              borderRadius: 20,
              padding: '28px 24px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxShadow: isCollapsed ? `0 0 24px ${PW.ruby}22` : PW.shadowCard,
              transition: 'border-color 0.3s',
            }}
          >
            {/* Header Badge */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  fontFamily: PW.mono,
                  color: PW.ruby,
                  background: PW.tintRuby,
                  padding: '6px 14px',
                  borderRadius: 999,
                  border: `1px solid ${PW.ruby}44`,
                }}
              >
                NAIVE KEYWORD GREP
              </span>
              <span style={{ fontSize: 13, fontWeight: 700, color: PW.muted, fontFamily: PW.mono }}>
                SWE-AGENT BASELINE
              </span>
            </div>

            {/* Query Box */}
            <div
              style={{
                background: PW.card,
                border: `1.5px solid ${PW.border}`,
                borderRadius: 12,
                padding: '12px 18px',
                fontFamily: PW.mono,
                fontSize: 18,
                fontWeight: 700,
                color: PW.ink,
                marginTop: 12,
              }}
            >
              $ rg -i "calc_tax" ./
            </div>

            {/* Huge Exploding Counter */}
            <div
              style={{
                textAlign: 'center',
                padding: '16px 0',
              }}
            >
              <div
                style={{
                  fontSize: 68,
                  fontWeight: 900,
                  color: PW.ruby,
                  fontFamily: PW.mono,
                  lineHeight: 1,
                  letterSpacing: '-0.02em',
                }}
              >
                {matchCount.toLocaleString()}
              </div>
              <div
                style={{
                  fontSize: 20,
                  fontWeight: 800,
                  color: PW.ink,
                  marginTop: 8,
                }}
              >
                Matches Across 38 Files
              </div>
              <div
                style={{
                  fontSize: 15,
                  fontWeight: 700,
                  color: PW.muted,
                  marginTop: 4,
                }}
              >
                99.3% False Positive Noise
              </div>
            </div>

            {/* Context Saturation Gauge */}
            <div
              style={{
                background: PW.card,
                borderRadius: 14,
                padding: '16px',
                border: `1.5px solid ${PW.border}`,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                <span style={{ fontSize: 13, fontWeight: 800, color: PW.ink }}>
                  CONTEXT WINDOW LOAD
                </span>
                <span style={{ fontSize: 13, fontWeight: 800, fontFamily: PW.mono, color: PW.ruby }}>
                  {Math.round(245 * floodProgress)}K / 245K
                </span>
              </div>
              <div
                style={{
                  height: 14,
                  background: PW.border,
                  borderRadius: 7,
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    height: '100%',
                    width: `${floodProgress * 100}%`,
                    background: floodProgress > 0.8 ? PW.ruby : PW.amber,
                    borderRadius: 7,
                  }}
                />
              </div>
              <div
                style={{
                  marginTop: 10,
                  fontSize: 13,
                  fontWeight: 800,
                  color: isCollapsed ? PW.ruby : PW.muted,
                  textAlign: 'center',
                }}
              >
                {isCollapsed ? '⚠ ATTENTION COLLAPSE (LOST IN THE MIDDLE)' : 'Ingesting full-file dumps...'}
              </div>
            </div>

            {/* Bottom Failure Pill */}
            <div
              style={{
                background: PW.tintRuby,
                border: `1.5px solid ${PW.ruby}66`,
                borderRadius: 12,
                padding: '10px 16px',
                textAlign: 'center',
                fontSize: 14,
                fontWeight: 800,
                color: PW.ruby,
              }}
            >
              RESULT: HALLUCINATED DIFF · PATCH REJECTED
            </div>
          </div>

          {/* ── RIGHT PANEL: PATCHWORK CODEKG ─────────────────────────────── */}
          <div
            style={{
              background: PW.white,
              border: `2px solid ${astProgress > 0.8 ? PW.emerald : PW.indigo}`,
              borderRadius: 20,
              padding: '28px 24px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxShadow: astProgress > 0.8 ? `0 0 24px ${PW.emerald}22` : PW.shadowCard,
            }}
          >
            {/* Header Badge */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  fontFamily: PW.mono,
                  color: PW.emeraldDeep,
                  background: PW.tintEmerald,
                  padding: '6px 14px',
                  borderRadius: 999,
                  border: `1px solid ${PW.emerald}44`,
                }}
              >
                PATCHWORK CODEKG (M1–M2)
              </span>
              <span style={{ fontSize: 13, fontWeight: 700, color: PW.muted, fontFamily: PW.mono }}>
                TREE-SITTER + PPR
              </span>
            </div>

            {/* Query Box */}
            <div
              style={{
                background: PW.tintIndigo,
                border: `1.5px solid ${PW.indigo}44`,
                borderRadius: 12,
                padding: '12px 18px',
                fontFamily: PW.mono,
                fontSize: 18,
                fontWeight: 700,
                color: PW.indigo,
                marginTop: 12,
              }}
            >
              CodeKG.resolve("calc_tax")
            </div>

            {/* Tree-sitter SVG AST Visualization */}
            <div
              style={{
                height: 120,
                background: PW.card,
                borderRadius: 14,
                border: `1.5px solid ${PW.border}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                position: 'relative',
              }}
            >
              <svg width="460" height="100" viewBox="0 0 460 100">
                {/* Connecting Lines */}
                <line x1="80" y1="50" x2="210" y2="50" stroke={PW.border} strokeWidth="3" />
                <line x1="210" y1="50" x2="350" y2="50" stroke={PW.emerald} strokeWidth="3" strokeDasharray="4 2" />

                {/* Node 1: Module */}
                <rect x="10" y="25" width="130" height="50" rx="10" fill={PW.white} stroke={PW.border} strokeWidth="2" />
                <text x="75" y="47" textAnchor="middle" fontSize="12" fontWeight="700" fill={PW.muted}>MODULE</text>
                <text x="75" y="64" textAnchor="middle" fontSize="13" fontWeight="800" fill={PW.ink}>tax_core.py</text>

                {/* Node 2: Class */}
                <rect x="160" y="25" width="120" height="50" rx="10" fill={PW.white} stroke={PW.border} strokeWidth="2" />
                <text x="220" y="47" textAnchor="middle" fontSize="12" fontWeight="700" fill={PW.muted}>CLASS</text>
                <text x="220" y="64" textAnchor="middle" fontSize="13" fontWeight="800" fill={PW.ink}>TaxService</text>

                {/* Node 3: Target Function */}
                <rect
                  x="300"
                  y="20"
                  width="150"
                  height="60"
                  rx="12"
                  fill={PW.tintEmerald}
                  stroke={PW.emerald}
                  strokeWidth="3"
                  style={{
                    filter: `drop-shadow(0 0 ${8 * nodePulsing}px ${PW.emerald}88)`,
                  }}
                />
                <text x="375" y="44" textAnchor="middle" fontSize="12" fontWeight="800" fill={PW.emeraldDeep}>★ TARGET NODE</text>
                <text x="375" y="64" textAnchor="middle" fontSize="15" fontWeight="900" fill={PW.emeraldDeep} fontFamily={PW.mono}>
                  def calc_tax()
                </text>
              </svg>
            </div>

            {/* Extracted Slice Metric */}
            <div
              style={{
                textAlign: 'center',
                padding: '4px 0',
              }}
            >
              <div
                style={{
                  fontSize: 64,
                  fontWeight: 900,
                  color: PW.emeraldDeep,
                  fontFamily: PW.mono,
                  lineHeight: 1,
                  letterSpacing: '-0.02em',
                }}
              >
                1 Node
              </div>
              <div
                style={{
                  fontSize: 20,
                  fontWeight: 800,
                  color: PW.ink,
                  marginTop: 6,
                }}
              >
                Exact 32-Token Node Slice
              </div>
              <div
                style={{
                  fontSize: 15,
                  fontWeight: 800,
                  color: PW.emeraldDeep,
                  marginTop: 4,
                }}
              >
                99.8% Irrelevant Tokens Stripped · 2.1 ms Query
              </div>
            </div>

            {/* Bottom Pass Pill */}
            <div
              style={{
                background: PW.tintEmerald,
                border: `1.5px solid ${PW.emerald}66`,
                borderRadius: 12,
                padding: '10px 16px',
                textAlign: 'center',
                fontSize: 14,
                fontWeight: 800,
                color: PW.emeraldDeep,
              }}
            >
              RESULT: ZERO DRIFT · CLEAN AST SURGERY
            </div>
          </div>
        </div>

        {/* ── BOTTOM SUMMARY STRIP ──────────────────────────────────────── */}
        <div
          style={{
            marginTop: 24,
            background: PW.card,
            border: `1.5px solid ${PW.border}`,
            borderRadius: 16,
            padding: '14px 28px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
            <span style={{ fontSize: 13, fontWeight: 800, color: PW.muted, letterSpacing: '0.06em' }}>
              EMPIRICAL DELTA
            </span>
            <span style={{ fontSize: 15, fontWeight: 800, color: PW.ink }}>
              1,420 Full-Text Grep Hits → 1 AST Node (<span style={{ color: PW.emeraldDeep }}>3.5K Tokens Top-15 Subgraph</span>)
            </span>
          </div>
          <span
            style={{
              fontSize: 13,
              fontWeight: 800,
              fontFamily: PW.mono,
              color: PW.indigo,
              background: PW.tintIndigo,
              padding: '4px 14px',
              borderRadius: 8,
            }}
          >
            RESOLVES LOST-IN-THE-MIDDLE COLLAPSE
          </span>
        </div>
      </div>
    </WidgetCanvas>
  );
};
