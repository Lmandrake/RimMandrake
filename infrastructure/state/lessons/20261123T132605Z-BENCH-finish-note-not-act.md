detached_helper.finish writes notes on the item after a run ends ('DETACHED run ... ended', why 'detached run ended'). A check for 'an act on the item after the run ended' that counts those notes finds an act after every run, and hides every run nobody read. Use list_pipeline.last_act.

Also: that end note ("DETACHED run <unit> ended ...") carries the run's own role_unit, like the run's own notes. A program that reads 'the last note of the run' by role_unit must skip it, or it reads the program's words as the run's.
item: RIMMANDRAKE_BUILD_ONE_OWNER_VIEW_NO_HOME_COUNT_BESIDE
home: design/specs/2026-11-23-list-stage-view/boundary.md
