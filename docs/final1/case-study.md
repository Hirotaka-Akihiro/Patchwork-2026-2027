# FYP-2 Handover Case Study: Verified `lit-4arm-v1` Trajectory Forensics

- **Document ID**: `PW-CS-FINAL1`
- **Version**: `2.4` (`5 December 2026`)
- **Status**: Final-1 → FYP-2 handover reference. Every figure below is re-derivable from the canonical 336-rollout artifacts: `benchmarks/results/final1_lit4arm_n28{,_seed43,_seed44}_results.json` and `benchmarks/results/trajs_lit4arm_n28*/`.

Purpose: give the FYP-2 team four **verified, discordant trajectory case studies** from the canonical `lit-4arm-v1` 2×2 factorial (28 `nebius/SWE-rebench` `2026_03` instances × 4 arms × 3 seeds; pooled resolution `A1 40/84`, `A2 46/84`, `A3 37/84`, `A4 46/84`) that directly motivate the FYP-2 work items: the M3 selector-grammar fix, the `Submitted` vs `LimitsExceeded` evaluation split, and the M2 graph-tool adoption problem.

## 1. `nesquena__hermes-webui-2056` — multi-line selector mismatch kills `editCode` (seed 43, `A3_edit`)

**Outcome**: `LimitsExceeded` at the 50-step cap; 10 379-byte patch; **0/3 F2P, 54/54 P2P** — a high-effort failure.

**Trajectory forensics** (`trajs_lit4arm_n28_seed43/.../A3_edit.traj.json`, 100+ messages):
- The model correctly localized the defect in `api/config.py` (`_custom_slug_rest_looks_like_host_port`, `_custom_provider_slug_from_name`) and issued ~10 `editCode` calls with `operation=replace` and **structural symbol selectors** plus multi-line `def`-body payloads — these were accepted, but the resulting patch still failed the F2P tests (the fix logic itself was incomplete).
- The decisive failure: the model then tried `editCode` with selector = `provider_hint = 'custom:' + entry_name.lower().replace(' ', '-')` — i.e. it **treated the selector field as a literal multi-line code snippet** instead of a structural symbol. The tool returned `Selector not found: "provider_hint = ..." Available: HOME, REPO_ROOT, HOST, PORT, ...` (module-level symbol list). The rejection hint enumerated module fields but did **not** state the selector grammar, so the model could not self-correct.
- Recovery: the agent explicitly noted `"The editCode tool matches symbols; I'll use sed for these inline statements"` and switched to `bash` `sed -i` line edits for the remaining changes — a fallback that consumed the remaining step budget without ever fixing the F2P logic.

**Causal read**: this is the concrete instance behind the pooled **127 `selector_not_found` rejections of 385 `editCode` calls (all 60 multi-line-snippet selectors failed)** in the k=3 record. The failure is a **tool-schema defect** (single-symbol grammar, no snippet path, non-actionable rejection hints) surfaced by neutral prompting, not an agent competence defect. **FYP-2 action**: FR-6.1 selector-grammar / error-hint fix (documented grammar in the schema, multi-line snippet operation, hints that name the accepted selector kinds).

## 2. `agronholm__anyio-1134` — clean context win with a minimal `bash` patch (seed 43, `A2_context`)

**Outcome**: `Submitted` at 31 steps; 2 032-byte patch; **4/4 F2P, 36/36 P2P — resolved**. Discordant: the same instance/arm failed on seed 42 (0/4, 31 steps, 1 509-byte patch) and `A4_full` failed on seed 43 (0/4, 25 steps) — a classic context/diagnosis-sensitive win, not an editing-format win.

**Trajectory forensics** (`trajs_lit4arm_n28_seed43/.../A2_context.traj.json`, 66 messages, **33 `bash` calls, 0 `search_entity`/`traverse_graph` calls**):
- The defect: when a package is run from a pip-generated entry-point script (no `.py`/`.pyc` extension), `spec_from_file_location()` returns `None` in the worker, so `__main__` was never recreated (`ModuleNotFoundError: No module named '__main__'` for libraries doing `import __main__`).
- The model wrote a `/tmp/repro/mytool` entry-point harness to reproduce the failure, then produced a **single-file, 2 032-byte patch** to `src/anyio/to_process.py` `process_worker()` `"init"` handler: replaced `spec_from_file_location` + `exec_module` with `runpy.run_path(main_module_path, run_name="__mp_main__")` (mirroring what `multiprocessing` does — the file-content sniffing picks the right loader for extension-less scripts), and verified with the repro plus `pytest tests/test_to_process.py` and a full-suite diff against a `git stash` baseline.

**Causal read**: the `A2` arm won with `bash` only — no structured editing tools were needed. The win came from **diagnostic scaffolding and a surgical, well-validated one-file fix** on a clean seed draw. This is why the FYP-2 scaled evaluation must keep seed variance (ICC) in the model: a 2×2 main effect can mask arm × instance × seed interactions of exactly this kind.

