# RepoGraph — Exact Technical Specification (from the Primary Paper)

> **Source of record**: Ouyang, S.; Yu, W.; Ma, K.; Xiao, Z.; Zhang, Z.; Jia, M.; Han, J.; Zhang, H.; Yu, D. — *RepoGraph: Enhancing AI Software Engineering with Repository-level Code Graph*. arXiv:2410.14684v2 [cs.SE] (18 Mar 2025); ICLR 2025 (Poster). Code: https://github.com/ozyyshr/RepoGraph
>
> This document records the **exact construction and utility mechanics** as stated in Sections 3.1, 3.2, 5.2, and Appendix B of the primary paper. All statements below are quoted or close-paraphrased from the paper's body. It is the authoritative reference for Patchwork's M1–M2 baseline fidelity; deviations between Patchwork's implementation and this spec must be explicitly noted where they occur.

---

## 1. System Role and I/O Contract

- **Role**: a *plug-in module* that "manages a repository-level structure" and "serves as a repository-wide navigation" for existing AI software-engineering frameworks. It is not a framework itself — it is appended to both **procedural** (e.g., Agentless) and **agent-based** (e.g., SWE-agent, OpenHands) baselines. (§1, §3)
- **Input**: a code repository — "a collection of its folders and files". (§3.1)
- **Output**: a structured directed graph $\mathcal{G} = (\mathcal{V}, \mathcal{E})$, used at retrieval time to answer per-search-term subgraph queries. (§3.1, §3.2)
- **Goal**: "tracing back to the root cause of the current issue and gathering dependent code context to help solve the problem." (§3.1)

## 2. Graph Representation

The graph is built from **code lines** as fundamental building units:

- **Nodes** ($\mathcal{V}$): each node is **one line of code**. Node attributes include metadata such as `line_number`, `file_name`, `directory`. Each line is classified as one of two node types:
  - **definition (`def`)** — the line where a function, class, or variable is *initially defined*;
  - **reference (`ref`)** — a code line where that entity is *referenced or invoked* elsewhere; "similar to soft links to `def` nodes" and includes other variations of method invocation.
- **Edges** ($\mathcal{E}$): dependency relations between code lines. Per Figure 2's caption, the edge types are **"invoke" and "contain" relations**. (§3.1, Figure 2)
- **Scale (reported)**: across the SWE-bench dataset, the average RepoGraph has **1,419.3 nodes and 26,392.1 edges** per repository. (§5.2, Table 4)

> **Note on edge types**: the paper's main text (§3.1) describes edges generically as "the dependencies in between" code lines and the Figure 2 caption names them `invoke` and `contain`. The released implementation (github.com/ozyyshr/RepoGraph) encodes definition–reference links derived from tree-sitter captures; verify against the implementation repo before asserting additional edge categories (e.g., `import`, `inherit`) — those are **not** claimed in the paper text itself.

## 3. Construction Pipeline (3 steps, §3.1)

