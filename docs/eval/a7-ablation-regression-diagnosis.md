# A7 ablation regression — diagnosis & efficiency remedy (read-only)

Working tree of `feat/efficiency-remedy` (branched from `cabbe9a`, current `main`).
This is a **diagnostic** record; it does not mutate `benchmarks/results/` and no
GPU eval is launched.

## 1. The regression in one line

`A7_patchwork` (R=1, E=1) is the **worst** arm: it has the **lowest resolve rate
(7/10)** and the **highest per-rollout cost (≈455k tokens, +15% vs A1_react)** in
the matched 2×2 factorial. It is a net-negative ablation on both success and
efficiency, not merely a tie.

| arm           | R | E | resolved | mean prompt | mean total | mean turns |
|---------------|---|---|----------|-------------|------------|------------|
| A1_react      | 0 | 0 | 10/10    | 387,645     | 397,111    | 26.8       |
| A3_edit       | 0 | 1 | 9/10     | 350,719     | 359,062    | 23.0       |
| A5_context    | 1 | 0 | 9/10     | 391,050     | 400,555    | 22.1       |
| A7_patchwork  | 1 | 1 | 7/10     | 445,767     | 455,140    | 23.6       |

Isolated factor effects (mean prompt tokens, n=10):

- R-block @E=0 (A5−A1) **+3,406** (≈neutral; it *saves* turns 26.8→22.1).
- R-block @E=1 (A7−A3) **+95,048** (+27%).
- M3 tool @R=0 (A3−A1) **−36,926** (saves tokens; fewer `grep`/`find` steps).
- M3 tool @R=1 (A7−A5) **+54,716** (+14%).
- Joint A7−A1 **+58,122** (+15%).

The R=1×E=1 interaction is not additive: the two factors compound. The R-block
helps on its own, and M3 helps on its own (at R=0), but **together M3's
whole-node rewrite habit dominates and inverts the outcome** on the two
exact-value-assertion instances.

## 2. Why instances #2 (`6b320dc1`) and #5 (`0b621cb0`) fail in A7

Both are **exact-value / exact-shape** tests. In A1 the agent makes a **surgical
edit that preserves the exact semantics** the official `test_patch` asserts. In
A7 the agent (and M3) **rewrites a whole function**, changing an incidental
detail that the gold test pins. All `pass_to_pass` still pass (983/983, 20/20)
— only the `fail_to_pass` targets fail, confirming the failure is a semantic
drift in the source fix, not a harness/grading break.

### Instance #2 — `qutebrowser/config/configtypes.py`, hue scaling
Both arms edit `QtColor._parse_value` + `QtColor._parse_color` and update
`tests/unit/config/test_configtypes.py`. The gold `test_patch` expects
**floor** semantics: `hsv(10%,…)` → `fromHsv(35, 25, 25)` (int truncation of
`10% × 359`).

- **A1 (PASS, f2p 2/2):** `mult = 255.0/100` → kept as `int(float(val)*mult)`
  truncation. `hsv(10%)` → `35`. ✔ matches gold.
- **A7 (FAIL, f2p 0/2):** changes the shared conversion line to
  `int(round(float(val)*mult))`. `round(10%*359)=round(35.9)=36` ≠ `35`.
  The A7 test edits also wrote `fromHsv(36, …)`, consistent with its own (wrong)
  code — but the grader discards model test edits and applies the **gold**
  `test_patch`, which asserts `35`. → f2p fails.

The regression is **one token of semantics**: `int()` (floor) vs `round()`.

### Instance #5 — `qutebrowser/misc/guiprocess.py`, spawn error message
The gold `test_patch` rewrites `test_guiprocess.py::test_error` to assert a
**single** error message that both `startswith("…failed to start:")` **and**
`endswith("(Hint: Make sure … is executable)")`.

- **A1 (PASS, f2p 1/1):** keeps **one** `message.error(...)` whose string is the
  full `"<what> '<cmd>' failed to start: <err> (Hint: …)"`. Both assertions hold.
