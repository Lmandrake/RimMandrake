The publish door record (publish_door.jsonl) writes slot_wait_s 0 for a publish killed while it waited for a wide slot: the wait is added only after the take returns. Read a wide publish with result ERROR and no checks as wait UNMEASURED, not zero. total_s minus slot_wait_s is not the slot hold either: the push comes after the slot is dropped; rebuild the hold from the checks (six workers, wait_s + s).

Corrected 2026-12-07 (crystallize 2026W50): since f729b9054e1 (2026-12-06 7:42 PM PST, publish.py door_checks) the wait is added in a finally around gate.take, so a publish stopped by an exception while it waits records the wait it had. Read slot_wait_s 0 as UNMEASURED only on records written before that commit. The second point (total_s minus slot_wait_s is not the slot hold) still stands.
item: RIMMANDRAKE_REPLAY_PUBLISH_RECORDS_SLOTS_AND_ROUTING
home: infrastructure/state/facts/instrument_traps.md
