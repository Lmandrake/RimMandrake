# Polish beside design/specs/2026-11-28-joint-walk/boundary.md

- `design/specs/2026-11-28-joint-walk/boundary.md` §DOES NOT SURVIVE two-rebuilds-on-one-map: name that `walk_stage.joint_config` keeps no rebuild steps at all unless every walked mod's `walk_stage.json` has them (then a missing joint save stops at step `save`, "no rebuild steps"). Today only GimmeSomeSlack has a walk_stage.json, so no joint walk meets it yet.
- `src/RimMandrake/rimflow/selftest_joint_walk.py` (`t_each_mod_keeps_its_build_check`): remove unused local `calls` and `fake_advance` left over from before the test called `record_owner_pass`.
