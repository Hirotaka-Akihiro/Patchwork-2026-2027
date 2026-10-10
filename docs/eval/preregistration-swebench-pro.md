# Pre-registration — M2 generalization evaluation on SWE-bench Pro (qutebrowser held-out)

**Status**: committed before the first SWE-bench Pro corpus data pull or evaluation
execution. Amendments after first data touch are **forbidden**; any deviation gets a
dated addendum section appended to this document — never silent edits.

## Frozen code state

`fix/m1-m2-finalize` @ `c118356470a501ca808350a4a456553b7df57834`. The M2 ranker is
frozen at this commit. All constants below are pre-registered spec constants, fixed
before the E1 gate runs and frozen since; none is a tunable of this run.

### BM25F field weights and title multiplier — `src/patchwork/m2_retrieval/seeds.py`

| Constant | Value | Role |
|---|---|---|
| `WEIGHT_NAME` | `3.0` | node-name zone weight |
| `WEIGHT_QUALNAME` | `2.0` | qualified-name zone weight |
| `WEIGHT_DOCSTRING` | `1.0` | docstring zone weight (BM25F length-penalized) |
| `WEIGHT_SOURCE` | `1.0` | source-body zone weight (BM25F length-penalized) |
| `TITLE_MULTIPLIER` | `1.5` | per-term query weight for tokens in the issue title |
| `B_NAME` / `B_QUAL` | `0.0` / `0.0` | no length penalty on short identifier zones |
| `B_DOC` / `B_SOURCE` | `0.75` / `0.75` | BM25F per-field length penalties (Okapi default) |

### RRF parameters and specificity ladder — `src/patchwork/m2_retrieval/rank.py`

| Constant | Value | Role |
|---|---|---|
| `RRF_K` | `60` | reciprocal-rank-fusion smoothing (Cormack et al., SIGIR 2009) |
| `DAMPING` | `0.85` | PageRank teleport probability (Brin & Page, 1998) |
| `TOL` / `MAX_ITER` | `1e-6` / `100` | PPR convergence bounds (determinism, not a tuning knob) |
| Mention specificity tiers | `1000 / 500 / 300 / 100` (+ name length tie-break) | ordinal specificity ladder: exact qualname > longest qualname prefix > leaf name > file stem; each explicit mention resolves to exactly one node |

### Context budget — `src/patchwork/m2_retrieval/context.py`

| Constant | Value | Role |
|---|---|---|
| `DEFAULT_MAX_TOKENS` | `3500` | hard token budget for assembled context |
| `TARGET_MAX_NODES` | `15` | maximum nodes in the assembled context |

## Research questions

- **RQ-G1**: does the frozen M2 ranker generalize beyond the E1 dev corpus
  (`psf/requests`, n=10) to unseen repositories at scale?
- **RQ-G2**: what is the file- and function-level localization profile
  (Top-k, MRR, MAP) on the held-out set, with quantified uncertainty?

## Corpus

SWE-bench Pro **v1 public split** (731 instances; arXiv:2509.16941).

**Language subset.** Python-language instances only. The exact filter rule —
repository language plus patch file extensions — is recorded verbatim in the Pin
section at pin time; it is not restated from memory anywhere else.

**Split definition.**

- **Held-out generalization set**: all instances whose source repository is
  qutebrowser (expected ~73; the exact n is recorded at pin time). This is the
  *fully held-out* set of this run.
- **Reserve**: all remaining Python instances. The reserve is **not** used in this
  run for any tuning, threshold setting, or secondary analysis.
- **Dev set**: the E1 corpus (`psf/requests`, n=10, `benchmarks/E1.md`) remains the
  development set for all decisions that are not explicitly this held-out
  measurement.

**Context note.** SWE-bench Verified was deprecated by its maintainer for
contamination; SWE-bench Pro is this repository's declared benchmark.

## Contamination stance

The M2 constants listed above were fixed before any SWE-bench Pro data was pulled.
No Pro instance informed any design or tuning decision in this repository. Corpus
selection and this pre-registration used dataset metadata (instance counts,
repository identities, base commits) only — not instance contents.

