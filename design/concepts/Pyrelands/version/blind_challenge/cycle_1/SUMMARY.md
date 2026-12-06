# Pyrelands 0.3.0 — blind challenge cycle 1

## Start time
2026-12-06T21:39:49Z (UTC), before any input was opened.

## Lane 1
Recorded blind at 2026-12-06 ~22:20Z (UTC), from the bars (tree.json, sheet.md, plan.md, VERSION.json, bars.md, the in-scope
inventory words of record.json), the settings as shipped and the Defs/Patches/Textures/Languages, before any builder test or
code beyond the named kernels. 53 rows [measured]: 36 PASS, 1 FAIL, 14 UNSETTLED (13 not_kernel rows owed to Stage 6, 1 sweep
row D_ROSTER_ULLAI_OFF), 2 INFO. Run: `python3 lane1/run_lane1.py` (exit 1 while the FAIL stands).
- FAIL `D_SWITCH_LIST` (mechanics_switch_plain_no_biome): the bar names "the three weathers" among the kept mechanics with a
  plain on/off; no setting takes ash fall, cinderfall or black rain off the weather rolls (smokeWeatherEnabled is the smoke;
  blackRainDousingEnabled changes dousing only; ambientAsh is ash drift). Lane 2 reads whether the bar means another switch.
- INFO `K_ASH_UNCLAMPED_PAIR`: the watered >= dry clamp lives only in the settings screen; the load path and reader are lane 2.
- INFO `K_SMOKE_HARM_IS_IGNITIONS`: RM_FireEcoKernel still carries a Pyrelands smoke dose; lane 2 reads its callers.
- NOTE in `K_SCAR_EDGE_WIND`: the Ignition declaration reads 0 deg = +x; this kernel reads 0 deg = +z; lane 2 reads callers.

## Lane 2 reruns
(pending)

## Planted
(pending)

## Faults
(pending)

## Fixes
(pending)

## Steward's decisions enacted
(pending; sealed until lane 1 is committed)

## Tests edited
(pending)

## Unsettled
(pending)

## Exit
offline_bars: {inv_settings_gate: red, inv_art_and_text: red, mechanics_switch_plain_no_biome: red}
problems_open: 0
exit_met: false

## Owed
(pending)
