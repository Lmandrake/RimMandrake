# BOUNDARY: the owner's message door, Design Version 0.1.0

Item: `RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT`. The need: the owner had urgent words for
the Conductor while its window was in a long turn at 483k tokens, and the window closed in the middle of his questions
(2026-12-03). No model may stand between his words and the Conductor.

Code: `src/RimMandrake/rimflow/owner_door.py` (the inbox, its marks, the readers' shared parts, the ledger write),
`door` (the short command `./door "<his words>"`), and the three readers: `src/RimMandrake/rimflow/run_end_wake.py`
(the Conductor window's Stop hook, `asyncRewake`), `src/RimMandrake/rimflow/seat_restart.py` (`cmd_wake`, `_wake_door`)
and `src/RimMandrake/rimflow/role_launch.py` (`prompt`, `_door_lines`: the Conductor role's headless run).

The messenger window has its own page: `design/specs/2026-12-03-owner-messenger-window/boundary.md`.

Checks: `src/RimMandrake/rimflow/selftest_owner_door.py`. Each promise below has a check of the same name. The
selftest takes `--mutants`: each planted fault must turn its checks red, and the real code must pass.

## Offline simulation: yes, and why

Yes. The door is a small state machine on files: lines, `shown` marks and `read` marks. Its readers are real code run
on a temporary state folder with a fake clock, a fake window (a live or dead pid) and a fake ledger command. A restart
is simulated as a reader that shows lines and is then killed before the window's next Stop. Nothing of the logic is
copied into the tests. What the simulation cannot cover is the harness: whether Claude Code delivers an `asyncRewake`
exit 2 to a window that is busy. That is the live reading of the item.

## ACCEPTS (the only inputs this is built for)

- **a-line.** Words of any script (UTF-8), with new lines. On standard input (`-`, kept byte for byte: no trim and no
  newline translation) they may be of any length. As arguments (`./door` passes them after `--`, so words that start
  with a dash are words) each argument stays under the system's limit: 128 KiB on Linux. A longer argument never
  starts the command (E2BIG): the shell says so, and no line is written.
  `who` is `OWNER` (the default) or a seat name. `via` names a messenger, or nothing.
- **a-state-folder.** `<doorbell.state_dir()>/owner_door/` on the agent storage root, or `RM_OWNER_DOOR_DIR`. It holds
  `inbox.jsonl` (one JSON object per line) and `marks.jsonl` (`shown`, `read`, `ledger` and `ledger_fail` marks). Both
  files are append-only.
- **a-window.** The Conductor window that `run_end_wake.is_conductor_window` accepts, with the session id of its hook
  input. A session that cannot be read is no window: that reader shows nothing.
- **a-quick-run.** A Conductor role launch: `role_launch.prompt` for the role named `Conductor`, any mode.

## DOES NOT SURVIVE (not promised)

- **a-torn-line.** A line of `inbox.jsonl` that does not parse is skipped and counted. Each reader names the count.
- **a-kill-between-ledger-and-mark.** A kill after `rimflow note` wrote his words and before the `ledger` mark is
  written. The next ledger pass then writes his words a second time.
- **a-wake-with-no-session.** A wake whose window session cannot be read marks its lines shown to a key no Stop hook
  holds. The window's next Stop shows those lines again. That is a repeat, never a loss.
- **a-harness-that-drops-a-rewake.** A window that gets the Stop hook's exit 2 and never starts the turn. The lines
  stay unread, and the next wake or Stop shows them again.
- **a-test-process-on-the-real-door.** A test process (`test_process.under_test`) that did not point
  `RM_DISPATCHER_STATE` or `RM_OWNER_DOOR_DIR` at a temp folder reads no door: each reader is silent, and `say`
  refuses. So a selftest can never mark his real lines shown.
- **a-door-unreadable-at-stop.** An inbox that cannot be read when the Conductor window's turn ends. The Stop hook
  does not wake the window for the door alone (`run_end_wake._door_waiting` reads it as nothing waiting), because a wake
  on every Stop would loop a window whose door stays unreadable. A wake for a run end, the next `seat_restart.py wake`
  and the quick run each print COULD NOT LOOK with the cause.
- **a-busy-window-with-no-stop.** A turn that never ends shows nothing. The quick run and the next wake still read
  every unread line.

## PROMISES (each one is owed a check of the same name)

- **one-command-one-line.** `owner_door.py say` (and `./door`) appends one line: the Pacific time from `date`, who
  wrote it, and the words, byte for byte. The inbox splits records at LF only, so a U+2028 in his words never tears a
  line. It prints the line's id. It returns before the ledger write.
- **the-words-whole.** Every reader prints each unread line's words byte for byte, oldest first, with its time and who
  wrote it. No reader cuts, joins or summarises them.
- **shown-at-the-ended-turn.** At the Conductor window's Stop, the waiter delivers every unread line that it has not
  yet shown to that session, with exit 2, before any run end. It delivers them with no run end pending.
- **read-only-after-a-turn-printed-it.** A line is marked read only at the next Stop of the session that it was shown
  to, or by `owner_door.py ack` from a Conductor run. A reader that only shows a line marks it `shown`, never read.
- **no-line-lost-at-a-restart.** A line shown to a window that dies before its next Stop stays unread. The next wake
  prints it.
- **first-in-the-wake.** `seat_restart.py wake` for the Conductor seat prints the unread lines before anything else.
  With none unread, it prints nothing, so the compact wake keeps its byte budget. When the inbox cannot be read, it
  prints COULD NOT LOOK with the cause.
- **the-quick-run-carries-them.** The Conductor role's launch message holds each unread line word for word, and the
  `owner_door.py ack --ids … --by <unit> --log` line. That command writes each line into the Conductor log, word for
  word, and marks it read.
- **his-words-on-the-ledger-once.** A line whose `who` is `OWNER` goes on the ledger as `--owner-said` on the item
  `owner_door.LEDGER_ITEM`, by one `rimflow note`. A line with a `ledger` mark is never written again. A failed write
  leaves a `ledger_fail` mark with its text, and the next pass tries again. Two passes at one time write once (a lock).
  Only the live door (`<doorbell.DEFAULT_STATE>/owner_door`) writes the real ledger: a door on any other folder, a
  test or a try from a shell, writes nothing there.
- **a-run-cannot-speak-as-him.** On his real door, `owner_door.py say` (and `./door`) writes a line as `OWNER` only
  when the call has a terminal or names its relaying window (`--via`, the messenger). A call with neither is a run's
  call: it is refused with exit 2, no line is written, and the refusal names `./publish` and `rimflow note`. A line
  under another name, and any line on a test door, is written. The danger: a run's words reach the Conductor and the
  ledger as his words (line 20261213-135703-53f641: a fresh reader ran `./door <six file paths>` to land its files).

## LIMITS

- `owner_door.DATE_S` 10 s: a hang guard on `date`. `date` returns in milliseconds; past the limit the line takes the
  time from Python, and the line says so.
- `owner_door.LEDGER_S` (`time_budget.RIMFLOW_S`): a hang guard on one `rimflow note --publish`.
