# BOUNDARY: the rules of the planet and the repaint that keeps them, Design Version 0.1.0

Code: `src/RimMandrake/Utils/maptable/worldrules.py`, `src/RimMandrake/Utils/maptable/repaint.py`, `src/RimMandrake/Utils/maptable/flatmap.py`.
Tests: `src/RimMandrake/Utils/maptable/selftest_repaint.py`. No game is needed; the game runs the list with `./maptable replay` (`boundary.md`).
The rules: `world/map_table/rules_2026-12-29.json`. The user's answers behind them: `world/map_table/his_answers_2026-12-29.md`.
The list: `world/map_table/rules_repaint_1.jsonl`, made for the planet after the 17 edits of `world/map_table/dec29b.jsonl`; that planet is kept
in `world/map_table/planet_dec29b/`. The final paint runs `dec29b.jsonl` first, then `rules_repaint_1.jsonl`.
Line: `RIMMANDRAKE_WRITE_THE_RULES_THAT_SAY_WHERE_EACH_BIOME_LIES`.

    python3 src/RimMandrake/Utils/maptable/repaint.py make world/map_table/planet_dec29b world/map_table/rules_repaint_1.jsonl
    python3 src/RimMandrake/Utils/maptable/repaint.py check world/map_table/planet_dec29b world/map_table/rules_repaint_1.jsonl
    python3 src/RimMandrake/Utils/maptable/repaint.py draw world/map_table/planet_dec29b world/map_table/rules_repaint_1.jsonl <folder>

## ACCEPTS (the only inputs this is built for)

- **a-dump-of-ash-karr.** What `maptable check` leaves of the hand-made planet. This makes no other planet and no new world.
- **an-expression-of-ours.** `breaks_if` in the rules file is run as code. The file is ours, in git; never load one from outside.

## DOES NOT SURVIVE (not promised)

- **another-edit-in-between.** An edit of the user between the two lists changes the ground. Then make the list again from a new dump.
- **the-colour-of-a-river.** The list paints no colour. Our river mod draws a river red where its tile is Contagion, and blue after it; without that mod every river has one colour.
- **often-and-rare-floods.** The rules measure how near a flood is. The Cracked Lands mod does not read that yet.
- **taste.** Widths, heights and shares are constants of `repaint.py`, picked inside the user's words. The user's look decides.

## PROMISES (each one is owed a test of the same name)

- **the-list-keeps-every-rule.** After the list no tile breaks a rule, and no ruling of the map table is broken where it was not before.
- **a-tile-in-the-wrong-place-is-named.** A biome put where its rule forbids it is named by that rule, with the tile.
- **the-rim-is-whole-but-for-the-gaps.** From the Scald to the land outside there is no way below the mountains, except along the four boiling rivers.
- **a-river-is-red-only-at-its-spring.** A river that left the Contagion never enters it again. A boiling river never touches it. Every other river begins on a mountain with rain, but for the river of Warthorn.
- **a-river-is-thin-at-its-spring-and-dies-in-a-pan.** A river from the rain is a creek at its spring. No river dies in one lone tile of salt.
- **water-runs-down.** No step of a river climbs after the list, and the heat follows each height that moved.
- **the-same-planet-gives-the-same-list.** All stages, run again from the dump, give the list tile for tile.
- **his-own-places-stay.** The seas, the Umbra, the Forge, Warthorn, Bitterleaf, the oasis of Gorga and the crater of the Kiln keep their ground. No town and no road ends on ground that nobody can enter.
- **no-long-ruler-along-the-night.** The border of the Abyss toward the day does not follow one line of distance from the sun.
- **the-drawn-map-shows-what-changed.** The drawn map follows the planet, and the same planet gives the same picture.

## LIMITS

None. Nothing here waits, and nothing here ends work.
