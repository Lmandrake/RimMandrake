# Polish: the publish door (page boundary.md)

- `src/RimMandrake/Utils/publish.py` door_checks: risk: a publish killed while it waits for a wide slot records
  `slot_wait_s` 0, because `DT.add("slot_wait_s", ...)` runs only after `gate.take` returns. The record then reads a
  measured zero where the wait is unmeasured (promise door_keeps_a_timing_record). On 2026-12-03, 12 of 178 wide
  publishes (result ERROR, no check ran) read 0, so the door's summed waits are low. Repair: add the wait in a
  `finally`, or write `slot_wait_s: null` with the cause. Also record the slot's take and drop times, so a replay
  measures each hold and need not rebuild it from the checks (`design/specs/2026-12-03-publish-gate-cost/replay/`).
