# Multi-Repository 2×2 Factorial Extension — Design (Mid-1 / Final-1 Sweep)

**Status**: design proposal, ready for Lead Architect review. Not yet implemented; no
rollouts have been run under this design. Extends the existing matched 2×2 factorial
harness (`benchmarks/final1_eval.py`) from a single-repo `qutebrowser` smoke to a
diverse, representative multi-repository sample, to defend against the single-repo
overfitting threat already declared in `docs/systematic_literature_review_2026.md` §
Threats-to-validity (a).

---

## 1. Why this is needed (motivation, grounded)

- The current `smoke5`/`eval10` runs cover **one repository** (`qutebrowser`).
  A 5-instance single-repo sample cannot establish that the 2×2 factorial effects
  (R main, E main, R×E interaction) generalize beyond one codebase, one language
  (Python), one architecture (GUI/Qt), and one test stack.
- The project's own literature review already flags this:
  *"single-repo-cluster bias → N=40 stratified across 3+ repos of the 11 in Pro"*
  (`docs/systematic_literature_review_2026.md`, Threats to validity (a)).
- SWE-bench Pro's design rationale is the external benchmarking standard to match:
  1,865 problems across **41 actively-maintained repositories**; the **public set is
  11 repos**; *"each repository contributes between 50 and 100 instances, with a
  strict cap of 100 instances, thereby reducing the risk of overfitting to any
  single repository"* (arXiv:2509.16941). The public 11 repos span consumer apps,
  B2B services, and developer tooling.

**Goal**: pick a *small, fixed, pre-registered* multi-repo sample from the public
split that (i) spans **multiple distinct architectures** within the Python subset,
(ii) is small enough to finish on the RTX 3090 within Final-1 timing, and (iii)
keeps every arm graded identically under the official V2 grader.

---

## 2. Hard constraint: language gate (drives everything)

Patchwork's M1 (tree-sitter property graph) and M3 (LibCST AST mutation) are
**Python-only**. The harness (`final1_eval.py`) builds an M1 graph from the base
workspace and applies LibCST edits; it cannot run on Go/JS/TS code.

The local pinned snapshot `data/swe-bench-pro/raw/v1-test-00000-of-00001.parquet`
(731 instances, 11 repos) has **only 3 Python repositories**:

| repo | instances | language | architecture (representativeness axis) |
|---|---|---|---|
| `qutebrowser/qutebrowser` | 79 | python | GUI / event-driven (Qt) — **already covered** |
| `ansible/ansible` | 96 | python | CLI / config-management / automation |
| `internetarchive/openlibrary` | 91 | python | web server / large data platform |

The other 8 public repos are `go` (flipt, teleport, vuls, navidrome), `js`
(protonmail/webclients, element-hq/element-web, NodeBB), `ts` (tutao/tutanota) —
**out of scope** for the M1+M3 Python pipeline and therefore *not* part of a
representative *Python* multi-repo sample. They may still be reported as context
for the full-benchmark framing, but they are not runnable by this harness.

> Consequence: "diverse and representative" for **this** system means diversity
> across the **Python** architectural space (GUI vs CLI/config vs web-server),
> not cross-language diversity. Cross-language coverage would require a separate
> language-agnostic harness and is out of scope for Mid-1/Final-1.

---

## 3. What is actually runnable *today* vs. what must be provisioned

The V2 grader needs three artifacts per instance: (1) the official `ghcr.io/
scaleapi/swe-bench_pro-v2:<instance_id>` image, (2) the V2 task bundle files
(`instruction.md`, `tests/config.json`, `tests/test_patch.patch`, `tests/
run_script.sh`, `tests/parser.py`) fetched from
`https://raw.githubusercontent.com/scaleapi/SWE-bench_Pro-os/main/v2/tasks/<id>/`,
and (3) a **pre-cached base-commit workspace** at
`data/swe-bench-pro/workspaces/<owner>__<name>/<base_commit>/` carrying a
`.patchwork-ready` sentinel.

Inventory facts (measured 2026-11-17):