- **A7 (FAIL, f2p 0/1):** uses M3 `replace_node` on
  `GUIProcess._on_error` and **rewrites the whole method into two separate
  `message.error(...)` calls** — the base message and the `(Hint: …)` — and
  rewrites `test_error` to read `msgs[0]` / `msgs[1]`. The **gold** test still
  reads the **single** `msg.text` and asserts it `endswith("(Hint: …)")`.
  `message_mock.getmsg(error)` returns the **first** error message, which is the
  base message (no hint) → `endswith` assertion fails. → f2p fails.

M3 telemetry for this A7 arm confirms the mechanism: **3× `replace_node`**
(`GUIProcess._on_error`, `test_error` ×2), all applied, 0 gate rejections.

### Grading mechanism (why model test edits can't save A7)
`grade_patch_v2` runs the **official** `tests/test.sh` (see
`data/swe-bench-pro/v2-tasks/<inst>/tests/test.sh`), which:
1. resets every tracked test file to `HEAD` and deletes untracked ones,
2. `git apply`s the **gold** `test_patch.patch`,
3. runs `run_script.sh` + `parser.py`, resolving iff **all** `fail_to_pass`
   **and** `pass_to_pass` pass.

So any test-file edit the agent makes is discarded, and the source fix is
checked against the **gold** assertions. A7's semantic drift in the source is
therefore fatal on exact-value tests.

## 3. Root cause: `_M3_EDIT_SECTION` guides toward whole-node rewrites

`benchmarks/mswea_bridge.py:_M3_EDIT_SECTION` (lines 24–49) is the **live** M3
prompt for A3/A7 (it splices into mini-swe-agent's `instance_template` between
the `### Edit files with sed:` and `### View file content:` markers). It
**explicitly leads with `replace_node` for "a function, method, or class"** and
teaches the uniform-dedent-to-column-0 convention for whole definitions:

```
### Edit Python AST nodes with Patchwork M3:
Use `patchwork m3 mutate` for Python source edits …
# Replace a function, method, or class AST node (uniformly dedented from column 0)
patchwork m3 mutate path/to/file.py#Class.method --op replace_node <<'EOF'
def method(self, arg):
    return arg + 1
EOF
# Insert top-level import(s) at module start (or append at body_end)
patchwork m3 mutate path/to/file.py --op insert_statement --position body_start <<'EOF'
import os
EOF
# Other ops: --op replace_body | insert_statement (before|after|body_start|body_end) |
#   remove_statement | update_signature | rebind_attribute
```

This is the **opposite** of minimal-diff guidance. It makes the canonical,
easy-to-follow action "replace the whole function", which:
- encourages rewriting incidental details (rounding, message count, formatting);
- maximizes the `replace_node` unified-diff returned into the message history;
- is the direct trigger of both #2 and #5 regressions.

### What the in-container M3 CLI emits to stdout
`benchmarks/m3_bridge.py` is a zero-dep container CLI talking to a host
file-RPC worker.

- `patchwork m1 nodes <file>` → `_cmd_m1_nodes` (lines 160–213) prints a
  **text table**: `M1 file: …`, an `Imports (N)` list (line spans + first
  import line), and a `Nodes (N)` list (`<node_id>  <kind>  L<start>-<end>`).
  No source. Compact per call, but each call re-reads the whole file (base64
  over the RPC) and, on a qutebrowser file with ~50 symbols, the node table
  alone is ~1–1.5k tokens — **per call, into history**.
- `patchwork m3 mutate <file>#<Sym> --op …` → `_cmd_m3_mutate` (lines 228–315)
  prints on success (stdout): a one-line `M3_APPLIED target=… op=… changed=true
  [normalized_from=…] [post_span=…]` **followed by the full unified diff** of
  the edited region (`resp["diff"]` from `transform.mutate`,
  `difflib.unified_diff`, lines 300–302). On failure the one-liner
  `M3_GATE_REJECTED`/`M3_ERROR` goes to **stderr** (rc 2).

