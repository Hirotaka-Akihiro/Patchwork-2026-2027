# Patchwork — Pipeline, Step by Step

> **[SUPERSEDED 2026-09-26]** Historical narrative. Current design lives in [docs/mid1/sds.md](mid1/sds.md).

What actually happens, in order, when Patchwork is given a bug report and a
repo. Each step has a one-line note on why it's not what a normal coding
agent does.

## 0. Input
A repo + a bug report (issue text, failing test, or both) goes in.

## 1. M1 — Parse the repo into a graph
Tree-sitter parses every file into an AST, and every function/class/call/
import becomes a node/edge in one directed graph for the whole repo.
> **Different because:** a normal agent doesn't build any structure — it just
> keyword-greps the raw text of the repo every time it needs context.

## 2. M2 — Rank the graph, don't dump it
The bug report's keywords seed a **Personalized PageRank** over that graph.
Only the top ~15 ranked nodes (under ~3.5K tokens) get handed to the model.
> **Different because:** a normal agent stuffs the model's context with
> whatever grep returned — hundreds/thousands of lines, mostly noise, with
> no notion of which result is most likely to matter.

## 3. Policy reasons over the ranked context
The LLM (a local Qwen3-27B, quantized) reads only that small ranked
subgraph and proposes a fix.
> **Different because:** it's reasoning over a curated, ranked slice instead
> of a raw text dump — and it's a local $0-inference model, not a metered
> cloud API call per step.

## 4. M3 — Edit the code as a syntax tree, not as text
The fix is applied as a **LibCST** node-level edit (insert/replace/delete an
actual AST node), then run through a compile-check gate before it's ever
written to disk.
> **Different because:** a normal agent generates a raw text diff and
> applies it with string matching — which regularly fails on whitespace/
> indentation drift or produces code that doesn't even parse. Here, a
> malformed edit is caught and rejected *before* touching the file.

## 5. Verify — run it for real, in isolation
The patched repo runs its hidden test suite inside a locked-down Docker
container (memory-capped, network disabled, timeout-bounded).
> **Different because:** a normal agent either doesn't verify at all, or
> reruns tests in the same unbounded environment it's already editing in —
> no isolation, no guardrails.

## 6. M4 — If it fails, trace the failure back to the graph
On a failing test, the stack trace is parsed and the failing frames are
mapped back to the **same AST/graph nodes** from step 1 — then the policy
gets one more bounded attempt (max ~3 loops), targeted at that exact node.
> **Different because:** a normal agent just re-greps or re-reads the whole
> file blind and retries — it has no structural link between "this test
> failed here" and "this is the node that caused it."

## 7. M5 — Run the whole thing 8 ways, not 1 way
M1/M2 (retrieval), M3 (editing), and M4 (repair) can each be switched on or
off independently. That's **2³ = 8 configurations**. The full pipeline runs
all 8 across a SWE-bench Pro subset, logs every run's outcome to a results
database, and the results are analyzed with a statistical model (GLMM/
ANOVA) to see which modules actually help, which don't, and whether they
help *more* or *less* together than alone.
> **Different because:** every prior paper tested its one module (graph
> retrieval, or CST editing, or trace-based repair) against a naive
> baseline, in isolation. Nobody has measured what happens when you turn
> more than one of these on at the same time — Patchwork's whole point is
> to answer that.

---

**In one sentence:** instead of grep → raw text diff → blind retry,
Patchwork does ranked-graph retrieval → syntax-tree edit with a compile
gate → isolated test verification → traced repair — and then runs every
combination of those upgrades to measure which ones are actually worth
having.
