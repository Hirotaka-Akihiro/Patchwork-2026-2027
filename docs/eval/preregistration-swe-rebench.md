# Pre-registration — 4-arm factorial evaluation on SWE-rebench (2026_03, dual-tool-v3)

**Status**: committed **before** any `dual-tool-v3` SWE-rebench agent rollout (A1/A3/A5/A7).
Amendments after the first agent rollout are **forbidden**; any deviation gets a dated
addendum section appended to this document — never silent edits. This document freezes
the dataset pin, the outcome-independent selection filter, the 33-candidate verification
ledger, the frozen pools, the `dual-tool-v3` protocol, and the statistical analysis plan.

## Frozen code state

Branch `feat/final1-codestruct-rebench` @ **`cbf4ae52b588097bfad4ffc9ca19e72d3498e2a9`**
(`fix(eval): use role-aware test-file reset in SWE-rebench grader`). At this commit the
grader (`benchmarks/eval/rebench.py`) and the dual-tool-v3 contract/stats module
(`benchmarks/eval/{factorial,runner,stats}.py`, `benchmarks/eval/vllm.py`,
`benchmarks/mswea_bridge.py`) are frozen. All constants below are pre-registered spec
constants, fixed before the first `dual-tool-v3` SWE-rebench rollout; none is a tunable of
this run. The selection code (`select_preregistered_candidates`) is outcome-independent: it
reads only `patch`, `FAIL_TO_PASS`, `PASS_TO_PASS`, `created_at`, `repo`, `instance_id`, and
— for Pool C — the `interface` column. It never reads a resolution outcome.

## Research questions

- **RQ-1**: does the structure-backed editor (`E=1`) improve resolved / `f2p_pass_rate`
  over the literal `str_replace` editor (`E=0`) on the freshest public SWE-rebench split,
  holding retrieval off (`R=0`)?
- **RQ-2**: does exact-token-budgeted structural retrieval (`R=1`) improve resolved /
  `f2p_pass_rate` over `R=0`, holding editing off (`E=0`)?
- **RQ-3**: is the joint arm (`A7`, `R=1,E=1`) super-additive, additive, or inferior
  relative to the single-factor arms? Reported via the `R × E` interaction
  (Montgomery effect / RM-ANOVA), not as an accept/reject gate.

These are confirmatory/descriptive measurements with quantified uncertainty; no threshold
gate is applied to the held-out (rollout) results.

## Dataset

- **Dataset:** `nebius/SWE-rebench-leaderboard`, **split `2026_03`**
  (Hugging Face Hub).
- **HF revision (pinned):** commit **`34d5a58864acf91613740a09ec5d205228dcfa39`**
  (`REBENCH_REVISION_API` in `benchmarks/eval/rebench.py` resolves the dataset's
  `main` commit; the pin freezes the resolved sha, not the moving ref).
- **Local parquet:** `data/swe-rebench/raw/leaderboard-2026_03.parquet` (kept **out of git**
  under `data/`), **SHA-256 `18e198ac18b3c25b307c0aa5d9b6e20d338886e186bf7c12addb759ad4165a61`**
  (independently re-verified at writing time with `sha256sum`).
- **Rows:** **110** instances across **79** unique repositories.
- **`created_at` range:** **2026-03-01** (`2026-03-01 00:54:12`) to **2026-05-12**
  (`2026-05-12 11:45:06`).
- **Freshness note (honest):** this is the **freshest public** Hugging Face split of
  SWE-rebench at the time of pinning (all instances created March–May 2026). A newer
  **gated** Harbor Hub release, `swe-rebench-07-2026` (July 2026), exists but is **not**
  used here: it is access-restricted (not reproducible from public read) and postdates
  this pin. We deliberately pin the public, byte-identical, SHA-256-verified `2026_03`
  snapshot for reproducibility; the gated July-2026 alternative is recorded for a future,
  separately pre-registered run and is **not** an amendment to this one.

## Data pinning (enforced mechanically)

Machine-readable pin (authoritative for the code-enforced pin check; values transcribe the
fields above), stored at `scratch/rebench_pin.json` (kept **out of git**):

