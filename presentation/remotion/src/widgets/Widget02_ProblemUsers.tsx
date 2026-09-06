/*
 * Widget02_ProblemUsers — Slide 2 · "Blind Grep Explosion vs. Tree-Sitter AST"
 *
 * 360-frame (6.0 s @ 60 fps) seamless loop, 1200 × 1000 (aspect ratio 1.2000).
 *
 * LEFT  — a naive coding agent (SWE-agent style) running a 4-turn full-text grep loop:
 *   T1  rg "calculate_tax" -t py ./   → 0 matches in 50,001 files
 *   T2  rg -i "tax" ./                → 1,420 matches / 38 files (noise explosion)
 *   T3  dump a 250-line file          → context 8K → 32K → 64K
 *   T4  118K / 128K saturation        → "Lost in the Middle" collapse → hallucinated patch
 *
 * RIGHT — Patchwork's structural resolution, 4 steps:
 *   1  resolve_symbol("calc_tax") arrives and is decomposed
 *   2  tree-sitter builds the AST, a scan pass highlights the declaration node (L88, 32-token span)
 *   3  CodeKG PageRank walks 1 hop to the single caller checkout_flow.py:54 (distractors struck out)
 *   4  exact 32-token slice extracted · 2.1 ms · 99.8% noise cut
 *
 * Implementation notes:
 *  - Both panels share one 4-phase clock (4 × 90 frames) so failure and fix read in parallel.
 *  - ALL motion is derived from `frame`. No CSS transitions — Remotion captures each frame
 *    independently, so CSS transitions never animate in a render (a flaw of the previous build).
 *  - Every phase-scoped element fades to 0 at the loop boundary (and the first phase fades in
 *    from 0), so the 360→0 cut is seamless. Stepper rows dip for 2 frames to mask the reset.
 *  - The animated dash flow uses a per-loop shift that is an exact multiple of the dash period
 *    (216 px = 18 × 12 px), so the dash pattern is phase-continuous across the loop boundary.
 *  - The "Lost in the Middle" attention curve morphs live from a flat nominal profile to the
 *    classic U-shaped collapse during T4.
 */
import React from 'react';
import {
  PW,
  WidgetCanvas,
  clamp01,
  easeInOutSine,
  easeOutExpo,
  lerpProg,
  prog,
  pulse,
  useLoop,
} from './widgetKit';

const PERIOD = 360;

/* ── shared 4-phase clock ─────────────────────────────────────────────────── */
const PH = [0, 0.25, 0.5, 0.75, 1];
const phaseOf = (t: number): number => (t < 0.25 ? 0 : t < 0.5 ? 1 : t < 0.75 ? 2 : 3);

/** Envelope: fade in over [a, a+f), hold, fade out over [b-f, b]. */
const win = (t: number, a: number, b: number, f = 0.02): number =>
  prog(t, a, a + f) * (1 - prog(t, b - f, b));

/** Fade-in at `a`, hold until the loop-end fade (keeps the loop seamless). */
const appear = (t: number, a: number): number =>
  prog(t, a, a + 0.025) * (1 - prog(t, 0.96, 0.995));

/** Stepper rows dip for ~2 frames at the boundary to mask the 4→1 reset. */
const stepperDip = (t: number): number =>
  1 - 0.9 * (t < 0.02 ? 1 - t / 0.02 : t > 0.98 ? (t - 0.98) / 0.02 : 0);

/* ── terminal palette (slate/shadcn hexes matching the kit's ink family) ──── */
const TERM = {
  text: '#E2E8F0',
  dim: '#64748B',
  cyan: '#38BDF8',
  green: '#34D399',
  amber: '#FBBF24',
  red: '#F87171',
  line: '#1E293B',
};

/* Noisy ripgrep-format hits for the T2 explosion (match word stays dim text) */
const NOISY_HITS = [
  'src/utils/notes.txt:42: # TODO: review calc_tax logic',
  'docs/v1/migration.md:15: "calc_tax replaced in v2"',
  'vendor/legacy/tax.py:302: def calc_tax_rate_v1(...)',
  'tests/mocks/test_tax.py:88: mock_calc_tax = MagicMock()',
  'scripts/audit.py:64: calc_tax_calls += 1',
];

/* T3 raw-file dump lines (flicker = being read into context) */
const DUMP_LINES = [
  '   41 │ TAX_TABLE = load_table("rates_v3.json")',
  '   88 │ def calc_tax(base: float, rate: float) -> float:',
  '  250 │ except TaxAuditError as e: logger.warn(e)',
];

/* ── tree-sitter stage geometry (SVG 460×310) ─────────────────────────────── */
interface AstNode {
  x: number;
  y: number;
  w: number;
  label: string;
  sub?: string;
  ap: number; // appearance window start (t)
  target?: boolean;
}
const AST_NODES: AstNode[] = [
  { x: 230, y: 40, w: 176, label: 'tax_service.py', sub: 'module', ap: 0.26 },
  { x: 118, y: 112, w: 104, label: 'imports', ap: 0.29 },
  { x: 322, y: 112, w: 142, label: 'class TaxService', ap: 0.32 },
  { x: 238, y: 186, w: 132, label: 'def calc_tax', sub: 'L88', ap: 0.35, target: true },
  { x: 378, y: 186, w: 138, label: 'def compute_refund', sub: 'L101', ap: 0.38 },
];
const AST_EDGES: [number, number][] = [
  [0, 1],
  [0, 2],
  [2, 3],
  [2, 4],
];

