# WB-item-RIMMANDRAKE-REMEASURE-CONDUCTOR-CONTEXT-AFTER-REBUILD-WEEK-20261212-080530 (item:RIMMANDRAKE_REMEASURE_CONDUCTOR_CONTEXT_AFTER_REBUILD_WEEK)

## Done
- Window C measured (2026-12-05 08:00Z to 2026-12-12 08:00Z): mean context 233.0k a turn (baseline 220.6k, A 301.2k).
  Page `design/specs/2026-12-04-conductor-review/remeasure_week.md` (landed 07e27dc3df). Rows: SteveDesktop
  `D:\ClaudeWork\rimmandrake\scratch\ccg\`, Archmagi `D:\ClaudeWork\rimmandrake\scratch\ccg_C\`.
- Recovery read: 50 restarts; the hand note is not used; in 34 of 50 the wake's LAST REPLY covered his answer. Fixed in
  `seat_restart._wake_last_reply` + `reply_to_his_last` (07e27dc3df, 18542d4e86), promise
  `his-reply-shows-when-a-machine-reply-covers-it`, test in `selftest_wake_reads_once.py` (red 3 on parent, green
  after). Fresh read sealed, no finding on the fix; the reader repaired an older test gap (da959c847d).
- Polish: stale polish line on seat_restart's typed model id deleted (113e2fc58c).
- Step 4 classes: log watcher moved 2026-12-06 (33e9fe142d), no ticket.

- Step 4, Codex/Gemini class: 19 of 23 tickets done by programs; the gap was a direct ticket's job end that wrote no
  line. Fixed at 8df21dfb93 (`whole_jobs.ticket_kind`, test `t_a_direct_ticket_job_end_reaches_the_conductor` red on
  parent, green after); fresh read sealed, the reader closed a test gap itself (02e257bb46).
- Step 4, run-end delivery: the filing gate refused a ticket twice; the choice is a part routed to the Conductor on the
  item (shape 760aa12786). The refusals are resolved (none left).

## Next
- Nothing for a builder until the Conductor answers the routed part; the item waits with a dated wait.
