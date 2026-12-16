# Whole waste read: time_budget_lint.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 76.
Read all 433 lines (22,228 bytes) at origin/main `222b012721ca26fe571ecab46f9d8a8cb80d2ba5` on 2026-12-16
(07:50–08:05 PST) by detached waste worker w3 on the Work Desktop. Source SHA256 before the fix:
`d06950ac8e15eb7e2c4473565bbcd6548be156fbcf760ad6b9565914e150e764`; newest source commit `59fb3589ea`.

## Before the read

The newest clean records were `infrastructure/state/code_review/BENCH.jsonl` (2026-11-28) and
`OUTSIDE_REVIEWER.jsonl:178` (2026-12-01); both predate the rule date, so the read was owed. The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-04, prune rewrote the baseline) remains debt; the
current `prune` keeps only baseline values matched one-to-one, which answers that flag's text, but this read does not
clear the flag or declare the file CLEAN. No reads/ report for this file existed.

## Callers

- `publish_tree_checks.json:49`: the lint's own form row, run at `./publish` when one of its inputs changes
  (recorded at 4.4 s). This is a landing path, so a finding is significant.
- `style_door.py::time_budget`: `scan(repo, files=<changed>)` plus `judge`, on every landing's changed files.
- Queue timer chain: `rm-clone-return.timer` → `detached_helper.py` → `guiding_prose.py` → `publish.py` →
  `style_door.py` → this file. Static may-run evidence; enabled timers were not measured (macOS: no systemd).

## Measured findings

- **Evaluation and unparse of non-budget names, wasteful, fixed.** `_Py.add` received an already evaluated value:
  every function default, assignment and call keyword went through `_num` (an `ast.walk` and, for numbers, a
  `compile`+`eval`) before the name test discarded it, and `visit_Call` ran `ast.unparse` on every call's function
  even when no keyword was a budget. On the live tree (587 Python files in scope, 952 budgets found) one scan made
  118,027 `_num` calls, 11,992 compiles and 230,950 unparses. After the fix the name test runs first and the call's
  text is made only for a found budget: 2,224 `_num` calls, 964 compiles, 601 unparses. CPU of the Python reads over
  the scope, three alternating runs each: 3.88/3.96/4.06 s before, 3.51/3.45/3.47 s after (about 12% less). Whole-scan
  wall times were noisy (6.15–7.36 s old, 5.05–6.48 s new); no wall-time saving is claimed beyond that range.
  Behaviour: the old module (loaded from the recorded revision) and the new one return identical budget lists (rel,
  line, scope, name, value, kind, tag for all 952) and identical red lists on the live tree; the `--list` output hash is
  unchanged (`fe997de6f4356984`). `t_a_name_that_is_no_budget_costs_no_evaluation` failed on the old code
  (152 evaluations, 51 unparses for one budget) and passes on the new (1 and 1).

## Other categories and unknowns

- `budgets_in_json` finds a key's line by a linear scan of the file per budget key; measured 0.37 s for all 1,681
  JSON files with 18 budgets. Polish, listed, not changed.
- `main --prune` opens `time_budgets.json` without closing the handle; a manual command, polish, listed.
- No dead code, second decider or retired requirement met the evidence bar: `ALSO` and the tree row's `inputs` agree
  (the row additionally lists `pipeline_tests.d/*` and `time_budgets.json`, which the lint reads as globs and baseline).
- No retained state grows: the lint writes only on `--prune`.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_time_budget_lint.py` PASS; live lint GREEN (952 budgets).
After: the selftest PASS including the new check; the live lint GREEN with the same counts and classes;
`python3 src/RimMandrake/Utils/selftest_tests_earn_their_place.py` (style_door's selftest) PASS.

NOT READ: enabled timers and real publish-path timings on the Linux seats (COULD NOT LOOK from macOS).