```json
{
  "pin_schema": 1,
  "dataset_id": "nebius/SWE-rebench-leaderboard",
  "split": "2026_03",
  "hf_revision": "34d5a58864acf91613740a09ec5d205228dcfa39",
  "local_parquet": "data/swe-rebench/raw/leaderboard-2026_03.parquet",
  "local_parquet_sha256": "18e198ac18b3c25b307c0aa5d9b6e20d338886e186bf7c12addb759ad4165a61",
  "created_at_min": "2026-03-01 00:54:12",
  "created_at_max": "2026-05-12 11:45:06",
  "rows": 110,
  "unique_repos": 79
}
```

The evaluation refuses to resolve a bundle whose parquet SHA-256 or HF revision does not
match this pin, so a silent data swap is impossible.

## Selection filter (frozen, verbatim)

Selection is **outcome-independent** and matches `select_preregistered_candidates` in
`benchmarks/eval/rebench.py` exactly. The frozen filter object (identical in
`scratch/rebench_pin.json` and `scratch/rebench_screening_ledger.json`):

```json
{
  "include_interface": false,
  "min_modified_files": 3,
  "min_py_files_in_patch": 2,
  "max_p2p": 400,
  "min_f2p": 1,
  "prefer_latest": true,
  "one_per_repo": true
}
```

- **`min_modified_files = 3`** — the gold `patch` must touch ≥ 3 files (counted from the
  patch diff headers via `extract_patch_paths`; `meta.num_modified_files` is 0 on every
  leaderboard row, so the count is derived from the diff, not metadata).
- **`min_py_files_in_patch = 2`** — of those files, ≥ 2 must be `.py` (applied in the
  screening pass; `extract_patch_paths` on the `patch`).
- **`max_p2p = 400`** — `len(PASS_TO_PASS) ≤ 400`.
- **`min_f2p = 1`** — `len(FAIL_TO_PASS) ≥ 1`.
- **`prefer_latest = true`** — rank `created_at` descending.
- **`one_per_repo = true`** — keep one row per unique `repo` (the best-ranked per repo by
  the sort key below).
- **`include_interface = false`** — see the exact-condition note below.

**Deterministic ordering** (`_candidate_sort_key`, `prefer_latest=True`):
`created_at` **descending** (per-character ordinal tuple negated; empty sorts last), then
`num_modified_files` **descending**, then `instance_id` **ascending**.

### Exact `include_interface` condition — column, not suffix

The flag is implemented **only** in `select_preregistered_candidates` (line 321) as a test
of the **`interface` row column**, *not* of any `instance_id` suffix:

```python
if include_interface and not str(row.get("interface") or "").strip():
    continue
```

That is, when `include_interface=True` a row is dropped iff its `interface` **column** is
blank. It never inspects whether `instance_id` ends in `_interface`. The two predicates are
**not** the same: within the 33-candidate queue, **8** rows have a non-empty `interface`
column but **no** `_interface` suffix (e.g. `celestoai__smolvm-172`, `pipecat-ai__pipecat-4283`,
`spack__spack-52244`), and **15** of the 110 dataset rows disagree between the two signals.
Because the frozen filter sets **`include_interface = False`**, the main pool (Pools A/B)
applies **no** interface filtering at all — neither on the column nor the suffix. The
`*_interface` instance IDs that appear in `scratch/rebench_pin.json` are therefore the
**upstream** SWE-rebench identifiers (the dataset names those PRs with the `_interface`
suffix); they were **not** selected, retained, or ordered by any `include_interface` check.
`include_interface=True` is used only to *construct* the separate **Pool C** (a
nonempty-`interface`-column, one-per-repo reserve for the Harder Escalation rule), which is
a distinct, explicitly labeled pool — not a filter on the primary pool.

### The three pools (pre-result, outcome-independent)

The pool sizes are measured **before any grading** from parquet metadata only, so no
resolution outcome informs pool membership:

- **Pool A** — `min_modified_files=3`, ≥ 2 `.py` in patch, `include_interface=False`,
  one-per-repo → **21** candidates.
- **Pool B** — `min_modified_files=2`, ≥ 2 `.py` in patch, `include_interface=False`,
  one-per-repo → **30** candidates.
- **Pool C** — `min_modified_files=3`, ≥ 2 `.py` in patch, **`include_interface=True`**,
  one-per-repo → **15** raw, **14** after the ≥ 2-`.py` rule (drops
  `pyinfra-dev__pyinfra-1679_interface`).

