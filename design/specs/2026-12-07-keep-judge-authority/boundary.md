# BOUNDARY: a judge keeps the authority its last calibration earned; a file edit near it does not switch it off

Code: the calibration part of `src/RimMandrake/rimflow/refusal_contract.py` (`status`, `stale`, `calibrate`) and the
watch `src/RimMandrake/rimflow/judge_calibration_watch.py` (called from the tick, `maturation_dispatch.py`). Tests:
`src/RimMandrake/rimflow/selftest_judge_authority.py`, one `t_` test per promise, with the promise's name.
Item: `RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES`. Conductor's order, 2026-12-07.
Replaces the rule of `design/specs/2026-11-30-judge-calibration-folder/boundary.md` and of the README of
`infrastructure/state/judge_calibration/` that said an edited brief makes its row read UNTESTED at once.

Why (measured 2026-12-07 9:45 AM PST): 12 of 18 judge rows read UNTESTED, so twelve judges refused into the air
(`refusal_contract.advisory`). A row's `brief` listed whole code files (`coverage_judge.py`, `judge_beside.py::prepare,look`,
`dispatcher_schedule.json`, role files). Those change on most days, and each change reset the row. Eleven rows were reset
today; ten had last run with every planted case as planted. Hand recalibrations of 2026-12-05 were lost in two days. Only
the tick recalibrated, and only `blind_round` and `code_fix`. Nothing rang when a family fell to UNTESTED. The user,
6:33 AM PST 2026-12-07: "If there are checks for hashes and fingerprints based on guiding documents, they may fail (and we
shouldn't be doing things like that anyway)."

Offline simulation: no. The status reader and the watch are small deterministic code. The tests run the real code on a temp
registry, a temp brief file and a fake launcher.

## ACCEPTS

- A registry row with a recorded `status` (a model_check family, or a free_check row in a single-file registry), the
  `hash` of its `brief` at the run that earned the status, and the `brief` list that names the judge's own words.
- A brief entry `path::root,root` (brief_text.py): a prompt file whole, or the module-level statements that the roots reach.

## DOES NOT SURVIVE (not promised)

- A change to the judge's inputs that the brief list does not name (the room builder, the packet fields, the model flag
  outside the launch spec). The row keeps the status and starts no run. Name such code as a root when it is the judge's words.
- A recalibration unit killed by a system failure. That killed unit spends no try (its key stays at the same tries); the day-long alarm
  rings if the row stays unfinished.

## PROMISES (each one is owed a check of the same name)

- **a-code-edit-near-the-brief-keeps-the-status.** A row that reads CALIBRATED still reads CALIBRATED after an edit of a
  code file that its old brief list named. Danger guarded: the 2026-12-07 loss of ten earned statuses to file edits that no
  model reads.
- **an-edit-of-the-judges-words-queues-a-calibration-and-keeps-the-status.** After an edit of the text the judge reads, the
  row still reads CALIBRATED (`stale` reads True), and the watch starts one calibration unit for that family at that brief
  hash, with no hand. A second watch pass at the same hash, while the unit lives or after its tries, starts no second unit.
  Danger: a paid run per tick, and a judge that never earns its status back.
- **a-failed-run-removes-the-status.** `calibrate --model <family>` that ends FAILED writes FAILED and the brief hash it ran
  at; `advisory` then reads True. A FAILED row is not run again at the same hash (the same words fail the same way).
- **a-run-with-no-verdict-removes-nothing.** A run that ends UNTESTED (a planted case did not run, a transport fault) on a
  row that read CALIBRATED or FAILED keeps that status and hash, and records the attempt in `last_attempt`. Danger: a
  network fault or a kill taking a judge off that earned its status.
- **calibrate-never-resets-a-row.** `calibrate` (any form) writes no `UNTESTED`, `was` or `reset_at` for a row because its
  brief hash moved. `calibrate --no-run` writes nothing and prints `stale` for such a row.
