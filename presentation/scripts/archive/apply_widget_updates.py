"""
apply_widget_updates.py
Applies all typography scaling, contrast enhancements, and academic integrity refactorings
to the Remotion widgets in presentation/remotion/src/widgets/.
"""

import os
import re

BASE_DIR = os.path.abspath("presentation/remotion/src/widgets")

# 1. Update Widget02_ProblemUsers.tsx
w02_path = os.path.join(BASE_DIR, "Widget02_ProblemUsers.tsx")
with open(w02_path, "r", encoding="utf-8") as f:
    w02 = f.read()

# Terminal command font size & weight
w02 = w02.replace(
    '<div style={{ fontSize: 16, color: PW.ink, marginBottom: 8 }}>',
    '<div style={{ fontSize: 18, fontWeight: 700, color: PW.ink, marginBottom: 8 }}>'
)
# Terminal hit rows
w02 = w02.replace(
    '''                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 14.5,
                }}''',
    '''                  transform: `translateX(${(1 - p) * -14}px)`,
                  fontSize: 18,
                  fontWeight: 700,
                }}'''
)
# Hit file span
w02 = w02.replace(
    '<span style={{ color: i === 2 ? PW.ruby : PW.muted, minWidth: 268 }}>{h.file}</span>',
    '<span style={{ color: i === 2 ? PW.ruby : PW.ink2, minWidth: 268, fontWeight: 700 }}>{h.file}</span>'
)
# Hit line span
w02 = w02.replace(
    '<span style={{ color: i === 2 ? PW.rubyDeep : PW.ink2, fontStyle: i === 5 ? \'italic\' : \'normal\' }}>{h.line}</span>',
    '<span style={{ color: i === 2 ? PW.rubyDeep : PW.ink, fontStyle: i === 5 ? \'italic\' : \'normal\' }}>{h.line}</span>'
)
# Query container
w02 = w02.replace(
    '''          padding: '14px 18px',
          fontFamily: PW.mono,
          fontSize: 17,
          color: PW.ink,''',
    '''          padding: '14px 18px',
          fontFamily: PW.mono,
          fontSize: 18,
          fontWeight: 700,
          color: PW.ink,'''
)
# AST node text in AstGraph
w02 = w02.replace(
    '''              fontSize={14.5}
              fontWeight={700}
              fill={isTarget && resolve > 0.5 ? PW.emeraldDeep : PW.ink2}''',
    '''              fontSize={18}
              fontWeight={800}
              fill={isTarget && resolve > 0.5 ? PW.emeraldDeep : PW.ink}'''
)
# Latency chip
w02 = w02.replace(
    '''        <rect x={0} y={-16} width={92} height={32} rx={16} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={46} y={6} textAnchor="middle" fontSize={15} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>''',
    '''        <rect x={0} y={-16} width={100} height={34} rx={17} fill={PW.tintEmerald} stroke={PW.emerald} strokeWidth={1.5} />
        <text x={50} y={6} textAnchor="middle" fontSize={17} fontWeight={800} fill={PW.emeraldDeep} fontFamily={PW.mono}>'''
)
# Left and right headers
w02 = w02.replace(
    '<span style={{ fontSize: 16, color: PW.muted, fontWeight: 600 }}>50,000-file repo · full-text scan</span>',
    '<span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>50,000-file repo · full-text scan</span>'
)
w02 = w02.replace(
    '<span style={{ fontSize: 16, color: PW.muted, fontWeight: 600 }}>one symbol · exact node</span>',
    '<span style={{ fontSize: 17, color: PW.ink2, fontWeight: 700 }}>one symbol · exact node</span>'
)
# TERMINAL label
w02 = w02.replace(
    '<span style={{ fontSize: 13, color: PW.muted, fontWeight: 700, letterSpacing: \'0.08em\' }}>TERMINAL</span>',
    '<span style={{ fontSize: 14, color: PW.muted, fontWeight: 700, letterSpacing: \'0.08em\' }}>TERMINAL</span>'
)

with open(w02_path, "w", encoding="utf-8") as f:
    f.write(w02)
print("Updated Widget02_ProblemUsers.tsx")


# 2. Update Widget05_ComplexChallenge.tsx
w05_path = os.path.join(BASE_DIR, "Widget05_ComplexChallenge.tsx")
with open(w05_path, "r", encoding="utf-8") as f:
    w05 = f.read()

# Replace CELL_MEANS with CELL_QUANTITIES (Hypothesis mapping)
old_cell_means = '''/** Cell means of the 2³ design (in pp) — R·E·V is the interaction cell. */
const CELL_MEANS = [4.0, 5.2, 4.8, 4.5, 6.4, 7.1, 6.9, 13.4];'''

