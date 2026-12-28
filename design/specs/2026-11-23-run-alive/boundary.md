# BOUNDARY: a run's sign of life comes from the running process, Design Version 0.3.0

Code: `src/RimMandrake/rimflow/run_alive.py`, its timer `src/RimMandrake/Utils/systemd/rm-run-alive.timer` (every 5 min),
the `ALIVE:` part of `detached_helper.finish` and `detached_helper.status`.
Item: `RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES`. Version 0.3.0 takes out the lease renewal and the lane look:
both served only the retired pipeline (`./old-pipeline show src/RimMandrake/rimflow/run_alive.py`).
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_run_alive.py`. The item's acceptance test is
`design/specs/2026-11-23-agent-work-to-code/acceptance/rank10_sign_of_life_accept.py`.

## ACCEPTS (the only inputs this is built for)

- **a-run-record.** A detached run's record (`<dispatcher state>/detached/<unit>.json`) whose status is `launching` or
  `running`. A finished record is not looked at.
- **a-live-process.** The run's Claude is a process named `claude` in the control group of the run's unit or of its
  scope (`detached_helper.scope_name`). A command of the run is a descendant of that process whose command line names a
  Claude shell snapshot. Measured on ten live scopes, 2026-11-23, Claude Code 2.1.325.
- **a-transcript.** The run's session transcript in its clone's project folder, and the transcripts of its subagents
  under the folder of that session. Any of them that grows is a sign of life.

## DOES NOT SURVIVE (not promised)

- **a-command-that-itself-hangs.** A command that never ends is a long wait. The run reads alive while it runs.
- **a-silent-in-process-tool.** A tool with no child process (a web page, an MCP call) that answers nothing for longer
  than the silence limit reads hung.
- **a-detached-child.** A command the agent detached (`nohup`, `setsid`) whose parent is no longer the run's Claude is not
  a command of the run.

## PROMISES (each one is owed a check of the same name)

- **a-live-run-reads-alive.** A run whose unit and process are up, and whose transcript grew, reads `alive` with a new
  `ALIVE:` line once each beat period, and `wait` between.
- **a-long-wait-is-not-hung.** A silent run with a command running reads `alive`.
- **a-dead-run-reads-gone.** A run whose unit or process is gone reads `lapse`, and its line says `gone`.
- **a-hung-run-reads-hung.** A run silent past the limit with no command running reads `lapse`, and its line says `hung`.
- **a-blind-beat-changes-nothing.** When a fact that decides could not be read, the beat
  keeps the last `ALIVE:` line, and names the fact. It is never "dead" and never "alive".
- **a-run-on-another-host-is-not-gone.** A run whose record names another machine (`host`, a door of `run_host.py`) is
  never read from this machine's systemd or /proc. It reads blind, names its host and the command that reads it there,
  and changes nothing. A run on this machine is looked at as before.
- **the-alive-line-is-the-runs-own.** The line holds the run's last message and its commits. It holds no spend sentence
  (`spend_talk.strip`). An empty message reads `no message yet (looked)`, an unreadable one `could not look`, a message of
  which every sentence was spend talk says so, no commits reads `none (looked)`.
- **one-file-beside-the-record.** Each look writes `<unit>.alive.json`, whole or not at all. No reader of run records
  takes it for a record.
- **the-status-shows-it.** `detached_helper.py status` shows the act, its cause and the line of each live run, and says
  when no look is on file or the file cannot be read.
- **the-ledger-gets-it-once.** `finish` writes the line in its one note, when the run did not end success (a success note
  holds the run's last message already). A line that cannot be made never stops `finish`.
- **one-run-never-stops-the-others.** A run whose look raises reads blind with the cause. The other runs are looked at.
- **a-beat-that-could-not-look-writes-no-reading.** When the run records cannot be listed, the beat exits 1 and leaves the
  old reading, which then goes stale.
- **it-raises-no-alarm.** Its look at a detached run stops no run, writes no rimflow note and posts nothing.
- **the-beat-relays-host-ends.** After its look, each beat (not `--dry`) writes the `DETACHED RUN ENDED` line of each run
  that ended on another host and has none here (`run_host.relay_ends`, page
  `design/specs/2026-11-24-run-on-steve/boundary.md`). A host never relays to itself. A host that raises is said in the
  beat's output; the beat's exit code stands. The relay writes the Conductor log only: no note, no post.

## LIMITS

- `BEAT_S` 1200 s between two new `ALIVE:` lines: guards against a transcript and git read of each run at each look.
- `SILENCE_S` 7500 s: guards against a hung run that reads alive. The longest allowed call is 7200 s (the Bash tool's
  background limit), so no call that the harness allows is past it. How often a run hangs is UNMEASURED.
- `START_S` 120 s: a run this young whose Claude is not up yet is blind, not gone (`detached_helper.LAUNCH_GRACE_S`).
- `CMD_S` 300 s on each subprocess (`time_budget` class `rimflow`), and `TimeoutStartSec` 10 min on the unit: hang guards.
