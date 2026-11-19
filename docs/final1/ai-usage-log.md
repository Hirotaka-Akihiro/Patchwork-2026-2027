# Patchwork — Final-1 AI Usage Log (Handbook §C.8.4 & Form 13)

| Field | Value |
|---|---|
| **Project** | Patchwork — repo-level code retrieval & repair agent (FYP 2026–27) |
| **Version** | 2.0.0 (Final-1 Baseline; continues the archival Mid-1 log preserved in [`docs/mid1/ai-usage-log.md`](../mid1/ai-usage-log.md)) |
| **Date** | 2026-11-19 |
| **Status** | ACTIVE — Updated alongside every Final-1 PR; pending member signatures at evaluation |

> **Governance Standard (§C.8.4)**: Entries record the engineering activity, human architectural direction/decision, AI assistance used, and concrete verification gates checked. Historical Mid-1 entries (`2026-08 -> 2026-10-22`) remain archived verbatim in [`docs/mid1/ai-usage-log.md`](../mid1/ai-usage-log.md).

## Consolidated Final-1 Activity Ledger (Post-Mid-1 Iteration 2)

| Date | Milestone / Task | Human Direction & Decision | AI Assistive Tool & Mode | Verification & Acceptance Gate |
|---|---|---|---|---|
| **2026-10-22 -> 2026-11-16** | F6 Unicode Span Containment, CLI Error Hardening & M3 Guarded LibCST Core | Enforced exact byte/char coordinate mapping across UTF-8/BOM/CRLF fixtures (`col_to_byte`/`byte_to_col`), CLI exit-code-2 containment, 6 node-level LibCST ops (`transform.py`), CPython pre-write `compile_gate.py`, and `patchwork-sandbox:final1` Docker isolation (`PR #26`, `PR #28`). | Claude Code / Castor / Antigravity (Gemini) | Verified `ruff`, `pyright`, `tests/m2/test_f6_contract.py`, `tests/m3/` (`14/14` mutation adequacy, live Docker sandbox tests). |
| **2026-11-17** | Initial 2×2 Factorial Prototype (`final1_baseline_comparison.json`) | Built initial host-to-container RPC bridge and 10-instance × 4-arm ReAct experiment (`PR #30`); human trace audit flagged bespoke tool exposure confounds, concurrent KV contention, and tokenizer approximation gaps for redesign. | Antigravity / Gemini + Castor / Qwen | Diagnosed architectural confounds directly from trajectories (`final1_baseline_comparison.json` retained strictly as pre-remediation historical artifact). |
| **2026-11-18** | Literature-Grounded Architecture Revision & Invisible `str_replace_editor` Parity (`PR #33`, `b856119`) | Directed replacement of DFS MRO with C3 linearization (*Barrett et al., OOPSLA '96*); refined M2 fence/URL sanitization and added injectable vLLM `/tokenize` token counter; redesigned M3 into invisible structure-backed `str_replace_editor` (`editor.py`: `literal` vs `structured`, unique indent rescue, `compile_gate`, LibCST `SiblingScopeGuard`); pruned legacy concurrency monitor/shims and closed stale PRs/branches. | Antigravity / Gemini (with OpenAlex/web primary citation checks) | `uv lock --check`, `ruff`, `pyright` (+ `benchmarks`), `383 passed` in `pytest`, GitHub Actions CI green on `PR #33`. |
| **2026-11-19** | M1 Symlink Resilience, `dual-tool-v2` Parity Sweep & 48-Rollout Baseline (`PR #34`, `1a90959`) | Fixed `m1_graph/ingest.py` to skip inaccessible host/WSL LXSS symlinks/reparse points as `SkippedFile(..., "unreadable")` cleanly (`openlibrary-111347e` `WinError 1920`); stabilized `BRIDGE_CONTRACT_VERSION="dual-tool-v2"` (`step_limit=45`, `max_tokens=16384`, working-tree diff rule); executed 3-instance struggle smoke then `--resume`d across all 12 cached SWE-bench Pro V2 instances × 4 arms (`48` sequential rollouts, `11/12` = `0.9167` per arm) and audited all 48 trajectories for zero diff pollution / zero `str_replace_editor` errors. | Antigravity / Gemini + Local vLLM (`qwen3.8-27b`) | `uv lock --check`, `ruff`, `pyright` (+ `benchmarks`), `384 passed` (`test_ingest_skips_inaccessible_stat_and_read_oserror` discriminator), vLLM `/tokenize` (`fallbacks=0`), Prometheus `/metrics` (`prefix_cache_hit_rate=0.88331`, `preemptions=0`), GitHub Actions CI green on `PR #34`. |
| **2026-11-19** | Final-1 Versioned Documentation Set, Mid-1 Freeze, Case Study, Live Demo & Report v2.0 | Directed freezing `docs/mid1/` back to Week-8 commit `8fa3386` per *FYP Handbook 2026* §C.5.1, establishing `docs/final1/` (Exit Gate 3 + Form 4/5/10/12/13 deliverables), writing `benchmarks/final1_demo.py` + `case-study.md`, and compiling Final-1 Report v2.0. | Antigravity / Gemini | All numbers cross-checked directly against `1a90959` outputs, `m1-acceptance.json`, `m2-e1.json`, `final1_dual_tool_factorial.json`, `final1_demo.py`, `ruff`, `pyright`, `pytest`, and XeLaTeX build logs. |

## Pending Human Signatures

| Member | Roll No | Signature | Date |
|---|---|---|---|
| M. Abdullah Ali | `23i-2523` | `______________________` | `____________` |
| M. Abdullah Aamir | `23i-2538` | `______________________` | `____________` |
| M. Ibrahim Kiani | `23i-2536` | `______________________` | `____________` |
| Supervisor (Ms. Saira Qamar) | — | `______________________` | `____________` |