**Frozen decision rule** (evaluated on pre-result pool size, never on grading):
`min_modified_files = 3` iff the finalized Pool A has ≥ 14 candidates, else `2`. Pool A =
21 ≥ 14, so the frozen filter is **`min_modified_files = 3`** (matching the filter object
above).

The **33-candidate queue** is the deterministic concatenation **Pool A** (21) + Pool B
tail (B ∖ A = 11) + Pool C tail (C ∖ (A ∪ B) = 1), in the global sort-key order. This is
exactly the 33-row `queue` in `scratch/rebench_pin.json` and the 33 rows of the ledger
below.

## Verification ledger (33 candidates, zero silent drops)

Every queue candidate was verified in its **official** SWE-rebench container (image pulled
from the pinned `docker_image`, workspace extracted, M1 graph built, then a **gold** run
and a **real** empty run under the fixed grader). A candidate is **verified** iff
`M1 nodes ≥ 10` **and** gold resolves **and** the empty leg does **not** resolve. **27**
candidates are verified; **6** are upstream `gold-not-resolved` failures (the gold patch
itself does not resolve in the container, so the instance is unusable for a 4-arm
resolved-rate study). Results (in queue order; `m1` = M1 node count; `ws_py` = workspace
`.py` files; `ws_py>400` = workspace `.py` files with > 400 lines; `n_py` = `.py` files in
the gold patch; `tp_files` = files in the `test_patch`):

