# Boundary for the names of lands and seas on the world map: which names, and how they are lettered

Design Version 0.3.0.

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldNames.cs` (the drawing), `RM_WorldNamesKernel.cs` (its rules, no game in them),
`RM_WorldLookNames.cs` (the ink that a look gives a name), `src/RimMandrake/TerminalBiomes/1.7/Defs/ShaderDefs/RM_WorldNames.xml`,
`src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldNames.frag.glsl`.
Data that the mod ships: `src/RimMandrake/BiomesShell/WorldNames/` (`names.xml`, `letters.dds`, `letters.xml`, the licence of the typeface).
The names and their rules: `regions.csv` beside this page. Tools beside this page: `build.py` (rules to tiles and lines), `sheet.py`
(the sheet of letters), `stamp_names.py` (the names onto a save), `live.py` (a copy of a save into a game, and its dump), `ground.py` (how
bright the painted ground is under each name, into `ground.csv`), `letters.py`, `maps.py`, `mock.py`, `bench.py`, `look.py` (pictures for a
person; `bench.py` is a preview that does not know the marks or the tiers of the game).
The planet that the names are built on: `world/map_table/planet_real_2026-12-31/` (the dump of the save `ASHKARR_LOOK_MARKS_AND_ISLANDS_2026-12-31`).
The stamp for that planet: `world/map_table/names_on_real_planet.jsonl`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_names.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_world_names_live.py` (it needs a game with pictures, held by the caller).

The user, 2026-12-31: "Can anything be done with the placenames on the worldmap? They are faint white ghosts that seem far too large and
rather in the way, while adding little. It would be worth a pass to have Fable revisit them, regenerate them based on what's really there
now, and display them better. Yes, I'm happy with the mark placement and repaint."

The user, 2026-12-31, on the first names: "There should be no Latnern Deeps area of the map." "They should be evocative, not slapstick. They
should be descriptive". "Fall Line was supposed to be a large area where things tend to fall from orbit onto the planet." His words fixed The
Trembling, Darkreach, The Marches and Lampless. The Lantern Deeps is a biome under the ground, so no land carries its name.

## What was wrong

- The game writes each name in white at three tenths strength, and never smaller than about ten tiles tall (`WorldFeature.EffectiveDrawSize`
  has a floor of 15). Close to the ground one letter fills the screen.
- The 72 names came from the planet before its repaint. Many no longer lay on what they named.
- The game on this machine draws text from one sheet with one typeface and no letter spacing (`UnityStubs.dll`, `TMPro.TextMeshPro`). A better
  look for the game's own names cannot be reached through it, so the mod draws its own letters.

## What a person sees

- 52 names, each on the land or sea that it names today. `regions.csv` lists each with its kind, its tier, its rule and one line of why.
- The Fall Line is a belt of about 1,200 tiles over the middle of the day side, and its name shows from the whole globe. It is a rule of play
  too: each of its tiles carries the mark `RUT_FallLine`, which the mod Fall Line Arrivals reads to let wrecks fall there.
- A land, a range, a wood, an ice field: spaced capitals and small capitals. A sea: italic. Dark ink with a soft light glow on bright ground,
  pale ink with a soft dark glow on dark ground. The glow carries a name over ground of middle brightness, where neither ink is enough. The ground is measured: `ground.py` reads the painted globe beside the line of each name
  in a live game and writes its brightness (0 black, 1 white) into `ground.csv`; under 0.46 a name takes pale ink. A name with no reading
  takes its ink by rule: pale for a wood, a range, a summit and the dark side, and from 86 degrees from the point under the sun (water
  from 75). The typeface is EB Garamond (SIL Open Font License).
- The line of a sea is no longer than its italic letters fill with gaps of a quarter of a letter height: italic letters that stand far apart
  are spelled out, not read.
- A name runs along a bow through the middle of its land, as long as the land gives room, clear of the marked places of the plan and of
  a ring round each settlement (two tiles for a name of the whole globe, one for the others).
- A name is sized to its land and is never tall on the screen: at most 2.6% of the height of the screen for a name of the whole globe, 1.8%
  for a name of the middle, 1.4% for a close name. Drawn smaller than its land, a name closes up and stays near the place that the camera looks at.
- From the whole globe only the great names show. The names of the middle come in as the camera comes down, the small ones close to the
  ground. Close to the ground the great names and those of the middle leave, and the close name stays: a name of a whole sea is of no use
  to a person who looks at twenty tiles.
