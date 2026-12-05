# Boundary: the Conductor's soft restart at a quiet moment, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART. His card answer of about 9:17 AM PST
2026-12-04: "Soft restart at a quiet moment" (the 400,000 line kept as the backstop). Plan: `summary_and_plan.md`.

Code: `src/RimMandrake/rimflow/seat_restart.py` (the quiet line in `_one`, the backstop branch), the keys `backstop_quiet_tokens` and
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
  for every backstop); it is not a promise of this page.

## PROMISES (each one is owed a check of the same name)

- **quiet-fires-without-his-four-hours.** Over `backstop_quiet_tokens`, a window whose turn ended
  `backstop_quiet_idle_s` ago, with his last message older than that ended turn and no helper alive, goes pending and
  is killed at grace. It does not wait for `backstop_human_idle_s`. Its reason names the quiet restart.
- **no-quiet-restart-when-he-waits-or-a-reply-runs.** No quiet restart when: his message is the last record; a reply
  is in flight; the window is busy; the turn ended less than `backstop_quiet_idle_s` ago; his last message is later
  than the ended turn; his last message cannot be read; a helper is alive; his reset switch reads hold.
- **under-the-quiet-line-today-rule-stands.** Under the quiet line, the soft rule of before stands (4 h of his silence).
- **off-without-the-key.** `backstop_quiet_tokens` 0 makes no quiet restart.
- **schedule-keys-the-line.** The frozen fixture of the schedule JSON (the live file carries the same keys) sets the quiet line between the soft line
  and the hard line, a quiet wait of at least 60 s, and the line's danger in `_backstop_quiet_tokens`.

## LIMITS

- `backstop_quiet_tokens` 250000. Danger: a window that waits for the 400k line dies mid-talk (54 of 64 Conductor
  windows ended at it in the review week). Ends no work: the wake carries his words to the fresh window.
- `backstop_quiet_idle_s` 600 s. Danger: the restart cuts his reading of the last reply, or a reply he is typing. Not
  measured: no reading of his reply gaps exists yet. `answer_first.py` reads his message times; a later step can
  measure the gap.

## LIFE CYCLES

- **a quiet moment:** tick → the backstop branch → ctx over the quiet line → turn ended 600 s ago, his last message
  answered, no helper → pending → grace → kill → the fresh window runs the wake.