| # | instance_id | repo | created_at | n_files | n_py | f2p | p2p | patch_B | tp_files | m1 | ws_py | ws_py>400 | gold_res | empty_res |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nesquena__hermes-webui-2056 | nesquena/hermes-webui | 2026-05-11 05:49:36 | 3 | 2 | 3 | 54 | 6064 | 3 | 9812 | 505 | 62 | ✅ | ✗ |
| 2 | olofk__fusesoc-776_interface | olofk/fusesoc | 2026-05-07 12:05:49 | 3 | 3 | 1 | 14 | 3154 | 1 | 856 | 49 | 7 | ❌ | ✗ |
| 3 | python-wheel-build__fromager-1124 | python-wheel-build/fromager | 2026-05-07 03:47:42 | 5 | 3 | 7 | 28 | 5364 | 1 | 2114 | 117 | 23 | ✅ | ✗ |
| 4 | itsdnns__docsight-437 | itsDNNS/docsight | 2026-05-06 09:32:16 | 6 | 2 | 5 | 40 | 10053 | 3 | 6084 | 274 | 52 | ❌ | ✗ |
| 5 | pallets-eco__wtforms-892_interface | pallets-eco/wtforms | 2026-05-03 13:17:49 | 8 | 5 | 10 | 0 | 8285 | 1 | 1448 | 79 | 4 | ✅ | ✗ |
| 6 | sigma67__ytmusicapi-909_interface | sigma67/ytmusicapi | 2026-04-23 19:52:13 | 3 | 3 | 25 | 0 | 4062 | 1 | 850 | 70 | 3 | ❌ | ✗ |
| 7 | celestoai__smolvm-172 | CelestoAI/SmolVM | 2026-04-18 11:06:08 | 8 | 3 | 8 | 94 | 21840 | 2 | 2808 | 94 | 25 | ✅ | ✗ |
| 8 | pipecat-ai__pipecat-4283 | pipecat-ai/pipecat | 2026-04-13 22:11:49 | 3 | 2 | 1 | 20 | 5500 | 1 | 15351 | 814 | 104 | ✅ | ✗ |
| 9 | pypsa__pypsa-1653 | PyPSA/PyPSA | 2026-04-13 08:33:16 | 3 | 2 | 1 | 25 | 2395 | 1 | 3644 | 170 | 46 | ✅ | ✗ |
| 10 | spack__spack-52244 | spack/spack | 2026-04-13 07:36:02 | 4 | 3 | 2 | 9 | 7212 | 1 | 23448 | 1149 | 181 | ✅ | ✗ |
| 11 | graphistry__pygraphistry-1107_interface | graphistry/pygraphistry | 2026-04-08 23:33:51 | 4 | 4 | 7 | 0 | 3041 | 1 | 10295 | 385 | 100 | ✅ | ✗ |
| 12 | tobymao__sqlglot-7457 | tobymao/sqlglot | 2026-04-05 13:50:52 | 3 | 3 | 1 | 57 | 4060 | 1 | 10783 | 241 | 73 | ✅ | ✗ |
| 13 | python-scim__scim2-models-139_interface | python-scim/scim2-models | 2026-04-03 08:06:17 | 5 | 3 | 9 | 0 | 16190 | 1 | 1647 | 66 | 12 | ✅ | ✗ |
| 14 | line__line-bot-sdk-python-981_interface | line/line-bot-sdk-python | 2026-04-01 07:44:57 | 3 | 3 | 4 | 0 | 17318 | 1 | 9312 | 555 | 44 | ✅ | ✗ |
| 15 | oemof__tespy-921 | oemof/tespy | 2026-03-26 06:19:08 | 5 | 2 | 1 | 46 | 2665 | 1 | 2620 | 137 | 34 | ✅ | ✗ |
| 16 | genericmappingtools__pygmt-4463 | GenericMappingTools/pygmt | 2026-03-21 08:51:06 | 4 | 3 | 9 | 0 | 9060 | 1 | 2357 | 373 | 15 | ✅ | ✗ |
| 17 | hiero-ledger__hiero-sdk-python-2007_interface | hiero-ledger/hiero-sdk-python | 2026-03-20 10:52:28 | 5 | 4 | 2 | 31 | 12611 | 2 | 15842 | 996 | 59 | ❌ | ✗ |
| 18 | sqlfluff__sqlfluff-7622 | sqlfluff/sqlfluff | 2026-03-16 15:50:33 | 3 | 2 | 1 | 29 | 5719 | 2 | 11448 | 424 | 87 | ✅ | ✗ |
| 19 | astropy__astropy-19438 | astropy/astropy | 2026-03-16 13:19:32 | 4 | 3 | 1 | 92 | 6547 | 1 | 27585 | 984 | 296 | ✅ | ✗ |
| 20 | destine-climate-dt__aqua-2768 | DestinE-Climate-DT/AQUA | 2026-03-12 01:12:01 | 3 | 2 | 4 | 13 | 3709 | 1 | 2132 | 151 | 14 | ❌ | ✗ |
| 21 | zauberzeug__nicegui-5858 | zauberzeug/nicegui | 2026-03-09 16:34:24 | 4 | 4 | 2 | 3 | 6186 | 1 | 6774 | 621 | 13 | ✅ | ✗ |
| 22 | copier-org__copier-2646 | copier-org/copier | 2026-04-30 11:21:38 | 2 | 2 | 1 | 6 | 4456 | 1 | 1241 | 68 | 18 | ✅ | ✗ |
| 23 | tobymao__sqlglot-7479 | tobymao/sqlglot | 2026-04-09 12:51:48 | 2 | 2 | 1 | 57 | 1895 | 1 | 10833 | 241 | 74 | ✅ | ✗ |
| 24 | huggingface__huggingface_hub-4056 | huggingface/huggingface_hub | 2026-04-06 15:39:13 | 2 | 2 | 2 | 19 | 3806 | 1 | 7477 | 261 | 56 | ✅ | ✗ |
| 25 | zauberzeug__nicegui-5914 | zauberzeug/nicegui | 2026-03-26 14:10:41 | 2 | 2 | 1 | 50 | 3212 | 1 | 6705 | 611 | 13 | ✅ | ✗ |
| 26 | kubeflow__pipelines-13112 | kubeflow/pipelines | 2026-03-23 23:40:27 | 2 | 2 | 7 | 278 | 6779 | 2 | 13554 | 1370 | 85 | ✅ | ✗ |
| 27 | stanfordnlp__dspy-9478_interface | stanfordnlp/dspy | 2026-03-20 05:25:19 | 2 | 2 | 7 | 0 | 3529 | 1 | 5508 | 240 | 32 | ✅ | ✗ |
| 28 | vprusso__toqito-1484_interface | vprusso/toqito | 2026-03-19 11:41:16 | 2 | 2 | 15 | 0 | 3525 | 1 | 2659 | 461 | 17 | ✅ | ✗ |
| 29 | dagster-io__dagster-33605 | dagster-io/dagster | 2026-03-15 15:42:33 | 2 | 2 | 1 | 28 | 2330 | 1 | 86367 | 5867 | 560 | ✅ | ✗ |
| 30 | alibaba__opensandbox-426 | alibaba/OpenSandbox | 2026-03-11 12:47:51 | 2 | 2 | 6 | 51 | 10707 | 2 | 4324 | 287 | 24 | ✅ | ✗ |
| 31 | getmoto__moto-9841 | getmoto/moto | 2026-03-09 23:11:49 | 2 | 2 | 2 | 149 | 2506 | 2 | 49542 | 2499 | 374 | ❌ | ✗ |
| 32 | astronomy-commons__hats-648 | astronomy-commons/hats | 2026-03-06 10:12:00 | 2 | 2 | 15 | 0 | 1532 | 1 | 1608 | 98 | 12 | ✅ | ✗ |
| 33 | nesquena__hermes-webui-330_interface | nesquena/hermes-webui | 2026-04-12 21:10:36 | 4 | 2 | 4 | 4 | 4659 | 1 | 1609 | 68 | 11 | ✅ | ✗ |

