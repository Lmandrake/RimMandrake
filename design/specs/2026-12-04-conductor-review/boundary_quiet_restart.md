# Boundary: the Conductor's soft restart at a quiet moment, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART. His card answer of about 9:17 AM PST
2026-12-04: "Soft restart at a quiet moment" (the 400,000 line kept as the backstop). Plan: `summary_and_plan.md`.

Code: `src/RimMandrake/rimflow/seat_restart.py` (the quiet line in `_one`, the backstop branch; a quiet restart's
notice rule in `cursor_verdict` and its hold in `_pending`; `is_conductor_log_watcher` and `conductor_holds`), the keys `backstop_quiet_tokens` and
`backstop_quiet_idle_s` in `seat_restart.DEFAULTS` and in the BENCH entry of `src/RimMandrake/rimflow/dispatcher_schedule.json`.
The rest of the restart keeps the promises of its own selftests (`selftest_seat_restart.py`,
`selftest_seat_context_backstop.py`, `selftest_conductor_reset_mode.py`).

## ACCEPTS

- **a-window-reading.** The tick's reading of the window: status, `tx` (ctx_tokens, last_kind, last_at), `last_human`
  (the time of his last typed message), the helpers, the reset switch.
- **the-two-keys.** `backstop_quiet_tokens` (0 = off) and `backstop_quiet_idle_s`, from the schedule JSON. They are not
  in the control store: a new declaration on the migrated `role-schedule` step reads MISSING until a store row exists,
  and that stops every schedule reader.

## DOES NOT SURVIVE (not promised)

- **a-message-typed-into-the-ui-and-not-sent.** Text that he types and has not sent is not in the transcript. The
  restart cannot see it. The quiet wait (`backstop_quiet_idle_s`) is the only guard.
- **a-message-sent-in-the-grace.** A message that he sends after the request cancels it (the restart's cancel scan, as
  for every backstop); `his-message-still-cancels-a-quiet-restart` checks it for the quiet restart.
- **a-watcher-of-another-shape.** Only the Conductor log watcher is known to end with the window. Another watcher (of
  the account plan, of a job) still holds every restart but a goodbye.

## PROMISES (each one is owed a check of the same name)

- **quiet-fires-without-his-four-hours.** Over `backstop_quiet_tokens`, a window whose turn ended
  `backstop_quiet_idle_s` ago, with his last message older than that ended turn and no helper alive, goes pending and
  is killed at grace. It does not wait for `backstop_human_idle_s`. Its reason names the quiet restart.
- **no-quiet-restart-when-he-waits-or-a-reply-runs.** No quiet restart when: his message is the last record; a reply
  is in flight; the window is busy; the turn ended less than `backstop_quiet_idle_s` ago; his last message is later
  than the ended turn; his last message cannot be read; a helper is alive; his reset switch reads hold.
- **under-the-quiet-line-today-rule-stands.** Under the quiet line, the soft rule of before stands (4 h of his silence).
- **off-without-the-key.** `backstop_quiet_tokens` 0 makes no quiet restart.
- **machine-notice-delays-never-cancels-a-quiet-restart.** A machine notice (a task notification, a Monitor event) that
  lands after a quiet request holds it until the notice's turn ends, then the kill comes. It neither cancels nor fails
  it. A soft backstop restart keeps the old rule. MEASURED 2026-12-05 (`quiet_restart_replay.py`, 25 windows): 39 of 47
  quiet requests were cancelled by a notice before this rule.
- **his-message-still-cancels-a-quiet-restart.** His message after the request cancels it.
- **log-watcher-ends-with-the-window.** The Conductor log watcher of the diagnosis card (its `while true ... sleep` loop,
  or its `tail -F` form, on the Conductor log) holds no Conductor restart: it ends with the window, and the fresh window
  starts its own. Any other background command still holds, and the hold line names only it. A doorbell seat's restart
  still waits for every command. MEASURED 2026-12-05: the watcher was open to the window's end in 332 windows (median
  96 min) and held every restart but a goodbye.
- **schedule-keys-the-line.** The frozen fixture of the schedule JSON (the live file carries the same keys) sets the quiet line between the soft line
  and the hard line, a quiet wait of at least 60 s, and the line's danger in `_backstop_quiet_tokens`.

## LIMITS

- `backstop_quiet_tokens` 250000. Danger: a window that waits for the 400k line dies mid-talk (54 of 64 Conductor
  windows ended at it in the review week). Ends no work: the wake carries his words to the fresh window.
- `backstop_quiet_idle_s` 600 s. Danger: a short wait cuts his reading of the last reply, or a reply he is typing; a
  long wait leaves the window to the hard line, which restarts it mid-talk. MEASURED 2026-12-05 by
  `quiet_restart_replay.py` (the real `decide` on a fake clock) over 210 Conductor windows of 2026-11-14..12-05: wait
  300 s, 68 quiet kills (29 with his next message within 30 min) and 13 hard-line kills; 600 s, 53 (25) and 19; 900 s,
  36 (14) and 30; 1200 s, 23 (9) and 33. His reply after an ended turn came within 656 s in 90 percent of 996 replies.
  Past 600 s the hard-line kills rise faster than the quiet kills while he is present fall, so 600 s stays. The
  schedule's `_backstop_quiet_idle_s` carries this reading. Readings: `design/specs/2026-12-05-conductor-finish/boundary_quiet_replay.md`.

## LIFE CYCLES

- **a quiet moment:** tick → the backstop branch → ctx over the quiet line → turn ended 600 s ago, his last message
  answered, no helper → pending → grace → kill → the fresh window runs the wake.
