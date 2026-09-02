/*
 * Widget07_POCFeasibility — Slide 7 · "Working Tree-sitter & LibCST Feasibility"
 *
 * 600-frame (10.0 s @ 60 fps) seamless loop, 1920×1080.
 *
 *  STAGE 1 (PARSE)   — live code types in; the Tree-sitter AST builds node
 *                      by node.
 *  STAGE 2 (RANK)    — personalized PageRank propagates from the query node
 *                      (wave rings + rank values on every symbol node).
 *  STAGE 3 (GATE)    — a malformed LLM patch (stray ")") is intercepted by
 *                      the deterministic LibCST gate, auto-repaired
 *                      (1 edit · 0.8 ms), and the sandbox comes up READY.
 *
 *  Seamlessness: all blinks/waves use integer cycles per loop; one-shot
 *  narrative steps are masked by the master envelope, which is exactly 0 at
 *  t = 0 and t = 1 (identical boundary frames).
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  blink,
  lerpProg,
  loopEnvelope,
  prog,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 600; // 10 s @ 60 fps

/* ── stage 1: code lines (typed in) ───────────────────────────────────────── */
const CODE_LINES = ['def calculate_tax(', '    rate: float,', '    base: float,', '):', '    return base * rate'];
const TOTAL_CHARS = CODE_LINES.reduce((a, l) => a + l.length, 0);

/* ── stage 2: AST model ────────────────────────────────────────────────────── */
interface AstNode {
  id: number;
  label: string;
  x: number;
  y: number;
  rank: number;
  at: number; // build time
  rAt: number; // rank-reveal time
  query?: boolean;
}
const AST_NODES: AstNode[] = [
  { id: 0, label: 'program', x: 252, y: 55, rank: 0.06, at: 0.1, rAt: 0.33 },
  { id: 1, label: 'function_def', x: 150, y: 165, rank: 0.42, at: 0.13, rAt: 0.3, query: true },
  { id: 2, label: 'import_stmt', x: 372, y: 165, rank: 0.01, at: 0.16, rAt: 0.51 },
  { id: 3, label: 'parameters', x: 76, y: 285, rank: 0.16, at: 0.19, rAt: 0.36 },
  { id: 4, label: 'arg rate', x: 52, y: 400, rank: 0.11, at: 0.22, rAt: 0.39 },
  { id: 5, label: 'arg base', x: 148, y: 400, rank: 0.11, at: 0.24, rAt: 0.42 },
  { id: 6, label: 'compound', x: 288, y: 285, rank: 0.08, at: 0.26, rAt: 0.45 },
  { id: 7, label: 'return_stmt', x: 288, y: 400, rank: 0.06, at: 0.28, rAt: 0.48 },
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
const CodeColumn: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const chars = Math.floor(TOTAL_CHARS * lerpProg(t, 0.03, 0.16));
  let offset = 0;
  const rendered = CODE_LINES.map((line, i) => {
    const shown = Math.max(0, Math.min(line.length, chars - offset));
    offset += line.length;
    return { line, shown, full: shown >= line.length };
  });

  const patchOn = prog(t, 0.52, 0.57);
  const patchOut = 1 - lerpProg(t, 0.68, 0.73);
  const fixOn = prog(t, 0.72, 0.77);

  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        top: 20,
        width: 552,
        height: 820,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 26,
        boxSizing: 'border-box',
        opacity: env,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>LIVE CODE · issue.patch</span>
        <Pill label="python" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} />
      </div>

      <div style={{ marginTop: 18, fontFamily: PW.mono, fontSize: 19, lineHeight: 1.75, flex: 1 }}>
        {rendered.map((r, i) => (
          <div key={i} style={{ display: 'flex', gap: 14, opacity: r.shown > 0 || r.full ? 1 : 0.25 }}>
            <span style={{ color: PW.faint, width: 18, textAlign: 'right', fontSize: 13.5 }}>{i + 1}</span>
            <span style={{ color: r.full ? PW.ink : PW.ink2 }}>{r.line.slice(0, r.shown)}</span>
          </div>
        ))}

        {/* malformed LLM patch (red) */}
        <div
          style={{
            display: 'flex',
            gap: 14,
            marginTop: 14,
            opacity: patchOn * patchOut,
            transform: `translateX(${(1 - patchOn) * -12}px)`,
          }}
        >
          <span style={{ color: PW.ruby, width: 18, textAlign: 'right', fontSize: 13.5 }}>6</span>
          <span
            style={{
              background: PW.tintRuby,
              borderLeft: `3px solid ${PW.ruby}`,
              padding: '3px 10px',
              color: PW.rubyDeep,
              fontWeight: 700,
            }}
          >
            {'    return base * rate)'}
          </span>
        </div>
        <div style={{ marginTop: 8, opacity: patchOn * patchOut }}>
          <Pill label="patch v2 · LLM output" color={PW.ruby} tint={PW.tintRuby} border={PW.ruby} size={11.5} />
        </div>

        {/* repaired line (green) */}
        <div
          style={{
            display: 'flex',
            gap: 14,
            marginTop: 14,
            opacity: fixOn,
            transform: `translateY(${(1 - fixOn) * 8}px)`,
          }}
        >
          <span style={{ color: PW.emerald, width: 18, textAlign: 'right', fontSize: 13.5 }}>6′</span>
          <span
            style={{
              background: PW.tintEmerald,
              borderLeft: `3px solid ${PW.emerald}`,
              padding: '3px 10px',
              color: PW.emeraldDeep,
              fontWeight: 700,
            }}
          >
            {'    return base * rate'}
          </span>
        </div>
        <div style={{ marginTop: 8, opacity: fixOn }}>
          <Pill label="repaired · LibCST" color={PW.emerald} tint={PW.tintEmerald} border={PW.emerald} size={11.5} />
        </div>
      </div>

      <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 12 }}>
        DETERMINISTIC PARSE · NO SEMANTIC MAGIC
      </div>
    </div>
  );
};

