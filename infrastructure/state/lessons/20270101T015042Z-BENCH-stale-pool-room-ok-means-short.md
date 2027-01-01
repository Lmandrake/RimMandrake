A broken live promise on pool_room_ok.json reading stale does not mean a stopped timer: rm_pool_room.py writes that file only on a ROOM verdict. Read pool_room.json on the same host for the verdict and its numbers (free, floor, largest clone, check trees owed).
item: OPS_PROMISE_BROKEN_REPAIR_DSBQ
home: infrastructure/state/facts/instrument_traps.md
