Before you say a landed fix runs, read which clone the unit's ExecStart names. On Guardian rm-pool-room runs scratch_clone.py from ~/rm/runner, which moves once a day (runner-selfupgrade), while most units run from ~/rm/dispatch, which follows the verified pointer within minutes. The dedupe fix was landed for an hour and the hourly pass still cost 321 processor-seconds; a plain git pull --ff-only in ~/rm/runner brought it to 0.3 s.
item: RIMMANDRAKE_SCAN_FOR_WHOLE_COPIES_WHERE_A_DELTA_WILL_DO
home: NONE
