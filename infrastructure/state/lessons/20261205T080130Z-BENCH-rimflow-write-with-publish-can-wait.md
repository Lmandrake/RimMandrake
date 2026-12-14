A rimflow write with --publish can wait several minutes for the shared publish push lock; wrapping it in 'timeout 300' killed a shape write mid-wait (exit 143, nothing landed). Run rimflow --publish writes with no short timeout, or one at least 10 times the longest lock wait seen.

Again 2026-12-14: a note write with --publish under timeout 300 was killed (exit 143) after its ledger line was written, so the line landed only with the next write.
item: HARNESS_REPAIR_CAUSE_C4768CF3
home: skills/using-rimflow
