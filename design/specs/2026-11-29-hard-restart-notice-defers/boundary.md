# BOUNDARY: a helper's notice defers a hard-limit restart, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/seat_restart.py` (`cursor_verdict`, `_is_helper_notice`).
Test: `src/RimMandrake/rimflow/selftest_seat_restart.py`.
Item: `RIMMANDRAKE_DEFER_HARD_RESTART_ON_HELPER_NOTICE_NOT_CANCEL`. Evidence: section 2.7 of
`design/specs/2026-11-29-dispatcher-grill/one_page.md` (2026-11-22 to 2026-11-29: of 184 hard-limit restarts of the
Conductor, 78 were cancelled by a helper's notice and 21 by the attachment record of a notice delivered mid-turn).

## ACCEPTS

- A pending restart record with `hard: True` (source `backstop_hard`, made by `_hard_pending`) or `deferred: True` (a
  drain), and a full read of the window's transcript from the record's byte cursor (`cursor_scan`).
- A helper's notice in any of the three shapes the transcript holds one: a user record of origin `task-notification`,
  a `queued_command` attachment of mode `task-notification`, or a queue-operation enqueue whose content starts
  `<task-notification>` (`_is_helper_notice`).

## PROMISES

- **hard-limit-defers-on-a-helper-notice.** A helper's notice after the cursor does not cancel a hard-limit restart.
  The notice runs one more turn, and the kill comes at that turn's end, when the window is idle and quiet and nothing
  else holds (`_pending`). His typed input after the cursor still cancels it. A peer's message still cancels it, as
  before. A record of origin `task-notification` from a program that is not a helper (the Conductor seat has no
  doorbell ring) is read as a notice too: it also runs one turn only.

## DOES NOT SURVIVE

- A seat's own restart request that joins the hard-limit restart (`_join_request`) drops the `hard` flag. On a
  Conductor that makes it a goodbye, which reads no input at all, so this page does not apply to it.
- The soft line (`backstop`, below the hard limit) keeps the old rule: a helper's notice still cancels it.
