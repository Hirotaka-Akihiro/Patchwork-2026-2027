# Final-1 `lit-4arm-v1` Annotated Trace Guide (`PW-DEMO-TRACES`)

- **Document ID**: `PW-DEMO-TRACES`
- **Baseline**: `final1-v2.4` (`docs/final1/lit4arm-k3-report.md`, `docs/final1/case-study.md`, `docs/final1/sds.md`, `docs/final1/rebench-analysis.md`, `Patchwork_FYP1_Final_v5.pptx`)
- **Machine-Readable Companion**: [`web/trace_annotations.json`](../../../web/trace_annotations.json) (consumed by `POST /api/run` in `web/server.py` and rendered in `#view-runs`)

All step indices below match the 1-based `step["step"]` assistant step counter returned by `POST /api/run`, and every metric, tool count, file path, and error message is verified directly against `benchmarks/results/trajs_lit4arm_n28*/` and `benchmarks/results/final1_lit4arm_k3_runs.csv`.

---

## 1. Experiment Context (`lit-4arm-v1`, 336 Rollouts)

Across 28 gold-verified `nebius/SWE-rebench` `2026_03` instances × 4 arms (`A1_react`, `A2_context`, `A3_edit`, `A4_full`) × 3 seeds (`42`, `43`, `44`) under `qwen3.8-27b` (`T=1.0`, 50-step / 1800 s cap, byte-identical neutral 4-line `UNIFIED_SYSTEM_TEMPLATE` per `sds.md` ADR-1):

| Arm | Tools Exposed | Pooled Resolved (`/84`) | Mean Total Tokens | vs `A1_react` |
|---|---|---:|---:|---:|
| `A1_react` | `bash` | 40 / 84 (47.6%) | 951,236 | — |
| `A2_context` | `bash` + `search_entity`, `traverse_graph` | 46 / 84 (54.8%) | 1,010,811 | +6.3% |
| `A3_edit` | `bash` + `readCode`, `editCode` | 37 / 84 (44.0%) | 1,074,750 | +13.0% |
| `A4_full` | `bash` + `search_entity`, `traverse_graph`, `readCode`, `editCode` | 46 / 84 (54.8%) | 1,136,140 | +19.4% |

Key empirical findings motivating the three demo traces:
1. **Localization & Tool Adoption**: `87/104` failed code-changing runs still edited all needed files (median first step naming a needed file: steps 2–3), while `bash` remained dominant (~34–41 calls/run) and `traverse_graph` was invoked only **1/336** times (`sds.md` ADR-1).
2. **Guarded Editor Safety vs. Schema Friction (`sds.md` ADR-3)**: Out of 385 `editCode` calls, 227 applied (59.0%), **19** were blocked by the pre-write CPython `compile()` gate before touching disk, and **127 (33.0%)** were rejected as `selector_not_found` (all 60 multi-line snippet selectors failed because the schema accepted only structural symbol names and rejection hints omitted the selector grammar).
3. **Termination Split (`case-study.md` §3–§4)**: **139/336 (41.4%)** runs hit the 50-step cap (`LimitsExceeded`), and **55** of those capped runs held valid resolved patches — motivating separate `Submitted`-resolved vs. `LimitsExceeded`-resolved accounting and FYP-2 M4/M5 handover work.

---

## 2. Selected Traces at a Glance

| Run Key (`<seed>/<task>/<arm>`) | Exit Status | Steps | Tokens | Wall / M1 Build | Grade | Patch Bytes | Tool Calls (`readCode` / `search_entity` / `editCode` / `bash`) |
|---|---|---:|---:|---:|---|---:|---|
| `42/microsoft__qcodes-8039/A4_full` | `Submitted` | 18 | 212,834 | 176.2 s / 13.53 s | **RESOLVED** (`2/2 F2P, 6/6 P2P`) | 1,012 | `3 / 1 / 1 / 17` |
| `43/celestoai__smolvm-172/A4_full` | `LimitsExceeded` | 50 | 2,096,985 | 364.3 s / 1.84 s | **RESOLVED** (`8/8 F2P, 94/94 P2P`) | 18,381 | `13 / 0 / 4 / 42` |
| `43/nesquena__hermes-webui-2056/A3_edit` | `LimitsExceeded` | 50 | 1,128,236 | 236.8 s / 0.0 s | **NOT RESOLVED** (`0/3 F2P, 54/54 P2P`) | 10,379 | `10 / 0 / 9 / 31` |

*(Note: `eval.json["tool_calls_by_name"]` records RPC tools only and omits `bash`; `bash` counts above come from `traj["messages"]` and match `final1_lit4arm_k3_runs.csv`.)*

---

## 3. Primary Demo Trace — `42/microsoft__qcodes-8039/A4_full`

- **Files**: `benchmarks/results/trajs_lit4arm_n28/microsoft__qcodes-8039/A4_full.{eval,traj}.json`
- **Bug Summary**: In `DelegateAttributes.__getattr__`, accessing a broken `@property` on an `Instrument` subclass triggers `__getattr__` after Python's descriptor lookup raises `AttributeError`, masking the inner `AttributeError` with `'...' object and its delegates have no attribute '<prop>'`.

