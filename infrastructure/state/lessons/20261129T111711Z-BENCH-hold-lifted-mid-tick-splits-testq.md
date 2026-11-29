A hold lifted mid-tick splits the testq tick's two mod lists: the fill loop reads its list at bash start, and the steward reads its list minutes later. A mod unheld between the two reads is planned by the steward but never walked by the filler, and its fill_seen record is stale. Judge a filler record by whether it postdates the last steward pass, not by its verdict alone.
item: STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_HBVIWH_R2
home: src/RimMandrake/Utils/testq/steward.py
