# BOUNDARY: the test queue's idle filler, Design Version 0.1.0

Code: `fill_plan`, `pause_applies`, `pause_text_for`, `pause_refusal`, `worker_hold`, `set_worker_hold`, `reconcile`, `admit` and `games_reading` in `src/RimMandrake/Utils/testq/testq.py`;
`repeat_holds` with `done=True` in `fill_rank`, and `done_hold` and `merged_red_hold` in `src/RimMandrake/Utils/testq/repeat_guard.py`;
`game_pause_text_for` and `game_pause_refusal` in `src/RimMandrake/Utils/testq/pipeline_admit.py`; the pause line of
`rerun_job` in `src/RimMandrake/Utils/testq/fault_monitor.py`; the GAME_PAUSED, ORDER_HELD and HELD states of `lane_state` in
`src/RimMandrake/Utils/testq/steward.py`. Item: `RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY`, written
Mon 2026-11-30, 7:06 AM PST. This page holds only the promises of that item. Each promise has a test of its name in
`src/RimMandrake/Utils/testq/selftest_fill_game_work_pause.py`.

## The failure that happened

- On 2026-11-29 and 2026-11-30 the game work pause was on (`list_dispatch.py status`: "game work is paused ...
  advancing: Pyrelands, FlowWorks"). In those two days the idle filler queued `Scarlands guard chains=chotrix` 37 times
  on SteveDesktop, and guard jobs of twelve more mods that do not advance. The owner saw it twice.
- The ticket lane reads the pause (`list_dispatch.game_work`). The filler did not. The one rule that kept a test job of
  a mod that is not live off SteveDesktop was the SteveDesktop work switch, and he lifted that switch on 2026-11-29.

## ACCEPTS (the only inputs this is built for)

- **the-pause-setting.** The `game_work_pause` key of `src/RimMandrake/rimflow/list_dispatch.json`, read through the
  ticket lane's own reader, `list_dispatch._game_pause_setting`, loaded by path. A test names its own file in
  `RM_GAME_PAUSE_FILE`.
- **the-live-queue.** The pause binds the live queue (`TESTQ_QUEUE` unset, or the live path), or a queue whose test sets
  `RM_GAME_PAUSE_FILE`. A selftest's own queue without that variable is not the live lane (the rule of
  `switch_applies`).
- **the-findings-decisions.** Active `merge` decisions in `infrastructure/state/findings/decisions.jsonl` (or
  `FINDINGS_FOLD_DECISIONS`), matched to `(mod, chain)` through `findings_fold.row_key` and `findings_fold.signature`
  over the mod's finished `DONE` records, and checked against the ledger's item states (`proposed`, `ready`, `doing`).

## DOES NOT SURVIVE (not promised)

- **a-submitted-job.** A job that a pipeline run, the visit feed or a person submits is not refused by the pause. Only
  the queueing that the lane does by itself asks it: the idle filler and the fault-window rerun.
- **a-job-already-queued.** A filler job that was pending or running when the pause began runs on. Cancel it with
  `testq.py cancel`, with the pause as the reason.
- **a-change-outside-the-read-paths.** A change that could alter a held chain's result outside the paths that
  `done_hold` reads (a game setting, a save, another mod the chain loads) does not release it. A submit by a pipeline
  run or a person runs it.
- **a-harness-commit-releases-all.** `repeat_guard.HARNESS` names whole folders (`testq`, `modcheck`,
  `infrastructure/stevedesktop`), so any commit there releases every held chain once. Measured on the 38 Scarlands
  `chotrix` runs of 2026-11-29/30: the rule would have held 26 of them.
- **a-mod-name-in-another-spelling.** The advancing list is compared by exact mod folder name, as
  `list_dispatch.game_work` compares it.

## PROMISES (each one is owed a test of the same name)

- **filler-obeys-the-game-work-pause.** While the pause is on, `fill_plan` of a mod that is not in its advancing list
  reads verdict `game_paused`, and the text names the pause and the advancing mods. The fault-window rerun queues no
  job of such a mod. The fill plan of an advancing mod passes, and a job that a pipeline run submits for an advancing
  mod passes. An Ops job is never refused. With the pause off, or with no pause key, the filler fills as before. A
  pause that cannot be read, or that is malformed, admits nothing, and the text says `could not look` with the cause.
- **steward-reads-the-pause-as-settled.** When every mod of the filler's list reads `game_paused`, `switched` or
  `held`, and at least one reads `game_paused`, the steward's state is GAME_PAUSED: settled, never a fault, and never
  IDLE_EMPTY. So the steward opens no lane incident and starts no repair run for an idle lane during the pause.
- **steward-reads-order-refused-mods-as-settled.** When no mod of the filler's list reads `game_paused`, and every mod
  reads `held` or `switched` (his hold, the one-mod rule, the host switch), and at least one reads `held`, the
  steward's state is ORDER_HELD: settled, never a fault, never IDLE_EMPTY. A mod that no order refuses keeps the lane's
  own state. The failure: 2026-12-05 21:45Z, the pause read off on the steward's host and "NOT ADVANCING" refused every
  mod; IDLE_EMPTY raised the lane at T+30 and woke a repair run (item
  `STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YDVPHS`).
- **steward-reads-an-order-held-job-as-no-stall.** A ready pending job that an owner order holds at admission
  (`testq.hold_refusal`: his hold, the one-mod rule, the host switch, the raid pause) is not READY. The steward reads
  the state that the lane would have without that job, names the job in `held` and in a note on the reason, and keeps
  the cause key unchanged. A refusal that could not look is no order: its job stays READY, a fault after the grace. A
  READY reason names the wait that admission recorded for each job (`admission_waits.json`). The failure: 2026-12-04,
  a GimmeSomeSlack job left the advancing list 2 s after it was queued, and READY raised the lane and woke a repair run
  (item `STEVE_LANE_UNSTICK_STALLED_UNOWNED_READY_QWVYRZ`).
