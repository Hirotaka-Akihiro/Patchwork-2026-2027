/*
 * Widget02_ProblemUsers — Slide 2 · "Grep Explosion vs Context Saturation"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1920×1080.
 *  LEFT   — naive regex grep over a 50k-file repo: 1,420 noisy hits flood the
 *           context window to 100% → red alert "Context Exceeded · hallucinated
 *           line 412".
 *  RIGHT  — Patchwork AST symbol query: scans the symbol graph, pins the exact
 *           function node in 12 ms → emerald "Symbol Resolved · 32 tokens".
 *
 * Seamlessness: every oscillation uses integer cycles per loop; one-shot
 * enter animations are masked by the master envelope (0 at t=0 and t=1).
 */
import React from 'react';
import {
  PW,
  Pill,
  WidgetCanvas,
  TAU,
  blink,
  clamp01,
  countTo,
  easeOutExpo,
  lerpProg,
  loopEnvelope,
  prog,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 360; // 6 s @ 60 fps

/* ── static data (module-level ⇒ deterministic) ──────────────────────────── */
const NOISY_HITS: { file: string; line: string; at: number }[] = [
  { file: 'src/tax/calc_tax.py:12', line: '# TODO: refactor calc_tax', at: 0.16 },
  { file: 'src/tax/edge_cases.py:88', line: 'calc_tax_rate = 0.07', at: 0.24 },
  { file: 'tests/test_calc_tax.py:412', line: 'assert calc_tax(0.2, 0) == 0  # flaky', at: 0.32 },
  { file: 'docs/2019/notes.txt:33', line: '"calc_tax mentioned in prose"', at: 0.4 },
  { file: 'vendor/lax/vendor_lax.py:201', line: 'def calc_tax_rate(...)', at: 0.48 },
  { file: '… 1,414 more matches — context saturated', line: '', at: 0.56 },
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
      const on = Math.max(0, Math.sin(TAU * (2 * t + ph))); // 2 cycles / loop
      const a = 0.22 + 0.78 * on;
      cells.push(
        <rect
          key={i}
          x={c * 36 + 4}
          y={r * 36 + 4}
          width={28}
          height={28}
          rx={6}
          fill={a > 0.75 ? PW.electric : PW.border}
          opacity={a > 0.75 ? a : 0.75}
        />,
      );
    }
  }
  return <svg width={744} height={180} style={{ display: 'block' }}>{cells}</svg>;
};

