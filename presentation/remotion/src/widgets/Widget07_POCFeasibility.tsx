/*
 * Widget07_POCFeasibility — Slide 7 · "Feasibility Spike · Live Architecture Demo"
 *
 * 600-frame (10.0 s @ 60 fps) seamless loop, 1920×1080.
 *
 *  A: Live Code Editor   — deterministic AST symbol parsing.
 *  B: Tree-sitter AST    — Personalized PageRank propagation from query node (11.4 ms).
 *  C: LibCST Syntax Gate — 4-layer validation pipeline (parse, validate, round-trip, sandbox).
 *  Footer Strip          — 4/4 measured micro-benchmarks visible across entire loop.
 *
 * Zero-Blank Invariant: Fully populated at t = 0 (env = 1.0) with seamless periodic loops.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 600; // 10 s @ 60 fps

/* ── static data ─────────────────────────────────────────────────────────── */
const CODE_LINES = [
  'def calculate_tax(',
  '    rate: float,',
  '    base: float,',
  '):',
  '    return base * rate',
];

interface AstNode {
  id: number;
  label: string;
  x: number;
  y: number;
  w: number;
  rank: number;
  query?: boolean;
}

const AST_NODES: AstNode[] = [
  { id: 0, label: 'program', x: 252, y: 48, w: 120, rank: 0.06 },
  { id: 1, label: 'function_def', x: 150, y: 150, w: 140, rank: 0.42, query: true },
  { id: 2, label: 'import_stmt', x: 372, y: 150, w: 120, rank: 0.01 },
  { id: 3, label: 'parameters', x: 95, y: 255, w: 120, rank: 0.16 },
  { id: 4, label: 'arg rate', x: 44, y: 355, w: 86, rank: 0.11 },
  { id: 5, label: 'arg base', x: 146, y: 355, w: 86, rank: 0.11 },
  { id: 6, label: 'compound', x: 340, y: 255, w: 120, rank: 0.08 },
  { id: 7, label: 'return_stmt', x: 340, y: 355, w: 120, rank: 0.06 },
];

const AST_EDGES: [number, number][] = [
  [0, 1],
  [0, 2],
  [1, 3],
  [1, 6],
  [3, 4],
  [3, 5],
  [6, 7],
];