- A name is read whole or not at all. It fades as one with its letter nearest to the edge of the globe, so no two letters of a name are left
  at the edge. A name with a settlement or another mark of the map under a letter slides along its line to the nearest place that is clear, or
  steps to the line beside it;
  with no clear place there it takes the place where it is hurt least and the whole name is as weak as its worst letter. A name under 7 points of
  the screen is not drawn, and it is whole from 10.
- All names fade out between camera height 820 and 1000, with the seals of the settlements.

## How it works

- **The names are the regions of the save** (`WorldFeatures`, each tile in one). `stamp_names.py` writes them onto a save as a list of edits
  for `maptable replay`: every old region goes, and each tile gets the name that `regions.csv` gives it on that planet. The same list puts the mark `RUT_FallLine` on the tiles of
  the Fall Line and takes it off every other tile.
- `build.py` reads `regions.csv` and a dump of the planet. A row takes the tiles of its rule that no earlier row took (biome, hills, height,
  degrees from the point under the sun, place, a lane of a given width between two points); small loose parts and unnamed tiles join the name beside them. For each name it searches the
  largest connected part for the best line: long, far from the edge, level before tilted, straight before bent, off marked tiles.
- `names.xml` gives each name three places of its line (in the frame of the game), the height of a capital in tile widths, its tier, its kind
  and its ink. `letters.xml` gives the width and the cell of each letter. Only the alpha of `letters.dds` counts: up to one half it is the
  glow, from one half up it is the letter, so no colour rule of the game can bend it. The game puts the top row of a `.dds` at v = 1, so
  `RM_WorldNames.cs` turns each cell of `letters.xml` over as it reads it.
- The marks that a name keeps clear of are what is drawn in this frame: each sign of a marked place (`RM_PlaceSigns.Standing`), each seal
  (`RM_WorldSettlements.Standing`), the other world objects of the game, and the letters of each greater name that is laid already. A mark that says its
  own half width (the fourth number) keeps the name six tenths of a letter height and that half width away; one that does not say it counts as a
  seal (2% of the height of the screen). The gap between two letters keeps clear too, for a small sign there reads as a letter.
- When the line of a name has no clear place, the name takes the line beside it (`Bow.Beside`), a little lower or higher on the same land.
  `names.xml` says how far there is land on each side (`room="down up"`, in tile widths; `build.py` measures it, and
  `python3 build.py --rooms --mod` writes only that). The line with the clearest place wins (`ClearOnAny`).
- `RM_WorldNames.cs` lays the letters of each name of the save on its line by the rules of the kernel and draws them as one mesh on the ground
  (queue 3548: over the paper of a look, under the marks of the game at 3550 and the seals at 3611; the signs lie at 3547 and are laid first, so that the names know where they stand). The mesh is made again only when the
  camera, the size, the look's ink, the names or the marks change. While it is on, the game's own names are put away.
- A region with no row in `names.xml` (another planet, a name given by hand) gets a plain level line through its middle, in tier 2.
- A look can give ink: `<names colour>` and `<over biome colour>` in `WorldLooks/looks.xml`, read by `RM_WorldLookNames.cs`. An `<over>` ink
  wins everywhere; a look's general ink replaces only the dark ink, since the look knows its own lit ground.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldNames` (on by default; off gives the names of the game, at once) and `worldNamesSize` (60% to 160%, default 100%).
- The game's own button that hides the names of regions hides these too.
- `RM_WorldNames.Switch(what, value)` by the bridge: `on` with `true` or `false`, `size` with a number, `clear` with `false` for a test that lays the names as if
  no sign stood. `Clashes()` counts the names that touch a sign or a seal now. `Report()` says how many names and
  letters are drawn, how many names of the game show, the mean time of the drawing (`ms=`) and the time of the last frame that laid the
  letters again (`lay=`: the camera moved; the live cost row reads this one).
- After a repaint of the planet, with a game on the small list of the Map Table (`modset_builder.py --tier worldmap`), a name follows its rule:
  1. `python3 live.py copy <game> <the save> <a working name> <folder>`: a copy of the save, loaded, and its dump in `<folder>/planet`.
  2. `python3 build.py --planet <folder>/planet --mod`: the tiles and lines of each name on that planet.
  3. `python3 stamp_names.py <folder>/planet <list.jsonl> --base <the save>`, then
     `python3 src/RimMandrake/Utils/maptable/cli.py replay <list.jsonl> --save-as <a new name> --game <game>`: the stamped save of the small list.
  4. `python3 ground.py <game> labels.json ground.csv --planet <folder>/planet`, then step 2 again if an ink changed.
  5. `python3 src/RimMandrake/Utils/maptable/carry.py <the full save.rws> <the stamped save.rws> <a new full save.rws>`: the names in the
     save of the campaign. No game is needed. No step writes over a save.
