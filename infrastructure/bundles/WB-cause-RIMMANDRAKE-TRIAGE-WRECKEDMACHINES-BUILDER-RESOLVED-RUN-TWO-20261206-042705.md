# WB-cause-RIMMANDRAKE-TRIAGE-WRECKEDMACHINES-BUILDER-RESOLVED-RUN-TWO-20261206-042705

State: offline work done (2026-12-05 PST); census, fresh read and landing in progress. Evidence logs:
`D:\ClaudeWork\rimmandrake\bundles\wm_rule_rows\`.

Two members, one mod (Wrecked Machines 0.1.0), each class REAL (`mod_built.py check WreckedMachines` FAULT on its rows,
rc 1, at 3fa93125ff).

## Group 1: the four rule rows (built offline)

RIMMANDRAKE_BUILD_WRECKEDMACHINES_RULE_ROWS_LIFT_AND_OLD_SAVE, commit d7cbf8d921 (+ red-seen c418c12b85).

- plan_refurbished_take_apart (rule R_destroyable): `building/leavingsBlacklist` names RM_WM_AncientComponent on the 20
  defs that cost one; the game's GenLeaving.DoLeavingsFor skips such an entry in every destroy mode (RimSage 1.6).
  onboard.py stamps it. New offline test T_NO_COMPONENT_REFUND: red on the base (20 defs + the stamp), PASS after,
  red-seen recorded. Live: sc_no_handouts already takes machines apart and counts components.
- plan_autofarmer_kludged_speed: Patch_AutofarmerLevelSpeed on VFE Factory's Building_Autofarmer.Tick (decompiled to
  `D:\ClaudeWork\rimmandrake\decomp\vfefactory`) keeps the level's ratio of each travel step; kernel ScaledStep; fuzz
  family `farmer` (red on a stub, PASS after). New scene sc_autofarmer_level_speed.
- plan_lift_as_data (rule R_lift): WreckedMachineGrade lift fields (liftHumanlikes, liftOthers, liftRaces, liftXenotypes)
  with a ConfigErrors refusal of data that lets nobody lift; RM_Lift.cs holds Uninstall, Reinstall/Install and haul to
  the data; RM_Lift.SetLift is the code route for a layer above; kernel LiftAllows/LiftReachable; fuzz family `lift`
  (red on a stub, PASS after). New scene sc_lift_follows_data.
- plan_old_save: scene_old_save loads a save that the chain make_old_save writes on the new tier
  wreckedmachines_without_self (modset_builder.py).
- selftest_wm_scenes.py now also checks the test table's scene rows: PASS on 30 scenes, 9 plants.

## Group 2: the component picture (installed)

RIMMANDRAKE_INSTALL_WRECKEDMACHINES_COMPONENT_PICTURE_JOB_DONE, commit e45e5c0220. The artpipe picture (sha 20631d54,
fetched from Archmagi's art store) judged KEEP by a fresh rm-judge (`evidence/art/AncientComponent.json`), installed by
`art install`, def texPath WreckedMachines/Items/AncientComponent (Graphic_Single, tint gone).

## Live

No live pass in this bundle: the mod's live pass waits for the whole version's build and its blind round
(`report_cards.py live-gate WreckedMachines`). The three new scenes are in the live plan's scenarios.