## 3. `pennylaneai__pennylane-9298` — valid fix stranded at the 50-step cap (seed 44, `A1_react`)

**Outcome**: `LimitsExceeded` at 50 steps, 4 913-byte patch — but **1/1 F2P, 31/31 P2P, graded RESOLVED**. Discordant: the other three arms failed (e.g. `A4_full` also hit the cap but 0/1).

**Trajectory forensics** (`trajs_lit4arm_n28_seed44/.../A1_react.traj.json`, 103 messages, 50 `bash` calls):
- The defect was in `pennylane/decomposition/decomposition_graph.py`: a renamed rustworkx API (`predecessors` → `predecessor_indices`). The `A1` arm (bare `bash`, no retrieval tools) found the call sites by direct `grep` and applied the fix through a verified `python - <<EOF` rewrite with an `assert src.count(anchor) == 1` uniqueness guard, then re-ran a `@qp.decompose` reproduction to confirm.
- The run hit the step cap *after* the fix was in place and verified — the agent kept running confirmation checks and never cleanly terminated, so the run is graded `LimitsExceeded` even though the patch resolves the instance.

**Causal read**: this is the canonical example for the FYP-2 `M5` **`Submitted`-resolved vs `LimitsExceeded`-resolved split** (FR-6.2): 41.4% of the 336-rollout runs hit the cap, and capped runs can hold valid patches (as here) — collapsing the two exit states into one "resolved" flag overstates arm differences. It also shows bare `ReAct` `bash` remaining competitive on tightly localizable single-file defects.

## 4. `celestoai__smolvm-172` — `LimitsExceeded` win: large multi-file refactor resolved at the cap (seed 43, `A4_full`)

**Outcome**: `LimitsExceeded` at 50 steps, **18 381-byte patch**, **8/8 F2P, 94/94 P2P — resolved**. Discordant: seed 42 `A4_full` reached 7/8 F2P on the cap; the other arms at 5/7/6/8.

**Trajectory forensics** (`trajs_lit4arm_n28_seed43/.../A4_full.traj.json`, 112 messages: 42 `bash`, 13 `readCode`, 4 `editCode`):
- The defect: after a subpackage refactor, `packaged_asset_root()` pointed at `host/_setup_assets` with a wrong `parents[2]` fallback, breaking asset resolution under both the old and new layouts.
- The `A4` agent used `readCode` (whole-file reads across `setup.py`, `cli/main.py`, `version_check.py`, `tests/`, and the shell setup scripts) to map the refactor, then **4 accepted `editCode` calls with structural selectors** — `replace` on the `SetupOptions` dataclass and `build_setup_command`, `replace` on `packaged_asset_root`, and an `insert` under `def _add_ui_args` (adding a `--for-bake` Linux-only argument). All edits applied (0 selector rejections); the 18 381-byte patch passed all 8 F2P and 94 P2P tests, but the loop kept refining at the 50-step cap, so the exit state is `LimitsExceeded`.

**Causal read**: the one case in the study where the structured-edit arm delivered its best value — **multi-symbol, multi-file edits with zero selector failures** — and it still required the `LimitsExceeded`-separated grading to count as a resolution at all. Supports keeping `readCode`/`editCode` in the FYP-2 product after the selector-grammar fix, and keeping the two exit states separated in reporting.

## 5. FYP-2 Handover Summary (what these four cases mandate)

| Case | Mandate | FYP-2 Work Item (SRS) |
|---|---|---|
| `hermes-webui-2056` | Selector grammar is a schema defect; hints must be actionable | FR-6.1: documented selector grammar, multi-line snippet operation, structured rejection hints; dose-gated editing arm |
| `anyio-1134` | Clean minimal `bash` fixes win under good diagnosis; seed draws matter | FR-6.2: scaled evaluation with power analysis and arm×instance×seed (GLMM) modelling |
| `pennylane-9298` | Valid patches can be stranded at the step cap | FR-6.2: separate `Submitted`-resolved vs `LimitsExceeded`-resolved reporting (41.4% of k=3 runs capped) |
| `smolvm-172` | Structured editing works when selectors are structural | FR-6.3: keep `search_entity`/`traverse_graph`/`readCode`/`editCode` in the installable CLI + MCP server; M4 (`V=1`) trace-guided retries (`V`-ready harness) to recover capped runs |

**Archival note**: this document supersedes the interim 6-arm `dual-tool-v2`/`dual-tool-v3` case studies (180-rollout `final1_rebench_6arm_3seed_comparison.json` era). Those archives remain reproducible via the retained `str_replace_editor` / `read_unit`/`edit_unit` interfaces, but the canonical handover evidence base is now the `lit-4arm-v1` 336-rollout study documented above.
