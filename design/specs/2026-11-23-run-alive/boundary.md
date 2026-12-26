# BOUNDARY: a run's sign of life and its lease come from the running process, Design Version 0.2.3

Code: `src/RimMandrake/rimflow/run_alive.py`, its timer `src/RimMandrake/Utils/systemd/rm-run-alive.timer` (every 5 min),
the `ALIVE:` part of `detached_helper.finish` and `detached_helper.status`, and the two renewal texts of a holder's brief
(`maturation_dispatch.renew_line`, `modledger.holder_brief`).
Item: `RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES`. Version 0.2.0 adds the lane look (a `codex_lane.py work`
job's sign of work): line `RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_A_DEAD_CHILD`; its reading also goes into the tick's
"waiting on" line (`maturation_autonomy._klass`, through `run_alive.with_lane_notes`). Version 0.2.1 relays the lane
look of a worker host whose local Conductor log has no Conductor window reading it (Guardian, old name SteveDesktop; it
holds its own local `D:\ClaudeWork\rimmandrake\conductor\log.md`, so worker hosts suppress local lane-look log writes to
avoid duplicate lines) to Archmagi (`run_alive.relay_host_lanes`, in the
beat's host relay beside `run_host.relay_ends`): line `RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_STEVEDESKTOP_WRITES_ITS`.
Version 0.2.2 reads each lane unit's freezer state (`FreezerState` or cgroup `cgroup.events`) so a frozen unit reads
`FROZEN` instead of `NO SIGN OF WORK`. The reading names the freeze record that owns it or alarms once when none does.
Frozen time is excluded from silence after thaw, and an unreadable freezer state reads blind: line
`RIMMANDRAKE_FIX_FROZEN_LANE_UNIT_NOT_SILENT`. Version 0.2.3 gives each lane-look `NEEDS CONDUCTOR` line its own
hand-off record (writer `run_alive`), so the daily assessment no longer counts it against the writer `hand`: line
`RIMMANDRAKE_GIVE_LANE_FREEZE_LINE_ITS_OWN_HANDOFF_WRITER`.
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_run_alive.py`. The item's acceptance test is
`design/specs/2026-11-23-agent-work-to-code/acceptance/rank10_sign_of_life_accept.py`.

## ACCEPTS (the only inputs this is built for)

- **a-run-record.** A detached run's record (`<dispatcher state>/detached/<unit>.json`) whose status is `launching` or
  `running`. A finished record is not looked at.
- **a-lease.** The record's env names `RM_MODLEDGER_WRITER` (`HOLDER.<lease>`) and `RM_MODLEDGER_TOKEN`. The mod is
  `RM_CONTROL_MOD`. When it is absent (34 of 74 lease runs on record `[measured 2026-11-23]`), the mod is the one whose
  `DISPATCH` shard in the run's clone grants that lease.
- **a-live-process.** The run's Claude is a process named `claude` in the control group of the run's unit or of its
  scope (`detached_helper.scope_name`). A command of the run is a descendant of that process whose command line names a
  Claude shell snapshot. Measured on ten live scopes, 2026-11-23, Claude Code 2.1.325.
- **a-transcript.** The run's session transcript in its clone's project folder, and the transcripts of its subagents
  under the folder of that session. Any of them that grows is a sign of life.

- **a-lane-job.** A unit `rm-codex-job-*` or `rm-gemini-job-*` that is active on this machine (`systemctl --user
  show`: `FreezerState`, `ControlGroup`, `MainPID`, `CPUUsageNSec`, `ExecMainStartTimestamp`). Its freezer state comes
  from `FreezerState` (`running`, or `frozen`/`freezing`/`frozen-by-parent`/`thawing`), falling back to `cgroup.events`
  (`frozen 0` or `frozen 1`) only when `FreezerState` is absent. Freeze ownership comes from `codex_lane.line_frozen` in
  `list_dispatch/state.json` and `frozen` in `waiting_starts.json` on the coordinator host. Its clone is the first line
  of `clone.txt` in `~/rm/runs/conductor_jobs/<hash>/` or in the `--job` folder of its `codex_lane.py work` command. Its
  agent is the topmost process of its control group whose program is `agy`, `codex`, `gemini` or `claude`; its commands
  are every process below the agent. An interop command is a process whose argv is `/init <path>.exe ...` (WSL runs a
  Windows exe so; measured 2026-12-14 on SteveDesktop and Archmagi). Its Windows side is the `Win32_Process` of the same
  image whose command line holds the Linux argv after the program and which started at or after the Linux process (two
  seconds of slack: `/proc/stat` gives boot time in whole seconds); of several, the one that started nearest.

## DOES NOT SURVIVE (not promised)

- **a-command-that-itself-hangs.** A command that never ends is a long wait. The run keeps its lease while it runs.
- **a-silent-in-process-tool.** A tool with no child process (a web page, an MCP call) that answers nothing for longer
  than the silence limit reads hung.
- **a-detached-child.** A command the agent detached (`nohup`, `setsid`) whose parent is no longer the run's Claude is not
  a command of the run.
- **a-git-rewrite-in-the-same-instant.** A renewal line written while the run's own git replaces the shard file may be
  lost. The next beat writes another; the lease lives 45 minutes and a beat comes each 20.
- **a-renewal-after-the-last-landing.** A renewal line that the run never landed goes into the clone's bundle, as a line
  that the agent wrote by hand would.
- **a-lease-held-outside-a-detached-run.** A holder started by hand with no run record is not looked at. Its brief keeps
  the renewal lines.

- **a-lane-agent-with-no-command.** A lane job whose agent runs no command reads WORKS: the agent is between commands
  and a hung model call is the provider CLI's own matter. The hang this page sees is a dead command.
- **a-lane-relay-is-one-beat-late.** A SteveDesktop job's reading reaches Archmagi at Archmagi's next beat after
  SteveDesktop's look: up to two beats (10 min) after the hang is read. The relay reads only looks of the last hour, so
  a job whose host has not looked for an hour is not relayed (the tick says it could not look).
- **a-host-on-older-code.** The relay runs `run_alive.py lanes` in the host's seat clone (`~/rm/bench`). A seat clone
  without it reads "could not relay" with the host's error; nothing is guessed.
- **a-lane-job-before-its-first-look.** A job with no earlier look on file has no CPU then: its first look counts as a
  sign of work. After a deploy a hang is seen about three hours after the first look, not after the hang began.

## PROMISES (each one is owed a check of the same name)

- **a-live-run-keeps-its-lease.** A run whose unit and process are up, and whose transcript grew, has its lease renewed
  with its own writer and token, once each beat, by the run's own clone's `modledger.py append`.
- **a-long-wait-is-not-hung.** A silent run with a command running is renewed.
- **a-dead-run-loses-its-lease.** A run whose unit or process is gone is not renewed, and its state line says `gone`.
- **a-hung-run-loses-its-lease.** A run silent past the limit with no command running is not renewed, and its state line
  says `hung`.
- **a-blind-beat-changes-nothing.** When a fact that decides could not be read, the beat renews nothing, lapses nothing,
  keeps the last `ALIVE:` line, and names the fact. It is never "dead" and never "alive".
- **a-run-on-another-host-is-not-gone.** A run whose record names another machine (`host`, a door of `run_host.py`) is
  never read from this machine's systemd or /proc. It reads blind, names its host and the command that reads it there,
  and changes nothing. A run on this machine is looked at as before.
- **a-refused-renewal-reads-refused.** A refused append, a failed append, and a lease that another holder fenced (on
  origin/main or in the clone) read `refused: <cause>`, and the next look tries again. A run with no lease calls no append.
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
- **the-brief-asks-only-while-no-timer-lives.** A holder's brief carries the renewal lines while the timer's reading is
  absent, unreadable or older than an hour. Only a fresh reading takes them out.
- **a-beat-that-could-not-look-writes-no-reading.** When the run records cannot be listed, the beat exits 1 and leaves the
  old reading, which then goes stale.
- **it-raises-no-alarm.** Its look at a detached run stops no run, writes no rimflow note and posts nothing. (The lane
  look's only two acts, one Conductor line and the end of a Windows child that never ran, are promised above.)
- **the-beat-relays-host-ends.** After its look, each beat (not `--dry`) writes the `DETACHED RUN ENDED` line of each run
  that ended on another host and has none here (`run_host.relay_ends`, page
  `design/specs/2026-11-24-run-on-steve/boundary.md`). A host never relays to itself. A host that raises is said in the
  beat's output; the beat's exit code stands. The relay writes the Conductor log only: no note, no post.

- **a-lane-job-that-works-reads-works.** A lane job whose commands gained CPU since the last look (Linux, or the Windows
  side of an interop command), or that wrote a file in its clone, or started a command, reads WORKS with that sign.
- **a-lane-job-with-a-dead-child-reads-no-sign-of-work.** A lane job whose last sign of work (its start, the newest file
  in its clone, the start of its newest command, a CPU gain seen by a look) stands on the hanging side of the two
  readings reads `NO SIGN OF WORK` with its evidence: the unit's CPU seconds then and now, the newest file time in its
  clone, and each command with its age and CPU and the Windows side of an interop command. Between the two readings it
  reads UNDECIDED and does nothing.
- **a-lane-reading-never-guesses-the-windows-side.** An interop command whose Windows side cannot be read holds the
  reading at UNDECIDED at most, with the cause, and nothing is ended.
- **a-lane-hang-tells-the-conductor-once.** The first `NO SIGN OF WORK` look of a job writes one `NEEDS CONDUCTOR` line in
  Archmagi's Conductor log (on a worker host in `run_host.HOSTS`, `lane_fx` suppresses local writes so Archmagi's relay
  writes the single line without duplication); later looks of that job write none.
- **a-lane-hang-ends-only-a-windows-child-that-never-ran.** On `NO SIGN OF WORK`, an interop command whose Windows CPU
  stands on the never-ran side of its two readings and whose age stands on the hanging side is ended on the Windows
  side (`taskkill.exe /PID <n> /F`), once, so that the job's own command returns with an error and the job goes on. The
  job, its agent and every Linux process are never killed. `--dry` ends nothing and writes nothing.
- **the-tick-line-shows-the-lane-reading.** The tick's "waiting on" text names, after each lane unit, that unit's
  reading from a look of the last hour: `[NO SIGN OF WORK: ...]` with its evidence, `[UNDECIDED: ...]`, or
  `[works: ...]`; a reading relayed from another host reads `[on <host>, relayed <age> ago: ...]`. A unit with no
  fresh look, here or relayed, reads `[could not look: ...]` with each host's last relay, never nothing: a missing
  note reads as a healthy job. A look file that cannot be read never stops the tick.
- **a-lane-hang-on-another-host-is-relayed-once.** Each beat (and `--dry`, which writes nothing) of a machine reads the
  lane looks of the last hour of each other host (`run_alive.py lanes` through the host's ssh door, `run_host.door`).
  A host's job that reads `NO SIGN OF WORK` gets one `NEEDS CONDUCTOR` line in this machine's Conductor log, marked
  `relayed from <host>`, with the host's evidence; later beats write no second line for that job. Every relayed reading
  is kept here (`run_alive/relayed_lanes/<unit>.json`) for the tick. The relay changes nothing on the host.
- **a-relay-failure-reads-could-not-relay.** An ssh that fails, an answer that is not a reading, or a Conductor log that
  cannot be written reads `could not relay` with its cause in the beat's output, never silence; the tick's note for
  that host's jobs says so. A line that could not be written is written at the next beat that can, once.
- **a-frozen-lane-job-reads-frozen.** A lane job whose unit is frozen (`FreezerState` frozen/freezing/frozen-by-parent/thawing,
  or `cgroup.events` `frozen 1` when `FreezerState` is absent) reads `FROZEN` — never `NO SIGN OF WORK` and never
  `WORKS` — and ends no Windows child. When `codex_lane.line_frozen` or `waiting_starts.json` `frozen` names the unit,
  the reading names who froze it and writes no `NEEDS CONDUCTOR` line (locally or when relayed from another host). When
  neither record names the unit and the records were read cleanly, the reading says `frozen, no freeze record names it`.
  That unowned freeze writes one `NEEDS CONDUCTOR` line once per freeze stretch, as its own line (locally or on relay).
  When a freeze record cannot be read, the reading says so and writes no false `NEEDS CONDUCTOR` line. The tick line
  carries `[FROZEN: ...]` (or `[on <host>, relayed <age> ago: FROZEN: ...]`).
- **frozen-time-is-not-silence.** Time spent frozen does not count as silence. After a unit thaws (`FreezerState`
  returns to `running`), silence counts from the thaw rather than from the last sign before the freeze, including after
  an intervening blind look; neither `NO SIGN OF WORK` nor a Windows-child end fires immediately after thaw.
- **an-unreadable-freezer-state-is-not-running.** When a lane unit's freezer state cannot be read (absent `FreezerState`
  with no readable `cgroup.events`, or an unexpected `FreezerState`), the look answers `blind` naming that the freezer
  state could not be read — never `running`, never `NO SIGN OF WORK`, ending no Windows child, writing no
  `NEEDS CONDUCTOR` line, and preserving the earlier work and freeze history.
- **a-lane-line-has-its-own-handoff-record.** Each `NEEDS CONDUCTOR` line of the lane look (a local `NO SIGN OF WORK`, a
  local unowned freeze, and each relayed one) is written with one hand-off record of the writer `run_alive`
  (`handoff_record.shadow_write`, page `design/specs/2026-12-06-pipeline-integration/boundary.md`): kind `lane job: no
  sign of work` or `lane job: frozen, no freeze record names it`, subject `run:<unit>`, the line's own text, routed to the
  Conductor by the table's row `lane-look-alarms`. The record is written first, and the line while
  `handoff_record.old_line_owed` (a record to the Conductor keeps its line). `measure.py` classes these lines as the
  lane look's (`lane look (run_alive.py)`), so the census counts each for `run_alive` and never for the writer `hand`.
  A record that cannot be written never stops the line.

## LIMITS

- `BEAT_S` 1200 s between two renewals: guards against a ledger line each look (14.3M + 7.5M weighted tokens of hand notes
  and renewals in the week to 2026-11-23 show the cost of chatter). 20 minutes is well under `lease_idle_minutes` (45).
- `SILENCE_S` 7500 s: guards against a hung run that keeps its lease. The longest allowed call is 7200 s (the Bash tool's
  background limit), so no call that the harness allows is past it. How often a run hangs is UNMEASURED.
- `LIVE_S` 3600 s: a reading older than this is not a live timer. The danger is a brief with no renewal lines while no
  program renews (GimmeSomeSlack blind cycle 5, 2026-11-16 1:03 AM PST, lost its closing checkpoint to a lapsed lease).
- `START_S` 120 s: a run this young whose Claude is not up yet is blind, not gone (`detached_helper.LAUNCH_GRACE_S`).
- Lane silence, two readings (`src/RimMandrake/Utils/two_readings.py`): works `LANE_WORKS_SILENT_S` 996 s, the longest
  measured working command that may show no sign (a walk staging that loads a game, Archmagi Claude transcripts of the
  week to 2026-12-14; the longest `winbuild.py` command read 504 s); hangs `LANE_HANG_SILENT_S` 15548 s, the FlowWorks
  fix run of 2026-12-13 (`dotnet.exe` through interop, 4 h 19 min, Windows CPU 0 s). The reading is WORKS up to
  5,847 s of silence, NO SIGN OF WORK from about 10,700 s (2 h 58 min), UNDECIDED between. The danger on the low side is a
  working run's child ended; on the high side a hung run that holds its mod for hours.
- Windows CPU of an interop command, two readings: ran `WIN_RAN_CPU_S` 0.31 s, the least of three readings of a
  `powershell.exe Start-Sleep` a few seconds after its start, 2026-12-14 (0.53 s and 0.59 s on SteveDesktop, 0.31 s on
  Archmagi; 67 to 75 MB); never ran `WIN_HUNG_CPU_S` 0 s (the FlowWorks `dotnet.exe`, 3 MB). A command is ended only
  below about 0.10 s, and only when both its age and the job's silence are `NEVER_RAN_AGE_S` or more (996 s, the longest
  measured working command); the job's reading may still be WORKS or UNDECIDED then. Before 2026-12-14 7:20 AM PST the end
  waited for the job's NO SIGN OF WORK reading (about 2 h 58 min of silence): GimmeSomeSlack's fix run stood 2 h 55 min on
  a `dotnet.exe` of 0.00 s and 3 MB until a hand ended it. The danger on the high side is the end of a Windows process that is working.
- `CPU_SIGN_S` 0.05 s: the least CPU gain that counts as work. The danger is a waiting process's stray clock tick read
  as work; a waiting interop relay and its waiting shell measured 0 ticks over 24 s (SteveDesktop, 2026-12-14).
- `CLOCK_SLACK_S` 2 s: `/proc/stat` btime is whole seconds, so a Linux start can read up to a second late.
- `RELAY_KEEP_S` 86400 s: a relayed reading of a job the host no longer reports is deleted after a day. The danger is
  a file kept for every lane job ever relayed; a hung job is relayed again at each beat, so its file is never a day old.
- `CMD_S` 300 s on each subprocess (`time_budget` class `rimflow`), and `TimeoutStartSec` 10 min on the unit: hang guards.