### mini-swe-agent history model (why both costs compound)
`minisweagent/agents/default.py` (v2.4.6): the agent keeps `self.messages`
(system, first-user, assistant, observation, …) and **`self.model.query(
self.messages)` sends the entire history on every turn — no truncation, no
sliding window** (only the *observation template* elides a single command's
output above 10k chars into head+tail). Consequences:

1. The **R-block** lives in the **first user message**, so it is **re-sent on
   every subsequent turn**. Cumulative re-send over the 20 R=1 rollouts =
   Σ `r1_tokens × turns` ≈ **1.40M tokens** (avg ≈70k/rollout).
2. Every **M3 `replace_node` unified diff** is appended as an observation and
   **re-sent on every later turn**. A 60-line diff (~1k tokens) appended at
   turn 5 costs ~1k×(remaining turns) cumulatively.

## 4. Measured token overhead

| source | mechanism | measured / bound |
|--------|-----------|------------------|
| R-block | ~3.5k-token block in first user msg, re-sent each turn | ~3.3–3.5k/rollout one-shot; ≈70k/rollout cumulative re-send; +95k measured A7−A3 |
| M3 `m1 nodes` | text node table appended each call | ~1–1.5k/call; A7 made 1 call/10 insts (rare) |
| M3 `m3 mutate` | 1-line status **+ full unified diff** appended per call | A7: 17 mutate / 10 insts; the diff (not the 1-line status) is the dominant per-call cost |
| `_M3_EDIT_SECTION` | spliced into first user msg (A3/A7) | ~450 tokens, re-sent each turn (minor but free to trim) |

Key nuance: at **R=0**, M3 **saves** prompt tokens (A3−A1 = −37k) because whole
`replace_node` edits replace many exploratory `grep`/`nl`/`sed` round-trips. The
net **A7 regression** comes from (a) the R-block being *additively* re-sent on
top of the M3-heavy trajectory, and (b) M3 inducing more, larger whole-node
re-edits (the agent rewrites a method, then a test, then re-reads — each a
large observation), which is exactly the over-editing that also breaks #2/#5.

## 5. Recommendations

### R1. Enable trajectory logging in `final1_eval.py` (enables exact measurement)
Today `mswea_bridge.py` already supports `--trajectory-out` (sets
`agent_cfg["output_path"]`, mini-swe-agent serializes `messages` each step).
`final1_eval.py` never passes it (`_build_agent_cmd`, lines 1518–1555). Add:

- `build_parser`: `--trajectory-dir` (default `None` = off; e.g.
  `data/swe-bench-pro/trajectories`), plus `--record-trajectories` opt-in.
- Thread it through `run_evaluation` → `_evaluate_one_instance` →
  `run_agent_arm` → `_build_agent_cmd`.
- In `run_agent_arm`, inside the existing `tempfile.TemporaryDirectory` block,
  write the trajectory to `<dir>/<instance_id_short>/<arm>.trajectory.json`
  (mini-swe-agent writes `{"info":…, "messages":[…]}` at `output_path`).
- Then post-process each trajectory **offline** (no GPU): count
  `len(estimate_tokens(first_user_msg)) × n_assistant` for the R-block
  re-send, and sum `len(estimate_tokens(obs))` for every M3 observation, to
  turn the §4 estimates into exact numbers for the remedy's before/after.

Make it **off by default** (trajectories are large) and record only for the
diagnosis rerun.

### R2. Tighten `_M3_EDIT_SECTION` to push minimal, surgical edits
Rewrite the section so the **default, first-listed** op is the surgical one and
whole-node replacement is the clearly-last-resort op. Concretely:

- **Reorder + relabel**: list `replace_body` and `insert_statement`/
  `update_signature`/`remove_statement`/`rebind_attribute` **first**; move
  `replace_node` to last, labeled "LAST RESORT — rewrites the ENTIRE def/class".
