A scene run started from WSL has its telemetry record written by the relay process, not by the caller: scene_telemetry in the caller returns no record and says 'the run was not kept' although the run is on disk. Read the newest record of scene_telemetry.records_for(<port>) that is later than the start of the run.
item: RIMMANDRAKE_FINISH_FOUR_OLD_DIRECT_LINES_IN_ONE_LIVE_SITTING
home: skills/live-debugging-proof-harness
