# Patchwork — Content Brief for a Mixed-Major Panel

**Purpose of this document:** this is the actual script/content for the FYP proposal
defense deck, rewritten from the original research-paper phrasing (see
`FYP_Rough_Proposal.pdf` for the full technical version) into language a first-defense
panel can follow on first hearing — without losing anything the CCP rubric or a
DS/AI-background panelist would need to see. It is meant to be handed to Claude Design
verbatim as the source of truth for slide text.

## Who's in the room, and what that means

A NUCES FAST first (proposal) defense panel is deliberately cross-departmental — expect a
mix of **Cybersecurity (CYS), Software Engineering (SE), Computer Science (CS), Data
Science (DS), and Artificial Intelligence (AI)** faculty, not just people who already work
on LLM agents. The failure mode to design against is a panelist who checks out during a
dense technical slide and then asks "why does this matter?" in Q&A — that question should
already be answered by slide 3.

Ground rules this brief follows:
- **Every acronym is defined the first time it's used, in-line, not in a footnote.**
- **Lead with the relatable problem before the technical mechanism.** Everyone on that
  panel has used or heard of Copilot/Cursor/Claude Code getting confused on a large
  codebase — that's the hook, not "structural retrieval."
- **Use one consistent physical analogy per technique** so a non-specialist has something
  to hold onto: retrieval = giving the AI a map, editing = a surgeon's precise cut vs. a
  sledgehammer, repair = reading the error message like a spellchecker reads a red
  underline. Keep these analogies on-screen as a visual motif, not just spoken.
- **CS/DS/AI-specific rigor (ANOVA, factorial design, AST, PageRank) is not deleted** — a
  DS panelist will specifically look for it and dock marks if it's missing — but it is
  always *preceded* by the plain-language version, never presented alone.
- **CCP language is kept** (panels explicitly score against the six CCP criteria) but each
  criterion gets a one-line plain-English gloss directly under the formal phrase.

## Glossary (put in speaker notes or an optional appendix slide, not on main slides)

| Term | Plain meaning |
|---|---|
| LLM coding agent | An AI tool (like GitHub Copilot, Cursor, or Claude Code) that can read, write, and run code on its own, not just autocomplete a line |
| Retrieval (structural) | Instead of keyword search, build an actual map of how functions/files/classes connect, so the AI finds the *right* code, not just code that mentions the right words |
| AST (Abstract Syntax Tree) | A parsed, structural representation of code — the same idea as a sentence diagram in grammar, but for code, so a program can "understand" code as structure, not just text |
| Structural editing | The AI edits code the same way a real developer refactors it — as a surgical operation on that structure — instead of blindly rewriting whole chunks of text |
| Repair (traceback-driven) | When code fails, read the error message/stack trace and map it back to the exact broken code, instead of guessing |
| Ablation study | An experiment where you turn each feature on/off one at a time (and in combination) to see what each one actually contributes |
| 2×2×2 factorial design | Three independent on/off switches (retrieval, editing, repair) tested in every combination — 8 total configurations — a standard DS/statistics experimental design, not something invented for this project |
| SWE-bench Pro | A public, audited benchmark of 731 real bug-fix tasks pulled from 11 real GitHub repositories — the standard way this field measures whether a coding agent's fix actually works |
| ANOVA interaction effect | The statistical test for whether combining two things produces more/less/different benefit than adding their individual effects — i.e., "do these upgrades help each other or step on each other's toes?" |
| CLI / MCP | Two ways other developers could plug this into their own tools after the project ships — a command-line tool, and a plugin standard several AI coding tools already support |

---

## Slide-by-slide content

### 1 — Title
**Patchwork** — Do AI Coding Assistants' Upgrades Actually Work Together?
*A controlled experiment on retrieval, editing, and repair in LLM coding agents.*
Team + supervisor + SDG 9, unchanged from current draft.

### 2 — Agenda
Keep the 8-section structure, but retitle for plain language:
1. The problem everyone's seen
2. Why this is a real research question (not just engineering)
3. What's already out there
4. What we're actually testing
5. How the system works
6. How we'll measure it, and whether it's feasible on our hardware
7. Timeline & who does what
8. What this gets us

### 3 — The Problem Everyone's Seen
Open with the relatable hook, not the citation:
- "AI coding tools are everywhere now — but ask anyone who's used one on a large,
  real codebase: they still get lost."
- Three fixes exist for this, each already published and each shown to help *on its
  own*: give the AI a **map** of the codebase (retrieval), make it edit with a
  **surgeon's precision** instead of a sledgehammer (structural editing), and have it
  **read error messages properly** to fix its own mistakes (repair).
- The catch, visually: three isolated cards (map / scalpel / error-log icon), each
  circled "tested alone" — then a big open question mark: **nobody has tested giving
  an AI all three upgrades at once.** Does that combination actually add up, or do the
  upgrades get in each other's way?

### 4 — Why This Is a Real Research Question
Keep all six CCP criteria (panel scores against this explicitly), each with a plain-English
line directly underneath the formal one:
1. **Conflicting requirements** — More context to search/edit/repair with helps
   accuracy, but every extra step costs the AI's limited "attention budget" (context
   window, tool calls). You can't maximize both at once.
2. **No obvious solution** — Whether three upgrades add up, cancel out, or fight each
   other can't be worked out on paper — it has to be measured.
3. **Depth of knowledge required** — This spans three different fields at once: how
   code is structurally parsed (compilers), how AI agents are built (agent
   architecture), and how to design a fair experiment (statistics).