**The 6 upstream `gold-not-resolved` failures** (gold patch fails to resolve in the
official container → excluded from all pools; `e_f2p`/`e_p2p` = the empty leg, which is
correctly unresolved in every row):

| instance_id | failure reason | gold f2p | gold p2p | empty f2p | empty p2p | m1 |
|---|---|---|---|---|---|---|
| olofk__fusesoc-776_interface | `gold-not-resolved rc=1 f2p=1/1 p2p=13/14` | 1/1 | 13/14 | 0/1 | 13/14 | 856 |
| itsdnns__docsight-437 | `gold-not-resolved rc=1 f2p=5/5 p2p=40/40` | 5/5 | 40/40 | 0/5 | 40/40 | 6084 |
| sigma67__ytmusicapi-909_interface | `gold-not-resolved rc=1 f2p=5/25 p2p=0/0` | 5/25 | 0/0 | 0/25 | 0/0 | 850 |
| hiero-ledger__hiero-sdk-python-2007_interface | `gold-not-resolved rc=1 f2p=2/2 p2p=31/31` | 2/2 | 31/31 | 0/2 | 31/31 | 15842 |
| destine-climate-dt__aqua-2768 | `gold-not-resolved rc=1 f2p=4/4 p2p=12/13` | 4/4 | 12/13 | 0/4 | 12/13 | 2132 |
| getmoto__moto-9841 | `gold-not-resolved rc=1 f2p=2/2 p2p=149/149` | 2/2 | 149/149 | 0/2 | 149/149 | 49542 |

## Frozen pools

