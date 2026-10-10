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

*Unfilled.* (Populated at first data pull; the label extractor will not run until
every item above is present.)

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

- SWE-bench Pro: license terms recorded in the Pin section with the dataset
  identifier and revision.
- qutebrowser: **GPLv3**. No GPL code is redistributed: the corpus is a temporary
  `--depth 1` clone (never vendored, never committed), and the output of this
  evaluation is derived statistics (aggregates, CIs, per-instance scores) without
  any qutebrowser source redistribution. This documented basis — evaluation use,
  derived statistics only — is the licence justification for the run.
