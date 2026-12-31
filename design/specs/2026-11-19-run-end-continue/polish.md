# Polish beside `boundary.md` (not part of passing)

- `lane_tickets_of` reads backticked bullets only; the 2026-11-19 census lane briefs list their tickets in a table, so
  a lane run of that form is continued on its own item only. Reading table rows too would hand off the way bullets do.
- The step's recheck reads the ledger of the clone it runs from, which may be behind origin/main; a fetch-free read of
  origin/main's shards would see a close published minutes before.
- selftest_run_seconds.py: no boundary page names the model_seconds/tool_seconds promises, and `seconds_why` is never
  asserted.
- `detached_helper.owed_close` reads only `LEFT OPEN:`, so a run whose note is `LEFT FOR THE CONDUCTOR:` is still
  flagged OWED on its item, the Conductor log and the status page; risk: the Conductor is told that a run said nothing
  when it said what is left. It can read `left_open_continue.HANDOFF_RX`.
- `detached_helper`'s launch footer says that a `LEFT OPEN:` note relaunches the brief and does not name the hand-off
  forms; risk: a run words its hand-off another way and is relaunched.
- A lane run whose own item is handed over while a lane ticket is open is continued on the handed-over item
  (an-open-lane-item-is-its-own-target); risk: that continuation redoes work that was left for the Conductor.
- `boundary.md` still names `maturation_dispatch.reap_dead` / `slow_chores` and work-bundle runs (two DOES NOT SURVIVE
  entries); both modules left main with the retired pipelines.