/* ── column A · live code editor ───────────────────────────────────────────── */
const CodeColumn: React.FC<{ t: number }> = ({ t }) => {
  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        top: 156,
        width: 552,
        height: 676,
        background: PW.white,
        border: `1.5px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 24,
        boxSizing: 'border-box',
        opacity: 1.0,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          LIVE CODE · ISSUE.PATCH
        </span>
        <Pill label="python 3.11" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} />
      </div>

      <div
        style={{
          marginTop: 14,
          background: PW.inset,
          border: `1px solid ${PW.border}`,
          borderRadius: 12,
          padding: '16px 18px',
          fontFamily: PW.mono,
          fontSize: 16.5,
          lineHeight: '30px',
          flex: 1,
          boxSizing: 'border-box',
        }}
      >
        {CODE_LINES.map((line, i) => (
          <div key={i} style={{ display: 'flex', gap: 12 }}>
            <span style={{ color: PW.faint, width: 20, textAlign: 'right', fontSize: 13.5, userSelect: 'none' }}>
              {i + 1}
            </span>
            <span style={{ color: PW.ink, fontWeight: 600 }}>{line}</span>
          </div>
        ))}

        <div style={{ height: 1, background: PW.border, margin: '16px 0 14px' }} />

        {/* Patch Application Box */}
        <div
          style={{
            background: PW.tintEmerald,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 10,
            padding: '10px 14px',
            boxShadow: PW.glowEmerald,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
            <span style={{ fontSize: 11.5, fontWeight: 800, color: PW.emeraldDeep, letterSpacing: '0.08em' }}>
              AST REWRITE · LIBCST
            </span>
            <span style={{ fontSize: 11, fontWeight: 800, color: PW.emeraldDeep, background: PW.white, padding: '2px 7px', borderRadius: 4, border: `1px solid ${PW.emerald}` }}>
              0.8 ms
            </span>
          </div>
          <div style={{ fontSize: 13.5, color: PW.emeraldDeep, fontWeight: 700 }}>
            ✓ Type-safe transform: lossless CST round-trip
          </div>
          <div style={{ fontSize: 12, color: PW.muted, marginTop: 3 }}>
            Formatting, comments, and line offsets 100% preserved
          </div>
        </div>
      </div>

      <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 10 }}>
        DETERMINISTIC TREE-SITTER PARSE · ZERO SEMANTIC DRIFT
      </div>
    </div>
  );
};

/* ── column B · Tree-sitter AST + PageRank ────────────────────────────────── */
const AstColumn: React.FC<{ t: number }> = ({ t }) => {
  const pos = (id: number) => AST_NODES.find((n) => n.id === id)!;
  const q = pos(1);
  const ringPulse = 26 + 5 * pulse(t, 2);

  return (
    <div
      style={{
        position: 'absolute',
        left: 680,
        top: 156,
        width: 560,
        height: 676,
        background: PW.white,
        border: `1.5px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 24,
        boxSizing: 'border-box',
        opacity: 1.0,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          TREE-SITTER AST · 8 SYMBOLS
        </span>
        <Pill label="python grammar" color={PW.cyan} tint={PW.tintCyan} border={PW.cyan} size={12} />
      </div>

      <svg width={508} height={560} style={{ display: 'block', marginTop: 6, overflow: 'visible' }}>
        {/* edges */}
        {AST_EDGES.map(([a, b], i) => {
          const A = pos(a);
          const B = pos(b);
          const isQueryEdge = a === 1 || b === 1;
          return (
            <line
              key={i}
              x1={A.x}
              y1={A.y + 18}
              x2={B.x}
              y2={B.y - 18}
              stroke={isQueryEdge ? PW.cyan : PW.borderCard}
              strokeWidth={isQueryEdge ? 2.5 : 1.5}
              opacity={isQueryEdge ? 0.95 : 0.75}
            />
          );
        })}

        {/* PageRank wave rings from query node */}
        {[0, 1].map((k) => {
          const r = 26 + 48 * ((t * 2 + k * 0.5) % 1);
          const op = 0.5 * (1 - ((t * 2 + k * 0.5) % 1));
          return (
            <circle
              key={k}
              cx={q.x}
              cy={q.y}
              r={r}
              fill="none"
              stroke={PW.cyan}
              strokeWidth={1.8}
              opacity={op}
            />
          );
        })}

        {/* Traveling PageRank propagation pulse down query edge (0 -> 1 -> 3) */}
        {(() => {
          const n0 = pos(0);
          const n1 = pos(1);
          const n3 = pos(3);
          const pT = (t * 2) % 1;
          let px = n0.x + (n1.x - n0.x) * (pT * 2);
          let py = n0.y + (n1.y - n0.y) * (pT * 2);
          if (pT >= 0.5) {
            px = n1.x + (n3.x - n1.x) * ((pT - 0.5) * 2);
            py = n1.y + (n3.y - n1.y) * ((pT - 0.5) * 2);
          }
          return (
            <circle cx={px} cy={py} r={4.5} fill={PW.cyan} style={{ filter: PW.glowCyan }} />
          );
        })()}

        {/* nodes */}
        {AST_NODES.map((n) => {
          const isQuery = n.query;
          return (
            <g key={n.id} transform={`translate(${n.x}, ${n.y})`}>
              {isQuery && (
                <circle
                  r={ringPulse}
                  fill="none"
                  stroke={PW.cyan}
                  strokeWidth={2}
                  opacity={0.6 + 0.4 * pulse(t, 2, 0.25)}
                />
              )}
              <rect
                x={-n.w / 2}
                y={-18}
                width={n.w}
                height={36}
                rx={18}
                fill={isQuery ? PW.tintCyan : PW.white}
                stroke={isQuery ? PW.cyan : PW.borderCard}
                strokeWidth={isQuery ? 2.5 : 1.5}
              />
              <text
                x={0}
                y={5}
                textAnchor="middle"
                fontSize={isQuery ? 14.5 : 13.5}
                fontWeight={isQuery ? 900 : 700}
                fill={isQuery ? PW.ink : PW.ink2}
                fontFamily={PW.mono}
              >
                {n.label}
              </text>
              <text
                x={0}
                y={32}
                textAnchor="middle"
                fontSize={11.5}
                fontWeight={800}
                fill={isQuery ? PW.cyan : PW.muted}
                fontFamily={PW.mono}
              >
                {n.rank.toFixed(2)}
              </text>
            </g>
          );
        })}

        <text
          x={254}
          y={495}
          textAnchor="middle"
          fontSize={13}
          fontWeight={800}
          fill={PW.cyan}
          letterSpacing="1.5"
        >
          PERSONALIZED PAGERANK · 11.4 ms CONVERGED
        </text>
        <text
          x={254}
          y={518}
          textAnchor="middle"
          fontSize={12}
          fontWeight={600}
          fill={PW.faint}
        >
          Top-15 subgraph extracted from 1,840 symbol definitions
        </text>
      </svg>
    </div>
  );
};

