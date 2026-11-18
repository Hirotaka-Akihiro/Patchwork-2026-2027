# Patchwork — Member Ownership Map

| | |
|---|---|
| **Version** | 0.2 |
| **Date** | 2026-11-18 |
| **Status** | DRAFT-for-Mid-1 (synchronized with current module state) |

> **Why this document exists.** The Mid-1 process-evidence item requires
> *"Tagged code, commit timeline, task log and **member ownership** visible.
> Commit count alone is not enough."* (FYP Handbook 2026, Table 1a, FYP-1
> Week 8). This map closes the "member ownership" half of that item; the
> sibling `panel-actions.md` (Form 10) closes the carried-feedback half.
> The handbook's Form 11 (Individual Contribution Adjustment) instructs that
> ownership be checked against *repo / demo / report / Q&A* evidence, not
> commit count — so the Owner column below maps each module and deliverable
> to a member **slot**, and the module→requirement mapping is derived from the
> verified rows of `docs/mid1/traceability.md`.
>
> **Ownership is UNKNOWN to this document — no names are invented.** The
> member **names and roll numbers are not recorded in the active working tree
> in a form this slice may rely on**, so every member slot is an explicit
> `TODO(owner)` placeholder. The three slots below are the three-person FYP
> group (the SRS and Traceability author lines list three roll-number slots:
> `23i-2523, 23i-2538, 23i-2536` — those roll numbers are recorded in this
> repo, but the *name ↔ slot ↔ module* assignment is left to be filled in by
> the members/supervisor, not asserted here).
>
> **The module→requirement mapping is real.** It is copied from the verified
> rows of `docs/mid1/traceability.md` (v0.2, 2026-10-11) and the SRS
> (FR-1..8 / NFR-1..6) — not invented. Only the *Owner* column is a
> placeholder.
>
> **Provisional slot allocation (recorded basis, needs confirmation).** The
> three slots are provisionally allocated to module areas using the *only*
> recorded per-person area mapping in the repo — the defense deck's Q&A
> handoff protocol (`defense/deck/red_team_defense_analysis.md`, §4), which
> splits the panel-response load across three members:
> (a) *Theory, SOTA, PageRank, Problem* · (b) *AST, LibCST, Architecture,
> Compile* · (c) *GLMM, ANOVA, Docker, Telemetry, DB*.
> **This is a provisional basis for which slot touches which module, not a
> verified ownership claim.** Members must confirm (or correct) each row
> before Mid-1 submission; commit count alone is explicitly not the basis.

## Member slots

| Slot | Member (name, roll no) | Provisional area (basis) |
|---|---|---|
| **Slot 1** | `<!-- TODO(owner): name, roll no -->` | Theory / SOTA / Personalized-PageRank / problem framing (deck §4 route a) |
| **Slot 2** | `<!-- TODO(owner): name, roll no -->` | AST / LibCST / architecture / compile gate (deck §4 route b) |
| **Slot 3** | `<!-- TODO(owner): name, roll no -->` | GLMM / ANOVA / Docker / telemetry / results DB (deck §4 route c) |

> One `TODO(owner)` placeholder per slot — **three placeholders total**. No
> member name or roll number is asserted in this document.

## Module → requirement → owner

Requirement IDs and their design elements are taken verbatim from
`docs/mid1/traceability.md` (verified rows) and `docs/mid1/srs.md`.
**Status** is copied from traceability (Complete / Met / TODO) so the map also
shows where each slot's owned work currently stands.

### Functional modules (M1–M5)

