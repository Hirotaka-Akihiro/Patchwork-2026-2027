/*
 * Widget02_ProblemUsers — Slide 2 · "Grep Explosion vs Context Saturation"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1920×1080.
 *  LEFT   — Naive regex grep over a 50k-file repo: 1,420 noisy hits flood the
 *           context window to 100% → red alert "CONTEXT EXCEEDED · HALLUCINATED LINE 412".
 *  RIGHT  — Patchwork AST symbol query: scans the symbol graph, pins the exact
 *           function node in 11.4 ms → emerald "SYMBOL RESOLVED · 32 TOKENS".
 *
 * Zero-Blank Invariant: Fully populated at t = 0 (env = 1.0) with seamless periodic loops.
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  blink,
  countTo,
  easeOutExpo,
  lerpProg,
  prog,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 360; // 6 s @ 60 fps

/* ── static data ─────────────────────────────────────────────────────────── */
const NOISY_HITS: { file: string; line: string }[] = [
  { file: 'src/tax/calc_tax.py:12', line: '# TODO: refactor calc_tax' },
  { file: 'src/tax/edge_cases.py:88', line: 'calc_tax_rate = 0.07' },
  { file: 'tests/test_calc_tax.py:412', line: 'assert calc_tax(0.2, 0) == 0  # flaky' },
  { file: 'docs/2019/notes.txt:33', line: '"calc_tax mentioned in prose"' },
  { file: 'vendor/lax/vendor_lax.py:201', line: 'def calc_tax_rate(...)' },
  { file: '… 1,414 more matches — context saturated', line: '' },
];

const CMD = 'rg -e "calc_tax|tax" ./';
const QUERY = 'resolveSymbol("calc_tax")';

/* ── Left: naive grep ─────────────────────────────────────────────────────── */
const RepoField: React.FC<{ t: number }> = ({ t }) => {
  const cols = 21;
  const rows = 5;
  const cells: React.ReactNode[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const i = r * cols + c;
      const ph = (i * 0.37) % 1;
      const on = Math.max(0, Math.sin(TAU * (2 * t + ph)));
      const a = 0.22 + 0.78 * on;
      cells.push(
        <rect
          key={i}
          x={c * 36 + 4}
          y={r * 36 + 4}
          width={28}
          height={28}
          rx={6}
          fill={a > 0.75 ? PW.ruby : PW.border}
          opacity={a > 0.75 ? a : 0.75}
        />,
      );
    }
  }
  return <svg width={744} height={180} style={{ display: 'block' }}>{cells}</svg>;
};

