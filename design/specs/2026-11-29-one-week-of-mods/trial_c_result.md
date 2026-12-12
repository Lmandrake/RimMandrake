# Trial C: a lost acknowledgement at the launch, the result and the stage move

Item `RIMMANDRAKE_RUN_LOSS_TRIAL_C_LOSE_RESULTS_IN_SCRATCH`. This page is trial C of `one_page.md` §5 beside this
page (the owner's card of 2026-11-29, after Wednesday's reset). Run on SteveDesktop, 2026-12-11, 5:45 PM to 6:20 PM PST.
The code under trial is origin/main at `75047c30af`, and the same code with this item's two repairs. Each number is
MEASURED unless it says otherwise.

## The question and the rule it answers

`one_page.md` §5: "a doubled stage move or a lost result after those repairs earns the bounded replacement comparison;
none means continue." "Those repairs" are `5f864e44a8` (a SteveDesktop run reads its host's end) and `943658365e` (a
SteveDesktop run's spend is kept).

## How the trial ran

- The instrument is `trial_c/trial_c_loss.py` beside this page:
  `python3 design/specs/2026-11-29-one-week-of-mods/trial_c/trial_c_loss.py [stage|launch|result]`.
- Each case runs the pipeline's own code on a temp tree. The code is `maturation_dispatch.tick` with its real
  `gather`, `maturation_autonomy.gameonly_and_land`, `list_dispatch._runs`, the real `land.sh` and the real
  `seat_sync.py`.
- The temp tree holds a scratch bare origin, scratch state folders and a fake launcher. The fake launcher writes a
  real run record, as a launch does before `systemd-run`.
- No real mod, ledger, run record, control store or origin decided or received anything.
- Each case loses one acknowledgement on purpose and reads what the next tick does.
- The readings before the repairs are `trial_c/before_fix_stage.log`, `trial_c/before_fix_launch.log` and
  `trial_c/before_fix_result.log`.

## Readings

| point | case | acknowledgement lost | before the repairs | after |
|---|---|---|---|---|
| stage move | `stage_ack_lost_then_sync` | land.sh pushed the move, and its exit read as a failure, so the files were put back | HELD: the tick's `sync_clone` (`restore_stale`, then `seat_sync`) brought the move back, and the replay read `MovedMeanwhile` | HELD |
| stage move | `stage_tick_killed_after_push` | the tick died after the push, with no put-back and no sync | HELD: `seat_sync` merged the dirty files, and the replay read `MovedMeanwhile` | HELD |
| stage move | `stage_ack_lost_sync_refused` | as the first case, and the tick clone's sync was REFUSED (a local commit not on origin) | the replay landed a second time. `land.sh -m` wrote the stale record over origin's. The record had the same 3 moves with a new time, and 3 landings | HELD: `MovedMeanwhile`, 2 landings |
| stage move | `stage_other_move_between_loss_and_stale_replay` | as the third case, and a run's clone landed the next move (`in_game -> in_game`) before the replay | **LOST STAGE MOVE.** The stale replay erased the run's move and the tick's first move from origin's record | HELD: `MovedMeanwhile`, and origin keeps all 4 moves |
| launch | `launch_book_lost_run_live` | the tick's book of the judge it launched (`state.json` is written once, at the tick's end) | HELD: the run record and its live unit read `live` | HELD |
| launch | `launch_book_lost_run_ended_no_result` | the book, and the run's result (it ended success with no `cycle_1` folder) | HELD, and the result was lost loudly: `hand_run_seen`, a Conductor line, no second launch | same |
| launch | `launch_book_and_record_lost` | the book and the run's record file, with the unit still running | DOUBLED LAUNCH: the tick sees runs only through their record files | same (not repaired; see below) |
| result | `result_remote_success_first_seen_no_cache` | none on purpose: a SteveDesktop lane run ended success, and the Workshop tick sees the end first | **LOST RESULT.** `_runs` classed the running record that it read before `live_status` copied the host's end, so the result read UNCLASSED and the attempt was voided for good | HELD: ENDED, counted |
| result | `result_remote_success_first_seen_record_cache` | the same, with the record cache | LOST RESULT, as above | HELD |

What the code shows that no case needed to run:

- A second end record for one run is refused: `finish` returns early, and `handoff_record` writes once per run.
- A second ledger close is refused (`model.py`, TransitionError "a SECOND one").
- A repeated forward `advance` on one clone is refused by the `order` clause and the revision compare-and-set.

## What happened in real use