- **a-failed-or-long-untested-family-rings-one-alarm.** A family that reads FAILED, or UNTESTED for more than a day, or whose
  recalibration is unfinished more than a day after its words changed, raises the alarm `REFUSAL_NOTHING_COULD_EVER_PASS`
  (the fixed id; one row per family, subject `calibration:<family>`). A repeat updates the row and tells nobody again. A
  family back to CALIBRATED at its current brief closes the row. Danger: twelve judges refusing into the air for days with
  nobody told.
- **a-renewal-held-by-a-stop-rings-nothing-and-clears-its-row.** A STALE or UNTESTED family with no live unit, while a
  stop refuses every watch unit (`control.blocked` on the look_cal watch spec), starts no unit, rings nothing, closes
  its open row ("held by a stop, not a refusal: <the stop, with its act id>"), and its day restarts each held tick, so
  a renewal still unfinished a day after the lift rings as before. A FAILED family still rings under a stop. Danger:
  his intended stop rang the Conductor as a refusal nothing could ever pass, 10650 trips on coverage_judge (incident
  refusals-20261221212234, 2026-12-21).
- **the-look-rows-name-prompt-text-not-code.** No row's `brief` names the harness that runs its own cases
  (`*_calibration.py`, `look_judge_calibration.py`); the six look rows name `judge_beside.py` by the roots that hold the
  judge's words (`JUDGE_INSTRUCTIONS`, the lane-2 text, `judge_launch_spec`), not `prepare,look`.

- **the-watch-unit-calibrates-one-family-and-publishes-its-row.** The watch unit (`maturation_dispatch.py
  look-cal <family> --watch`, `look_cal_worker(..., watch=True)`) checks that the clone's brief hash matches the
  watch key before spending. The watch unit then runs `calibrate --model <family>`, records each family's post-run
  `stale` state against the clone's brief hash, publishes only that family's row, and writes the result under the
  watch's own folder, never the card look's `result.json`. When an attempt gives no verdict, the row records only
  `last_attempt` and stays stale. The publish message then reports an attempt with no verdict instead of claiming the
  family calibrated after its words changed.

- **a-planted-look-calibration-passes-the-one-mod-rule-as-pipeline-work.** A look calibration on planted cases
  (`look_judge_calibration.py`, `art_walk_look_calibration.py`) routes through `judge_beside.prepare` and
  `judge_beside.look` with `work="pipeline"`, no pinned live game, no mod or stage game-content scope, and the local
  host pinned as `machine` when no explicit machine is given (since `judge_beside._judge_process` runs locally), so
  it passes `one_mod_rule` and mod/stage pauses even when its fixture mod (`PitFittings`, `MarkWeather`, `DrakeFacings`)
  is not on `mod_pipeline.advancing` and runs to a sealed verdict; watch units (`maturation_dispatch.look_cal_unit(...,
  watch=True)`) likewise launch with `work="pipeline"` and no `stage:blind_challenge` scope. Real game work of the same
  mod (without `work="pipeline"`, in both `prepare` and `look`) is still refused `NOT ADVANCING`, and global stops
  (`pipe off all`) or `claude_pause` on the local host refuse in `prepare` before launching any model call even when
  a peer host is open. Danger guarded: incident `refusals-20261209115519` (2026-12-09), where `router.binds=true`
  refused `live_game` and `walk_brief` calibrations as `NOT ADVANCING` after `JB.prepare` had already spent ~100 s of
  Claude Opus calls on each, and pinned `live_game`'s fake `saved-captures` game.

- **watch-units-serialize-on-the-shared-clone-and-setup-faults-spend-no-try.** `judge_calibration_watch.tick` starts at
  most one watch calibration unit at a time across all families, so concurrent units never collide on the shared pool
  clone `RIMMANDRAKE_CALIBRATE_LOOK_JUDGE_BRIEFS.det`. A unit that fails in setup before `calibrate` runs (an `error`
  result with no `out`) spends no try. While `claude_pause` is on, `default_launcher` starts no Claude-only calibration
  family and spends no try (multi-provider `code_review` still runs). `refund` resets a family's tries at its current
  brief hash so the watch can renew it once an account is open. Danger guarded: `repaired_check` and `set_down_judge`
  burning both tries in 1.5 s each on concurrent `./sync` refusals (2026-12-07 and 2026-12-08).

