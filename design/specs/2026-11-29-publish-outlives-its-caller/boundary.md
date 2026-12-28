# BOUNDARY: a ./publish outlives the command that started it, Design Version 0.1.0

Code: `src/RimMandrake/Utils/publish_job.py` (`entry`, `Follow`, `_spawn`, `run_worker`), called from the `__main__` of
`src/RimMandrake/Utils/publish.py`. Item: `RIMMANDRAKE_KEEP_PUBLISH_ALIVE_PAST_TEN_MINUTE_COMMAND_KILL`, written Sun
2026-11-29. Each promise has a test of its name in `src/RimMandrake/Utils/selftest_publish_job.py`.

## Why

On 2026-11-29 the load average on SteveDesktop was 28 to 38 on 14 cores. A publish of the Conductor waited 771 s for a
tree-check slot. Three helper runs (the Pyrelands blind cycle 1 run, the fresh reader of 1d19197cd4, and the run on
`CODE_REVIEW_ENFORCE_REVIEWER_NOT_AUTHOR`) lost a publish to the 10-minute limit of the tool call that started it. Each
publish had made its local commit and was waiting for a slot. The tool killed the call, and the publish died with it.
Each run published again, and waited again.

## The design

- `./publish` is a caller. The caller writes a job record under `<git dir>/publish-jobs/<time_ns>-<pid>/` and starts
  a worker. The worker is a grandchild in a session of its own, so a kill of the caller's process group, its session
  or the processes under the caller's shell does not reach the worker.
- The worker runs `publish.main`, as before this page, with its output in `out.log` and `err.log`. As it ends, it
  writes its exit code in `result.json`.
- The caller copies `out.log` to stdout and `err.log` to stderr as they grow, and exits with the worker's exit code.
- A second call with the same arguments, in the same folder of the same clone, with the same `-F -` message:
  - while the worker runs, follows it from the start of its output, and exits with its code;
  - when the worker ended with exit 0 and no caller read the end, prints its whole output and exits 0;
  - when the worker ended with another code, or died, and no caller read the end, says so in one line and runs the
    call again. A local commit that the dead worker left is pushed by that run, as before this page.
- A call with other arguments names, in one line each, the unread ends of other calls in the clone from the last 6 h.
- `PUBLISH_INLINE=1` runs the publish in the calling process, as before this page.
- A SIGTERM or SIGHUP to the caller ends the caller only, with one line that names the worker's pid and the record.
  A SIGINT (Ctrl-C at a terminal) is passed to the worker as SIGTERM, and the caller follows the worker to its end.

## Offline simulation: yes

The selftest runs the real `publish.py` against a bare origin and a planted holder of the one tree-check slot, and
kills the caller as a tool limit does (SIGKILL of its process group and of every process under its shell).

## The danger the limits guard

- **`START_S` (30 s).** A worker that never starts (a failed fork or exec) would hold its caller with no end. A start
  takes about 0.1 s at load 30.
- **`LAND_WAIT_S` and `CALL_S` (120 s) in the selftest.** Hang guards for a publish that never lands or never returns.
  A landing there takes about 4 s.
- The caller has no time limit of its own. The worker keeps the bounds it had before this page.

## ACCEPTS (the only inputs this is built for)

- **a-call-in-a-clone.** A `./publish` (or `python3 publish.py`) in a git clone on Linux, with `/proc`. Outside a git
  clone, the call runs inline and publish.py refuses it by name.
- **a-killed-caller.** A caller ended by any signal, SIGKILL included, of the caller, its process group or its shell's
  process tree.

## DOES NOT SURVIVE (not promised)

- **the-end-of-the-run-unit.** The worker stays in the caller's cgroup. A stop of a systemd unit (the end of a detached
  run, `pipe stop`) kills the worker too, as before this page. Its SIGTERM goes through publish's clean-up.
- **a-job-folder-that-cannot-be-written.** A job folder that cannot be made, written or listed: then the call says so
  in one line and runs inline, as before this page.
