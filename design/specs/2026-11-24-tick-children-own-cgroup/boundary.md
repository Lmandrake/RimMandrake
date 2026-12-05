# BOUNDARY: a timed unit's heavy git children run in their own cgroup, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/own_cgroup.py`; its callers `detached_helper.take_clone`,
`maturation_dispatch.land_spend`, `maturation_dispatch.seat_sync`, `ticket_preflight.run_item_apart` (the launch door's preflight), `maturation._git_log`, `maturation_rescue.read_nudges`, `build_match.source_sha` and
`testq/ingest.rimflow`, `testq/ingest.lint_refusal`, `maturation.launcher` (the launch child of `maturation.launch_mod` and
`maturation_autonomy.launch_brief`), `list_effect.run` and `list_dispatch.time_script`; the reading of the outcome check, `ops_watch.tick_peak_reading` (`src/RimMandrake/Utils/ops_watch.py`).
Items `RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN` and
`RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_own_cgroup.py`. The live outcome check is
`src/RimMandrake/rimflow/acceptance/tick_peak_accept.py`.

Measured 2026-11-24: 9 of 11 ticks that launched a run reached the unit's 1G MemoryMax, with swap, and took 2 min 28 s
to 11 min 21 s; a launch checks a run's clone out (about 4 GB of files) as a child in the tick's cgroup. In a bench, a
`git clone --shared` and `read-tree` under a 340 MB parent in a 1G scope peaked at 1024 MB with 22,000 to 26,000
limit hits; with the same children in their own scope the parent's scope peaked at 343 MB with none. A landing's
`seat_sync.py` child read 169 MB in the live cgroup.

Measured 2026-11-24 6:49 AM to 12:05 PM PST, with the two above in place: 40 of 214 ticks still reached 1000 MB. A git
history read of one mod maps 350 to 970 MB of the clone's 10.6 GB pack, charged to the tick (a cold read in its own
scope: `log --name-only` of the whole history 974 MB, `log -p` of fourteen days 351 to 651 MB, `log -1` about 118 MB),
and the reclaim swapped the tick's own pages (up to 165 MB). A launch's `cli.py spawn` held 400 MB beside the tick's
361 MB. A cold dry tick in a 4G service peaked at 623 MB before this change, 539 and 517 MB after it.

## ACCEPTS (the only inputs this is built for)

- **a-command-run-to-its-end.** The caller waits for the command (`subprocess.run` keywords pass through). A command
  that starts background work is not built for: that work ends with its scope's bound unit.

## DOES NOT SURVIVE (not handled)

- **a-caller-outside-a-service.** In a seat scope or a shell the command runs plainly, in the caller's own cgroup.
- **a-runaway-in-the-child.** A child over MEMORY_MAX is killed by the kernel and the launch fails, as any failed
  clone does; the next tick tries again.

## PROMISES (each one is owed a test of the same name)

- **child-leaves-the-service-cgroup.** Called from a user service, `run` puts the command in a transient scope that is
  not the service's cgroup, and its exit code, output, cwd and environment come back as `subprocess.run` gives them.
- **child-dies-with-its-service.** The scope is bound to the calling service: a service that is stopped takes the
  scope with it, as the service's own cgroup did.
- **outside-a-service-runs-plain.** A caller that is in no user service, or a machine with no systemd-run, runs the
  command as given.
- **darwin-without-cgroups-runs-plain.** macOS has no Linux service cgroup. Linux still reports a missing or
  unreadable cgroup file as an error.
- **scope-refused-runs-plain.** When systemd-run cannot start the scope, the command still runs once, in place; a
  command that ran and failed is never run twice.
- **clone-and-landing-children-use-it.** `take_clone` (a sync and a new clone), `land_spend` and the tick's clone sync
  (`maturation_dispatch.seat_sync`: 240-314 MB private and up to 133 MB of file pages in the tick's cgroup, Archmagi
  2026-11-29) go through `run`; a test's own runner is used as given.
- **history-reads-and-the-filing-use-it.** `_git_log`, `read_nudges`, `source_sha` and the ledger write of `ingest.rimflow`
  go through `run`; `_git_log` names `--since` to git, so git does not walk older history, and its answer stays that of a
  whole walk when a commit's clock is up to a day back. A test's own runner is used as given.
- **check-children-use-it.** A `cmd:` outcome check (`list_effect.run`, which `check_once` and the list_effect beat call)
  and an adoption script that the list tick times (`list_dispatch.time_script`, from `timed_accept`) go through `run`,
  so their memory is never the list tick's or the beat's; the verdict is read from the exit as before. A test's own
  runner is used as given. (Measured 2026-11-27 and 11-28: every list tick reached its 2G group with four check
  children at a time; RIMMANDRAKE_SLIM_LIST_TICK_TWO_GIG_EVERY_RUN_SWAPS. Outcome check:
  `acceptance/list_tick_slim_accept.py children`: in a 768M service with no swap, four 250 MB checks and one 250 MB
  adoption script peaked at 275 MB with the adoption script in the service, 768 MB with all five, and 27 MB through
  `run`.)
- **launch-and-lint-children-use-it.** The ledger lint of a landing (`ingest.lint_refusal`) and the
  `detached_helper.py launch` child of a launch (`maturation.launch_mod` and `maturation_autonomy.launch_brief`, through
  `maturation.launcher`) go through `run`; the lint's verdict and the launch's `DETACHED` unit are read as before. The
  helper itself runs in a systemd-run unit of its own, so the scope's end does not end it. A test's own runner is used
  as given. (Measured on Archmagi at 3:00 AM PST 2026-12-05: a launching tick at 1024 MB held its own 357 MB beside
  `ledger_lint.py --rev` at 333-382 MB and `detached_helper.py launch` at 382 MB, both in its cgroup.)
- **launch-preflight-runs-apart.** At the `helper_launch` door (`detached_helper.launch`, which the tick calls) the
  ticket preflight runs as a process of its own through `run` (`ticket_preflight.run_item_apart`), so its whole-ledger
  fold never sits in the caller's heap or cgroup, and its report is the one an in-process run gives. A process that
  gives no report reads "preflight did not run", as a crash did; the launch carries on. (Measured 2026-11-30: in a
  4G user service with a 483 MB heap, the in-process preflight added 261 MB to the peak and kept 126 MB; through
  `run`, 1 MB and 0. The two launching ticks after the fork fix peaked at 918 and 952 MB.)
- **tick-peak-reading-rewrites-its-holds-file-only-while-it-holds.** `ops_watch`'s point `maturation.tick_peak_mb` is the
  highest memory peak of the newest ticks, with the outcome check's verdict and the launching ticks' peaks. The check reads a
  week of the journal, filtered to the lines it parses (2026-11-30: no launch in 29 h, 81 in 7 days; a day's look could
  not see three launching ticks). The verdict
  judges the launching ticks the journal holds, up to the check's three: a week with few launches is no relapse. On a
  HOLDS verdict it rewrites `tick_peak_holds.json` in the ops_watch store; on a failing verdict it leaves the file as it was;
  a journal it cannot read, or one with too few ticks, is UNMEASURED and writes nothing. So a live promise on the file's
  age (`rimflow close --live`) reopens the item when the peak comes back. (2026-11-25 to 2026-11-28: the earlier item's
  promise watched only the status page's age, and the tick sat at its 1 GB limit for days unseen.)
