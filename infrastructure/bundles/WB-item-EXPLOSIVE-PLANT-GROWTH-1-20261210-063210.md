# Work bundle WB-item-EXPLOSIVE-PLANT-GROWTH-1-20261210-063210 (item:EXPLOSIVE_PLANT_GROWTH_1)

## Members
- `EXPLOSIVE_PLANT_GROWTH_1`: class REAL (one live criterion owed). Claimed 2026-12-10 (PUBLISHED 1c4ce02e32).

## Intake
- Owed before: A3 L1 (Cauldron stalled, never cycles), A4 GREEN-MIN (perf gate), A5 GREEN-MIN (soak routes + suppression).
- A4 and A5: the GREEN-MIN level is retired for mod work by the Conductor's standing ruling
  RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE (3ecb17371e3e, standing_rulings.md section North-star validation
  state). They no longer block.
- A3: code exists on main (RM_ExplosiveGrowthProof.ProofStalled, validation.py chain probe_stalled, roster
  src/RimMandrake/Cauldron/Defs/ExplosiveGrowth/RM_Cauldron_ExplosiveGrowthStalled.xml). Never run live since aa1705a43.
- Split recorded (PUBLISHED 92c79845ca): A3 check reads src/RimMandrake/ExplosiveGrowth/evidence/A3_cauldron_probe_stalled.json
  (seen failing: file absent); A4/A5 part holds by the ruling.

## Next
- Live: take a free Arch game, load the ExplosiveGrowth test list, make a fresh RM_Cauldron map
  (live_site.py --biome RM_Cauldron), run `modcheck/cli.py run ExplosiveGrowth --chains probe_stalled`, copy the sheet JSON
  to the evidence path, verify --criterion A3, close.
