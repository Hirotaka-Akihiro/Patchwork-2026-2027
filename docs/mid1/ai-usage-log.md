# AI Usage Log (Revised & Form 13 Aligned)

## Report Clarity and Teacher-Note Revision, 21 October 2026

Human direction: compare the teacher-supplied GitCortex example and linked review
with the active repository, without blindly applying subjective criticism.
OpenAI Codex (core-assist) rewrote report prose/tables, modeled and rendered
diagrams with PlantUML/Graphviz, executed a small example, rechecked current E1,
and reconciled stored held-out statistics. A separate Codex agent provided
read-only peer review; that is not human or supervisor acceptance.
Current code quality checks pass 257 tests, lint, formatting and type checking.
Report source/runtime behavior are distinguished; no runtime algorithm changes,
LLM/repair results, meeting dates, signatures or individual authorship are invented.
Verification artifacts and limits: `report/evidence/README.md`.
Student review, contribution confirmation, authentic minutes and signatures remain pending.

| | |
|---|---|
| **Project** | Patchwork — repo-level code retrieval & repair agent (FYP 2026–27) |
| **Version** | 1.0.0 (revised 2026-10-10; supersedes the v0.1.0 draft of 2026-09-26, which is preserved in git history) |
| **Status** | ACTIVE — Audited for FYP Process Handbook (§C.8.4, §C.14) & Form 13 Disclosure; pending member signatures + supervisor countersign |
| **Supervisory Model** | Human-Led Multi-Tier Architecture (Human Director → Meta-Supervisory AI → Cloud Orchestrator → Local Execution Sandbox) |

> **Governance & Contribution Statement (Handbook §C.14 / Form 13)**:
> In compliance with university academic integrity requirements, this log documents all generative AI and automated tooling assistance across the Patchwork FYP lifecycle. All tools fall strictly under the **Support** or **Core-assist** categories; no tool served as a **Core-replacement**.
>
> - **Human Role (Principal Investigator & System Architect)**: Established system vision, authored formal architectural specifications, formulated mathematical models (PPR + Cormack 2009 RRF), designed evaluation protocols and pre-registered hypotheses, conducted interactive code reviews, rejected non-conforming AI drafts, and personally verified all automated test gates.
> - **Antigravity (Gemini 3.8 Flash)**: Meta-Supervisory & Architectural Consultant. Used as an interactive sounding board by the human director to audit agent traces, interrogate benchmark validity, stress-test methodology against academic rubrics, and inspect systemic telemetry.
> - **Claude Code**: Automated Procedural Decomposition Engine. Used interactively in plan-mode to translate human-approved specifications into atomic execution slices under strict CI gates.
> - **Castor (Local Qwen3.8-27B Microkernel)**: Local Execution Peer & Benchmark Subject. Sandboxed local execution engine driving tests, AST surgery, and terminal commands at $0 marginal cost.

> Per Handbook C.8.4: maintained as we work, not reconstructed before a defense. Each entry records the milestone/task, the human architectural direction, the AI tool(s) used, and how the output was checked and accepted.

> **Verification note (2026-10-10, M4-5 integration)**: every commit SHA, PR number, metric, and artifact path in this log was mechanically re-checked against `git log`, `gh pr list --state all`, the benchmarks results JSONs, and the SWE-bench Pro pre-registration at integration time; all cited values match (one stale dataset-version figure was corrected to the pinned v1.0). Session-level attribution and conversation dates remain the owner's record.

---

## 1. Consolidated Activity & Verification Ledger

