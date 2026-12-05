# Grid key: IGNITION_0.1.0_SECOND_LOOK (Ignition's fire and smoke, his second look)

Item: RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK. Staged 2026-12-04, 11:43 PM to 11:57 PM PST.

- **Game:** ArchSmall, RimWorld 1.7.5028, on Ignition's small list (17 mods, with SimpleCameraSetting for zoom). The
  Ignition build is origin/main at a7babae0a652 (it has the smoke repair 7621b0cb0d).
- **Save:** `D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_SECOND_LOOK.rws`. This key is also beside the save, and in
  `D:\ClaudeWork\rimmandrake\showings\RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK\` with the captures.
- **Time and weather:** about 12:10 local (midday) at game tick 16795. The weather is Clear, locked by a permanent forced-weather
  condition. The game is paused.
- **Wind:** one steady wind toward the east (+x, to the right on screen), strength 3, on the whole map (the
  `RM_IgnitionFixture_WindScript_Steady` fixture in cell A1). Every cell has blue `WIND ---> east` labels and a sign at its
  top-left corner. The sign's info card names the cell.

## Before you look

The smoke appears only after the first 60 game ticks. This is a mod fault (fault 1 below): right after a load, Ignition
paints no smoke until its first air step. Unpause for about one second at speed 1, then pause again.

Columns B and C are made by recolouring the smoke puffs saved in this file. Only the paint colour changes; the amount of
smoke and its movement are the same in all three columns. New smoke that a fire makes after the load paints as the mod
ships it in every column. So B and C are true only near the time the save was made, and only downwind of the fire. Watch them
in the first minute of play.

## Columns (the same fires, three renderings of their smoke)

| column | map x | rendering |
|---|---|---|
| A | 4 to 63 | the smoke as the mod ships it (grass smoke 0.80 0.79 0.74, tar 0.10 0.09 0.08, campfire 0.48 0.47 0.46) |
| B | 70 to 129 | the same smoke drawn greyer: the paint of ordinary fire smoke (0.48 0.47 0.46) |
| C | 136 to 195 | the same smoke drawn darker and greyer: the paint of blast smoke (0.30 0.28 0.26) |

## Rows (cells are 60 x 44; map z of each row)

| cell | map rect (x, z, w, h) | what burns | source cell (map x, z) | plume reach at the save (cells east of the source with visible smoke) |
|---|---|---|---|---|
| A1 B1 C1 | (4/70/136, 148, 60, 44) | small grass fire, 3 x 3 cells, lit at +700 | (14/80/146, 169) | 23 |
| A2 B2 C2 | (4/70/136, 100, 60, 44) | broad grass fire, 14 x 20 cells, lit on its west edge at +0, burning east | east edge (21/87/153, 121) | 22 |
| A3 B3 C3 | (4/70/136, 52, 60, 44) | tar smoke source (`RM_IgnitionFixture_TarSmoke`: version 0.1.0 has no tar fuel, so this is the fixture that stands in for a tar fire) | (14/80/146, 73) | 31 |
| A4 B4 C4 | (4/70/136, 4, 60, 44) | a campfire in a roofed granite room (5 x 5 inside), with a shut steel door on the east wall | campfire (13/79/145, 25) | 0 (the door is shut) |

In the campfire row the room smoke is ordinary fire grey in all three columns. The mod recomputes a room's material at
every step, so B and C cannot recolour it, and B equals A in that row.

## The judge's answers (a fresh agent that did not stage the scene; captures after one air step, tick 16855)

Q1: does the smoke read as smoke? Q2: does the plume leave the fire downwind? Q3: does it thin out, or end as a shape
with an edge?

| cell | Q1 smoke? | Q2 leaves downwind? | Q3 thins or a shape? | fault seen |
|---|---|---|---|---|
| A1 | partly: soft grey-pink puffs, pink near the fire | yes, about 25 cells | mostly fades at the far end; the band keeps its width | hard straight seams (one along, one across) |
| B1 | partly: a pink-red tinted strip, close to a flat sheet | yes, about 22 cells | a solid rectangle with straight edges; only the end goes faint | rectangular block steps and seams |
| C1 | no: orange-brown glow or lit ground | yes, about 22 cells, as a glow trail | a solid flat sheet with straight edges | reads as firelight, not smoke |
| A2 | partly: a pink puffy blanket; the grey edge reads as smoke | yes, about 20 cells past the burning cells | soft grey rim, but a large rectangular block | a cross of hard seams; a uniform pink |
| B2 | no: a flat mauve-pink rectangle; rust-brown bars over the fire | partly, about 17 cells, as a flat panel | a solid sheet with straight edges and seams | opaque rust-brown bars across the wind (see staging note 1) |
| C2 | no: a flat brown-red sheet like scorched ground | partly, about 17 cells, as a brown panel | a solid block with a hard edge | the same bars; a dense brown slab |
| A3 | partly: very faint, a brownish stain with a grey tail | yes, about 15 cells, faint to 25 | stepped rectangles that fade block by block | stair steps; barely visible |
| B3 | yes, mostly: a soft grey haze | yes, about 30 cells | thins and fades gradually | slight stepping near the source |
| C3 | partly: a faint orange-brown strip | yes, about 17 cells, faint to 25 | a flat rectangular sheet | orange-brown; clear steps |
| A4 | partly: a grey haze that fills the room | not applicable (shut door, nothing leaks) | an even fill to the walls (right for a closed room) | a few puffs over the inner wall edge |
| B4 | partly: an even light-grey fill | not applicable | an even fill | none (slightly flat) |
| C4 | partly to yes: grey haze with puff texture | not applicable | an even fill with puffy edges | puffs over the inner wall edge |

The judge's comparison, in its own words:
- Row 1: A reads most clearly as smoke, because of its grey puffs. B is a pink strip and C reads as an orange glow.
- Row 2: A is clearly best. B and C are flat brown or mauve slabs with opaque rust-brown vertical bars.
- Row 3: B is clearly best, a grey plume that thins and fades. A and C are faint orange-brown stepped strips.
- Row 4: all three are close.
- Across the rows, C's warm orange-brown tint reads as glow or lit ground in every outdoor row.

## Staging notes (not faults of the mod)

1. The rust-brown bars in B2 and C2 come from this staging. The fire made fresh grass smoke in the first air step after
   the load, and a cell paints only its dominant material. So recoloured puffs and fresh grass puffs make hard-edged
   stripes over the burning area. The hard edge between two materials is the mod's own behaviour (fault 5).
2. Cell A4 holds a vanilla steam geyser at (59, 36). Cleaning the stage map leaves it, and it is not on any plume path.
3. `IGNITION_0.1.0_SECOND_LOOK_RAW.rws` in the same folder is the state before the recolour: every column as shipped, at
   tick 16793. Delete it after the look.

## Faults seen while staging (none is fixed in this run: they go into one batch after his look)

1. **MOD:** a paused, freshly loaded save shows no smoke. Right after the load, smokeHead and smokeMaterial read 0 and
   -1 on every plume cell of all 12 cells (the capture run's `at_load` reading, picture `A2_at_load_before_any_tick.png`).
   The fields come back at the first air step (60 ticks). The cause: `Air.cs` ExposeAir saves only the puffs, and
   `RM_IgnitionMapComponent.FinalizeInit` does not rebuild the fields. This matches his first-look words "I don't see any
   smoke at all".
2. **MOD:** the painted smoke shows hard straight seams at the borders of the 17-cell map sections (judge: A1, A2, B1; the
   lines fall at map x 17 and 34 in A2).
3. **MOD:** full-strength grass smoke paints as one uniform pink sheet with a rectangular outline over a broad fire.
   The density is over FullDensity (0.6) for most of the plume (2.46, 2.21, 1.63, 0.92 at 1, 3, 6 and 10 cells
   downwind), so the plume shows the top opacity step and thins only in its last cells (judge A2 Q3).
4. **LOOK, his question:** under the game's midday light, the darker paints read warm and not grey. Blast smoke paint (C) reads
   as an orange-brown glow or lit ground in every outdoor row. Ordinary grey (B) reads pink-red in the grass plumes and grey
   only for the thin tar plume (B3, the judge's best cell). So "darker and greyer" is not enough alone: the hue drifts warm.
5. **MOD:** a cell paints only its dominant smoke material, so two materials that meet make a hard-edged boundary (the
   bars of staging note 1).
6. **MOD, known:** the tar source paints as a faint brownish stain (A3), not as the "dense black tar bank" of its
   colour comment. The density is 0.22 at the source.
7. **TOOL:** `bridgetools/build.py --apply` refused with "the bridge is held by BENCH (this seat: BENCH) ... Take the
   bridge first", although this run held ArchSmall's lock. The cause: a job run under `waitalive.py run` is not in the
   lock holder's process tree. `--ignore-bridge-hold` passed it.
