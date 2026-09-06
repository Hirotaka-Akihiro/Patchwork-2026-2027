# Patchwork — Executive Light Design System
## Slide Design Specification & Visual Conduit Standard

**Artifact:** `docs/slide_design_system.md` · **Version:** 2.1 (committee deck)
**Canvas:** 16:9 widescreen — PowerPoint `13.333" × 7.5"` (96 dpi ≈ 1280×720 px) · Remotion video widgets rendered at `1152 × 950 px @ 30 fps`
**Audience:** Multidisciplinary FYP Committee (Data Science, AI, Computer Science, Software Engineering)
**Companion documents:** `docs/speaker_script_and_timing_guide.md` (slide content & timing), `presentation/remotion/src/lightTheme.ts` (current Remotion tokens — delta in §6)

> **The aesthetic north star:** an Apple / Stripe / McKinsey keynote — porcelain-white canvas,
> generous whitespace, high-contrast slate typography, and *conduits* where other decks draw boxes.
> Every diagram should read as a **flow of information**, not a stack of rectangles.

---

## Table of Contents

1. [Design Philosophy & Guiding Rules](#1-design-philosophy--guiding-rules)
2. [Harmonious Color Palette & Design Tokens](#2-harmonious-color-palette--design-tokens)
3. [Typographic Hierarchy & Scale](#3-typographic-hierarchy--scale)
4. [Visual Conduit Components & Iconography](#4-visual-conduit-components--iconography)
5. [Slide-by-Slide Layout Blueprints (Slides 1–10)](#5-slide-by-slide-layout-blueprints)
6. [Remotion Theme Tokens (100% Visual Parity)](#6-remotion-theme-tokens)
- [Appendix A: WCAG Contrast Math](#appendix-a-wcag-contrast-math)
- [Appendix B: Unit & Scaling Conventions](#appendix-b-unit--scaling-conventions)

---

## 1. Design Philosophy & Guiding Rules

### 1.1 Executive Light-Mode Principles

1. **Porcelain white, never gray-canvas.** The base background is pure `#FFFFFF`. Depth is
   communicated by *tonal layering* (Base → Elevated `#F8FAFC` → Inset Well `#F1F5F9`) and
   whisper-soft shadows — not by darkening the page.
2. **Whitespace is the first material.** Minimum 55% of any slide area must be empty canvas.
   Margins: 0.8" left/right, 0.6" top, 0.7" bottom. The content zone is deliberately *smaller*
   than the canvas so the deck breathes.
3. **Mathematical contrast discipline (WCAG AAA).** All headline and body text must clear
   WCAG AAA (≥ 7:1). Our slate scale delivers it exactly:
   - `#0F172A` (Primary Slate) on `#FFFFFF` → **17.9 : 1** (exceeds AAA 7:1 by 10.9 points)
   - `#334155` (Secondary) on `#FFFFFF` → **10.4 : 1** (exceeds AAA by 3.4 points)
   - `#64748B` (Muted) on `#FFFFFF` → **4.8 : 1** — AA-only; *reserved for non-essential
     microcopy* (footnotes, slide numbers, axis labels) at ≥ 10 pt. It must never carry a
     claim, a number the panel must read, or an error state.
   - On Elevated cards (`#F8FAFC`): Primary 17.1:1, Secondary 9.9:1 — still AAA/AAA.
   - Accent colors are **large-scale only** (≥ 24 pt bold, or graphic ≥ 3:1); they are never
     small body text on white (see Appendix A).
4. **One brand accent, one status family.** Indigo (`#4F46E5`) is the single brand color.
   Emerald / Ruby / Amber are *status* colors used only as small dots, badges, and glow —
   never as large fills. Cyan (`#0EA5E9`) is reserved exclusively for *live conduit motion*
   inside video widgets and as 1 px animated strokes.
5. **Restraint over ornament.** No gradients on text, no glassmorphism, no multi-color
   confetti. The only permitted gradient is a 135° slate ink gradient on the *title slide
   hero rule* (§5, Slide 1). All decoration is geometry: lines, nodes, arcs, dots.

### 1.2 Anti-Box Discipline

Generic rectangular wireframes (thin outlined boxes containing a title and a bullet list)
are **forbidden** as primary content containers. They read as "PowerPoint default" and are
the single fastest way to lose a keynote audience. Replace them with the five conduit
primitives below:

| Primitive | What it is | Where it appears |
|---|---|---|
| **Visual Conduit** | A 2 px horizontal or vertical stroke (border color `#E2E8F0`, active `#6366F1`) with **node terminals** (12–14 px circles) where content attaches. Nodes carry the content; the line carries the *relationship*. | Slide 4 timeline, Slide 9 Gantt, video widget flows |
| **Interconnected Node Pipeline** | A sequence of numbered node pills (M1…M5) joined by conduits; a **bypass** is drawn as a dashed detour arc around a node to show a toggleable arm. | Slide 6 left column, Slide 6 video widget, Slide 7 rows |
| **Pill Tag** | Full-radius rounded chip (radius = ½ height), 11 pt semibold text, tinted fill (10% color + white) with a 1 px border in the 600-level color at 40% alpha. Used for venues, roles, statuses, deltas. | Kicker rows, team chips, "tested alone" tags, risk severity |
| **Metric Callout Tile** | A tile whose *dominant element is a number*: 44 pt ExtraBold numeral in ink or indigo, 11 pt uppercase label beneath, and a delta badge pill (`+32.8%`, `p < 0.001`) top-right. The tile is `#F8FAFC` elevated, 12 pt radius, whisper shadow — no border unless the metric is "live" (then 1 px indigo border + glow). | Slides 7, 8; video widget hero tiles |
| **Glowing Status Conduit** | A conduit stroke carrying a **soft outer glow** (`0 0 14 px` of the status color at 40% alpha) and a 6 px pulse dot traveling along it at 30 fps (Remotion). Emerald = passing, Ruby = failing, Amber = degraded, Cyan = data in flight. | All four video widgets; risk matrix on Slide 8 |

**Hard rules of anti-box discipline**

- No content container may have a border thicker than 1 px.
- No container may be *only* a rectangle with a title — every card must contain at least one
  conduit element (node, pill, tile, or icon+stroke) that establishes *relation* to another card.
- Dividers are **horizontal rules only** (1 px `#E2E8F0`, spanning the card's content width).
  Vertical cage lines in tables are forbidden (see §4.4).
- Corners: cards 12 pt (0.1667") · wells 12 px (0.125") · pills full-radius · video frame 14 px.
- Shadows are always *tinted ink*, never black:
  - `card` — `0 4px 20px -2px rgba(15,23,42,0.06), 0 2px 6px -1px rgba(15,23,42,0.03)`
  - `elevated` — `0 12px 32px -4px rgba(15,23,42,0.08), 0 4px 12px -2px rgba(15,23,42,0.04)`
  - `glow-indigo` — `0 0 14px rgba(99,102,241,0.40)`
  - `glow-emerald` — `0 0 12px rgba(5,150,105,0.40)`
  - `glow-cyan` — `0 0 12px rgba(14,165,233,0.45)`

### 1.3 The Global Grid (all slides)

All measurements are in inches, origin at the canvas top-left.

| Zone | Top | Bottom | Left | Right | Notes |
|---|---|---|---|---|---|
| **Header area** | `0.6"` | `1.6"` (height `1.0"`) | `0.8"` | `12.533"` | Kicker at `y 0.62"`, main title at `y 0.92"` (32 pt), both left-aligned at `x 0.8"` |
| **Header rule** | `1.66"` | `1.67"` | `0.8"` | `12.533"` | 1 px `#E2E8F0` hairline, full content width |
| **Content area** | `1.8"` | `6.8"` (height `5.0"`) | `0.8"` | `12.533"` (width `11.73"`) | Working zone for all slides |
| **Footer zone** | `7.05"` | `7.35"` | `0.8"` / `12.533"` | — | Left: "Patchwork · FYP Proposal Defense" 9 pt muted; Right: "0N / 10" 9 pt muted, `tnum` |
| **Video widget slot** (Slides 2, 5, 6, 7) | `1.95"` | `6.65"` (height `4.7"`) | `6.8"` | `12.5"` (width `5.7"`) | Vertically centered in content zone (1.95 → 6.65); leaves 0.15" breathing room above/below |

**Two-column video slides** (2, 5, 6, 7): left content column `x 0.8"–6.5"` (width `5.7"`) ·
gutter `0.3"` · video widget `x 6.8"–12.5"` (width `5.7"`) · right margin `0.833"`.

**Full-width slides** (3, 4, 8, 9, 10): content spans `0.8"–12.533"`. When two columns are used
inside a full-width slide (Slides 8, 9), split at the same 6.5"/6.8" seam so the deck feels
identical whether or not a widget is present.

Spacing scale (inches → 96-dpi px → Remotion px at ×1.5): `0.0625 → 6 → 9` · `0.125 → 12 → 18` ·
`0.25 → 24 → 36` · `0.375 → 36 → 54` · `0.5 → 48 → 72` · `0.75 → 72 → 108` · `1.0 → 96 → 144`.
Always snap spacing to this scale.

**Motion grammar (video widgets only):** 30 fps · master easing `cubic-bezier(0.22, 1, 0.36, 1)`
(expo-out) · entry durations 500–700 ms · conduit "data in flight" dash speed 12 px / 60 ms ·
pulse dots 2.4 s period · 20 s seamless loop per widget, with a 1.2 s black-tint fade only on
the very first frame (never a hard cut).

---

## 2. Harmonious Color Palette & Design Tokens

All values below are exact. HSL is CSS-standard (H in degrees, S/L in %). Contrast is
WCAG 2.x relative-luminance ratio against the stated surface (math in Appendix A).

### 2.1 Backgrounds

| Token | HEX | RGB | HSL | Use | On-base contrast (ink on it) |
|---|---|---|---|---|---|
| `bg-base` | `#FFFFFF` | 255, 255, 255 | hsl(0, 0%, 100%) | Slide canvas, video widget canvas | Primary 17.9:1 · Secondary 10.4:1 |
| `bg-elevated` | `#F8FAFC` | 248, 250, 252 | hsl(210, 40%, 98%) | Cards, metric tiles, table zebra rows | Primary 17.1:1 · Secondary 9.9:1 |
| `bg-inset` | `#F1F5F9` | 241, 245, 249 | hsl(210, 40%, 96%) | Inset wells (callouts, code wells, gap strips) | Primary 16.3:1 · Secondary 9.2:1 |

Layering law: Base (canvas) → Elevated (cards, max 2 levels deep) → Inset (a well *inside* a
card or the callout strip at the bottom of a slide). Never place a Base-white card directly on
a Base-white canvas without a shadow — depth must come from tone or shadow, one or the other.

### 2.2 Typography Colors

| Token | HEX | RGB | HSL | Role |
|---|---|---|---|---|
| `text-primary` | `#0F172A` | 15, 23, 42 | hsl(222, 47%, 11%) | Main title, metric numerals, kicker-on-dark — "ink" |
| `text-secondary` | `#334155` | 51, 65, 85 | hsl(215, 25%, 27%) | All body copy, table cells, subtitles |
| `text-muted` | `#64748B` | 100, 116, 139 | hsl(215, 16%, 47%) | Footnotes, citations, slide numbers, axis labels — **microcopy only** |
| `text-inverse` | `#FFFFFF` | 255, 255, 255 | hsl(0, 0%, 100%) | Text on indigo/ink fills and badges |

### 2.3 Accents & Status

| Token | HEX | RGB | HSL | Role |
|---|---|---|---|---|
| `accent-brand` | `#4F46E5` | 79, 70, 229 | hsl(243, 75%, 59%) | **The** brand color: kicker text, active nodes, links, primary pill borders, hero metric numerals. 6.3:1 on white (AAA for ≥ 24 pt text, AA for ≥ 14 pt) |
| `accent-electric` | `#6366F1` | 99, 102, 241 | hsl(239, 84%, 67%) | *Active/live* state of brand indigo: conduit strokes, node fills, glow base, "in flight" animations |
| `status-pass` | `#059669` | 5, 150, 105 | hsl(161, 94%, 30%) | Emerald — success dots, "PASS" badges, passing conduits. 3.8:1 on white → use at ≥ 14 pt bold or as dot/badge |
| `status-fail` | `#DC2626` | 220, 38, 38 | hsl(0, 72%, 51%) | Ruby — failure dots, "FAIL" badges, rejected-patch states. 4.8:1 on white |
| `status-warn` | `#D97706` | 217, 119, 6 | hsl(32, 95%, 44%) | Amber — risk dots, "DEGRADED"/watch items, timeout states. 3.2:1 on white → dot/badge only |
| `accent-cyan` | `#0EA5E9` | 14, 165, 233 | hsl(199, 89%, 48%) | **Motion-exclusive** cyan: data-in-flight pulse inside video widgets, 1 px animated conduit strokes. Never text. 2.8:1 on white (graphic/UI use only) |

### 2.4 Borders & Dividers

| Token | HEX | RGB | HSL | Role |
|---|---|---|---|---|
| `border-hairline` | `#E2E8F0` | 226, 232, 240 | hsl(214, 32%, 91%) | 1 px card borders, header rule, table row dividers, inactive conduit strokes |
| `border-card` | `#CBD5E1` | 203, 213, 225 | hsl(213, 27%, 84%) | Card accent borders — only on *interactive-emphasis* elements (live metric tile, active pipeline node) |

### 2.5 Derived Tints (badges, pill fills, table zebra)

Mix 10% of the 600-level color with 90% white (8% on zebra rows):

| Tint | HEX | Derived from | Use |
|---|---|---|---|
| `tint-indigo` | `#EEF2FF` | indigo-600 @ 10% | "M1–M2" module pills, R/E/V node chips |
| `tint-electric` | `#EEF2FF` | electric @ 10% | Active node fills in video widgets |
| `tint-emerald` | `#ECFDF5` | emerald @ 10% | PASS badge fills |
| `tint-ruby` | `#FEF2F2` | ruby @ 10% | FAIL badge fills |
| `tint-amber` | `#FFFBEB` | amber @ 10% | WARN / risk badge fills |
| `tint-cyan` | `#E0F2FE` | cyan @ 10% | "data in flight" pill in widgets |
| `tint-zebra` | `#F8FAFC` | — | Alternating table rows (identical to `bg-elevated`) |

### 2.6 Semantic usage rules

1. **Indigo is the only hue that may occupy > 10% of a slide's colored area** (kickers, active
   nodes, hero numeral). Status colors are *point accents*: dots (6–8 px), badges (≤ 1.2" wide),
   2 px conduit strokes.
2. On the title slide and slide transitions, the *ink* `#0F172A` may appear as a full-width
   4 pt bar — the single darkest element in the deck.
3. Video widgets use the identical palette; their internal "screen" surfaces (terminal panels)
   are `#F1F5F9` wells with `#0F172A` monospace text at 90% opacity — still light-themed, never
   a black terminal.
4. Never use pure black `#000000` or pure gray `#808080` anywhere in the deck.

---
## 3. Typographic Hierarchy & Scale

**Font stack:** `Inter` (primary, self-hosted weights 400/500/600/700/800) → `SF Pro Display`
(fallback on Apple systems, weights 500/600/700) → `Outfit` (display alternative for the hero
wordmark "Patchwork" and 44 pt metric numerals — its open apertures photograph well on keynotes)
→ `system-ui` last resort. Monospace (widgets only): `JetBrains Mono` 400/600.

**Scaling law:** PPTX points convert at 96 dpi (1 pt = 4/3 px); Remotion widgets render at
**1.5×** of 96-dpi pixels (1920-class canvas), so a 32 pt slide title is 42.7 px in PPTX and
64 px in the widget — the table below is the single source of truth for parity.

| Role | PPTX pt | PPTX px @96 | Remotion px (×1.5) | Weight | Tracking | Line-height | Color | Notes |
|---|---|---|---|---|---|---|---|---|
| **Category Kicker** | 12 | 16 | 24 | 700 | +0.14 em, UPPERCASE | 1.0 | `accent-brand` (or `text-muted` on non-brand slides) | Always numbered: "03 · R&D / SYSTEMATIC LITERATURE REVIEW" |
| **Main Slide Title** | 32 | 42.7 | 64 | 700 | −0.015 em | 1.15 | `text-primary` | One line, ≤ 60 chars; sits at `y 0.92"` |
| **Hero Title (Slide 1 wordmark)** | 44 | 58.7 | 88 | 800 (Outfit) | −0.02 em | 1.0 | `text-primary` | "Patchwork" only; letter-spacing kept tight |
| **Subtitle** | 16 | 21.3 | 32 | 400 | 0 | 1.4 | `text-secondary` | One line under a title or as slide tagline |
| **Metric Value** | 44 | 58.7 | 88 | 800 (Outfit, `tnum`) | −0.02 em | 1.0 | `accent-brand` (ink for neutral metrics) | Dominant element of every callout tile |
| **Delta / Stat Badge** | 11 | 14.7 | 22 | 700 | +0.06 em, `tnum` | 1.0 | `text-inverse` on status color | Pills: "+32.8%", "p < 0.001", "12 ms" |
| **Section / Card Header** | 13 | 17.3 | 26 | 700 | +0.10 em, UPPERCASE | 1.2 | `text-secondary` | Card kickers: "RETRIEVAL M1–M2", "FAILURE MODE 01" |
| **Body Copy** | 13 | 17.3 | 26 | 400 | 0 | 1.5 | `text-secondary` | Max 52 chars/line, max 4 lines per block |
| **Body Emphasis** | 13 | 17.3 | 26 | 600 | 0 | 1.5 | `text-primary` | Inline strong; the *only* inline emphasis allowed |
| **Table Header** | 11 | 14.7 | 22 | 700 | +0.08 em, UPPERCASE | 1.3 | `text-muted` | Left-aligned, sits on hairline rule |
| **Table Cell** | 11.5 | 15.3 | 23 | 400 (600 for key column) | 0, `tnum` for numerals | 1.35 | `text-secondary` | Row height ≥ 0.42" |
| **Pill Tag Text** | 11 | 14.7 | 22 | 600 | +0.04 em | 1.0 | color @ 90% of its 600-level (e.g., indigo) | Full-radius chip, min height 0.28" |
| **Footnote / Citation** | 9 | 12 | 18 | 400 | 0 | 1.4 | `text-muted` | E.g., "SWE-bench Pro, 2026 · 731 issues · 11 repos" |
| **Slide Number (footer)** | 9 | 12 | 18 | 600 | +0.08 em, `tnum` | 1.0 | `text-muted` | "0N / 10", right margin |

**Type rules**
- Never below 9 pt anywhere, on any surface, including widget chrome.
- Numerals always use tabular figures (`font-feature-settings: "tnum"`) so metrics align.
- One line of tracking per direction: UPPERCASE gets positive tracking, large text gets
  negative. Never both.
- The kicker + title pair is the deck's *signature*: kicker 12 pt indigo, 10 pt gap, title 32 pt
  ink. It must be pixel-identical on all 10 slides (it is the only element that never moves).
- In video widgets, every text size from this table is ×1.5 and the same stack is used; widgets
  must never introduce new sizes or weights not in this table.

---
## 4. Visual Conduit Components & Iconography

### 4.0 Iconography Standard

- **Grid & stroke:** 24 px icon grid at 96 dpi (36 px in widgets); stroke 1.5 pt (2.25 px
  widgets), round caps + round joins, no fills unless an icon is a *status* mark.
- **Semantic set (fixed mapping — the panel must learn these four glyphs in Slide 2 and reuse
  recognition forever after):**
  - `icon-graph` — node-link graph → **Retrieval / R** (M1–M2)
  - `icon-scalpel` — scalpel over curly braces `{ }` → **Editing / E** (M3)
  - `icon-wrench` — wrench beside a test-tube → **Repair / V** (M4)
  - `icon-fanout` — one node fanning to 8 terminal dots → **Factorial Harness / M5**
- **Status marks:** emerald check-circle (PASS) · ruby x-circle (FAIL) · amber
  triangle-exclamation (DEGRADED) · cyan pulse-dot (IN FLIGHT). 8 pt on slides, 12 pt in widgets.

### 4.1 Factorial State Cube ($2^3 = 8$)

The deck's signature diagram — it appears in static form on Slide 5's left column (small,
topographic) and as the **3D interactive centerpiece** of the Slide 5 video widget.

**Geometry.** A cube with axes **R** (retrieval, x), **E** (editing, y), **V** (verification /
repair, z). Each axis is a 2-segment conduit: a **0-segment** (inactive, `#E2E8F0` hairline,
labeled `0`) and a **1-segment** (active, `#6366F1` electric, labeled `1`). The 8 vertices are
the 8 experimental arms; each vertex is a 12 px (18 px widget) node:

| Arm (R,E,V) | Vertex label | Visual state in widget |
|---|---|---|
| (0,0,0) | A₀ — baseline | ink dot, no glow |
| (1,0,0) | A₁ | indigo node + R-axis lit |
| (0,1,0) | A₂ | indigo node + E-axis lit |
| (0,0,1) | A₃ | indigo node + V-axis lit |
| (1,1,0) | A₄ | indigo node, R∩E edge glows |
| (1,0,1) | A₅ | indigo node, R∩V edge glows |
| (0,1,1) | A₆ | indigo node, E∩V edge glows |
| (1,1,1) | A₇ — full stack | **all three axes + 3 interaction edges glow indigo** |

**Interaction highlighting (the non-linear story).** The *main effects* are the cube's 12 edges;
the *interaction effects* are the 3 face diagonals (RE, RV, EV) and the body diagonal (REV),
drawn as **0.75 pt dashed curves in cyan** that *light up sequentially* as the speaker names
each effect. A_7 is the only vertex the full-cube glow reaches — the visual punchline that the
combination is not the sum of its parts. In the widget the camera is a gentle 20° isometric
orbit (4 s ease in / 4 s hold / 4 s ease out), with a 120° parallax limit.

**ANOVA overlay (bottom of widget).** `Y = μ + R + E + V + RE + RV + EV + REV` set in
JetBrains Mono 16 px (96-dpi 11 pt equivalent), with each term tinted: main effects indigo,
two-way interactions cyan, three-way interaction emerald when the panel should notice it.

**Static (slide) rendering rules:** isometric projection at 30°, drawn inside a 3.0" × 2.4"
box on the left column; only A₀, A₇, and the three interaction diagonals are labeled —
everything else is geometry, keeping the static version calm while the widget carries the drama.

### 4.2 Modular Flow Pipeline (M1 → M5)

The architecture conduit used on Slide 6 (static, left column) and the Slide 6 widget (animated).

**Static form.** Five node pills in a single row, each 1.96" × 0.62" (gap 0.16"), connected by
2 px conduits with arrow terminals:

```
 ┌─M1–M2──┐   ┌─M3──┐   ┌─M4──┐   ┌─M5──────────┐
 │ MAP     │──▶│SCALPEL│──▶│WRENCH│──▶│ FACTORIAL ×8 │
 │ R+E     │   │ AST   │   │ TESTS │   │ R E V toggles│
 └─────────┘   └───────┘   └──────┘   └──────────────┘
```

- M1–M2 share one wider pill (they are one subsystem): `tint-indigo` fill, `border-card`
  1 px border, `icon-graph`. M3: `tint-emerald`-neutral white card, `icon-scalpel`.
  M4: white card, `icon-wrench`. M5: the **only indigo-filled node** (`#4F46E5` fill,
  white text, `glow-indigo`) — it is the brain of the system and must read as the most
  important element on the slide.
- **Bypass conduits:** each togglable node (M1–M2, M3, M4) has a *dashed detour arc* that
  routes *over* the node (radius = ½ node height, stroke `#CBD5E1` 1 px dashed 4-3) — the
  "off" state of that arm. The arc's terminal dots are 6 px hollow circles.
- Below M5: a **fan-out** of 8 small 6 px dots (the 8 arms) in a 4×2 grid, each dot colored by
  its active axes (indigo mix) — connects the pipeline visually to the factorial cube.

**Animated form (widget, 20 s loop):**
1. 0–3 s: M1–M2 builds — tree-sitter tokens stream as cyan pulse dots into the node.
2. 3–5 s: PageRank subgraph condenses (graph icon fills with indigo).
3. 5–8 s: M3 edits — a code line "surgically" replaced, emerald check pulses, 0.3 s.
4. 8–11 s: M4 — pytest FAIL (ruby) → traceback conduit → re-inject (emerald PASS).
5. 11–18 s: M5 cycles the 8 arms — the three bypass arcs toggle on/off in lockstep, and the
   8-dot fan-out lights the matching arm on each step (1.2 s per arm).
6. 18–20 s: all arms settle, M5 glow, 1.2 s ease-out. Easing: `cubic-bezier(0.22,1,0.36,1)`.

### 4.3 Metric Hero Tiles

The unit of quantitative proof. One per claim; never stack two claims in one tile.

```
┌────────────────────────────┐
│  ▣ 12 ms        [ < 15 ms ]│  ← 12 pt section header + delta badge (top row)
│  15 nodes                      │  ← 44 pt Outfit ExtraBold numeral
│  PAGE RANK SUBGRAPH, PRUNED    │  ← 11 pt uppercase label
└────────────────────────────┘
```

- Tile: 2.7" × 1.5" (left-column tiles) or 5.7" × 1.5" (full-width); `bg-elevated`, 12 pt
  radius, `shadow-card`.
- **Numeral** 44 pt 800 `accent-brand` (`text-primary` when the metric is neutral/gray-area);
  the unit (ms, %, K) is 16 pt 600 in `text-secondary` directly after the numeral.
- **Delta badge** top-right: full-radius pill, 11 pt 700, filled with the status color at 12%
  alpha (`tint-*`), 1 px border at 40% alpha of the status color, text at 90% of the 600-level.
  Examples: `+32.8%` (emerald), `p < 0.001` (indigo — *significance is brand-colored, not
  green*), `−61% tokens` (emerald), `T+0d` (muted).
- **Live variant** (widget only): 1 px `#6366F1` border + `glow-indigo`, numeral counts up
  with a 600 ms expo-out tween; the delta badge fades in 200 ms after the numeral lands.
- A tile with a *negative* result (a risk, a fail) uses the ruby variant and is the only tile
  allowed on a slide to carry a "danger" visual — at most one per slide.

### 4.4 Comparison Tables

High-contrast, spacious, **horizontal rules only** — no vertical cage lines, ever.

- Column separators: *none* (24 pt gutter minimum between columns).
- Row separators: 1 px `#E2E8F0` hairlines; the header row sits on a **2 px** hairline
  `#CBD5E1`; zebra striping uses `tint-zebra` on odd body rows.
- Header row: 11 pt 700 uppercase `text-muted`, left-aligned, padding 12 px top / 10 px bottom.
- Body rows: ≥ 0.42" tall; cells 11.5 pt `text-secondary`; the *first column* (row name) is
  600 weight `text-primary`.
- **Verdict cells:** never text like "Yes/No" — use status marks: emerald check, ruby
  dash, or a muted em-dash `—` for "not applicable". The single most important column (the
  "controlled 2³ factorial?" column on Slide 3) gets its verdicts as **pills**: a muted
  `NOT TESTED` pill in the last row replaced by one **indigo pill with glow** reading
  `PATCHWORK — FIRST`.
- Table width on committee slides: full content width (11.73"); row count ≤ 7 to preserve
  spaciousness.
- Inside video widgets, tables render at 1.5× with 12 px hairlines (visually 1 px at 96-dpi
  scale) and the same zebra logic.

### 4.5 Conduit Stroke Reference (all components)

| Conduit | Slide (96-dpi) | Widget (1.5×) | Color | State |
|---|---|---|---|---|
| Inactive connector | 2 px | 3 px | `#E2E8F0` | static |
| Active connector | 2 px | 3 px | `#6366F1` | + 12 px dash travel |
| Bypass (arm off) | 1 px dashed 4-3 | 1.5 px dashed 6-4 | `#CBD5E1` | static |
| In-flight data | 1 px | 1.5 px | `#0EA5E9` | 12 px/60 ms dash, `glow-cyan` |
| Status glow (pass/fail) | 2 px stroke + `0 0 12px` | 3 px + `0 0 18px` | emerald / ruby | pulse dot 2.4 s |

---
## 5. Slide-by-Slide Layout Blueprints

Conventions: coordinates in inches, origin top-left; canvas 13.333" × 7.5". Every slide
carries the same **kicker (y 0.62")**, **title (y 0.92")**, **header rule (y 1.66")**, and
**footer** (left brand 9 pt, right "0N / 10"). Video widgets sit in the standard slot
**`x 6.8"–12.5"` (w 5.7") × `y 1.95"–6.65"` (h 4.7")`** — 14 px rounded frame, 1 px
`#E2E8F0` border, `shadow-elevated`, with a 48 px widget chrome bar inside (see §5.11).

### Slide 1 — Title & One-Line Problem *(no standard header; hero composition)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker | center 6.67" | 2.05" | auto | 0.2" | "FYP PROPOSAL DEFENSE · FAST-NUCES" 12 pt 700 `text-muted`, +0.14em |
| Wordmark "Patchwork" | center 6.67" | 2.5" | auto | 1.0" | 44 pt Outfit 800 `text-primary` |
| Subtitle | 1.67"–11.67" | 3.55" | 10" | 0.7" | "Do AI coding assistants' upgrades actually work together? A controlled 2³ factorial study of retrieval, editing & repair" 16 pt `text-secondary`, centered, 2 lines max |
| R–E–V conduit | 5.07"–8.27" | 4.35" | 3.2" | 0.1667" | 2 px active conduit with 3 node terminals (R · E · V, 12 px indigo circles, 9 pt white letters) |
| Team chip row | center 6.67" | 4.75" | ~9.2" | 0.36" | 4 pills: `ALI — System & Problem` · `AAMIR — Methodology & Architecture` · `IBRAHIM — Empirical & Evaluation` · `SUPERVISED BY S. QAMAR` (last pill inverted: `#0F172A` fill, white text) |
| One-line problem callout | 2.87" | 5.45" | 7.6" | 1.05" | `bg-inset` well, 12 px radius, 14 px left accent bar `#4F46E5`; text 13 pt 600 `text-primary` centered: "Current LLM coding agents fail on real repositories because they rely on naive text search and unstructured edits — while structural upgrades have only ever been tested in isolation." |
| SDG-9 / Green-AI micro-badges | 10.9" | 5.7" | 1.6" | 0.5" | two 11 pt pills: `SDG 9` (emerald), `<350W · $0 INFERENCE` (cyan-tint) |
| Footer | 0.8" / 12.533" | 7.05" | — | 0.3" | standard footer, slide "01 / 10" |

### Slide 2 — Problem & Users *(video slide)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker | 0.8" | 0.62" | — | 0.2" | "01 · THE PROBLEM EVERYONE HAS SEEN" |
| Title | 0.8" | 0.92" | — | 0.5" | "Why Coding Agents Get Lost on Real Repos" |
| Left col: failure node 1 (Retrieval) | 0.8" | 2.0" | 5.7" | 1.15" | Elevated card: `icon-graph` node on a 2 px vertical conduit; "Retrieval — grep recall explosion"; body "One helper lookup → 140 matches across 40 files; 99% noise floods the context"; delta pill `99% NOISE` (ruby-tint) |
| Failure node 2 (Editing) | 0.8" | 3.4" | 5.7" | 1.15" | `icon-scalpel`; "Fuzzy patch corruption"; "A single indentation shift rejects the patch — or fails silently"; pill `SILENT ERRORS` (ruby-tint) |
| Failure node 3 (Repair) | 0.8" | 4.8" | 5.7" | 1.15" | `icon-wrench`; "Blind retry loops"; "Failed test → re-dump the whole problem → guess again, burning tokens"; pill `TOKEN BURN` (amber-tint) |
| Bottom strip | 0.8" | 6.25" | 5.7" | 0.4" | "Naive agents resolve < 20% of SWE-bench issues" — 13 pt 600 `text-primary`, `tnum` |
| **Video widget** | **6.8"** | **1.95"** | **5.7"** | **4.7"** | **"GREP EXPLOSION vs CONTEXT SATURATION"** — see §5.11 |

### Slide 3 — Existing Solutions & Real Gap *(full width)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "02 · LANDSCAPE & THE GAP" / "Three Upgrades — Each Proven Alone, Never Together" |
| Landscape table | 0.8" | 2.0" | 11.73" | 3.5" | 7 rows × 5 cols (§4.4). Cols: APPROACH · RETRIEVAL · EDITING · REPAIR · CONTROLLED 2³ FACTORIAL. Rows: keyword/grep search · embedding search · RAG pipelines · AST/graph retrieval · agent frameworks · SWE-bench-era agents. Verdict pills: emerald check where proven, muted dash otherwise; **final column all dashes except last row** |
| Gap row (highlighted) | 0.8" | 5.0" | 11.73" | 0.55" | `tint-indigo` zebra row, 1 px `#4F46E5` top+bottom borders: "Patchwork (this work)" + 4 emerald checks + **indigo glowing pill `FIRST CONTROLLED 2³ FACTORIAL`** |
| Silo trio | 0.8"–12.533" | 5.75" | — | 0.85" | 3 isolated pill-clusters (R · E · V, each 3.2" wide) on a **broken conduit**: solid strokes inside each pill, **dashed gaps with 0.5" holes between pills**, tiny ruby "×" at each hole; caption below center: "tested in isolation — the interaction has never been measured" 13 pt `text-secondary` |
| Footer | — | 7.05" | — | — | "03 / 10" |

### Slide 4 — R&D / Systematic Literature Review *(full width)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "03 · R&D / SYSTEMATIC LITERATURE REVIEW" / "Four Pillars of Recent Work — One Missing Interaction" |
| Pillar card 1 (TSE) | 0.8" | 2.1" | 2.71" | 2.9" | Venue pill `TSE '24` (indigo-tint); title 13 pt 700 "Structural retrieval at repo scale"; 2-line finding 11.5 pt; tag pill `TESTED ALONE` (muted) |
| Pillar card 2 (TOSEM) | 3.81" | 2.1" | 2.71" | 2.9" | `TOSEM '25`; "AST-aware code editing"; same pattern |
| Pillar card 3 (ICSE) | 6.82" | 2.1" | 2.71" | 2.9" | `ICSE '25`; "Execution-feedback repair loops"; same pattern |
| Pillar card 4 (ICLR) | 9.83" | 2.1" | 2.71" | 2.9" | `ICLR '26`; "Budget-constrained agent tooling"; same pattern |
| Timeline conduit | 0.8"–12.533" | 5.35" | 11.73" | 0.1667" | 2 px active conduit; node dots (14 px, indigo) at x 2.15" / 5.17" / 8.18" / 11.19" (card centers) with year labels 11 pt `tnum` beneath |
| Gap callout well | 2.67" | 5.85" | 8.0" | 0.85" | `bg-inset` well, 12 px radius, 2 px left bar `#DC2626`: "No 2024–2026 venue study evaluates R × E × V together — that unmeasured interaction is the research gap." 13 pt 600 `text-primary` |
| Footer | — | 7.05" | — | — | "04 / 10" |

---
### Slide 5 — Complex Computing Challenge *(video slide — 3D Factorial Cube)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "04 · COMPLEX COMPUTING PROBLEM" / "Why This Is a Complex Computing Challenge" |
| Left card 1 (non-linear interactions) | 0.8" | 2.0" | 5.7" | 1.45" | Elevated card; `icon-fanout` node; header "NON-LINEAR INTERACTIONS"; formula chip (monospace 13 pt, `tint-indigo` well): `Y = R+E+V + RE+RV+EV + REV`; body 11.5 pt "Do the upgrades help each other — or crowd each other's context?" |
| Left card 2 (graph scale) | 0.8" | 3.6" | 5.7" | 1.45" | `icon-graph`; "GRAPH SCALE & LATENCY"; metric row: `10⁵–10⁶ LOC · O(N) build · <15 ms query` (13 pt 700, `tnum`); sub "memory-mapped sparse cache, tree-sitter" 11.5 pt muted |
| Left card 3 (budget & determinism) | 0.8" | 5.2" | 5.7" | 1.45" | `icon-fanout`; "TOKEN BUDGET & DETERMINISM"; `245K ctx · τ = 0.2 · 8 arms equalized · $0 cloud` (13 pt 700 `tnum`); sub "Qwen-27B, KVarN-quantized, local" 11.5 pt muted |
| **Video widget — 3D FACTORIAL CUBE** | **6.8"** | **1.95"** | **5.7"** | **4.7"** | **`2³ = 8` interactive cube** — see §4.1 + §5.11 |

### Slide 6 — Proposed Solution & Contribution *(video slide — M1–M5 flow)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "05 · PROPOSED ARCHITECTURE" / "Patchwork: Five Modular Subsystems, One Budget" |
| M1–M2 node pill | 0.8" | 2.0" | 5.7" | 0.85" | `tint-indigo` fill, `icon-graph`; "M1–M2 · MAP-MAKER" 12 pt 700; sub "tree-sitter AST → property graph → PageRank top-k" 11 pt; **bypass arc** (dashed detour) to its right |
| Vertical conduit | 3.55" | 2.85" | 0.033" | 0.2" | 2 px active, arrow terminal |
| M3 node pill | 0.8" | 3.05" | 5.7" | 0.85" | white card, `border-card` border, `icon-scalpel`; "M3 · SCALPEL"; sub "LibCST node surgery + immediate compile gate"; bypass arc |
| Vertical conduit | 3.55" | 3.9" | 0.033" | 0.2" | 2 px active |
| M4 node pill | 0.8" | 4.1" | 5.7" | 0.85" | white card, `icon-wrench`; "M4 · MECHANIC"; sub "pytest tracebacks → graph-node localization"; bypass arc |
| Vertical conduit | 3.55" | 4.95" | 0.033" | 0.2" | 2 px active |
| M5 node pill | 0.8" | 5.15" | 5.7" | 0.85" | **`#4F46E5` fill, white text, `glow-indigo`**; "M5 · FACTORIAL HARNESS" 12 pt 700; sub "MCP server + 8-arm R/E/V toggling" 11 pt (white 80%) |
| Contribution chips | 0.8" | 6.25" | 5.7" | 0.5" | Two pills side-by-side (2.78" each, 0.14" gap): **C1** "First matched R+E+V reimplementation" (indigo-tint) · **C2** "First 2³ interaction dataset, SWE-bench Pro" (emerald-tint) |
| **Video widget — M1–M5 ANIMATED FLOW** | **6.8"** | **1.95"** | **5.7"** | **4.7"** | **Animated pipeline + toggling bypass conduits** — see §4.2 animation timeline + §5.11 |

### Slide 7 — POC-Lite / Feasibility Evidence *(video slide — live demos)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "06 · POC-LITE / FEASIBILITY" / "Feasibility Is Measured — POC Reproduced on Committed Artifacts" |
| Evidence row 1 | 0.8" | 2.0" | 5.7" | 1.05" | emerald pulse dot on 2 px vertical conduit; `icon-graph`; "TREE-SITTER AST EXTRACTION" 12 pt 700; metric tile inline: **`787/864`** 24 pt 800 indigo + label "nodes / call edges, ~0.1 s build (psf/requests 2.34.2)"; delta pill `POC VERIFIED` (emerald) |
| Evidence row 2 | 0.8" | 3.2" | 5.7" | 1.05" | `icon-graph`; "PAGERANK TRUE-FIX RANKS"; **`1·4·8`** 24 pt 800 + "of 787 across 3 real issues, ~5 ms/query"; pill `POC VERIFIED` |
| Evidence row 3 | 0.8" | 4.4" | 5.7" | 1.05" | `icon-scalpel`; "AST COMPILE GATE (STDLIB AST)"; **`10/10`** 24 pt 800 ruby + "malformed mutations rejected, n=10"; pill `GATE ARMED` (amber) |
| Evidence row 4 | 0.8" | 5.6" | 5.7" | 1.05" | `icon-wrench`; "DOCKER SANDBOX BENCH"; **`QUEUED`** 24 pt 800 amber + "CLI present, daemon not exercised in POC window"; pill `SCHEDULED` (amber) |
| **Video widget — LIVE TRIAD** | **6.8"** | **1.95"** | **5.7"** | **4.7"** | **Tree-sitter parse → PageRank ranks → compile gate** — see §5.11 |

---
### Slide 8 — Evaluation Plan & Risks *(full width, no video)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "07 · EVALUATION & RISK" / "How We'll Prove It — and How We'll Stay Honest" |
| Design card (left) | 0.8" | 2.0" | 5.7" | 3.2" | Elevated card. Header "DESIGN · N = 320" 12 pt 700. Metric hero inside: **`320`** 44 pt 800 indigo + "rollouts: 40 SWE-bench Pro issues × 8 arms" 11.5 pt. Method row: 3 mini pills — `GLMM · LOGIT PASS@1` (indigo-tint) · `3-WAY ANOVA · TOKENS/LATENCY` (cyan-tint) · `τ = 0.2 · FROZEN SEEDS` (muted-tint) |
| Boundary strip (left) | 0.8" | 5.4" | 5.7" | 1.35" | Inset well, 2 px left bar emerald: "GenAI boundary: LLMs *propose* edits; AST verification & test execution are 100% deterministic code." 13 pt 600 `text-primary`; sub "reproducible at 0 cloud cost" 11.5 pt muted |
| Risk matrix (right) | 6.8" | 2.0" | 5.733" | 4.75" | 2×2 grid (2.77" × 2.28" tiles, 0.2" gap). Each tile: severity dot (amber/amber/ruby/amber), header 12 pt 700, mitigation 11.5 pt: ① "LLM stochasticity → frozen τ, seeds, 3-run median" ② "Test hangs → 60 s Docker watchdog" ③ "Context crowding across arms → per-arm token ledger, equalized budgets" ④ "Contamination → SWE-bench Pro copyleft set, zero pretraining overlap" |
| Footer | — | 7.05" | — | — | "08 / 10" |

### Slide 9 — Work Division & Iteration Plan *(full width, no video)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "08 · WORK PLAN" / "Three Leads, One Pipeline, Three Milestones" |
| RACI table (left) | 0.8" | 2.0" | 5.7" | 3.6" | Header row: LEAD · SCOPE · R·A·C·I (2 px underline). Rows 0.75" tall, zebra: **Ali** — "M1–M2 · Retrieval, graph, PageRank" — R dot (emerald) A · **Aamir** — "M3 · AST editing, LibCST, compile gate" — R A · **Kiani** — "M4–M5 · Repair, Docker, factorial harness" — R A. RACI cells: emerald dot = R/A; muted dot = C; hollow dot = I; legend row 9 pt muted beneath |
| Note well (left) | 0.8" | 5.85" | 5.7" | 0.85" | Inset well: "Overlap by design: each lead codes their module end-to-end; pair reviews at every gate." 12 pt `text-secondary` |
| Gantt conduit (right) | 6.8" | 2.3" | 5.733" | 4.1" | Horizontal time axis 2026.10 → 2027.05 (2 px line, month ticks 9 pt muted). 3 milestone nodes (14 px indigo, `glow-indigo`): **Mid-1 (Oct '26)** x 8.1" — "M1–M3 standalone + benchmark ingestion"; **Mid-2 (Dec '26)** x 9.9" — "M4 loop + M5 harness + 8-arm smoke"; **Final (May '27)** x 11.7" — "320 rollouts, GLMM/ANOVA, thesis". Under each node: 3 thin module bars (R indigo-tint, E emerald-tint, V cyan-tint) showing which modules land by that gate; bars grow left-to-right toward the node |
| Footer | — | 7.05" | — | — | "09 / 10" |

### Slide 10 — DEI, Ethics & Legal *(full width, no video — closing slide)*

| Element | x | y | w | h | Spec |
|---|---|---|---|---|---|
| Kicker / Title | 0.8" | 0.62" / 0.92" | — | — | "09 · ETHICS & COMPLIANCE" / "Open, Green, and Legally Clean" |
| Badge tile 1 — Open Science & SDG 9 | 0.8" | 2.0" | 5.7" | 2.15" | `icon-fanout`-style globe-node icon; header "OPEN SCIENCE · SDG 9" 13 pt 700; body 12 pt "Local-first toolchain, $0 inference cost — democratizes autonomous SE research for students and low-resource developers"; pill `SDG 9` (indigo-tint) |
| Badge tile 2 — Green AI | 6.8" | 2.0" | 5.7" | 2.15" | leaf-node icon; "GREEN AI"; "**`<350 W`** 24 pt 800 emerald + "quantized 27 B local backbone — orders of magnitude below datacenter inference"; pill `LOW CARBON` (emerald-tint) |
| Badge tile 3 — Legal / License | 0.8" | 4.45" | 5.7" | 2.15" | scale-icon; "LEGAL COMPLIANCE"; body "SWE-bench Pro repos are GPL/copyleft with verified provenance — no IP leakage in training or evaluation"; pill `COPYLEFT-CLEAN` (cyan-tint) |
| Badge tile 4 — Data & Inclusion | 6.8" | 4.45" | 5.7" | 2.15" | shield-node icon; "DATA & INCLUSION"; body "Public datasets only; no personal data; methods & artifacts released open-source on completion"; pill `PUBLIC DATA` (muted-tint) |
| Closing line | center 6.67" | 6.75" | — | 0.3" | "Thank you — questions welcome." 13 pt 600 `text-primary` (sits in the 0.15" gap between content and footer zone) |
| Footer | — | 7.05" | — | — | "10 / 10" |

### 5.11 Video Widget — Shared Frame Spec (Slides 2, 5, 6, 7)

All four widgets share one frame and one motion grammar, so the committee perceives a single
product, not four clips.

- **PPTX placement:** `x 6.8" y 1.95" w 5.7" h 4.7"`; 14 px rounded corners; 1 px `#E2E8F0`
  border; `shadow-elevated`; media plays muted, loops, autoplay on slide entry; poster frame =
  the widget's 18 s "settled" state.
- **Render:** composition `1152 × 950 px @ 30 fps` (exact 5.7:4.7 aspect; 1.5× the 96-dpi slide
  grid) · 20 s seamless loop · codec H.264 High@4.2, CRF ≤ 18, yuv420p.
- **Chrome bar (top 48 px):** left — 8 px pulse dot (cyan on live, indigo on replay) + widget
  name in JetBrains Mono 12 pt 700 `text-primary` uppercase ("LIVE · TREE-SITTER PARSE"); right
  — a "POC-LITE" or "SIMULATION" pill (9 pt, tinted) so the panel always knows evidence class.
- **Canvas:** `#FFFFFF` with a 1 px `#E2E8F0` inner keyline inset 12 px; content padding 40 px;
  all surfaces light-themed (terminal panels are `#F1F5F9` wells, never black).
- **The four widget programs:**
  1. **Slide 2 — Grep vs Context Saturation:** left half: monospace "grep" output spools 140
     matching lines (cyan in-flight dots), right half: a context-window bar fills to 99% with
     ruby noise while the "relevant" sliver (1%) glows indigo; final frame: bar collapses to the
     indigo sliver with an emerald "−99% noise" delta badge.
  2. **Slide 5 — 3D Factorial Cube:** per §4.1 — isometric orbit, 8 vertex nodes, sequential
     cyan lighting of RE/RV/EV interaction diagonals, ANOVA term overlay, A₇ full glow as the
     climax at ~16 s.
  3. **Slide 6 — M1–M5 Animated Flow:** per §4.2 timeline — modules light in sequence, the
     three bypass arcs toggle in lockstep through all 8 arm states (1.2 s per state), 8-dot
     fan-out mirrors the active arm, M5 crown glows at the loop's end.
  4. **Slide 7 — Live Triad:** three stacked 1.28"-equivalent panels: ① tree-sitter: a Python
     file's tokens resolve into an AST (nodes pop, 300 ms stagger) → "787 nodes / 864 edges" badge;
     ② PageRank: the ranked top-10 settles with the true-fix node glowing at rank 1 (emerald),
     "1·4·8 of 787" badge; ③ compile gate (stdlib ast): a bad edit is caught at the gate
     (ruby shake, 300 ms) then the corrected edit passes (emerald check). Each panel ~5.5 s,
     chained by a cyan in-flight connector.

---
## 6. Remotion Theme Tokens

100% parity rule: widgets never define their own colors. Everything below is the *same* token
set as §2, expressed in the three idioms the Remotion project uses. **Scale factor: widget px
= slide px (96-dpi) × 1.5.**

### 6.1 CSS Custom Properties (single source, import into widget CSS)

```css
:root {
  /* ——— Surfaces ——— */
  --pw-bg:          #FFFFFF;   /* 255 255 255 · hsl(0 0% 100%)      */
  --pw-bg-elevated: #F8FAFC;   /* 248 250 252 · hsl(210 40% 98%)    */
  --pw-bg-inset:    #F1F5F9;   /* 241 245 249 · hsl(210 40% 96%)    */

  /* ——— Type ——— */
  --pw-ink:        #0F172A;    /* 15 23 42    · hsl(222 47% 11%)   */
  --pw-ink-2:      #334155;    /* 51 65 85    · hsl(215 25% 27%)   */
  --pw-muted:      #64748B;    /* 100 116 139 · hsl(215 16% 47%)   */
  --pw-inverse:    #FFFFFF;

  /* ——— Brand & status ——— */
  --pw-indigo:     #4F46E5;    /* 79 70 229     · hsl(243 75% 59%) */
  --pw-electric:   #6366F1;    /* 99 102 241    · hsl(239 84% 67%) */
  --pw-emerald:    #059669;    /* 5 150 105     · hsl(161 94% 30%) */
  --pw-ruby:       #DC2626;    /* 220 38 38     · hsl(0 72% 51%)   */
  --pw-amber:      #D97706;    /* 217 119 6     · hsl(32 95% 44%)  */
  --pw-cyan:       #0EA5E9;    /* 14 165 233    · hsl(199 89% 48%) */

  /* ——— Lines ——— */
  --pw-border:     #E2E8F0;    /* 226 232 240   · hsl(214 32% 91%) */
  --pw-border-card:#CBD5E1;    /* 203 213 225   · hsl(213 27% 84%) */

  /* ——— Derived tints (10% color + white) ——— */
  --pw-tint-indigo:  #EEF2FF;
  --pw-tint-emerald: #ECFDF5;
  --pw-tint-ruby:    #FEF2F2;
  --pw-tint-amber:   #FFFBEB;
  --pw-tint-cyan:    #E0F2FE;
  --pw-zebra:        #F8FAFC;

  /* ——— Shadows & glow (widget px = ×1.5) ——— */
  --pw-shadow-card:     0 6px 30px -3px rgba(15,23,42,0.06), 0 3px 9px -1.5px rgba(15,23,42,0.03);
  --pw-shadow-elevated: 0 18px 48px -6px rgba(15,23,42,0.08), 0 6px 18px -3px rgba(15,23,42,0.04);
  --pw-glow-indigo:  0 0 21px rgba(99,102,241,0.40);
  --pw-glow-emerald: 0 0 18px rgba(5,150,105,0.40);
  --pw-glow-cyan:    0 0 18px rgba(14,165,233,0.45);

  /* ——— Radius & type scale (widget px) ——— */
  --pw-radius-card: 18px;   /* 12 pt slide */
  --pw-radius-well: 12px;   /* 12 px slide */
  --pw-radius-frame: 21px;  /* 14 px slide */
  --pw-fs-kicker: 24px; --pw-fs-title: 64px; --pw-fs-hero: 88px;
  --pw-fs-sub: 32px;   --pw-fs-metric: 88px; --pw-fs-cardhead: 26px;
  --pw-fs-body: 26px;  --pw-fs-cell: 23px;   --pw-fs-pill: 22px; --pw-fs-note: 18px;
}
```

### 6.2 Tailwind Config Extend (if widgets are built with Tailwind)

```ts
// remotion/tailwind.config.ts
export default {
  theme: {
    extend: {
      colors: {
        pw: {
          bg: '#FFFFFF', elevated: '#F8FAFC', inset: '#F1F5F9',
          ink: '#0F172A', 'ink-2': '#334155', muted: '#64748B', inverse: '#FFFFFF',
          indigo: '#4F46E5', electric: '#6366F1',
          emerald: '#059669', ruby: '#DC2626', amber: '#D97706', cyan: '#0EA5E9',
          border: '#E2E8F0', 'border-card': '#CBD5E1',
          'tint-indigo': '#EEF2FF', 'tint-emerald': '#ECFDF5', 'tint-ruby': '#FEF2F2',
          'tint-amber': '#FFFBEB', 'tint-cyan': '#E0F2FE',
        },
      },
      fontFamily: {
        pw: ['Inter', 'SF Pro Display', 'Outfit', 'system-ui', 'sans-serif'],
        'pw-mono': ['JetBrains Mono', 'monospace'],
      },
      borderRadius: {
        'pw-card': '18px', 'pw-well': '12px', 'pw-frame': '21px',
      },
      boxShadow: {
        'pw-card': '0 6px 30px -3px rgba(15,23,42,0.06), 0 3px 9px -1.5px rgba(15,23,42,0.03)',
        'pw-elevated': '0 18px 48px -6px rgba(15,23,42,0.08), 0 6px 18px -3px rgba(15,23,42,0.04)',
        'glow-indigo': '0 0 21px rgba(99,102,241,0.40)',
        'glow-emerald': '0 0 18px rgba(5,150,105,0.40)',
        'glow-cyan': '0 0 18px rgba(14,165,233,0.45)',
      },
      transitionTimingFunction: {
        'pw-out': 'cubic-bezier(0.22, 1, 0.36, 1)', // expo-out — the one easing
      },
    },
  },
};
```

### 6.3 TSX Token Module (drop-in replacement for `src/lightTheme.ts`)

```tsx
// remotion/src/pwTheme.ts  —  replaces LIGHT_THEME; import as `PW`
export const PW = {
  // Surfaces
  bg: '#FFFFFF',
  bgElevated: '#F8FAFC',
  bgInset: '#F1F5F9',

  // Type
  ink: '#0F172A',
  ink2: '#334155',
  muted: '#64748B',
  inverse: '#FFFFFF',

  // Brand & status
  indigo: '#4F46E5',
  electric: '#6366F1',
  emerald: '#059669',
  ruby: '#DC2626',
  amber: '#D97706',
  cyan: '#0EA5E9',

  // Lines
  border: '#E2E8F0',
  borderCard: '#CBD5E1',

  // Derived tints
  tintIndigo: '#EEF2FF',
  tintEmerald: '#ECFDF5',
  tintRuby: '#FEF2F2',
  tintAmber: '#FFFBEB',
  tintCyan: '#E0F2FE',

  // Shadows / glow (widget px, ×1.5 of 96-dpi)
  shadowCard: '0 6px 30px -3px rgba(15,23,42,0.06), 0 3px 9px -1.5px rgba(15,23,42,0.03)',
  shadowElevated: '0 18px 48px -6px rgba(15,23,42,0.08), 0 6px 18px -3px rgba(15,23,42,0.04)',
  glowIndigo: '0 0 21px rgba(99,102,241,0.40)',
  glowEmerald: '0 0 18px rgba(5,150,105,0.40)',
  glowCyan: '0 0 18px rgba(14,165,233,0.45)',

  // Geometry (widget px)
  radiusCard: 18,
  radiusWell: 12,
  radiusFrame: 21,
  strokeInactive: 3,    // 2 px slide
  strokeActive: 3,      // 2 px slide
  strokeBypass: 1.5,    // 1 px slide
  node: 18,             // 12 px slide
  font: { kicker: 24, title: 64, hero: 88, sub: 32, metric: 88, cardHead: 26, body: 26, cell: 23, pill: 22, note: 18 },
  easeOut: 'cubic-bezier(0.22, 1, 0.36, 1)',
  frame: { width: 1152, height: 950, fps: 30, loopSec: 20 },
} as const;

export type PwTheme = typeof PW;
```

**Migration delta vs. the current `lightTheme.ts` / `types.ts` (apply in one commit):**
- `canvasBg #F8FAFC → #FFFFFF` (canvas is now pure white; `#F8FAFC` becomes the *card* tone)
- `textMuted #475569 → #64748B` · new `ink2 #334155` for body (old body `#0F172A` reserved for titles)
- `blue #2563EB → brand indigo #4F46E5 / #6366F1` (drop blue as a brand hue)
- `rose #E11D48 → ruby #DC2626` (matches the committee-deck status set)
- **Add** `electric`, `cyan`, `borderCard`, all `tint-*`, `glow-*` — none exist yet
- `teal / purple / orange / gold` are retired from the widget palette (keep in the file only if
  the older 24-slide deck still renders; new committee widgets use the tokens above exclusively)

---
## Appendix A: WCAG Contrast Math

Relative luminance `L = 0.2126R + 0.7152G + 0.0722B` (channels linearized:
`c ≤ 0.03928 → c/12.92`, else `((c+0.055)/1.055)^2.4`); ratio `(L1+0.05)/(L2+0.05)`.

| Pair (foreground on background) | L (fg) | Ratio | WCAG class | Allowed use |
|---|---|---|---|---|
| `#0F172A` on `#FFFFFF` | 0.0088 | **17.9 : 1** | **AAA** (≥7) | All headings, metric numerals |
| `#334155` on `#FFFFFF` | 0.0514 | **10.4 : 1** | **AAA** | All body copy, table cells |
| `#0F172A` on `#F8FAFC` | 0.0088 | **17.1 : 1** | **AAA** | Text on cards/tiles |
| `#334155` on `#F8FAFC` | 0.0514 | **9.9 : 1** | **AAA** | Body on cards |
| `#64748B` on `#FFFFFF` | 0.1703 | **4.8 : 1** | AA (normal) | Footnotes/slide numbers only, ≥10 pt |
| `#64748B` on `#F8FAFC` | 0.1703 | **4.6 : 1** | AA (normal) | Same, on cards |
| `#FFFFFF` on `#0F172A` | 1.0000 | **17.9 : 1** | **AAA** | Inverse chips, title-slide badge |
| `#4F46E5` on `#FFFFFF` | 0.1170 | **6.3 : 1** | AA (normal) / **AAA (large ≥24 pt)** | Kickers, links, hero numerals at 44 pt |
| `#6366F1` on `#FFFFFF` | 0.1851 | **4.5 : 1** | AA (normal) | Node fills' *labels* at ≥12 pt bold; strokes/graphic 3:1 ✓ |
| `#059669` on `#FFFFFF` | 0.2285 | **3.8 : 1** | AA (large) | PASS badges ≥14 pt, dots, 2 px strokes |
| `#DC2626` on `#FFFFFF` | 0.1674 | **4.8 : 1** | AA (normal) | FAIL badges, risk dots |
| `#D97706` on `#FFFFFF` | 0.2795 | **3.2 : 1** | AA (large only) | Amber dots & ≥14 pt bold badges only |
| `#0EA5E9` on `#FFFFFF` | 0.3289 | **2.8 : 1** | graphic/UI ≥3:1 borderline | **motion strokes & pulse dots only — never text** |

Design consequence: the only colors that may *carry required information at small sizes* are
`#0F172A`, `#334155`, and `#64748B` (the last at AA for microcopy only). Every accent conveys
meaning either at large size (≥ 24 pt bold / ≥ 18 pt) or as non-text graphics — keeping the
deck at or above AAA for everything the committee must read.

## Appendix B: Unit & Scaling Conventions

| Domain | Base | Conversion used in this spec |
|---|---|---|
| PowerPoint canvas | `13.333" × 7.5"` @ 96 dpi | `1" = 96 px` · `1 pt = 1/72"` = 1.333 px |
| Remotion widget canvas | `1152 × 950` | `widget px = 96-dpi px × 1.5` (1152 = 768 px slot × 1.5; 950 = 633 px × 1.5, both matching the 5.7" × 4.7" slot aspect) |
| PPTX pt ↔ widget px | — | `pt × 2` (12 pt → 24 px · 32 pt → 64 px · 44 pt → 88 px) |
| PPTX shadow | 96-dpi px | widget shadow = ×1.5 (see §6.3) |
| Video render | `1152 × 950 @ 30 fps` | H.264 High@4.2 · CRF ≤ 18 · yuv420p · 20 s loop |

**QA gate before exporting the deck:** every slide must (1) pass the 55%-whitespace rule,
(2) show the identical kicker/title/rule/footer quartet, (3) contain zero rectangles whose
only content is a title + bullets, (4) use colors exclusively from §2, (5) show widget
widgets (slides 2/5/6/7) with identical frame, chrome bar, and 20 s loop timing.

*End of specification — `docs/slide_design_system.md` v2.1.*