/* ── attention profile (nominal flat → U-shaped LITM collapse) ────────────── */
const attNominal = (x: number): number => 0.78 - 0.06 * x;
const attLITM = (x: number): number => 0.3 + 0.5 * Math.pow(2 * Math.abs(x - 0.5), 1.5);
const attentionPath = (u: number): string => {
  const pts: string[] = [];
  for (let i = 0; i <= 24; i++) {
    const x = i / 24;
    const w = attNominal(x) * (1 - u) + attLITM(x) * u;
    const px = 10 + x * 150;
    const py = 42 - w * 34;
    pts.push(`${i === 0 ? 'M' : 'L'}${px.toFixed(1)} ${py.toFixed(1)}`);
  }
  return pts.join(' ');
};
const TARGET_X = 0.62; // where the buried definition sits in the window

/* ── small building blocks ────────────────────────────────────────────────── */
interface StepperProps {
  labels: string[];
  phase: number;
  color: string;
  tint: string;
  opacity: number;
}
const Stepper: React.FC<StepperProps> = ({ labels, phase, color, tint, opacity }) => (
  <div style={{ display: 'flex', gap: 6, opacity, width: '100%', boxSizing: 'border-box' }}>
    {labels.map((l, i) => {
      const active = i === phase;
      const done = i < phase;
      const bg = active ? color : done ? tint : PW.white;
      const fg = active ? PW.white : done ? color : PW.faint;
      return (
        <div
          key={i}
          style={{
            flex: 1,
            minWidth: 0,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 4,
            background: bg,
            border: `1.5px solid ${active || done ? color : PW.border}`,
            borderRadius: 8,
            padding: '4px 4px',
            boxShadow: active ? `0 0 14px ${color}55` : 'none',
            boxSizing: 'border-box',
          }}
        >
          <span style={{ fontSize: 9.5, fontWeight: 800, color: fg, fontFamily: PW.mono, flexShrink: 0 }}>
            {done ? '✓' : i + 1}
          </span>
          <span style={{ fontSize: 8.5, fontWeight: 700, letterSpacing: '0.02em', color: fg, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {l}
          </span>
        </div>
      );
    })}
  </div>
);

/** Terminal line (monospace, fixed 1.55 leading so slot heights stay stable). */
const TL: React.FC<{
  c?: string;
  op?: number;
  indent?: number;
  children: React.ReactNode;
}> = ({ c = TERM.text, op = 1, indent = 0, children }) => (
  <div
    style={{
      fontSize: 13.5,
      lineHeight: 1.55,
      fontFamily: PW.mono,
      color: c,
      opacity: op,
      paddingLeft: indent,
      whiteSpace: 'pre',
      overflow: 'hidden',
    }}
  >
    {children}
  </div>
);

/** Right-panel stage card (absolute, fades with its phase envelope). */
const StageCard: React.FC<{
  op: number;
  step: number;
  title: string;
  color: string;
  children: React.ReactNode;
}> = ({ op, step, title, color, children }) => (
  <div
    style={{
      position: 'absolute',
      inset: 0,
      opacity: op,
      display: 'flex',
      flexDirection: 'column',
      background: PW.inset,
      border: `1.5px solid ${color}55`,
      borderRadius: 14,
      padding: 14,
    }}
  >
    <div
      style={{
        fontSize: 11,
        fontWeight: 800,
        letterSpacing: '0.07em',
        color,
        fontFamily: PW.mono,
        marginBottom: 8,
      }}
    >
      STEP {step} · {title}
    </div>
    <div
      style={{
        flex: 1,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      {children}
    </div>
  </div>
);

/* ═══════════════════════════════════════════════════════════════════════════ */
export const Widget02_ProblemUsers: React.FC = () => {
  const { t, frame } = useLoop(PERIOD);
  const phase = phaseOf(t);
  const blinkOn = Math.floor(frame / 7) % 2 === 0;
  const stepOp = stepperDip(t);

  /* ── LEFT: context meter — sawtooth over 128K window ─────────────────────
   * Rises 0→8K→32K→64K→118K through the four grep turns, then the agent CRASHES
   * and the session RESETS: context drains back to 0 in the final 4% of the loop
   * so frame 360 exactly equals frame 0 (true seamless loop). ────────────── */
  const k1 = lerpProg(t, 0.05, 0.16);
  const k2 = lerpProg(t, 0.3, 0.46);
  const k3 = lerpProg(t, 0.52, 0.68);
  const k4 = lerpProg(t, 0.75, 0.82);
  const ctxRaw =
    t < 0.05 ? 0 : t < 0.3 ? 8 * k1 : t < 0.52 ? 8 + 24 * k2 : t < 0.75 ? 32 + 32 * k3 : 64 + 54 * k4;
  const drain = 1 - easeInOutSine(lerpProg(t, 0.955, 0.995)); // crash → reset
  const ctxK = ctxRaw * drain;
  const saturated = ctxK >= 110;
  const meterOp = prog(t, 0.03, 0.06) * (1 - prog(t, 0.965, 0.995));
  const meterColor = ctxK >= 96 ? PW.ruby : ctxK >= 48 ? PW.amber : PW.indigo;
  // Attention collapse driven by real load: nominal below ~60K, fully collapsed
  // at 118K, auto-recovers as the drain empties the window (loop-safe at both ends).
  const litmU = clamp01((ctxK - 60) / (115 - 60));

  /* Left turn-slot opacity: ghost skeleton → active → dimmed history → ghost */
  const slotOp = (i: number): number => {
    const ghost = 0.13;
    const s = PH[i];
    const e = PH[i + 1];
    if (t < s) return ghost;
    if (t >= e) return Math.max(ghost, 0.5 * prog(t, e, e + 0.02) * (1 - prog(t, 0.96, 0.995)));
    return Math.max(ghost, win(t, s, e, 0.02));
  };

  /* T1 typing / T2 hit-roll / T3 dump / T4 windows (absolute t) */
  const typeP = (a: number, b: number): number => lerpProg(t, a, b);
  const typed = (full: string, p: number): string =>
    full.slice(0, Math.round(full.length * easeOutExpo(p)));
  const t1 = typed('rg "calculate_tax" -t py ./', typeP(0.01, 0.055));
  const t2 = typed('rg -i "tax" ./', typeP(0.26, 0.3));
  const t3 = typed('sed -n \'1,250p\' src/finance/tax_service.py', typeP(0.51, 0.555));
  const t4 = typed('apply fix (attempt 3)', typeP(0.76, 0.8));
  const hits = Math.round(1420 * easeOutExpo(lerpProg(t, 0.3, 0.46)));
  const hitLineOp = (i: number): number => win(t, 0.315 + 0.018 * i, 1, 0.015);
  const dumpLineOp = (i: number): number =>
    win(t, 0.59 + 0.02 * i, 1, 0.015) * (0.55 + 0.3 * pulse(t, 10 + i * 2));
  const scanP = lerpProg(t, 0.06, 0.14);

  /* ── RIGHT: stage envelopes + step internals ───────────────────────────── */
  const s1op = win(t, 0, 0.25, 0.02);
  const s2op = win(t, 0.25, 0.5, 0.02);
  const s3op = win(t, 0.5, 0.75, 0.02);
  const s4op = win(t, 0.75, 1, 0.02);

  // S1: query decomposition rows + dispatch pulse
  const s1line = (i: number): number => prog(t, 0.04 + 0.035 * i, 0.075 + 0.035 * i);
  const dispatchOp = 0.4 + 0.6 * pulse(t, 3);

  // S2: build → scan sweep → target glow → span chip
  const sweepX = 30 + 400 * lerpProg(t, 0.42, 0.48);
  const sweeping = t >= 0.42 && t <= 0.48;
  const glowP = win(t, 0.46, 0.5, 0.02);
  const chipP = win(t, 0.455, 0.5, 0.02);

  // S3: node appear → noise edges → 1-hop walk (particle + dash flow) → resolve
  const kgNodeP = prog(t, 0.51, 0.55);
  const noiseEdgeP = win(t, 0.55, 0.75, 0.02);
  const walkP = lerpProg(t, 0.58, 0.68);
  const particleOp = win(t, 0.58, 0.69, 0.015);
  const resolved = t >= 0.66;
  const callerGlow = win(t, 0.66, 0.75, 0.02);
  const crossP = (i: number): number => win(t, 0.64 + 0.015 * i, 0.75, 0.02);
  const rankChip = win(t, 0.67, 0.75, 0.02);
  const punchP = win(t, 0.7, 0.75, 0.02);
  const dashOffset = -216 * t; // 18 dash periods per loop → seamless

  // S4: slice reveal + stat count-ups
  // NOTE: card must persist through P4 (appear-style, NOT win(0.76,0.8) which would
  // fade it out by t=0.8); the parent s4op envelope handles the phase boundary.
  const s4card = prog(t, 0.76, 0.8) * (1 - prog(t, 0.96, 0.995));
  // History lines dimmed from T1-T4 fade out before the loop boundary so the
  // frame-0 "re-run" state matches the end-of-loop state (seamless loop).
  const histFade = 1 - prog(t, 0.965, 0.995);
  const s4l1 = prog(t, 0.78, 0.815);
  const s4l2 = prog(t, 0.82, 0.855);
  const s4l3 = prog(t, 0.86, 0.895);
  const statE = easeOutExpo(lerpProg(t, 0.87, 0.94));
  const stripOp = prog(t, 0.77, 0.8) * (1 - prog(t, 0.96, 0.995));
  const checkOp = win(t, 0.93, 0.965, 0.015);

  /* Query-row status (one per phase, parent row owns boundary fade) */
  const qStatus = (i: number, text: string, c: string): React.ReactNode => (
    <span
      style={{
        fontFamily: PW.mono,
        fontSize: 12,
        fontWeight: 700,
        color: c,
        opacity: win(t, PH[i], PH[i + 1], 0.02),
        whiteSpace: 'nowrap',
      }}
    >
      {text}
    </span>
  );

  /* Attention-curve dot position (target at 62% of the window) */
  const targetW = attNominal(TARGET_X) * (1 - litmU) + attLITM(TARGET_X) * litmU;
  const dotX = 10 + TARGET_X * 150;
  const dotY = 42 - targetW * 34;

  return (
    <WidgetCanvas
      t={t}
      title="Symbol Resolution: Blind Full-Text Grep vs. Tree-Sitter AST"
      badge="Root Problem · Illustrative"
      badgeColor={PW.ruby}
    >
      <div
        style={{
          display: 'flex',
          gap: 20,
          padding: '20px 24px',
          height: '100%',
          width: '100%',
          boxSizing: 'border-box',
          overflow: 'hidden',
        }}
      >
        {/* ══ LEFT PANEL — NAIVE AGENT: 4-turn blind grep loop ═════════════ */}
        <div
          style={{
            flex: '0 0 calc(50% - 10px)',
            width: 'calc(50% - 10px)',
            maxWidth: 'calc(50% - 10px)',
            minWidth: 0,
            boxSizing: 'border-box',
            background: PW.elevated,
            border: `1.5px solid ${saturated ? PW.ruby : PW.border}`,
            borderRadius: 18,
            padding: 16,
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            boxShadow: saturated ? PW.glowRuby : 'none',
            overflow: 'hidden',
          }}
        >
          {/* Panel header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span
              style={{
                fontSize: 14,
                fontWeight: 800,
                color: PW.ruby,
                letterSpacing: '0.06em',
                textTransform: 'uppercase',
              }}
            >
              Naive Agent · Full-Text Grep Loop
            </span>
            <span
              style={{
                fontSize: 11,
                fontWeight: 800,
                color: PW.ruby,
                background: PW.tintRuby,
                border: `1px solid ${PW.ruby}33`,
                padding: '3px 10px',
                borderRadius: 999,
                letterSpacing: '0.05em',
              }}
            >
              4-TURN · BLIND
            </span>
          </div>

          {/* Turn stepper */}
          <div style={{ height: 26 }}>
            <Stepper
              labels={['NARROW GREP', 'WIDE GREP', 'FILE DUMP', 'SATURATION']}
              phase={phase}
              color={PW.ruby}
              tint={PW.tintRuby}
              opacity={stepOp}
            />
          </div>

          {/* Terminal */}
          <div
            style={{
              flex: 1,
              minHeight: 0,
              background: PW.ink,
              borderRadius: 12,
              border: `1.5px solid ${saturated ? PW.ruby : TERM.line}`,
              overflow: 'hidden',
              position: 'relative',
            }}
          >
            {/* Terminal title bar */}
            <div
              style={{
                height: 30,
                borderBottom: `1px solid ${TERM.line}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0 14px',
              }}
            >
              <span style={{ fontFamily: PW.mono, fontSize: 11, color: TERM.dim }}>
                naive-agent · /workspace · bash
              </span>
              <span style={{ fontFamily: PW.mono, fontSize: 11, color: TERM.dim }}>
                gpt-4o · 128K ctx
              </span>
            </div>

            {/* Turn slots (fixed geometry — no reflow) */}
            <div style={{ position: 'absolute', top: 42, left: 14, right: 14, bottom: 12 }}>
              {/* ── T1: narrow grep, 0 matches ── */}
              <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 84, opacity: slotOp(0) }}>
                <TL c={TERM.text}>
                  <span style={{ color: TERM.dim, marginRight: 6 }}>[1/4]</span>
                  <span style={{ color: TERM.cyan }}>{t1}</span>
                  {phase === 0 && (
                    <span style={{ color: TERM.text, opacity: blinkOn ? 1 : 0.15 }}>▊</span>
                  )}
                </TL>
                <TL c={TERM.dim} op={prog(t, 0.06, 0.1) * (1 - lerpProg(t, 0.13, 0.15))}>
                  {'    '}
                  <span style={{ opacity: 0.5 }}>
                    scanning 50,001 files{' '}
                    {'▓'.repeat(Math.round(12 * scanP))}
                    {'░'.repeat(12 - Math.round(12 * scanP))}
                  </span>
                </TL>
                <TL c={TERM.green} op={prog(t, 0.13, 0.16) * histFade}>
                  {'    '}0 matches — pattern too specific
                </TL>
                <TL c={TERM.dim} op={prog(t, 0.17, 0.2) * histFade}>
                  {'    '}· pattern too narrow → widening to -i "tax" (T2)
                </TL>
              </div>

              {/* ── T2: wide grep, 1,420-hit explosion ── */}
              <div style={{ position: 'absolute', top: 92, left: 0, right: 0, height: 200, opacity: slotOp(1) }}>
                <TL c={TERM.text}>
                  <span style={{ color: TERM.dim, marginRight: 6 }}>[2/4]</span>
                  <span style={{ color: TERM.cyan }}>{t2}</span>
                  {phase === 1 && (
                    <span style={{ color: TERM.text, opacity: blinkOn ? 1 : 0.15 }}>▊</span>
                  )}
                </TL>
                <TL c={TERM.amber} op={prog(t, 0.3, 0.33) * histFade}>
                  {'    '}▸ {hits.toLocaleString()} matches in 38 files (2.1s)
                </TL>
                {NOISY_HITS.map((h, i) => {
                  const ci = h.indexOf(': ');
                  return (
                    <TL c={TERM.dim} op={hitLineOp(i)} key={i}>
                      {'    '}
                      <span style={{ color: TERM.dim }}>{h.slice(0, ci + 2)}</span>
                      <span style={{ color: TERM.text }}>{h.slice(ci + 2)}</span>
                    </TL>
                  );
                })}
                <TL c={TERM.red} op={prog(t, 0.45, 0.48) * histFade}>
                  {'    '}+{Math.max(0, 1420 - 5).toLocaleString()} more matches · 99.4% irrelevant
                </TL>
              </div>

              {/* ── T3: raw 250-line dump into context ── */}
              <div style={{ position: 'absolute', top: 298, left: 0, right: 0, height: 112, opacity: slotOp(2) }}>
                <TL c={TERM.text}>
                  <span style={{ color: TERM.dim, marginRight: 6 }}>[3/4]</span>
                  <span style={{ color: TERM.cyan }}>{t3}</span>
                  {phase === 2 && (
                    <span style={{ color: TERM.text, opacity: blinkOn ? 1 : 0.15 }}>▊</span>
                  )}
                </TL>
                <TL c={TERM.amber} op={prog(t, 0.57, 0.6) * histFade}>
                  {'    '}▸ 250 lines dumped to context · +21,480 tokens
                </TL>
                {DUMP_LINES.map((d, i) => (
                  <TL c={TERM.dim} op={dumpLineOp(i)} key={i}>
                    {d}
                  </TL>
                ))}
                <TL c={TERM.dim} op={prog(t, 0.69, 0.72) * histFade}>
                  {'    '}· target L88 = 1 of 1,420 "tax" spans in window
                </TL>
              </div>

              {/* ── T4: saturation → Lost-in-the-Middle → hallucination ── */}
              <div style={{ position: 'absolute', top: 414, left: 0, right: 0, height: 126, opacity: slotOp(3) }}>
                <TL c={TERM.text}>
                  <span style={{ color: TERM.dim, marginRight: 6 }}>[4/4]</span>
                  <span style={{ color: TERM.cyan }}>{t4}</span>
                  {phase === 3 && (
                    <span style={{ color: TERM.text, opacity: blinkOn ? 1 : 0.15 }}>▊</span>
                  )}
                </TL>
                <TL c={TERM.red} op={prog(t, 0.8, 0.83) * histFade}>
                  {'    '}⚠ 118K / 128K · window saturated · attention collapse
                </TL>
                <TL c={TERM.amber} op={prog(t, 0.84, 0.87) * histFade}>
                  {'    '}→ def calc_tax(base): return base * TAX_RATE
                </TL>
                <TL c={TERM.red} op={prog(t, 0.87, 0.9) * histFade}>
                  {'    '}⚠ HALLUCINATED — wrong symbol · invented constant
                </TL>
                <TL c={TERM.red} op={prog(t, 0.91, 0.94) * histFade}>
                  {'    '}✗ patch rejected · agent crashed
                </TL>
                {/* HALLUCINATION stamp (scale-pop) */}
                <div
                  style={{
                    position: 'absolute',
                    right: 8,
                    top: 30,
                    transform: `rotate(-8deg) scale(${1.5 - 0.5 * prog(t, 0.86, 0.9)})`,
                    opacity: win(t, 0.86, 0.995, 0.015) * 0.95,
                    border: `2px solid ${TERM.red}`,
                    color: TERM.red,
                    borderRadius: 4,
                    padding: '2px 8px',
                    fontFamily: PW.mono,
                    fontSize: 11,
                    fontWeight: 800,
                    letterSpacing: '0.12em',
                  }}
                >
                  HALLUCINATION
                </div>
              </div>
            </div>
          </div>

          {/* Context-window meter */}
          <div style={{ height: 148, boxSizing: 'border-box' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: PW.ink2 }}>Context Window</span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  fontFamily: PW.mono,
                  color: meterColor,
                  opacity: meterOp,
                }}
              >
                {Math.round(ctxK)}K / 128K
              </span>
            </div>
            {/* Bar with 32/64/96K ticks + LITM marker */}
            <div
              style={{
                height: 14,
                background: PW.border,
                borderRadius: 7,
                position: 'relative',
                overflow: 'hidden',
              }}
            >
              <div
                style={{
                  height: '100%',
                  width: `${(ctxK / 128) * 100}%`,
                  background: meterColor,
                  opacity: meterOp * (saturated ? 0.8 + 0.2 * pulse(t, 6) : 1),
                  borderRadius: 7,
                }}
              />
              {[32, 64, 96].map((k) => (
                <div
                  key={k}
                  style={{
                    position: 'absolute',
                    left: `${(k / 128) * 100}%`,
                    top: 0,
                    bottom: 0,
                    width: 1,
                    background: PW.white,
                    opacity: 0.7,
                  }}
                />
              ))}
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 9, color: PW.faint, fontFamily: PW.mono, marginTop: 3 }}>
              <span>0K</span>
              <span>32K</span>
              <span>64K</span>
              <span>96K</span>
              <span>128K</span>
            </div>

            {/* Bottom row: live attention profile + LITM note */}
            <div
              style={{
                marginTop: 10,
                display: 'flex',
                alignItems: 'center',
                gap: 14,
                background: PW.inset,
                border: `1px solid ${litmU > 0.5 ? PW.ruby : PW.border}`,
                borderRadius: 10,
                padding: '8px 12px',
              }}
            >
              <svg width={170} height={48} style={{ flexShrink: 0 }}>
                {/* attention envelope */}
                <path d={attentionPath(litmU)} fill="none" stroke={litmU > 0.5 ? PW.ruby : PW.muted} strokeWidth={2} />
                {/* window-center (collapse) marker */}
                <line
                  x1={85}
                  y1={2}
                  x2={85}
                  y2={46}
                  stroke={PW.ruby}
                  strokeWidth={1}
                  strokeDasharray="3 3"
                  opacity={win(t, 0.76, 1, 0.03) * 0.5}
                />
                {/* buried target */}
                <circle cx={dotX} cy={dotY} r={4} fill={litmU > 0.5 ? PW.ruby : PW.emerald} />
                <text x={dotX} y={dotY - 7} textAnchor="middle" fontSize={8.5} fontWeight={800} fill={litmU > 0.5 ? PW.ruby : PW.muted} fontFamily={PW.mono}>
                  target @ 62%
                </text>
              </svg>
              <div style={{ fontSize: 11, lineHeight: 1.4 }}>
                <div
                  style={{
                    fontWeight: 800,
                    color: PW.ink2,
                    opacity: 1 - litmU,
                  }}
                >
                  Attention profile · nominal
                </div>
                <div
                  style={{
                    fontWeight: 700,
                    color: PW.rubyDeep,
                    opacity: litmU * prog(t, 0.76, 0.79),
                  }}
                >
                  LOST IN THE MIDDLE — center of window unreadable; definition = 1 of 1,420 spans
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* ══ RIGHT PANEL — PATCHWORK: 4-step structural resolution ═══════ */}
        <div
          style={{
            flex: '0 0 calc(50% - 10px)',
            width: 'calc(50% - 10px)',
            maxWidth: 'calc(50% - 10px)',
            minWidth: 0,
            boxSizing: 'border-box',
            background: PW.white,
            border: `1.5px solid ${PW.emerald}`,
            borderRadius: 18,
            padding: 16,
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            boxShadow: PW.glowEmerald,
            overflow: 'hidden',
          }}
        >
          {/* Panel header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span
              style={{
                fontSize: 14,
                fontWeight: 800,
                color: PW.emerald,
                letterSpacing: '0.06em',
                textTransform: 'uppercase',
              }}
            >
              Patchwork · AST + CodeKG Resolution
            </span>
            <span
              style={{
                fontSize: 11,
                fontWeight: 800,
                color: PW.emerald,
                background: PW.tintEmerald,
                border: `1px solid ${PW.emerald}33`,
                padding: '3px 10px',
                borderRadius: 999,
                letterSpacing: '0.05em',
              }}
            >
              4-STEP · STRUCTURAL
            </span>
          </div>

          {/* Step stepper */}
          <div style={{ height: 26 }}>
            <Stepper
              labels={['QUERY', 'TREE-SITTER', 'KG 1-HOP', 'EXTRACT']}
              phase={phase}
              color={PW.emerald}
              tint={PW.tintEmerald}
              opacity={stepOp}
            />
          </div>

          {/* Query chip (arrives at step 1, persists with live status) */}
          <div
            style={{
              height: 52,
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              opacity: appear(t, 0.02),
            }}
          >
            <div
              style={{
                background: PW.ink,
                borderRadius: 10,
                padding: '10px 16px',
                fontFamily: PW.mono,
                fontSize: 14,
                color: TERM.cyan,
                border: `1px solid ${PW.emerald}44`,
              }}
            >
              $ resolve_symbol("calc_tax")
            </div>
            <span
              style={{
                fontFamily: PW.mono,
                fontSize: 12,
                fontWeight: 700,
                color: PW.muted,
                whiteSpace: 'nowrap',
              }}
            >
              {qStatus(0, '→ dispatch to CodeKG pipeline', PW.muted)}
              {qStatus(1, '→ tree-sitter indexing · 0.8 ms', PW.indigo)}
              {qStatus(2, '→ PageRank 1-hop walk', PW.cyan)}
              {qStatus(3, '✓ resolved · 32 tokens · 2.1 ms', PW.emerald)}
            </span>
          </div>

          {/* Stage area: 4 absolutely-positioned stages, one visible per phase */}
          <div style={{ flex: 1, minHeight: 0, position: 'relative' }}>
            {/* ── S1: query decomposition ── */}
            <StageCard op={s1op} step={1} title="SYMBOL QUERY · DECOMPOSITION" color={PW.indigo}>
              <div style={{ width: '100%', fontFamily: PW.mono, fontSize: 15 }}>
                {[
                  { k: 'symbol', v: '"calc_tax"', op: s1line(0) },
                  { k: 'scope', v: 'repo · 50,001 files', op: s1line(1) },
                  { k: 'strategy', v: 'structural — not text', op: s1line(2) },
                ].map((r, i) => (
                  <div
                    key={i}
                    style={{
                      display: 'flex',
                      gap: 12,
                      padding: '9px 4px',
                      borderBottom: `1px solid ${PW.border}`,
                      opacity: r.op,
                    }}
                  >
                    <span style={{ width: 86, color: PW.muted, fontWeight: 700, fontSize: 12.5 }}>{r.k}</span>
                    <span style={{ color: PW.ink, fontWeight: 700 }}>{r.v}</span>
                  </div>
                ))}
                <div
                  style={{
                    textAlign: 'center',
                    marginTop: 16,
                    color: PW.indigo,
                    fontWeight: 800,
                    fontSize: 13,
                    opacity: s1line(3) * dispatchOp,
                  }}
                >
                  ↓ dispatch to tree-sitter index
                </div>
              </div>
            </StageCard>

            {/* ── S2: tree-sitter AST build + declaration scan ── */}
            <StageCard op={s2op} step={2} title="TREE-SITTER PARSE · DECLARATION SCAN" color={PW.emerald}>
              <svg width={460} height={310} viewBox="0 0 460 310">
                {AST_EDGES.map(([a, b], i) => {
                  const A = AST_NODES[a];
                  const B = AST_NODES[b];
                  return (
                    <line
                      key={i}
                      x1={A.x}
                      y1={A.y + 15}
                      x2={B.x}
                      y2={B.y - 15}
                      stroke={PW.borderCard}
                      strokeWidth={1.5}
                      opacity={Math.min(prog(t, B.ap, B.ap + 0.03), 0.8)}
                    />
                  );
                })}
                {AST_NODES.map((n, i) => {
                  const ap = prog(t, n.ap, n.ap + 0.04);
                  const visited = sweeping && sweepX >= n.x;
                  const hot = !!n.target && glowP > 0;
                  return (
                    <g key={i} opacity={ap} transform={`translate(${n.x}, ${n.y - 8 * (1 - ap)})`}>
                      {hot && (
                        <rect
                          x={-n.w / 2 - 6}
                          y={-15 - 6}
                          width={n.w + 12}
                          height={30 + 12}
                          rx={9}
                          fill="none"
                          stroke={PW.emerald}
                          strokeWidth={2}
                          opacity={0.45 + 0.4 * pulse(t, 4)}
                        />
                      )}
                      <rect
                        x={-n.w / 2}
                        y={-15}
                        width={n.w}
                        height={30}
                        rx={6}
                        fill={hot ? PW.tintEmerald : PW.white}
                        stroke={hot ? PW.emerald : visited ? PW.cyan : PW.borderCard}
                        strokeWidth={hot ? 2.5 : visited ? 2 : 1.2}
                      />
                      <text y={-2} textAnchor="middle" fontSize={11.5} fontWeight={700} fill={hot ? PW.emeraldDeep : PW.ink} fontFamily={PW.mono}>
                        {n.label}
                      </text>
                      {n.sub ? (
                        <text y={10} textAnchor="middle" fontSize={9} fill={PW.muted} fontFamily={PW.mono}>
                          {n.sub}
                        </text>
                      ) : null}
                      {visited && !hot ? (
                        <circle cx={n.w / 2 - 8} cy={-8} r={4.5} fill={PW.cyan} />
                      ) : null}
                    </g>
                  );
                })}
                {sweeping ? (
                  <line x1={sweepX} y1={16} x2={sweepX} y2={208} stroke={PW.cyan} strokeWidth={2} opacity={0.55} />
                ) : null}
                {chipP > 0 ? (
                  <g transform="translate(238, 244)" opacity={chipP}>
                    <rect x={-132} y={-15} width={264} height={30} rx={15} fill={PW.emerald} />
                    <text y={4} textAnchor="middle" fontSize={11.5} fontWeight={800} fill={PW.white} fontFamily={PW.mono}>
                      DECLARATION · L88 · 32-TOKEN SPAN
                    </text>
                  </g>
                ) : null}
                <text
                  x={452}
                  y={296}
                  textAnchor="end"
                  fontSize={10.5}
                  fontWeight={700}
                  fill={PW.muted}
                  fontFamily={PW.mono}
                  opacity={win(t, 0.44, 0.5, 0.02)}
                >
                  tree-sitter · parse 0.8 ms
                </text>
              </svg>
            </StageCard>

            {/* ── S3: CodeKG PageRank 1-hop walk ── */}
            <StageCard op={s3op} step={3} title="CODEKG PAGERANK · 1-HOP REFERENCE WALK" color={PW.cyan}>
              <svg width={460} height={310} viewBox="0 0 460 310">
                {/* noise edges: what grep would follow */}
                {[
                  [110, 106, 120, 210],
                  [130, 106, 240, 210],
                  [150, 106, 360, 210],
                ].map(([x1, y1, x2, y2], i) => (
                  <line
                    key={i}
                    x1={x1}
                    y1={y1}
                    x2={x2}
                    y2={y2}
                    stroke={PW.borderCard}
                    strokeWidth={1.5}
                    strokeDasharray="4 4"
                    opacity={noiseEdgeP * 0.8}
                  />
                ))}
                <text x={210} y={152} textAnchor="middle" fontSize={10} fill={PW.faint} fontFamily={PW.mono} opacity={noiseEdgeP}>
                  grep would chase every text hit
                </text>

                {/* the 1-hop caller edge (bright, dash-flowing) */}
                <line x1={185} y1={84} x2={290} y2={84} stroke={PW.border} strokeWidth={3} opacity={0.5} />
                <line
                  x1={185}
                  y1={84}
                  x2={185 + 105 * Math.min(1, walkP)}
                  y2={84}
                  stroke={PW.emerald}
                  strokeWidth={3}
                  strokeDasharray="7 5"
                  strokeDashoffset={dashOffset}
                  opacity={kgNodeP}
                />
                {/* walking particle */}
                {particleOp > 0 ? (
                  <circle
                    cx={185 + 105 * walkP}
                    cy={84}
                    r={6}
                    fill={PW.emerald}
                    opacity={particleOp}
                  />
                ) : null}

                {/* start node */}
                <g transform="translate(95, 84)" opacity={kgNodeP}>
                  <rect x={-88} y={-22} width={176} height={44} rx={8} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={2} />
                  <text y={-3} textAnchor="middle" fontSize={13} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>
                    calc_tax (def)
                  </text>
                  <text y={12} textAnchor="middle" fontSize={10} fill={PW.emerald} fontFamily={PW.mono}>
                    tax_service.py:88
                  </text>
                </g>

                {/* caller node (lights up on resolve) */}
                <g transform="translate(370, 84)" opacity={kgNodeP}>
                  {callerGlow > 0 ? (
                    <rect
                      x={-78}
                      y={-27}
                      width={156}
                      height={54}
                      rx={10}
                      fill="none"
                      stroke={PW.emerald}
                      strokeWidth={2}
                      opacity={0.4 + 0.4 * pulse(t, 4) * callerGlow}
                    />
                  ) : null}
                  <rect
                    x={-75}
                    y={-22}
                    width={150}
                    height={44}
                    rx={8}
                    fill={resolved ? PW.tintEmerald : PW.white}
                    stroke={resolved ? PW.emerald : PW.borderCard}
                    strokeWidth={resolved ? 2.5 : 1.2}
                  />
                  <text y={-3} textAnchor="middle" fontSize={12} fontWeight={800} fill={resolved ? PW.emeraldDeep : PW.ink} fontFamily={PW.mono}>
                    checkout_flow.py:54
                  </text>
                  <text y={12} textAnchor="middle" fontSize={10} fill={resolved ? PW.emerald : PW.muted} fontFamily={PW.mono}>
                    1-HOP CALLER
                  </text>
                </g>

                {/* distractor nodes (struck) */}
                {[
                  { x: 120, l1: 'tax.py:302', l2: 'legacy v1 def' },
                  { x: 240, l1: 'mock:88', l2: 'test mock' },
                  { x: 360, l1: 'migration.md:15', l2: 'doc note' },
                ].map((n, i) => (
                  <g key={i} transform={`translate(${n.x}, 232)`} opacity={kgNodeP * 0.75}>
                    <rect x={-62} y={-18} width={124} height={36} rx={7} fill={PW.white} stroke={PW.border} strokeWidth={1.2} />
                    <text y={-2} textAnchor="middle" fontSize={10.5} fontWeight={700} fill={PW.muted} fontFamily={PW.mono}>
                      {n.l1}
                    </text>
                    <text y={11} textAnchor="middle" fontSize={9} fill={PW.faint} fontFamily={PW.mono}>
                      {n.l2}
                    </text>
                    {crossP(i) > 0 ? (
                      <g opacity={crossP(i)}>
                        <line x1={-52} y1={-12} x2={52} y2={12} stroke={PW.ruby} strokeWidth={2} />
                        <line x1={-52} y1={12} x2={52} y2={-12} stroke={PW.ruby} strokeWidth={2} />
                      </g>
                    ) : null}
                  </g>
                ))}

                {/* rank chip */}
                {rankChip > 0 ? (
                  <g transform="translate(237, 40)" opacity={rankChip}>
                    <rect x={-78} y={-13} width={156} height={26} rx={13} fill={PW.cyan} />
                    <text y={4} textAnchor="middle" fontSize={10.5} fontWeight={800} fill={PW.white} fontFamily={PW.mono}>
                      1-HOP · PAGERANK 0.87
                    </text>
                  </g>
                ) : null}

                {/* punchline */}
                <text
                  x={230}
                  y={292}
                  textAnchor="middle"
                  fontSize={11.5}
                  fontWeight={800}
                  fill={PW.emeraldDeep}
                  fontFamily={PW.mono}
                  opacity={punchP}
                >
                  grep returns 4 hits · PageRank returns 1 caller
                </text>
              </svg>
            </StageCard>

            {/* ── S4: exact slice extraction ── */}
            <StageCard op={s4op} step={4} title="EXACT SLICE · ZERO NOISE" color={PW.emerald}>
              <div
                style={{
                  width: '100%',
                  height: '100%',
                  background: PW.ink,
                  borderRadius: 12,
                  padding: '18px 22px',
                  fontFamily: PW.mono,
                  position: 'relative',
                  opacity: s4card,
                }}
              >
                <div style={{ fontSize: 13, color: TERM.dim, marginBottom: 14, opacity: s4l1 }}>
                  # src/finance/tax_service.py · L88–91 · 32 tokens
                </div>
                <div style={{ fontSize: 16.5, lineHeight: 1.75, color: TERM.text, opacity: s4l2 }}>
                  <span style={{ color: '#F43F5E' }}>def</span>{' '}
                  <span style={{ color: TERM.cyan }}>calc_tax</span>(base:{' '}
                  <span style={{ color: TERM.cyan }}>float</span>, rate:{' '}
                  <span style={{ color: TERM.cyan }}>float</span>)
                  <span style={{ color: TERM.dim }}> → float</span>:
                  {phase === 3 && s4l2 >= 1 && s4l3 < 1 && (
                    <span style={{ opacity: blinkOn ? 1 : 0.2 }}>▊</span>
                  )}
                </div>
                <div style={{ fontSize: 16.5, lineHeight: 1.75, color: TERM.text, opacity: s4l3, paddingLeft: 28 }}>
                  <span style={{ color: '#F43F5E' }}>return</span> base * rate
                  {phase === 3 && s4l3 >= 1 && (
                    <span style={{ opacity: blinkOn ? 1 : 0.2 }}>▊</span>
                  )}
                </div>
                <div
                  style={{
                    position: 'absolute',
                    right: 20,
                    top: 18,
                    fontSize: 13,
                    fontWeight: 800,
                    color: PW.emerald,
                    background: `${PW.emerald}1A`,
                    border: `1.5px solid ${PW.emerald}55`,
                    borderRadius: 999,
                    padding: '5px 14px',
                    opacity: win(t, 0.85, 1, 0.03),
                  }}
                >
                  {Math.round(32 * statE)} TOKENS · ZERO NOISE
                </div>
              </div>
            </StageCard>
          </div>

          {/* Bottom result strip (counts up during S4, holds, fades at boundary) */}
          <div
            style={{
              height: 108,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              gap: 10,
              opacity: stripOp,
            }}
          >
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 6 }}>
              {[
                { v: `${Math.round(32 * statE)}`, l: 'TOKENS INJECTED', c: PW.indigo, tint: PW.tintIndigo },
                { v: `${(11.4 * statE).toFixed(1)} ms`, l: 'LOOKUP LATENCY', c: PW.emerald, tint: PW.tintEmerald },
                { v: `${(99.8 * statE).toFixed(1)}%`, l: 'NOISE CUT', c: PW.cyan, tint: PW.tintCyan },
              ].map((s, i) => (
                <div
                  key={i}
                  style={{
                    background: s.tint,
                    border: `1px solid ${s.c}33`,
                    borderRadius: 10,
                    padding: '7px 4px',
                    textAlign: 'center',
                    minWidth: 0,
                  }}
                >
                  <div style={{ fontSize: 17, fontWeight: 800, color: s.c, fontFamily: PW.mono }}>{s.v}</div>
                  <div style={{ fontSize: 8.5, fontWeight: 700, color: s.c, letterSpacing: '0.02em', whiteSpace: 'nowrap' }}>{s.l}</div>
                </div>
              ))}
            </div>
            <div
              style={{
                background: PW.tintEmerald,
                border: `1.5px solid ${PW.emerald}`,
                borderRadius: 10,
                padding: '7px 10px',
                color: PW.emeraldDeep,
                fontSize: 11.5,
                fontWeight: 700,
                lineHeight: 1.35,
                opacity: checkOp,
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
            >
              ✓ Exact definition · 1 caller · 0 distractors — edits with confidence
            </div>
          </div>
        </div>
      </div>
    </WidgetCanvas>
  );
};