| Module | Requirements covered (source: traceability.md) | Design element | Status | Owner (slot) |
|---|---|---|---|---|
| **M1** — repo ingestion → typed property graph | **FR-1** (graph build); **NFR-1** (build <1 s), **NFR-2** (corpus-b 9,658 nodes), **NFR-3** (zero crashes, all skips reported) | `src/patchwork/m1_graph/` (`language.py`, `ingest.py`, `builder.py`, `graph.py`) | FR-1 Complete; NFR-1/2/3 Met (tag `m1-complete`, 2026-09-26) | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 1** — PageRank/problem) |
| **M2** — seeded-PPR / 4-channel RRF retrieval + context | **FR-2** (4-channel RRF), **FR-3** (context assembly + F6 span contract); **NFR-5** (E1 precision, bootstrap CIs) | `src/patchwork/m2_retrieval/` (`seeds.py`, `rank.py`, `context.py`, `eval.py`, `metrics.py`) | FR-2/3 Complete; NFR-5 Met (E1 file@1 0.70, func-MRR 0.532) | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 1** — PageRank) |
| **M3** — structure-backed `str_replace_editor`, LibCST transforms, compile gate & sandbox | **FR-4** (compile gate + LibCST scope guard + F6 attribution + sandbox) | `src/patchwork/m3_editing/` (`editor.py`, `transform.py`, `compile_gate.py`, `_io.py`, `sandbox/`) | FR-4 Implemented; unit, bridge, Docker sandbox, and mutation adequacy tests pass | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 2** — LibCST/compile) |
| **M4** — traceback-mapped bounded repair (≤3 loops, telemetry) | **FR-5** (traceback→node mapping, ≤3 repair loops, telemetry to results DB) | `src/patchwork/m4_repair/` (**not yet created**) | TODO — M4 phase | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 3** — telemetry/DB) |
| **M5** — factorial ablation harness (N=40, SQLite, GLMM/ANOVA) | **FR-6** (factorial harness, results DB, pre-registered GLMM/ANOVA); consumes **F4** | `benchmarks/{bridge,eval,mswea_bridge,m3_bridge,final1_eval}.py` (sequential 2x2 runner implemented; full `src/patchwork/m5_harness/` & SQLite planned) | Partial (sequential 2x2 harness ready; full N=40 study planned) | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 3** — GLMM/ANOVA/DB) |
| **Cross-cutting** — CLI + packaging + maintainability | **FR-7** (CLI), **FR-8** (packaging, CI); **NFR-4** (no secrets, offline default), **NFR-6** (ruff+pyright clean, CI green, disclosure current) | `src/patchwork/cli.py`, `pyproject.toml`, `.github/workflows/ci.yml` | FR-7/8, NFR-4/6 Implemented (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`) | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 2** — architecture; **confirm**) |

### Documentation deliverables (Mid-1 set)

Owner for the docs is **unassigned** in the record — there is no recorded
per-person mapping for the Mid-1 document set, so these rows carry a single
placeholder rather than a guessed slot. **Group** means all three slots are
jointly accountable until members confirm.

| Deliverable | Path | Status | Owner (slot) |
|---|---|---|---|
| SRS | `docs/mid1/srs.md` | v0.5 (DRAFT-for-Mid-1) | `<!-- TODO(owner): name, roll no -->` (Group) |
| SDS | `docs/mid1/sds.md` | Revised 2026-11-18 (DRAFT-for-Mid-1) | `<!-- TODO(owner): name, roll no -->` (Group) |
| Traceability matrix | `docs/mid1/traceability.md` | Revised 2026-11-18 (DRAFT-for-Mid-1) | `<!-- TODO(owner): name, roll no -->` (Group) |
| Deployment plan | `docs/mid1/deployment.md` | v0.3 (DRAFT-for-Mid-1) | `<!-- TODO(owner): name, roll no -->` (Group) |
| Form 13 — external tool / API / GenAI disclosure | `docs/mid1/form13-disclosure.md` | v0.5.0; **pending member signatures + supervisor countersign** (roadmap issue #3) | `<!-- TODO(owner): name, roll no -->` (Group; countersign session booked) |
| AI-usage log | `docs/mid1/ai-usage-log.md` | running log (maintained as-we-work); **pending signatures** | `<!-- TODO(owner): name, roll no -->` (Group) |
| Panel-action register (this set) | `docs/mid1/panel-actions.md` | v0.1 (this slice) | `<!-- TODO(owner): name, roll no -->` (Group) |

### Evaluation artifacts

| Artifact | Path | What it evidences | Status | Owner (slot) |
|---|---|---|---|---|
| E1 labeled set + M2 metrics | `benchmarks/E1.md`; `benchmarks/results/m2-e1.json` | FR-2 / NFR-5 (file@1 0.70, func-MRR 0.532, bootstrap n=1000) | Committed, gates pass | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 1** — PageRank) |
| M1 acceptance baseline | `benchmarks/results/m1-acceptance.json` | FR-1 / NFR-1 / NFR-2 / NFR-3 (corpus-a 1,282/3,900; corpus-b 9,658/41,720) | Committed (tag `m1-complete`) | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 1** — PageRank) |
| SWE-bench Pro M2 generalization pre-registration + run | `docs/eval/preregistration-swebench-pro.md`; `docs/eval/swebench-pro-results.md` (+ `swebench-pro-labels.jsonl`) | FR-2 / NFR-5 **held-out generalization** (79 qutebrowser instances) — *not* the M5 factorial (see traceability coverage note) | Committed run; pre-registered | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 3** — DB/telemetry) |
| M5 factorial (8-arm × N=40, GLMM/ANOVA) | *not yet produced* | FR-6 / F4 | Pending — M5 phase | `<!-- TODO(owner): name, roll no -->` (provisional **Slot 3** — GLMM/ANOVA) |

## What is real vs. placeholder (read before submitting)

- **Real (verified against the working tree, 2026-10-11):** every row's
  module name, requirement IDs (FR-1..8 / NFR-1..6), design-element path, and
  status. These are copied from `docs/mid1/traceability.md` and
  `docs/mid1/srs.md`.
- **Placeholder (must be filled by members/supervisor before Mid-1):** every
  Owner cell — `<!-- TODO(owner): name, roll no -->`. The three member slots
  exist; their identities are not asserted here.
- **Provisional (recorded basis, needs confirmation):** the slot→area
  allocation for the M1–M5 and eval rows is derived from the defense deck's
  Q&A handoff protocol. It is a starting hypothesis, not a verified
  ownership statement. The handbook explicitly warns that ownership claims may
  be challenged at defense ("ownership defense"); the members should be able
  to justify each assignment.

> **Do not submit this document until the placeholders are filled and the
> slot allocations are confirmed.** Filing a placeholder-filled ownership map
> at the Mid-1 gate would itself fail the "member ownership visible" item.
