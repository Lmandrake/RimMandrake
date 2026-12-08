# DirectSun 0.1.0 pipeline readiness

Read 2026-12-08 between 2:10 PM and 3:05 PM PST against origin/main `55e2b338c85` to `a79da69385`, by the BENCH helper of
item `RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN` (Opus session on the Work Desktop; reruns on
Archmagi; no model tokens, no build, no deploy, no game). It replaces the reading of 2026-12-05 7:54 PM PST (git holds
it). DirectSun has since moved from the Designer to the Offline build (Stage 3). It is OFF by pipe, act `ct_000681`
(his order of 12:05 AM PST 2026-12-06: "the DirectSun build moves to Gemini, so the tick starts no Claude builder on
it").

## Verdict

**READY** (2026-12-08 3:05 PM PST). No row reads BLOCKS and every component was looked at. Nothing went stale:
`maturation.py certificate DirectSun --run` reran 0 tests (12 kept green on this build), and the certificate reads
**OK** (23 bars). No real defect was found. Three judge briefs on the later path (`live_game`, `repaired_check`,
`walk_brief`) still read CALIBRATED with "a calibration is due"; that is RARE (row below), not a block.

The Offline build card is not complete for one reason. `mod_built` reads NOT BUILT: `version/build_state.md` is
absent. Its path to pass: "a run that did not write the code reads plan.md and contracts.md against the mod's Source
and Defs and writes `build_state.md`". That is an independent census of a build that is already done (`fd4d5a2ef2`,
"DirectSun 0.1.0 offline build complete", 2026-12-06). It is not a pipeline fault, and it is the mod's next act. The
smallest act left is his or the Conductor's: `./pipe on DirectSun --why "<reason>"`. `mod_pipeline.build_provider`
reads null since 6:45 AM PST 2026-12-08, so the work router picks the provider.

## Why this reading differs from the READY of 2026-12-05

The mod did change. Direct Sun has no folder of its own: it is built in place in Creature Behaviors
(`design/concepts/DirectSun/code_home.json`). After the READY of 2026-12-05 7:54 PM PST, the version was locked and
built: `cf7e682ab5` (settings hub), `de072ec724` (parasol foil guard) and `fd4d5a2ef2` ("offline build complete",
2026-12-06 1:17 AM PST) changed `src/RimMandrake/CreatureBehaviors`, and the mod entered the Offline build on
2026-12-05 9:19 PM PST. The certificate was stamped on that build and stays green (no stamp went stale). What reads
open is the census page above, which nothing has written yet. The mod was switched OFF on his order of 12:05 AM PST
2026-12-06 (the build moves to Gemini), before that census was written.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, advancing | OFF by pipe, act `ct_000681`; in `mod_pipeline.advancing`; `pipe_off_end.py show`: no end condition. `RIMMANDRAKE_DIRECTSUN_IS_OFF_SINCE_HIS_ORDER_OF_2026_12` (open, direct) finds whether a Gemini job holds it. | Not a pipeline fault: his order. |
| Offline certificate | OK, 23 bars, before and after `--run`. | Looked. Green. |
| Offline build card, `mod_built` | Card open, "no completion"; NOT BUILT, 1 fault: `build_state.md` is absent. The code lives in Creature Behaviors (`code_home.json`); there is no `src/RimMandrake/DirectSun` folder. | Looked. The census run is the next act; the build itself is done. |
| Walk-decided bars | `maturation.py next`: `walk_bars_confirmed` refused: `inv_drawn_crown_shadow` is decided in part by his stage-8 look and flagged not runnable; a steward confirms it at the move. | Looked. On the move out of Stage 3, not a fault. |
| Stage 3 on Gemini | `RIMMANDRAKE_FIX_STAGE_SPEND_CHARGES_GEMINI_JOB_ITS_WHOLE_CAP`, `RIMMANDRAKE_QUIET_DONE_STAGE_THREE_GEMINI_BUILD_END` and `RIMMANDRAKE_MEASURE_CARD_LOOK_SPEND_PER_UNIT_NOT_CAP` read closed on the ledger (2026-12-08). `RIMMANDRAKE_FIX_BUILD_PROVIDER_GEMINI_STILL_STARTED_CLAUDE_BUILDER` closed. | Looked. No open BLOCKS. |
| Judge calibration on the later path | `blind_round` CALIBRATED; `live_game`, `repaired_check`, `walk_brief` CALIBRATED with "a calibration is due". | RARE. |
| Mod list, games | `Utils/small_list.py` rc 0, 0 faults. Locks ArchBig and ArchSmall FREE (1:50 PM PST). Solar Mirrors must be installed in the game that takes the live pass (2026-12-05 list). | NOT ON PATH for Stage 3. |

Open items read (11 name or title matches): design and held-biome items (`CONTAGION_SUNDASH_DECIDE_UNDER_THE_BLOOM`,
`RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT`, `RIMMANDRAKE_CONVERT_ROT_MAT_TO_CONDITIONS_AND_SUN_DEATH`,
`SUNSHADE_MIGRATE_MOVE_NOT_CHANGE`, `SUNSHADE_DEPLOY_RIDES_THE_SAME_TRUCK`), a performance task
(`RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`), live rows of the old Direct Sun
(`DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME`) and Conductor acts (`RIMMANDRAKE_SWITCH_ON_DIRECTSUN_WHEN_READINESS_READS_READY`,
`RIMMANDRAKE_DIRECTSUN_IS_OFF_SINCE_HIS_ORDER_OF_2026_12`). None is a pipeline fault on this route: NOT ON PATH.
