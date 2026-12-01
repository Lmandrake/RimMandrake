A detached launch writes its run record only after its clone is made (28 s on 2026-11-30), and the lane's tick reads the records about a minute before it launches. A guard against a second run must read the records again at the launch itself, under the item's clone lock, not trust the tick's read: the tick's read missed the Conductor's run and the lane started a duplicate on SteveDesktop.
item: RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST
home: design/specs/2026-11-24-run-on-steve/boundary.md