## Data pinning (enforced mechanically)

At first fetch, the **Pin** section below is filled in with, at minimum:

1. dataset identifier;
2. dataset revision sha;
3. download date;
4. sha256 of each raw snapshot file;
5. the exact Python-language filter rule, verbatim code;
6. the exact qutebrowser filter rule, verbatim code;
7. resulting instance counts per partition (held-out n, reserve n).

The label-extraction tooling specified in *Labels* **refuses to execute while the
Pin section is unfilled**. This ordering is enforced by code, not prose: the
extractor fails loud on an empty Pin section before reading any instance.

### Pin

Filled at **first data touch (2026-10-10)**, before any retrieval/evaluation run.
No evaluation has been executed as of this pin.

- **1. Dataset identifier:** `ScaleAI/SWE-bench_Pro` (Hugging Face Hub,
  `https://huggingface.co/datasets/ScaleAI/SWE-bench_Pro`; owner `ScaleAI`,
  tag `benchmark:official`, `arxiv:2509.16941`, **not gated** — public read, no
  auth required). This is the canonical, publisher-hosted artifact: the paper
  (arXiv:2509.16941) points to Scale AI's public release, and the card's citation
  block references arXiv:2509.16941.
- **2. Dataset revision sha (pinned):** the immutable release **git tag `v1.0`**
  = commit **`307bd006a0a3807424d3c5525eaf98ca8e63aed3`** (resolved from
  `GET https://huggingface.co/api/datasets/ScaleAI/SWE-bench_Pro/refs`).
  - We download the **`v1` config** (the original 731-task release) as served at
    that tag: file `data/test-00000-of-00001.parquet`
    (URL `.../resolve/refs%2Ftags%2Fv1.0/data/test-00000-of-00001.parquet`).
  - Cross-reference: on the mutable `main` branch (commit
    `2d52cb3df914a3fcf80c7f66738b3a88ae37fc50`) the same v1 file is published
    under `data/v1/test-00000-of-00001.parquet` and is **byte-identical**
    (same sha256 as below). We pin to the immutable tag, not the moving `main`.
  - The `v1` config has the original **16 columns** exactly as published
    2026-02-23 (`repo`, `instance_id`, `base_commit`, `patch`, `test_patch`,
    `problem_statement`, `requirements`, `interface`, `repo_language`,
    `fail_to_pass`, `pass_to_pass`, `issue_specificity`, `issue_categories`,
    `before_repo_set_cmd`, `selected_test_files_to_run`, `dockerhub_tag`).
- **3. Download date:** 2026-10-10.
- **4. sha256 of each raw snapshot file** (stored under `data/swe-bench-pro/raw/`,
  kept **out of git**; the parquet sha256 equals the HF LFS object id recorded by
  the Hub tree API, `c8cd7115...cef13f8` — bit-for-bit verified):
  - `v1-test-00000-of-00001.parquet` (7,816,820 bytes):
    `c8cd7115496ad4e9a8b21d088cef576a65bf821bb542b24336f13f714cef13f8`
  - `v1-README.md` (2,615 bytes):
    `5c1f08d52eee489d19dec4b380b2442af451e3c2dc548e3fee8a0a41fa47c30d`
  - `v1-eval.yaml` (440 bytes):
    `9e0a29ffe615160c080579cc60eb4e1e3f9541326f44cbb4e3e216a214c587f6`
- **5. Python-language filter rule (frozen, verbatim).** Decision: use the
  dataset's own `repo_language` field as the sole language criterion. Rationale:
  every one of the 11 repositories has exactly one consistent `repo_language`
  value, so the field is the dataset-authoritative language classifier. The
  alternative "every gold-patch file path ends in `.py`" was **rejected**: it
  would silently drop Python-repo instances whose reference patch also touches
  non-`.py` files (config, docs, packaging), shrinking the held-out set from 79
  to 48 and biasing it toward pure-`.py` patches. The rule is therefore:

  ```python
  # Frozen Python-subset rule (SWE-bench Pro v1 config, column `repo_language`).
  def in_python_subset(row: dict) -> bool:
      """Keep an instance iff the dataset's own repo-language field is Python."""
      return row["repo_language"] == "python"
  ```