/* ── column B · Tree-sitter AST + PageRank ────────────────────────────────── */
const AstColumn: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const pos = (id: number) => AST_NODES.find((n) => n.id === id)!;
  const rankActive = t > 0.28;
  const q = pos(1);
  const ringPulse = 30 + 6 * pulse(t, 2);

  return (
    <div
      style={{
        position: 'absolute',
        left: 680,
        top: 20,
        width: 560,
        height: 820,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 26,
        boxSizing: 'border-box',
        opacity: env,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>TREE-SITTER AST · 8 SYMBOLS</span>
        <Pill label="python grammar" color={PW.cyan} tint={PW.tintCyan} border={PW.cyan} size={12} />
      </div>

      <svg width={504} height={640} style={{ display: 'block', marginTop: 10 }}>
        {/* edges */}
        {AST_EDGES.map(([a, b], i) => {
          const A = pos(a);
          const B = pos(b);
          const p = prog(t, Math.max(A.at, B.at) - 0.02, Math.max(A.at, B.at) + 0.02, (x) => x);
          const lit = rankActive && (a === 1 || b === 1);
          return (
            <line
              key={i}
              x1={A.x}
              y1={A.y + 22}
              x2={B.x}
              y2={B.y - 22}
              stroke={lit ? PW.cyan : PW.borderCard}
              strokeWidth={lit ? 2.2 : 1.5}
              opacity={p * (lit ? 0.85 : 1)}
            />
          );
        })}

        {/* PageRank wave rings from the query node */}
        {[0, 1, 2].map((k) => {
          const rp = lerpProg(t, 0.3 + k * 0.06, 0.46 + k * 0.06);
          if (rp <= 0 || rp >= 1) return null;
          return (
            <circle key={k} cx={q.x} cy={q.y} r={26 + 130 * rp} fill="none" stroke={PW.cyan} strokeWidth={1.8} opacity={(1 - rp) * 0.5} />
          );
        })}

        {/* nodes */}
        {AST_NODES.map((n) => {
          const p = prog(t, n.at, n.at + 0.04);
          const rReveal = prog(t, n.rAt, n.rAt + 0.04);
          const queryLit = n.query && rankActive;
          const sw = 120;
          return (
            <g key={n.id} opacity={p} transform={`translate(${n.x}, ${n.y}) scale(${0.6 + 0.4 * p})`}>
              {queryLit ? (
                <circle r={ringPulse} fill="none" stroke={PW.cyan} strokeWidth={2} opacity={0.5 + 0.3 * pulse(t, 2, 0.25)} />
              ) : null}
              <rect
                x={-sw / 2}
                y={-21}
                width={sw}
                height={42}
                rx={21}
                fill={queryLit ? PW.tintCyan : n.query ? PW.white : rReveal > 0.5 ? PW.tintCyan : PW.white}
                stroke={rReveal > 0.5 ? PW.cyan : n.query ? PW.electric : PW.borderCard}
                strokeWidth={n.query ? 2.5 : 1.5}
              />
              <text x={0} y={5} textAnchor="middle" fontSize={15.5} fontWeight={800} fill={rReveal > 0.5 || n.query ? PW.ink : PW.ink2} fontFamily={PW.mono}>
                {n.label}
              </text>
              {rReveal > 0 ? (
                <text x={0} y={40} textAnchor="middle" fontSize={12} fontWeight={700} fill={PW.cyan} opacity={rReveal} fontFamily={PW.mono}>
                  {n.rank.toFixed(2)}
                </text>
              ) : null}
            </g>
          );
        })}

        <text x={252} y={600} textAnchor="middle" fontSize={12} fontWeight={700} fill={PW.faint} letterSpacing="2" opacity={prog(t, 0.34, 0.42)}>
          PAGERANK FROM QUERY NODE · 11 ms CONVERGED
        </text>
      </svg>
    </div>
  );
};

/* ── column C · LibCST syntax gate state machine ───────────────────────────── */
const win = (t: number, a: number, b: number) => lerpProg(t, a, a + 0.04) * (1 - lerpProg(t, b, b + 0.04));

const GateColumn: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const sParse = win(t, 0.5, 0.56);
  const sError = win(t, 0.56, 0.66);
  const sRepair = win(t, 0.66, 0.74);
  const sDone = lerpProg(t, 0.74, 0.78);
  const sRoundtrip = lerpProg(t, 0.8, 0.84);
  const sSandbox = lerpProg(t, 0.84, 0.88);
  const idle = 1 - lerpProg(t, 0.5, 0.55);

  const row: React.CSSProperties = {
    minHeight: 56,
    display: 'flex',
    alignItems: 'center',
    gap: 10,
  };

  return (
    <div
      style={{
        position: 'absolute',
        left: 1280,
        top: 20,
        width: 552,
        height: 820,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 26,
        boxSizing: 'border-box',
        opacity: env,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>LIBCST SYNTAX GATE</span>
        <Pill label="deterministic · 0 LLM" color={PW.amber} tint={PW.tintAmber} border={PW.amber} size={12} />
      </div>

      <div style={{ flex: 1, marginTop: 14 }}>
        <div style={{ ...row, opacity: idle }}>
          <span style={{ fontSize: 16, color: PW.faint, fontWeight: 600 }}>awaiting patch…</span>
        </div>

        <div style={{ ...row, opacity: sParse }}>
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 999,
              background: PW.amber,
              boxShadow: PW.glowAmber,
            }}
          />
          <span style={{ fontSize: 18, fontWeight: 800, color: PW.amberDeep }}>PARSING PATCH v2…</span>
        </div>

        <div
          style={{
            ...row,
            opacity: sError,
            transform: `scale(${0.85 + 0.15 * sError})`,
            background: PW.tintRuby,
            border: `1.5px solid ${PW.ruby}`,
            borderRadius: 12,
            padding: '10px 14px',
            boxShadow: PW.glowRuby,
            minHeight: 62,
          }}
        >
          <span style={{ fontSize: 16, fontWeight: 800, color: PW.rubyDeep }}>
            ✗ SYNTAX ERROR · unexpected ')', line 6
          </span>
        </div>

        <div style={{ ...row, opacity: sRepair }}>
          <span style={{ width: 10, height: 10, borderRadius: 999, background: PW.amber }} />
          <span style={{ fontSize: 18, fontWeight: 800, color: PW.amberDeep }}>REPAIRING</span>
          {[0, 1, 2].map((j) => (
            <span
              key={j}
              style={{
                width: 5,
                height: 5,
                borderRadius: 999,
                background: PW.amber,
                opacity: blink(t, 3, j / 3),
                transform: 'translateY(4px)',
              }}
            />
          ))}
        </div>

        <div
          style={{
            ...row,
            opacity: sDone,
            background: PW.tintEmerald,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 12,
            padding: '10px 14px',
            boxShadow: PW.glowEmerald,
            minHeight: 62,
          }}
        >
          <span style={{ fontSize: 18, fontWeight: 800, color: PW.emeraldDeep }}>
            ✓ REPAIRED · 1 edit · 0.8 ms
          </span>
        </div>

        <div style={{ ...row, opacity: sRoundtrip }}>
          <span style={{ width: 8, height: 8, borderRadius: 999, background: PW.emerald }} />
          <span style={{ fontSize: 16.5, fontWeight: 700, color: PW.emeraldDeep }}>AST round-trip OK · 0 bytes lost</span>
        </div>

        <div style={{ ...row, opacity: sSandbox }}>
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 999,
              background: PW.emerald,
              boxShadow: `0 0 ${8 + 6 * pulse(t, 2)}px rgba(5,150,105,0.6)`,
            }}
          />
          <span style={{ fontSize: 16.5, fontWeight: 700, color: PW.emeraldDeep }}>SANDBOX READY · docker 740 ms</span>
        </div>
      </div>

      <div style={{ fontFamily: PW.mono, fontSize: 15, color: PW.faint, marginTop: 12 }}>
        libcst.parse(patch).validate()
      </div>
    </div>
  );
};

