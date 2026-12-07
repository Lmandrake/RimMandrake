# UtilityCreatures 0.1.0, blind challenge cycle 1

## Start time
2026-12-07T00:04:36Z (UTC), before any mod file was opened.

## Lane 1
Recorded blind, before any builder test, journal, evidence or test table was opened. Command:
`python3 design/concepts/UtilityCreatures/version/blind_challenge/cycle_1/lane1/run_lane1.py` (C# against the four
Verse-free kernel files, plus def checks in Python).

- 51 rows: 21 PASS, 1 FAIL, 4 INFO, 25 UNSETTLED (`not_kernel`, each naming one live bar) [measured].
- The three offline bars are PASS in lane 1: `inv_droid_orders` (defs_no_droid_takes_orders, button_follows_trainable),
  `inv_shovel_for_animals` (defs_digger_bare_handed), `inv_standing_area_or_queue` (command_record_fixed,
  command_record_random: 120 000 random steps with save round trips).
- FAIL `redrag_pit_after_give_up` (bars given_up, whole_utility): after a give-up mid-pit, the same footprint dragged
  again is refused whole ("cell is already at colonist dig depth"). Shrunk form: a 2-cell footprint with one cell at the
  colonist depth. The clearing does skip felled trees (`redrag_stand_after_give_up` PASS).
- INFO: at the bottom of the work-speed slider (0.25) the beast works slower than a skill-20 colonist; placeholder bear
  art and no roster patch (two_beasts waits for his species sittings, as the sheet says).

## Lane 2 reruns
(pending)

## Planted
(pending)

## Faults
(pending)

## Fixes
(pending)

## Steward's decisions enacted
(pending)

## Tests edited
(pending)

## Unsettled
(pending)

## Exit
(pending)

## Owed
(pending)