- **the-set-down-row-names-judge-roots-not-door-plumbing.** `infrastructure/state/judge_calibration/set_down_judge.json`
  lists `src/RimMandrake/rimflow/roles/set_down_judge.md` and
  `src/RimMandrake/rimflow/set_down_judge.py::judge_argv,ask_model,digest,build_prompt,parse,judge`, not the whole file
  `set_down_judge.py`. An edit to door or harness plumbing (`wanted`, `transcript_of_this_run`, `door_judge`, `binding`)
  keeps the brief hash unchanged, while an edit to `roles/set_down_judge.md` or the judge's prompt, launch, digest, or
  parse code changes the brief hash and marks the row stale. Danger guarded: `set_down_judge` hitting `key_mismatch`
  when `verified_pointer` overlays a non-judge edit (`4aed93d7de1`, 2026-12-09) in `/home/mandrake/rm/dispatch`.

- **readings-hash-each-distinct-brief-once.** `judge_calibration_watch.readings` takes one `brief_hash` for each distinct
  brief and gives the same family, status, stale and key as `RC.status`, `RC.stale` and `RC.brief_hash` read one family at
  a time. Danger guarded: every dispatch tick paid 34 brief hashes for 17 families, about 3.1 s, where 13 distinct briefs
  need about 0.95 s (waste read 113, 2026-12-16).

## BRIEFS NARROWED (2026-12-07; the danger each choice guards: a recalibration paid for an edit no model reads)

- The six look rows: `judge_beside.py::JUDGE_INSTRUCTIONS,LANE2_PREFIX,LANE2_SUFFIX,judge_launch_spec`. The lane-2 words moved
  from the body of `look` into the two constants, byte for byte. The harness files (`look_judge_calibration.py`,
  `art_walk_look_calibration.py`) left every brief. Not read any more: the room builder, the packet fields, the prompt
  glue inside `look`.
- `coverage_judge`: the prompt constants of `coverage_judge.py`, the two designer role files and `bar_rule.py::RULE_TEXT`.
  Not read any more: the glue text inside its prompt functions.
- `scene_look_judge_brief`: the brief, the prompt constants of `judge_cli.py` and `modcheck/judge.py`.
- `findings_judge_stop`, `operations_alarm_stop`, `rm_judge_stop`: the prompt files only. `dispatcher_schedule.json` and
  `stop_rule_calibration.py` left. Not read any more: a model change in `dispatcher_schedule.json` alone.
- `set_down_judge`: `src/RimMandrake/rimflow/roles/set_down_judge.md` and
  `src/RimMandrake/rimflow/set_down_judge.py::judge_argv,ask_model,digest,build_prompt,parse,judge`. Not read any more:
  `wanted`, `transcript_of_this_run`, `earlier_refusals`, `door_judge`, and `binding` (2026-12-09, after `4aed93d7de1`
  edited `wanted` and `transcript_of_this_run` and left `/home/mandrake/rm/dispatch` hitting `key_mismatch` against
  `origin/main` while `verified_pointer` held `3a323b5fe64d`).
- A row that was CALIBRATED at its old brief (blind_round, code_fix) kept that status and took the narrowed hash, because its
  old hash matched the files at origin/main and the words did not change (`narrowed` in the row).

## LIMITS

- A family is recalibrated at most `TRIES` (2) times per brief hash, at least `RETRY_S` (6 h) apart. Danger: a calibration
  that cannot end, paid again each tick. Evidence: the look judges' `LOOK_CAL_TRIES` of 2 (2026-12-06).
- The alarm line is 1 day (`ALARM_AFTER_S`), the user's decision of the Conductor's order (2026-12-07).
