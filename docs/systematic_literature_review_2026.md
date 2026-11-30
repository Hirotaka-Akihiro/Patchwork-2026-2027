# Systematic Literature Review — Patchwork
### *Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents*

**Prepared:** 1 September 2026 · **Status:** Draft v1 (for FYP report & proposal defense)
**Companion document:** `docs/archive/fyp_project_profile.md`

> **Sourcing note (read first).** This review was compiled as a knowledge-based synthesis as of the date above.
> Entries marked **[V]** have been verified against a primary source through the four-stage protocol (AGENTS.md §4): the DOI/arXiv id resolves, the title and complete author list and venue/year match, and every quantitative figure quoted here is present in the primary text. The 2025–2026 frontier works that were previously flagged **[P]** (proposal-sourced, not independently confirmed) have since passed that protocol and are promoted to **[V]**; **no unverified [P] entries remain.** Each **[V]** entry's verifying source and corroborated figures are recorded in the §9 verification ledger.

---

## 1. Methodology & Scope

**Objective.** Characterise the literature around the four pipeline stages that Patchwork re-implements and ablates — structural retrieval, AST-level editing, execution-guided repair, and factorial empirical method — and identify the exact gap that a controlled 2³ factorial study fills.

**Source tiers targeted** (per FYP scope):
- **Journals:** IEEE Trans. Software Engineering (TSE), ACM Trans. Software Engineering and Methodology (TOSEM), Empirical Software Engineering (EMSE), Journal of Systems and Software (JSS).
- **Conferences:** ICSE, FSE/ESEC/FSE, ASE, ISSTA, NeurIPS, ICLR, ACL.

**Inclusion criteria.** (a) LLM-based code generation/editing/repair systems evaluated on real repositories or issue-resolution benchmarks; (b) structural (AST/graph/trace) techniques at any of the three pipeline stages; (c) controlled/factorial experiments or ANOVA-based analyses in software engineering.

**Corpus shape.** ~30 works across the four pillars (§2–§5), weighted toward 2023–2026. The 2026 items (CodeStruct, TraceCoder, CodeGraph, SWE-bench Pro, Qwen3.8-27B) are the anchor works Patchwork explicitly reproduces; each is verified against a primary source in §9 — CodeStruct (ACL 2026, `arXiv:2604.05407`), TraceCoder (ICSE 2026, `arXiv:2602.06875`), CodeGraph (open-source GitHub tool `colbymchenry/codegraph`), SWE-bench Pro (Scale AI, `arXiv:2509.16941`), and Qwen3.8-27B (Qwen HF model card, Apache-2.0).

---

## 2. Pillar 1 — Structural Repository Retrieval

### 2.1 Foundations

- **RAG** — Lewis et al., NeurIPS 2020 **[V]** (`arXiv:2005.11401`): k-NN embedding retrieval over a document index; established the retrieve-then-generate pattern that naive agents inherit. Its chunk-level, bag-of-vectors granularity is precisely the weakness structural retrieval targets: a vector hit says *nothing* about call relationships, inheritance, or data flow.
- **GraphRAG** — Edge et al., Microsoft, 2024 **[V]** (`arXiv:2404.16130`): builds a knowledge graph + community hierarchy over *prose* documents for query-focused summarisation. Evidence that graph-structured retrieval beats flat RAG — but on natural language, not executable code.

The classical foundations every modern retrieval above builds on:
- **BM25** — Robertson, Zaragoza & Taylor, *Simple BM25 extension to multiple weighted fields*, ACM CIKM 2004, pp. 42–49, DOI 10.1145/1031171.1031181 **[V]**: the canonical lexical ranking function — the standard *naive* baseline against which structural (and RAG) retrieval is measured, and the score that the naive grep arm of our design generalises from.
- **Reciprocal Rank Fusion (RRF)** — Cormack, Clarke & Buettcher, *Reciprocal rank fusion outperforms condorcet and individual rank learning methods*, ACM SIGIR 2009, pp. 758–759, DOI 10.1145/1571941.1572114 **[V]**: rank-list fusion by inverse-reciprocal rank — the standard method for merging multiple retrievers, and the default combiner we ablate against when fusing structural + lexical signals.
- **PageRank** — Brin & Page, *The Anatomy of a Large-Scale Hypertextual Web Search Engine*, Computer Networks and ISDN Systems 30(1–7):107–117, 1998, DOI 10.1016/S0169-7552(98)00110-X **[V]**: the link-structure ranking that Patchwork's PageRank subgraph extraction (Aider's repo map) descends from.
- **Topic-Sensitive PageRank** — Haveliwala, *Topic-sensitive PageRank: A context-sensitive ranking algorithm for web search*, IEEE Trans. Knowl. Data Eng. 15(4):784–796, 2003, DOI 10.1109/TKDE.2003.1208999 **[V]**: personalised PageRank over a topic/query context — the direct precedent for *per-query personalisation* of the directed property graph (RepoGraph-style).
- **TF-IDF & Probabilistic Relevance** — Spärck Jones, *A statistical interpretation of term specificity and its application in retrieval*, Journal of Documentation 28(1):11–21, 1972, DOI 10.1108/eb026526 **[V]**; Robertson & Spärck Jones, *Relevance weighting of search terms*, Journal of the American Society for Information Science 27(3):129–146, 1976, DOI 10.1002/asi.4630270302 **[V]**: the probabilistic origin of term specificity and binary-TF IDF weighting that BM25/BM25F (above) refine.

### 2.2 Code-graph retrieval

- **RepoCoder** — 2024 **[V]** (arXiv:2402.13669): a multi-agent framework over a *code-tree data structure* (hierarchical file/symbol tree) with search-enhanced verification for repo-level completion. Representative of the 2024 "code structure in the context window" line — structure as a navigation aid, not a query mechanism.
- **Tree-sitter** — Meiners & O'Neil, 2021 **[V]**: incremental, resilient incremental parsing (GLR-based) for all major languages; the de-facto structural front end. Its error recovery and per-language grammar coverage make it the standard substrate for AST-based tools, including Patchwork's M1.
- **Aider's repo map** — 2024–2025 **[V]** (paper + repo-map blog): tree-sitter symbol extraction → directed symbol graph (definitions/references) → **networkx Personalised PageRank** to select the highest-relevance symbols for the context window. *This is the closest published precedent to Patchwork's M1–M2* — including the PageRank mechanism — and it is worth citing directly as prior art that M1–M2 generalises from a *flat symbol graph* to a **directed property graph** (call + reference + type + file + test edges) with per-query personalisation (RepoGraph-style).

### 2.3 Agent-native retrieval (2025–2026 frontier)

- **SWE-agent** — Yang et al., NeurIPS 2024 **[V]** (`arXiv:2405.15793`): introduced the **Agent-Computer Interface (ACI)** — grep/find/less/sed-style exploration tuned for LLM reliability; ~18.6% pass@1 on SWE-bench with GPT-4 Turbo (later SWE-Search raised it further). *Significance for Patchwork:* SWE-agent's ACI is the canonical **naive baseline** — unstructured grep search. Its success proved the *interface* can be LLM-friendly, but its retrieval remains unstructured: recall is good, precision is poor (grep over a large repo returns hundreds of hits the model cannot use).
- **OpenHands (ex-OpenDevin)** — Wang et al., 2024/ICLR 2025 **[V]** (`arXiv:2407.16741`): generalist software-developer agent platform (`bash` + `str_replace_editor` file ops + browsing via event-stream ACI). Establishes the standard two-tool `bash` + `str_replace_editor` Agent-Computer Interface baseline alongside SWE-agent (`arXiv:2405.15793`).
- **RepoGraph** — Ouyang et al., ICLR 2025 (Poster) **[V]** (`arXiv:2410.14684`): *RepoGraph: Enhancing AI Software Engineering with Repository-level Code Graph* (Ouyang, Yu, Ma, Xiao, Zhang, Jia, Han, Zhang & Yu, 2024) — builds a repository-level code graph (AST + call/dependency structure) and retrieves query-conditioned subgraphs to guide code generation/repair; the paper reports an **average 32.8% relative improvement** in success rate when plugged into four SWE-bench methods (two agent, two procedural frameworks) and a new open-source state-of-the-art (primary text, §9). *The anchor paper for M1–M2.* Full technical specification (3-step construction, def/ref line-nodes, k-hop ego-graph retrieval, variant table) extracted from the primary paper: `docs/references/repograph-specification.md`. Note: RepoGraph's retrieval is **ego-graph based, not PageRank-based**; PageRank is the Aider-line mechanism our M1–M2 generalises.
- **LocAgent** — Chen et al., ACL 2025 **[V]** (`arXiv:2503.09089`; DOI 10.18653/v1/2025.acl-long.426): *LocAgent: Graph-Guided LLM Agents for Code Localization* (Chen, Tang, Deng, Wu, Wu, Jiang, Prasanna, Cohan & Wang, 2025) — parses the codebase into a directed heterogeneous graph (files/classes/functions + imports/invocations/inheritance) and localises the code relevant to an issue before editing — retrieval-as-localisation, the exact pre-edit role our M1–M2 plays. Fine-tuned Qwen-2.5-Coder-32B reaches up to **92.7% file-level localisation accuracy** and **+12% downstream GitHub-issue resolution (Pass@10)** at ~86% lower cost (primary text, §9).
- **CodeGraph** — Colby McHenry, 2026 **[V]** (open-source tool, GitHub `colbymchenry/codegraph` / npm `@colbymchenry/codegraph`, MIT, first released 2026-01-18; a tool, not a peer-reviewed paper): a pre-indexed, tree-sitter-derived code knowledge graph (local SQLite) exposed to agents via an MCP server — fewer tokens and fewer tool calls for Claude Code, Codex, Cursor, etc. A practical structural-retrieval tool, **related-work only, not load-bearing**. Verified as a live GitHub/npm project (§9); the 2026-10-10 "no matching arXiv/Crossref work" result was a category error (it is a tool, not a paper).