- **6. qutebrowser held-out filter rule (frozen, verbatim).** The held-out
  generalization set is the intersection of the Python subset and the qutebrowser
  repository:

  ```python
  # Frozen held-out rule (applied on top of `in_python_subset`).
  def in_heldout(row: dict) -> bool:
      """Held-out set = Python instances sourced from the qutebrowser repository."""
      return row["repo"] == "qutebrowser/qutebrowser"
  ```

  **Gold file-set test-file exclusion** (used by the *Labels* gold-file-set
  derivation; a gold-patch file is excluded from the gold file set iff):

  ```python
  def is_test_file(path: str) -> bool:
      """A gold-patch file is a test file (excluded from the gold file set)."""
      p = path.lower()
      base = p.split("/")[-1]
      segs = p.split("/")
      return (
          base.startswith("test_")
          or base.endswith("_test.py")
          or any(s in ("test", "tests", "testing") for s in segs)
      )
  ```

  Verified against the v1 data: the gold `patch` of every Python instance already
  contains **0** test files (tests live in the `test_patch` column), so this rule
  is a safety net; it excludes nothing on the current corpus.
- **7. Resulting instance counts (measured on the pinned snapshot):**
  - **Python subset n = 266.**
  - **Held-out (qutebrowser) n = 79** (pre-registration estimated ~73; exact n = 79).
  - **Reserve n = 187** (all remaining Python instances; unused for any tuning).
  - Per-repo counts within the Python subset:
    - `qutebrowser/qutebrowser` = **79** (held-out)
    - `ansible/ansible` = 96 (reserve)
    - `internetarchive/openlibrary` = 91 (reserve)
    - (the other 8 v1 repositories are go/js/ts and are outside the Python subset.)

  Machine-readable pin block (authoritative source for the code-enforced pin
  check; the values above transcribe it):

  ```json
  {
    "pin_schema": 1,
    "dataset_id": "ScaleAI/SWE-bench_Pro",
    "revision": "307bd006a0a3807424d3c5525eaf98ca8e63aed3",
    "raw_parquet_sha256": "c8cd7115496ad4e9a8b21d088cef576a65bf821bb542b24336f13f714cef13f8",
    "python_subset": 266,
    "held_out_qutebrowser": 79,
    "reserve": 187
  }
  ```

## Labels

Ground truth is derived from dataset fields only, independently of any retrieval
output.

- **Retrieval input**: the instance `problem_statement`, verbatim.
- **Gold file set**: files touched by the gold patch, **excluding test files**.
  The exact test-path exclusion rule is recorded verbatim in the Pin section at
  pin time.
- **Gold function set**: functions and methods modified or added by the gold
  patch, extracted **structurally** (tree-sitter parse of the patch hunks). Name
  grep is not a permitted extraction method.

**Per-instance validity assertions** (all must hold; failure excludes the
instance):

1. the `fail_to_pass` list is non-empty;
2. every gold file is present in the M1 graph built at the instance
   `base_commit` (the graph is built from a per-commit tarball, not a moving
   checkout, so the graph is reproducible at the exact commit).

Excluded instances are recorded in a **published exclusion ledger** (count per
reason, per-instance reason list) — never silently dropped.

## Runner isolation

Each instance is evaluated in an isolated workspace: a fresh M1 graph build and a
fresh M2 state per instance; no cross-instance state of any kind. The existing
CLI `run_e1` fail-loud contract is unchanged; isolation lives in the new runner
module, not in `run_e1`.

## Metrics

- file@1, file@10 (over the gold file set);
- function-MRR, function-MAP (over the gold function set);
- 95% bootstrap confidence intervals (n=1000 resamples, seed=42);
- per-instance results are published alongside the aggregates.
  **No aggregation-only reporting.**

## Baselines (analytical, pre-computed)

