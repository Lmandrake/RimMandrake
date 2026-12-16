# Whole waste read: run_end_wake.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 40.
Read all 846 lines at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on 2026-12-16 (Work Desktop, macOS,
detached worker w12). Source SHA256 before the fix: `4c3e749fb0ffe308b27ba4d74d7d6f3aaec8e8747d649858365204c3f66abda5`;
after: `d45dec2ba0fa14b6e2208b2b1ff7cbf5d80a4b5ea996e307b4689efd74fb06f9`.

## Before the read

The file existed. The newest clean record of this path is `infrastructure/state/code_review/BENCH.jsonl`, 2026-11-29;
the later flag in `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl` (2026-12-03, "dropped full wake state
after compact_boundary, sidechain, or zero-usage turns") remains debt; `context_tokens` now handles those three shapes,
but this waste read neither clears the flag nor declares the component CLEAN. No `reads/` report covered this file.

## Recurring callers

- **The Conductor window's Stop hook** (`.claude/settings.json` Stop, `.claude/hooks/run_end_wake.py` -> `hook_main` ->
  `wait`). `wait` is a loop: one poll every `POLL_S` = 3 s for up to `MAX_WAIT_S` = 23 h while the window is idle, so
  up to 27,600 polls per arming. This is the path that counts.
- `detached_helper.finish` / `wake_conductor` (each detached run end of seat BENCH) -> `post`.
- `run_host.relay_wakes`, `idle_assets_check.py`, `troubleshooter_prod.py` (timers) -> `post`, `live_window`.
- `seat_restart.py` wake -> `conductor_log_since`, `advance_log_cursor`; `now.py`, `wake_screen.py` -> `state_block`,
  `default_readers`; `whole_jobs.py`, `messenger.py` import the module.

## Measured findings

- **The owner door was replayed whole at each idle poll, wasteful, fixed.** In `wait`, each poll called
  `_door_waiting` -> `owner_door.pending_for`, which reads and parses `inbox.jsonl` and `marks.jsonl` whole
  (`owner_door._folded`), and `under_test` walked the process ancestry for the door's test guard. Both files are
  append-only and untrimmed (the door's page). Measured with a scripted 50-poll idle wait on a temp state folder
  (fake clock, `builtins.open` counted), old -> new:
  door of 0 lines: 2.0 -> 0.04 door-file opens a poll, 0.32 -> 0.24 ms a poll;
  1,000 lines (226 KB): 2.0 -> 0.04 opens, 3.11 -> 0.79 ms a poll;
  10,000 lines (2.3 MB): 2.0 -> 0.04 opens, 34.48 -> 0.72 ms a poll.
  The old cost grows linearly with the door, multiplied by up to 27,600 polls per arming. The fix (`_door_watch`)
  stats the two files at each poll (inode, size, mtime) and asks the door again only when one changed; any written
  line or mark changes the size. A door that cannot be named (test door, unreadable rule) still asks at every poll, as
  before. The new check `an-idle-poll-reads-no-unchanged-door` in `selftest_run_end_wake_result.py` failed on the old
  code (44 door-file reads over 20 idle polls and one wake) and passes on the new (at most 8), and it also proves a
  line written mid-wait still wakes the window at the next poll.
  The live door's size on Archmagi: COULD NOT LOOK (no ssh route to Archmagi from this Mac). The ledger shows 33 door
  ledger events across 3 days (2026-12-03..05), so the live door is likely small today; the fix guards the growth.

## Listed, not fixed

- **The log-cursor file is read twice a poll, wasteful, polish.** `_log_waiting` reads `log_cursor.json` in
  `_read_new_log_lines` and again before it advances: 2.02 opens a poll, measured 40.1 us a read here. That is
  about 2 s of reads per 23 h arming. Polish: well under the bar.
- **The Conductor log is opened at each poll**, 1.0 open a poll, but it reads only past the cursor (a stat-sized
  read). No finding.
- **`slim_state`'s `now` argument** has no caller that passes it (`git grep "slim_state("`: one call site, no `now=`).
  It is a test seam of the same shape as `state_block`'s, so it is polish, not dead code.
- **The alias `"AGENT BENCH"` in `NAMES`** is still read: `set_session_title.py` and `session_match.names_of` keep the
  role file's "AGENT BENCH" title. It is not stale.
- **`short_pipe`'s old `scope OFF: why` pattern** still matches live output: `pipeline_control.py:939` prints
  `"%s OFF: %s"`. It is not stale.

No dead function: each top-level name with no outside caller is used inside the file (`git grep -w` per name).
No duplicate decider met the bar: `detached_helper.context_tokens` and this file's `context_tokens` answer different
questions (whole-transcript holder context with output tokens against the tail's last input context, with a
compaction reading None), so they are not two deciders of one fact.

## Tests before and after

Before (origin/main): `selftest_run_end_wake_result.py` PASS 72/72; `selftest_run_end_wake_slim.py` 12/12.
After: 74/74 (the new check has two rows) and 12/12; `selftest_owner_door.py` all passed; `selftest_detached_wake.py`
22/22; `selftest_troubleshooter_prod.py`, `selftest_idle_assets_check.py` (16), `selftest_wake_reads_once.py` (27),
`selftest_said.py` (28) and `.claude/hooks/selftest_run_end_wake.py` pass. `selftest_run_host.py` fails two checks
(`/mnt` read-only, no `systemctl`), the same way on unchanged origin/main on this Mac: these failures were already
there, and are a platform limit.

## NOT READ

The live wait's process cost on Archmagi (no /proc and no systemd here), the live door's size, and what the harness does
with an `asyncRewake` exit 2: all COULD NOT LOOK from this Mac. No daily savings are claimed beyond the per-poll
measurements above.
