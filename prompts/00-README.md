# /prompts — how to use this folder

Context: the first `Patchwork-FYP-Defense.pptx` in this repo was built by me (Claude Code)
by hand-coding slide coordinates with `pptxgenjs`. That approach is fine for structure
and content accuracy, but it's the wrong tool for what you actually need now: real visual
design judgment — spacing, imagery, a light theme, animation that helps a live audience
follow along. I can't see the rendered result while I build it; I only found layout bugs
after converting to images and staring at them. Claude Design is built for exactly this —
a real visual canvas, WYSIWYG editing, and (as of the June 2026 update) direct PDF/PPTX
export. That's the right tool for the redesign, with you doing the visual refinement pass
that a canvas is actually good for and a blind CLI script is not.

## What's in here

| File | What it is | Do you need to run it? |
|---|---|---|
| [`01-content-brief.md`](01-content-brief.md) | The actual audience-calibrated script — every slide rewritten in plain language for a mixed CYS/SE/CS/DS/AI panel, jargon glossary included. **Already done** — this is my output, not an instruction for another tool. | No — read it, edit it if something's off, then hand it to prompt 02. |
| [`02-claude-design-redesign.md`](02-claude-design-redesign.md) | The prompt to paste into **Claude Design** (claude.ai/design) to actually build the new deck. | **Yes — this is the one you need to run.** I don't have access to claude.ai/design from this session, and the interactive refinement loop (drag, nudge, inline comment) is the whole point of using that surface instead of me. |

## How to run 02

1. Go to **claude.ai/design** (or, inside a Claude Code session on this repo, run the
   `/design` command — it opens the same canvas without switching tabs).
2. Attach these three files from this repo to the conversation:
   - `FYP_Rough_Proposal.pdf` (full technical detail, in case Design needs to check anything the brief compressed)
   - `prompts/01-content-brief.md` (the actual script/content to put on each slide)
   - `Patchwork-FYP-Defense.pptx` (my current draft — reference for structure and section order only; the prompt tells Design explicitly not to keep its dark theme or visual style)
3. Paste the full contents of `02-claude-design-redesign.md` as your message.
4. Claude Design will generate a first pass across artboards. Refine it visually from
   there — this is the step that actually benefits from a human: nudge spacing, swap in
   better imagery, adjust what animates and when. Rope in Aamir and Kiani here too — three
   sets of eyes on live spacing/legibility beats one.
5. Export to `.pptx` when you're happy with it, and drop it back into this repo replacing
   `Patchwork-FYP-Defense.pptx` (or tell me and I'll pull it in, re-validate the file
   structurally, and re-check the content against the actual proposal for accuracy).

## Why I split it this way

The content-accuracy work (what's technically true, what's safe to simplify for a
non-specialist panel without becoming wrong, how to frame the CCP criteria so a CYS or SE
panelist without ML background still sees why this qualifies) is a judgment call I should
make myself, not hand off to a prompt someone runs blind later — so `01` is finished work,
not a task. The visual-design work is exactly the opposite: it needs a real canvas and a
human's eye on real rendered output, which is what `02` is for.

If you'd rather I take a first pass at this myself right now instead of you running it in
Claude Design, say so — I have a `design` skill in this session too (the same underlying
canvas, published as an Artifact you can view and iterate on). The tradeoff: doing it here
means I'm still designing mostly blind between iterations, same as the pptxgenjs draft;
doing it in claude.ai/design means you get the live WYSIWYG canvas from the first click.