- **H1**: held-out **file@10 exceeds the random file-selection baseline**,
  computed analytically from each instance's file count at `base_commit`. The
  formula is stated in the results report.
- **H2**: held-out **function-MRR exceeds the analogous random-function
  baseline**, computed from each instance's function count at `base_commit`.

These are directional hypotheses with descriptive CIs. This run is a
**confirmatory descriptive measurement**, not an accept/reject gate. Any future
threshold gates are set from dev-corpus (E1) behavior only, never from held-out
results.

## Deviation policy

A performance collapse or anomaly on the held-out set is a **finding to be
root-caused and fixed** — on a new topic branch, red-to-green tests, no changes to
this pre-registered configuration — after which the pre-registered measurement is
re-run and **both** result sets (anomalous and corrected) are reported.

There is **no tuning of M2 constants on Pro data, ever**. Any post-hoc constant
change requires a new pre-registration and marks all prior Pro results
*exploratory*.

## Licences

Recorded at pin time:

- **SWE-bench Pro** (`ScaleAI/SWE-bench_Pro`, pinned in the Pin section): the
  pinned revision `v1.0` (commit `307bd006…`), like the current Hub card,
  carries **no machine-readable license field** (`cardData.license` is null; no
  license tag in the Hub API), so no single SPDX id can be cited for the
  dataset itself. The current Hub card (revision V2/main) documents the terms
  in prose, which apply to the underlying release content:
  > "The evaluation harness and tooling are released under the MIT license (see
  > the GitHub repository). Task content (problem statements, patches, tests) is
  > derived from the upstream open-source repositories and remains subject to
  > their respective licenses."
  The governing licence of the content is therefore **the per-repo upstream
  licence**; the corpus is used for **evaluation only** (derived statistics:
  aggregates, CIs, per-instance scores), the raw snapshot is kept out of git
  under `data/`, and no dataset content is redistributed or vendored. The
  Python-subset repositories and their licences: `qutebrowser/qutebrowser`
  (GPLv3), `ansible/ansible` (GPLv3), `internetarchive/openlibrary` (AGPLv3).
- qutebrowser: **GPLv3**. No GPL code is redistributed: the corpus is a temporary
  `--depth 1` clone (never vendored, never committed), and the output of this
  evaluation is derived statistics (aggregates, CIs, per-instance scores) without
  any qutebrowser source redistribution. This documented basis — evaluation use,
  derived statistics only — is the licence justification for the run.

## Addendum A (2026-10-10, pre-eval): gold-file eligibility refinement

Per the Deviation policy, this is a dated addendum appended after first data
touch, before any evaluation execution. No M2 retrieval run on this corpus has
occurred; nothing below is driven by retrieval output.

1. **Trigger / context.** The first label-pipeline execution attempts (0/79
   labeled — an M1 duplicate-node-id defect, fixed in `cf1ea22`; then 48/79
   labeled, 31 excluded) revealed that **31 of 79** held-out instances have
   mixed gold sets: non-test `.py` files **plus** non-`.py` files
   (`.asciidoc` ×40 occurrences, `.yml` ×20, `.ini` / `.yaml` / `.nsh` /
   `.desktop` ×1 each). Independent verification: **0** `.py` gold files are
   genuinely missing from any base graph. Every exclusion arises solely from
   the interaction of two frozen rules — "gold = patch files minus tests" and
   "every gold file must be a graph node" — on a Python-only graph in which
   non-`.py` files structurally cannot exist as nodes. The original
   30%-exclusion RUN GUARD tripped (39.2% excluded) on this interaction. The
   guard exists to catch systemic bugs; the corpus characterization above is
   the systemic fact it surfaced.

2. **The refinement.** Eligible gold file := non-test **and** `.py` (path ends
   `.py`). Non-eligible touched files are recorded per ledger record in a new
   `gold_non_python` field (transparency, not exclusion). The
   graph-presence validity assertion (Labels, assertion 2) applies to
   eligible golds only. Instances with **zero** eligible golds would be
   excluded as `no_eligible_gold_files` (observed: **0** such instances — all
   31 mixed instances have ≥1 `.py` gold). Metrics are computed over eligible
   golds only: the system under test is a **Python code-graph** retrieval
   substrate; non-`.py` files were never retrieval candidates.