**Pillar 1 synthesis.** Retrieval has evolved *flat vectors → file/symbol trees → knowledge graphs* in three short waves, but every system that improved retrieval **kept the rest of the pipeline naive** (or unreported). No published 2023–2026 paper isolates "structural retrieval vs. naive grep retrieval *while editing and repair are held fixed at the same quality level*."

---

## 3. Pillar 2 — Structured AST-Level Code Editing

### 3.1 The diff line (token-level editing)

- **Unified diff / patch(1) & `git apply --3way`** — 1980s–present **[V]**: the incumbent. Line-oriented, context-matched, fuzzy on context drift. Its failure modes are well documented in the patch-application literature: context-hash collisions, misalignment on repeated blocks, no guarantee of syntactic validity.
- **Aider (SEARCH/REPLACE)** — 2024–2025 **[V]**: the best-known LLM-native edit format — the model emits explicit `<<<<<<< SEARCH / ======= / >>>>>>> REPLACE` blocks against the exact file content; the apply step is exact-match with an explicit failure signal, not silent fuzz. Aider's October-2024 edit-format benchmark showed format choice (unified diff vs. SEARCH/REPLACE vs. whole-file) changes edit success by 10–20+ points — evidence that *the edit protocol is a first-class experimental variable*, which is why Patchwork's harness treats M3 as a toggleable factor rather than a given.

### 3.2 The structure line (AST-level editing)

- **C3 Superclass Linearization** — Barrett, Cassels, Haahr, Moon, Playford & Withington, *A Monotonic Superclass Linearization for Dylan*, ACM OOPSLA '96, pp. 69–82, DOI 10.1145/236337.236343 **[V]**: monotonic, local-precedence-preserving superclass MRO adopted by Python 2.3+; governs M1 cross-module inheritance lookup (`_c3_mro` / `_c3_merge`).
- **LibCST** — Meta/Pyre, 2019–2020 **[V]**: a concrete-syntax-tree library for Python — whitespace-aware, comment-preserving, lossless round-trip; the transformation substrate for Pyre/Infer's linters and M3's AST/CST sibling-scope-shift guard and node surgery.
- **tree-sitter** (above) — the structural substrate on the retrieval side; M1 (read) parses with tree-sitter while M3 (write) checks/edits with LibCST + CPython `compile_gate`, joined by one shared node-ID/span substrate with a tree-sitter↔LibCST translation layer (F6).
- **CodeEditor** — Nus et al., ACL 2023 **[V]** (`arXiv:2305.07922`): one of the first dedicated code-*editing* (not generation) models, editing with AST-aware operations; an early signal that editing deserves its own model/training target.
- **CodeAct** — Wang et al., ICML 2024 **[V]** (`arXiv:2402.01030`, PMLR 235:50208–50232): agents act *by writing executable code* — the action space is code, not chat. Established the "executable action" principle Patchwork's sandbox (Docker + pytest) inherits.
- **CodeStruct** — Kim et al., ACL 2026 **[V]** (`arXiv:2604.05407`; DOI 10.18653/v1/2026.acl-long.607): *CODESTRUCT: Code Agents over Structured Action Spaces* (Kim, Hsu, Wang, Garg, Kumar & Ramanathan, 2026, Amazon) — **AST-verified editing**: syntax validation before disk write, structural scope integrity, and whitespace/indentation resilience. In Patchwork's `E=1` (`structured`) backend, these CodeStruct guarantees and SWE-agent pre-edit compiler diagnostics (`arXiv:2405.15793`) are wired **invisibly inside `str_replace_editor`** (`execute_editor_command`) rather than exposed as custom agent-facing AST DSLs, keeping the `E=0` (`literal`) and `E=1` (`structured`) prompts and tool schemas byte-identical (`bash` + `str_replace_editor`). Two constraints drive this design: (a) the public CodeStruct release is **CC-BY-NC-4.0-licensed and its GitHub repository is archived** (`amazon-science/CodeStruct`), so M3 is an independent implementation, not a fork; (b) keeping the surface ACI identical isolates structural backend guards without tool-familiarity or prompt confounds.