- **steward-reads-worker-held-games-as-no-stall.** A live non-testq `host_guard` driver (`guard: ...`) or a live `./pipe off game:<g>` hold (`pipe hold: ...`) defers admission on a SteveDesktop worker. `worker.py status` reports that hold in `deferred_by`, and `worker.py start` returns `EX_BUSY` with `deferred: true`. `testq.admit` writes that hold to `worker_hold` and clears it once the hold ends or a non-deferred busy worker appears. When every eligible Steve game (`steve_lanes`) has a live `worker_hold`, `steward.lane_state` reads `HELD` (settled, never a fault, never `READY`). In that state `games_reading` marks each held game `held` with `free_beside_work` empty, and `fill_plan` reads `busy`. When any eligible Steve game stays free beside a ready job, or a non-deferred `EX_BUSY` attempt holds a worker, the lane stays `READY`. `TICK_STOPPED` still outranks `HELD`. On 2026-12-11, live BENCH runs held Steve1 and Steve2 via `host_guard`, `admit` dropped the defer, and `READY` spawned `STEVE_LANE_UNSTICK_STALLED_UNOWNED_READY_QWVYRZ_R2`.
- **late-guard-held-running-job-reads-held-not-running.** A running SteveDesktop job can end `REFUSED`/`GUARD_HELD` on an attempt. If `testq.reconcile`'s `start --retry` gets `EX_BUSY` with `deferred: true`, `testq.reconcile` writes `worker_hold` for that game. While `lane_running` is non-empty and the worker is not busy, `testq.admit` keeps that `worker_hold`. `testq.admit` updates it from `deferred_by` when present, and clears it when `busy` is true or a fresh attempt starts or finishes. `testq.games_reading` marks a game with both `lane_running` and `worker_hold` as `held`, naming its waiting `job`, with `both_busy` false. `steward.lane_state` leaves deferred running jobs out of `RUNNING`. When every eligible Steve game holds a `worker_hold`, `steward.lane_state` reads `HELD` and lists deferred running jobs beside pending jobs. Inside an open incident, `HELD` freezes `unowned_s` instead of advancing toward the 120-minute escalation to Operations. A non-deferred `EX_BUSY`, a fresh running attempt, a free game beside a ready job, and `TICK_STOPPED` keep their own states. On 2026-12-22, after Guardian recovered, `J20261222T224725Z-dc66f0` waited in `running/` on `REFUSED`/`GUARD_HELD` while HanSolo held every Steve game. That kept `steward.json` on `RUNNING` and ran the unowned clock of `STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_UNREACHABLE_FZANQD`.
- **filler-fills-no-mod-at-count-zero.** While `mod_pipeline.mods_at_once` is 0, `fill_plan` reads `game_paused` for every
  mod before it ranks a chain, and the steward reads the lane as settled. A count over 0, or one not set, fills as before.
  Evidence: with the count at 0 since 2026-12-16, the tick ranked two mods on each idle pass (39,452 processor-seconds in the
  24 hours to 2026-12-27 1:25 PM PST) and queued LeaningScrub jobs on Guardian's games.
- **no-rerun-of-a-same-result-selection.** The filler does not queue a chain again when the last finished job that
  asked for it ended DONE with a row of that chain not PASS, and nothing that the chain reads changed between that
  job's source sha and origin/main: the mod's folder and walk, the harness paths of `repeat_guard.HARNESS` and the
  companion source (`repeat_guard.DONE_READS`). The reason names what lets it run again. After a change in the mod's
  source or the harness, it is queued. A change in another mod or in prose does not release it. A kind B or C chain
  with runs left on its code version (`tagged_repeats`) may repeat. A source sha that cannot be read holds nothing. A
  submit (`repeat_holds` without `done`) is not refused by this rule.
- **filler-holds-chain-merged-into-open-repair-three-days.** The filler holds a failing chain when the findings judge
  has active `merge` decisions for that chain's `FAIL` rows into the same open repair item (`proposed`, `ready`, or
  `doing`, never the standing lane item) on at least three distinct UTC calendar days within any seven-day window, even
  when unrelated commits touch the mod or harness. The hold reason names the open repair item, its state, the merge
  days, and what releases it. The hold releases when the item leaves `proposed`/`ready`/`doing` (`built`, `validated`,
  `done`, `dropped`, `superseded`, or absent), when a commit after the failing run names the item as a whole token and
  changes at least one non-inert path that the chain reads (never a commit that touches only `decisions.jsonl`, a
  selftest, or non-walk prose), when a later finished run of the chain has no `FAIL` rows, or when `undo` or a later
  non-merge decision brings active merge days below three in seven days. A `memory` annotation keeps its standing
  `merge` active. Fewer than three distinct days within seven days, an unreadable ledger, or an unreadable git history
  holds nothing. A submit (`repeat_holds` without `done`) is never refused by this rule. On 2026-12-07..11, FlowWorks
  `core_live_rows` failed repeatedly and merged 21 signatures over four days into `walk_wait` item
  `RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS` (`proposed`, unclaimed since 2026-11-23), repeating
  filler runs and daily judge reads with no fix moving (`RIMMANDRAKE_ROUTE_UNWORKED_REPAIR_ITEM_FILLER_REDS_DAILY`).
