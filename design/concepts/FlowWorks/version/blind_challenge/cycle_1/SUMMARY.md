# FlowWorks 0.2.0 blind challenge, cycle 1

Judge run judge-1796584913 (ledger writer JUDGE.judge-1796584913), item RIMMANDRAKE_JUDGE_FLOWWORKS_BLIND_CYCLE_ONE_TESTS_FIRST.
Judged on origin/main b67faa605e (synced 2026-12-06T19:24Z).

## Start time
2026-12-06T19:24:12Z (UTC), written before any input was opened.

## Lane 1
Recorded 2026-12-06 19:33Z, blind (inputs: record.json inventory rows, tree.json, VERSION.json, bars.md, settings source,
Defs, About.xml, the shipped DLL, and the 0.2.0 kernels; I also read two game-side lines while chasing a word hit:
RM_MachinerySettings.cs:270-276 and RM_LiquidWorksRuins.cs:255-275, neither on the closed list).
`python3 lane1/run_lane1.py`: 44 rows [measured]: 27 PASS, 1 INFO, 2 FAIL, 14 UNSETTLED.
- Offline bar `mod_named_earth_and_water`: 4 rows PASS (About.xml name, the main settings title, the title in the
  shipped DLL, the DLL's srchash against the sources); 1 INFO: the same DLL adds a second settings entry
  "FlowWorks: Water effects" (RiverSteamMod), a design matter, not this bar.
- FAIL `L1_RAIN_TANK_NO_BANK` (rain_fills_open_moat_and_tank): a full tank banks the rain it cannot hold and pours it in
  when next emptied (1 tick of rain adds 100 dL). Ledger finding RIMMANDRAKE_FIX_FLOWWORKS_RAIN_TANK_BANKS_SPILLED_RAIN.
- FAIL `L1_WORKS_REFURBISHED_NAME` (works_on_approved_footprints): the settings tooltip says "kludged or repaired works".
  Ledger finding RIMMANDRAKE_RENAME_FLOWWORKS_SETTINGS_TIP_REPAIRED_REFURBISHED.
- UNSETTLED to read in lane 2: `L1_PICKER_UNSET_FOUNTAIN` (can an unset fountain draw fuel), `L1_FOUNTAIN_FROZEN_COMPOSITE`
  (does a frozen fed fountain look Dry), `L1_WORKS_REFURBISHED_CODE_STRINGS`; 11 `not_kernel` rows for Stage-6 bars.

## Lane 2 reruns
(not started)

## Planted
(not started)

## Faults
(not started)

## Fixes
(not started)

## Steward's decisions enacted
(not opened: sealed until lane 1 is committed)

## Tests edited
(none yet)

## Unsettled
(not started)

## Exit
offline_bars: {mod_named_earth_and_water: red}
problems_open: 0
exit_met: false

## Owed
(in progress)