- A new or changed name: one row of `regions.csv`, then the same steps. A new letter: add it in `sheet.py` and run it.

## DOES NOT SURVIVE

- RimWorld 1.6: no shader of a mod. The names of the game stay.
- A shader, sheet or file that is missing: the names of the game come back, with one error in the log.
- A name with a letter that the sheet does not hold (the sheet has A to Z, a to z, the apostrophe and the hyphen): that letter is left out.

## PROMISES

- **the-names-are-the-plan.** The mod ships each name of `regions.csv` with its kind and tier, and no other; each has one line of why; each name
  that the lore fixed is on the map. Test: `t_the_names_are_the_plan`.
- **each-name-lies-on-its-land.** The middle of each name stands on a tile that carries the name, and its ends on such a tile or on one
  beside it. A name over ground that `ground.csv` reads darker than 0.46 takes light ink and one over brighter ground dark ink; a name with
  no reading takes its ink by its kind and its place. Fewer than 40 readings is a fault. Test: `t_each_name_lies_on_its_land`.
- **no-name-lies-on-the-great-mount.** No line of a name crosses the two rings of tiles round the hub of a city of `looks.xml` (`<ruins>`, `mount_tiles`): the mount is
  the one mark of the middle, paler than its land, and letters would hide it. Test: `t_no_name_lies_on_the_great_mount`.
- **letters-fit-their-land.** A capital is no taller than its tier allows (2.0, 1.4 and 0.8 tile widths), and a name at its own height has room
  for its letters on its line. The gaps of a sea's name at its own height do not pass a quarter of a letter height, those of every other name one letter height. Test: `t_letters_fit_their_land`.
- **every-letter-is-on-the-sheet.** Each letter of each name has a whole picture on the sheet in the face of its kind, and the sheet is a
  picture that the game reads. Test: `t_every_letter_is_on_the_sheet`.
- **stamp-gives-each-tile-its-name.** The stamp takes every old name off, gives each tile the name of `region_tiles.csv`, puts the mark
  `RUT_FallLine` on each tile of the Fall Line and on no other, and changes nothing else of a tile. The list in the repo (`world/map_table/names_on_real_planet.jsonl`) brings the same names to the same tiles.
  Test: `t_stamp_gives_each_tile_its_name`.
- **bow-runs-through-its-places.** A name starts on the first place of its line and ends on the third, each letter flat on the planet, and
  the kernel and `letters.py` set each letter on the same spot. Test: `t_bow_runs_through_its_places`.
- **tops-to-the-north.** A name that runs east has the tops of its letters to the north. Test: `t_tops_to_the_north`.
- **laid-as-the-page-says.** At its own height a name fills its line. It is never taller than allowed. Drawn at half its height or less, its
  gaps are those of its kind (0.38 letter heights for capitals, 0.16 for italic), or its own gap where that is wider, up to 2.9 times that of
  its kind. It never leaves
  its line, and with room on the line it stands where the eye is. `build.py` fits the lines with the same gaps and small capitals as the
  game draws with. Test: `t_laid_as_the_page_says`.
- **gone-from-orbit.** Whole to camera height 820, gone at 1000, even in between: the heights of `RM_WorldZoomKernel.Ground`, which decides them
  for every mark of the ground (`design/specs/2026-12-30-world-map-settlements/boundary.md`). Test: `t_gone_from_orbit`; live `gone-from-orbit`.
- **small-names-wait.** A name of the middle comes in between a tile width of 1.7% and 2.1% of the height of the screen, a close one
  between 3.4% and 4.2%; with the whole globe in view (a tile at 1.4%) only the great names show. A name of the whole globe and one of the
  middle leave between 7.5% and 9.5%; a close name stays. No capital passes a twentieth of the screen. Test: `t_small_names_wait`.
- **fades-at-the-edge-and-on-marks.** A name has the strength of its letter nearest to the edge of the globe: none at 18% of the way from
  the edge to the middle of the disc (by the cosine), whole from 40%. A capital of 7 points or under is not drawn. A name with a mark
  within the reach of a letter or of a gap between two letters moves along its line to the nearest clear place and never off its line; with no clear place the whole name has the
  strength of its worst letter (none at seven tenths of the reach, whole at the reach); a name with no mark near it is not moved.
  Test: `t_fades_at_the_edge_and_on_marks`.
