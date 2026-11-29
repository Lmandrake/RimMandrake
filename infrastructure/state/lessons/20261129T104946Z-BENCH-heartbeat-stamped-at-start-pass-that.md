A heartbeat stamped at the START of a pass that takes minutes reads stale as soon as it is written. steward.json epoch was the steward pass start; the pass plans 29 mods for about 4 minutes, so the watcher read a fresh file 241 s old and raised STALE_HEARTBEAT in each 60 s gap between ticks, about 26 times a day, each one restarting testq-tick.timer. A heartbeat is the write time.
item: RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE
home: src/RimMandrake/Utils/testq/steward.py