const NaivePanel: React.FC<{ t: number }> = ({ t }) => {
  const pScan = Math.min(1, (t % 1) / 0.72);
  const hits = Math.round(140 + 1280 * Math.pow(pScan, 0.6));
  const pct = Math.min(100, Math.round(38 + 61 * pScan));
  const ctxColor = pct >= 90 ? PW.ruby : PW.amber;

  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        top: 12,
        width: 816,
        height: 856,
        background: PW.white,
        border: `1.5px solid ${pct >= 90 ? PW.ruby : PW.border}`,
        borderRadius: 18,
        boxShadow: pct >= 90 ? PW.glowRuby : PW.shadowCard,
        padding: 30,
        boxSizing: 'border-box',
        opacity: 1.0,
      }}
    >
      {/* header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <Pill label="Naive Grep" color={PW.ruby} tint={PW.tintRuby} border={PW.ruby} opacity={1.0} />
          <span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>50,000-file repo · full-text scan</span>
        </div>
        <span style={{ fontSize: 13, fontWeight: 800, color: PW.ruby, background: PW.tintRuby, padding: '4px 10px', borderRadius: 6, border: `1px solid ${PW.ruby}55` }}>
          FLAT TEXT SEARCH
        </span>
      </div>

      {/* repo dot field */}
      <div style={{ marginTop: 20, background: PW.elevated, border: `1px solid ${PW.border}`, borderRadius: 12, padding: '10px 12px' }}>
        <RepoField t={t} />
        <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 4 }}>
          EVERY FILE SCANNED · ZERO AST FILTERING · 50,000 NODES TRAVERSED
        </div>
      </div>

      {/* terminal */}
      <div
        style={{
          marginTop: 18,
          background: PW.inset,
          border: `1px solid ${PW.border}`,
          borderRadius: 12,
          padding: '16px 18px',
          fontFamily: PW.mono,
          height: 300,
          boxSizing: 'border-box',
          overflow: 'hidden',
          position: 'relative',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <span style={{ fontSize: 14, color: PW.muted, fontWeight: 700, letterSpacing: '0.08em' }}>TERMINAL</span>
          <span
            style={{
              fontSize: 14,
              fontWeight: 800,
              color: PW.ruby,
              background: PW.tintRuby,
              border: `1px solid ${PW.ruby}`,
              borderRadius: 999,
              padding: '3px 12px',
            }}
          >
            {hits.toLocaleString()} HITS
          </span>
        </div>

        <div style={{ fontSize: 16, color: PW.ink, fontWeight: 700, marginBottom: 12 }}>
          <span style={{ color: PW.faint }}>$ </span>
          {CMD}
        </div>

        {NOISY_HITS.map((h, i) => {
          const isErrorLine = i === 2;
          return (
            <div
              key={i}
              style={{
                fontSize: 14.5,
                lineHeight: '26px',
                color: isErrorLine ? PW.ruby : PW.ink2,
                fontWeight: isErrorLine ? 800 : 500,
                display: 'flex',
                gap: 12,
                background: isErrorLine ? PW.tintRuby : 'transparent',
                borderRadius: 4,
                padding: '0 6px',
              }}
            >
              <span style={{ color: isErrorLine ? PW.ruby : PW.muted, width: 220, flexShrink: 0 }}>
                • {h.file}
              </span>
              <span style={{ color: isErrorLine ? PW.rubyDeep : PW.ink }}>{h.line}</span>
            </div>
          );
        })}
      </div>

      {/* context window bar */}
      <div style={{ marginTop: 20 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
          <span style={{ fontSize: 13, fontWeight: 800, color: PW.muted, letterSpacing: '0.08em' }}>
            CONTEXT WINDOW · 128K TOKENS
          </span>
          <span style={{ fontSize: 15, fontWeight: 900, color: ctxColor, fontVariantNumeric: 'tabular-nums' }}>
            {pct}%
          </span>
        </div>
        <div style={{ height: 10, background: PW.border, borderRadius: 999, overflow: 'hidden' }}>
          <div
            style={{
              height: '100%',
              width: `${pct}%`,
              background: ctxColor,
              borderRadius: 999,
              boxShadow: pct >= 90 ? PW.glowRuby : 'none',
              transition: 'width 0.1s linear',
            }}
          />
        </div>
      </div>

      {/* red alert banner */}
      <div style={{ marginTop: 18 }}>
        <div
          style={{
            background: PW.tintRuby,
            border: `1.5px solid ${PW.ruby}`,
            borderRadius: 12,
            padding: '13px 18px',
            fontSize: 16.5,
            fontWeight: 800,
            color: PW.rubyDeep,
            boxShadow: PW.glowRuby,
            letterSpacing: '0.02em',
          }}
        >
          ⚠ CONTEXT EXCEEDED — HALLUCINATED LINE 412 (1,420 UNRELATED MATCHES)
        </div>
      </div>

      {/* footer tag */}
      <div style={{ position: 'absolute', left: 30, bottom: 26, fontSize: 13, color: PW.faint, fontWeight: 700, letterSpacing: '0.1em' }}>
        TEXT SEMANTICS: NONE · BLIND REGEX GREP
      </div>
    </div>
  );
};

/* ── Right: Patchwork AST symbol query ───────────────────────────────────── */
const AST_NODES = [
  { id: 0, label: 'module', x: 378, y: 44, target: false },
  { id: 1, label: 'import_stmt', x: 124, y: 140, target: false },
  { id: 2, label: 'fn calculate_tax', x: 378, y: 140, target: true },
  { id: 3, label: 'fn apply', x: 632, y: 140, target: false },
  { id: 4, label: 'fn helper', x: 270, y: 248, target: false },
  { id: 5, label: 'class TaxTable', x: 486, y: 248, target: false },
];

const AST_EDGES: [number, number][] = [
  [0, 1],
  [0, 2],
  [0, 3],
  [2, 4],
  [2, 5],
];

const AstGraph: React.FC<{ t: number }> = ({ t }) => {
  const pos = (id: number) => AST_NODES.find((n) => n.id === id)!;
  const pulseScale = 1.0 + 0.04 * pulse(t, 2);

  return (
    <svg width={744} height={310} style={{ display: 'block', overflow: 'visible' }}>
      {/* connecting edges */}
      {AST_EDGES.map(([a, b], i) => {
        const A = pos(a);
        const B = pos(b);
        const isTargetEdge = a === 0 && b === 2;
        return (
          <line
            key={i}
            x1={A.x}
            y1={A.y}
            x2={B.x}
            y2={B.y}
            stroke={isTargetEdge ? PW.emerald : PW.borderCard}
            strokeWidth={isTargetEdge ? 2.8 : 1.8}
            strokeDasharray={isTargetEdge ? 'none' : '4 4'}
          />
        );
      })}

      {/* Traveling AST Query Photon down target edge (module -> fn calculate_tax) */}
      {(() => {
        const modNode = pos(0);
        const targetNode = pos(2);
        const beamT = (2 * t) % 1;
        const bx = modNode.x + (targetNode.x - modNode.x) * beamT;
        const by = modNode.y + (targetNode.y - modNode.y) * beamT;
        return (
          <g>
            <circle cx={bx} cy={by} r={8} fill={PW.emerald} opacity={0.3} />
            <circle cx={bx} cy={by} r={4.5} fill={PW.emerald} style={{ filter: PW.glowEmerald }} />
          </g>
        );
      })()}

      {/* 6 AST nodes */}
      {AST_NODES.map((n) => {
        const isTarget = n.target;
        const width = isTarget ? 176 : 140;
        const height = isTarget ? 44 : 38;
        return (
          <g
            key={n.id}
            transform={`translate(${n.x}, ${n.y}) scale(${isTarget ? pulseScale : 1})`}
          >
            {/* Target Halo */}
            {isTarget && (
              <rect
                x={-(width / 2 + 6)}
                y={-(height / 2 + 6)}
                width={width + 12}
                height={height + 12}
                rx={24}
                fill="none"
                stroke={PW.emerald}
                strokeWidth={2}
                opacity={0.6 + 0.4 * pulse(t, 2)}
              />
            )}

            {/* Pill Shape */}
            <rect
              x={-width / 2}
              y={-height / 2}
              width={width}
              height={height}
              rx={height / 2}
              fill={isTarget ? PW.tintEmerald : PW.white}
              stroke={isTarget ? PW.emerald : PW.borderCard}
              strokeWidth={isTarget ? 2.5 : 1.5}
            />

            {/* Label */}
            <text
              x={0}
              y={5}
              textAnchor="middle"
              fontSize={isTarget ? 16.5 : 15}
              fontWeight={isTarget ? 900 : 700}
              fill={isTarget ? PW.emeraldDeep : PW.ink}
              fontFamily={PW.mono}
            >
              {n.label}
            </text>
          </g>
        );
      })}

      {/* Latency chip anchored next to target node */}
      <g transform="translate(490, 102)">
        <rect x={0} y={-14} width={96} height={30} rx={15} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={48} y={5} textAnchor="middle" fontSize={14.5} fontWeight={900} fill={PW.emeraldDeep} fontFamily={PW.mono}>
          11.4 ms
        </text>
      </g>
    </svg>
  );
};

const PatchworkPanel: React.FC<{ t: number }> = ({ t }) => {
  return (
    <div
      style={{
        position: 'absolute',
        left: 1016,
        top: 12,
        width: 816,
        height: 856,
        background: PW.white,
        border: `1.5px solid ${PW.emerald}`,
        borderRadius: 18,
        boxShadow: PW.glowEmerald,
        padding: 30,
        boxSizing: 'border-box',
        opacity: 1.0,
      }}
    >
      {/* header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <Pill label="Patchwork · AST Symbol Query" color={PW.emerald} tint={PW.tintEmerald} border={PW.emerald} opacity={1.0} />
          <span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>one symbol · exact node</span>
        </div>
        <span style={{ fontSize: 13, fontWeight: 800, color: PW.emeraldDeep, background: PW.tintEmerald, padding: '4px 10px', borderRadius: 6, border: `1px solid ${PW.emerald}55` }}>
          STRUCTURAL GRAPH
        </span>
      </div>

      {/* query line */}
      <div
        style={{
          marginTop: 20,
          background: PW.inset,
          border: `1px solid ${PW.border}`,
          borderRadius: 12,
          padding: '14px 18px',
          fontFamily: PW.mono,
          fontSize: 18,
          fontWeight: 700,
          color: PW.ink,
        }}
      >
        <span style={{ color: PW.faint }}>$ </span>
        {QUERY}
        <span style={{ color: PW.emerald, marginLeft: 6 }}>✓</span>
      </div>

      {/* AST graph */}
      <div style={{ marginTop: 8, position: 'relative' }}>
        <AstGraph t={t} />
        <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 2 }}>
          SYMBOL GRAPH · 6 NODES · QUERY PINPOINTED DIRECTLY TO TARGET FUNCTION
        </div>
      </div>

      {/* metric tiles */}
      <div style={{ display: 'flex', gap: 18, marginTop: 14 }}>
        <div
          style={{
            flex: 1,
            background: PW.elevated,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 12,
            padding: '18px 22px',
            boxShadow: PW.glowEmerald,
          }}
        >
          <div style={{ fontSize: 44, fontWeight: 900, color: PW.emeraldDeep, fontVariantNumeric: 'tabular-nums', lineHeight: 1.1 }}>
            32
          </div>
          <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.1em', marginTop: 6 }}>TOKENS INJECTED</div>
          <div style={{ fontSize: 13, color: PW.faint, marginTop: 3 }}>vs 1,420 noisy lines in regex</div>
        </div>
        <div style={{ flex: 1, background: PW.elevated, border: `1px solid ${PW.border}`, borderRadius: 12, padding: '18px 22px' }}>
          <div style={{ fontSize: 44, fontWeight: 900, color: PW.ink, fontVariantNumeric: 'tabular-nums', lineHeight: 1.1 }}>
            11.4 <span style={{ fontSize: 24, fontWeight: 700, color: PW.muted }}>ms</span>
          </div>
          <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.1em', marginTop: 6 }}>LOOKUP LATENCY</div>
          <div style={{ fontSize: 13, color: PW.faint, marginTop: 3 }}>single symbol, one AST traversal</div>
        </div>
      </div>

      {/* emerald success badge */}
      <div style={{ marginTop: 18 }}>
        <div
          style={{
            background: PW.tintEmerald,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 12,
            padding: '13px 18px',
            fontSize: 16.5,
            fontWeight: 800,
            color: PW.emeraldDeep,
            boxShadow: PW.glowEmerald,
            letterSpacing: '0.02em',
          }}
        >
          ✓ SYMBOL RESOLVED — EXACT NODE, 32 TOKENS, ZERO CONTEXT BLOAT
        </div>
      </div>

      {/* footer tag */}
      <div style={{ position: 'absolute', left: 30, bottom: 26, fontSize: 13, color: PW.faint, fontWeight: 700, letterSpacing: '0.1em' }}>
        STRUCTURAL SEMANTICS: TREE-SITTER AST SYMBOL RESOLUTION
      </div>
    </div>
  );
};

