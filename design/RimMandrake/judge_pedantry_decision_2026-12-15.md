# Decision on the twenty pedantry candidates

Line: `RIMMANDRAKE_DECIDE_FROM_JUDGE_PEDANTRY_SCAN_2026_12_14_MD`.
Source: [the scan](judge_pedantry_scan_2026-12-14.md), section 2.
Code and records read at `origin/main` `02ece23a27e2dbb79883b80186008635d706c24a`.

**Decision: withdraw thirteen whole NOs.** Twelve DirectSun refusals rest only on an unrelated clock assertion;
the ExplosiveKnockback gas refusal rests on files absent from the judge's room. In three mixed refusals,
withdraw the clock or stale-wording ground and retain the demonstrated CHECK ground. Retain the GimmeSomeSlack
and Ignition check refusals. The Pyrelands NO was already overruled by the user; LeaningScrub was already Polish.
Thus the twenty candidates contain fourteen NEITHERs (including Pyrelands), five CHECKs, and one non-NO.

The withdrawal is a technical decision under the direct line's instruction to decide these records. A withdrawn ground
decides nothing and calls for no rework. A retained ground remains a valid explanation for the repair already made;
it creates no new retry. The sealed source answers remain evidence of what the judges said. Later PASS records,
the user's Pyrelands PASS and the walk-look standard keep their effect. No mod, bar, scene or gate changes here.

## Every candidate