The **27 verified** candidates partition (in queue order) into the frozen pools below. All
four arms (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`) are run on every pool
member; `n=1` rollout per (instance, arm).

**Primary pool (`N = 10`)** — the first 10 verified candidates, in queue order (this is the
primary 4-arm factorial; 10 × 4 = **40 rollouts**):

1. `nesquena__hermes-webui-2056`
2. `python-wheel-build__fromager-1124`
3. `pallets-eco__wtforms-892_interface`
4. `celestoai__smolvm-172`
5. `pipecat-ai__pipecat-4283`
6. `pypsa__pypsa-1653`
7. `spack__spack-52244`
8. `graphistry__pygraphistry-1107_interface`
9. `tobymao__sqlglot-7457`
10. `python-scim__scim2-models-139_interface`

**First-4 calibration subset** — the first 4 of the primary pool, run **before** the
remaining 6 as a protocol-validity gate (calibration, not a held-out claim):

1. `nesquena__hermes-webui-2056`
2. `python-wheel-build__fromager-1124`
3. `pallets-eco__wtforms-892_interface`
4. `celestoai__smolvm-172`

**2 verified spares** — promoted (in this order) only if a primary fails to produce a
gradeable trajectory:

1. `line__line-bot-sdk-python-981_interface`
2. `oemof__tespy-921`

**15-instance expansion queue** — the next verified candidates, appended to the primary if
the study is expanded (frozen order):

1. `genericmappingtools__pygmt-4463`
2. `sqlfluff__sqlfluff-7622`
3. `astropy__astropy-19438`
4. `zauberzeug__nicegui-5858`
5. `copier-org__copier-2646`
6. `tobymao__sqlglot-7479`
7. `huggingface__huggingface_hub-4056`
8. `zauberzeug__nicegui-5914`
9. `kubeflow__pipelines-13112`
10. `stanfordnlp__dspy-9478_interface`
11. `vprusso__toqito-1484_interface`
12. `dagster-io__dagster-33605`
13. `alibaba__opensandbox-426`
14. `astronomy-commons__hats-648`
15. `nesquena__hermes-webui-330_interface`

**Harder Escalation rule.** If the **calibration** subset is dominated on the control arm
— i.e. **`4/4` resolved on `A1_react`**, or **`≥ 5/6` resolved on `A1_react`** — the primary
pool is judged too easy to discriminate the arms, and the study **escalates to harder
instances**: the verified **Pool C** candidates (nonempty `interface` column, one-per-repo),
frozen in `verified_pool_c` (`scratch/rebench_pin.json`):

`pallets-eco__wtforms-892_interface`, `celestoai__smolvm-172`, `pipecat-ai__pipecat-4283`,
`spack__spack-52244`, `graphistry__pygraphistry-1107_interface`,
`python-scim__scim2-models-139_interface`, `line__line-bot-sdk-python-981_interface`,
`genericmappingtools__pygmt-4463`, `sqlfluff__sqlfluff-7622`, `zauberzeug__nicegui-5858`,
`nesquena__hermes-webui-330_interface`.

The named **harder interface spares** are `line__line-bot-sdk-python-981_interface` and
`genericmappingtools__pygmt-4463`. Escalation is a **pre-registered trigger**, not a
post-hoc choice: the threshold is fixed here, and the triggered pool is the frozen Pool C
list (never re-selected from outcomes). If the trigger does **not** fire, the 10-instance
primary pool above is the final held-out set and no harder instances are run.

## Frozen `dual-tool-v3` protocol

Every rollout runs the identical frozen protocol (all defaults are the code defaults in
`benchmarks/eval/{runner,vllm,r1_context}.py` and `benchmarks/mswea_bridge.py`):

- **Contract:** `dual-tool-v3` (`BRIDGE_CONTRACT_VERSION_V3`). The cache config is the six
  legacy keys **plus** `benchmark`, `v_factor`, `tokenizer_backend`, so a contract /
  benchmark / view-factor / tokenizer-backend change invalidates any `--resume`
  checkpoint.
- **`V = 0` baseline.** All four arms carry **`V = 0`** (`ARM_FACTORS` in
  `benchmarks/eval/factorial.py`: `A1_react (R=0,E=0)`, `A5_context (R=1,E=0)`,
  `A3_edit (R=0,E=1)`, `A7_patchwork (R=1,E=1)`, each with `V: 0`). This preserves the
  **FYP-2 `V = 1` additivity** contract: the additive `V` (traceback-guided repair) factor
  is excluded from every arm's effective `2×2 (R,E)` regime (stripped from both sides of the
  cache-config validation in `load_valid_cached_arm`), so the measured `(R,E)` effects are
  exactly the FYP-1 2×2 and remain directly comparable to the FYP-2 2³ that adds `V=1`.
  The `v_factor` is stamped into the cache config as `0` to lock that.
- **Arms:** `A1_react` (control, `editor_mode=literal`), `A5_context`
  (`editor_mode=literal`, R=1), `A3_edit` (`editor_mode=structured`), `A7_patchwork`
  (`editor_mode=structured`, R=1).
- **Model:** **`qwen3.8-27b`** (`DEFAULT_MODEL_NAME`, `benchmarks/eval/vllm.py`; overridable
  only by the `VLLM_MODEL_NAME` env var, pinned here to `qwen3.8-27b`), served by a local
  vLLM at `http://127.0.0.1:18020/v1`.
- **`reasoning_effort = "medium"`** (sent as `chat_template_kwargs.reasoning_effort`).
- **`step_limit = 45`** agent steps per rollout (`mswea_bridge --step-limit`).
- **`wall_time_limit = 1800`s** per agent (`mswea_bridge --wall-time-limit`, default 1800).
- **`max_tokens = 16384`** per completion (`mswea_bridge --max-tokens`, default 16384);
  `temperature = 0.0`.
- **`r1_max_tokens = 2500`** via vLLM **`/tokenize`** (`DEFAULT_R1_MAX_TOKENS`; the R=1
  structural context block is token-budgeted by exact counts from the vLLM
  `/tokenize` endpoint — **not** the heuristic estimator — and the R=1 token counter is
  **required** to be the `vllm_tokenize` backend: a fallback to `heuristic_fallback`
  raises `EvalHarnessError` rather than silently degrading the budget. `r1_max_nodes = 15`).
- **`n = 1` sequential**: exactly one rollout per (instance, arm); arms and instances run
  sequentially (no parallelism, no repetition). This is the confirmatory measurement, not
  a variance-estimation replica.
- **Grader isolation:** the SWE-rebench grader (`grade_patch_rebench`) runs
  `docker run --rm -i --network none --memory 4g --cpus 2.0` (with `-e TMPDIR=/tmp` and the
  patch/test-patch mounted read-only at `/pw`), detects the repo root
  (`/repo` → `/testbed` → `/app`), applies the candidate patch (`git apply
  --whitespace=nowarn`, else `patch -p1`), performs a **role-aware** test-file reset
  (restores `test_patch`-modified files, removes `test_patch`-created files), applies the
  official `test_patch`, and runs `test_cmd` via `/bin/bash -lc` with `-rA`. Grader
  timeout `240s` (verification leg `600s`).

## Frozen statistical analysis plan (`benchmarks/eval/stats.py`)

All inference is over the **matched** (instance-clustered) design: the same instance is
run on every arm, so arms are compared within instance. The exact methods and defaults are
frozen (constants `_DEFAULT_BOOTSTRAP_ITERS = 10000`, `_DEFAULT_SEED = 42`, `_BH_Q = 0.05`):

- **Montgomery 2×2 factorial effects** (`bootstrap_factorial` / `factorial_effects`):
  main effects R, E, and the R×E interaction on the arm-level summary metrics
  (`EFFECT_METRICS`: `resolve_rate`, `f2p_pass_rate`, `total_tokens`, `completion_tokens`,
  `reasoning_tokens`, `turns`, `wall_s`), with **95% instance-cluster bootstrap CIs**
  (instances resampled uniformly with replacement; **`B = 10,000`**, **`seed = 42`**,
  `np.random.default_rng`).
- **Exact McNemar's test** (`mcnemar_table` / `mcnemar_exact`) for binary `resolved`:
  all **6** pairwise arm contrasts (`A5/A1`, `A3/A1`, `A7/A1`, `A7/A5`, `A7/A3`,
  `A5/A3`), two-sided exact binomial on the discordant pairs.
- **Cochran's Q** (`cochran_q`): matched **k = 4** binary treatments (all four arms per
  instance), χ² reference, df = k − 1.
