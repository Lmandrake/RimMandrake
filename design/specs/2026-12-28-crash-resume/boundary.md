# BOUNDARY: a detached run that a crash of its machine killed is resumed by itself, Design Version 0.1.0

Code: the crash part of `src/RimMandrake/rimflow/stop_resume.py` (`crash_stop`, `crash_world`, `crash_clone`,
`finish_first`, `queue_wait`, `load_wait`); `boot_facts`, `restart_kill`, `own_part` and the restart line of `finish` in
`src/RimMandrake/rimflow/detached_helper.py`. Line `RIMMANDRAKE_RIMMANDRAKE_START_CRASHED_RUNS_AGAIN_AFTER_A`. Each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_crash_resume.py`.

Why: Archmagi went down at 11:58 PM PST on 2026-12-27 with two detached runs at work. Their finish ran after the boot and
wrote `session: None` over the session that the launch had named, so `--resume` found no record with the session's cap and
refused. The Conductor resumed both by hand.

No timer of its own: the account plan's pass kicks `stop_resume.py` every 5 minutes on Archmagi
(`account_actuator.resume_stopped_runs`) and on the other machine (`account_plan_machines.kick_machine`).

## ACCEPTS (the only inputs this is built for)

- **a-run-record.** A detached run's record of this machine, as `detached_helper` writes it.
- **the-boots.** `btime` of `/proc/stat` and `journalctl --list-boots -o json` (`detached_helper.boot_facts`).
- **the-transcripts.** The run's own and its subagents' transcripts in the project folder of its clone.

Two parts serve each stop, an account stop too, with their tests in `src/RimMandrake/rimflow/selftest_stop_resume.py`
(`dead_and_done`): `finish_first`, and the ledger's own word that the item is closed. On SteveDesktop one run was refused
144 times from 2026-12-21, because its finish never ran and its item, an ops alarm with no item file, was done.

## DOES NOT SURVIVE (not promised)

- **a-run-of-a-work-bundle.** `work_bundle.py` decides it. A run in the Maturation tick's books is that tick's.
- **a-crash-before-2026-12-28.** `CRASH_CUTOFF`: each earlier crash was handled by hand.
- **a-file-cut-short-by-the-crash.** The clone stands as the disk has it. The note tells the run to read `git status`.
- **a-game-session.** A game that the run drove died too. The run reads what is left and starts it again.

## PROMISES (each one is owed a test of the same name)

- **a-crashed-run-is-resumed-in-its-own-session-and-clone.** One launch with the run's session (from its record, or from
  its clone's transcript when the record holds none), its own clone with the unpublished work in it, its first model,
  budget cap, time limit, effort, mods and direct line. The account that was picked, and a one-time pass
  (`despite_off`, `despite_load`), are not carried. The old record gives the clone to the new run, whose return gives it
  back to the pool. The note says that the machine crashed and states no spend. When the live account is not the
  session's, the run starts fresh in the same clone from its first brief and its progress record
  (`design/specs/2026-12-20-per-process-accounts/boundary.md`, a-resume-on-another-account-starts-fresh).
- **a-crashed-run-is-resumed-once-for-each-boot.** Later passes start nothing. When the next crash kills the resumed run,
  that run is resumed from its own record.
- **a-run-whose-finish-never-ran-is-finished-as-killed-first.** A record still `launching` or `running` gets its finish
  first. The git lock files that the dead processes left in the clone are removed before that, because git refuses each
  commit while one stands. A finish that fails starts nothing, is said, and counts as a refused try.
- **a-run-that-was-stopped-or-ended-is-never-resumed.** A run that wrote its result, that `pipe stop --kill` or another
  hand killed, that was launched in this boot, that is voided, or whose line or item is closed. The closed
  item is kept on the record, so the ledger is not replayed at each pass.
- **a-run-a-hand-resumed-is-never-started-again.** A later run of the same session, also under another item's name, or a
  launch of it in the hand queue.
- **a-crash-resume-obeys-the-load-line-and-the-hand-queue.** It waits while the machine is at its load line
  (`ticket_lane.machine_load_per_core`), with `ticket_lane.load_per_run` counted for each run that started within
  `ticket_lane.load_lag_s`, and while a hand launch that this machine could take waits for room. A launch that is pinned
  to the other machine holds nothing here.
- **a-run-long-silent-before-the-crash-is-not-resumed.** The run's last sign of life lies at most `CRASH_QUIET_S` before
  the end of the boot that held it. With no journal, this boot's time stands for that end. An unreadable boot time starts
  nothing and is said. A sign that is newer than the journal's last entry belongs to that same boot: a crash loses the newest lines
  (1 crash of 5, simulated over 26 transcripts).
- **no-headroom-parks-and-a-second-boot-does-not-lose-the-run.** With no account headroom the run is parked, as after an
  account stop, and a boot in between does not lose it.
- **a-clone-that-is-gone-or-broken-gets-a-fresh-one.** The session goes on in a fresh clone. The note names the bundle, or
  the old clone where that still stands. A process at work in the clone makes the resume wait. A clone that a hand gave
  with `--clone` is used again and is never owned.
- **the-real-launch-takes-the-clone-that-the-resume-hands-it.** `detached_helper.launch` itself starts one unit in the
  crashed run's clone, also when an earlier run's return kept that clone. Red on the first version: the launch took an empty
  clone while the note said that the work was there.
- **a-refused-resume-leaves-the-record-as-it-was.** The old record keeps its clone, the refusal is kept in its own words,
  and later passes try again (`MAX_TRIES`, `REFUSED_WAIT_S`).
- **finish-keeps-the-session-and-says-who-resumes.** The finish of a killed run keeps the session that its launch named, so
  a `--resume` by hand finds its cap. The item note and the Conductor's line say that `stop_resume.py` resumes it, or why
  not.
- **left-open-continue-starts-no-run-that-a-restart-killed.** One program decides a crashed run.
- **boot-facts-lists-the-earlier-boots.**

## Offline simulation: yes

A made-up boot, run records, transcripts and git clones in a temp folder, with a fake launch, load, queue and gate.
