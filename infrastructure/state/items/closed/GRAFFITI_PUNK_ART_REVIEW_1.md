# GRAFFITI_PUNK_ART_REVIEW_1

Caused by `GRAFFITI_PUNK_IDEOLIGION_SCOPE_1`, criterion 3. Code: `src/RimMandrake/Graffiti/`.
The owner reviewed the rendered set on the Graffiti 0.1.0 keeper save and passed the gallery and social wall.
The pass is recorded in `design/concepts/Graffiti/version/passes/0.1.0.json`, landed at `aede2b25ef`.

## criteria

- H1 L4: the owner has looked at the punk set, the 27 meme glyphs and the sigil frames in game, and each is kept or sent for redo

## Outcome evidence

The owner's verdict is recorded in `infrastructure/state/ledger/events/OWNER.jsonl`, event
`OWNER:1796633045560229417`, for `RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE`.
The event identifies the walk as 2026-12-06 11:44 PM PST; its append timestamp is 2026-12-07T08:44:05Z.
The version pass records 2026-12-06T23:45:16-08:00. The timestamps come from the existing records; this job ran no new walk.

> station 9: The ugly marks are still more lovely than the dirt and muck of the game, no concerns from me there. station 5: excellent, looks great. station 4: certify, the art does not look like dirt and reads acceptably, no English. Station 2: now makes sense, pass. station 3: pass. all remainders pass, art looks great. full pass!

H1 is satisfied by the owner's gallery pass, social-wall pass and full pass. The rendered set is kept for 0.1.0.
The four-texture redraw remains separate next-version work under
`RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM`; the owner explicitly let 0.1.0 continue over that
judge's refusal (`OWNER:1796608267751368104`). This close does not turn the judge's `sc_gallery` FAIL into a PASS.

## Keeper save and grid key

Save: `GRAFFITI_0.1.0_WALK_REBUILT_20261206_104002`, on ArchBig.
The recorded save location is in `design/concepts/Graffiti/version/passes/0.1.0.json`, field `build.savegame`.
The save is not mounted in this Linux clone; this job read the landed owner verdict and staging records.

| Station | Sign | Cells (x, z, width, height) | Set and disposition |
|---|---|---|---|
| 4, Gallery | G2 | 111, 12, 28, 22 | Every mark def on steel, granite and wood walls, including the punk set, all 27 meme glyphs and the three sigil frames: kept for 0.1.0 by the gallery/full pass. |
| 2, Social wall | G8 | 107, 126, 22, 10 | Faith's halo and drip-frame sigils painted by GrfWkFaith: kept by the explicit station 2 pass. |
| 9, Ugliest hands beside dirt | G7 | 10, 40, 32, 7 | Awful scrawls beside vanilla dirt: kept by the explicit station 9 pass. |

Full map key: `design/concepts/Graffiti/version/in_game/visit_1/walk_grid_key.md`.
Walk configuration: `design/concepts/Graffiti/version/walk_stage.json`.
`src/RimMandrake/Graffiti/walk_build.py` stages the gallery through `RM_GraffitiStage.Gallery`, which selects
every ThingDef with `ModExtension_Graffiti`, sorted by defName. `ThingDefs_GraffitiMemeGlyphs.xml` contains the
27 concrete meme glyph defs; the Graffiti defs have no diff from the landed owner pass at `aede2b25ef`.
The historical ticket's 43-mark disk census was not used as evidence of rendered quality.

## Verification

Read the owner event with `python3 src/RimMandrake/rimflow/owner_rulings.py --grep 'art looks great'`.
Read the ticket disposition with `python3 src/RimMandrake/rimflow/cli.py show GRAFFITI_PUNK_ART_REVIEW_1`.
No new art, code, game load or owner verdict was needed to reconcile this completed review.