const NaivePanel: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const hits = countTo(t, 0.13, 0.62, 1420);
  const ctx = lerpProg(t, 0.13, 0.62);
  const pct = Math.round(ctx * 100);
  const ctxColor = pct < 60 ? PW.electric : pct < 85 ? PW.amber : PW.ruby;
  const alertOn = prog(t, 0.62, 0.68);
  const cmdChars = Math.floor(CMD.length * prog(t, 0.05, 0.13, (x) => x));
  const caret = blink(t, 3) * (t > 0.05 && t < 0.2 ? 1 : 0);
  const shake = 2.5 * Math.sin(TAU * 8 * t);

  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        top: 12,
        width: 816,
        height: 856,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 30,
        boxSizing: 'border-box',
        opacity: env,
        transform: `translateY(${(1 - prog(t, 0, 0.08)) * 16}px)`,
      }}
    >
      {/* header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
        <Pill label="Naive Grep" color={PW.ruby} tint={PW.tintRuby} border={PW.ruby} opacity={env} />
        <span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>50,000-file repo · full-text scan</span>
      </div>

      {/* repo dot field */}
      <div style={{ marginTop: 20, background: PW.elevated, border: `1px solid ${PW.border}`, borderRadius: 12, padding: '10px 12px' }}>
        <RepoField t={t} />
        <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 4 }}>
          EVERY FILE SCANNED · NO SEMANTIC FILTER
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
              fontVariantNumeric: 'tabular-nums',
              opacity: env * clamp01((t - 0.13) * 10),
            }}
          >
            {hits.toLocaleString('en-US')} HITS
          </span>
        </div>
        <div style={{ fontSize: 18, fontWeight: 700, color: PW.ink, marginBottom: 8 }}>
          <span style={{ color: PW.faint }}>$ </span>
          {CMD.slice(0, cmdChars)}
          <span style={{ color: PW.cyan, opacity: caret }}>▍</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
          {NOISY_HITS.map((h, i) => {
            const p = prog(t, h.at, h.at + 0.05);
            return (
              <div
                key={i}
                style={{
                  display: 'flex',
                  gap: 10,
                  alignItems: 'baseline',
                  opacity: p,
                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 18,
                  fontWeight: 700,
                }}
              >
                <span
                  style={{
                    width: 7,
                    height: 7,
                    borderRadius: 999,
                    background: i === 2 ? PW.ruby : PW.borderCard,
                    flexShrink: 0,
                    transform: 'translateY(1px)',
                  }}
                />
                <span style={{ color: i === 2 ? PW.ruby : PW.ink2, minWidth: 268, fontWeight: 700 }}>{h.file}</span>
                <span style={{ color: i === 2 ? PW.rubyDeep : PW.ink, fontStyle: i === 5 ? 'italic' : 'normal' }}>{h.line}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* context window meter */}
      <div style={{ marginTop: 18 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 }}>
          <span style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
            CONTEXT WINDOW · 128K TOKENS
          </span>
          <span style={{ fontSize: 15, fontWeight: 800, color: ctxColor, fontVariantNumeric: 'tabular-nums' }}>{pct}%</span>
        </div>
        <div style={{ height: 14, borderRadius: 7, background: PW.inset, border: `1px solid ${PW.border}`, overflow: 'hidden' }}>
          <div
            style={{
              height: '100%',
              width: `${pct}%`,
              background: ctxColor,
              borderRadius: 7,
              boxShadow: pct >= 85 ? PW.glowRuby : pct >= 60 ? PW.glowAmber : PW.glowCyan,
            }}
          />
        </div>
      </div>

      {/* red alert */}
      <div
        style={{
          marginTop: 22,
          opacity: alertOn,
          transform: `translateX(${shake * alertOn}px) scale(${0.7 + 0.3 * alertOn})`,
          position: 'relative',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: -8,
            borderRadius: 16,
            border: `2px solid ${PW.ruby}`,
            opacity: 0.5 * pulse(t, 3) * alertOn,
          }}
        />
        <div
          style={{
            background: PW.tintRuby,
            border: `1.5px solid ${PW.ruby}`,
            borderRadius: 12,
            padding: '13px 18px',
            fontSize: 17,
            fontWeight: 800,
            color: PW.rubyDeep,
            boxShadow: PW.glowRuby,
            letterSpacing: '0.02em',
          }}
        >
          ⚠ CONTEXT EXCEEDED — HALLUCINATED LINE 412
        </div>
      </div>

      {/* footer tag */}
      <div style={{ position: 'absolute', left: 30, bottom: 26, fontSize: 12.5, color: PW.faint, fontWeight: 700, letterSpacing: '0.1em' }}>
        TEXT SEMANTICS: NONE
      </div>
    </div>
  );
};

/* ── Right: Patchwork AST symbol query ───────────────────────────────────── */
const AST_NODES = [
  { id: 0, label: 'module', x: 378, y: 48, at: 0.1 },
  { id: 1, label: 'import_stmt', x: 128, y: 152, at: 0.125 },
  { id: 2, label: 'fn calculate_tax', x: 378, y: 152, at: 0.15, target: true },
  { id: 3, label: 'fn apply', x: 628, y: 152, at: 0.175 },
  { id: 4, label: 'fn helper', x: 306, y: 262, at: 0.2 },
  { id: 5, label: 'class TaxTable', x: 478, y: 262, at: 0.225 },
];
const AST_EDGES: [number, number][] = [
  [0, 1],
  [0, 2],
  [0, 3],
  [2, 4],
  [2, 5],
];

const AstGraph: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const pos = (id: number) => AST_NODES.find((n) => n.id === id)!;
  const scan = prog(t, 0.24, 0.44, (x) => x); // linear crawl to root
  const crawlY = 152 - 104 * scan; // node2 → node0 is vertical
  const resolve = prog(t, 0.44, 0.52);
  const ringR = 30 + 10 * pulse(t, 2, 0.25) * resolve;
  const lat = prog(t, 0.5, 0.56);

  return (
    <svg width={744} height={330} style={{ display: 'block', opacity: env }}>
      {AST_EDGES.map(([a, b], i) => {
        const A = pos(a);
        const B = pos(b);
        return (
          <line
            key={i}
            x1={A.x}
            y1={A.y}
            x2={B.x}
            y2={B.y}
            stroke={PW.borderCard}
            strokeWidth={1.6}
          />
        );
      })}

      {/* scan crawl: cyan dot climbing node2 → root */}
      {t > 0.24 && t < 0.46 ? (
        <circle cx={378} cy={crawlY} r={5.5} fill={PW.cyan} style={{ filter: PW.glowCyan }} />
      ) : null}
      {/* expanding scan rings from the target node */}
      {[0, 1].map((k) => {
        const rp = prog(t, 0.24 + k * 0.07, 0.4 + k * 0.07, (x) => x);
        if (rp <= 0 || rp >= 1) return null;
        return (
          <circle
            key={k}
            cx={378}
            cy={152}
            r={26 + 105 * rp}
            fill="none"
            stroke={PW.cyan}
            strokeWidth={2}
            opacity={(1 - rp) * 0.6}
          />
        );
      })}

      {AST_NODES.map((n) => {
        const p = prog(t, n.at, n.at + 0.05);
        const isTarget = n.target;
        const border = isTarget && resolve > 0.05 ? PW.emerald : PW.borderCard;
        return (
          <g key={n.id} transform={`translate(${n.x}, ${n.y}) scale(${0.55 + 0.45 * p})`}>
            {isTarget && resolve > 0 ? (
              <circle r={ringR} fill="none" stroke={PW.emerald} strokeWidth={2.5} opacity={0.55 + 0.45 * pulse(t, 2)} />
            ) : null}
            <rect
              x={-78}
              y={-21}
              width={156}
              height={42}
              rx={21}
              fill={isTarget && resolve > 0.5 ? PW.tintEmerald : PW.white}
              stroke={border}
              strokeWidth={isTarget ? 2.5 : 1.5}
            />
            <text
              x={0}
              y={5}
              textAnchor="middle"
              fontSize={18}
              fontWeight={800}
              fill={isTarget && resolve > 0.5 ? PW.emeraldDeep : PW.ink}
              fontFamily={PW.mono}
            >
              {n.label}
            </text>
          </g>
        );
      })}

      {/* latency chip near resolved node */}
      <g opacity={lat} transform="translate(474, 106) scale(0.6 + 0.4 * easeOutExpo(lat))">
        <rect x={0} y={-16} width={100} height={34} rx={17} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={50} y={6} textAnchor="middle" fontSize={17} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>
          12 ms
        </text>
      </g>
    </svg>
  );
};

