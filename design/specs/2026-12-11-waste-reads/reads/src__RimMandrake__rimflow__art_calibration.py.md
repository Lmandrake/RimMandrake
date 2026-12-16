# Whole waste read: art_calibration.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 68.
Read all 483 lines (25,632 bytes) at origin/main `cb9f7e021a95662fa7604c74672fdafd5887ecf7` on
2026-12-16 by detached waste worker w8 on the Work Desktop. Source SHA256:
`b9e65fca26392697774546b29c42906b43a538a1cc7e67988f4d231fa963f9d0`.

## Before the read

The source matched origin/main. The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1438`,
dated 2026-12-05, which is before the 2026-12-11 rule date, so this read was still owed. Two later flags exist:
`infrastructure/state/code_review/flags/BENCH.jsonl:782` (2026-12-12, published agent configuration) and
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:82` (2026-12-12, the `CLAUSE_RE` fix, whose
recorded sha256 is the source read here). This historical waste read does not clear either flag, and it does not
declare the component CLEAN. No other worker held the file.

## Recurring caller

The queue's static timer chain (`rm-clone-return.timer` -> `detached_helper.py` -> `guiding_prose.py` ->
`role_models.py` -> this file) is only a text reference: `role_models.py:127-128` names `art_calibration.py` in a
string and does not import it [measured: grep]. The real recurring path is the dispatcher tick:
`maturation_dispatch.py` calls `judge_calibration_watch.tick()` on each applied pass. The watch starts a
`look-cal art_judge_brief` unit only when the brief's hash changed or the family reads UNTESTED, with at most
`TRIES = 2` units per brief hash and `RETRY_S = 6 h` between them. That unit runs
`refusal_contract.py calibrate --model art_judge_brief`, which runs this file's `run` (the registry row's
`model_check`). So this file is on a launch path, which counts, but it runs at most twice per brief change, not on
every firing. Importers: `selftest_art_calibration.py` and `selftest_role_models_from_store.py` only.

## Measured findings

One `run` stages 17 cases [measured: `stage()` on the selftest's fake source] and starts one Opus judge per case in
parallel (plus at most one re-ask per case). The last recorded run (registry `last_run`, 2026-12-12T16:25:20Z)
cost about $0.52 for a single case, and the module's budget note records judge calls of up to 134 s.

- **Repeated brief and input reads for each case, wasteful, polish.** For one judged case, `judge` calls `given(d)`
  twice (once itself, once through `prompt`), and `brief_text()` is read 3 times (two `criteria()` calls and the prompt
  body). Each staged PNG is read twice for hashing. Measured with call counters over `judge()` on a staged fake case:
  `given` 2, `brief_text` 3, PNG opens 6 for 3 PNGs. A case's prompt renders in 0.46 ms and `given` takes 0.50 ms on
  seven 512 px PNGs [measured: 50-run mean, `time.perf_counter`]. That is about 1 ms of repeated work per case
  against a model call that runs from seconds to minutes and spends tokens, so it is under 0.1% of the run. This
  finding is listed as polish, not fixed: the change would not reduce spend or wall time that anyone can see.
- **Unbounded growth: none.** The file writes only `$RM_CALIBRATION_RESULTS` (overwritten, not appended) and a
  temporary directory that is removed at exit.
- **Dead code: none found.** `planted()` has no import caller, but the registry row's `planted` list is kept equal to
  it by `selftest_art_calibration.py:96`. The module-level `MODEL` `__getattr__` is read by
  `selftest_role_models_from_store.py:178`. The `pilot` branch of `card_of` serves 6 of the 14 regression rows, and
  the `spec` branch serves 8 [measured: count over `infrastructure/state/art_eval/regression.jsonl`].
- **Duplicate decider: none found.** The model and effort come from `role_models.read` (the one store reader). The
  re-ask and contract check call `refusal_contract.check` and do not reimplement it.
- **Stale requirement: none found.** The `taste` skip, the `card_sources` sibling runs and the flyer frame roles all
  serve rows and planted cases that are live in `art_calibration.json` and `regression.jsonl`.

## Tests

`python3 src/RimMandrake/rimflow/selftest_art_calibration.py`: PASS, 0 failures (55 ok lines), before the read.
No code changed, so nothing ran after a change.

## What is NOT READ

- A real `run` with Opus judges was not made. It spends, and it needs the art-eval runs under the agent storage
  root, which are absent on this Mac (`/Users/mandrake/ClaudeWork/rimmandrake/art_eval/runs` does not exist). The
  per-case wall time and token spend are COULD NOT LOOK here; the figures above come from the registry's last run.
- How often the watch really starts this unit (enabled timers, brief-hash changes per day) was not measured.
- `refusal_contract.py`, `role_models.py`, `spend_watchdog.py` and `judge_calibration_watch.py` were read only at the
  lines this file calls.
