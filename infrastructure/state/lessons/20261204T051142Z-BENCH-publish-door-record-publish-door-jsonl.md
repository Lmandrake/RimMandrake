The publish door record (publish_door.jsonl) writes slot_wait_s 0 for a publish killed while it waited for a wide slot: the wait is added only after the take returns. Read a wide publish with result ERROR and no checks as wait UNMEASURED, not zero. total_s minus slot_wait_s is not the slot hold either: the push comes after the slot is dropped; rebuild the hold from the checks (six workers, wait_s + s).
item: RIMMANDRAKE_REPLAY_PUBLISH_RECORDS_SLOTS_AND_ROUTING
home: infrastructure/state/facts/instrument_traps.md
