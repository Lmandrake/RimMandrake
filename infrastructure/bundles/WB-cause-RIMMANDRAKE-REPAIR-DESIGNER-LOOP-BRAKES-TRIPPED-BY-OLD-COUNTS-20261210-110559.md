# Work bundle WB-cause-RIMMANDRAKE-REPAIR-DESIGNER-LOOP-BRAKES-TRIPPED-BY-OLD-COUNTS-20261210-110559

State after the only group (2026-12-10).

| ticket | class | outcome | commits |
|---|---|---|---|
| RIMMANDRAKE_FIX_GELATINOUS_SLIME_TEN_COVERAGE_GAPS_ALL_SOUND | REAL | closed | 2c1cb1825451 (scenes.json + coverage_fixes.json), 489d4351502d (stage-3 claims check), e026d46034 (fresh reader's test repair) |

- Cause: the 10 gaps of rm-coverage-judge-1796898987 are the slots of the 09:26 look, renumbered. That judge answered 12
  of 13 slots repaired, but `_slots` closes a slot only with a passing row on each of its ids. With no
  coverage_fixes.json, no row was owed. 8 slots had ids that are no longer tree leaves (scoped to 0.2.0 or later, or
  replaced), so those slots could never close.
- Two slots (dissolution, ordinary_absorption) failed on a real fault: the caravan arm was staged in ordinary country,
  where advanced film holds. That arm is now on the stop's own Gelatinous Slime world tile, and ordinary country is its
  control. The legacy ground outcome is now stated: RM_Slime and RM_RichSlime have no RM_SlimeTerrain tag, so they
  apply no film.
- The root guard: `designer_stage.fix_claim_errors` refuses a stage-3 close after a refusing verdict until the claims
  file names that verdict's judge. On 2026-12-10, 0 of 18 concepts were refused by it.
- Live: none owed. The deciding reading is the released coverage look, which runs after the close.
