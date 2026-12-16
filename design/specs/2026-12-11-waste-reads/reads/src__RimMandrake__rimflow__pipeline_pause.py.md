# Whole waste read: pipeline_pause.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 97.
Read all 352 lines (17,256 bytes) at origin/main `19e24fe70c5143123879ae4670931c5428661cb6` on
2026-12-16, 08:00–08:21 PST, by a detached waste worker on the Work Desktop (macOS). Source SHA256 before:
`c58086075c84e4e96155600bd46e7b5601650b7bcfde50634ad2fe1ec0dcc0db`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`,
2026-12-07 (cleanCount 4), before the rule date, so this read was owed. The later flag in
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-16T15:20Z, fail-closed `control_snapshot` import,
landed as `fbdbc32794`) is a fix record, not a waste read; it stays as debt and this read does not clear it.

## Recurring callers

`maturation_dispatch.py` imports it at module level; the tick (`rm-maturation-dispatch.timer`, every 60 s) calls
`expire`, `state`, `reason` and `summary` once per tick, and `forecast_roles` calls `state` once per due slot.
`list_effect.py` (`rm-list-effect.timer`, 15 min), `list_dispatch.py` (`rm-list-dispatch.timer`, 10 min),
`follow_through.py` (daily 18:00), `red_dispatch.py`, `quiet_scan.py`, `role_launch.py` (`rm-dispatcher.service`
roles), `outside_review_lander.py`, `left_open_continue.py`, `mod_next.py`, `art_eval/auto_judge.py` and
`control.py` (pause.json import) call `blocks`/`state`/`load`.

## Measurements

Against a control store restored from `infrastructure/state/control/acts.jsonl` (1,207 acts) with no pause.json:
one `state()` call costs 1 SQL query on the control store; 38.2 ms cold (first import of `control`), 1.26 ms warm
(mean of 100). No repeated work inside one call. `expire()` reads pause.json once when nothing is due and a second
time under the lock only when something is due: correct double-check, not waste.

## Findings

- **Two deciders of one fact, rot, fixed.** `pipeline_pause.key` was a byte-for-byte copy of `mod_owner_hold.key`
  (1 body line, identical; the docstring itself said "mod_owner_hold's key, so a concept path and a mod name agree").
  `role_launch.owner_held` checks the hold with `OH.key` and the pause with `PP.key` on the same concept, so a change
  to one copy would make a hold and a pause name different mods. `key` is now imported from `mod_owner_hold` (which
  imports nothing of the pipeline, so no cycle). New check `one decider of a mod's key` in
  `selftest_pipeline_pause.py` failed on the old code and passes on the new.
- **Production-dead writer, listed.** `pause()` writes the retired pause.json; its only callers are selftests
  (`selftest_pipeline_pause.py` 8 calls, `selftest_list_effect.py` 1, `selftest_idle_upkeep_cadence.py` 1): 0
  production callers (`grep -rn "PP\.pause(\|pipeline_pause\.pause("` over `src`). The verb `pause` writes the
  control store instead (`maturation_dispatch._pause_verb`). Not removed: the tests use it to stage an "old entry
  still holds" pause.json, a rule the module keeps on purpose; removing it needs those tests to stage the file
  another way. `resume()` keeps 1 production caller (lifting an old entry) and `expire()` 1 (the tick).
- **Dead branch in a caller, listed.** `control.py:4028` reads `PP.load_file() if hasattr(PP, "load_file") else
  PP.load()`; `pipeline_pause` has no `load_file` (0 definitions), so the first arm never runs. Outside this file.
- **Unused parameter, polish.** `summary(st, now=None)` never reads `now` (1 caller, which passes none).

No unbounded growth was measured: pause.json `history` grows only on `pause`/`resume`/`expire`, and with 0
production `pause` callers the retired file gets at most one resume and one auto-resume per old entry.

## Tests

Before: `selftest_pipeline_pause.py` ALL PASS (79 PASS). After: ALL PASS (80 PASS, the new check included).
Callers after: `selftest_role_launch.py` 0 failure(s), `selftest_list_effect.py` ALL PASS,
`selftest_mod_next.py` 0 failed, `selftest_red_dispatch.py` GREEN (0 fail).

## NOT READ

The live pause.json on the Linux dispatch host: COULD NOT LOOK (`MD.sdir()` resolves under `/mnt`, read-only on
this Mac), so its size and history length are unmeasured. The SteveDesktop branch (`control_snapshot.use_snapshot`
true) was not run: `use_snapshot()` read False here. Timer enablement and tick counts per day were not measured.
