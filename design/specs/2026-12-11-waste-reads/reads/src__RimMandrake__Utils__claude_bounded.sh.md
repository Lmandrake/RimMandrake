# Whole waste read: claude_bounded.sh

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 103.
Read all 291 lines (16,447 bytes) at origin/main `995ac116b54a63f6f1e732e14f338b782781ed98` on
2026-12-16, between 08:05 and 08:31 PST, on the Work Desktop (macOS). Source SHA256:
`d70d19acc2ab58dfde7b4510b3cf0c8c2b1879fcf2e642ed772abb94addb9b4e`. The newest commit on the source was
`274b0db660e830d58d808163ad0e92293b94586f` (2026-12-03).

## Before the read

`git pull --rebase` succeeded and the file exists. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1403` (2026-12-05), which has the same SHA256 as the source
read here. That record is before the 2026-12-11 rule date, so this read was owed. No later read in `reads/` and no flag
covers the file.

## Recurring caller

The queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → this file.
Measured callers in the source: `detached_helper.py:1987` and `:2780` (the unit's argv runs the clone's own copy),
`role_launch.py`, `dispatcher.py`, `seat_restart.py`, `install_wt_seat_profiles.py`, `findings_judge.sh` and
`seat_loop.sh` (`git grep -l claude_bounded`). Each call runs the wrapper **once for each Claude session started**. The
wrapper does not loop and reads no store. The cost of a run is what the wrapper does before it hands over to `claude`,
and that cost is paid once for a session of minutes to hours.

## Measurements

Taken on this Mac with stub `claude`, `systemd-run`, `systemctl`, `flock` and `cmp` on PATH (each stub logs its call),
real `python3`, `dirname`, `mkdir` and `chmod` behind logging wrappers. The machine's load average was about 32 during
the measurement (`uptime`), so the wall times are high. One stub exec cost 0.129 s at that load.

- Process starts before `claude` on a session launch (`-p hi`): 2 `systemd-run` (the capability probe at line 196 and
  the scope at line 275), 2 `cmp` (tmpfiles rule and slice unit), 1 `systemctl` (`is-enabled`), 1 `python3`
  (`effort.py level`), 2 `dirname`, 1 `mkdir`, 1 `chmod`, 1 `flock`. The count was the same on all 5 runs.
- On a non-session subcommand (`auth status`): 1 `dirname`, 0 `python3`, 2 `systemd-run`.
- Wall time of one stubbed launch: 1.64 s to 3.65 s across 5 runs. User and system CPU: 0.03 s and 0.05 s
  (`/usr/bin/time -p`). Most of the wall time is process start under this load, not work.
- `effort.py level` alone: 0.13 s to 0.23 s wall time (3 runs), 0.01 s user. `-X importtime`: `argparse` is the largest
  import at 2.5 ms total.
- The real cost of the two `systemd-run --user --scope` calls on Linux (scope creation in the user manager):
  COULD NOT LOOK. This Mac has no systemd. The probe at line 196 makes and ends one empty scope on each launch.

## Findings

- **The script directory is computed twice, polish, listed.** Line 161 (`EFFORT_TABLE`) and line 169 (`HERE`) each run
  `cd "$(dirname ...)" && pwd` on the same path: 1 extra subshell and 1 extra `dirname` for each session launch. The cost
  was 75 ms at load 32 (50 runs averaged) and is lower on an idle machine. That is one time for a session that runs for
  minutes. The finding is real but small, and the file is run from the run's own clone while it executes. A run that
  edited this wrapper during its own session once ended with a false failure
  (`design/specs/2026-12-02-brittle-tools-cleanup/record.md` §A run that edits its own launch wrapper ends with a false
  failure). Not fixed: the gain is far smaller than that risk.
- **The scope probe is a second `systemd-run` on each launch, polish, listed.** Line 196 starts an empty scope to test the
  capability before the real scope at line 275. The comment at lines 190–195 gives the reason: a proxy check once
  silently downgraded every seat to UNBOUNDED. If the probe were removed, a failed real `systemd-run` could not be told
  apart from a failed `claude`. That change would alter behaviour and is not small. Its cost on Linux: COULD NOT LOOK.
- **Two lists decide "this subcommand is not a session", polish, listed.** `skip_args` / `effort_wanted` (lines 119,
  143) and `launch_permissions.py` (`NOT_SESSION` at line 63, `proc_verdict` at line 766) hold different sets.
  Only the shell lists hold `daemon`, `agents`, `-v`, `-h` and `--help`. Only the Python reader holds `bg-pty-host`.
  The two have different jobs: the shell decides one launch, and the Python reads launch lines as text or as
  process argv. `git grep` found no call site that passes `daemon`, `agents`, `doctor`, `install`, `plugin`,
  `setup-token`, `mcp`, `-v`, `-h` or `--help` through `claude_bounded`, so no record shows the two lists giving
  different answers on a real input. With no differing input, this is polish under the method.
- **Growth with no bound: none found.** The wrapper appends to no file. The seat temp `~/.seat-tmp/<SEAT>` is aged out
  after 3 days by `claude-seat-tmp.conf`, which the wrapper installs. The size of the live directory on the Linux hosts:
  COULD NOT LOOK from this Mac.
- **Dead code: none found.** Every branch has a caller or a documented use: `remote-control` (seat windows), the
  `CLAUDE_SCOPE_UNIT` and `CLAUDE_SCOPE_RUNTIME_MAX` names (`role_launch.py`, `detached_helper.py`), and the `MEM_MAX`
  override (`install_wt_seat_profiles.py:190`, `MEM_MAX=16G`). `SWAP_MAX` and `SEAT_TMP_ROOT` have overrides in use
  (`infrastructure/stevedesktop/testcentre_env.sh:120`) or appear in the usage text.
- **A requirement that is gone: none found.** The WSL out-of-memory history in the header still applies: Archmagi and
  SteveDesktop seats run under WSL systemd. No ruling or commit found retires the tool cgroup, the seat temp or the
  terminal reset.

Fixes: none. No significant finding met the method's bar (a measured waste on a recurring path that is large relative
to that path's work).

## Tests

No code changed, so no new test. The tests that exercise this file were run before the read on unchanged origin/main:

- `python3 src/RimMandrake/Utils/selftest_launch_permissions.py`: GREEN, 0 failed (includes
  `t_the_one_launcher_adds_a_forgotten_flag`, which runs this script with stubs).
- `python3 src/RimMandrake/rimflow/selftest_effort_ladder.py`: RED, 1 failed, and the failure was there before this read.
  The failing check is `the tile lines: Conductor medium, Messenger low, an Opus tile high`, which raises
  `UnknownModel(... ANTHROPIC_DEFAULT_FABLE_MODEL is unset ...)` from this Mac's environment. It does not touch this file.
  `t_the_one_launcher_adds_a_forgotten_effort`, the part that runs `claude_bounded.sh`, passed.

## What is NOT READ

- Linux behaviour: real `systemd-run` scope creation time, the cgroup set-up inside `SEAT_INNER`, `flock` under
  systemd-tmpfiles, and the live `~/.seat-tmp` size. This Mac has no systemd, `/proc` or cgroup v2 root: COULD NOT LOOK.
- Which callers' timers are enabled and how many launches each makes in a day: not measured.
- `claude-seats.slice` and `claude-seat-tmp.conf` themselves (configuration, outside this code-read queue).
