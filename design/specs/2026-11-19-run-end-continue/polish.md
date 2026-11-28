# Polish beside `boundary.md` (not part of passing)

- `lane_tickets_of` reads backticked bullets only; the 2026-11-19 census lane briefs list their tickets in a table, so
  a lane run of that form is continued on its own item only. Reading table rows too would hand off the way bullets do.
- The step's recheck reads the ledger of the clone it runs from, which may be behind origin/main; a fetch-free read of
  origin/main's shards would see a close published minutes before.
- selftest_left_open_continue.py (fresh read 2026-11-28): the page says a `LEFT OPEN:` note is "a line that starts"
  it; detached_helper.py and the test also take a sentence start mid-line. Say "a line or a sentence that starts".
- selftest_left_open_continue.py ~452: `"Did step one" not in head` sits under the label "without its spend
  sentences"; it guards the quote start, not the spend strip. Move it under its own label.
- selftest_left_open_continue.py ~163/418/447: header-content checks sit under `if LAUNCHES:`; if nothing launches
  they are skipped and the test stays green. Assert the launch first.
- selftest_run_seconds.py: no boundary page names the model_seconds/tool_seconds promises, and `seconds_why` is never
  asserted.
