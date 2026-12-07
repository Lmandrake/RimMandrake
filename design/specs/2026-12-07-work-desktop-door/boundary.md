# The Work Desktop door — Boundary

Code: `src/RimMandrake/Utils/work_desktop_door.sh`.
Selftest: `src/RimMandrake/Utils/selftest_work_desktop_door.py`.
Channel rules: `infrastructure/agents/gemini_worker/CHANNEL_TO_ARCHMAGI.md`.
Page written by RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING (2026-12-07), the first change after the
code-review rule gave this script no page.
Offline simulation: yes. The selftest runs the real script against temporary message folders, a temporary
control store and a temporary lane state.

## Accepts

- One verb per call, from the Work Desktop over its own SSH pipe (`docker exec ... tailscale ssh ...`): `ping`,
  `say` (text on standard input), `hear [N]`, `follow [N]`, `snapshot`, `gemini-holds`, `quiet-files [N]`. The
  Conductor's own verb `tell` runs on Archmagi.
- The folders and files from `RM_WORK_DESKTOP_DOOR_DIR`, `RM_CONDUCTOR_LOG` and `RM_CONTROL_DB` when they are set.
  `RM_LIST_DISPATCH_DIR` sets the lane state for `gemini-holds`. `RM_QUIET_SCAN_REPO` sets the repo root for
  `quiet-files`.

## Does not survive

- A machine with no working `flock`. The lock cannot be taken, and `say` and `tell` exit 2 (a refusal, not a
  survival).
- Archmagi down or its SSH refused. The Work Desktop's own pass reads that as "could not look". The door writes
  nothing.

## PROMISES

- **verbs_and_bounds.** `ping` prints one `DOOR OK` line with the control revision and both message counts. `say`
  stores a message and writes one NEEDS CONDUCTOR line in the Conductor's log. An empty message, or one over 256 KiB,
  exits 64 and stores nothing. `hear N` prints each message above N, then `LAST n`. An invalid cursor or an unknown
  verb exits 64. `snapshot` prints the control store copy as JSON. A store that cannot be read exits 2.
- **gemini_holds_lists_the_lanes_archmagi_jobs.** `gemini-holds` prints `{"schema": 1, "at", "holds"}`. The holds
  are the tickets of the Archmagi Gemini lane's jobs that run on Archmagi now (`codex_lane.gemini_holds_doc`): never a
  Work Desktop job, never an ended job. A lane state that cannot be read prints COULD NOT LOOK and exits 2. The Work
  Desktop worker takes none of these tickets (on 2026-12-07 one ticket ran on both machines).
- **quiet_files_lists_the_quiet_scans_candidates.** `quiet-files [N]` prints `{"schema": 1, "at", "enabled",
  "paused", "quiet_days", "total", "files"}` from `quiet_scan.door_files_doc` (up to `N`, default 50): files unchanged
  7 days or more, mod content first, not yet read at their current bytes, honoring `quiet_scan.enabled`, owner holds
  and pauses. When disabled or paused, `files` is `[]`. An invalid limit exits 64. An unreadable repo, store or pause
  prints COULD NOT LOOK and exits 2.
- **lock_failures_refuse_and_clean_up.** If the message lock cannot be taken or opened, `say` and `tell` exit 2. They
  write no message and leave no temporary file.
- **hear_last_never_skips_concurrent_message.** If a message lands while `hear` prints, the `LAST` that `hear`
  prints never passes over that message.
- **follow_never_repeats_a_concurrent_message.** If a message lands while `follow` prints, `follow` prints it
  exactly once.
- **hear_reads_a_leading_zero_name.** A message file whose name has a leading zero (`08.md`) is read as its number.
- **leading_zero_message_number_no_octal_crash.** A cursor or a stored number with a leading zero is read in base 10.
  It never stops the script as an octal error.
