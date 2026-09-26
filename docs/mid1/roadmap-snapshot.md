# Roadmap Snapshot

> **Labeled snapshot.** Copy of GitHub issue #3 as of 2026-09-26. Source of
> truth = issue #3; this file exists for the offline Mid-1 submission. The body
> below is the issue content verbatim.

---

# [Roadmap] Patchwork FYP 2026–27

Master tracker for the Patchwork FYP (FAST NUCES Islamabad, 2026–27). Patchwork = repo-level code retrieval + repair agent: tree-sitter property graph → seeded Personalized PageRank → LLM agent (LibCST edit + compile gate + Docker sandbox) → traceback-mapped repair → 2³ factorial ablation on SWE-bench Pro.

**Source-of-truth hierarchy** (when artifacts conflict, higher wins): ① FYP Handbook 2026 + FAST Idea-Selection Guide → ② defense presentation material (committed framing) → ③ 2026 literature → ④ proposal `.tex` (unsubmitted; bounded leeway for factual fixes).

## Milestones

### M1 — Repo ingestion → tree-sitter property graph
- [ ] Scope-aware CST→graph builder (see #M1-issue)
- Anchor: acceptance baseline in `benchmarks/results/` — 1,282 nodes / 3,900 edges on psf/requests 2.34.2, <1 s build, deterministic; E1 + corpus-b follow in M2

### M2 — Seeded-PPR retrieval & context assembly
- [ ] networkx personalized PageRank, ≤3.5K-token context (see #M2-issue)
- Anchor: E1 labeled set (`benchmarks/E1.md`, ground truth = upstream fix commits) — file@1 ≥ 2/3, func-MRR ≥ 0.5, bootstrap CIs

### M3 — Node-level edit + compile gate + sandbox
- [ ] LibCST targeted edits; mandatory compile gate; Docker sandbox (pytest, hidden tests)
- Anchor: integration tests in Docker running by Mid-2 (deck commitment)

### M4 — Traceback-mapped bounded repair
- [ ] traceback → CodeKG-node mapping; ≤3 repair loops
- Anchor: repair telemetry recorded to results DB with failure tags

### M5 — 2³ factorial ablation harness
- [ ] 8 arms × N=40 stratified SWE-bench-Pro issues = 320 rollouts; SQLite telemetry
- Anchor: Binomial GLMM (logit, repo random intercepts) for resolved(1/0); 3-way ANOVA for Patch-Validity / Tool-Turn / Token Consumption; failure taxonomy
- Config: Qwen3.8-27B, reasoning_effort=medium, 245K-context parity, 45-minute timeout (unify per F2)

## Evaluation-gate deliverables

### Mid-1 — FYP-1 Week 8 (~mid-Oct 2026), supervisor-only, 20 marks
- [ ] SRS baselined: testable, prioritized FRs/NFRs; ≥1 measurable NFR per quality attribute
- [ ] SDS baselined: components, data design, interfaces, security, deployment topology, failure handling; alternatives + rationale
- [ ] Live core-module demo (M1 working live; unit tests exist — deck commitment)
- [ ] Traceability matrix opened
- [ ] Dependency register + Form 13 disclosure + AI-usage log (maintained as-we-work; supervisor countersign session booked)
- [ ] Midterm report v1.0 (soft form): Vision, use cases, SSD, Test Plan, Iteration-1 design artefacts, DEI/ethics statements
- [ ] Repo evidence: milestone tags, commit timeline, task log, member ownership
- [ ] ≥1 documented failure/edge case (parse-failure file handling in M1)

### Final-1 — FYP-1 final week, panel, 50 marks
- [ ] M1–M3 integrated end-to-end; naive ReAct baseline measured
- [ ] ≥45% implementation; CLI target selected; **first deployment attempted** (Docker, held-out SWE-bench-Pro instance)
- [ ] F1–F7 reconciliation closed in proposal .tex

### Mid-2 — FYP-2 Week 8, panel (job-fair gate, 50 marks)
- [ ] M4–M5 complete; timing pilot done, N finalized; full 2³ factorial running
- [ ] System testing + NFR measurement; UAT-proxy plan declared (per guide §13.1)

### Final-2 — FYP-2 final week
- [ ] Full benchmark run, GLMM/ANOVA analysis, failure taxonomy
- [ ] Installable CLI/MCP package; complete report; poster; job fair

## Claims-reconciliation register (filed 2026-09-26)
- [ ] F1: benchmark-size framing — proposal's "731 instances / 11 repositories" is the *public split* (paper §3.3), not the whole benchmark: 1,865 problems / 41 repos total (11 public + 12 held-out + 18 proprietary; V2 = 642 + HARD-51). Re-frame in .tex + derived docs; fix "≈44% of full benchmark" math (320 = rollouts, 40 = issues/public-split ≈ 5.5%).
- [ ] F2: timeout parity 60s vs 300s vs 45-min → unify to 45-minute rollouts (unless SDS argues otherwise)
- [ ] F3: canonical metric name → "resolved/unresolved" (drop Pass@1 / Resolved-Rate synonyms)
- [ ] F4: GLMM intercept structure (repo-only vs issue+repo) → decided at M5 pre-registration; SDS records choice
- [ ] F5: panel dossier cites proposal "Table 2" that doesn't exist → add per-gate table to .tex or fix dossier
- [ ] F6: SLR "one shared parse-tree M1+M3" vs tree-sitter+LibCST → SDS: shared node-ID/span substrate + translation layer; correct SLR takeaway
- [ ] F7: SDG statement + notional client (Stream A) + member-ownership conventions → SRS/report v1.0

## Standing tasks
- [ ] Keep Form 13 + AI-usage log current (same commit as milestone work)
- [ ] Tag per milestone (`m1-complete`, …); member ownership visible in task log
- [ ] M1 corpus-b: **qutebrowser/qutebrowser** (452 .py files, GPL-3.0, niche → low contamination; runner-up openlibrary rejected: mixed-stack ~1.2k code files) — vendor pinned snapshot into `benchmarks/corpora/`
- [ ] Rotate legacy Groq key (pasted 2026-09-06); legacy `.env` remains gitignored
- [ ] Refresh `fyp_project_profile.md` post-restructure

*Module issues: #M1-issue · #M2-issue (M3/M4 issues filed when their phase opens).*