### Phase-by-Phase Execution Walkthrough

1. **M1 Graph Build (`13.53 s`, pre-turn)**:
   Patchwork parses the `qcodes` workspace into a Tree-sitter Code Property Graph and populates `EntityIndex` (4-level SHEI) before Step 1.
2. **Step 1 — M3 Guarded Read (`readCode`)**:
   - **Call**: `readCode(path="src/qcodes/utils/attribute_helpers.py")`
   - **Behavior**: Because `attribute_helpers.py` has 186 lines (under the `>400`-line threshold in `src/patchwork/m3_editing/codestruct.py`), M3 returns the full numbered source rather than a structural skeleton.
3. **Step 2 — M2 Graph Search (`search_entity`)**:
   - **Call**: `search_entity(query="DelegateAttributes")`
   - **Behavior**: Resolves via M2's 4-level SHEI (`L1–L4`):
     - `src/qcodes/utils/attribute_helpers.py:DelegateAttributes [class, L8-L87]`
     - `src/qcodes/station.py:Station [class, L108-L803] — class Station(Metadatable, DelegateAttributes):`
     - `src/qcodes/instrument/instrument_base.py:InstrumentBase [class, L55-L788]`
     - `DelegateAttributes.__getattr__ [function, L40-L73]` and `DelegateAttributes.__dir__ [function, L75-L87]`, plus the test fixtures in `tests/helpers/test_delegate_attribues.py`.
4. **Step 5 — M3 Guarded Read (`readCode`)**:
   - **Call**: `readCode(path="/testbed/tests/helpers/test_delegate_attribues.py")` (182 lines, full read) alongside `git log` inspection.
5. **Step 7 — M3 Compile Gate Rejection (`editCode`)**:
   - **Call**: `editCode(path="/testbed/src/qcodes/utils/attribute_helpers.py", operation="replace", selector="__getattr__", ...)`
   - **Defect in Agent Payload**: The replacement ended with `for name in self.delegate_attr_dicts:` and omitted the loop body.
   - **Gate Outcome**: M3's pre-write CPython `compile()` gate (`edit_syntax_rejections = 1`) rejected the edit in memory before any write:
     `<returncode>1</returncode> Invalid syntax: src/qcodes/utils/attribute_helpers.py: expected an indented block after 'for' statement on line 55 (attribute_helpers.py, line 57) (line 57)`
   - The file on disk stayed byte-for-byte intact.
6. **Step 8 — M3 Guarded Read (`readCode`)**:
   - **Call**: `readCode(path="/testbed/src/qcodes/utils/attribute_helpers.py", start_line=38, end_line=90)` to recover clean context around `__getattr__` after observing that the file was unchanged.
7. **Steps 9–17 — Patch Application & `bash` Verification**:
   - **Step 9**: Adds the MRO property check (`if any(key in klass.__dict__ for klass in type(self).__mro__): return object.__getattribute__(self, key)`) and validates with `ast.parse`.
   - **Steps 10–17**: Reproduces the traceback with `Instrument` and `DelegateAttributes`, then runs `tests/helpers/test_delegate_attribues.py` (5 passed), `tests/test_instrument.py` (32 passed), `tests/delegate` + `tests/utils/test_getattr_indexed.py` (15 passed), `tests/test_station.py` (44 passed), `tests/test_channels.py` (63 passed), and the core suite (1,346 passed, 1 skipped).
8. **Step 18 — Termination (`Submitted`)**:
   - Emits `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`; graded `2/2 F2P, 6/6 P2P — RESOLVED` (`1,012`-byte patch, `212,834` tokens, `176.2 s` wall).

---

## 4. Case-Study Trace 2 — `43/celestoai__smolvm-172/A4_full`

- **Files**: `benchmarks/results/trajs_lit4arm_n28_seed43/celestoai__smolvm-172/A4_full.{eval,traj}.json`
- **Canonical Reference**: `docs/final1/case-study.md` §4
- **Bug Summary**: Subpackage refactor of `smolvm` broke `packaged_asset_root()` fallback resolution (`parents[2]` vs. `parents[3]`) and required `--for-bake`, `--skip-kvm-check`, `--skip-runtime-check`, `--firecracker-version`, and `--assets-dir` wiring across Python and shell setup scripts.

### Key Annotated Steps

- **Step 4 (`M3 Guarded Read` — `>400`-line Skeleton)**:
  `readCode` on `src/smolvm/cli/main.py` (`2,069` lines) triggers M3's adaptive structural summary (`Contents of src/smolvm/cli/main.py (2069 lines, structural summary):`), returning symbol names and line spans instead of flooding the context window.
- **Step 16 (`M3 Structural Edit`)**:
  Two `editCode` `replace` calls succeed on clean symbol selectors (`SetupOptions`, `build_setup_command`) in `src/smolvm/host/setup.py`.
