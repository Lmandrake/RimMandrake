# WB-mod-GimmeSomeSlack-20261201-123155: GimmeSomeSlack 0.3.0 road back, Stage 3

The holder run is run-1796128315, unit rm-detached-bench-rimmandrake-build-slack-shock-switch-two-1796128381. Each member
has an outcome.

## Done

- `RIMMANDRAKE_BUILD_SLACK_SHOCK_SWITCH_TWO_BARS_LEFT`: built and closed.
  - The plain "Live wires can shock" switch is `AerialSettings.shockOn`, on by default.
  - `ShockRule.Now(on, reach)`, `Loaded(on, reach)` and `Choices` are pure functions. Every game half reads the setting
    through `Now`: FloorEndShock, RM_FallenWireShock, RM_LiveWirePathCost and RM_MapComponent_CordGraph.
  - A 0.2.0 file that saved None loads as the switch off with reach All. The window offers Only downed lines and All under
    the switch, and greys them out when the switch is off.
  - `T_SHOCK_SWITCH_OFFLINE` is `Source/SelfTest/ShockSwitchChecks.cs`, run by T_CORE. Red was seen with Now ignoring the
    switch (6002/6003). `T_SHOCK_RULE_OFFLINE` and `T_SETTINGS_SWEEP_OFFLINE` were edited, and red was seen for each.
  - The live scene sc_shock_reach (`validation.py --scene ST6_shock_switch`) ran on ArchBig at ef638f6e73. Its five rows
    read PASS. The planted controls `GSS_PLANT_SHOCK=ignored` and `dropreach` each read FAIL.
  - Commits: ef638f6e73 (code), 663a4fdbd1 (table: 0 of 66 not runnable), d2050822aa (live row and evidence).
- `RIMMANDRAKE_RESUME_CAPPED_FIXER_WITH_PROGRESS_SLACK_CAPPED_TWICE_TONIGHT`: closed as done already, at 1a612cc1ea. That
  commit raised every cap tenfold. In the last 8 days, 971 runs had 0 cap stops.
- `RIMMANDRAKE_TRACE_REMINE_NEAR_TWIN_WRITTEN_WITHOUT_ITS_REASON`: dropped as not worth the touch. It was seen once, and
  lint caught it. All three mod ledgers lint 0 findings today.

## For the next context

- Nothing is left in this bundle. The fresh reader of the shock-switch code is the bundle end's step
  (`work_bundle.reader_step`).
- The look of the Mod Settings window was not captured. There is no capture route without focusing the game or a new
  bridge tool, so his walk reads it.

Context after the last group: 466k of 1M.