new_cell_quantities = '''/**
 * Hypothesis map for the 2³ design — WHAT each cell's mean is used to
 * estimate (pre-registered quantities only; no post-hoc values are shown).
 */
const CELL_QUANTITIES = [
  { label: 'baseline', quantity: 'μ₀' },
  { label: 'main effect', quantity: 'β₁' },
  { label: 'main effect', quantity: 'β₂' },
  { label: 'main effect', quantity: 'β₃' },
  { label: '2-way', quantity: 'β₁₂' },
  { label: '2-way', quantity: 'β₁₃' },
  { label: '2-way', quantity: 'β₂₃' },
  { label: '3-way · H₀', quantity: 'β₁₂₃' },
];'''

w05 = w05.replace(old_cell_means, new_cell_quantities)

# Wireframe contrast
w05 = w05.replace(
    'const depthOpacity = (p: Projected) => 0.28 + 0.5 * ((p.z / 2 + 1) / 2);',
    'const depthOpacity = (p: Projected) => 0.45 + 0.55 * ((p.z / 2 + 1) / 2);'
)
w05 = w05.replace(
    '<line key={i} x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke={PW.borderCard} strokeWidth={2} opacity={o} />',
    '<line key={i} x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke={PW.borderCard} strokeWidth={3.5} opacity={o} />'
)
w05 = w05.replace(
    '''            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={4.5} strokeLinecap="round" opacity={0.9 * o} />
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={12} strokeLinecap="round" opacity={0.18 * o} />''',
    '''            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={6} strokeLinecap="round" opacity={0.95 * o} />
            <line x1={A.X} y1={A.Y} x2={B.X} y2={B.Y} stroke="url(#pwDiag)" strokeWidth={16} strokeLinecap="round" opacity={0.25 * o} />'''
)
# Vertex label size and contrast
w05 = w05.replace(
    '''              fontSize={isFull ? 13 : 12}
              fontWeight={800}
              fill={isFull ? PW.emeraldDeep : isBaseline ? PW.muted : PW.ink2}''',
    '''              fontSize={isFull ? 17 : 15}
              fontWeight={800}
              fill={isFull ? PW.emeraldDeep : isBaseline ? PW.muted : PW.ink}'''
)

# Replace SynergyCallout & CellMeansStrip with HypothesisCard & HypothesisStrip
old_callouts_block = w05[w05.find("/* ── Synergy callout"):w05.find("/* ── Legend")]

