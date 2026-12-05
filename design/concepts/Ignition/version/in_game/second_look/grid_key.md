# Grid key: IGNITION_0.1.0_SECOND_LOOK (Ignition's fire and smoke, his second look)

Items: RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK (first staging, 2026-12-04 11:43 PM PST) and
RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK (the six smoke faults of that staging repaired, and the save
staged again on the repaired build, 2026-12-05, last at 2:34 AM PST).

- **Game:** ArchSmall, RimWorld 1.7.5028, on Ignition's small list (17 mods, with SimpleCameraSetting for zoom). The
  Ignition build is origin/main at 416cb7c08c70 (the smoke repair, with the repairs that its fresh reader and judges asked for). The save was
  written again on that build at 2:34 AM PST, loaded and saved with no tick played.
- **Save:** `D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_SECOND_LOOK.rws`. This key is also beside the save, and in
  `D:\ClaudeWork\rimmandrake\showings\RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK\` with the captures.
- **Time and weather:** about 12:10 local (midday). The weather is Clear, locked by a permanent forced-weather condition.
  The game is paused.
- **Wind:** one steady wind toward the east (+x, to the right on screen), strength 3, on the whole map (the
  `RM_IgnitionFixture_WindScript_Steady` fixture in cell A1). Every cell has blue `WIND ---> east` labels and a sign at its
  top-left corner. The sign's info card names the cell.

## Before you look

Nothing. The smoke shows as soon as the save loads, paused (this was fault 1 of the first staging; it is repaired). When you
unpause, the red-sun tint of the ground appears around the plumes; under a dense bank the smoke hides it, so the smoke
stays grey.

Columns B and C are made by recolouring the smoke puffs saved in this file. Only the paint colour changes; the amount of
smoke and its movement are the same in all three columns. New smoke that a fire makes after you unpause paints as the
mod ships it in every column. So B and C are true only near the time the save was made. Watch them paused, or in the
first minute of play.

## Columns (the same fires, three greys of their smoke)

All smoke is now drawn after the game's light, in neutral grey: the red-sun sky and firelight no longer turn it pink or
orange. The columns ask one question: which grey should a grass fire's smoke be?

| column | map x | rendering |
|---|---|---|
| A | 4 to 63 | the smoke as the mod ships it: grass smoke pale grey (0.80), tar near-black (0.05), campfire smoke mid grey (0.54) |
| B | 70 to 129 | the same smoke drawn in the mid grey of ordinary fire smoke (0.54) |
| C | 136 to 195 | the same smoke drawn in the darker grey of blast smoke (0.47) |

## Rows (cells are 60 x 44; map z of each row)

| cell | map rect (x, z, w, h) | what burns | source cell (map x, z) |
|---|---|---|---|
| A1 B1 C1 | (4/70/136, 148, 60, 44) | small grass fire, 3 x 3 cells | (14/80/146, 169) |
| A2 B2 C2 | (4/70/136, 100, 60, 44) | broad grass fire, 14 x 20 cells, lit on its west edge, burning east | east edge (21/87/153, 121) |
| A3 B3 C3 | (4/70/136, 52, 60, 44) | tar smoke source (`RM_IgnitionFixture_TarSmoke`: version 0.1.0 has no tar fuel, so this fixture stands in for a tar fire) | (14/80/146, 73) |
| A4 B4 C4 | (4/70/136, 4, 60, 44) | a campfire in a roofed granite room (5 x 5 inside), with a shut steel door on the east wall | campfire (13/79/145, 25) |

In the campfire row the room smoke is ordinary fire grey in all three columns. The mod recomputes a room's material at
every step, so B and C cannot recolour it, and B equals A in that row.

## What you should see in each row

- **Row 1, small grass fire:** a pale grey plume leaves the fire to the east and fades out about 20 cells downwind.
- **Row 2, broad grass fire:** a wide grey bank over the burnt ground. It is densest just east of the fire and thins
  steadily to the east. It is not a flat sheet, and it has no straight seams.
- **Row 3, tar source:** in A, a narrow, dark, dense plume that leaves the source to the east and thins out. In B and C
  the same plume is recoloured grey, so it reads much fainter there (this row shows why tar is black in A).
- **Row 4, campfire in a closed room:** an even grey haze fills the room to its walls. Nothing leaks, because the door
  is shut.

## The six faults of the first staging, and what was done

1. A paused, freshly loaded save showed no smoke: repaired (the mod rebuilds its smoke fields at load).
2. Hard straight seams every 17 cells: repaired. The game's own frame shows no seam. Note: the off-screen capture tool
   (`jawa/artboard_capture`) still draws a false thin line on some section borders inside burning areas (B2 and C2 show
   it). Your screen does not.
3. A flat pink sheet over a big fire: repaired (the opacity keeps rising with density, so the bank thins with distance).
4. Darker paints drifted warm and read as glow: repaired. The smoke is drawn after the light, in neutral grey. The red-sun
   ground tint, which showed through the smoke and turned it pink once the game ran, now shows only in the share of
   ground that the smoke leaves visible.
5. A hard edge where two kinds of smoke meet: repaired (a cell paints the two kinds around it, so they meet in a band).
6. Tar smoke showed only as a faint brown stain: repaired. Tar is optically thick and near-black, so its bank darkens
   even dark rock. (A fresh judge refused an interim dark-grey tar as fainter than the grass plumes; this is the repair.)

## Weather smoke (checked, not in the save)

A fresh judge also checked the weather half of the smoke bar on a copy of this state that was not saved. In that copy, a
weather bank (`RM_IgnitionFixture_WeatherBank`) stood in the empty east part of cell A4 and the game played 900 ticks.
The bank showed as a faint sandy haze that drifts east. The save itself has no weather bank, so its colour columns stay
as staged.

## Staging notes (not faults of the mod)

1. Cell A4 holds a vanilla steam geyser at (59, 36). It is not on any plume path.
2. `IGNITION_0.1.0_SECOND_LOOK_RAW.rws` in the same folder is the state before the recolour: every column as shipped.
   Delete it after the look.
3. The Saves folder was backed up before this staging to `D:\ClaudeWork\backups\archsmall_saves_20261205T0054`.