- **two-callers-at-once.** Two first calls with the same arguments at the same moment each start a worker. The clone's
  publish lock lets one through; the other refuses or finds nothing to publish, as before this page.
- **a-call-in-another-folder.** A second call from another folder of the same clone is another call: it runs anew.

## PROMISES (each one is owed a test of the same name)

- **a-killed-caller-still-lands.** A publish that waits for a held slot, whose caller is killed, lands its commit on
  origin when the slot frees, with no second call.
- **a-second-call-reports-the-end.** The same call again, after the killed caller's publish landed, prints
  `PUBLISHED <the landed sha>` and exits 0. It does not run the door again, and the worker's checks never see the job
  variable.
- **a-read-end-is-not-read-again.** Once a caller printed an end, the next same call runs anew.
- **a-second-call-follows-a-running-publish.** The same call while the first publish still waits says that it follows
  it, prints the output from its start and `PUBLISHED <the landed sha>`, and exits 0. Only one publish runs the door.
- **a-refusal-keeps-its-exit-and-its-stream.** A refusal exits 2, with REFUSED last on stderr and the progress on
  stdout, as before this page.
- **an-ended-refusal-is-run-again.** The same call after an unread refusal runs anew. It is not answered from the
  record.
- **a-crash-is-said-before-its-exit-is-written.** A worker that crashes writes its traceback to stderr before
  `result.json`, so the caller prints the traceback and exits 1. (`-F` with a missing file ended with exit 1 and no word.)
- **a-stdin-message-reaches-the-worker.** `-F -` lands with the message that the caller read from its stdin.
- **a-second-m-is-a-paragraph.** `-m SUBJECT -m BODY` lands SUBJECT as the commit's subject and BODY as a paragraph
  under it, as `git commit` does. Failure that happened: the parser kept only the last `-m`, so fa04fa200c (2026-11-21)
  and 45be1b0118 (2026-12-03) landed a body line as their subject, with no item name.
- **a-queued-job-lands-its-asked-commit.** A publish job pins the commit that was asked for (the commit it creates for
  named paths, or `HEAD` at ask time for bare `./publish`). If the clone's `HEAD` moves after the ask while the job is
  queued, the job lands its pinned commit without moving the clone's branch or discarding the new `HEAD`
  (`design/specs/2026-12-03-publish-gate-cost/03-merged.md` A3).
- **a-later-ask-replaces-an-unstarted-job.** A later wide ask from the same run replaces a job that has not yet
  started its wide checks, under a new job identity; the replaced job leaves the queue without running its wide checks,
  exits non-zero (`REPLACED_EXIT`), and reports `REPLACED` in its output and `result.json`. A job that has already
  started is never replaced.
- **origin-move-after-early-checks-reruns-touched-checks.** Inexpensive form checks (`form: true`, `seconds <=
  EARLY_FORM_MAX_S`) run before a wide publish waits for a wide slot. When `origin/main` moves after early checks
  (or door checks) finish, the door replays the pinned commit onto the new `origin/main` and re-runs every check whose
  inputs the move touched against the commit that lands, refusing if the landing combination fails while skipping
  untouched early checks.
- **one-wide-job-per-run.** At most one wide job per logical run (`RM_PUBLISH_RUN` / `RM_ROLE_UNIT` /
  `RM_DETACHED_UNIT`, or the clone path when unset) holds a wide slot at a time, even across multiple clones of the
  same run. Another run can take other free wide slots concurrently.

- **prune-looks-at-a-process-only-for-an-expired-record.** A call looks at a job record's worker liveness only when the
  record is old enough to remove (`KEEP_S`, or `READ_KEEP_S` once read); a younger record is kept with no look. Measured
  2026-12-16 on the Mac: 59 young records cost 59 `ps` spawns (2.6 s) per call before, 0 after.
- **follow-looks-at-liveness-once-a-second.** A caller following a worker reads its output every `POLL_S` and its
  liveness at most every `ALIVE_S` (1 s); a worker that dies with no result still reads `DIED_EXIT`. Measured
  2026-12-16 on the Mac: a 2 s follow made 31 `ps` spawns before, 2 after.