new_callouts_block = '''/* ── Pre-registered hypothesis card (bottom-left) ─────────────────────────── */
const HypothesisCard: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const reveal = prog(t, 0.2, 0.3);
  return (
    <div
      style={{
        position: 'absolute',
        left: 88,
        bottom: 26,
        width: 520,
        background: PW.white,
        border: `1.5px solid ${PW.emerald}`,
        borderRadius: 18,
        boxShadow: PW.glowEmerald,
        padding: '22px 26px',
        opacity: env * prog(t, 0.1, 0.18),
      }}
    >
      <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.emerald, letterSpacing: '0.14em' }}>
        PRIMARY HYPOTHESIS · PRE-REGISTERED
      </div>
      <div style={{ fontSize: 42, fontWeight: 900, color: PW.ink, marginTop: 6 }}>
        H₀: β_REV = 0
      </div>
      <div style={{ fontSize: 13.5, color: PW.muted, marginTop: 4 }}>
        Binomial GLMM · logit link · u_repo random intercept
      </div>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 26, marginTop: 14 }}>
        <div>
          <div style={{ height: 32, width: 44, background: PW.electric, opacity: 0.5 * reveal + 0.3, borderRadius: 6 }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.muted, marginTop: 6, textAlign: 'center' }}>
            H₀: ADDITIVE
          </div>
        </div>
        <div>
          <div style={{ height: 68, width: 44, background: PW.cyan, borderRadius: 6, boxShadow: PW.glowCyan, opacity: 0.35 + 0.65 * reveal }} />
          <div style={{ fontSize: 11.5, fontWeight: 700, color: PW.cyan, marginTop: 6, textAlign: 'center' }}>
            H₁: β₁₂₃ ≠ 0
          </div>
        </div>
        <div style={{ fontSize: 13, color: PW.muted, lineHeight: 1.5 }}>
          <div>Decision rule: reject at α = 0.05, BH-FDR q = 0.05 across 28 contrasts.</div>
          <div style={{ color: PW.faint }}>All 8 cell means — incl. the R·E·V cell — to be estimated from the 320-rollout sweep.</div>
        </div>
      </div>
    </div>
  );
};

/* ── Hypothesis-map strip (bottom-right) ───────────────────────────────────── */
const HypothesisStrip: React.FC<{ t: number; env: number }> = ({ t, env }) => {
  const lit = prog(t, 0.2, 0.3);
  return (
    <div
      style={{
        position: 'absolute',
        right: 88,
        bottom: 26,
        width: 660,
        background: PW.white,
        border: `1px solid ${PW.border}`,
        borderRadius: 18,
        boxShadow: PW.shadowCard,
        padding: '20px 24px 16px',
        opacity: env * prog(t, 0.14, 0.22),
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontSize: 12.5, fontWeight: 800, color: PW.muted, letterSpacing: '0.12em' }}>
          2³ DESIGN · WHAT EACH CELL ESTIMATES
        </div>
        <Pill label="pre-registered · sweep pending" color={PW.indigo} tint={PW.tintIndigo} border={PW.indigo} size={12} opacity={lit} />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(8, 1fr)', gap: 8, marginTop: 12 }}>
        {CELL_QUANTITIES.map((q, i) => {
          const full = i === 7;
          return (
            <div
              key={i}
              style={{
                background: full ? PW.tintEmerald : PW.elevated,
                border: `1px solid ${full ? PW.emerald : PW.border}`,
                borderRadius: 10,
                padding: '8px 2px 7px',
                textAlign: 'center',
                opacity: lit,
                transform: `translateY(${(1 - prog(t, 0.2 + i * 0.02, 0.2 + i * 0.02 + 0.05)) * 8}px)`,
                boxShadow: full ? PW.glowEmerald : 'none',
              }}
            >
              <div style={{ fontSize: 12, fontWeight: 700, color: full ? PW.emeraldDeep : PW.muted, fontFamily: PW.mono }}>
                {CONFIGS[i].label}
              </div>
              <div style={{ fontSize: 14, fontWeight: 800, color: full ? PW.emeraldDeep : PW.ink, marginTop: 2, fontFamily: PW.mono }}>
                {q.quantity}
              </div>
              <div style={{ fontSize: 10, fontWeight: 700, color: PW.faint, marginTop: 1 }}>{q.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

'''

w05 = w05.replace(old_callouts_block, new_callouts_block)

# Update composition calls
w05 = w05.replace('<SynergyCallout t={t} env={env} />', '<HypothesisCard t={t} env={env} />')
w05 = w05.replace('<CellMeansStrip t={t} env={env} />', '<HypothesisStrip t={t} env={env} />')
w05 = w05.replace(
    'subtitle="Three binary treatments · one full revolution per loop · non-linear interaction on the space diagonal"',
    'subtitle="R = Retrieval · E = Editing · V = Repair — pre-registered hypotheses only; results await the 320-rollout sweep"'
)

with open(w05_path, "w", encoding="utf-8") as f:
    f.write(w05)
print("Updated Widget05_ComplexChallenge.tsx")


# 3. Update Widget06_Architecture.tsx
w06_path = os.path.join(BASE_DIR, "Widget06_Architecture.tsx")
with open(w06_path, "r", encoding="utf-8") as f:
    w06 = f.read()

# Module descriptions & typography
w06 = w06.replace("sub1: 'Qwen 27B local · 245K context',", "sub1: 'Qwen 3.8-27B local · 245K ctx',")
w06 = w06.replace("sub2: 'β₁₂₃ test · p < 0.001',", "sub2: 'β₁₂₃ interaction · H₀: β = 0',")
w06 = w06.replace(
    '<div style={{ marginTop: 16, fontSize: 13.5, color: PW.muted, lineHeight: 1.65 }}>',
    '<div style={{ marginTop: 16, fontSize: 15.5, color: PW.ink2, fontWeight: 600, lineHeight: 1.6 }}>'
)
w06 = w06.replace(
    '<div style={{ fontSize: 11.5, fontWeight: 800, color: m.color, letterSpacing: \'0.12em\' }}>{m.id} MODULE</div>',
    '<div style={{ fontSize: 13, fontWeight: 800, color: m.color, letterSpacing: \'0.12em\' }}>{m.id} MODULE</div>'
)
w06 = w06.replace(
    '<div style={{ fontSize: 19, fontWeight: 800, color: PW.ink, marginTop: 1 }}>{m.name}</div>',
    '<div style={{ fontSize: 21, fontWeight: 800, color: PW.ink, marginTop: 1 }}>{m.name}</div>'
)
w06 = w06.replace('fontSize={16} fontWeight={900} fill={m.color}', 'fontSize={18} fontWeight={900} fill={m.color}')
w06 = w06.replace(
    'subtitle="one fixed 27B local model · every module can run, bypass, or be analyzed in isolation"',
    'subtitle="one fixed Qwen 3.8-27B local model · every module can run, bypass, or be analyzed in isolation"'
)
w06 = w06.replace(
    '<span style={{ fontSize: 14.5, color: PW.muted, fontWeight: 600 }}>',
    '<span style={{ fontSize: 16.5, color: PW.ink2, fontWeight: 700 }}>'
)

