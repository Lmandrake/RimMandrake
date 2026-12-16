# BOUNDARY: one long wait that checks that its job lives (waitalive.py), Design Version 0.1.0

Code: `src/RimMandrake/Utils/waitalive.py` (all of it). In `src/RimMandrake/rimflow/detached_helper.py`: the constant
`BASH_MAX_MS`, the variable that `launch_argv` sets from it, and the line of `FOOTER` that names `waitalive.py`.
Item: `RIMMANDRAKE_LENGTHEN_WAITS_UNDER_ONE_HOUR_CACHE_DIES_AFTER`. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_waitalive.py`. Acceptance:
`design/specs/2026-11-23-agent-work-to-code/acceptance/rank7_long_waits_accept.py`. Experiment: `experiment.json` beside
this page.

Why: a `claude -p` run ends with its turn, so a wait blocks inside one Bash call. The call limit was 10 minutes. One wait
of 50 minutes was five turns. `waitalive.py` is for such runs. A window that the harness wakes when a background command
ends uses the background command.

## ACCEPTS (the only inputs this is built for)

- **a-command-on-this-linux.** `run [--name N] [--max DUR] [--silence DUR] [--progress FILE|FOLDER] -- CMD ARGS...`.
  The job starts in the caller's folder and environment, with no standard input. Its output goes to a file. A FOLDER
  given to `--progress` is read as its newest file, one folder level down.
- **a-job-that-run-started.** `attach NAME [--max DUR] [--silence DUR] [--progress FILE|FOLDER]`, from the same detached run.
  Two detached runs that use one name have two jobs: the folder of a job is under the name of its run's unit.
- **a-duration.** `90`, `90s`, `5m` or `2h`. Any other text is a usage error (exit 2).

## DOES NOT SURVIVE (not promised)

- **work-on-another-machine.** A job that only waits for another machine (`ssh`, `testq.py wait`, a server) or for a
  process outside its tree (`systemd-run --wait`) writes nothing and burns no CPU here. It reads HUNG after `--silence`,
  and the line shows `CPU: +0.00 s`. Give `--progress FILE` (a log that the far work writes here). A Windows program is
  not this case: see a-reading-that-cannot-be-taken-is-not-silence.
- **a-scenario-that-names-no-script.** The live-pass source finds a run folder by the scene script and the `--game` in
  the argv of a `scene.py` process of the job. A `scene.py` call that names no `.py` script has no such source.
- **a-publish-that-another-call-started.** A `./publish` that attaches to a worker that another call started has no
  folder under its own pid: its worker's CPU is not read (its output still is).
- **a-hung-job-that-still-writes.** A job that prints a line or burns CPU for ever has a sign of life. It reads STILL
  RUNNING at `--max`, never HUNG.
- **a-silence-over-two-waits.** The silence counts from the start of this wait. A job that was silent for 9 minutes
  before an `attach` gets one full `--silence` again.
- **a-daemon.** A process that left the job's session and whose parent ended is not in the process tree: its CPU time is
  no sign of life, and its end is not the job's end. The one exception is the worker of a `./publish` of the job.
- **a-run-that-ends.** A detached run's unit ends all of its processes, the job too.
- **a-call-that-names-no-timeout.** The Bash tool's own limit is the `timeout` of the call. A shorter `timeout` cuts the
  wait with no verdict line. The job stays: `attach` takes it.

## LIMITS (each names the danger that it guards and the evidence)

- `MAX_WAIT_S = 3300` (55 minutes), the default and the highest `--max`. Danger: the prompt cache of the run lives one
  hour, and a wait past that rebuilds the whole cache. Evidence, over the main-chain turns of one week of detached runs
  (to 2026-11-23, 7:56 PM PST), by the gap since the turn before; a rebuild is a turn that wrote more cache than it
  read, and over 20k tokens `[measured]`:

  | gap before the turn | turns | turns that rebuilt the cache | average cost of a turn | average cost of a rebuilt turn |
  |---|---|---|---|---|
  | under 1 min | 44,714 | 0 | 21.7k | - |
  | 1 to 5 min | 4,644 | 3 | 27.5k | 519k |
  | 5 to 11 min | 1,056 | 4 | 24.4k | 534k |
  | 11 to 59 min | 48 | 6 | 102.6k | 547k |
  | over 59 min | 18 | 17 | 848.4k | 895k |

  Costs are in weighted tokens (`weighted_v2`). A longer `--max` is cut to 55 minutes with a NOTE.
- `BASH_MAX_MS = 3420000` (57 minutes) in `detached_helper.py`, the value of `BASH_MAX_TIMEOUT_MS` in the unit. Danger:
  a Bash call that outlives the prompt cache (the table), and a call that the harness cuts before the 55 minute verdict.
  Evidence, `experiment.json`, 2026-11-23 on Claude Code 2.1.325: three real units made one Bash call of 1,503 s, 3,004 s
  and 3,303 s (the last with this value). The harness cut none, and the turn after each read the whole prompt cache
  (67k tokens read, under 600 written) `[measured]`. A Claude Code update can end this effect in silence: read the
  experiment again after one.
- `SILENCE_S = 600` (10 minutes), the default of `--silence`. Danger: a hung job that looks like a long job. Evidence:
  10 minutes is when the old call limit gave the agent its next look at a job.
- `CPU_SHARE = 0.01`, and at least `CPU_MIN_S = 0.05`: CPU time is a sign of life only when it grew by 1% of the silence
  bound. Danger: a hung job that polls looks alive. Evidence, 2026-11-23: a python loop that sleeps 0.1 s used 0.05% of
  one CPU, and a shell loop of `grep` and `sleep 1` used 0.4% `[measured]`.
- `START_S = 30`: a hang guard of the start of a job (it took under 0.5 s `[measured]`).
- The run folder of a live scenario counts when the time in its name is at most 120 s before the job's start. Danger:
  the folder of an earlier scenario keeps a stuck one alive. It ends no work. On 2026-12-03 a scenario's folder got
  its first file within 1 s of its `scene.py` start; the 120 s covers a clock step between Windows and WSL. With the
  default `--silence` of 10 minutes: in six healthy scenarios of the Ignition live pass 2 (2026-12-03, 18:05 to 19:07
  PST) the longest gap between two new files of one run folder was 482 s; the stuck scenario of pass 3 got no file
  for 54 minutes after its first `[measured]`.
- `KEEP_DAYS = 14`: the folder of an ended job is deleted after 14 days. Danger: job outputs fill the disk
  (`/tmp` filled with 15 GB of agent scratch on 2026-11-03, `src/RimMandrake/rimflow/run_tmp.py`).

## PROMISES (each one is owed a test of the same name)

- **a-hung-job-is-named.** No growth of the output, of a progress source or of the CPU time of the process tree for the
  `--silence` bound: exit 3, HUNG, with the pid.
- **a-live-job-is-never-called-hung.** A job that prints, a job whose progress file grows, and a silent job that burns
  CPU (in a child process too) are alive past the silence bound.
- **a-failure-is-never-finished-well.** Exit 0 is only for the job's own exit code 0. Exit code 7 is exit 1 with `rc=7`.
  A command that cannot start is exit 1 with `rc=127` or `rc=126` and its cause.
- **a-dead-job-is-died.** A job that a signal ended, and a job that is gone with no recorded exit code, are exit 6, DIED.
- **could-not-look-is-its-own-answer.** An unknown name, a state file or a process that cannot be read and a state folder that cannot
  be made are exit 5, COULD NOT LOOK. None of them is finished, died or hung.
- **no-wait-outlives-the-cache.** No wait is longer than `MAX_WAIT_S`, whatever `--max` says. `BASH_MAX_MS` is at most 59
  minutes and over `MAX_WAIT_S`.
- **the-job-outlives-the-wait.** STILL RUNNING (exit 4) and HUNG kill nothing. A wait that is killed kills nothing. The
  next `attach` takes the end of the job, its own exit code included.
- **the-call-returns.** The job holds no pipe of the caller: a caller that reads the output to its end gets it at the
  verdict.
- **one-verdict-line-last.** The last line of the output is the verdict, with one exit for each verdict: 0 FINISHED rc=0,
  1 FINISHED rc=N, 2 usage, 3 HUNG, 4 STILL RUNNING, 5 COULD NOT LOOK, 6 DIED, 7 STOPPED.
- **a-taken-name-is-repaired.** `run` with the name, the command and the folder of a job that still runs attaches to
  it. Any other taken name gets a number, and a NOTE says so. The folder of a job is never reused: an `attach` never reads
  the end of another job. No case refuses, and no output is lost.
- **each-verdict-is-logged.** Each verdict is one line of `verdicts.jsonl` in the state folder, with the silent time. A
  log that cannot be written is a NOTE and changes no verdict.
- **the-setting-stands-on-the-experiment.** `launch_argv` sets `BASH_MAX_TIMEOUT_MS` only to a value that
  `experiment.json` holds as tried, not cut by the harness, with the prompt cache read after the wait.
- **the-brief-names-the-command.** The text of each detached run names `waitalive.py run`, `attach` and the `timeout` of
  the call, and tells no spend.
- **a-stop-order-ends-the-wait.** A write-now stop order for this run (`stops` row, mode `write_now`, unit
  `RM_ROLE_UNIT` else `RM_DETACHED_UNIT`) ends the wait within `STOP_POLL_S` with verdict 7 STOPPED; the job keeps
  running and nothing is killed. An at-easy-spot order does not end it (the command in hand is the unit in hand). A
  store that cannot be read ends nothing. Why: the order reaches a run only after a tool call ends; 2 of 3 runs killed
  on a write-now order in the 7 days to 2026-11-26 were inside one long command (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX).
- **a-reading-that-cannot-be-taken-is-not-silence.** A process of the job's tree that is a Windows program (WSL interop:
  its `/proc/<pid>/exe` is `/init`) keeps its CPU time on Windows. While one is in the tree, no CPU growth is "could not
  look", never "no progress". With no progress source, silence for `--silence` is exit 5, COULD NOT LOOK, with the pid
  that still runs, the Windows program by name, and the next step (`attach NAME --progress PATH`). Nothing is killed.
- **a-publish-and-a-live-pass-need-no-flag.** With no `--progress`: a `./publish` in the job counts the CPU time of its
  worker (`<git dir>/publish-jobs/<time_ns>-<caller pid>/pid`, a process of its own session) and the growth of that
  folder's `out.log` and `err.log`. A `scene.py` process of the job (Linux or Windows) makes its scenario's run folder
  (`<data root>/scratch/scene_runs/<time>_<script>_<game>_<pid>`, made since the job started) a progress source: a new
  file there is a sign of life. Another scenario's folder, or another game's, is not.
- **the-ignition-pass-two-is-alive.** The replay of the Ignition live pass 2 of 2026-12-03 (four false HUNG): a Windows
  program runs a scenario and prints nothing, and its run folder gets a new file every few seconds. It finishes with
  no HUNG.
- **a-hung-verdict-names-its-evidence.** A HUNG line names each reading: the output (its path, how long it did not grow,
  its size), each progress source (how long it did not change, or that it is not there), and the CPU (the growth over
  how many processes against the growth that counts, or "could not look" with the Windows program). It ends with what
  to read next: the run folder, the progress path and the output. The replay of the Ignition live pass 3 of 2026-12-03
  (a run folder with one file and then nothing for 54 minutes, `python.exe` still running) reads HUNG and names that
  folder.

- **a-job-drives-under-the-callers-take.** A job runs in its own session, outside the caller's process tree. When the
  caller drives exactly one game (game_lock reads its hold as the caller's, and it is not his hold), the job gets that
  game's take: `RM_HOST_GUARD_GEN` and `RM_HOST_GUARD_GAME`, named in `WSLENV`, so game_lock reads the hold as the job's
  too. A caller that already carries a take keeps it; a caller that holds no game or two games, or whose lock cannot be
  read, hands on nothing, and the job runs as before. (judge_beside.py under waitalive.py refused its own run's
  ArchSmall hold on 2026-12-05.)
- **a-job-claims-for-the-callers-driver.** When the caller runs under a `claude` or `codex` process and sets no
  `RM_DRIVER_PID`, the job inherits `RM_DRIVER_PID` in its environment and `WSLENV`. A caller under another program or
  already carrying `RM_DRIVER_PID` gets no change.

- **a-wait-reads-the-job-record-once.** One wait reads `job.json` and the boot id once; each poll reads `exit.json`
  once and the liveness of the recorded processes. (Waste read 41, 2026-12-16: a 51-poll wait read `job.json` 53 times.)

- **a-look-reads-each-argv-once.** One look reads the argument list of each process of the job's tree once.
  (Waste read 41, 2026-12-16: a 5-process look read it 10 times.)
## What a HUNG means, and what the lessons about this tool said (folded 2026-12-03)

A HUNG is a finding, never noise. It means that the output, every progress source and the CPU time of the job's
process tree all stood still for `--silence`. Work that this machine cannot see gives no sign of life: a Windows
program (`python.exe`, the game, `cmd.exe`) keeps its CPU time on Windows, and work on another machine or outside the
job's tree (`ssh`, `testq.py wait`, `systemd-run --wait`) burns nothing here. For a Windows program the tool says COULD
NOT LOOK, not HUNG (a FlowWorks `review_map.py --build` under `python.exe` printed nothing for about 19 minutes on
2026-11-28). For the other cases it says HUNG, and its line shows which readings it had. The cure is a progress source
(`--progress FILE|FOLDER`, or the two that need no flag: a `./publish`, a `scene.py` scenario), never a longer
`--silence` and never an `attach` before the line is read. A job runs outside the caller's process tree, so `start()`
copies the caller's `claude` or `codex` driver (`RM_DRIVER_PID`) and single held game take (`RM_HOST_GUARD_GEN`,
`RM_HOST_GUARD_GAME`) into the job's environment and `WSLENV`.

Later lists beside this page: `polish.md`.

