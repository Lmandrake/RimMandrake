# MACBENCH_HANDOFF_202612162200 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612140155`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
A detached `claude -p` fleet on the Work Desktop works and is fast: 12 setsid'd bash loops, each in its own `--local` clone, claiming queue items by atomic `mkdir`, one fresh session per item, publishing through `~/ClaudeWork/rimmandrake/scratch/macpublish.sh` (which restores a temp control store so `./publish` works on the Mac). It settled the whole waste-read ticket (337 files, 126 fixes) in about six hours. Reuse `~/ClaudeWork/rimmandrake/waste_run/` (worker.sh, brief_*.md, status.sh, fixup.sh) rather than rebuilding it (filed: LESSONS).

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Waste-read ticket `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT` closed at `0d95e75fc9`: all 365 queue entries settled, 126 test-first fixes. Record: `design/specs/2026-12-11-waste-reads/2026-12-16-desktop-fleet-result.md`. Positions 258–365 got a light Sonnet pass on his card "Finish at lower cost".
- Publish-tail cuts landed (lint changed-only `d5abff26f0`, fetch cuts `880b9c58d6`, DLL skip `41c0bf4684`) with corrections (nightly whole-ledger lint `93a02369b8`, DLL real input set `6af8933db0`); every one has a fresh read with gaps repaired. The saving [guess ~55%: ~37k s/week of door tail] is not yet seen on Archmagi's live log.
- Door-selection cuts of 2026-12-15 (`f2ce3bff4f`, `1e76275ee5`) are also unconfirmed on the live log.
- Two waste findings left for a ticket, not fixed: `first_line_before_tools.py` spends ~40 of its 87 ms per Conductor tool call importing `seat_restart.py` for three readers; `selftest_maturation_dispatch_reads.py` runs 0.25–0.44 s against its 0.2 s door budget.
- The shared ssh connection for git on Archmagi (~7–10% more of the door tail) is held by his order of 2026-12-16 ("let's not do the risky thing yet").
- Status line: accounts % left and closed-today counter landed (`8014d0dd40`, Lodestar `226201ae`); it renders in 0.6–0.8 s warm, slower than the 300 ms target.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `PUBLISH_DOOR_SAVINGS_READING` — the cuts above are landed but unmeasured live; NEXT: on Archmagi run `REPORT.md`'s `agg_tail.py` (`~/ClaudeWork/rimmandrake/tail_profile/`) over the door log from 2026-12-17 and compare the uncontended floors (10.4 s / 11.0 s before) and "which gains" selections (~14,200 per two weeks before).
- `DOOR_TIMING_STEP_FIELDS` — per-step fields (push_lock_wait_s, fetch_s, push_s, replay_s, level_s) in `door_timing.py` were not built and no ticket exists; NEXT: file it with `rimflow file` (acceptance: the door log carries the five fields) and build it.
- `SEAT_RESTART_READERS_SPLIT` — the 40 ms import finding above; NEXT: file it as a ticket citing `design/specs/2026-12-11-waste-reads/reads/.claude__hooks__first_line_before_tools.py.md`.
- `RIMMANDRAKE_RUN_SELFTEST_CLI_BRIDGE_CASES_GREEN_ON_THE_MAC` — filed 2026-12-16, open; NEXT: work it from the Mac (two bridge cases fail on a missing control db).

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- A `pgrep -f` pattern that does not match the real command line reads as "nothing running"; my relaunch started 12 loops beside 12 live ones (filed: LESSONS).
- `claude -p` may wrap its required RESULT line in backticks; parse with `grep -o`, not `^RESULT` (filed: LESSONS).
- `tail -F` on a file edited with `sed -i` replays old lines as new events; follow it by line count (filed: LESSONS).
- GitHub ssh port 22 resets from the Work Desktop under many pushers; port 443 works (filed: LESSONS, by waste worker w11).
- A question from him is not an order: answer and propose, never change running work (see: auto-memory `question-is-not-an-order`).

## Commits

```
a288683605 outside-reviewer: flag scene-library boundary and log scan
0e7a29fb8e scene-library boundary: fix Dialog_NewFactionSpawning answer and scene_names verbs
94b829ceb5 modledger: run.end of ended pilot runs (Dispatch step)
1c3ace62a4 ledger: RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_ELEVEN release
8c7e0594a6 outside-reviewer: PREFLIGHT on Archmagi
9c751dedd9 modledger: Ignition HOLDER.run-1797456279 checkpoint after RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_ELEVEN
1e57edd1ab selftest_walk_dense_stage: cover AllThings mutation on DeSpawn, resave call order, and strict declared-only check
15a6a766d9 ledger: RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_ELEVEN renew
6b430f27d5 ledger: DISPATCHER notes (1)
c0d0100522 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
b897c67bee ledger: RIMMANDRAKE_SIGNAL_WATCH_ONE_FAILED_READ_OF_FLAGS_JSON_DURING close, timers incident note
238d5331a1 lesson: a read that lands inside a replace on drive D finds no file
e511cf7f39 test(signal_watch): guard sanity_item against unrelated and wrong-end alarms
323fd77f71 RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_ELEVEN: advance scene.py site_watch window after calm establishes quiet site, bump Ignition walk save to R11
22931cb25c outside-reviewer: PREFLIGHT on Archmagi (WSL)
b744f68929 ledger: RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_ELEVEN renew
e521321607 RIMMANDRAKE_SIGNAL_WATCH_ONE_FAILED_READ_OF_FLAGS_JSON_DURING: the signal watch reads once more before it calls itself blind
31a83175cd ledger: RIMMANDRAKE_PORT_IGNITION_SCENES_ONTO_QUIET_RANGE verify
3378df12a4 ledger: DISPATCHER notes (1)
77c06a7528 ledger: RIMMANDRAKE_PORT_IGNITION_SCENES_ONTO_QUIET_RANGE close
... 5541 more: git log --oneline 32d1b879fd..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

