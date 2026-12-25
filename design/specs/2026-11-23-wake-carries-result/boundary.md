# BOUNDARY: the run-end wake carries the run's whole last message and one state block, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/run_end_wake.py` (`report_of`, `render`, `state_block`, `default_readers`, `wait`) and the
`owed` field that `detached_helper.wake_conductor` hands to `post`, plus the Stop-hook launcher
`.claude/hooks/run_end_wake.py`.
Item: `RIMMANDRAKE_CARRY_RESULT_IN_CONDUCTOR_WAKE_408_FILES_OPENED`.
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_run_end_wake_result.py`. The item's acceptance
test is `design/specs/2026-11-23-agent-work-to-code/acceptance/rank5_wake_result_accept.py`.

The wait, the consume, the arming and the restart drain are older than this page. Their tests are in
`src/RimMandrake/rimflow/selftest_detached_wake.py`.

## READING: how much hook text reaches a window

READING: 100,000 characters arrive whole `[measured 2026-11-23, 9:11 PM PST, Claude Code 2.1.325]`. An `asyncRewake` Stop
hook wrote 100,000 characters on stderr and ended with exit 2, in an interactive test window (Sonnet 5.5). The head mark,
the middle mark and the tail mark were all in the window's 100,282-character user record, and in the record of the API
request. Transcript:
`/home/mandrake/.claude/projects/-mnt-d-ClaudeWork-scratch-wake-hook-measure-w/78f712cd-df8b-4fe7-a647-01ac2184caf5.jsonl`.
The hook and the reader of the transcript are in `D:\ClaudeWork\scratch\wake_hook_measure`.

The longest last message of 873 readable detached results was 5,248 characters `[measured 2026-11-23]`; the middle one was
2,258. So one wake would need about 20 of the longest results to pass 100,000 characters. The harness does not cut, so the
wake writes no side file and cuts nothing.

## ACCEPTS (the only inputs this is built for)

- **a-pending-record.** `{"unit", "state", "result", "item", "at"}` as `post` writes it, and an optional `owed` line
  (`detached_helper.owed_close`'s text, or ""), and an optional `report`: `report_of`'s answer as the host that ran the
  run read it (`run_host.relay_wakes`), for a result file that is not on this machine. `report_of` gives it back as it
  is, and reads no file.
- **a-result-file.** Claude's result JSON (`<unit>.out.json`): an object with `result`, and `is_error`, `subtype`,
  `result_index`, `session_id` when Claude wrote them. Its run record `<unit>.json` and its stderr `<unit>.err` stand
  beside it, or are absent.
- The Stop-hook launcher `.claude/hooks/run_end_wake.py` accepts `AGENT_SEAT` (trimmed, case insensitive) and
  `CLAUDE_PROJECT_DIR`. With no project directory, the launcher uses the repository containing its own file,
  including when the working directory is nested or has been deleted. A non-BENCH seat exits silently with code 0.
  Import and hook exceptions print a diagnostic and exit 0. Launcher checks are in
  `.claude/hooks/selftest_run_end_wake.py`.
- **a-reader.** A function with no argument that returns text. The readers of the window are `locks`
  (`game_lock.py query all`), `pipe` (`control.py show`) and `accounts` (`account_usage.py now`), each a subprocess in the
  clone of this code.

## DOES NOT SURVIVE (not promised)

- **a-wake-past-the-reading.** A wake of more than 100,000 characters. What the harness does with it is UNMEASURED.
- **a-waiter-of-older-code.** A waiter that armed before this code landed delivers the old one-line wake. The next Stop
  of the window arms a new waiter.
- **a-writer-that-dies-between-the-wake-and-the-line.** A writer that is killed after it posts the wake and before it
  writes the log line posts the wake again at its next look: that end wakes the window twice, and is not lost.
- **a-decision-in-plain-words.** A result that asks for a decision in its own words, with no `LEFT OPEN:`, no `OWED` and
  no failure, stands in the second group. The text is whole there too, and no line calls it routine.

- **an-armed-file-that-does-not-parse.** The armed file is written whole. One that does not parse is read as another
  waiter's: this waiter consumes nothing and leaves, and the run end stays pending for the next Stop.
- **a-state-folder-that-cannot-be-read.** When the state folder cannot be read (the disk is gone), the waiter reads no
  run end and tries again at each poll. It consumes nothing. The Conductor log line is the record.

## PROMISES (each one is owed a check of the same name)

- **the-whole-last-message.** The wake holds the last message of each run, whole, at any length. For a run whose report
  stands before a late remark, it holds the report that `detached_helper.run_report` reads.
- **could-not-look-is-said.** `report_of` keeps four answers apart. `value`: a last message. `empty`: the file was read
  and its last message is empty. `failed`: the result is an error, and its text is kept. `could_not_look`: no path, no
  file, an empty file, half a file, or a file with no last message in it. The line names the path and the cause, and
  holds the run's stderr text. No stderr file, an empty one and one that cannot be read are three different words.
- **the-decisive-run-stands-first.** A run stands before the others when its state is not success, its status is not
  `value`, its text holds `LEFT OPEN:` (in any letter case) or the word `OWED`, or its record says that it is owed. No heading or line calls a
  result routine, good or done.
- **no-spend-field-is-carried.** Only the last message leaves the result file. Its cost, token and cap fields never do. When the
  spend watchdog stopped a run, its sentence stays and the figure in it goes.
- **a-block-line-carries-its-time.** Each line of the state block starts with the local Pacific time of its reading.
- **a-reader-never-holds-the-wake.** A reader that raises, hangs past the deadline or returns nothing reads COULD NOT LOOK
  with its name and its cause. The other readers still answer. An answer that was looked for and is empty reads
  `none (looked)`.
- **the-pipe-answer-stays-short.** Item switches and family switches that are OFF are one counted line that names the
  command that lists them. Every other line of `./pipe show` stays whole, except the game lines that `locks` already
  holds.
- **the-window-reads-it-whole.** `wait` gives back the rendered text with the state block at its end, and the hook writes
  that text whole on stderr. The launcher preserves the logic module's exit code and stderr; its subprocess checks
  in `.claude/hooks/selftest_run_end_wake.py` exercise the project override and the fallback with a whole wake.
- **a-wake-is-never-lost.** The state block is read before the run ends are consumed, and the hold, the window
  and the owner of the wait are read again after it. A run whose result or record breaks the renderer is still named, with its path and the
  cause.
- **standing-conductor-log-watcher.** `run_end_wake.wait` (wired by `hook_main` with `default_conductor_log()`) watches
  the Conductor log automatically on every Stop without window arming, waking the live Conductor window within one poll
  when new lines matching the watched tags arrive, advancing its byte cursor so none repeat, resetting on truncation or
  rotation. A line that is not about a run end that a wake carries wakes the window.
- **one-run-end-makes-one-wake.** The end of a run wakes the window once, for a run on either machine. The writer posts
  the wake first and writes the `DETACHED RUN ENDED` line after it (`detached_helper.finish`, `run_host.relay_ends`). The
  log watcher leaves out the line of a unit whose wake, posted at or after the line's stamp, stands in `pending/` or
  `delivered/` (`_wake_carries`). With no such wake, the line wakes the window: a wake that was not posted, a pending
  file that cannot be read, a later end of the same unit, another unit whose name starts the same, and a clone return.
  On 2026-12-25 the relay wrote the line first and posted the wake 7 to 22 s after the line's stamp: four ends of runs
  on Guardian woke the window twice.
  Tests: `t_one_run_end_makes_one_wake`; `selftest_run_host.py` `t_one_host_run_end_makes_one_wake`;
  `selftest_detached_helper.py` `test_a_finish_wakes_before_its_log_line`.

The changes-only view of the state block has its own page: `design/specs/2026-11-26-wake-state-changes-only/boundary.md`.

## LIMITS

- `STATE_DEADLINE_S` 20 s: guards against a hung reader that holds the wake (the item's contract). `./pipe show` took
  0.5 s and the accounts took 7.3 s at a load of 42 `[measured 2026-11-23]`.
- `READER_S` 18 s, the subprocess timeout of one reader: a hung child is killed before the block's deadline, so it does
  not outlive the hook. It is the same hang guard.