DirectSun-01–DirectSun-13 follow the order of refusals in `LOOK-DirectSun-blind_round-1-ef6539` (the scan's #15–#27).
ExplosiveKnockback-32, ExplosiveKnockback-33, ExplosiveKnockback-35, GimmeSomeSlack-53 and Ignition-87 use the scan's refusal numbers. The evidence keys below name original records.
PARTIAL withdraws only the unsupported ground; it does not withdraw the grounded CHECK finding.

| Candidate | Mod | Clause or fault | Decision | Evidence |
|---|---|---|---|---|
| DirectSun-01 | DirectSun | inv_direct_sun_heat | WITHDRAW | D |
| DirectSun-02 | DirectSun | sun_felt_by_height | WITHDRAW | D |
| DirectSun-03 | DirectSun | inv_wall_lee | WITHDRAW | D |
| DirectSun-04 | DirectSun | solid_things_cast_lee | WITHDRAW | D |
| DirectSun-05 | DirectSun | inv_mountain_shade | WITHDRAW | D |
| DirectSun-06 | DirectSun | mountain_long_shadow | WITHDRAW | D |
| DirectSun-07 | DirectSun | inv_shade_takes_light | WITHDRAW | D |
| DirectSun-08 | DirectSun | shade_takes_light | WITHDRAW | D |
| DirectSun-09 | DirectSun | inv_sand_glare | WITHDRAW | D |
| DirectSun-10 | DirectSun | sand_glare | WITHDRAW | D |
| DirectSun-11 | DirectSun | one_rule_every_map | WITHDRAW | D |
| DirectSun-12 | DirectSun | switches_off_cleanly | WITHDRAW | D |
| DirectSun-13 | DirectSun | inv_decoy_tarp | PARTIAL | D, DT |
| ExplosiveKnockback-32 | ExplosiveKnockback | inv_which_blasts | PARTIAL | E32 |
| ExplosiveKnockback-33 | ExplosiveKnockback | inv_weapon_ext_fields | PARTIAL | E33 |
| ExplosiveKnockback-35 | ExplosiveKnockback | gas_goes_clump_by_clump | WITHDRAW | E35 |
| GimmeSomeSlack-53 | GimmeSomeSlack | sc_shock_floor_live | RETAIN | G |
| Ignition-87 | Ignition | fire_start_mark | RETAIN | I |
| PY | Pyrelands | sc_grass_regreens | ALREADY OVERRULED | P |
| LS | LeaningScrub | DEFS_LINT_MULTI_NAME_FIELDS_FALSE_ERRORS | ALREADY POLISH | L |

## Evidence and effect

**D — unrelated timing, thirteen grounds withdrawn.**
`design/concepts/DirectSun/version/judge_looks/verdicts.jsonl`, look `LOOK-DirectSun-blind_round-1-ef6539`,
commit `fe348b3ba242c6388cc589eacb121bc630adce35`: each refusal keys the same 15 ms raster assertion.
The named functional cases passed, while the shared executable returned 1 for a wall-clock reading. The timing failure
shows none of the thirteen experiences missing. Commit `eb0ae156b9d8cfec2b89365ed2ccec90482e7e07` already
replaced the clock gate with work counting. Current check:
`python3 src/RimMandrake/Utils/selftest_directsun_deciders_decide.py` prints
`PASS wall_clock: none of 77 cases in Program.cs gates on a Stopwatch reading` and `ALL PASS`.

**DT — the decoy's second ground stands as CHECK.** The same refusal carries `also_keyed` fault
`check_misses_bar`, and its `observed` records PF12: force the false-shade guard true, so the tarp no longer
reads as shade to seekers, while the old check still passes its own case. That breaks the stated experience,
independently of the clock. The current check above reports a green clean copy and catches six decoy plants, including
the disabled decoy and a decoy that actually cools. The scan's description of all thirteen as only timing was wrong.

**E32 — stale wording withdrawn; Bomb coverage retained.**
`design/concepts/ExplosiveKnockback/version/judge_looks/verdicts.jsonl`, look
`LOOK-ExplosiveKnockback-blind_round-1-f541f9`, clause `inv_which_blasts`: the demand for Flame force 0 and other
mods 0% contradicts the later ruled behaviour, now stated in `old-designs:design/concepts/ExplosiveKnockback/record.json`.
The same observation also plants Bomb force 0.5 and gets a green lint and kernel check. The Bomb coverage gap is
CHECK and is retained; withdrawing the stale text does not withdraw that planted-fault evidence.

**E33 — obsolete field withdrawn; weapon coverage retained.** In that look's `inv_weapon_ext_fields`,
`immuneBodySizeOverride` had already given way to `creatureMassLimitOverride`. Current `record.json` states the
impact and mass-limit experiences. The observation also changes the palm tool's impact factor from 0 to 1 and
the ram's mass limit from 216 to 100; the old checks stay green, although arrest without damage and throwing the
heavy pawn are lost. The two weapon plants are CHECK grounds. The scan missed the first plant and understated the second.

**E35 — missing room inputs, whole NO withdrawn.** That look's `gas_goes_clump_by_clump` reports
`FileNotFoundError` for `RM_VentGasKernel.cs` and explains the undeclared Cauldron reads. The judge could not
run the check; no gas behaviour was observed to fail and no broken gas behaviour was shown passing. The absent
files show a room fault. Current
`python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_gas_clumps.py` prints
`explosive knockback gas clumps: PASS (0 faults, 11/11 planted faults caught)`.
The later gas-cooldown CHECK in `LOOK-ExplosiveKnockback-blind_round-1-c52747` remains untouched.

**G — confounded evidence, CHECK retained and already repaired.**
`design/concepts/GimmeSomeSlack/version/judge_looks/verdicts.jsonl`, look
`LOOK-GimmeSomeSlack-repaired_check-1-f4b7b6`: the intended dead-floor plant's dead-floor row passed; the red
unpowered-floor row was caused by a co-planted electrified-water fault. A red from another cause does not prove
the promised dead-floor detector. The confounded red is a check refusal.
Later look `LOOK-GimmeSomeSlack-repaired_check-1-fc868d` at
`e9f19c834b14014ca50464a921b7c0c4ec6b7857` passes `sc_shock_floor_live` after the plant runs alone:
unpowered `liveCells: 4` is red, real-build `liveCells: 0` is green, and all five green rows pass.
Current `src/RimMandrake/GimmeSomeSlack/validation_aerial.py` reads floor-specific evidence. No rerun is owed here.

**I — missing after-fire proof, CHECK retained and already repaired.**
`old-designs:design/concepts/Ignition/record.json` says: "After a large fire the player finds a mark on the map where the fire
started and reads what lit it." In `design/concepts/Ignition/version/judge_looks/verdicts.jsonl`, look
`LOOK-Ignition-live_game-1-704908` finds no after-fire picture. The
decider reads placement and inspect text only. A burning-frame capture alone cannot show the after-fire mark
fails; that premature visual inference is discarded. The omitted phase and invisible-mark blind spot are a
valid CHECK ground. Current `src/RimMandrake/Ignition/scenes/sc_fire_start_mark.py` has a burned-out second state,
`fires_out` and `mark_on_top` checks. Later look `LOOK-Ignition-live_game-1-e13db2` at
`31f17ebe9fbbd69599383f1ad2d0407956aa9a66` passes this bar. No new live look is needed to decide the old refusal.

**P — the user's override already decides it.**
`old-designs:design/concepts/Pyrelands/version/in_game/visit_6/rows.jsonl` has the original FAIL at
`2026-12-14T11:07:31-08:00`, the user's PASS at `16:46:16-08:00`, and its renamed `sc_grass_regrows` PASS at
`17:12:15-08:00`. The latter two carry `owner_said`; the first PASS is an override of the original evidence,
not a new run. Keep the user's PASS and the renamed bar. No new override or grass rerun is owed.

**L — no blocking NO to withdraw.**
`old-designs:design/concepts/LeaningScrub/version/blind_challenge/cycle_1/lane2/faults.json` already labels
the fault whose id ends in `DEFS_LINT_MULTI_NAME_FIELDS_FALSE_ERRORS` as `Polish`, `bar: null`, `bars: []`,
fixed at `c5c5e430711c2daf550d2bebeb507ecab7405140`. The two BAR faults in that commit remain grounded.
Current `python3 src/RimMandrake/Utils/selftest_lint_mod_defs_declarators.py` prints
`lint_mod_defs declarators/marker: OK`; the correct standalone source warns and an unlisted unmarked source errors.

## What remains

The decision is complete offline. No live game, bridge or user decision is needed for this historical review.
The other CHECK findings and all walk-look findings remain outside these withdrawals. The checks above show
current repairs where cited; the recorded later live PASSes are historical evidence, not a new live observation.
