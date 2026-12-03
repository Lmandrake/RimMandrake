# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261203-113843

Cause: RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. One member.

## LIVE_RESTORE_RM_POOL_ROOM: closed at 82f94ab304

- The alarm was a true reading: SteveDesktop's pool read SHORT (6 runs, 16.7 GB free) on 2026-12-03.
- Cause fixed: `codex_lane.work` never returned the `cx-` clone of a whole Codex job, so each ended whole job held its
  clone for the reaper's 24 h. A whole run now returns its clone through `job_clone_return.return_clone`.
  Test: `t_a_whole_runs_clone_returns_with_its_work_saved` in `src/RimMandrake/rimflow/selftest_codex_lane.py`.
- Five leftover clones were returned by the same function, each bundled under
  `/home/mandrake/rm/runs/store/orphans/bundles/` on SteveDesktop. The pool then read ROOM, 10 runs.
- Live promise: `unit=rm-pool-room.timer reading=/home/mandrake/.local/state/rm-ssd/pool_room_ok.json max_age=3h host=stevedesktop`.

Nothing is left in this bundle.