/* ── column C · LibCST syntax gate state machine ───────────────────────────── */
const GateColumn: React.FC<{ t: number }> = ({ t }) => {
  const activeIdx = Math.floor(t * 4) % 4;

  const steps = [
    {
      title: '1. LibCST Parsing',
      sub: 'libcst.parse_module() · 0.8 ms',
      status: 'VERIFIED',
      color: PW.amberDeep,
      tint: PW.tintAmber,
      border: PW.amber,
    },
    {
      title: '2. Concrete Syntax Validation',
      sub: 'cst.validate_syntax() · zero parse errors',
      status: 'PASS',
      color: PW.electric,
      tint: PW.tintIndigo,
      border: PW.electric,
    },
    {
      title: '3. AST Round-Trip Guarantee',
      sub: '0 bytes lost · exact indentation preserved',
      status: 'LOSSLESS',
      color: PW.cyan,
      tint: PW.tintCyan,
      border: PW.cyan,
    },
    {
      title: '4. Docker Sandbox Execution',
      sub: 'isolated cgroups · 14 tests in 740 ms',
      status: 'PASSED',
      color: PW.emeraldDeep,
      tint: PW.tintEmerald,
      border: PW.emerald,
    },
  ];

  return (
    <div
      style={{
        position: 'absolute',
        left: 1280,
        top: 156,
        width: 552,
        height: 676,
        background: PW.white,
        border: `1.5px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 24,
        boxSizing: 'border-box',
        opacity: 1.0,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          LIBCST SYNTAX GATE & SANDBOX
        </span>
        <Pill label="deterministic · 0 LLM" color={PW.emerald} tint={PW.tintEmerald} border={PW.emerald} size={12} />
      </div>

      <div style={{ flex: 1, marginTop: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
        {steps.map((s, idx) => {
          const isActive = idx === activeIdx;
          return (
            <div
              key={idx}
              style={{
                background: isActive ? s.tint : PW.white,
                border: `1.5px solid ${isActive ? s.border : PW.border}`,
                borderRadius: 12,
                padding: '12px 16px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                boxShadow: isActive ? `0 0 12px ${s.border}33` : 'none',
                transition: 'all 0.2s ease',
              }}
            >
              <div>
                <div style={{ fontSize: 15, fontWeight: 800, color: PW.ink }}>{s.title}</div>
                <div style={{ fontSize: 12.5, fontWeight: 600, color: PW.muted, marginTop: 2 }}>{s.sub}</div>
              </div>
              <span
                style={{
                  fontSize: 12,
                  fontWeight: 800,
                  color: s.color,
                  background: isActive ? PW.white : s.tint,
                  padding: '3px 10px',
                  borderRadius: 999,
                  border: `1px solid ${s.border}`,
                  letterSpacing: '0.04em',
                }}
              >
                ✓ {s.status}
              </span>
            </div>
          );
        })}

        <div style={{ marginTop: 'auto', background: PW.elevated, border: `1px solid ${PW.border}`, borderRadius: 12, padding: '12px 16px' }}>
          <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.ink2, letterSpacing: '0.05em' }}>
            GATE INTEGRITY INVARIANT
          </div>
          <div style={{ fontSize: 12, color: PW.muted, marginTop: 3, lineHeight: 1.45 }}>
            Syntactically invalid patches are blocked in 0.8 ms before hitting Docker — zero broken builds reach the execution sandbox.
          </div>
        </div>
      </div>

      <div style={{ fontFamily: PW.mono, fontSize: 13.5, color: PW.faint, marginTop: 10 }}>
        libcst.parse(patch).validate()
      </div>
    </div>
  );
};

/* ── stage indicator pills (header right) ──────────────────────────────────── */
const STAGES = [
  { label: 'PARSE', color: PW.indigo, tint: PW.tintIndigo },
  { label: 'RANK', color: PW.cyan, tint: PW.tintCyan },
  { label: 'GATE', color: PW.amber, tint: PW.tintAmber },
  { label: 'SANDBOX', color: PW.emerald, tint: PW.tintEmerald },
];

const StagePills: React.FC<{ t: number }> = ({ t }) => {
  const activeIdx = Math.floor(t * 4) % 4;
  return (
    <div style={{ position: 'absolute', right: 88, top: 100, display: 'flex', alignItems: 'center', gap: 8 }}>
      {STAGES.map((s, idx) => {
        const on = idx === activeIdx;
        return (
          <span
            key={s.label}
            style={{
              fontSize: 12,
              fontWeight: 800,
              letterSpacing: '0.1em',
              color: on ? s.color : PW.faint,
              background: on ? s.tint : 'transparent',
              border: `1.5px solid ${on ? s.color : PW.border}`,
              borderRadius: 999,
              padding: '3px 12px',
              boxShadow: on ? PW.glowCyan : 'none',
              transition: 'all 0.15s ease',
            }}
          >
            {s.label}
          </span>
        );
      })}
    </div>
  );
};

/* ── summary strip (permanently visible, active telemetry) ─────────────────── */
const SUMMARY = [
  { label: '1.2 s parse', sub: 'Tree-sitter AST', color: PW.indigo, tint: PW.tintIndigo },
  { label: '11.4 ms rank', sub: 'PageRank Top-15', color: PW.cyan, tint: PW.tintCyan },
  { label: '0.8 ms repair', sub: 'LibCST Syntax Gate', color: PW.amber, tint: PW.tintAmber },
  { label: '740 ms sandbox', sub: 'Docker Sandbox', color: PW.emerald, tint: PW.tintEmerald },
];

const SummaryStrip: React.FC<{ t: number }> = ({ t }) => {
  const activeIdx = Math.floor(t * 4) % 4;
  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        right: 88,
        top: 856,
        display: 'flex',
        alignItems: 'center',
        gap: 16,
        opacity: 1.0,
      }}
    >
      {SUMMARY.map((s, i) => {
        const isActive = i === activeIdx;
        return (
          <div
            key={s.label}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              background: isActive ? s.tint : PW.white,
              border: `1.5px solid ${isActive ? s.color : PW.border}`,
              borderRadius: 999,
              padding: '6px 18px',
              boxShadow: isActive ? `0 0 14px ${s.color}44` : PW.shadowCard,
              transition: 'all 0.2s ease',
            }}
          >
            <span
              style={{
                fontSize: 14,
                fontWeight: 900,
                color: s.color,
                fontVariantNumeric: 'tabular-nums',
              }}
            >
              {s.label}
            </span>
            <span style={{ fontSize: 12, fontWeight: 700, color: PW.muted }}>
              · {s.sub}
            </span>
          </div>
        );
      })}
      <span style={{ flex: 1 }} />
      <span
        style={{
          fontSize: 14.5,
          fontWeight: 800,
          color: PW.emeraldDeep,
          background: PW.tintEmerald,
          border: `1.5px solid ${PW.emerald}`,
          borderRadius: 999,
          padding: '7px 20px',
          boxShadow: PW.glowEmerald,
          letterSpacing: '0.04em',
        }}
      >
        SPIKE · 4/4 MICRO-BENCHMARKS MEASURED
      </span>
    </div>
  );
};

/* ── composition ───────────────────────────────────────────────────────────── */
export const Widget07_POCFeasibility: React.FC = () => {
  const { t } = useLoop(PERIOD);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 07 · Proof-of-Concept"
      title="Tree-sitter → PageRank → LibCST: live feasibility"
      subtitle="parse · rank · gate & repair — micro-benchmarks from our active feasibility spike"
      rightBadge="10.0s · 60 FPS"
    >
      <StagePills t={t} />
      <CodeColumn t={t} />
      <AstColumn t={t} />
      <GateColumn t={t} />
      <SummaryStrip t={t} />
    </WidgetCanvas>
  );
};