4. **Beyond routine engineering** — The published techniques weren't built to be
   combined or even to be re-implemented by others (one of them is explicitly licensed
   "look but don't modify") — building three matched, comparable versions under one
   roof is itself new work, not a routine integration job.
5. **Interdependence** — All three upgrades have to share the same limited budget at
   the same time, so they can't be built or tuned in isolation from each other.
6. **Ill-defined cause** — *If* something goes wrong when combined, *why* is not
   knowable in advance — that has to come from actually running the experiment and
   examining the failures.

### 5 — What's Already Out There (comparison table)
Keep the comparison table exactly as-is structurally (it's the clearest slide in the
current draft) — just add one plain sentence above it:
"Every existing system upgraded *one* of these three things and left the other two at
their weakest, default version. We're the first to test all three together — that gap
is stated directly in the papers we're building on, not something we noticed by
accident."

### 6 — What We're Actually Testing (Objectives)
Rewrite each objective as a plain sentence first, technical detail second:
1. **Rebuild all three upgrades ourselves**, faithfully, so they're directly
   comparable — not just wrapped around someone else's existing tool.
2. **Put all three into one AI agent** that shares one limited budget, the way a real
   deployed tool would have to.
3. **Run the full experiment**: every combination of the three upgrades (8 total),
   on 731 real, audited GitHub bug-fix tasks, measuring whether fixes actually work
   and how efficiently they get there.
4. **Find out *why*** any combination helps or hurts — using statistics (ANOVA) and by
   reading through the actual failures.
5. **Ship it as a usable tool** other developers could plug into their own AI coding
   setup afterward.

### 7 — Contribution Statement
Keep as the single "if the panel asks one question, this is the answer" slide, but
simplify the wording:
> "Every existing upgrade has only ever been tested alone. We're building matched,
> apples-to-apples versions of all three, combining them, and running the first
> controlled experiment on whether they help each other, cancel out, or fight for the
> same limited budget — then explaining *why*, not just reporting a number."

### 8 — How the System Works (architecture diagram)
Keep the pipeline diagram, but caption each box with its plain-English role directly
underneath the technical label (both together, technical never alone):
Repo & Issue → **M1–M2 Retrieval** *("the map-maker")* → **M3 Editing** *("the
scalpel")* → Agent Policy → **M4 Repair** *("reads the error log")* → Docker Sandbox
→ **M5 Ablation Harness** *("runs and scores every combination")* → Results.
Keep the "toggle" motif — it visually communicates the on/off-switch idea (criterion
5, interdependence) without needing it explained.

### 9 — Module Breakdown
Keep four-card layout, lead each card with the plain-English one-liner from the
architecture slide, technical detail as the smaller supporting line (reverse the current
draft's emphasis, which leads with technical detail).

### 10 — How We'll Measure It
Lead with the plain framing: "We're using the field's standard, independently-audited
test set — not one we built ourselves, to keep the results credible." Then the stats:
731 tasks, 11 real repositories, 8 configurations, plain-English metrics list:
- **Did the fix actually work?** (Resolved Rate)
- **Was the fix technically valid, not just accidentally passing?** (Patch-Validity Rate)
- **How efficiently did it get there?** (Tool-Turn & Token Efficiency)
- **Did combining upgrades help, hurt, or do nothing extra?** (ANOVA interaction effect)
- **What patterns show up in what still fails?** (Failure Taxonomy)

### 11 — Feasibility (Compute Plan)
Keep almost as-is — this slide is already concrete and numeric, which reads fine to
every department. Just open with why it's here: "A natural question is whether this is
actually feasible without a research cluster — here's the math." Keep the four stat
cards (backbone model, context budget, speed, total GPU-hours), keep the closing line
about the timing pilot.

### 12 — Work Division
Keep as-is — already clear and well-scoped, no jargon issue.

### 13 — Timeline (5 gates)
Keep as-is structurally; lightly simplify gate descriptions to drop jargon like "SRS/SDS
baselined" → "requirements & design docs finalized," "dependency disclosure filed" → can
stay (it's a real, specific FAST process term the panel will recognize).

### 14 — Expected Outcomes
Keep three outcome cards, simplify wording toward the plain-English versions used above.
Keep the "notional client" line — it's the direct answer to "who cares about this,"
which is exactly what a mixed panel needs stated explicitly, not implied.

### 15 — Thank You / Q&A
Unchanged.

---

## Anticipated cross-department questions (put in speaker notes, not on slides)

- **CYS panelist** might ask about security implications of AI-written patches — have
  an honest answer ready: this project measures *correctness*, not security
  specifically, but incorrect AI-written code is itself a common source of
  vulnerabilities, so more reliable agents are a security-adjacent benefit, not the
  primary contribution.
- **SE panelist** likely asks about real-world integration/maintainability of the CLI
  artifact — answer: MCP is already supported by several production coding tools, so
  the artifact plugs into existing developer workflows rather than being a standalone
  research script.
- **CYS/SE/general** may ask "why not just use an existing agent framework
  end-to-end" — answer: because isolating *each factor's own contribution* requires
  matched, explainable, independently-toggleable implementations; a black-box existing
  product can't be selectively turned on and off per module.
- **DS/AI panelist** will likely probe the statistical design (why 2×2×2, why ANOVA,
  sample size N) — this is the one place it's fine, even good, to go fully technical in
  the answer.