with open(w06_path, "w", encoding="utf-8") as f:
    f.write(w06)
print("Updated Widget06_Architecture.tsx")


# 4. Update Widget07_POCFeasibility.tsx
w07_path = os.path.join(BASE_DIR, "Widget07_POCFeasibility.tsx")
with open(w07_path, "r", encoding="utf-8") as f:
    w07 = f.read()

# Font scaling
w07 = w07.replace(
    '<div style={{ marginTop: 18, fontFamily: PW.mono, fontSize: 17, lineHeight: 1.75, flex: 1 }}>',
    '<div style={{ marginTop: 18, fontFamily: PW.mono, fontSize: 19, lineHeight: 1.75, flex: 1 }}>'
)
w07 = w07.replace('const sw = 108;', 'const sw = 120;')
w07 = w07.replace(
    '<text x={0} y={5} textAnchor="middle" fontSize={14} fontWeight={700} fill={rReveal > 0.5 || n.query ? PW.ink : PW.ink2} fontFamily={PW.mono}>',
    '<text x={0} y={5} textAnchor="middle" fontSize={15.5} fontWeight={800} fill={rReveal > 0.5 || n.query ? PW.ink : PW.ink2} fontFamily={PW.mono}>'
)
w07 = w07.replace(
    '<span style={{ fontSize: 14.5, color: PW.faint, fontWeight: 600 }}>awaiting patch…</span>',
    '<span style={{ fontSize: 16, color: PW.faint, fontWeight: 600 }}>awaiting patch…</span>'
)
w07 = w07.replace(
    '<span style={{ fontSize: 16, fontWeight: 700, color: PW.amberDeep }}>PARSING PATCH v2…</span>',
    '<span style={{ fontSize: 18, fontWeight: 800, color: PW.amberDeep }}>PARSING PATCH v2…</span>'
)
w07 = w07.replace(
    '<span style={{ fontSize: 16, fontWeight: 700, color: PW.amberDeep }}>REPAIRING</span>',
    '<span style={{ fontSize: 18, fontWeight: 800, color: PW.amberDeep }}>REPAIRING</span>'
)
w07 = w07.replace(
    '''          <span style={{ fontSize: 16, fontWeight: 800, color: PW.emeraldDeep }}>
            ✓ REPAIRED · 1 edit · 0.8 ms
          </span>''',
    '''          <span style={{ fontSize: 18, fontWeight: 800, color: PW.emeraldDeep }}>
            ✓ REPAIRED · 1 edit · 0.8 ms
          </span>'''
)
w07 = w07.replace(
    '<span style={{ fontSize: 14.5, fontWeight: 700, color: PW.emeraldDeep }}>AST round-trip OK · 0 bytes lost</span>',
    '<span style={{ fontSize: 16.5, fontWeight: 700, color: PW.emeraldDeep }}>AST round-trip OK · 0 bytes lost</span>'
)
w07 = w07.replace(
    '<span style={{ fontSize: 14.5, fontWeight: 700, color: PW.emeraldDeep }}>SANDBOX READY · docker 740 ms</span>',
    '<span style={{ fontSize: 16.5, fontWeight: 700, color: PW.emeraldDeep }}>SANDBOX READY · docker 740 ms</span>'
)
w07 = w07.replace(
    '<div style={{ fontFamily: PW.mono, fontSize: 13, color: PW.faint, marginTop: 12 }}>',
    '<div style={{ fontFamily: PW.mono, fontSize: 15, color: PW.faint, marginTop: 12 }}>'
)
w07 = w07.replace('POC-LITE · 4/4 PILLARS VALIDATED', 'SPIKE · 4/4 MICRO-BENCHMARKS MEASURED')
w07 = w07.replace(
    'subtitle="parse · rank · gate & repair — every claim measured on 100k LOC Python"',
    'subtitle="parse · rank · gate & repair — micro-benchmarks from our active feasibility spike"'
)

with open(w07_path, "w", encoding="utf-8") as f:
    f.write(w07)
print("Updated Widget07_POCFeasibility.tsx")

print("\nAll 4 Remotion widgets updated successfully.")