- **Explicit minimal-diff directive**: "Prefer the smallest op that makes the
  change. For a behavior fix inside an existing function use `replace_body` on
  the *target* function (not a whole-class `replace_node`). Never rewrite a
  method just to change one line; never change formatting, whitespace,
  comments, or unrelated statements."
- **Guard the exact-value failure mode**: "Do not alter numeric semantics
  (e.g. `int()` truncation vs `round()`), string formatting, or how many
  messages/calls a function emits, unless the issue explicitly requires it."
- **Keep the block small** (it is re-sent every turn): drop the repeated
  heredoc boilerplate, keep one short example per op class. Target <300
  tokens.

### R3. Compact M3 CLI stdout (remove the full diff from the observation)
The one-line status already tells the agent the edit was applied; the agent can
`nl`/`cat` to inspect. In `_cmd_m3_mutate` (lines 282–303):

- On success print **only** the one-line
  `M3_APPLIED target=… op=… changed=… post_span=…` and **omit the unified
  diff** (or cap it to the changed hunk header + first/last ~12 changed lines
  with a `… (+N more lines elided; inspect the file to view)` tail).
- Keep `M3_GATE_REJECTED`/`M3_ERROR` on stderr (rc 2) as today — those are the
  cases the agent actually needs.
- This removes the largest per-call observation and, because history is
  re-sent every turn, cuts the dominant A7 prompt bloat.

### R4. Cap / de-duplicate the R-block (small win, easy)
- The R-block is ~3.3–3.5k of the 3.5k budget, with the **header index**
  (imports + class member spans) up to 1k tokens and the **ranked code** the
  rest. Since it is re-sent every turn, trimming it has ×turns leverage.
  Options: (a) lower the default `r1_max_tokens` 3500→2500 for the remedy run;
  (b) in `_build_r1_header_section`, drop the per-file import list when the
  ranked code already includes those files; (c) move the long
  `<m1_m2_structural_context>` *prose preamble* (lines 1434–1442) into the
  system template so it is written once, not re-rendered per user message.
- Note the R-block is **net-positive at R=0→R=1 on resolve** (A1 10/10 vs A5
  9/10 is within noise, but A5 is strictly cheaper per rollout and turns drop
  26.8→22.1), so **keep it** — just make it cheaper to re-send.

### R5. Remove the dead M3 planner path (clarity, prevents future confusion)
`_M3_SYSTEM_PROMPT` (line 134) + `run_patchwork_m3_arm` (line 1045) and its
helpers (`_build_m3_user_prompt` 750, `extract_edit_plan` 720,
`apply_edit_plan_with_m3` 803) are **unreachable**: the only references are
their own definitions. The live A3/A7 path is
`_evaluate_one_instance → run_agent_arm → mswea_bridge.py --enable-m3` (in-
container M3 CLI). `verify_patchwork_container` (952) +
`build_container_m3_command` (909) remain live (container smoke test). Removing
the dead planner eliminates a second, divergent M3-edit prompt that could be
mistaken for the one in use, and shrinks the module.

## 6. Suggested verification gate for the remedy (do NOT run yet)

1. Rebuild `_M3_EDIT_SECTION` (R2) + compact M3 stdout (R3); unit-test
   `build_m3_instance_template` and `_cmd_m3_mutate` stdout on a fixture.
2. Add `--trajectory-out` (R1) and run a **smoke5** diagnosis (small, not the
   full 40-rollout) recording trajectories; parse them to report exact
   R-block re-send + M3 observation token deltas vs baseline.
3. Confirm on the two regression instances that the surgical-op prompting
   reproduces A1's **floor** hue semantics (#2) and **single-message** spawn
   fix (#5) — i.e. f2p passes — before a full eval10 rerun.
4. Compare mean tokens/rollout and resolve rate of A7 vs A1/A3/A5 post-remedy.

No GPU eval or result mutation has been performed for this analysis.