/* ── stage indicator pills ─────────────────────────────────────────────────── */
const STAGES = [
  { label: 'PARSE', a: 0.02, b: 0.28, color: PW.indigo, tint: PW.tintIndigo },
  { label: 'RANK', a: 0.28, b: 0.52, color: PW.cyan, tint: PW.tintCyan },
  { label: 'GATE', a: 0.52, b: 0.68, color: PW.amber, tint: PW.tintAmber },
  { label: 'RESOLVE', a: 0.68, b: 0.96, color: PW.emerald, tint: PW.tintEmerald },
];

const StagePills: React.FC<{ t: number; env: number }> = ({ t, env }) => (
  <div style={{ position: 'absolute', right: 88, top: 0, display: 'flex', gap: 8, opacity: env }}>
    {STAGES.map((s) => {
      const on = t >= s.a && t < s.b;
      return (
        <span
          key={s.label}
          style={{
            fontSize: 11.5,
            fontWeight: 800,
            letterSpacing: '0.1em',
            color: on ? s.color : PW.faint,
            background: on ? s.tint : 'transparent',
            border: `1px solid ${on ? s.color : PW.border}`,
            borderRadius: 999,
            padding: '4px 12px',
            boxShadow: on ? PW.glowCyan : 'none',
          }}
        >
          {s.label}
        </span>
      );
    })}
  </div>
);