### Step 1 — Code line parsing
1. **Top-down traversal** of the repository to enumerate candidate code files.
2. **File-extension filtering**: retain only relevant code suffixes (e.g., `.py`); exclude noisy/irrelevant types (e.g., `.git`, `requirements.txt`).
3. **AST parsing with tree-sitter** (`tree-sitter-languages`, https://pypi.org/project/tree-sitter-languages/). The AST provides the tree representation of syntactic structure, used to (a) identify definitions (functions, classes, variables, types) and (b) track where those definitions are *used/referenced* elsewhere. Paper's example: identify `class Model` and its methods (defs) plus the reference `self._validate_input_units()` (ref).
4. **Line-level retention filter**: after processing each line, "selectively retain lines that involve function calls and dependency relations, discarding extraneous information." Focus is on **functions and classes**; "individual variables, which tend to be redundant and less relevant," are excluded.

### Step 2 — Project-dependent relation filtering
Many parsed relations are **repository-independent** and are filtered out. Two categories:

1. **Global relations** — calls to Python **standard and built-in** functions/classes (e.g., `len`, `list`, `tuple`). Excluded against "a comprehensive list of methods from standard and built-in libraries … empirically constructed by gathering methods of the `builtins` library and default methods such as 'list' and 'tuple'." Paper's example: `inputs = len(input)` is excluded because `len` is a built-in.
2. **Local relations** — calls introduced by **third-party libraries** to the current file. Detected by **parsing `import` statements** in the code and excluding the imported symbols' methods accordingly.

(Detailed illustration: paper Figure 11.)

### Step 3 — Graph organization
Assemble the surviving (filtered) def/ref lines into $\mathcal{G} = (\mathcal{V}, \mathcal{E})$ with the node metadata and def/ref typing described in Section 2 above.

## 4. Utility: Query-Time Subgraph Retrieval (§3.2)

- **Query form**: **one search term per retrieval call**. The search term is "the key functions or classes … determined by current states" (e.g., `separability_matrix` in Figure 2(c)); for agent frameworks the agent chooses the search term itself.
- **Retrieval operation**: **$k$-hop ego-graph** retrieval with the search term at the center (citing Hu et al. 2024, ego-graph concept). "The ego-graph … focuses on the immediate relationships around the search term, capturing the relevant dependencies and interactions within the repository."
- **Content granularity**: the retrieved subgraph "explicitly contains information at both the **method** and **line** levels and implicitly expresses the **grouping at the file** level."
- **API surface**: the operation is exposed as a function **`search_repograph()`**.
- **Post-retrieval**: the $k$-hop ego-graph is **flattened** (serialized to text) for integration into the LLM pipeline. (LLM-summarized variant: Appendix B.1.)

### 4.1 Integration with procedural frameworks
- `search_repograph()` is invoked **before both the localization and the editing stage** (two retrievals per task).
- Stage flow (paper's example): retrieve subgraph for the initial search term (`separability_matrix`) for localization → use the localized result (`Model`) as the search term for the editing stage.
- The flattened ego-graph context is **appended to the prompt alongside** the context supplied by the baseline method, "helping the model preserve nuances."

### 4.2 Integration with agent frameworks
- `search_repograph()` is added as **one additional action** in the agent's action space.
- The **agent decides when and with what search term** to call it.
- The returned flattened subgraph is used **as the observation** for the next state.

## 5. Variants and Empirically Selected Configurations (§5.2, Table 4; Appendix B.1)

Two orthogonal axes were ablated: **retrieval hop-count** ($k \in \{1, 2\}$) and **integration mode** (direct flatten vs. LLM summarization).

| Variant | # Nodes (avg) | # Edges (avg) | # Tokens (avg) | Resolve rate (Agentless, SWE-bench) |
|---|---:|---:|---:|---:|
| 1-hop + flatten | 11.6 | 37.1 | 2,310.7 | **29.67%** |
| 1-hop + LLM summarize | 11.6 | 37.1 | 717.5 | 28.33% |
| 2-hop + flatten | 54.5 | 89.9 | 10,505.3 | 26.00% |
| 2-hop + LLM summarize | 54.5 | 89.9 | 1,229.2 | 28.67% |

Empirical findings stated in the paper:

- **Hop-count search was capped at $k = 2$** ("limit our exploration to $k$ values up to 2 due to the extensive context required … and the potential introduction of noise or irrelevant nodes for $k \geq 3$").
- **2-hop + direct flatten is the worst configuration** (26.00%, below baseline) — raw flatten of a larger subgraph floods the context (10.5k tokens avg).
- **LLM summarization** of the ego-graph (prompt in paper Figure 9) "greatly reduces the token count, typically around a thousand," rescuing the 2-hop case (28.67%).
- **For 1-hop, summarization is harmful** (28.33% < 29.67%): the flat 1-hop graph already fits the context window, and summarization causes "inevitable information loss."
- Therefore the paper's **best reported configuration is 1-hop + direct flatten** (29.67% with Agentless).

> **Note for Patchwork**: the paper's retrieval is *ego-graph (BFS hop radius) based*, **not** Personalized PageRank. PageRank-based symbol selection (Aider-style) is a *different* mechanism that Patchwork's M1–M2 generalises from the Aider line; do not conflate the two. The SR ledger's phrase "RepoGraph-style per-query personalisation" (systematic_literature_review_2026.md §2.2) refers to Patchwork's own extension, not to RepoGraph's published method.

## 6. Reported Outcomes (context for fidelity claims)

- Plugged into **four** baselines across both procedural and agent lines on **SWE-bench**: average **+32.8% relative** improvement in success rate; new open-source state-of-the-art at publication time. (§Abstract, §4)
- Transferability validated on **CrossCodeEval** (a second repo-level benchmark). (§Abstract, §5.3)
- Localisation-coverage analysis in §5.1; full per-repository and per-LLM breakdowns in Appendices C–D.

## 7. Limitations Acknowledged by the Paper (Appendix E)

- Python-centric evaluation: the published construction (built-ins list, import-based local filtering) is described for Python; other-language behavior is not detailed in the paper text.
- Single-language built-in filtering lists: the global-relation exclusion list is maintained per language empirically, not derived from a standard.
- Graph is **static** (AST-level); no execution/dynamic data-flow edges are claimed.

## 8. Verification Ledger

| Item | Status | Evidence |
|---|---|---|
| arXiv:2410.14684v2, 18 Mar 2025, cs.SE | **[V]** | Fetched from https://arxiv.org/html/2410.14684 (this doc's basis) |
| ICLR 2025 (Poster) venue | **[V]** | OpenReview forum `dw9VUsSHGB`, venue field "ICLR 2025 Poster" (verified in SR ledger) |
| Node/edge scale (1,419.3 / 26,392.1) | **[V]** | Paper §5.2, Table 4 |
| Variant table (§5.2) | **[V]** | Paper §5.2, Table 4, quoted verbatim in §5 above |
| Construction steps (tree-sitter, filtering, graph assembly) | **[V]** | Paper §3.1, quoted in §3 above |
| `search_repograph()` ego-graph retrieval | **[V]** | Paper §3.2, Figure 2 |
| PageRank in RepoGraph | **[NOT CLAIMED]** | Absent from §3, §5, Appendix B — see note in §5 |