- **Step 17 (`M3 Selector Defect` — ADR-3)**:
  Agent passes full function signature `'    def _add_ui_args(command_parser: argparse.ArgumentParser) -> None:'` as `selector` to `editCode(..., operation="insert")`; rejected with `Selector not found: ... Available: DASHBOARD_ALLOW_BETA_ENV ...`.
- **Step 45 (`Verification`)**:
  Targeted `pytest` across `tests/test_setup.py`, `tests/test_cli.py`, `tests/test_doctor.py`, and `tests/test_host.py` passes `121 passed`.
- **Step 50 (`Termination` — `LimitsExceeded` Resolved)**:
  Applies final `editCode` `replace` on `packaged_asset_root` in `src/smolvm/host/setup.py` just as the 50-step budget expires. Even though `exit_status = LimitsExceeded`, the final `18,381`-byte working-tree diff (`len(patch_diff) = 18,347`) passes **`8/8 F2P, 94/94 P2P — RESOLVED`** — proving why Final-1 reports `LimitsExceeded`-resolved (`55` runs in k=3) separately from `Submitted`-resolved.

---

## 5. Case-Study Trace 3 — `43/nesquena__hermes-webui-2056/A3_edit`

- **Files**: `benchmarks/results/trajs_lit4arm_n28_seed43/nesquena__hermes-webui-2056/A3_edit.{eval,traj}.json`
- **Canonical Reference**: `docs/final1/case-study.md` §1 & `docs/final1/sds.md` ADR-3
- **Bug Summary**: Custom provider names with parenthesized `host:port` (e.g. `Local (127.0.0.1:15721)`) produced malformed `custom:local-(127.0.0.1:15721)` slugs in `api/config.py`, failing downstream resolver and provider-cleanup assertions.

### Key Annotated Steps

- **Step 3 (`M3 Guarded Read`)**:
  After shell path discovery in Steps 1–2, `readCode` targets `api/config.py` with selector `_custom_slug_rest_looks_like_host_port` (`lines 1444-1479`), illustrating the Final-1 finding that `87/104` failed code-changing runs still reached all needed files early.
- **Step 16 (`M3 Compile Gate`)**:
  `editCode` `replace` on `_custom_provider_slug_from_name` introduces a syntax error (`expected an indented block after function definition on line 760`). M3 blocks the write; the agent re-reads lines `744-790` in Step 17 and recovers cleanly in Step 18.
- **Step 33 (`M3 Selector Defect` — `selector_not_found`)**:
  Agent passes literal inline assignment `"provider_hint = 'custom:' + entry_name.lower().replace(' ', '-')"` as `selector`. `editCode` rejects it (`Selector not found: ... Available: HOME, REPO_ROOT, ...`) without explaining the structural-symbol selector grammar (`sds.md` ADR-3), exemplifying the **127/385 `selector_not_found`** rejections in k=3.
- **Step 34 (`Bash Fallback`)**:
  Agent notes explicitly: `"The editCode tool matches symbols; I'll use sed for these inline statements:"` and switches to `bash` `sed -i`.
- **Step 50 (`Termination` — `LimitsExceeded`, Unresolved)**:
  Hits the 50-step cap (`10,379`-byte patch, `len(patch_diff) = 10,373`) with `54/54 P2P` passing but **`0/3 F2P`** failing (`custom:local-127.0.0.1:15721` vs. expected `custom:local-127.0.0.1-15721` and stale `api_key` cleanup). Together with `smolvm-172`, this directly motivates FYP-2 **M5** (FR-6.1 selector grammar + actionable hints) and **M4** (trace-guided runtime repair on F2P assertion failures).

---

## 6. Reference Note: Sole `traverse_graph` Call (`43/pipecat-ai__pipecat-4283/A2_context`)

Across all 336 rollouts (`168` in `A2_context`/`A4_full` with graph tools registered), `traverse_graph` was invoked **exactly once (`1/336`)**, in `43/pipecat-ai__pipecat-4283/A2_context`:
- **Step 1 (`search_entity`)**: Queries `"TurnAnalyzerUserTurnStopStrategy"` and receives `<returncode>0</returncode>` with `src/pipecat/turns/user_stop/turn_analyzer_user_turn_stop_strategy.py:TurnAnalyzerUserTurnStopStrategy [class, L33-L267]`.
- **Step 2 (`traverse_graph`)**: Calls `traverse_graph(entity="src/pipecat/turns/user_stop/turn_analyzer_user_turn_stop_strategy.py:TurnAnalyzerUserTurnStopStrategy", direction="backward", hops=1)` and receives `<returncode>1</returncode>` with empty `<output>` because `search_entity` displayed a `:`-separated entity label while `traverse_graph` expects the `#`-delimited M1 graph node ID (or valid node lookup), and the agent never invokes `traverse_graph` again in the remaining 48 steps (finishing at `LimitsExceeded` with `1/1 F2P, 20/20 P2P — RESOLVED`, `2,481,125` tokens, `801.0 s` wall, `11.14 s` M1 graph build).