3. **Why this is pre-eval, not tuning.** No M2 retrieval output on this
   corpus has been observed or exists. The refinement is driven by corpus
   characterization (label statistics), is applied **uniformly to all 79
   instances** before any ranking is run, and cannot favor any system
   variant. The confirmatory/descriptive framing of the evaluation is
   unchanged; results remain confirmatory.

4. **Guard disposition.** The RUN GUARDS remain in force as bug-detectors for
   the rerun: `workspace_failed` >15%, labeled <50, 45-minute bound. The
   total-exclusions guard is recalibrated by this addendum: post-refinement,
   **total exclusions >10% OR any `workspace_failed` at all** trips the
   guard. The 39.2% exclusion figure belongs to the **pre-refinement
   protocol** and is recorded as such — it is not a measurement under the
   refined protocol.

5. **Amendment order.** This addendum is committed **before** the code change
   implementing it (the next commit) and **before** any rerun ledger is
   produced. The E4b-3R artifacts on disk (`swebench-pro-labels.jsonl`,
   `swebench-pro-label-run.md`) are uncommitted evidence of the pre-refinement
   protocol and will be superseded by the rerun.

## Addendum B (2026-10-10, pre-eval): evaluation-time anchor record

1. **Anchor verification.**
   `git diff c118356..fcbd4ac -- src/patchwork/m2_retrieval/rank.py src/patchwork/m2_retrieval/seeds.py src/patchwork/m2_retrieval/context.py`
   returns **empty** (exit 0, verified at writing time). All frozen M2
   constants — `RRF_K`, `DAMPING`, the BM25F field weights and title
   multiplier, the mention-specificity ladder, and the context budget
   (Frozen code state, this document) — are unchanged from the pre-registered
   anchor `c118356470a501ca808350a4a456553b7df57834` through the eval anchor.
   No M2 ranker file carries a behavioral change since `c118356`.

2. **Eval anchor commit.** `fcbd4acb992f5754771c0ff27abbfd119fcb471a`
   (`feat(eval): held-out evaluation runner (R1b)`), per `git rev-parse HEAD`
   at writing time. The eval run will record its own run-time commit in the
   results artifacts.

3. **M1 substrate delta.** M1 changed between `c118356` and the eval anchor
   in exactly two commits (the sole M1-relevant content is the correctness
   fix; a behavior-preserving refactor is recorded for completeness):
   - `3d2e761` (`feat(eval): structural gold-function extraction (E3)`):
     behavior-preserving M1 refactor — the structural walk was factored out
     of `_build_module` into `_walk_module` (the walk call sequence is
     unchanged, so the disk-backed build is byte-identical) and an in-memory
     `parse_functions` front-end was added for gold-function extraction,
     reusing the identical qualname/span/`@overload`-skip semantics. No build
     behavior changes; this front-end feeds the labeling pipeline, not the
     graph under test.
   - `cf1ea22` (`fix(m1): merge conditional redefinitions instead of
     colliding node ids`): merge-on-collision for conditional redefinitions
     under Python name-rebinding (property getter-setter pairs, redefined
     names), qualified `@typing.overload` stub skip, and
     structural-edge (`contains`/`defines`) de-dup. This is a **correctness**
     fix, required for the held-out corpus to be graphable at all — the
     first label-pipeline attempt (E4b-3) measured 0/79 labeled: every
     instance failed with "duplicate node id" on real sources (Addendum A,
     item 1; `docs/eval/swebench-pro-label-run.md`). It is not a tuning
     change: no M2 parameter or constant was altered, and no ranking decision
     changed. Its effect on graph content (which definition survives as the
     node span; structural-edge de-dup) is therefore part of the recorded
     system under test.

4. **Confirmatory status unchanged.** No M2 retrieval run on this corpus has
   been observed as of this addendum; the upcoming run is the first.
