# BOUNDARY: one look at all five games, and a starved HanSolo run moved to the machine with a free one, Design Version 0.1.2

Ordered by the owner, card 2026-12-22 8:38 PM PST: "Build a shared queue" ("Move the stuck runs, Build a shared queue, Move
now, build after"). What he saw: about 15 Guardian runs queued for Guardian's 3 games while both Archmagi games sat FREE.
His later words: "Build on it rather than inventing" (the Dispatch and Router parts) and "Make sure to leave notes in the mod
logs on what you did so future agents aren't confused."

Code: HanSolo `harness/shared_queue.py` (all of it). Tests: HanSolo `harness/selftest_shared_queue.py`, each `t_`
function one promise by name; `selftest_shared_queue.py` beside this page runs it and reads one PASS line per promise (it
reads COULD NOT LOOK, exit 2, on a box with no HanSolo clone or no /proc). No RimMandrake code changes: each machine's
`game_lock.py` queue (`design/specs/2026-12-14-queued-game-wait/boundary.md`) stays the one authority over its own games.

Offline simulation: yes. Each promise is a state of files (two machines' throwaway lock roots, two throwaway HanSolo
clones, a run folder) behind a stub for the ssh door (`HANSOLO_FLEET_SSH`, as `selftest_fleet.py`). Only the live reading
below shows real ssh between the two real machines.

## The question, answered by measurement (2026-12-23 05:15Z)

Can a run on Guardian drive an Archmagi game where it stands? **No.** Measured from Guardian's WSL:
- `archmagi-wsl:5174` and `:5175` (the bridge ports of ArchBig and ArchSmall): connection REFUSED. The bridge binds the
  Windows loopback of its own machine (`rimbridge_client`; a non-local host needs `RM_BRIDGE_CROSS_WHY` and a route, and
  none exists). `archmagi` (the Windows side): timed out.
- `ssh archmagi-wsl python.exe ...`: rc 127, no `python.exe` on the ssh session's PATH; the run kit's `rb.sh` is
  `python.exe rimbridge_client.py` on the game's own machine.
- The run kit's deploy writes `$GD/Mods` and `$U/Config/ModsConfig.xml` of the local game folders (`tools/env.sh`),
  and its saves and Player.log are local files.

So `game_wait`'s far claim (`wait --any`, `far_claims`) covers the LOCK only: a Guardian run could hold ArchSmall and still
not deploy to it, drive it or read its log. **The run moves.** The shared queue is a scheduler that reads both machines'
own queues and moves a starved run to the machine with a free game, as the Conductor did by hand for TheSump and
Contagion at 04:57Z (`runs/TheSump-20261222T175902Z/inbox/20261223T045713Z_conductor_moved_to_archmagi.md`).

Measured while making the kit move: the stock kit (`harness/run_tools/`) already serves both machines (`env.sh` picks the
machine by hostname), so a move retargets data, not code: `GAMES.md`, `tools/.game`, the tools snapshot in
`.claude/settings.json`, and `run.env`. A tool the run changed itself is kept and named in the move note; the run fixes it.
The old Guardian-only kit (TheSump's `tools/steve_old/`) hard-coded Steve1-3 and a Managed folder: no stock kit does now.

## Where the record lives, and the link down

No new record. Each machine's queue (`<lock>.queue/` beside each game's lock) stays the authority for its games; the
mover only reads both (`game_lock.py query all --json`, one ssh to the other machine) and then writes, on the target
machine only, through that machine's own `game_lock.py keep` and its own queue files. The mover runs on Archmagi (the
machine that already runs the merge step of `sync_runs.py`); it also runs from Guardian, with the same answer.

Link down: the other machine reads COULD NOT LOOK and no move is made; both local queues go on as they did. Nothing waits
on the link.

## What it reuses (built on, not invented)

- `game_lock.py query all --json` on each machine (the games, holders, `waiting`, `places_kept`, `kept_for_run`).
- `game_wait.FAR` / `_far_cmd`: the ssh targets (`ARCHMAGI_WSL`, `STEVE_WSL`), the far clones (`~/rm/bench`,
  `~/rm/runner`, `RM_FAR_CLONE_<MACHINE>`) and Guardian's `testcentre_env.sh`. A tools snapshot is never the clone read:
  measured 05:31Z, the snapshot on Guardian lacks `testcentre_env.sh`, and its query read Steve2 and Steve3 FREE while the
  runner clone read both HELD.