| Date | Milestone / Task | Human Architectural Direction & Supervision | AI Assistive Tool & Mode | Verification & Acceptance Gate (Human-Audited) |
|---|---|---|---|---|
| **2026-08 → 2026-09** | Proposal Drafting & Initial POC Exploration | Defined project topic, core research questions, and initial property graph vision. Mandated literature search on agentic repair and code retrieval. | Claude Code + Local Qwen + ChatGPT (exploratory drafting) | Human synthesized findings into proposal text; panel defense passed 2026-09; POC benchmark numbers measured empirically, not asserted (frozen POC results.json). |
| **2026-09-26** | Post-Defense Restructure & Workspace Isolation | Formulated package layout, CI pipeline requirements, and quarantined legacy defense artifacts to preserve historical immutability. | Claude Code (plan-mode) + Local Qwen | Human audited 257 file movements; verified clean git tree; confirmed frozen `defense/` directory remained byte-identical (`cb9f103`: 257 pure renames). |
| **2026-09-26** | M1 Property Graph Schema & Parser Ingest | Specified tree-sitter Python AST node mapping, unique node ID formatting (`path#symbol`), span coordinate semantics, and resolution rules. | Local Qwen (procedural AST parser scaffolding) | Human reviewed node/edge data classes; verified 9 unit tests green offline; ruff clean; confirmed deterministic graph hash across repeated parses (`0f27630`). |
| **2026-09-26** | M1 Scope-Aware Call Graph Builder | Defined scope-resolution contract for module, class, and local function scopes. Mandated that ambiguous call sites retain candidates rather than silent dropping. | Local Qwen (builder implementation) | Human reviewed resolution logic; verified 18 builder unit tests green; inspected ambiguity preservation behavior — every `calls` edge carries a resolution status, ambiguity kept-not-dropped (`33aa7c1`). |
| **2026-09-26** | M1 CLI Wiring, Corpora Vendoring & Golden Baseline | Mandated golden corpus regression test (vendored `requests` repo) with minimum node (≥787) and edge (≥864) density requirements. | Local Qwen (CLI wiring & test harness) | Human executed acceptance test; verified two-build hash stability and schema determinism; acceptance report written to `benchmarks/results/m1-acceptance.json` and reviewed before milestone close; approved milestone tag `m1-complete` (tagged at `66bb60a`; M1 work closed at `527d3b8`). |
| **2026-09-26** | M2a Retrieval Core (Seeded-PPR) | Specified keyword seed extraction policy and pure-Python Personalized PageRank algorithm to eliminate runtime dependency on SciPy (networkx `pagerank` requires scipy). | Local Qwen (PPR implementation) | Human caught and corrected a personalization-floor spec violation in the initial draft; verified seed weight distribution (3.0/2.0/1.0); 19 m2 unit tests passing (`2f74aca`). |
| **2026-09-26** | M2b E1 Evaluation Harness | Directed the E1 harness: metrics + bootstrap CIs + label loader, `m2 rank` / `m2 eval` CLI, retrieval-graph preparation (external-hub + test-tree exclusion), baseline measurement. | Qwen coworker (sessions m2b_v1 → cancelled on orchestration decision, m2b_c1, m2b_c2) | Orchestrator gates: depollution grep caught a POC-mirroring seed rewrite during a gate-pressure debug spiral → reverted to the spec'd implementation; spec-conformance slice re-measured cleanly (full-issue-text seeding; loop-tuned seed knob removed); E1 measured once post-conformance: file@1 = 3/3 PASS, func-MRR = 0.167 vs 0.5 gate — **miss recorded, not tuned**; 44 tests + ruff + pyright green; results versioned in `benchmarks/results/m2-e1.json` with `gates: false`. |
| **2026-09-27** | E1 Label-Set Expansion (3 → 10) | Directed expansion of E1 ground truth from 3 to 10 issues using upstream-verified bugfix commits. Enforced that retrieval misses be recorded rather than tuned against dev data. | Local Qwen (session `patchwork_e1_expand_v2`; eval harness & label extractor) | Human audited fix SHAs against upstream GitHub PR diffs; verified expected function IDs matched M1 node coordinates 10/10; corpus symbol-presence grepped; orchestrator re-ran the eval deterministically (identical numbers); gates honestly false at n=10 (file@1 = 0.30, func-MRR = 0.0625) — seed-collapse finding recorded for the pre-registered design change (`047e2f0`). |
| **2026-09-28** | M2 Retrieval Quality Audit & Repair | Diagnosed seed-collapse and lexical sparsity in baseline PPR. Instructed the agent to rebuild the pipeline: source indexing, rare/title/explicit-name weighting, bidirectional graph propagation, lexical/file/neighbor evidence fusion, acceptance regression. | OpenAI Codex (diagnostic audit & repair) | Human reviewed audit findings; reproduced baseline (file@1 0.30, func-MRR 0.0625); revised 10-issue E1 passes at 0.70 / 0.520833; 50 tests + Ruff + Pyright green (revised pipeline in `src/patchwork/m2_retrieval/`; E1 scores in `benchmarks/results/m2-e1.json`). |
| **2026-09-29** | M2 Reciprocal Rank Fusion (RRF) Formulation | Directed elimination of 12 ad-hoc heuristic constants. Mandated adoption of scale-free 4-channel RRF ($k=60$, Cormack et al. 2009). Consulted Antigravity on rank-aggregation stability. | Antigravity / Gemini 3.8 Flash (design review) + Local Qwen | Human reviewed the mathematical formula; verified parity against the NetworkX reference implementation within $10^{-4}$ tolerance; 53 unit tests green offline; SRS/SDS/Traceability synchronized (`a4b4a4d`). |
| **2026-09-29** | M2 Specificity & Charter Overhaul | Identified diagnostic query boilerplate (`help.py`) as an attractor sink. Directed query sanitization and formalized the code-quality charter in AGENTS.md (mutation-testing rigor, Git hygiene, citation threshold). | Antigravity / Gemini 3.8 Flash + Local Qwen (session `m2_research_v1`) | Human audited the query preprocessor; verified func@10 improved 0.70 → 0.80; full suite 63 tests passing in 2.14s; pyright 0 errors; ruff clean; E1 benchmark JSON synchronized. |
| **2026-09-30** | M2 Acceptance Gate Closure | Mandated explicit-mention specificity resolution to eliminate prefix-spraying bias. Formulated the statistical acceptance gate (`test_e1_acceptance.py`). | Antigravity / Gemini 3.8 Flash + Local Qwen | Human executed the acceptance test; verified both acceptance thresholds passed (file@1 = 0.70 ≥ 0.67, func-MRR = 0.532 ≥ 0.50, $N_{\text{boot}}=1000$) on `benchmarks/results/m2-e1.json`; full 72-test suite green; tagged `m2-complete` (`05baf47`). |
| **2026-09-30** | F6 Span-Translation Contract | Architected the AST coordinate translation bridge between tree-sitter `Span` and LibCST `PositionProvider`, accounting for decorators and `@overload` stubs (unique node-ID preservation). | Antigravity / Gemini 3.8 Flash + Local Qwen | Human inspected 7/7 span-contract tests (`tests/m2/test_f6_contract.py`); confirmed zero coordinate drift across multiline/nested definitions; full 72-test suite green; M1 golden tests still pass after the builder change; `libcst` disclosed as dev-only (PR #6). |
| **2026-10-04** | Systematic Literature Review (SLR) Structuring | Defined the SLR review protocol covering 2022–2026 frontier SE and code-retrieval literature per university guidelines; set inclusion/exclusion criteria; filtered the candidate paper pool to load-bearing comparative benchmarks; structured the taxonomy in `docs/systematic_literature_review_2026.md`. | Antigravity / Gemini 3.8 Flash (methodology audit) | Human reviewed the taxonomy and reference set; later verified all load-bearing citations against primary records (SLR §9, 2026-10-10). |
| **2026-10-08 → 2026-10-09** | Toolchain Audit & Benchmark-Integrity Review | Audited the developer toolchain and benchmark isolation. Mandated strict network-isolation guards to prevent automated agents from snooping benchmark solutions online. | Antigravity / Gemini 3.8 Flash (supervisory audit) | Human reviewed the network-boundary implementation; confirmed deterministic 403 blocks on target-repository PRs/diffs; verified zero leakage across all test arms. |
| **2026-10-10** | Phase 1 Code Hardening & Mutation Suite | Mandated rigorous mutation testing and zero-warning static analysis before the Mid-1 branch cutoff. Required all mutations be cleanly detected and killed. | Claude Code (plan-mode) + Castor / Qwen | Human verified the 4/4 mutation spot-check killed (PR #7: R1 RRF-K pin, P1 dangling-mass parity, S1 plural-stripping, B1 first-node floor); confirmed Pyright 0 errors, Ruff clean; full test suite expanded from 106 to 227 (PR #7 closed at 109; the eval-corpus suite added with PR #8 brought the total to 227). |
| **2026-10-10** | Phase 2 SWE-bench Pro Generalization | Authored the pre-registration protocol (`docs/eval/preregistration-swebench-pro.md`) with explicit hypotheses H1/H2 on the 79 held-out `qutebrowser` instances, to eliminate data snooping. | Claude Code + Castor / Qwen (benchmark runner) | Human audited the evaluation execution; verified the frozen ranker was used without parameter adjustments (Addendum B anchor); reviewed the bootstrap confidence intervals in `docs/eval/swebench-pro-results.md` (n=79; file@10 0.7848 [0.6962, 0.8734] vs 0.0198 random — H1 met; func-MRR 0.3936 [0.3031, 0.4874] vs 0.0109 — H2 met; PR #8). |
| **2026-10-10** | Phase 3 Literature Hygiene & Crossref Verification | Established a zero-hallucination citation mandate: every paper cited must resolve programmatically via Crossref or OpenAlex. | Claude Code + Castor (OpenAlex/Crossref API lookups) | Human audited container names and DOIs; caught and corrected SWE-Lancer and LocAgent venue errors; rejected ungrounded audit claims; four-stage verification record in the SLR §9 (PR #9). |
| **2026-10-10** | Governance Control & Issue Depollution | Intervened to overrule automated GitHub-issue updates that added narrative fluff and closed issues prematurely. Enforced lean, living-truth issue specifications. | Antigravity (supervisory telemetry audit) | Human personally edited and reviewed issues #1, #2, and #3; ensured checkbox criteria strictly represent merged reality; removed procedural clutter. |
| **2026-10-10** | Phase 4 Mid-1 Deliverables & Finalization | Directed the systematic documentation updates: M4-1 dependency register, M4-2 SRS claim reconciliation, M4-3 SDS architectural alignment, M4-4 traceability, M4-5 this log. | Claude Code (plan-mode) + Castor / Qwen | Human reviewed all markdown diffs; verified live environment versions (`pyarrow 26.0.0`, `unidiff 1.0.1` per `uv.lock`); SWE-bench Pro pin verified as `ScaleAI/SWE-bench_Pro` v1.0 (266 Python / 79 held-out / 187 reserve); confirmed the test gates remain green across 227 tests. |
| **2026-11-16** | M3 Guarded LibCST Editing, Pre-Write Compile Gate, Docker Sandbox & CLI | Specified exact F6 coordinate targeting, 6 LibCST edit operations with structural signature/indent/BOM/CRLF preservation, independent CPython `ast.parse`+`compile` pre-write gate, `patchwork-sandbox:final1` container isolation profile, and `patchwork m3 mutate` CLI contract. | Castor / Qwen (initial M3 scaffolding) + Antigravity / Gemini (finalized `m3_editing`, Docker sandbox, `m3 mutate` CLI, tests, and `docs/mid1/` sync) | `uv lock --check`, `ruff`, `pyright`, `tests/m3/` (unit, live `patchwork-sandbox:final1` Docker, `m3 mutate` CLI, and 14/14 mutation adequacy tests), plus Red-to-Green verification against `main`. |
| **2026-11-17** | Final-1 Matched 2×2 Factorial Harness, Host-Container M1+M3 Bridge & 40-Rollout Evaluation | Directed matched multi-turn ReAct parity across all 4 (R, E) factorial arms (V=0), RepoGraph/CodeStruct import + class-member header enrichment within the <=3,500-token M1+M2 cap, host-to-container M1+M3 RPC bridge, and 10-instance × 4-arm (40-rollout) SWE-bench Pro V2 evaluation. | Antigravity / Gemini + Castor / Qwen (initial harness & rollouts) | Historical 40-rollout run in `benchmarks/results/final1_baseline_comparison.json`; concurrency/prompt-exposed harness superseded by 2026-11-18 sequential dual-tool architecture. |
| **2026-11-18** | Literature-Grounded M1/M2 Fixes, Invisible `str_replace_editor` Backend, Sequential Dual-Tool Harness & vLLM `/tokenize` | Replaced DFS MRO with C3 linearization (Barrett et al. OOPSLA '96); refined M2 fence/URL sanitization and added injectable `token_counter` (vLLM `/tokenize` + `/metrics` delta); implemented invisible CodeStruct/SWE-agent `str_replace_editor` (`editor.py` + `m3 edit`) behind identical `literal`/`structured` `bash` + `str_replace_editor` contracts; removed concurrency monitor, legacy bridge shims, and literature citation errors. | Antigravity / Gemini + OpenAlex/Web Citation Verification | `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` (+ `benchmarks`), `uv run pytest -q` (383 passed incl. M1/M2/M3 mutation adequacy and bridge/eval parity tests), E1 offline gate verified. |
| **2026-11-19** | M1 Symlink/`OSError` Hardening, `dual-tool-v2` Stabilization & 48-Rollout SWE-bench Pro V2 Factorial Baseline | Fixed `m1_graph/ingest.py` (`iter_source_files`, `ingest`) to skip inaccessible host/WSL symlinks and read `OSError`s (`test_ingest_skips_inaccessible_stat_and_read_oserror`); fixed runner `PYTHONPATH`/`cwd`; stabilized `BRIDGE_CONTRACT_VERSION="dual-tool-v2"` (`step_limit=45`, `wall_time_limit=1800` s, `max_tokens=16384`); executed 3-instance struggle smoke test followed by 12-instance × 4-arm (48-rollout) sequential evaluation on `qwen3.8-27b` (`benchmarks/results/final1_dual_tool_factorial.json`, 11/12 = `0.9167` resolved per arm) and synchronized `docs/mid1/`. | Antigravity / Gemini + Local vLLM (`qwen3.8-27b`) | `uv lock --check`, `ruff check`, `ruff format --check`, `pyright` (+ `benchmarks`), `uv run pytest -q` (`384 passed`), Docker-graded `final1_dual_tool_factorial.json` (48 rollouts, 0 `str_replace_editor` errors, vLLM `/tokenize` `fallbacks=0`). |

---

## 2. Technical Ownership & Risk Control (Handbook §C.14 & Form 13)

In accordance with Section C.14.1 ("Standard of Understanding for CCP-Relevant Work") and Form 13 disclosure guidelines, all tool assistance is bounded by three operational controls:

1. **Student Technical Command (Handbook §C.14.1)**:
   - Regardless of tool assistance during initial drafting, the project lead assumes total individual ownership of all committed components.
   - The lead is prepared to satisfy the panel's four core ownership checks live under questioning: (a) explain the role of every class/module without reading from code, (b) justify design choices against rejected alternatives (e.g. scale-free RRF vs constant tuning), (c) predict what breaks if assumptions or inputs change, and (d) modify any component live on demand.

2. **Hybrid Cloud-Local Architecture & Offline Fallback**:
   - The project deliberately uses a hybrid pipeline: cloud models (Claude Code / Gemini) provide high-level procedural decomposition, while local serving (Qwen3.8-27B, 262K native context window) and deterministic heuristics execute within the repo.
   - **Fallback Plan**: the system maintains an offline, deterministic evaluation mode (cached graphs + BM25/PPR heuristics) that requires zero external cloud API connectivity, ensuring the evaluation and live demo remain fully functional if external services are throttled or unavailable.

3. **Evaluation Integrity & Zero-Leakage Boundary**:
   - To prevent data snooping and benchmark contamination on SWE-bench Pro, all retrieval and ranking experiments were conducted under the pre-registered isolation protocol (`docs/eval/preregistration-swebench-pro.md`), ensuring zero solution leakage from online sources into the evaluation sets.

**To be appended per milestone** (coding assistance, debugging, test generation, documentation — with the verification column always filled).

## 2026-10-22 Report Presentation Assistance

Codex checked the supplied editorial audits against report sources and active
code, removed revision/reviewer-response wording, formatted three existing M2
algorithms as ruled numbered pseudocode, and refined the use-case view. Source
inspection verified worked-example channel ranks and call-target categories.
No runtime algorithms or stored benchmark outcomes were changed. A separate Codex
review checked algorithm fidelity and remaining editorial residue; human
disclosure approval remains pending.

The same-day follow-up uses fixed Graphviz layouts for the implemented use cases
and conceptual domain, a ruled API algorithm, and three ruled numbered listings
for actual code/commands/output. Codex expanded the project-management chapter
and initial remaining-plan sections using existing evidence and planned
contracts. A separate Codex worker drafted and reviewed those two chapters;
the lead checked factual claims and removed editorial residue. FAST bibliography
entries were removed on request; institutional requirements remain unchanged.

Codex checked a further supplied audit against active code and report scope,
clarified mention forms and the provisional inference-window assumption,
made CLI continuations explicitly PowerShell, shortened displayed artifact
paths, and executed a separate cross-file propagation illustration. Mutation
testing remains an explicit planned validation objective, not a measured
adequacy claim. No benchmark improvement or individual authorship was invented;
the missing ablation and contribution evidence remain disclosed.