const PatchworkPanel: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const qChars = Math.floor(QUERY.length * prog(t, 0.1, 0.2, (x) => x));
  const caret = blink(t, 3, 0.3) * (t > 0.1 && t < 0.22 ? 1 : 0);
  const tokens = countTo(t, 0.48, 0.6, 32);
  const latency = countTo(t, 0.5, 0.58, 12);
  const badge = prog(t, 0.58, 0.64);
  const tileGlow = prog(t, 0.5, 0.6);

  return (
    <div
      style={{
        position: 'absolute',
        left: 1016,
        top: 12,
        width: 816,
        height: 856,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: 30,
        boxSizing: 'border-box',
        opacity: env,
        transform: `translateY(${(1 - prog(t, 0, 0.08)) * 16}px)`,
      }}
    >
      {/* header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
        <Pill label="Patchwork · AST Symbol Query" color={PW.emerald} tint={PW.tintEmerald} border={PW.emerald} opacity={env} />
        <span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>one symbol · exact node</span>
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
        {QUERY.slice(0, qChars)}
        <span style={{ color: PW.cyan, opacity: caret }}>▍</span>
      </div>

      {/* AST graph */}
      <div style={{ marginTop: 8, position: 'relative' }}>
        <AstGraph t={t} env={env} />
        <div style={{ fontSize: 12, color: PW.faint, fontWeight: 600, letterSpacing: '0.05em', marginTop: 2 }}>
          SYMBOL GRAPH · 6 NODES · QUERY TRIMMED TO THE TARGET
        </div>
      </div>

      {/* metric tiles */}
      <div style={{ display: 'flex', gap: 18, marginTop: 14 }}>
        <div
          style={{
            flex: 1,
            background: PW.elevated,
            border: `1.5px solid ${tileGlow > 0.5 ? PW.emerald : PW.border}`,
            borderRadius: 12,
            padding: '18px 22px',
            boxShadow: tileGlow > 0.5 ? PW.glowEmerald : 'none',
          }}
        >
          <div style={{ fontSize: 44, fontWeight: 900, color: PW.ink, fontVariantNumeric: 'tabular-nums', lineHeight: 1.1 }}>
            {tokens}
          </div>
          <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.1em', marginTop: 6 }}>TOKENS INJECTED</div>
          <div style={{ fontSize: 13, color: PW.faint, marginTop: 3 }}>vs 1,420 noisy lines</div>
        </div>
        <div style={{ flex: 1, background: PW.elevated, border: `1px solid ${PW.border}`, borderRadius: 12, padding: '18px 22px' }}>
          <div style={{ fontSize: 44, fontWeight: 900, color: PW.ink, fontVariantNumeric: 'tabular-nums', lineHeight: 1.1 }}>
            {latency} ms
          </div>
          <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.1em', marginTop: 6 }}>LOOKUP LATENCY</div>
          <div style={{ fontSize: 13, color: PW.faint, marginTop: 3 }}>single symbol, one call</div>
        </div>
      </div>

      {/* emerald success badge */}
      <div style={{ marginTop: 18, opacity: badge, transform: `scale(${0.7 + 0.3 * badge})` }}>
        <div
          style={{
            background: PW.tintEmerald,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 12,
            padding: '13px 18px',
            fontSize: 17,
            fontWeight: 800,
            color: PW.emeraldDeep,
            boxShadow: PW.glowEmerald,
            letterSpacing: '0.02em',
          }}
        >
          ✓ SYMBOL RESOLVED — EXACT NODE, 32 TOKENS, ZERO NOISE
        </div>
      </div>

      {/* footer tag */}
      <div style={{ position: 'absolute', left: 30, bottom: 26, fontSize: 12.5, color: PW.faint, fontWeight: 700, letterSpacing: '0.1em' }}>
        STRUCTURAL SEMANTICS: AST
      </div>
    </div>
  );
};