- `game_lock.py keep G --attempt ID` (`driver_lock.keep_for_run`, RESERVE_S 1800 s): the target game is kept for the moved
  run; only a take carrying `RM_ATTEMPT_ID=ID` passes it, and the run carries it in `run.env`.
- `game_wait` kept places (`<tid>.kept`, job = the run's label through `hs_game_lock.py`'s `RM_GAME_JOB`): the moved run's
  place on the target queue, with a ticket id older than every live ticket there, so a waiter that arrives after the look
  never stands ahead of it (the queue check of `game_lock.claim` is read before the keep).
- `walk_port.py`'s version map (Steve1 1.7.5041 with ArchBig; Steve2, Steve3 1.7.5028 with ArchSmall) for "a game like
  the one it waits for".
- `account_watch.py` (`readings`, `pick`, `no_room_text`) on the target machine, and `run_model.py` on the source: the account
  that the moved run goes on with, by the rule of every other start.
- `list_effect.conductor_need` in Archmagi's RimMandrake clone: the one line in the Conductor's log.
- `game_lock.machine_closed_text` (`machine_closed.py`): a closed target takes no move.
- HanSolo `fleet.py` (`MACHINES`, `call`, `HANSOLO_FLEET_SSH`), `label.py`, `stop_run.sh`, `start_run.sh`,
  `sync_runs.py --once`: stop, commit, copy and start are the harness's own verbs.
- `list_dispatch.host_room`'s idea (room = a free game no one waits for), not its code: HanSolo runs are not lane runs.
- Not used: `machine_route.py` (it hands a worker the route text; here no worker crosses), `work_router.canonical_game` /
  `game_host` (RimMandrake lane routing; `game_names` gives the same names).

## The commands

    python3 harness/shared_queue.py look [--json]                    both machines' games, waiters, and the STARVED runs
    python3 harness/shared_queue.py move RUN --to <Game> [--apply] [--no-start]
    python3 harness/shared_queue.py tick [--apply]                   at most one move: the longest-starved run

Without `--apply`, `move` and `tick` print the plan and write nothing.

## ACCEPTS (the only inputs this is built for)

- **a-hansolo-waiter.** A ticket whose purpose begins `SOLO: <Topic> <kind> - ` (the label `hs_game_lock.py` puts in front),
  on a game of either machine. Any other waiter (a RimMandrake lane run) is read, counted ahead, and never moved.
- **a-run-folder-of-this-clone.** `runs/<run>/` in `~/hansolo` on the source machine, with LABEL, GAMES.md, tools/.game,
  `.claude/settings.json`, and `metrics/loop.json` naming the source host.
- **an-ssh-door-each-way.** `mandrake@archmagi-wsl`, `mandrake@stevedesktop-wsl` (fleet.MACHINES).

## DOES NOT SURVIVE (not promised)

- **one-queue-ordered-across-machines.** Two machines' waiters are not put in one order; the mover gives a free game to the
  longest-starved HanSolo waiter of the other machine, and to nobody while the game's own machine has a waiter for it.
- **a-run-that-holds-a-game.** A run that holds any game is mid-work: never moved.
- **a-run-mid-session.** Moving stops the source loop (STOP and its tmux session): a session that waits is cut, and it
  starts fresh on the target from its own PROGRESS.md and inbox. Only a run whose every live ticket is a wait is moved.
- **a-kit-tool-the-run-changed.** It moves unchanged and is named in the move note; it may name the old machine's paths.
- **the-other-machines-tools-snapshot.** The target uses the run's snapshot when that path exists there, else the
  newest `rm-*-hsraid` snapshot there; a snapshot of another commit can differ in tools.

## PROMISES (each one is owed a test of the same name)

- **look-reads-both-machines-own-queues.** (`t_look_reads_both_machines_own_queues`) One `query all --json` per machine, each
  machine's games from its own clone.
- **a-machine-that-cannot-be-reached-reads-could-not-look-and-moves-nothing.**
- **a-starved-run-is-a-hansolo-waiter-past-one-full-wait.** Waited `STARVE_S` (3000 s, the wait_lock.sh limit: one whole
  wait already paid its cache wake) while a like game on the other machine is FREE, kept for nobody, and waited for by no
  one.
- **a-free-game-with-a-waiter-of-its-own-machine-is-not-offered.**
- **a-run-that-holds-a-game-is-never-moved.**
- **move-without-apply-writes-nothing.**
- **move-keeps-the-target-game-for-the-moved-run.** The keep's attempt is the run's `RM_ATTEMPT_ID` in run.env; another
  take is refused, the moved run's take passes.
