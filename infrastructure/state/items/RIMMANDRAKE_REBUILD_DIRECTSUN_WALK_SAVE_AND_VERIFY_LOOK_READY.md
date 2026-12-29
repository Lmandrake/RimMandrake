# RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY

## refs
file: src/RimMandrake/CreatureBehaviors/walk_build_direct_sun.py
file: design/concepts/DirectSun/version/walk_stage.json
file: old-designs:design/concepts/DirectSun/version/in_game/visit_2/SUMMARY.md
file: src/RimMandrake/CreatureBehaviors/Source/RM_ShadeOverlay.cs
file: src/RimMandrake/CreatureBehaviors/Source/RM_MountainShadeMath.cs
file: src/RimMandrake/CreatureBehaviors/Source/RM_MapComponent_ShadeGrid.cs
file: src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_ShadeGear.xml
file: src/RimMandrake/LongShade/Defs/ThingDefs_Buildings/RM_LureAwning.xml
file: src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_DecoyShadeTarp.xml
file: src/RimMandrake/Stillsand/Defs/ThingDefs_Apparel/RM_SunGoggles.xml

## spec
DirectSun 0.1.0 Stage 6 visit 2 (`old-designs:design/concepts/DirectSun/version/in_game/visit_2/SUMMARY.md`) passed all 19 Stage 6 checks on build `1a7f384038` (`rows.jsonl`, `evidence/range_visit3_20261215.json`), with `strange_open: 0`, `fix_readers_owed: []`, and `undecided_bars: []`. Its driver (`RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO`, unit `rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797377293`) left `exit_met: false` because `walk_stage.py DirectSun --game ArchSmall --rebuild` returned `NOT READY` with 19 defects (`/mnt/d/ClaudeWork/rimmandrake/showings/walk_stage_DirectSun_20261215_162223/walk_look.md`) and account-end stop order `ct_001189` ended the run before those faults could be fixed and re-staged.

All offline-fixable faults from that walk look were fixed test-first and landed at `4c022e535617` (with sealed fresh-reader follow-up repair at `f6dedce024` covering even texels-per-cell band centres and quicktest timeout handling):
- Overhead canopies (`RM_ShadeTent`, `RM_LureAwning`, `RM_DecoyShadeTarp`) raised from `Building` to `MoteOverhead` so pawns draw under the canopy instead of on top of it (D1 3/3).
- `RM_Parasol` given overhead `<drawData>` (`layer` 85, `offset` `(0, 0, 0.35)`, `scale` 1.25) so it draws above the colonist's head instead of behind the head as a `Belt` pack (D1 3/3).
- `RM_SunGoggles` and `RM_SunGogglesGlass` given `<drawData><scale>0.72</scale></drawData>` so lenses and straps fit the head (D4 2/3).
- `RM_ShadeOverlay.RebuildTint()` switched from hard 1x1 cell-grid quads to a smooth bilinear `Texture2D` stamped via `RM_SunHeatMath.StampCrownShadow` for non-greatbole trees, and `RM_MapComponent_ShadeGrid.CasterHeight` separated `solidHeight` from tree trunks so lone trees no longer draw a 1x1 dark solid rectangle under the trunk base (D5 3/3).
- `RM_MountainShade.StampBandShadow` sharpened its band edge with a smoothstep over `[0.35, 0.65]` of the coverage mask (~0.3 cell edge instead of a 1-2 cell smoke fade) while matching `band[cell]` at every cell centre (D2 3/3 & 2/3).
- `walk_build_direct_sun.py` now heals every spawned colonist (`jawa/pawn_health action=healAll`, clearing cataracts / grey X eyes on D4 Charlie), moves D4 Charlie inward from the Sand-bleed corner `(gx+1, gz-2)` to interior `PavedTile` cell `(gx+2, gz-3)`, and centers the D2 in-band camp inside full-shade cells (D2 2/3 & 1/3, D4 3/3 & 1/3).
- All 24 offline bars certified OK (`maturation.py certificate DirectSun --to pre_human`).

Stage 6 game-only work left for a live holder on a free game (once the Conductor's game-work pause of 2026-12-14 10:59 PM PST lifts):
1. Deploy the build at or after `4c022e535617` (including any fresh-reader follow-up commit) to a free game on `design/concepts/DirectSun/version/small_list.json`.
2. Re-run the Stage 6 checks touched by `rerun_relation.py --mod DirectSun` on the deployed build (visit 3 rows).
3. Run `python3 src/RimMandrake/Utils/walk_stage.py DirectSun --game <Game> --rebuild` to rebuild the labelled walk savegame and run the 3-pass `walk_look.py` judge on the fixed build.
4. Confirm the fixes visually resolved D1 (tent layering, parasol overhead), D2 (band edge and centered camp), D4 (Charlie eyes/paving and goggles fit), and D5 (smooth pine crown disc, no trunk rectangle). If any remaining art-only defect (e.g., skewed tent cloth texture, parasol/goggles sprite redraw, or mast 3x1 plinth shadow width) still triggers `NOT READY`, put it on `open` / report `FOR THE CONDUCTOR:` or fix if code-side.
5. Verify `walk_twins.py check <save>` reads ok and close this item with the verified live evidence.

New mechanism never seen live: the new `MoteOverhead` canopy layering, `RM_Parasol` overhead `drawData`, `RM_SunGoggles` worn scale, smooth bilinear `RM_CanopyTintLayer` for ordinary trees, crisp `StampBandShadow` edge, and updated `walk_build_direct_sun.py` staging have only been verified offline and must be observed in live RimWorld renders.

## verify
Acceptance test: `python3 src/RimMandrake/Utils/walk_stage.py DirectSun --game <Game> --rebuild` prints `READY` (0 defects) on the deployed build at or after `4c022e535617`, `python3 src/RimMandrake/Utils/walk_twins.py check <save>` exits 0, and every Stage 6 check named by `python3 src/RimMandrake/rimflow/rerun_relation.py --mod DirectSun` reads PASS in visit 3.

## criteria
- DirectSun deployed on its `small_list.json` at or after `4c022e535617`
- Touched Stage 6 checks re-run and recorded PASS in visit 3 `rows.jsonl`
- Labelled walk savegame rebuilt and `walk_stage.py DirectSun --game <Game> --rebuild` reads `READY` (or remaining owner-art defects documented on `open` / `FOR THE CONDUCTOR:` if the Conductor must triage them)
- `walk_twins.py check <save>` exits 0
- Game bridge and lock released cleanly