/* ── Center VS medallion ──────────────────────────────────────────────────── */
const VsMedallion: React.FC<{ t: number }> = ({ t }) => (
  <svg
    width={140}
    height={140}
    style={{ position: 'absolute', left: 890, top: 410, opacity: 1.0 }}
    viewBox="0 0 140 140"
  >
    <circle cx={70} cy={70} r={34 + 5 * pulse(t, 2)} fill="none" stroke={PW.electric} strokeWidth={1.5} opacity={0.4} />
    <circle cx={70} cy={70} r={30} fill={PW.white} stroke={PW.electric} strokeWidth={2.5} style={{ filter: PW.glowIndigo }} />
    <text x={70} y={76} textAnchor="middle" fontSize={16} fontWeight={900} fill={PW.ink} letterSpacing="1">
      VS
    </text>
  </svg>
);

/* ── Composition ──────────────────────────────────────────────────────────── */
export const Widget02_ProblemUsers: React.FC = () => {
  const { t } = useLoop(PERIOD);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 02 · Problem"
      title="Naive grep drowns the context — an AST lookup doesn't"
      subtitle="One symbol needed from a 50k-file repository"
      rightBadge="6.0s · 60 FPS"
    >
      <div style={{ position: 'absolute', left: 959.5, top: 12, bottom: 36, width: 1, background: PW.border, opacity: 1.0 }} />
      <NaivePanel t={t} />
      <PatchworkPanel t={t} />
      <VsMedallion t={t} />
    </WidgetCanvas>
  );
};