- **the-moved-run-stands-first-in-the-target-queue.** Its kept place is older than every live ticket there.
- **move-stops-the-source-loop-and-hands-the-run-over.** STOP written; source loop.json names the target, state moved;
  the source tmux session is gone. The hand-over is written after the run was seen alive on the target.
- **the-source-stop-file-never-enters-the-commit-that-reaches-the-target.** The commit that the stop makes holds no STOP, and
  names a killed loop `stopped`: a copy that says `running` wins every merge.
- **the-target-account-is-chosen-before-the-source-stops.** An account that is signed in on the target, above its leave line
  and with room for the run's model, is in the moved run's run.env and in its note.
- **a-target-with-no-account-that-can-run-it-takes-no-move.** Refused with each account's reason before anything is kept or
  stopped. Accounts that could not be read are COULD NOT LOOK, and nothing moves.
- **the-arrived-run-reads-as-the-newest-copy.** The target's loop.json has a number in `at`, later than the source's, so the
  next sync keeps the target's GAMES.md, run.env and tools/.game, and `run_model.py` finds the run's model.
- **a-move-ends-with-the-run-alive-on-the-target.** The run's tmux session and its loop's process live there; an exit code
  alone is no start.
- **a-start-that-fails-on-the-target-brings-the-run-back.** The run is alive on the source, the kept game and the place are
  dropped, the target's folder is a copy with STOP, and no note there says that the run moved.
- **a-run-that-runs-nowhere-rings-the-conductor-once.** One NEEDS CONDUCTOR line with the run, both causes and the command. A
  run that came back and runs rings nobody: the output of the move says so.
- **a-run-whose-start-cannot-be-read-is-never-started-twice.** Nobody could see whether the target runs it: the source is not
  started, one NEEDS CONDUCTOR line says where to look, and the move ends with COULD NOT LOOK.
- **the-run-folder-arrives-whole-on-the-target.** Same files (rsync); GAMES.md names the target machine's games;
  tools/.game is the target game; settings name a snapshot that exists there; STOP removed; an inbox note says what
  moved and why.
- **a-move-that-fails-before-the-copy-leaves-the-source-as-it-was.** Nothing kept, no STOP, loop not touched.
- **the-run-works-on-while-its-folder-is-copied.** The whole folder goes over while the run waits for its game; the stopped run
  waits only for the copy of what changed since.
- **a-control-file-of-the-first-copy-never-reaches-the-target.** The first copy leaves STOP, DONE, `inbox/` and `loop.json` to the
  last one.
- **a-slow-copy-is-never-cut-by-the-clock.** No call that copies has a limit of time.
- **a-copy-whose-link-went-silent-ends-and-the-run-works-on.** rsync ends itself after `SILENT_S` (300 s) in which nothing at all
  came. Danger: a dead link holds a stopped run and a kept game for ever.
- **the-copy-goes-through-the-fast-door-in-both-directions.** To and from Guardian through Guardian's Windows (`LAN`).
- **a-fast-door-that-fails-leaves-the-slow-one.** The ssh from WSL to WSL carries the copy, and one line in the Conductor's log
  says why; it calls no hand.
- **a-run-that-got-its-game-during-the-copy-is-not-stopped.** A second look after the first copy, and a look at the locks just
  before the stop.
- **a-move-cut-from-outside-ends-with-the-run-on-the-target.** From the stop of the source on, TERM, INT, HUP or a closed
  output does not end the move. Without this, a move under `timeout 110` left Ignition stopped on both machines for an hour
  (2026-12-26, 7:25 PM PST). SIGKILL or a machine that goes down still cuts it: start the source again with `start_run.sh`.
- **tick-moves-at-most-one-run-per-call.**
- **a-closed-target-machine-takes-no-move.**

## The fault of 2026-12-26 (SharedBiomeEngineReview003, repaired the same night)

The run was moved from Archmagi to Guardian and no session ran for 50 minutes. Measured from the sync's journal and commits:
- `shared_queue.py` wrote loop.json's `at` as text. `sync_runs.py` `run_belongs_to` read it as a number, failed, and passed the
  target's copy over. Guardian's merge 075497eb42 (9:02 PM PST) then settled GAMES.md, run.env, tools/.game and loop.json as
  "the version of archmagi, where the run runs or ran last". Now `at` is a number, and the sync reads both forms
  (`selftest_sync.py` `test_a_run_that_arrived_and_never_started_keeps_its_new_machine_files`).
- The move did not look at the account; the failed start had no way back and rang nobody.