- **The stale tick clone is real.** On Archmagi, `/home/mandrake/rm/dispatch` (the clone that every Maturation tick
  runs from) was not level with origin from 5:27 PM to about 6:05 PM PST on 2026-12-11. Its readings at 5:52 PM and
  6:04 PM said `sync: REFUSED`: a commit landed during the move, then a local ops_watch ledger commit not on
  origin/main. In that window, any tick act planned from the clone's record could have written a stale record over
  origin's. I did not search the past for an act landed in such a window. The tick log (`ticks.jsonl`) does not keep
  `clone_sync`, so such an act is UNMEASURED.
- **The remote first-sight fault was latent.** Archmagi's Workshop state holds 23 remote attempts voided UNCLASSED.
  Their hosts read success, and they date from 11-24 7:15 PM to 11-28 10:11 PM PST: the 23-run fault before
  `5f864e44a8`. Since 11-29 2:00 AM PST, 4 of the 76 remote lane attempts were voided, each one correctly (killed by
  a `pipe stop`). No success was voided. The reason: the Maturation tick runs about every minute. Its `gather` calls
  `live_status` on every running record, so it usually writes the host's end before the Workshop tick reads it. The
  guard was that ordering of two timers, which nothing promised.

## Repairs made in this run (each in its own code, test first)

- `maturation_autonomy._move_and_land` and `land.sh`. A tick act passes `LAND_EXPECT`: the blob that the move read of
  each landed path, except the mod ledger. land.sh checks that origin's tip still holds it, on every build. The check
  is inside its push retry loop, so a lost race is checked again. When the check fails, nothing lands, the files are
  put back, and the row reads `settling`. Page:
  `design/specs/2026-12-11-stage-act-lands-on-its-base/boundary.md`. Test:
  `src/RimMandrake/rimflow/selftest_stage_act_lands_on_its_base.py`. The test was red on `75047c30af` (2 of 4 tests) and is
  green with the repair (4 of 4).
- `list_dispatch._runs`. A remote run that is no longer live is classed by the record that `live_status` just wrote.
  Promise `a-remote-run-is-classed-by-its-hosts-end-at-first-sight` on
  `design/specs/2026-11-23-list-dispatch/boundary.md`. Test:
  `src/RimMandrake/rimflow/selftest_list_remote_end_first_sight.py`. The test was red on `75047c30af` (2 of 2: a
  success read UNCLASSED, and a host's kill read UNCLASSED, not KILLED) and is green with the repair.

## Not repaired, with the reason

- **A lost run record doubles a launch** (`launch_book_and_record_lost`). The record is made with O_EXCL before
  `systemd-run` and replaced whole (`os.replace`). No code deletes records: I searched `src/` for a remove, an unlink
  or a prune of `runs_dir()` records and found none. Only the loss of the file itself reaches this case. A guard
  would ask systemd for every unit by its name pattern on each tick. Such a guard is not worth the touch for a
  loss that needs a disk fault.

## The answer

- **Before this run's repairs:**
  - No stage move was doubled. Every replay that reached origin had the same number of moves.
  - One stage move was lost, when the tick clone's sync is refused and another writer moves the record in between.
  - One result could be lost: a remote success read at first sight. In real use, a timer ordering hid it.
- **The rule's words:** they fire. The rule says "a lost result" earns the comparison. The rule does not say "a
  doubled stage move only".
- **What the evidence says about the shape of the faults:** both faults had the shape of the week's faults. One
  reader or one landing trusted a copy that it read before a newer one existed. Each was repaired in its own code, in
  under 40 lines, with a test that was red before the repair. After the repairs, every case held except the
  doubled-launch case, which needs a lost record file.
- **Recommendation to the Conductor:** continue, with no bounded replacement comparison. The comparison would test
  whether another runtime keeps acknowledgements better. This trial found two stale-copy faults, and each closed with
  a local compare-and-set. A local compare-and-set is the repair that any
  runtime would need too. Deciding this is the Conductor's call, not
  one of the owner's six acts.

## Not looked at

- The in-game visit launch (`decide_ingame`). Per the code, its guards (`ingame_auto`, `hand_run_seen`,
  `visit_N`) have the same shape as the guards of the blind challenge launch (`blind_auto`, `hand_run_seen`,
  `cycle_N`), which the launch cases ran. The trial did not run the in-game visit launch.
- The offline builder launch after its run ends.
- A run's own `./publish` lost after its `advance`. `./publish` replays a commit with `merge-tree`, so a stale move
  conflicts and is refused. A record that never lands stays in the run's clone. The trial ran neither.
- Whether any real tick act landed in a stale-clone window before this run (UNMEASURED, above).
