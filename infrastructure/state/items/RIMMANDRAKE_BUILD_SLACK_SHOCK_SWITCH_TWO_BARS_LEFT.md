# RIMMANDRAKE_BUILD_SLACK_SHOCK_SWITCH_TWO_BARS_LEFT

GimmeSomeSlack 0.3.0, Stage 3 (offline build): the last two bars that are not runnable, `shock_switch_plain` and
`shock_reach_setting`. Filed by the steward triage RIMMANDRAKE_TRIAGE_GIMMESOMESLACK_BUILDER_RESOLVED_RUN_TWO. The
batch before this one (RIMMANDRAKE_AUTOBUILD_GIMMESOMESLACK_SEVEN_BARS_LEFT) took the bars that were not runnable from 7
to 2, and its brief left these two for the next batch.

## spec

- The mod today has one setting, `AerialSettings.shockReach` (None, Only downed lines, All). `fallenWireShock` is derived
  from it (`src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialSettings.cs:64-71`).
- Version 0.3.0 moves None to a plain on/off shock switch, default on, with no biome in it. The reach keeps two values:
  Only downed lines and All.
- A settings file saved with `shockReach` None loads as switch off, reach All. A saved Only downed lines or All loads as
  switch on, with that reach.
- With the switch off, `ShockRule` gives no shock for every crossing: floor end, fallen wire and deck cord. When the switch
  goes on again, the saved reach holds.
- The test-table entry `T_SHOCK_SWITCH_OFFLINE` (`design/concepts/GimmeSomeSlack/version/test_table.json`) gives the
  contract. It is the `shock switch` section of `src/RimMandrake/GimmeSomeSlack/selftest_gss_settings_sweep.py`. Record
  it red first on the parent with `maturation.py red-seen`. Update `sc_shock_reach` for the reach with two values. Then
  remake the test table.

## verify

`python3 src/RimMandrake/rimflow/maturation.py next GimmeSomeSlack` no longer lists `shock_switch_plain` or
`shock_reach_setting` under "not runnable". This item's `--effect` command tests the same thing: today it exits 1, and
after the fix it exits 0.