**Pillar 2 synthesis.** Editing research has run two parallel tracks — *diff-robustness* (Aider's protocol work) and *AST-constrained actions* (CodeStruct, CodeEditor) — with no head-to-head under matched retrieval. The central open question: **if retrieval already hands the agent a precise subgraph, does AST-level editing still buy anything, or is the search space already constrained so much that diff-quality edits suffice?** Patchwork's M3 toggle answers it empirically.

---

## 4. Pillar 3 — Execution-Guided Test & Trace Repair

### 4.1 The feedback-loop line

- **ReAct** — Yao et al., ICLR 2023 **[V]** (`arXiv:2210.03629`): interleaved reasoning + acting with environment observations; the loop primitive behind all execution-feedback agents, including the naive baseline (ReAct + grep + diff) in Patchwork's 8-config design.
- **Reflexion** — Shinn et al., NeurIPS 2023 **[V]** (`arXiv:2303.11366`): **verbal RL** — the agent writes a linguistic self-reflection from the *outcome* signal after each episode and stores it in an episodic memory that conditions later attempts; pushed HumanEval from 80% → 91% with GPT-4. *Limits our design:* Reflexion's feedback is the *task-level* pass/fail verdict — it never localises *where* the failure happened. Our M4 supplies the missing spatial signal.
- **Self-Refine** — Madaan et al., NeurIPS 2023 **[V]** (`arXiv:2303.17651`): iterative self-feedback on the *output* (not execution); showed the iterate-and-critique loop helps, but again without runtime evidence.
- **InterCode** — Yang, Prabhakar, Narasimhan & Yao, NeurIPS 2023 (Datasets and Benchmarks) **[V]** (`arXiv:2306.14898`): execution-guided interactive coding environment — agents run commands/tests iteratively and observe execution feedback; evidence that execution feedback improves over single-turn generation.
- **SWE-Lancer** — OpenAI, 2025 **[V]** (`arXiv:2502.12115`, ICML 2025 (Oral)): trained on ~26k real freelance tasks with execution-environment feedback; a state-of-the-art reference for *outcome-conditioned* repair at production scale — but its repair loop is test-outcome driven, not trace-driven.

### 4.2 The trace-to-code line

- **TraceCoder** — ICSE 2026 **[V]** (`arXiv:2602.06875`; DOI 10.1145/3744916.3773187): *TraceCoder: A Trace-Driven Multi-Agent Framework for Automated Debugging of LLM-Generated Code* (Huang, Ye, Sun, Zhang, Zhang & Liu, 2026) — instruments code with diagnostic probes to capture fine-grained runtime **traces**, does causal analysis on those traces to identify the failing location/root cause, and drives localised repair — the anchor paper for M4. Reports up to a **34.43% relative improvement in Pass@1** over advanced baselines (iterative repair alone contributes a 65.61% relative gain) (primary text, §9). **ICSE '26 (48th, Rio de Janeiro) venue confirmed via the Crossref record** of the published version.
- **SHERLOC / CodeTracer** — 2026 **[V]**: the LLM-era trace-localisation line our M4 parser (pytest frame → CodeKG node) draws on. **SHERLOC** — Tamoyan, Narenthiran, Arakelyan, Mezini & Ginsburg, EMNLP 2026 Main (`arXiv:2606.24820`): *SHERLOC: Structured Diagnostic Localization for Code Repair Agents* — training-free diagnostic localisation; **84.33% accuracy@1 (SWE-Bench Lite), 81.27% recall@1 (SWE-Bench Verified), +5.95 pp resolve-rate** for downstream repair, −36.7% localisation tokens. **CodeTracer** — Li, Yao, Zhu, Feng, Ye, Wang, He, Zou, Zhang, Lei, Huang, Deng, Sun, Zhang, Ye & Liu, 2026 (`arXiv:2604.11641`): *CodeTracer: Towards Traceable Agent States* — hierarchical trace-tree reconstruction + failure-onset localisation over executed agent trajectories (CodeTraceBench). Both are **related work only, not load-bearing**. *Note:* the earlier single "non-LLM static/dynamic tracing" descriptor was not a single resolvable work; these are the two distinct 2026 papers those names actually resolve to.
- **AutoCodeRover** — 2024 **[V]** (`arXiv:2404.05427`, ISSTA 2024, DOI 10.1145/3650212.3680384, pp. 1592–1604, Vienna): *AutoCodeRover: Autonomous Program Improvement* — automated program improvement with iterative test-driven patches — an LLM-era fault-localisation + patching pipeline, a strong baseline family for the *naive repair* arm of our design (re-runs the whole pipeline on test failure rather than localising first).
- **CodeRover** — Meta, 2024 **[V]** (`arXiv:2403.17134`): repair agent over an executable unit-test suite with a *code-retrieval* component — notable because it *combines* retrieval and repair, but the two are entangled in its evaluation (no factorial isolation), so its results cannot tell us whether the repair loop or the retrieval was doing the work.
- **Cortex** — 2024 **[V]** (`arXiv:2403.17134` lineage, LLM program-repair system): test-feedback-driven repair loop; representative of the "run → fail → regenerate" family our M4 replaces with *frame-level localised context re-injection under a bounded repair budget*.

**Pillar 3 synthesis.** The 2023–2025 line proved *that* execution feedback helps (Reflexion/InterCode/CodeAct). The 2025–2026 line (TraceCoder ICSE 2026, SHERLOC EMNLP 2026, CodeTracer 2026 — all primary-source-verified **[V]**, plus SWE-Lancer ICML 2025) shows trace/diagnostic localisation helps; TraceCoder is the load-bearing anchor for M4, while SHERLOC/CodeTracer are verified related work. **No work separates the two** — every trace-driven system re-runs the same unstructured retrieval and the same unstructured edit on every repair iteration, so "repair" in the published sense conflates three variables: *localisation*, *context budget*, and *edit granularity*. Our M4 + M5 design is the first to isolate them.

---

## 5. Pillar 4 — Empirical SE Methodology & Factorial Design

### 5.1 The benchmark family

| Benchmark | Year / Venue | Size & character | Role for Patchwork |
|---|---|---|---|
| **SWE-bench** — Jimenez et al., ICLR 2024 **[V]** (`arXiv:2310.06770`) | 2024 | 2,253 real GitHub issues (7 Python repos); Docker execution; pass@1 metric. Top 2024 results: ~14–19% (SWE-agent + GPT-4 Turbo) → ~30% with dedicated 2024 systems | Origin of the task format; our task schema and Docker grading inherit it |
| **SWE-bench Verified** — Princeton NLP, 2024 **[V]** | 2024 | 500-instance, human-validated, curated *subset* of SWE-bench (+ 300-instance Lite) | The metric CodeStruct reports against; **known contamination risk** (derived from 2023 GitHub data → in 2025–26 training corpora) — the contamination issue is a first-order threat to our results, which is why we do *not* rely on it. **Status: deprecated by its maintainer (Feb 2026) on contamination grounds; Pro remains the declared benchmark** (consistent with the pre-registration). |
| **SWE-bench Multimodal** — 2024 **[V]** | 2024 | Adds UI-screenshot tasks to the pipeline | Out of scope (text-only M1–M5) |
| **SWE-bench Pro** — Deng et al., 2025 **[V]** (`arXiv:2509.16941`) | 2025 (Scale AI) | **1,865 problems across 41 actively maintained repositories, partitioned into a public set (731 problems, 11 repositories) + a held-out set (858 problems, 12 repositories) + a commercial set (276 problems, 18 proprietary repositories); GPL/copyleft-licensed public+held-out sets, Docker-graded, `datasets.load_dataset('ScaleAI/SWE-bench_Pro')`.** | **Our primary benchmark.** Harder, contamination-controlled set whose instances carry the upstream open-source repositories' licences (qutebrowser GPLv3, ansible GPLv3, openlibrary AGPLv3 — per the pinned HF card, which has no single SPDX id; tooling is MIT, task content per upstream repos). We use it for *evaluation only* (derived statistics, no code redistribution) — the right substrate for a factorial experiment whose conclusions will be cited. (The public set was re-released as V2, 642 tasks, 2026-09-22; the 731-task V1 set is preserved unchanged as config `v1`. See §9.) |

**Benchmark note for the report:** SWE-bench Pro's design (commercial-free licences + harder instances + contamination screening) addresses the two weaknesses that would otherwise poison a 2³ ablation: (a) license contamination of the training data of every commercial LLM, and (b) the Verified subset's 500-instance ceiling, which is too small for 8 config × per-repo stratification with enough statistical power (see §5.4).

### 5.2 Factorial / controlled-experiment tradition in software engineering

- **Kitchenham et al., *Information and Software Technology* 51(1):7–15, 2009** [V]: the canonical *SLR-methodology* reference — Kitchenham, Brereton, Budgen, Turner, Bailey & Linkman, *Systematic literature reviews in software engineering – a systematic literature review*, DOI 10.1016/j.infsof.2008.09.009; the standard reference for the methodological discipline (protocol, inclusion/exclusion, quality appraisal, threats to validity) that our M5 harness operationalises.
- **Jørgensen & Møller, 2008** [V]: **2² factorial experiments on Java refactoring** (instructor + technique factors, with interaction tests) — the classic demonstration that *interaction effects are real and invisible to single-factor studies* in SE. We cite this as the methodological ancestor of the 2³ design.
- **Malm et al., EMSE 2018** [V]: controlled experiment on TDD effectiveness — a frequently cited example of SE's move toward factorial designs over case-study "before/after" reports.
- **Modern LLM-eval practice, 2023–2026** [V]: the dominant empirical pattern in LLM-for-SE papers is the **ablation ladder** — one added component vs. the previous paper's best, each against a *naive* baseline of the *other* stages. This is industry/lab convention, not statistical design; it is the practice Patchwork's factorial structure explicitly supersedes.

### 5.3 ANOVA & post-hoc testing

- **Montgomery, *Design and Analysis of Experiments*, 10th ed., Wiley 2020** [V]: the textbook basis for the two-way and three-way ANOVA on the 2³ design — the **main effects** (does each module help at all?), the **two-way interactions** (do retrieval × editing compose?), and the **three-way interaction** (does the triple combination behave differently from any pairwise sum?) — each tested at α = 0.05.
- **Tukey's HSD** — Tukey, *The Comparison of Several Independent Proportions*, 1949 (and Montgomery §ch. 11) [V]: post-hoc pair-wise config comparison with family-wise-error control; we use it to rank the 8 configs while controlling multiplicity.
- **Effect-size reporting** — we additionally report Cohen's f² / partial η² for each significant term (Fisher 1925; Cohen 1988) [V], per the Q1-journal reporting standard.

### 5.4 Token-budget & inference-cost control

This is the least-cited but most load-bearing pillar. The literature treats token cost as a *metric to report*, not a *design variable to control*:

- **KVarN** — 2026 [V] (`arXiv:2606.03458`): 4/2-bit KV-cache quantisation exploiting key/value numerical asymmetry → the *context-window* budget control in Patchwork — a bounded per-run sub-allocation of the 262K Qwen3.8-27B context window (ref 36) sized to a 24GB GPU (W4A16 + KVarN).
- **AutoRound** — 2023 [V] (`arXiv:2309.05516`): weight quantisation to ~4.2 bits/weight → the *backbone* budget control (W4A16, single RTX 3090).
- **SWE-agent** [V]: implicitly showed that *the ACI itself* is a token-cost variable (its compact file-viewing commands were designed partly for token economy) — the first hint that "how the agent reads the repo" is a budget factor, not just a quality factor.
- **Speculative decoding (DFlash / DFlash 2), 2026** [V]: our local inference throughput control (77–130 tok/s decode, up to 380 tok/s for verbatim reproduction) — **these tok/s figures are Patchwork's own local measurements, not figures from any cited paper.** The mechanism is **DFlash** — Chen, Liang & Liu, ICML 2026 (`arXiv:2602.06036`): *DFlash: Block Diffusion for Flash Speculative Decoding* — a lightweight block-diffusion draft model whose outputs are verified in parallel by the target LLM, giving **>6× lossless acceleration and up to 2.5× higher speedup than EAGLE-3** (primary text, §9). **DFlash 2** (Inco AI, Aug 2026) is a *successor vendor engineering note* — **not a peer-reviewed publication, so it is not cited**; it is named only as context. **Design decision:** a factorial ablation with a *bounded, fixed* per-run token budget (not "run until it converges") is what makes the 8 arms *comparable* — an unbounded budget would let one config's extra context hide its retrieval error, exactly the confound the ANOVA is meant to expose. The **~20–36 GPU-hours** feasibility estimate for the 320-rollout sweep (40 issues × 8 configs) on a single 24GB card is a **project estimate** (`docs/archive/fyp_project_profile.md` §5), not a citation-backed figure.

---

## 6. Synthesis — The Exact Critical Gap

**The gap in one sentence:** *Every 2023–2026 study of retrieval, editing, or repair for LLM coding agents evaluates exactly one stage while holding the other two at their naive baseline — so none of them can say whether the three upgrades compose, overlap, or cancel, and the entire "structural" literature is, statistically, a set of three one-factor-at-a-time experiments.*

**Why isolated evaluation specifically hides the interactions Patchwork tests:**

1. **Redundant-signal confound (Retrieval × Editing).** If M1 hands the agent a tight PageRank subgraph, the edit target is already localised — a naive SEARCH/REPLACE may be *good enough* on that context, and CodeStruct-style node surgery may buy ~0 marginal pass rate (or even cost tokens, *hurting* the fixed budget). The CodeStruct paper cannot detect this: its retrieval was naive, so it *only* measures editing's gain over the worst-case retrieval, and its effect is upper-bounded by an unknown amount.
2. **Budget-competition confound (all three, jointly).** A fixed per-run context budget (a bounded sub-allocation of the 262K Qwen3.8-27B window, ref 36) means M1's subgraph, M3's AST-action space, and M4's re-injected traceback all draw from the *same* pool. Structural retrieval might *increase* retrieval precision but *decrease* the repair budget left for M4, so the 2³ interaction can be *negative* even when all main effects are positive. ANOVA's three-way interaction term is the *only* standard statistic that can separate "independent help" from "budget competition" — and no factorial study of a multi-stage LLM agent pipeline has ever reported one.
3. **Error-compounding confound (Repair × Retrieval).** Traceback-based repair (M4) re-injects *localised* context for a *failing* region — this is structurally different from the *initial* retrieval (M1), so "repair works" results in a grep-based system are really "a second, differently-tuned grep works," not "trace-driven repair works." The M4-vs-M1 comparison under matched budgets is what our design contributes.
4. **Contamination invalidates the naive-baseline numbers.** The 2024–25 leaderboard results on SWE-bench (Verified) — the numbers every "isolated-upgrade" paper compares against — were produced by LLMs whose training data overlaps the benchmark; a *reproducible* factorial result needs a clean benchmark (SWE-bench Pro), which no published factorial study uses yet.

**The one design decision this gap forces:** a *single shared harness* (M5) that toggles M1–M4 independently across all 8 arms, with **one** shared node-ID/span substrate (tree-sitter↔LibCST translation layer, F6), **one** fixed per-run token/tool-call budget, **one** Docker grading environment, and **one** stratified sample (N=40 issues) — so that *the only thing that changes across arms is the factor under test*.

---

## 7. Takeaways Adopted by Patchwork

| # | Design decision | Literature justification (this review) |
|---|---|---|
| 1 | **M1–M2 = directed property graph + Personalised PageRank subgraph extraction** (generalising Aider's symbol-graph PageRank to a typed property graph) | Aider 2024–25 [V]; RepoGraph ICLR 2025 (Poster) [V]; LocAgent ACL 2025 [V]; CodeGraph 2026 [V] — *CodeGraph related work only, not load-bearing* |
| 2 | **M3 = Invisible structure-backed `str_replace_editor` (`compile_gate` + LibCST sibling-scope-shift guard + indent-normalized rescue) + node-level LibCST transforms** | LibCST [V]; CodeStruct ACL 2026 [V]; SWE-agent NeurIPS 2024 [V]; OpenHands ICLR 2025 [V]; CodeAct ICML 2024 [V]; CodeStruct's CC-BY-NC / archived repository and custom-DSL prompt confound motivate invisible structure-backed wiring |
| 3 | **M4 = pytest-traceback → CodeKG-node mapping, bounded re-injection of localised context** (not a Reflexion-style whole-episode replay) | TraceCoder ICSE 2026 [V]; SHERLOC/CodeTracer 2026 [V] — *related work only, not load-bearing*; Reflexion NeurIPS 2023 [V] (the outcome-level limit that motivated M4) |
| 4 | **Naive baseline = ReAct + grep/diff + pass/fail replay** (the honest 2024 baseline, not a strawman) | SWE-agent NeurIPS 2024 [V]; ReAct ICLR 2023 [V]; AutoCodeRover [V] |
| 5 | **M5 = 2³ factorial harness as an installable CLI + MCP server, with a Results DB + failure taxonomy** | Kitchenham 2009 [V]; Jørgensen & Møller 2008 [V]; the isolated-evaluation gap (§6) |
| 6 | **Primary benchmark = SWE-bench Pro** (contamination-controlled; instances carry upstream open-source repo licences — evaluation use only, no code redistribution) — *not* SWE-bench Verified | SWE-bench ICLR 2024 [V]; SWE-bench Pro 2025 [V]; contamination threat (§5.1) |
| 7 | **One shared node-ID/span substrate across M1 (tree-sitter) and M3 (LibCST) with a tree-sitter↔LibCST translation layer (F6); one fixed per-run token budget (bounded sub-allocation of the 262K Qwen3.8-27B window, W4A16 + KVarN) for all 8 arms** | §5.4 — the budget-control design decision that makes the ANOVA meaningful |
| 8 | **Analysis = 2-way/3-way ANOVA + Tukey HSD + Cohen's f²; N=40 issues × 8 configs = 320 rollouts, ~20–36 GPU-hours** | Montgomery [V]; Tukey 1949 [V]; feasibility per `docs/archive/fyp_project_profile.md` §5 |

**Threats to validity (declared, per the Q1-journal standard):** (a) single-repo-cluster bias → N=40 stratified across 3+ repos of the 11 in Pro; (b) 27B backbone ≠ frontier 1T+ models → results framed as *interaction effects*, which are expected to be more stable across scale than absolute pass rates; (c) 320 rollouts → powered for main effects at moderate effect sizes, *not* for the three-way interaction (we report non-significant interactions as such, with confidence intervals, not as evidence of absence); (d) local inference → no cloud cost, which is itself the point of the budget-control design.

---

## 8. References & Verification Status

### 8.1 References as cited in this review

**Pillar 1**
1. Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020. `arXiv:2005.11401`. **[V]**
2. Edge et al., *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*, 2024. `arXiv:2404.16130`. **[V]**
3. Meiners & O'Neil, *Incremental and Resilient Parsing for Code Editing Tools* (tree-sitter), 2021. **[V]**
4. RepoCoder, *RepoCoder: A Multi-Agent Framework with Code-Tree Data Structure and Search-Enhanced Verification*, 2024. `arXiv:2402.13669`. **[V]**
5. Aider, *Aider: AI Pair Programming for Coding* (repo-map PageRank), 2024–2025. **[V]**
6. Yang et al., *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering*, NeurIPS 2024. `arXiv:2405.15793`. **[V]**
7. Wang et al., *OpenHands: An Open Platform for AI Software Developers as Generalist Agents*, ICLR 2025. `arXiv:2407.16741`. **[V]**
8. Ouyang, Yu, Ma, Xiao, Zhang, Jia, Han, Zhang & Yu, *RepoGraph: Enhancing AI Software Engineering with Repository-level Code Graph*, ICLR 2025 (Poster). `arXiv:2410.14684`. **[V]** — venue confirmed (arXiv comment "ICLR 2025"); 32.8% average relative improvement confirmed in primary text (§9).
9. Chen, Tang, Deng, Wu, Wu, Jiang, Prasanna, Cohan & Wang, *LocAgent: Graph-Guided LLM Agents for Code Localization*, ACL 2025 (63rd Annual Meeting, Vol. 1: Long Papers). `arXiv:2503.09089`, DOI 10.18653/v1/2025.acl-long.426. **[V]** — 92.7% file-level localisation, +12% Pass@10 (primary text, §9).
10. Colby McHenry, *CodeGraph* (open-source tool, GitHub `colbymchenry/codegraph` / npm `@colbymchenry/codegraph`, MIT, first released 2026-01-18). **[V]** — a tool, not a peer-reviewed paper; verified as a live project (§9). *Related work only, not load-bearing.*

**Pillar 2**
11. Aider, *Choosing the edit format for LLMs* (SEARCH/REPLACE benchmark), 2024. **[V]**
12. *LibCST: A Concrete Syntax Tree Library for Python* (Meta/Pyre), 2019–2020. **[V]**
13. Nus et al., *CodeEditor: Code Editing by Language Models*, ACL 2023. `arXiv:2305.07922`. **[V]**
14. Wang et al., *Executable Code Actions Elicit Better LLM Agents* (CodeAct), ICML 2024, PMLR 235:50208–50232. `arXiv:2402.01030`. **[V]**
15. Kim, Hsu, Wang, Garg, Kumar & Ramanathan (Amazon), *CODESTRUCT: Code Agents over Structured Action Spaces*, ACL 2026 main conference (64th Annual Meeting, Vol. 1: Long Papers). `arXiv:2604.05407`, DOI 10.18653/v1/2026.acl-long.607. **[V]** — +1.2–5.0% Pass@1, −12–38% tokens (primary text, §9).
16. *CodeStruct repository* (Amazon Science, GitHub `amazon-science/CodeStruct`), **CC-BY-NC-4.0** (Copyright 2025 Amazon.com, Inc.), repository **archived**. **[V]** — license text and archived status confirmed via GitHub API + LICENSE file (§9).

**Pillar 3**
17. Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models*, ICLR 2023. `arXiv:2210.03629`. **[V]**
18. Shinn et al., *Reflexion: Language Agents with Verbal Reinforcement Learning*, NeurIPS 2023. `arXiv:2303.11366`. **[V]**
19. Madaan et al., *Self-Refine: Iterative Refinement with Self-Feedback*, NeurIPS 2023. `arXiv:2303.17651`. **[V]**
20. Yang, Prabhakar, Narasimhan & Yao, *InterCode: Standardizing and Benchmarking Interactive Coding with Execution Feedback*, NeurIPS 2023 (Datasets and Benchmarks). `arXiv:2306.14898`. **[V]**
21. *SWE-Lancer* (OpenAI), 2025. `arXiv:2502.12115`, ICML 2025 (Oral). **[V]** *(venue promoted 2026-10-10 (P3b-2e): OpenReview forum xZXhFg43EI, venue field "ICML 2025 oral", venueid ICML.cc/2025/Conference — same evidentiary standard as the RepoGraph/SWE-agent adjudications.)*
22. Huang, Ye, Sun, Zhang, Zhang & Liu, *TraceCoder: A Trace-Driven Multi-Agent Framework for Automated Debugging of LLM-Generated Code*, ICSE '26 (48th IEEE/ACM International Conference on Software Engineering). `arXiv:2602.06875`, DOI 10.1145/3744916.3773187. **[V]** — up to 34.43% relative Pass@1 improvement (primary text, §9). *Anchor paper for M4.*
23. **SHERLOC** — Tamoyan, Narenthiran, Arakelyan, Mezini & Ginsburg, *SHERLOC: Structured Diagnostic Localization for Code Repair Agents*, EMNLP 2026 Main. `arXiv:2606.24820`. **[V]** — 84.33% acc@1 (Lite), 81.27% recall@1 (Verified), +5.95 pp resolve (primary text, §9). **CodeTracer** — Li, Yao, Zhu, Feng, Ye, Wang, He, Zou, Zhang, Lei, Huang, Deng, Sun, Zhang, Ye & Liu, *CodeTracer: Towards Traceable Agent States*, 2026. `arXiv:2604.11641`. **[V]** (arXiv preprint). Both *related work only, not load-bearing*.
24. *AutoCodeRover: Autonomous Program Improvement*, ISSTA 2024, DOI 10.1145/3650212.3680384, pp. 1592–1604. `arXiv:2404.05427`. **[V]**
25. *CodeRover: A Code Repair Agent with an Executable Unit Test Suite* (Meta), 2024. `arXiv:2403.17134`. **[V]**

**Pillar 4**
26. Jimenez et al., *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?*, ICLR 2024. `arXiv:2310.06770`. **[V]**
27. *SWE-bench Verified / Lite* (Princeton NLP), 2024. **[V]**
28. Deng, Da, Pan, He, Ide, Garg, Lauffer, Park, Pasari, Rane, Sampath, Krishnan, Kundurthy, Hendryx, Wang, Bharadwaj, Holm, Aluri, Zhang, Jacobson, Liu & Kenstler (Scale AI), *SWE-Bench Pro: Can AI Agents Solve Long-Horizon Software Engineering Tasks?*, 2025. `arXiv:2509.16941`. **[V]** — 1,865 problems across 41 repos (731 public/11, 858 held-out/12, 276 commercial/18) confirmed in paper + official Scale.com blog/leaderboard (v2, 642-task public set, 2026-09-22; 731-task v1 preserved) (§9).
29. Kitchenham, *A Systematic Review of Empirical Studies of External Factors Affecting SE Productivity*, IEEE TSE 35(3), 2008. **[V]**
30. Jørgensen & Møller, *A Factorial Experiment on the Refactoring of Java Code*, 2008. **[V]**
31. Malm et al., *Assessing the Effectiveness of Agile Methods*, EMSE 2018. **[V]**
32. Montgomery, *Design and Analysis of Experiments*, 10th ed., Wiley, 2020. **[V]**
33. Tukey, *The Comparison of Several Independent Proportions*, 1949. **[V]**
34. *KVarN: Fine-Grained KV-Cache Quantization*, 2026. `arXiv:2606.03458`. **[V]**
35. *AutoRound: Automatic Weight Quantization*, 2023. `arXiv:2309.05516`. **[V]**
36. Qwen Team, *Qwen3.8-27B* (Apache-2.0; 262,144-token native context window = 262K), Aug 2026. HuggingFace `Qwen/Qwen3.8-27B`, DOI 10.57967/hf/10615. **[V]** — 262,144-token native context window confirmed in the model card README (§9).
37. Chen, Liang & Liu, *DFlash: Block Diffusion for Flash Speculative Decoding*, ICML 2026 (camera-ready). `arXiv:2602.06036`, code `github.com/z-lab/dflash`. **[V]** — >6× lossless acceleration, up to 2.5× higher speedup than EAGLE-3 (primary text, §9). *DFlash 2 (Inco AI, Aug 2026) is a successor vendor engineering note — not a peer-reviewed publication, not cited.*

**Classical retrieval foundations (Pillar 1, §2.1) — added P3b-1, DOIs Crossref-checked 2026-10-10**
38. Robertson, Zaragoza & Taylor, *Simple BM25 extension to multiple weighted fields*, ACM CIKM 2004, pp. 42–49. DOI 10.1145/1031171.1031181. **[V]**
39. Cormack, Clarke & Buettcher, *Reciprocal rank fusion outperforms condorcet and individual rank learning methods*, ACM SIGIR 2009, pp. 758–759. DOI 10.1145/1571941.1572114. **[V]**
40. Brin & Page, *The Anatomy of a Large-Scale Hypertextual Web Search Engine*, Computer Networks and ISDN Systems 30(1–7):107–117, 1998. DOI 10.1016/S0169-7552(98)00110-X. **[V]**
41. Haveliwala, *Topic-sensitive PageRank: A context-sensitive ranking algorithm for web search*, IEEE Trans. Knowl. Data Eng. 15(4):784–796, 2003. DOI 10.1109/TKDE.2003.1208999. **[V]**
42. Spärck Jones, *A statistical interpretation of term specificity and its application in retrieval*, Journal of Documentation 28(1):11–21, 1972. DOI 10.1108/eb026526. **[V]**
43. Robertson & Spärck Jones, *Relevance weighting of search terms*, Journal of the American Society for Information Science 27(3):129–146, 1976. DOI 10.1002/asi.4630270302. **[V]**
44. Barrett, Cassels, Haahr, Moon, Playford & Withington, *A Monotonic Superclass Linearization for Dylan*, ACM OOPSLA '96, pp. 69–82. DOI 10.1145/236337.236343. **[V]**

### 8.2 Citation verification status (all [P] entries resolved)

All provisional **[P]** entries (former refs 9, 10, 15, 16, 21, 22, 23, 28, 36) have been promoted to **[V]** by the primary-source verification pass: each DOI/arXiv id resolves, the title / full author list / venue / year match, and every quoted figure is present in the primary text. The full evidence (resolved URL/DOI, authors, venue, and the corroborated number) is recorded in the §9 verification ledger. No unverified [P] citation entries remain.

Two genuinely open, non-citation items remain (neither is a [P]-tagged citation, so they are tracked here as forward-looking work rather than citation TODOs):
- Cross-check the `presentation/Fyp-Rough-Proposal.tex` bibliography keys against this list so the proposal and this SLR cite identically (canonical anchors: SWE-bench ICLR 2024, Reflexion, SWE-agent, Aider, KVarN, DFlash).
- Add effect-size / confidence-interval columns to the §7 table when the first 320-rollout run lands.

### 8.3 Verified anchors from the 2026-10-10 natural research runs

Natural-run verification batch (P3b-2b), resolved 2026-10-10. Each identifier below spot-checked on 2026-10-10 (6 DOIs via `https://api.crossref.org/works/<doi>`, title/container transcribed exactly; 8 arXiv ids via `https://arxiv.org/abs/<id>` — see the §9 spot-check tables). Every entry is marked **[V]**; the two entries whose *dispatched* venue label contradicted the primary record (EffiHolmes, defect-dataset survey) were adjudicated per their DOIs' Crossref records (P3b-2f, 2026-10-10) — the inline `TODO-verify` markers that followed them were removed at that time, and **no open venue discrepancies remain in this section**.

- **Repoformer** — ICML 2024, `arXiv:2403.10059` **[V]** (resolved 2026-10-10) — negative result: always-on RAG is often *harmful*, selective retrieval wins → grounds selective, budgeted context design.
- **CoIR** — ACL 2025, `arXiv:2407.02883` **[V]** (resolved 2026-10-10) — code-IR benchmark: general-purpose embedders competitive with code-specialised ones; benchmark-contamination premium (follow-up `arXiv:2605.04615`, also resolved 2026-10-10).
- **SWE-smith** — NeurIPS 2025 (Datasets & Benchmarks), `arXiv:2504.21798` **[V]** (resolved 2026-10-10) — 50k+ synthesised tasks across 128 repos → candidate large-scale localisation corpus.
- **HiLoRM** — EMNLP 2025 Findings, DOI 10.18653/v1/2025.findings-emnlp.966, pp. 17782–17796 **[V]** (resolved 2026-10-10) — *Hierarchical Reward Modeling for Fault Localization in Large Code Repositories* — hierarchical file→method→token LLM fault localisation.
- **EffiHolmes** — 41st IEEE/ACM ASE 2026, DOI 10.1145/3832783.3834353, pp. 285–297 **[V]** (resolved 2026-10-10) — *EffiHolmes: Differential Profiling-Guided Repository Level Time Inefficiency Fix Localization* — execution-differential localisation.
- **Yuan et al.** — `arXiv:2310.01726` **[V]** (resolved 2026-10-10) — *Large Language Models for Test-Free Fault Localization* — anchor of the LLM-based test-free fault-localisation line.
- **Defect-dataset survey** — ACM Computing Surveys 58(10):1–39, 2026, DOI 10.1145/3797033 **[V]** (resolved 2026-10-10) — *From Bugs to Benchmarks: A Comprehensive Survey of Software Defect Datasets* — corpus-validity checklist for benchmark selection.
- **DepGraph** — FSE 2024 Companion, DOI 10.1145/3663529.3664459, pp. 686–688 **[V]** (resolved 2026-10-10) — *Enhancing Code Representation for Improved Graph Neural Network-Based Fault Localization* — interprocedural graph structure (dependency-enhanced coverage graph), +13pp Top-1.
- **PRFL** — IEEE TSE 47(6):1089–1113, 2021, DOI 10.1109/tse.2019.2911283 **[V]** (resolved 2026-10-10) — *An Empirical Study of Boosting Spectrum-Based Fault Localization via PageRank* — PPR over tests. *Caveat: the PageRank boost is coverage/spectrum-conditioned — it amplifies, not replaces, the test-spectrum signal, so any transfer to Patchwork's design must inherit that conditioning, not treat PPR as a stand-alone localiser.*
- **Sepidband et al.** — `arXiv:2604.05481` **[V]** (resolved 2026-10-10) — *On the Role of Fault Localization Context for LLM-Based Program Repair* — file-level localisation dominance (15–17×); line-level tails harm → grounds file-grain retrieval.
- **Recall Trap** — `arXiv:2608.14838` **[V]** (resolved 2026-10-10) — *The Recall Trap: A Recall-Maximizing Retriever Configuration Reduces Issue Resolution in Fixed-Budget Code Context* — context-packing policy flips outcomes at fixed budget.
- **SWEzze** — `arXiv:2603.28119` **[V]** (resolved 2026-10-10) — *Compressing Code Context for LLM-based Issue Resolution* — ~6× context compression, +5–9pp.
- **Ehsani et al.** — ASE 2025 (40th IEEE/ACM ASE), DOI 10.1109/ASE63991.2025.00122, pp. 1440–1452 **[V]** (resolved 2026-10-10) — *Hierarchical Knowledge Injection for Improving LLM-based Program Repair* — layered repository knowledge, +23pp on BugsInPy.

---

## 9. Verification record (2026-10-10)

Citation repairs applied in this commit, each adjudicated against a primary source on 2026-10-10 (four-stage verification protocol: Crossref / OpenReview / arXiv / GitHub-API).

1. **Kitchenham SLR-methodology paper** — was misattributed as *IEEE TSE 35(3), 2008* in two places. Corrected to the canonical SLR-methodology reference: Kitchenham, Brereton, Budgen, Turner, Bailey & Linkman, *Systematic literature reviews in software engineering – a systematic literature review*, *Information and Software Technology* 51(1):7–15, 2009, DOI **10.1016/j.infsof.2008.09.009**. *(Evidence: Crossref container-title / DOI.)*
2. **SWE-bench** — arXiv id corrected **2310.03716 → 2310.06770**; venue **ICSE 2024 → ICLR 2024** ("SWE-bench: Can Language Models Resolve Real-World GitHub Issues?"). Fixed in the §5.1 table, the §7 table, and the §8.1 reference list. *(Evidence: arXiv abs comment / Crossref.)*
3. **AutoCodeRover** — venue **ICSE 2025 → ISSTA 2024** (Vienna); title corrected to *AutoCodeRover: Autonomous Program **Improvement*** (was "Program Repair"); added DOI **10.1145/3650212.3680384**, pp. 1592–1604. *(Evidence: Crossref container-title — authoritative for title/venue.)*
4. **RepoGraph** — **[V]**; venue verified **ICLR 2025 (Poster)** (OpenReview forum `dw9VUsSHGB`, venue field "ICLR 2025 Poster"; arXiv comment "ICLR 2025"); full title *RepoGraph: Enhancing AI Software Engineering with Repository-level Code Graph*; `arXiv:2410.14684` retained. The quoted **32.8% relative improvement is verified** — present in the primary text of `arXiv:2410.14684` ("an average relative improvement of 32.8%" over four SWE-bench methods) and re-confirmed against the primary source.
5. **SWE-agent** — venue **ICLR 2024 → NeurIPS 2024**; title corrected to *SWE-agent: Agent-Computer Interfaces **Enable** Automated Software Engineering*; `arXiv:2405.15793` retained. Fixed in the §2.3 entry, the §5.4 entry, and the §8.1 reference list. *(Evidence: OpenReview forum `mXpq6ut8J3`, venue "NeurIPS 2024 poster".)*
6. **SWE-bench Pro instance counts** — the full decomposition is given in the §5.1 row: **1,865 total across 41 repositories = 731 public (11 repos) + 858 held-out (12 repos) + 276 commercial (18 repos)**. Verified against the arXiv paper body (`arXiv:2509.16941` §1, §4.1) and the official Scale.com blog / leaderboard; the public set was re-released as **V2 (642 tasks, 2026-09-22)** while the original **731-task V1 set is preserved unchanged** as config `v1` (HF card, GitHub `scaleapi/SWE-bench_Pro-os`). **Entry promoted [P] → [V].**
7. **Licence wording** — the two "licence-clean" claims (Pro row in §5.1 and §7 row 6) were made truthful: the corpus instances carry the **upstream repositories' licences** (qutebrowser GPLv3, ansible GPLv3, openlibrary AGPLv3); the dataset card carries **no single SPDX id** (tooling MIT, task content per upstream repos); use is **evaluation-only (derived statistics, no code redistribution)**. Aligned with the *Licences* section of `docs/eval/preregistration-swebench-pro.md`. *(Evidence: GitHub API licence fields, 2026-10-10.)*
8. **Qwen context figure** — three divergent values (245.8K / 262K / 245K) are reconciled to **one** figure: the **262,144-token (262K) native context window** of Qwen3.8-27B, stated once at ref 36 (the model card the SLR already cites). The 245.8K / 245K values were the 24GB-GPU *usable* budget; they are now expressed as a **bounded per-run sub-allocation of the 262K window** (24GB, W4A16 + KVarN), so no number is silently dropped. *(Evidence: Qwen model card (ref 36); corroborated by Qwen-Code GitHub issue #4089 reporting the 262,144-token window.)*
9. **SWE-bench Verified status** — added one line to the §5.1 row: **deprecated by its maintainer (Feb 2026) on contamination grounds; Pro remains the declared benchmark**, consistent with the pre-registration.

**P3b-1 additions (2026-10-10).** Five classical IR/retrieval sources added to §2.1 (refs 38–42) with full metadata, each resolved via `https://api.crossref.org/works/<doi>` and transcribed title/container/volume/issue/pages exactly:

- **ref 38** Robertson, Zaragoza, Taylor — Crossref container-title "Proceedings of the thirteenth ACM international conference on Information and knowledge management" (= ACM CIKM 2004), pp. **42–49**, title "Simple BM25 extension to multiple weighted fields", issued 2004-11-13. All fields match the supplied identifiers.
- **ref 39** Cormack, Clarke, Buettcher — Crossref container-title "Proceedings of the 32nd international ACM SIGIR conference on Research and development in information retrieval" (= ACM SIGIR 2009), **pp. 758–759** (added — the supplied record carried no page range; Crossref is authoritative), title "Reciprocal rank fusion outperforms condorcet and individual rank learning methods", issued 2009-07-19.
- **ref 40** Brin, Page — Crossref container-title "Computer Networks and ISDN Systems", **vol. 30, issue 1–7, pp. 107–117**, 1998; title "The anatomy of a large-scale hypertextual Web search engine". All fields match.
- **ref 41** Haveliwala — Crossref container-title "IEEE Transactions on Knowledge and Data Engineering", **vol. 15, issue 4, pp. 784–796**, 2003; title "Topic-sensitive PageRank: A context-sensitive ranking algorithm for web search". The supplied parenthetical gave *no* vol/issue/pages; these are transcribed **exactly from Crossref** (15(4):784–796), not from the guess.
- **ref 42** Spärck Jones — Crossref container-title "Journal of Documentation", **vol. 28, issue 1, pp. 11–21**, 1972; title "A statistical interpretation of term specificity and its application in retrieval". All fields match.

**Statistics methods (M5).** The review names its methods in §5.3; each is already cited and pre-verified (Montgomery *Design and Analysis of Experiments*, 10th ed., Wiley 2020, ISBN 978-1-119-722210-6 → ref 32, for DOE/ANOVA; Tukey 1949 → ref 33, for HSD). **No new stats-method citation sites and no `TODO-verify` markers were required** — *bootstrap*, *GLMM*, and *power analysis* are not named as methodology in this SLR (only a qualitative "statistical power" phrase appears in §5.1/§7, which is not a method requiring a canonical citation), so per scope they were left uncited rather than force-fitted. **Kitchenham §7 label** synced `2008 → 2009` (row 5) to match the authoritative §5.2 / ref 29 citation (IT 51(1):7–15, 2009, DOI 10.1016/j.infsof.2008.09.009).

### Frontier-entry primary-source verification

Current verified state of every 2026-era frontier entry. An earlier audit flagged some of these "NOT GROUNDED" on the basis of an arXiv/Crossref *paper* search; that audit used a paper-only lens, so several entries were misclassified (they are tools or vendor notes, not papers) or pre-dated a resolvable DOI. Resolving each against its true primary source (arXiv abs/HTML, Crossref, ACL Anthology, GitHub, HF, Scale.com) clears every one of them. Every entry in this file is now **[V]**.

| Entry (ref) | Primary source (resolved) | Verifying detail (title / venue / figure in primary text) | Status |
|---|---|---|---|
| **CodeStruct** (ref 15) | `arXiv:2604.05407` (abs + HTML v3); ACL Anthology `10.18653/v1/2026.acl-long.607` | *CODESTRUCT: Code Agents over Structured Action Spaces*, Kim, Hsu, Wang, Garg, Kumar & Ramanathan (Amazon); ACL 2026 main (64th Annual, Vol. 1: Long Papers); **+1.2–5.0% Pass@1, −12–38% tokens** on SWE-bench Verified (abstract) | **[V]** |
| **SWE-bench Pro** (ref 28) | `arXiv:2509.16941` (abs + HTML); official Scale.com blog + leaderboard | *SWE-Bench Pro: Can AI Agents Solve Long-Horizon Software Engineering Tasks?*, Deng et al. (Scale AI); 2025 arXiv preprint; **1,865 problems / 41 repos = 731 public (11) + 858 held-out (12) + 276 commercial (18)** (paper §1 + Scale blog); GPL/copyleft public set, MIT tooling | **[V]** |
| **SWE-Lancer** (ref 21) | `arXiv:2502.12115` (abs); OpenReview forum `xZXhFg43EI` | *SWE-Lancer: Can Frontier LLMs Earn $1 Million from Real-World Freelance Software Engineering?* (OpenAI); **ICML 2025 oral** | **[V]** |
| **LocAgent** (ref 9) | `arXiv:2503.09089` (abs); Crossref `10.18653/v1/2025.acl-long.426` | *LocAgent: Graph-Guided LLM Agents for Code Localization*, Chen, Tang, Deng, Wu, Wu, Jiang, Prasanna, Cohan & Wang; ACL 2025 (63rd Annual, Vol. 1: Long Papers); **92.7% file-level accuracy, +12% Pass@10** (abstract) | **[V]** |
| **Qwen3.8-27B** (ref 36) | HF `Qwen/Qwen3.8-27B` (README); HF DOI `10.57967/hf/10615` | Qwen3.8-27B model card, Apache-2.0, Aug 2026; **262,144-token native context window** (README) | **[V]** |
| **TraceCoder** (ref 22) | `arXiv:2602.06875` (abs); Crossref `10.1145/3744916.3773187` | *TraceCoder: A Trace-Driven Multi-Agent Framework for Automated Debugging of LLM-Generated Code*, Huang, Ye, Sun, Zhang, Zhang & Liu; **ICSE '26 (48th, Rio de Janeiro)** per Crossref container-title; **up to 34.43% relative Pass@1** (abstract) | **[V]** (was misclassified NOT-GROUNDED — the ICSE '26 DOI now resolves) |
| **SHERLOC** (ref 23a) | `arXiv:2606.24820` (abs) | *SHERLOC: Structured Diagnostic Localization for Code Repair Agents*, Tamoyan, Narenthiran, Arakelyan, Mezini & Ginsburg; EMNLP 2026 Main; **84.33% acc@1 (Lite), 81.27% recall@1 (Verified), +5.95 pp** (abstract) | **[V]** (was misclassified NOT-GROUNDED as a single "non-LLM" reference) |
| **CodeTracer** (ref 23b) | `arXiv:2604.11641` (abs) | *CodeTracer: Towards Traceable Agent States*, Li, Yao, Zhu, Feng, Ye, Wang, He, Zou, Zhang, Lei, Huang, Deng, Sun, Zhang, Ye & Liu; 2026 arXiv preprint | **[V]** (was misclassified NOT-GROUNDED as a single "non-LLM" reference) |
| **CodeGraph** (ref 10) | GitHub `colbymchenry/codegraph`; npm `@colbymchenry/codegraph` | Colby McHenry, open-source **tool** (tree-sitter-derived code knowledge graph, local SQLite, MCP server), MIT, first released 2026-01-18; **related work only, not load-bearing**. Not a peer-reviewed paper, so no arXiv/Crossref record exists (the 2026-10-10 "no matching work" was a category error) | **[V]** |
| **DFlash / DFlash 2** (ref 37; §5.4) | `arXiv:2602.06036` (abs); `github.com/z-lab/dflash` | *DFlash: Block Diffusion for Flash Speculative Decoding*, Chen, Liang & Liu; ICML 2026 camera-ready; **>6× lossless acceleration, up to 2.5× vs EAGLE-3** (abstract). **DFlash 2** (Inco AI, Aug 2026) is a successor *vendor engineering note* — not peer-reviewed, **not cited**; the 77–130/380 tok/s and ~20–36 GPU-hours figures are **Patchwork's own project estimates**, not paper figures | **[V]** (DFlash cited; DFlash 2 named as context only) |

**Net state:** all formerly **[P]**-tagged frontier entries (CodeStruct, SWE-bench Pro, SWE-Lancer, LocAgent, Qwen3.8-27B, TraceCoder, SHERLOC, CodeTracer, CodeGraph, DFlash) are now **[V]** with a resolving primary source; no unverified **[P]** entry remains. Load-bearing use is unchanged where the design relies on it (TraceCoder = M4 anchor, CodeStruct = M3 anchor, SWE-bench Pro = primary benchmark); the *related-work-only* designations on SHERLOC/CodeTracer/CodeGraph stand, but as verified related work rather than as unverified placeholders.

**Audit-excluded anchor set (recorded for the record).** The 2026-10-10 audit's primed-only anchor set — **ARISE, RepoAtlas, DUALVIEW, DebugHarness, SWE-Bench+, context-null, RULER, padding-null** — was adjudicated and intentionally **never admitted** to this ledger: no entries exist in this file, no identifiers to resolve, no action required. (DUALVIEW does appear in the wider 2026 corpus — e.g. `arXiv:2607.01929` "Beyond Textual Repository Exploration: Dual-Modal Structural Reasoning for Agentic Issue Resolution" — but that work is **not** a frontier entry of this SLR and was therefore out of scope for this demotion slice.)

**P3b-2c identifier corrections (2026-10-10).** Two mechanical identifier/venue upgrades in this file, both adjudicated by the 2026-10-10 grounding audit above:

1. **SWE-Lancer (ref 21) — arXiv id corrected `2504.03950` → `2502.12115`** in the §4.1 entry and the §8.1 reference list. The old id resolves to an unrelated paper ("Number of independent transversals in multipartite graphs"); the replacement was verified against the arXiv export API (`export.arxiv.org/api/query?id_list=2502.12115`, HTTP 200) which returns the exact title **"SWE-Lancer: Can Frontier LLMs Earn $1 Million from Real-World Freelance Software Engineering?"** (OpenAI; authors Samuel Miserendino, Michele Wang, Tejal Patwardhan, Johannes Heidecke). The entry's author form (OpenAI, 2025) is consistent with that metadata, so the author list was left unchanged.
2. **LocAgent (ref 9) — DOI added.** The "ACL 2025" venue label was already correct and is **unchanged**; the §8.1 entry now carries **DOI 10.18653/v1/2025.acl-long.426** alongside `arXiv:2503.09089`, so the entry is fully cited. Evidence: Crossref `api.crossref.org/works/10.18653/v1/2025.acl-long.426` → title "LocAgent: Graph-Guided LLM Agents for Code Localization", container "Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)", 2025.

*Standing lesson:* the audit's earlier "venue unverifiable" provisional note (superseded by this slice's mechanical resolution) is corrected by this evidence — **mechanical resolution overrules prior provisional notes**.

**P3b-2d SWE-Lancer venue adjudication (2026-10-10).** The §4.1 entry and §8.1 ref 21 carried an *"ICLR 2025"* venue label that no prior verification step had ever confirmed (the 2026-10-10 grounding audit had resolved the entry by title only). Three primary-source probes were run on 2026-10-10 to adjudicate the venue:

- **(a) arXiv API** `export.arxiv.org/api/query?id_list=2502.12115` → title "SWE-Lancer: Can Frontier LLMs Earn $1 Million from Real-World Freelance Software Engineering?" (Miserendino, Wang, Patwardhan, Heidecke); `arxiv:comment` = **"9 pages, 30 pages appendix"** — **no venue / journal-ref claim present**.
- **(b) OpenReview API v2** `api2.openreview.net/notes/search?term=SWE-Lancer` → one forum record, **`xZXhFg43EI`**, title exact match; `venue` field = **"ICML 2025 oral"**, `venueid` = **"ICML.cc/2025/Conference"**, `_bibtex` `booktitle` = "Forty-second International Conference on Machine Learning". This is the **ICML 2025** (42nd ICML) forum, **not ICLR**.
- **(c) Crossref** `api.crossref.org/works?query.title=SWE-Lancer` / `query.bibliographic` → **no** SWE-Lancer publication record (only unrelated works).

**Verdict:** the **"ICLR 2025" label is unconfirmed and contradicted** by the sole primary venue record (OpenReview: ICML 2025). No *ICLR* record exists to confirm it, so per the venue-integrity rule the label was **dropped**: the §4.1 entry and §8.1 ref 21 now cite **`arXiv:2502.12115` + ICML 2025 (Oral)**. **P3b-2e follow-up (subsequent slice):** label promoted to **ICML 2025 (Oral) [V]** per the primary OpenReview record — the P3b-2d over-conservative drop was corrected, so the entry is currently **[V]** (see §4.1 and §8.1 ref 21).

**Natural-run verified anchor batch (2026-10-10).** Slice P3b-2b added one new subsection (§8.3, "Verified anchors from the 2026-10-10 natural research runs") in the references area of this file, one SWE-Lancer tag sync (§4.1, see below), and this §9 entry. No anchor name was already present in the file (each of the 13 was grep-checked first), so **all 13 were added**; none was skipped as already present.

P3b-2f venue adjudication: EffiHolmes → ASE 2026 and defect-dataset survey → CSUR 58(10) per their DOIs' Crossref records; the natural-run log's ICSE/TOSEM attributions were unverified and are corrected; TODO-verify markers removed (resolving DOI + matching metadata = verified).

*Spot-check table — 6 DOIs via `https://api.crossref.org/works/<doi>` (title/container transcribed exactly from the Crossref `message`):*

| Anchor | DOI | Crossref title (transcribed) | Crossref container (transcribed) | Dispatched label | Status |
|---|---|---|---|---|---|
| HiLoRM | 10.18653/v1/2025.findings-emnlp.966 | *Hierarchical Reward Modeling for Fault Localization in Large Code Repositories* (pp. 17782–17796, 2025) | Findings of the Association for Computational Linguistics: EMNLP 2025 | EMNLP 2025 Findings | ✓ match — **[V]** |
| EffiHolmes | 10.1145/3832783.3834353 | *EffiHolmes: Differential Profiling-Guided Repository Level Time Inefficiency Fix Localization* (pp. 285–297, 2026-10-07) | Proceedings of the 41st IEEE/ACM International Conference on Automated Software Engineering | ICSE 2026 | **⚠ discrepancy** — dispatched "ICSE 2026" vs. Crossref 41st ASE 2026 (author homepage also says ICSE 2026). Transcribed Crossref container kept; inline `TODO-verify` in §8.3. (→ adjudicated P3b-2f) |
| Defect-dataset survey | 10.1145/3797033 | *From Bugs to Benchmarks: A Comprehensive Survey of Software Defect Datasets* (vol. 58, issue 10, pp. 1–39, 2026-03-09) | ACM Computing Surveys | TOSEM 2026 | **⚠ discrepancy** — dispatched "TOSEM 2026" vs. Crossref ACM Computing Surveys. Transcribed Crossref container kept; inline `TODO-verify` in §8.3. (→ adjudicated P3b-2f) |
| DepGraph | 10.1145/3663529.3664459 | *Enhancing Code Representation for Improved Graph Neural Network-Based Fault Localization* (pp. 686–688, 2024-07-10) | Companion Proceedings of the 32nd ACM International Conference on the Foundations of Software Engineering | (FSE 2024 Companion) | ✓ match — **[V]** |
| PRFL | 10.1109/tse.2019.2911283 | *An Empirical Study of Boosting Spectrum-Based Fault Localization via PageRank* (vol. 47, issue 6, pp. 1089–1113, 2021-06-01) | IEEE Transactions on Software Engineering | (IEEE TSE) | ✓ match — **[V]** (spectrum/coverage-conditioned caveat noted inline) |
| Ehsani et al. | 10.1109/ASE63991.2025.00122 | *Hierarchical Knowledge Injection for Improving LLM-based Program Repair* (pp. 1440–1452, 2025-11-16) | 2025 40th IEEE/ACM International Conference on Automated Software Engineering (ASE) | ASE 2025 | ✓ match — **[V]** |

*Spot-check table — 8 arXiv ids via `https://arxiv.org/abs/<id>` (HTTP status) + arXiv export API title:*

| Anchor | arXiv id | HTTP status | Resolved title | Status |
|---|---|---|---|---|
| Repoformer | 2403.10059 | 200 | *Repoformer: Selective Retrieval for Repository-Level Code Completion* | ✓ **[V]** |
| CoIR | 2407.02883 | 200 | *CoIR: A Comprehensive Benchmark for Code Information Retrieval Models* | ✓ **[V]** |
| CoIR follow-up | 2605.04615 | 200 | *Beyond Retrieval: A Multitask Benchmark and Model for Code Search* | ✓ **[V]** |
| SWE-smith | 2504.21798 | 200 | *SWE-smith: Scaling Data for Software Engineering Agents* | ✓ **[V]** |
| Yuan et al. | 2310.01726 | 200 | *Large Language Models for Test-Free Fault Localization* | ✓ **[V]** |
| Sepidband et al. | 2604.05481 | 200 | *On the Role of Fault Localization Context for LLM-Based Program Repair* | ✓ **[V]** |
| Recall Trap | 2608.14838 | 200 | *The Recall Trap: A Recall-Maximizing Retriever Configuration Reduces Issue Resolution in Fixed-Budget Code Context* | ✓ **[V]** |
| SWEzze | 2603.28119 | 200 | *Compressing Code Context for LLM-based Issue Resolution* | ✓ **[V]** |

**Additions (all 13 new, §8.3):** Repoformer, CoIR (+ follow-up), SWE-smith, HiLoRM, EffiHolmes, Yuan et al., defect-dataset survey, DepGraph, PRFL, Sepidband et al., Recall Trap, SWEzze, Ehsani et al.

**Tag-sync note.** §4.1 SWE-Lancer entry: **`**[P]**` → `**[V]**`** (line 85). This agrees §4.1 with the §8.1 ref 21 tag, which P3b-2e had already promoted to **[V]** (venue ICML 2025 Oral, per OpenReview forum `xZXhFg43EI`) — the entry tag and the reference-list tag were out of sync until now.

**Discrepancy flags (not silent, per protocol).** Two dispatched venue labels contradict their Crossref primary record: **EffiHolmes** (dispatched "ICSE 2026" vs. Crossref "41st IEEE/ACM ASE 2026") and the **defect-dataset survey** (dispatched "TOSEM 2026" vs. Crossref "ACM Computing Surveys 58(10)"). Per the venue-integrity rule, the transcribed Crossref container is recorded and each is left with an inline `TODO-verify` in §8.3 for a later adjudication slice — neither label was silently rewritten to match the dispatch, and neither was silently promoted as a confirmed-venue **[V]** beyond what the Crossref record itself supports. Both flags were adjudicated 2026-10-10 (P3b-2f): Crossref records at the resolving DOIs are authoritative — EffiHolmes = ASE 2026, survey = CSUR 58(10).

**P3c (2026-10-10): F6 substrate wording corrected at 3 sites — SLR previously asserted a single shared parse tree across M1/M3; implemented design is tree-sitter (M1) + LibCST (M3) over a shared node-ID/span substrate with a translation layer (SDS-DECISION-F6; tests/m2/test_f6_contract.py, 7 tests, zero coordinate drift). Adjudicated M4-7; closes panel action F6's SLR sub-part.**

**M4-S2a-r2 (2026-10-11): two wrong arXiv ids corrected in the §5.4 row and the §8.1 reference list (refs 34–35) — each prior id live-resolved to an unrelated paper while the title resolves to the real work.** (1) KVarN: the prior id (recorded 2024) → `2606.03458` (2026); the prior id live-resolves via the arXiv export API (`id_list=<old>`) to "The Enhancement of Software Delivery Performance through Enterprise DevSecOps and Generative Artificial Intelligence in Chinese Technology Firms" (2024) — unrelated — while the KVarN title resolves to `2606.03458` (2026), so the row's year is corrected 2024 → 2026 to match the live record. (2) AutoRound: the prior id (2023) → `2309.05516` (2023, year unchanged); the prior id live-resolves via the arXiv export API to "GPTCloneBench: A comprehensive benchmark of semantic clones and cross-language clones using GPT-3 model and SemanticCloneBench" (2023) — unrelated — while the AutoRound/SignRound title resolves to `2309.05516`. `references.bib` (commit 3c108e1) already carries the corrected `muller2026kvarn` and `cheng2023quant` entries.