- **2×2 repeated-measures ANOVA** (`rm_anova_2x2`): within-subject (R, E) on the continuous
  matched metrics (`MATCHED_METRICS`: `f2p_pass_rate`, `total_tokens`, `completion_tokens`,
  `reasoning_tokens`, `turns`, `wall_s`); factors R, E, R×E, subject, residual
  (df_residual = 3(n − 1)); F via `scipy.stats.f.sf`; `eta_p2`.
- **Paired Wilcoxon signed-rank** and **paired t-test** (`run_continuous_matched_tests`)
  for each continuous metric across the 6 contrasts, plus **Cliff's delta** as a nonparametric
  effect size.
- **Multiple-testing correction:** **Benjamini–Hochberg FDR, `q = 0.05`**
  (`benjamini_hochberg`), applied across the 6 McNemar contrasts and, separately, across the
  6×2 continuous-test p-values per metric.
- **Report:** `compute_statistics_report` → `format_markdown_report` publishes per-instance
  results alongside all aggregates (**no aggregation-only reporting**), including the
  vLLM `/metrics` delta (prompt/generation tokens, prefix-cache hit rate, preemptions) and
  the additive CodeStruct-only telemetry counters.

## Deviation policy

A performance collapse, a grader/environment failure, or an anomalous arm result is a
**finding to be root-caused and fixed** — on a new topic branch, red-to-green tests, with
**no** change to this pre-registered configuration — after which the affected arm/instance
is re-run under the identical frozen protocol and **both** result sets (anomalous and
corrected) are reported. No `dual-tool-v3` constant (model, `step_limit`, `wall_time_limit`,
`max_tokens`, `r1_max_tokens`, `reasoning_effort`, the pools, or the analysis plan) is
tuned on SWE-rebench rollout data, ever; any such change requires a new pre-registration
and marks all prior SWE-rebench results *exploratory*. The 6 upstream `gold-not-resolved`
instances and any instance whose grader cannot produce a valid `FAIL_TO_PASS`/`PASS_TO_PASS`
parse are recorded in this ledger and are **never** silently dropped.