Live reading (2026-12-26 10:03 PM PST, real ssh, throwaway roots and locks, `start_run.sh` itself with a stand-in claude):
SqLiveA moved from Guardian to ArchSmall in 9 s, account lukas, `RUNS on archmagi`; SqLiveB, whose start on Archmagi was made to
refuse, came back in 11 s, `RUNS on stevedesktop`, ArchBig FREE and kept for nobody.

## The fault of 2026-12-31 (two moves cut after 540 s, repaired the same day)

MovingDunes (9:08 AM PST) and Light (9:39 AM) each stood stopped while Guardian pulled the folder over
ssh from WSL to WSL, and a fixed limit of 540 s cut the copy. Measured:
- MovingDunes: 659 MB, 2,254 files; 365 MB of it arrived in 14 minutes (the cut rsync went on writing for 4 minutes). Light: 285 MB,
  1,653 files; 48 MB in 11 minutes.
- The way was the cause, not the size, the load, a lock or the sync (under 90 s). Tailscale finds no direct path between the two
  WSLs (`tailscale ping`: `via DERP(lax)`, 76 to 567 ms), so the bytes went from one room to the next through Los Angeles: 20 MB took
  121 s to Guardian and 140 s back. Guardian's Windows answers directly (2 ms): 200 MB in 6 s.
- The same two folders whole through Guardian's Windows: Light 8.7 s, MovingDunes 19.3 s; back to Archmagi 46 s.

Live reading (10:25 to 10:30 AM PST, real link, throwaway locks and roots, the bytes of the two real runs, a stand-in start): Light's
first copy 14 s, then stopped, last copy 2 s; MovingDunes 43 s, then 3 s and alive on Guardian 6 s after the stop; each file the same on
both sides but the retargeted ones. The spare way carried a 2 MB run in 6 s and 5 s.

## Status (2026-12-23 07:45Z): built

Built by RIMMANDRAKE_BUILD_SHARED_QUEUE_MOVER_HANSOLO_RUNS: HanSolo `harness/shared_queue.py` and
`harness/selftest_shared_queue.py`, 13 of 13 promises pass on Archmagi (measured 07:42Z). A planted fault (no kept place
written) turns `t_the_moved_run_stands_first_in_the_target_queue` red. Game versions measured 06:38Z from each
Version.txt: ArchBig 1.7.5041, ArchSmall 1.7.5028, Steve1 1.7.5041, Steve2/3 1.7.5028, Steve4 1.7.5041; a like version is
preferred, else any free game (the owner: any free game). `tick` is on no timer: putting it on one is a Conductor act.

Found by the live look: a mod's builder run and its review run carry one label, so a waiter's run is the one live loop
of that machine with that label (a run with DONE, or loop state done, stopped or moved, is not it).

## Live reading (2026-12-23 07:41Z, real ssh, throwaway lock roots and a dummy run on both machines)

- Guardian (`~/ClaudeWork/scratch/sharedqueue/probe`, `~/rm/runner` with `testcentre_env.sh`): a rival held throwaway
  Steve3; dummy run `SqLive-20261223T000000Z` (`SOLO: SqLive review`) waited for it under `RM_GAME_JOB`, in a tmux session.
- From Archmagi, `HANSOLO_SQ_STARVE_S=1 shared_queue.py look` read both machines and STARVED `SOLO: SqLive review ...:
  move SqLive-20261223T000000Z to ArchSmall`. `move ... --apply --no-start`: KEPT ArchSmall for attempt SQ-5767468c534f,
  its place first; STOPPED on stevedesktop (session ended, its wait process ended); MOVED (snapshot
  rm-58c46162dd-20261222-hsraid; inbox note written). On Archmagi: GAMES.md ArchSmall, ArchBig; tools/.game ArchSmall;
  RM_ATTEMPT_ID in run.env; loop.json `arrived`. On Guardian: STOP, loop.json `moved`, no tmux session, the queue empty.
- A rival claim of ArchSmall: `HELD: the game is kept for run attempt SQ-5767468c534f`, rc 75. The moved run's wait with
  its RM_ATTEMPT_ID: `YOUR PLACE WAS KEPT: ArchSmall, 0 ahead of you` then `CLAIMED`, rc 0.
- Read-only `look` at the real five games (07:42Z): every game HELD, 12 HanSolo waiters, none STARVED (each either under
  3000 s or with no free game on the other machine). Nothing was moved.

The owner's question, whether a remote claim plus a remote deploy covers this: it does not (the measurement at the top):
a far claim takes the lock only, so the run moves.