- **Docker images present locally**: only the 10 `qutebrowser` V2 images (plus the
  `patchwork-sandbox:final1` grader base). **No** openlibrary/ansible/vuls/NodeBB/
  tutanota V2 images are pulled yet.
- **Cached workspaces**: only `qutebrowser__qutebrowser/` — 79 base-commit
  directories, each `.patchwork-ready`. **No** workspace tree exists for any other
  repo.
- **V2-gradable instances in the local parquet** (have `-v2` suffix, i.e. a real V2
  task + image): **40 total** = 23 qutebrowser + 11 openlibrary + 3 vuls +
  2 NodeBB + 1 tutanota. Of these, only the 23 qutebrowser are Python **and** have
  cached workspaces; the 11 openlibrary are Python but need image + workspace
  provisioning; the 6 vuls/NodeBB/tutanota are non-Python and not runnable here.

| repo (python) | V2-gradable | cached ws | immediately runnable | to provision |
|---|---|---|---|---|
| qutebrowser | 23 | 23 | 23 | 0 |
| openlibrary | 11 | 0 | 0 | 11 |
| ansible | 0 (v1-only in local snapshot) | 0 | 0 | n/a (no V2 task bundle in v1 snapshot) |

> **Key finding**: in the *local* v1 parquet, **ansible has no `-v2` instance** —
> its 96 instances are all `-vnan` (v1). The 40 V2-gradable pool in this snapshot
> therefore only yields **two Python repos** (qutebrowser, openlibrary). To get a
> true 3+ Python-repo sample (the SLR's stated target), we either (a) accept a
> 2-repo Python sample (qutebrowser + openlibrary) which still breaks the single-
> repo cluster, or (b) source ansible V2 task bundles/images from the V2 release
> (`SWE-bench_Pro-os` v2 / HuggingFace V2 config) where ansible V2 instances are
> published. Recommendation: **start Final-1 multi-repo as 2-repo (qutebrowser +
> openlibrary)**; add ansible (3rd Python repo) as a scoped extension if the V2
> ansible task bundles are confirmed available in the V2 release.

---

## 4. How `final1_eval.py` currently loads instances & images (coupling audit)

`benchmarks/final1_eval.py` (2166 lines) is **structurally modular but has two
qutebrowser-coupling points**:

1. **Instance resolution is a hardcoded tuple set** (lines 100–118):
   `HELD_OUT_QUTEBROWSER_SMOKE_5`, `..._EXTRA_5`, `..._EVAL_10`. The CLI
   `--instances` (line 2078) accepts only `smoke1|smoke5|extra5|eval10` or a
   comma-list of **qutebrowser** `instance_id`s (help string at line 2082 literally
   says "qutebrowser instance_ids"). `_resolve_instance_arg` (line 2043) maps the
   named presets to these qutebrowser tuples.

2. **Workspace lookup hardcodes the repo slug** (line 288):
   `def resolve_cached_workspace(..., repo_slug: str = "qutebrowser__qutebrowser")`.
   It builds `workspaces_dir / repo_slug / base_commit` and checks
   `.patchwork-ready`. This is the single place a multi-repo run would break for
   a non-qutebrowser instance.

Everything else is **already repo-agnostic / instance-parametric** and needs no
change:
- `resolve_base_commit_map` (line 276) reads `{instance_id: base_commit}` from the
  parquet for *any* repo.
- `ensure_v2_task_bundle` (line 301) fetches V2 files by `instance_id` from the
  public V2 raw base (line 84) and derives the image name
  `ghcr.io/scaleapi/swe-bench_pro-v2:<instance_id>` (line 341) — repo-agnostic.
- `ensure_v2_image` (line 352) pulls any image string on demand.
- The agent bridges are repo-agnostic: `mswea_bridge.py` runs `mini-swe-agent` with
  a `DockerEnvironment` (`--network none`) against a bind-mounted workspace;
  `m3_bridge.py` is a stdlib-only in-container `patchwork` CLI driven by host-side
  LibCST over a `/pw` RPC bind mount. Neither references `qutebrowser`.

**Therefore the extension is small and localized** — two changes plus one
provisioning step:

1. Make `repo_slug` **derivable from `instance_id`** (the id embeds it:
   `instance_<owner>__<name>-...` → `owner__name`), and thread it into
   `ensure_v2_task_bundle` → `resolve_cached_workspace`. This removes the hardcoded
   qutebrowser slug with zero behavior change for existing qutebrowser runs.
2. Generalize `_resolve_instance_arg` to accept:
   - the existing named presets, plus
   - **a JSON pin file** (e.g. `benchmarks/results/<sweep>.instances.json`) that maps
     each selected `instance_id` to its `repo` and `base_commit`, so a multi-repo
     sample is declared in one auditable artifact rather than hard-coded tuples, and
   - a free comma-list of **any** `instance_id` (dropping the "qutebrowser" wording).
3. Add a **workspace/image provisioning helper** (new small script, e.g.
   `benchmarks/provision_workspaces.py`) that, for a given pin file, for each
   (repo, base_commit) without a `.patchwork-ready` dir: does a depth-1
   `git fetch origin <base_commit>` into
   `data/swe-bench-pro/workspaces/<owner>__<name>/<base_commit>/` (the same
   pattern as `benchmarks/fetch_corpora.sh`, generalized per-repo), then writes
   `.patchwork-ready`. This keeps raw repos **out of git** (`data/` is gitignored)
   and GPL/AGPL code is only a temp clone, never vendored (matching the license
   stance in `docs/eval/preregistration-swebench-pro.md` § Licences).

No change to the 4-arm factorial logic, the V2 grader, the vLLM monitor, or the
report schema is required. The `factorial_effects` output (line 1857) already
computes R/E/R×E deltas per arm and works unchanged when the instance mix spans
repos.

---

## 5. Recommended sample designs (concrete)

Two pre-registered candidate pins, both to be **committed before any multi-repo
data touch** (per the M2/M5 pre-registration discipline):

### 5.1 Final-1 multi-repo pilot — "mr-smoke" (cheap, breaks the single-repo cluster)

| repo | instances | architecture axis |
|---|---|---|
| qutebrowser | 2 (from the proven 23 cached) | GUI/event-driven |
| openlibrary | 2 (provision image+workspace) | web-server/platform |

- 2 arms × 4 instances = **8 rollouts** if we run the contrast pair
  (`A1_react`, `A7_patchwork`), or 4 arms × 4 = 16 for the full 2×2.
- Purpose: demonstrate the 2×2 factorial effect is **not a qutebrowser artifact**
  by showing the R×E interaction sign is preserved on a second, architecturally
  different Python repo. Small enough to finish on the RTX 3090 within one
  Final-1 window.
- Keep the existing 5-instance qutebrowser `smoke5` as the in-repo anchor; the
  `mr-smoke` adds 2 openlibrary instances.

### 5.2 Final-1/M5 bridge — "mr-eval" (3+ Python repos, the SLR's stated target)

| repo | instances | architecture axis |
|---|---|---|
| qutebrowser | 3 (cached) | GUI/event-driven |
| openlibrary | 3 (provision) | web-server/platform |
| ansible | 3 (provision; requires V2 ansible task bundles) | CLI/config-management |

- 4 arms × 9 instances = **36 rollouts**; or a reduced 2-arm contrast × 9 = 18.
- Satisfies the declared countermeasure *"N stratified across 3+ repos of the 11"*
  (`docs/systematic_literature_review_2026.md`).
- Stratification rule (pre-registered): equal per-repo n; within each repo,
  instances drawn by **issue-category / difficulty** (use the dataset's
  `issue_categories` + `issue_specificity` columns) so the three repos contribute
  balanced difficulty, not just balance by repo id.
- Feeds M5: the same strata (expanded to N=40 across the 3+ repos) become the
  pre-registered M5 320-rollout pin; the repo random intercepts in the binomial
  GLMM are what multi-repo stratification is *for* (see Issue #23).

### 5.3 Selection & pinning mechanics (shared by both)

- **Pre-register first**: commit a
  `docs/eval/preregistration-multirepo-<sweep>.md` (modeled on
  `docs/eval/preregistration-swebench-pro.md`) that freezes: the pin file, the
  per-repo counts, the stratification rule, the model/budget/timeout parity
  (Qwen3.8-27B, 245K sub-allocation, 45-min timeout — identical across all arms and
  all repos), and the analysis plan. Amendments after first data touch are
  forbidden (dated addenda only).
- **Pin file** (`benchmarks/results/<sweep>.instances.json`): machine-readable
  `{instance_id: {repo, base_commit, v2_task_hash, image}}`. The eval harness reads
  this to derive `repo_slug` per instance (fix #1) and to report which repo each
  rollout came from.
- **Exclusion ledger**: any instance that fails to provision (image pull,
  workspace fetch, or M1 graph build) is recorded with a reason and **excluded
  before** the run, never silently dropped (same policy as the M2 label pipeline
  and the M5 `failure_tag` taxonomy). This preserves the 3-repo balance if one
  instance in a repo is unresolvable — top up from that repo's reserve to keep
  per-repo n constant.
- **Reproducibility**: record per-instance `base_commit`, `image`, `graph_hash`,
  and the pin-file sha256 in the report (the report already carries `image_info`;
  add `repo` and `base_commit` to each instance record in the `instances` list).

---

## 6. Effort estimate & sequencing

| step | work | est. |
|---|---|---|
| Pre-registration doc + pin file for `mr-smoke` | writing | 0.5 d |
| `provision_workspaces.py` (per-repo depth-1 fetch + `.patchwork-ready`) | small script + tests | 0.5–1 d |
| `repo_slug` derivation + `--instances` generalization (fixes #1, #2) | localized edit + unit tests | 0.5 d |
| Pull 2 openlibrary V2 images (~1.5 GB each) + build 2 workspaces | network + disk | 0.25 d |
| Run `mr-smoke` 2-arm contrast (8 rollouts) | vLLM + Docker, ~4–8 h wall on RTX 3090 | 0.5 d |
| Report update + per-repo breakdown table | analysis + writing | 0.5 d |

**Sequencing for the final sweep**:
1. **Now** (post-remedy, pre-Mid-1 wrap): run `mr-smoke` — the cheapest, highest-
   value validity gain (second Python repo). This is a *new* benchmark, so it is
   only authorized when the GPU is free and explicitly requested; it is **not**
   part of the already-committed `smoke5` remedy evidence.
2. **Before M5 pre-registration**: if time permits, expand to `mr-eval` (add
   ansible) to lock the 3+ repo strata that the M5 GLMM's repo random intercepts
   depend on.

---

## 7. What this does *not* do (scope guard)

- Does **not** run any cross-language (Go/JS/TS) instances — outside the M1+M3
  Python pipeline.
- Does **not** change the M2 frozen ranker, M3 gate, or any model/budget constant
  (all frozen per the M2 pre-registration and the F4/F2 parity rules in Issue #23).
- Does **not** commit raw repo sources — `data/` stays gitignored; only derived
  statistics + the small pin file + the report JSON are committed.
- The existing `smoke5` (5/5 A7 recovery) and the 40-rollout `eval10` remain the
  **primary** FYP-1 evidence; this multi-repo work is *confirmatory generalization*
  evidence that strengthens the Final-1 panel story, not a replacement for it.

---

## 8. Traceability

- Threat being addressed: `docs/systematic_literature_review_2026.md` §
  Threats-to-validity (a) (single-repo-cluster bias).
- Design precedent: SWE-bench Pro public-set capping (arXiv:2509.16941); the
  project's own M2 pre-registration (`docs/eval/preregistration-swebench-pro.md`)
  and M2 held-out generalization result (`docs/eval/swebench-pro-results.md`).
- Downstream consumer: M5 2³ factorial (Issue #23) — this multi-repo stratification
  becomes the basis of the M5 40-instance pin and the GLMM repo random intercepts.
- Harness to modify: `benchmarks/final1_eval.py` (lines 100–118, 288, 2043–2056,
  2078–2083); new helper `benchmarks/provision_workspaces.py`.