- **steps-beside-a-sign.** A name whose line is full of signs stands whole on the line beside it, as far away as its land gives room and no farther; a mark
  counts with its own width. Test: `t_steps_beside_a_sign`; live `keeps-clear-of-signs`.
- **the-game-asks-the-rules.** `RM_WorldNames.cs` asks the kernel for each rule and holds no number of them. Test: `t_the_game_asks_the_rules`.
- **switch-and-size-in-mod-settings.** The switch and the size are saved, go back on a reset, and default to what ships. Test: `t_switch_and_size_in_mod_settings`.
- **wired-and-shipped.** The patch is registered, the files are compiled, the shader is declared, and the composed mod carries the four files of
  `WorldNames/`. Test: `t_wired_and_shipped`.
- **dll-built-from-source.** The committed DLL is built from these sources. Test: `t_dll_built_from_source`.
- Live: **the-planet-carries-the-names**, **names-are-drawn**, **game-names-put-away**, **switch-changes-the-picture**,
  **size-changes-the-picture**, **keeps-clear-of-signs**, and the cost.

Each check of the selftest is run against planted faults and must go red.

Enforced by: `src/RimMandrake/BiomesShell/selftest_world_names.py` at `./publish` (`src/RimMandrake/Utils/boundary_pages.d/2026-12-31-world-region-names.boundary.md.json`).
Enforcement of the live promises: none, a game with pictures is needed; `prove_world_names_live.py` reads them when a run holds a game.

## What a later run must know

- The frame of a planet dump (`worldgeom`) is not the frame of the game: game = (z, y, -x). Measured on the dump of 2026-12-30: with this
  turn the label of 71 of the 72 old regions falls on a tile of its own region; with each of four other turns, 10 or fewer.
- The game loads a `.dds` as a colour picture (`ModDdsLoader`, `linear: false`), so the colour channels may be bent. The alpha is not.
- The replay compares floats exactly, so a list for `maptable replay` is made from a dump of the very save that it is replayed on. A list
  made from another dump of the same planet differs in the last digits of heat and pollution (675 tiles on 2026-12-31) and is refused.
- `build.py` takes about 100 seconds: the search for the lines.
- The planet moves under the names: on 2026-12-31 the planet of the campaign differed from the dump `world/map_table/planet_rules_2` in 676
  tiles. Build on a dump of the save that will be stamped (`live.py copy`), never on an older dump.
- A software preview (`bench.py`, `mock.py`) cannot show how the game reads a texture or what a mark covers. Three faults were found only in
  the live game: the sheet read upside down, dark ink on the red ranges, and names cut by the seals of settlements.
- Three marks can cover a letter, and none of them is told to the names by the game: the signs of marked places (`RM_PlaceSigns.Standing`), the seals
  that stand now (`RM_WorldSettlements.Standing`), and the letters of a greater name. A name that asks only the world objects of the game stands
  under a sign: 15 names touched one in 14 views on 2026-12-31, and none after.
- Read live on ArchBig, 2026-12-31 11:55 AM PST (`prove_world_names_live.py`, 7 of 7), on the save `ASHKARR_ALL_LOOK_SMALL_2026-12-31`: 52
  regions in the save and 52 names; 30 letters drawn with the whole globe in view; names of the game 23 with ours off and 0 with ours on;
  letters at camera heights 800, 910, 1000, 1090: 30, 30, 0, 0; a frame that lays the letters again takes 0.089 ms at most (the bar is 2.0).
  1,199 tiles carry `RUT_FallLine`, the start tile 17007 among them. 43 asteroids stand in the sky.
- A save of the small list keeps pawns whose job belongs to a mod that is not loaded. In `ASHKARR_LOOK_MARKS_AND_ISLANDS_2026-12-31` two
  colonists wash at a basin of Dubs Bad Hygiene; the job has no def there, and the bar of the colonists throws an error in each frame, until
  the log is full and shows nothing more. In the all-look save the two jobs are taken out of the file, and it loads without that error.
- What the last fresh judge still refused, with the pictures of that round (each is a choice between two harms, so none was changed):
  - A close name that is just coming in is faint (THE FORGE at middle height): the band of `ComesAt` and `WholeAt`.
  - CLOUDTHIEF runs nearly upright: `build.py` lays the line of a summit along its few tiles, which run north to south.
