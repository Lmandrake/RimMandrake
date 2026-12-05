A rimflow write with --publish can wait several minutes for the shared publish push lock; wrapping it in 'timeout 300' killed a shape write mid-wait (exit 143, nothing landed). Run rimflow --publish writes with no short timeout, or one at least 10 times the longest lock wait seen.
item: HARNESS_REPAIR_CAUSE_C4768CF3
home: skills/using-rimflow
