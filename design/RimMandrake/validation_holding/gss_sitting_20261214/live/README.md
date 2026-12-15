# Live captures of the two walk faults of 2026-12-14 (Gimme Some Slack)

Line `RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14`. Game ArchSmall, 2026-12-15, on the GSS walk list
(`joint__gimmesomeslack_walk__flowworks_list`, 22 mods), standing save `GSS_STAND_cord_entry_pump` loaded and settled
251 ticks, the deployed `RimMandrakeGimmeSomeSlack.dll` sha256 2815228d…eb58 (built after the fixes 1b14f4d87b and
be1d598be4). Staged and read by `src/RimMandrake/GimmeSomeSlack/review/walk_faults_20261214.py`. Game paused, no hostile
on the map. His own pictures sit one folder up: `cord_into_lamp_midsection.png`, `battery_bar_off_the_art.png`.

## Open first
- `SHEET_lamp_Scrapper.jpg`: the Scrapper standing lamp with a floor cord from the north, east, south and west bays,
  then the two lamps on a mast's drop wire (his picture's case). The same for the other looks: `SHEET_lamp_Industrial.jpg`,
  `SHEET_lamp_Modern.jpg`, `SHEET_lamp_Futuristic.jpg`.
- `SHEET_battery_Scrapper_close.jpg`: the battery facing north and east at empty, half and full charge, cropped close.
  The same for the other looks: `SHEET_battery_<Look>_close.jpg`.
- `battery_Scrapper_half_normal_zoom.jpg`: the Scrapper batteries at the game's normal zoom (camera root 24).
- `tall_StandingLamp_vanilla_cord_from_east.jpg`: a standing lamp with no look (the vanilla art), fed from the east.

## What the captures show
- Lamp cord: in all four looks, the floor cord and the drop wire end on the lamp's base plate, not on its stem. The
  floor cord leaves the base sideways and loops toward its run (the mod's slack routing), so the "from north" and
  "from south" bays do not show a cord that arrives straight from that side.
- Battery bar: in all four looks, facing north and facing east, the charge bar sits inside the look's gauge window on
  the art. Empty shows the dark window, half a part-filled bar, full a filled bar. The south facing does not fit beside
  the run, so it was not built (3 of 4 facings stand: north, east, west).
- At the normal zoom the Scrapper bar is a speck a few pixels wide.
- The vanilla (unstyled) standing lamp: the cord meets the lamp at its waist. The art rule (`ArtFoot`) reads that art as
  not standing (its body is nearly as wide as its base), so its cord ends at the cell centre, as for every other
  building that is not a standing lamp.
- The other powered buildings that the rule reads as standing (`art_foot_census.txt`, 77 defs, 0 read failures):
  the four standing-lamp looks, `PsychicEmanator`, `RM_AerialMast` (both looks) and `HiddenConduit`. Captures
  `tall_<def>_cord_from_east.jpg`, with `SunLamp` as a control that is not standing.

## Reads
- `rows.json`: census PASS, Scrapper probe PASS, every styled battery draws its window PASS (12), every plain battery
  keeps the vanilla bar PASS (25). An earlier run of the same script read every lamp lit before the captures
  (`lamps_lit` PASS); the rows here are from a re-read on the same staged map (`--no-stage`).
- `scrapper_art_live.json`, fed to `selftest_gimmesomeslack.py --no-export --artfoot-only --scrapper-live "<its text>"`:
  73 of 73 checks pass.
- `battery_bars.json`: the bar each battery reads (`BatteryGaugeDraw.Read`).
- The captures are JPEG (quality 92, longest side 1600 px); the game wrote PNGs of 3 to 7 MB each.
