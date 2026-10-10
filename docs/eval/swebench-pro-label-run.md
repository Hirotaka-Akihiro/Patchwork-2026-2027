# Run summary

## Counts

| field | value |
|---|---|
| total_held_out | 79 |
| labeled | 79 |
| reserve_count | 187 |
| function_parse_error_instances | 0 |
| wall_seconds | 719.666985 |
| cache_root | data/swe-bench-pro/workspaces |
| code_commit | 53ddf225c8f8226deba7d1e0a66299c04a9723e7 |

## Exclusions

| reason | count |
|---|---|
| (none) | 0 |

## File-count stats (labeled instances)

| stat | value |
|---|---|
| count | 79 |
| min | 881 |
| max | 1097 |
| median | 996 |
| q1 | 959.0 |
| q3 | 1042.0 |

## Timeline (deviation policy: all preceding result sets reported)

Per the pre-registration *Deviation policy*, this run is the corrected result
set; every preceding run of this pipeline over this corpus is reported:

1. **E4b-3 (anomalous)**: 0/79 labeled — all 79 excluded as
   ``workspace_failed``. Root cause: M1 builder crashed on a duplicate node id
   when a module redefines the same ``(path, qualname)`` (genuine conditional
   redefinition) instead of merging the redefinition.
2. **Fix**: ``cf1ea22`` — ``fix(m1): merge conditional redefinitions instead of
   colliding node ids``.
3. **E4b-3R (pre-refinement protocol)**: 48/79 labeled; 31 excluded as
   ``gold_file_missing_from_graph`` — mixed gold sets (non-test ``.py`` plus
   non-``.py`` files) against the two frozen rules "gold = patch files minus
   tests" and "every gold file must be a graph node" on a Python-only graph.
   This tripped the original 30%-exclusion RUN GUARD (39.2% excluded); the
   guard did its job (surfaced a systemic corpus fact), and independent
   verification showed 0 ``.py`` gold files genuinely missing from any base
   graph.
4. **Addendum A**: ``5b31d7d`` — gold-file eligibility refinement (pre-eval,
   committed before its implementation, per Addendum A item 5): eligible gold =
   non-test ``.py``; non-eligible touched files recorded in ``gold_non_python``
   (transparency, not exclusion); total-exclusions guard recalibrated to >10%
   or any ``workspace_failed``.
5. **Addendum A implementation**: ``668e3be`` — ``feat(eval): implement
   Addendum A gold-file eligibility``; then ``53ddf22`` — ``fix(eval):
   propagate gold_non_python through the pipeline`` (the ledger serialization
   carries the new field).
6. **This run (E4b-4c)**: code commit captured at run time in the
   ``code_commit`` field above; the E4b-3R ledger + summary artifacts on disk
   are superseded by this run (Addendum A item 5).
