# RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM

## spec

Graffiti 0.1.0, in-game visit 2, sc_gallery (`design/concepts/Graffiti/version/in_game/visit_2/rows.jsonl`, the row
with test sc_gallery, MOD FAILURE). The sealed look LOOK-Graffiti-live_game-1-b725f7 refused the bar
`reads_at_play_zoom` for four textures at a measured 64 px per cell:

- `Textures/Things/Filth/Art/RM_Graffiti_WarningGlyph/warn_2.png`: the skull reads as a mottled blob;
- `Textures/Things/Filth/Art/RM_Graffiti_Paste_Flyer/paste_flyer_0.png` and `paste_flyer_1.png`: dark mounds;
- `Textures/Things/Filth/Art/RM_Graffiti_Glyph_Guilty/guilty_0.png`: a grey lump.

The same look passed punk_register, no_english, not_dirt and inv_mark_art_set. A redraw keeps each mark's design
(canon and kept pictures, CLAUDE.md §Art) and makes its subject read at 64 px. Art goes in through `art install` only,
after a judge that did not make it passes it. The second half, a staging repair: `stage_gallery_look.py` spawns the three
tier-A IdeoSigil defs with no maker ideoligion, so the look shows them without their icon; spawn them through a maker of
the colony ideoligion.

His ruling: his own look at about 1:00 PM PST 2026-12-06 passed reads_at_play_zoom at the Gallery of the walk save
(about 38 px, one copy per def), and at about 6:00 PM PST he ruled that this pass stands over the sealed look's refusal
("Let graffiti continue.", ledger OWNER:1796608267751368104). This redraw is next-version work of Graffiti; it does not
hold version 0.1.0 and sends nothing back.

## verify

Acceptance test: none offline, a taste call. The next sc_gallery look (`stage_gallery_look.py`, then `judge_beside.py
look Graffiti live_game --scene sc_gallery`) by a fresh judge passes reads_at_play_zoom for every texture, the four
included, and still passes punk_register, no_english, not_dirt and inv_mark_art_set. Before that look, an offline art
judge that did not make the art passes each redrawn texture downscaled to 64 px on a wall-grey ground.

## criteria

- Four redrawn textures installed through `art install`, each judged before install.
- The three sigils staged with a maker ideoligion in `stage_gallery_look.py`.
- In-game check: sc_gallery (stage 6), recorded UNRUN with `maturation.py unrun` when the item closes offline.

## refs

file: src/RimMandrake/Graffiti/Textures/Things/Filth/Art/RM_Graffiti_WarningGlyph/warn_2.png
file: src/RimMandrake/Graffiti/Textures/Things/Filth/Art/RM_Graffiti_Paste_Flyer/paste_flyer_0.png
file: src/RimMandrake/Graffiti/Textures/Things/Filth/Art/RM_Graffiti_Paste_Flyer/paste_flyer_1.png
file: src/RimMandrake/Graffiti/Textures/Things/Filth/Art/RM_Graffiti_Glyph_Guilty/guilty_0.png
file: src/RimMandrake/Graffiti/stage_gallery_look.py