/* ── summary strip ─────────────────────────────────────────────────────────── */
const SUMMARY = [
  { label: '1.2 s parse', color: PW.indigo, tint: PW.tintIndigo },
  { label: '11 ms rank', color: PW.cyan, tint: PW.tintCyan },
  { label: '0.8 ms repair', color: PW.amber, tint: PW.tintAmber },
  { label: '740 ms sandbox', color: PW.emerald, tint: PW.tintEmerald },
];

const SummaryStrip: React.FC<{ t: number; env: number }> = ({ t, env }) => (
  <div style={{ position: 'absolute', left: 88, right: 88, top: 856, display: 'flex', alignItems: 'center', gap: 12 }}>
    {SUMMARY.map((s, i) => {
      const p = prog(t, 0.84 + i * 0.02, 0.84 + i * 0.02 + 0.04);
      return (
        <span
          key={s.label}
          style={{
            fontSize: 13,
            fontWeight: 800,
            color: s.color,
            background: s.tint,
            border: `1px solid ${s.color}55`,
            borderRadius: 999,
            padding: '5px 14px',
            opacity: p,
            transform: `translateY(${(1 - p) * 8}px)`,
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {s.label}
        </span>
      );
    })}
    <span style={{ flex: 1 }} />
    <span
      style={{
        fontSize: 15,
        fontWeight: 800,
        color: PW.emerald,
        background: PW.tintEmerald,
        border: `1.5px solid ${PW.emerald}`,
        borderRadius: 999,
        padding: '7px 18px',
        opacity: prog(t, 0.9, 0.95),
        boxShadow: PW.glowEmerald,
        letterSpacing: '0.05em',
      }}
    >
      SPIKE · 4/4 MICRO-BENCHMARKS MEASURED
    </span>
  </div>
);

/* ── composition ───────────────────────────────────────────────────────────── */
export const Widget07_POCFeasibility: React.FC = () => {
  const { t } = useLoop(PERIOD);
  const env = loopEnvelope(t, 0.04, 0.04);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 07 · Proof-of-Concept"
      title="Tree-sitter → PageRank → LibCST: live feasibility"
      subtitle="parse · rank · gate & repair — micro-benchmarks from our active feasibility spike"
      rightBadge="10.0s · 60 FPS"
    >
      <StagePills t={t} env={env} />
      <CodeColumn t={t} env={env} />
      <AstColumn t={t} env={env} />
      <GateColumn t={t} env={env} />
      <SummaryStrip t={t} env={env} />
    </WidgetCanvas>
  );
};
