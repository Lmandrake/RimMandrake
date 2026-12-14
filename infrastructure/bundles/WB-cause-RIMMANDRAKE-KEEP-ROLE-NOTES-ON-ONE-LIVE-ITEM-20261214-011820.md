# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-011820

One cause for all three members: commit 74df0a76d2 (RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK) added
steward kinds walk_config and walk_look_faults, the launch_unit family walk_look, and a pre_human walk-look wait;
three tests that read the tick did not know them.

| member | class | fix | test |
|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_0D3C22E7 | REAL | selftest_tick_names.py KINDS gains walk_config, walk_look_faults | selftest_tick_names.py: red (missed walk_config, walk_look_faults), then 9/9 PASS |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_26641D01 | REAL | launch_providers.py registers maturation.walk_look (judge routed by judge_beside.look_route) and the family walk_look; page row added | selftest_any_provider_launch_kinds.py: red (unregistered family walk_look), then 27 kinds PASS |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_CAD2A7F4 | REAL | selftest_one_live_run_per_mod.py fixture stands the walk look READY (as selftest_walk_result.py does) | red (pre_human launch_wait on the walk look), then ALL PASS |

Polish (design/specs/2026-11-23-one-live-run-per-mod/polish.md, Codex line cooperative_stop_unreadable_record): the
fixture was written and read red: a pending cooperative stop whose record one tick cannot read let the pre_human act move
the mod under a working unit. Fix in maturation_dispatch.own_live: a voided run with no record frees the mod only when
its unit is measured gone. Both readings seen (unreadable case red on base; pruned-void case red when the fix over-reaches).

State: all three fixed, offline green (run_selftests --only, 8/8). Next: publish, fresh reader, close.