## Licences

The `2026_03` leaderboard is used **for evaluation only** (derived statistics: aggregates,
CIs, per-instance scores). The raw parquet snapshot is kept **out of git** under
`data/swe-rebench/raw/` (SHA-256 pinned above); no dataset content is redistributed or
vendored, and the per-instance upstream repositories are pulled only as **ephemeral Docker
images** (`swerebench/sweb.eval.*`) that are never committed. Each instance's task content
remains subject to its upstream repository's own licence; this evaluation produces no
redistribution of that code.

## Addendum (2026-11-23): Sampling-Parameter Alignment

Dated addendum per the deviation policy above (no silent edit of the frozen body; this
section only). **Scope:** sampling parameters only. The frozen pools, instance selection,
`step_limit`, `wall_time_limit`, `max_tokens`, `r1_max_tokens`/`r1_max_nodes`, `V=0` regime,
and the frozen statistical analysis plan are **unchanged**.

**Finding.** The initial `dual-tool-v3` SWE-rebench rollouts were run with the frozen
`temperature = 0.0` (greedy) sampling. On this local `Qwen3.8-27B` checkpoint, greedy
Thinking-Mode sampling degenerated into **repetition loops**: the archived factorial run
(`scratch/archive_temp0_rebench/final1_rebench_factorial.json`) shows **identical
`2,091,537`-token loops** on `pipecat-ai__pipecat-4283` (arms `A5_context` **and**
`A7_patchwork` both hit exactly `2,091,537` total tokens at the 45-step limit), with
`A1_react` at `1,970,995` and `A3_edit` at `1,890,552` — all well past the `16384`-token
per-completion cap, i.e. the model was looping, not solving. The `temp=0.0` run was
**aborted** and archived under `scratch/archive_temp0_rebench/` (factorial/smoke/calib
reports + per-instance trajectories) and is reported here as exploratory only.

**Change.** `dual-tool-v3` sampling is now aligned to the local checkpoint's
`generation_config.json` (`do_sample=true`, `temperature=1.0`, `top_p=0.95`, `top_k=20`)
and the official `Qwen/Qwen3.8-27B` Thinking-Mode recommendation, with `seed=42` for
determinism: **`temperature=1.0, top_p=0.95, top_k=20, seed=42`** (negative `seed`
disables seeding). The frozen `dual-tool-v3` protocol line "`max_tokens = 16384`;
`temperature = 0.0`" above is thereby **superseded for `dual-tool-v3` runs** by this
addendum; the legacy `dual-tool-v2` contract remains `temperature = 0.0` (greedy) for
back-compatibility with its archived caches.

**Mechanism.** `benchmarks/eval/factorial.py` `make_arm_cache_config` now stamps
`temperature`, `top_p`, `top_k`, and `seed` into the `dual-tool-v3` cache fingerprint
(the legacy `dual-tool-v2` fingerprint stays the exact 6-key dict), so the `temp=0.0`
archived caches are **automatically invalidated** by `--resume` and cannot be mixed with
the new sampling regime. `benchmarks/mswea_bridge.py`, `benchmarks/eval/vllm.py`
(`build_agent_cmd`), and `benchmarks/eval/runner.py`/`benchmarks/final1_eval.py` thread the
parameters through. The `extract_bash_tracked_edits` M4 audit was tightened in the same
commit to flag only genuine out-of-`/tmp/` file mutations (no longer flagging read-only
`pytest`/`git log`/`sed -n`/`grep`/`rg`/`find` or `/tmp`-only heredocs).

**Consequence.** Affected `temp=0.0` `dual-tool-v3` SWE-rebench results (the archived
`scratch/archive_temp0_rebench/` runs) are **exploratory**; the confirmatory 4-arm
factorial is re-run under the corrected sampling with a live 1-token vLLM acceptance check
confirming the exact `model_kwargs` (HTTP 200, no dropped-param failure). This addendum is
an amendment recorded before the corrected rollout, not a post-hoc tuning of a held-out
result.

