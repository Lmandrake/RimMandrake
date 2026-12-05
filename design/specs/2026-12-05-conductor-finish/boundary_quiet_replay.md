# Boundary: the replay of Conductor transcripts through the real restart decision, Design Version 0.1.0

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, parts 3 and 4. The owner's order of
2026-12-05: "Finish building yourself". The soft restart at a quiet moment had never fired on a live window, and its
quiet wait (600 s) was a guess.

Code: `src/RimMandrake/rimflow/quiet_restart_replay.py` (all of it). The decision it replays is `seat_restart.decide`
(page `design/specs/2026-12-04-conductor-review/boundary_quiet_restart.md`).

Offline simulation: yes. This is the simulation: the real code (`tx_summary`, `last_human`, `cursor_scan`, `decide`)
against a fake clock and a growing copy of each real transcript.

## ACCEPTS

- **a-transcript-folder.** Claude Code transcripts (JSONL) of the Conductor's clone, each window at least
  `--min-bytes` (default 1 MiB), last written on or after `--since`.
- **the-schedule.** The BENCH restart keys of `dispatcher_schedule.json`; `--idle` replaces the quiet wait.

## DOES NOT SURVIVE (not promised)

- **what-a-transcript-does-not-hold.** The window's status in its session file is read as idle when the last record
  ends a turn. The reset switch is read as auto. A helper is alive from its first to its last record. A background
  command runs from its tool call to the notice that names its tool-use id; one with no notice runs to the end.
- **a-kill-after-the-last-record.** The replay ticks on after a window's last record. A kill there is counted apart and
  is not a fire: the window may already be gone.

## PROMISES (each one is owed a check of the same name)

- **quiet-window-is-killed-at-the-quiet-wait.** A window over the quiet line, his message answered and idle, is killed
  one quiet wait after its turn ended, at the tick; the wait asked is the wait replayed.
- **his-waiting-message-is-never-killed.** His message as the last record is never killed.
- **machine-notice-delays-the-kill.** A notice that lands after the request delays the kill to its turn's end and
  cancels nothing.
- **log-watcher-holds-nothing-other-commands-hold.** The Conductor log watcher holds no kill; another background
  command holds it until its notice.
- **summary-counts-kills-inside-the-window-only.** A kill after the window's last record is not counted as a fire, and
  is named.

## LIMITS

- `TICK_S` 120 s: the Dispatcher's tick, a fact of the system replayed, not a limit.
- `GRACE_LOOK_S` 30 min: the line under which his next message counts as "he was still at the desk". A reading, not a
  limit that ends work.
- The replay of 210 windows took about 12 min for one quiet wait. No deadline: the command is run by hand, through
  `waitalive.py run` when long.

## LIFE CYCLES

- **a measurement:** `quiet_restart_replay.py run --rows --idle 300 --idle 600 ...` → one line per window and one
  summary per wait. `quiet_restart_replay.py gaps` → his reply gaps after an ended turn.

## THE READINGS OF 2026-12-05 (210 windows of 2026-11-14..12-05)

- Before the fix, at 600 s: 94 quiet requests; with grace to the kill, 20 kills. In 25 windows, 39 of 47 quiet
  requests were cancelled by a machine notice, and the Conductor log watcher held the rest.
- After the fix: wait 300 s, 68 quiet kills (29 with his next message within 30 min), 13 hard-line kills; 600 s, 53
  (25), 19; 900 s, 36 (14), 30; 1200 s, 23 (9), 33.
- His reply after an ended turn (996 replies): median 116 s, 90 percent within 656 s, 95 percent within 1094 s.
