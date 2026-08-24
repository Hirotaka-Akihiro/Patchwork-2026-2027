I need you to design an FYP (Final Year Project) proposal-defense presentation called
**Patchwork**. I've attached three files — please actually read all three before starting:

1. `FYP_Rough_Proposal.pdf` — the full technical proposal. This is the ground truth for
   anything the content brief compresses or simplifies; don't contradict it.
2. `01-content-brief.md` — the actual slide-by-slide script, already rewritten for the
   right audience (see below). Use this as the source of truth for what each slide says.
   It also has a glossary and a list of likely panel questions to put in speaker notes.
3. `Patchwork-FYP-Defense.pptx` — my current draft. Use it **only** for section order and
   what content exists (15 sections, listed in the content brief). Do not carry over its
   visual style — see "what to fix" below.

## The situation

This is presented live by a 3-person team, for a first (proposal) defense: 7–10 minutes
of presentation, then 7–10 minutes of Q&A. The panel is deliberately cross-departmental —
Cybersecurity, Software Engineering, Computer Science, Data Science, and AI faculty, not
just people who work on LLM agents day-to-day. Most of them will not already know what
"structural retrieval" or "AST-verified editing" means, and the presentation needs to work
for that room, not just for a specialist reviewer.

Our supervisor gave us a sample deck from a prior team's defense as a structural
guideline (I'm not attaching it, but the section pattern it used — title, agenda,
intro, problem statement, comparison table, scope/module breakdown, architecture
diagram, timeline, tools, work division, thank-you — is reflected in the 15-section
order already in the current draft and the content brief). **The sample's structure is
worth following loosely. Its visual execution is not** — it has real, specific problems:
cramped multi-column grids stuffing an icon + title + two-line description into tiny
cells with almost no breathing room, inconsistent font sizes from slide to slide,
low-quality stretched images, and basically no thoughtful use of animation or visual
metaphor to help a non-specialist audience follow along. Please don't reproduce any of
that — that's specifically what needs fixing.

## What to build

**Theme:** light background throughout, not dark — I want a clean, professional,
academic-but-not-boring look. No dark title/closing bookend slides; keep one consistent
light theme across all 15 sections.

**Design language:** pick a real, specific color palette for this topic (not generic
default blue) — something that reads as "software / structural / systems" without being
cold. Generous margins and spacing — nothing cramped. Consistent type scale across every
slide (title size, body size, caption size should be predictable, not ad hoc per slide).
Real visual variety slide-to-slide: vary layout (two-column, icon rows, stat callouts,
timeline, comparison table, diagram) rather than repeating "title + bullet list" with a
different color.

**Imagery, not just text and icons:** the current draft leans entirely on flat icon
circles and shape diagrams. Push further — where it genuinely clarifies something for a
non-specialist, use real illustrative imagery or a proper diagram: the three physical
analogies from the content brief (a map, a scalpel vs. a sledgehammer, a spellchecker
reading an error) are meant to be *shown*, not just named in an icon+label card. The
architecture slide (section 8) is the one diagram that must stay precise and technically
correct — a labeled pipeline, Repo & Issue → Retrieval → Editing → Agent Policy → Repair
→ Sandbox, with the M5 ablation harness and results store — but even there, pair the
technical labels with the plain-English captions from the content brief rather than
technical labels alone.

**Animation, used to actually help a live audience, not for decoration:** this is a
live spoken presentation, so animation should reveal information in the order the
presenter says it — e.g. the three isolated-technique cards on slide 3 appearing one at
a time as each is introduced, the comparison table rows on slide 5 building row by row,
the architecture pipeline on slide 8 assembling left-to-right as the presenter walks
through it, the four-way stat grid on slide 11 counting up. Keep it subtle and quick
(this is an academic defense, not a product launch) — the goal is pacing the audience's
attention, not spectacle.

**Content:** use `01-content-brief.md` verbatim as the text for each slide — it's
already been calibrated for this audience (plain-language framing first, technical
precision preserved second, CCP criteria kept intact since the panel scores against
them explicitly). Keep the glossary terms available as speaker notes or a discreet
reference, not as a slide the presenter has to read aloud. Put the "anticipated
questions" section from the content brief into speaker notes on the relevant slides.

**Structure to preserve:** all 15 sections from the current draft, in the same order;
the 3-presenter split from the current speaker notes (Ali: problem framing + CCP +
comparison; Aamir: objectives + contribution + architecture; Kiani: modules +
evaluation + compute plan; all three: work division, timeline, outcomes, Q&A); the
7–10 min talk / 7–10 min Q&A pacing (don't let any one slide balloon into something
that needs 90 seconds alone).

**Output:** when the design is in good shape, export it to `.pptx` — name it
`Patchwork-FYP-Defense.pptx`. If the PPTX export drops any animation or has to
flatten something, tell me which slides so I know to check them before we present.

Start with a first pass across all 15 sections so I can see the whole thing at once,
then I'll go section by section with you to refine spacing, imagery choices, and
timing.
