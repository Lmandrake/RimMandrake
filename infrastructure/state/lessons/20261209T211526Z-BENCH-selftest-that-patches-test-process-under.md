A selftest that patches test_process.under_test to False on SteveDesktop also turns on control_snapshot.use_snapshot, so control_settings.setting reads Archmagi's pushed snapshot instead of the values the test set in its own store; the test then fails on SteveDesktop only. Pin control_snapshot.use_snapshot to False beside that patch (selftest_work_router Gemini overflow case, fixed 4df40fd72b).
item: RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD
home: skills/rimworld-modding/references/project-engine-facts.md or infrastructure/state/facts/tool_traps.md