/* ── Center VS medallion ──────────────────────────────────────────────────── */
const VsMedallion: React.FC<{ t: number; env: number }> = ({ t, env }) => (
  <svg
    width={140}
    height={140}
    style={{ position: 'absolute', left: 890, top: 410, opacity: env }}
    viewBox="0 0 140 140"
  >
    <circle cx={70} cy={70} r={34 + 6 * pulse(t, 2)} fill="none" stroke={PW.electric} strokeWidth={1.5} opacity={0.3 + 0.25 * pulse(t, 2)} />
    <circle cx={70} cy={70} r={30} fill={PW.white} stroke={PW.electric} strokeWidth={2.5} style={{ filter: PW.glowIndigo }} />
    <text x={70} y={76} textAnchor="middle" fontSize={15} fontWeight={900} fill={PW.ink} letterSpacing="1">
      VS
    </text>
  </svg>
);

/* ── Composition ──────────────────────────────────────────────────────────── */
export const Widget02_ProblemUsers: React.FC = () => {
  const { t } = useLoop(PERIOD);
  const env = loopEnvelope(t, 0.04, 0.04);

  return (
    <WidgetCanvas
      t={t}
      kicker="Slide 02 · Problem"
      title="Naive grep drowns the context — an AST lookup doesn't"
      subtitle="One symbol needed from a 50k-file repository"
      rightBadge="6.0s · 60 FPS"
    >
      {/* center divider */}
      <div style={{ position: 'absolute', left: 959.5, top: 12, bottom: 36, width: 1, background: PW.border, opacity: env }} />
      <NaivePanel t={t} env={env} />
      <PatchworkPanel t={t} env={env} />
      <VsMedallion t={t} env={env} />
    </WidgetCanvas>
  );
};
