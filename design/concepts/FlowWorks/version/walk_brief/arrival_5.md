# FlowWorks 0.1.0: walk brief, arrival 5
written_by: rm-detached-bench-rimmandrake-write-flowworks-walk-brief-f-1795982766

Written 2026-11-29 about 12:20 PM PST by one fresh reader, while you walk. This reader made no stage move and no in-game
row of this version, and touched no game. Your ok of about 11:00 AM PST ("My ok: walk the current build") took the place
of in-game visit 15 and its 35 reruns, so the newest visit with rows is visit 14: 41 of 41 checks PASS, finished 4:07 AM
PST today on ArchBig.

## What to open

- **Game:** ArchBig. It already runs paused with this save loaded at tick 7823 (loaded 11:53 AM PST).
- **Savegame:** `C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\FLOWWORKS_WALK_VISIT14_20261129.rws`
  (8,244,223 bytes, saved 3:21 AM PST today) [measured].
- **Mod list:** `flowworks_list`, 21 mods [measured from ArchBig's live ModsConfig.xml, 12:19 PM PST]: Harmony, the base
  game and all five expansions, RimBridgeServer, Dubs Bad Hygiene Lite, Cherry Picker, Vanilla Factions Expanded Core,
  Simple Camera Setting (the zoom mod), More Ritual Seats, Vanilla Chemfuel Expanded, Character Editor, and our Gimme
  Some Slack, FlowWorks, Huge Things, Luminous Pigment, Biomes and Patches.
- **Build:** the FlowWorks DLL in the game is the committed one, built from the current source (it holds the last sluice
  fix of this morning) [measured by the staging run].
- **On screen first:** a "new faction spawning" window may be open. It came back after the staging run closed it once.
  The choice is yours.
- **The map:** 85 stations in 7 areas, one subject each. Each station has a sign book: LOOK says what it shows, DO says
  what to do there. Station cells are (x, z, width, height) from the south-west corner.

| area | stations | where (x, z) |
|---|---|---|
| holes | 1 the very large pit with many shapes; 2-7 dry holes 0.5 to 8 m; 8 dig a hole yourself | 1 at (14, 15) 35 x 35; 2-7 along z 18 from x 56 to 83; 8 at (56, 26) |
| water | 9-14 water 0.2 to 5 m; 15 dry 1 m hole; 16-21 how full a hole is, a wader, a swimmer; 22 six liquids side by side; 23 geyser hot tub; 24 water runs from a pond; 25 crossing slime and water | z 18 from x 92 to 187; 24 at (92, 32); 25 at (114, 32) |
| gates | 26-28 sluices (shut E-W, shut N-S, open); 29-30 grate gates; 31 the moat | 26-30 along z 58 from x 14 to 46; 31 at (56, 52) 12 x 26 |
| pits | 32-35 wall ladders lowered N, E, S, W; 36-37 spikes dry and in water; 38-39 portable ladders; 40-41 climbing gear and none; 42 covered pit; 43-45 walk under a cover; 46-47 trench cover; 85 ladder vs weight | 32-42 along z 92 from x 14 to 70; 43-47 along z 100; 85 at (76, 92) |
| bridges | 48-55 rope, timber, steel, heavy, railings on and off; 56-57 grated; 58-59 jetties east; 60-63 steel in the four looks; 64-77 the same north-south and jetties N and S; 78 walk under and over a bridge | 48-63 at x 14 to 43, z 140 to 161; 64-77 at x 52 to 79, z 164 to 185; 78 at (85, 140) |
| pipes | 79-82 sprinklers in the four looks; 83 a hose beside a pipe | 79-82 along z 138 from x 100; 83 at (100, 150) |
| fire | 84 light tar under a steel bridge, alone | (205, 205) 14 x 14 |

- **Creature pens:** none. FlowWorks adds no creature kind (no PawnKindDef and no race in its Defs) [measured], so its
  walk save owes no pens.

## What changed since his last look

Your last look was walk 4, 2026-11-25, about 5:40 to 6:50 PM PST, on the save
`FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957`. Its old station numbers are not today's. The map in front of you is
the rebuilt one. The old-to-new map of every station is in
`D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\walk_brief\station_principles.md`.

What you asked for at walk 4, and what became of each:

- **"add a new area with many complex surface deformations within a very large pit"**: built. **Station 1**: two halves
  with the same shapes, split by a wall of ground. The west half is dry. The east half holds water 3 m below the ground,
  so its 4, 6 and 8 m floors are under water and its 0.5 to 3 m floors are dry. Eight colonists stand for scale.
  (`177a7cf158`)
- **"proper testing for walking under covered pits and plank-covered pits"**: built. **Stations 43, 44, 45** (woven scrap,
  planks, reinforced frame): order the colonist in the open south end to the north end of the pit floor and unpause. She
  walks under the cover and it fades over her. **Station 42**: a plank-covered pit that should pass for ground. The walk
  under all three covers was run on the 2026-11-25 map (real build SUCCESS; with the walk-under setting off, all three
  stayed in the south end), and the covered-pit check passed in visit 14. (`177a7cf158`)
- **"significantly enhance this test map ... many of them are old, coded, and strange"**: rebuilt. 85 stations, each
  showing one thing, with plain signs. Gone: the old held-open grate, the gear on the ground, the second plank pit, and
  the timber bridge over chemfuel. (`177a7cf158`, `fdfa40db83`)
- **"Station 6 still shows odd pit walls under water"**, the drained sluice sides, and the stacked blue at 5 m: fixed. One
  water surface over a dug square, and the east walls wind right (`d72a515be5`, `049e36e37c`). A shut sluice now seals the
  edge it is drawn across (`0d9afb2923`), and the water sheet reads the same turn (`fa179cafc1`). Look at: **37** (spikes
  in water, old 6), **26 and 27** (old 7 to 10, now water on one side only), **14** (5 m, old 22), and the wet half of
  **1**.
- **"Station 24-27, there is only 'change the style of the whole line'"**: fixed. Choose style asks the reach first (This
  item, All connected, All on map), then the look (`55634ffd66`). A built bridge also offers Choose style for the whole
  bridge (`35b117c790`). Look at: **79 to 82** (the sprinkler nets, old 24 to 27) and **83**.
- **"Station 30 and 33, body under water ... drawn too far to the east onto the wall"**: fixed. A lying body is kept
  inside the dug squares (`85d0fb5023`). A live read in visit 14 passed (east body and west body both inside the pit). No
  station stages a lying body. **18** is the wader and **21** the swimmer (old 30 and 33).
- **"Station 78/79 jetty's still look like two blocks stuck together"**: fixed. Jetties draw one seamless strip in every
  look (`5f25b21270`, `73416d51c1`). The Scrapper strip pieces were replaced (`b5bc681b38`). An art judge kept all 16
  renders. Look at: **58, 59, 74 to 77** (old 59, 60, 76 to 79).
- **"Rope bridge should look like Ropes along the sides with planks laid upon the ropes"**: redrawn. Side ropes, sparse
  slats, hand-guide ropes always, rope netting when railed, ground ropes on the sides (`e54359693c`, `386960f854`). Look
  at: **48, 49, 68**.
- **"For the Timber bridge, it's just all wrong"**: redrawn after your three photos as a beam bridge, with no ropes to the
  ground (`2cdfa80e72`). An art judge kept it against your photos. Look at: **50, 51, 69**.
- **"Tar is clearly WAY too flammable"**: a thin tar sheet on the ground now catches and spreads about as dry grass does
  (`bb95707aca`). A new live race of tar against grass passed in visit 14. Your suspicion was right: old station 69 held
  chemfuel. **Station 84** replaces it: tar only, no chemfuel, nothing else that burns within 15 squares.
- **"How do you light Tar?"**: a **Toss a flame** button (fire icon) is now on every selected colonist. It aims at any
  square that will catch (`8fefe496b0`). The right-click line "Toss a flame here" stays. Use it at **84**.
- Next version, not on this map: the look of thin liquid sheets, tar smoke and gas on the wind, and waves.

Other changes since that look, in your words where you gave them:

- Ladders, your word of 2026-11-28: the steel ladder never breaks from weight; wooden and portable ladders hold 95 kg
  (`5f2eb0ae88`, `b049a7c95a`). **Station 85**.
- The six v4 tank pictures, your card yes of 2026-11-28 (`c7ec122737`). The tanks of **83**.
- Your card of 2026-11-23, "Keep the flood": a red alert when rain fills an open pit that a colonist of ours cannot leave
  (`92c08d4a35`). Rain also fills a pit at 5 cm a rain-hour, not 50 (`a0d0227542`). The map's weather is locked clear,
  so no station shows either.
- A dry pit floor shows the ground it was dug in (`669fe2fc9c`): **2 to 7** and the dry half of **1**.
- The first hose couples at a tank's drawn spigot, every other hose behind it (`8db2ffc26d`): **83**.
- A bridge built with no look chosen takes the default look, not the last look picked (`c7021894fe`).
- Bridge labels drop the material word (`847335cc2b`). A colonist hidden under a liquid sends up froth (`3634353c9d`). A
  bridge drag begun on the span says to start on the landing (`fa823d5464`). A bridge may span a pit that holds a fallen
  bridge's wreck (`3b23dc14e9`).

`python3 src/RimMandrake/Utils/look_changed_labels.py show --mod FlowWorks --save FLOWWORKS_WALK_VISIT14_20261129`
(exit 0, 12:19 PM PST). No earlier look of FlowWorks is recorded, so every station reads new. No cell is removed.

```
save FLOWWORKS_WALK_VISIT14_20261129 against no earlier look (every cell new)
1 very large pit, many shapes; 2 dry 0.5 m hole; 3 dry 1 m hole; 4 dry 1.5 m hole; 5 dry 2 m hole; 6 dry 4 m hole;
7 dry 8 m hole; 8 dig a hole yourself; 9 0.2 m of water; 10 0.5 m of water; 11 1 m of water; 12 1.5 m of water;
13 2 m of water; 14 5 m of water; 15 dry 1 m hole; 16 1 m in 1 m hole; 17 1 m in 2 m hole; 18 wades in 1 m;
19 0.5 m in 4 m; 20 1 m in 4 m hole; 21 swims in 2 m; 22 six liquids side by side; 23 geyser hot tub;
24 water runs from a pond; 25 crossing slime and water; 26 sluice shut E-W; 27 sluice shut N-S; 28 sluice open;
29 grate gate E-W; 30 grate gate N-S; 31 the moat; 32 lowered north; 33 lowered east; 34 lowered south; 35 lowered west;
36 spikes, dry; 37 spikes in water; 38 ladder, 2 m pit; 39 ladder, 4 m pit; 40 climbing gear; 41 no gear; 42 covered pit;
43 under scrap lid; 44 under plank lid; 45 under frame lid; 46 waist-deep in a trench; 47 chest-deep in a trench;
48 rope, railings on; 49 rope, railings off; 50 timber, railings on; 51 timber, railings off; 52 steel, railings on;
53 steel, railings off; 54 heavy, railings on; 55 heavy, railings off; 56 steel grated bridge; 57 heavy grated bridge;
58 steel jetty east; 59 heavy jetty east; 60 steel, Scrapper; 61 steel, Industrial; 62 steel, Modern;
63 steel, Futuristic; 64 N-S Scrapper; 65 N-S Industrial; 66 N-S Modern; 67 N-S Futuristic; 68 N-S rope; 69 N-S timber;
70 N-S steel; 71 N-S heavy; 72 N-S steel grate; 73 N-S heavy grate; 74 steel jetty N; 75 steel jetty S;
76 heavy jetty N; 77 heavy jetty S; 78 walk under and over a bridge; 79 sprinkler, Futuristic; 80 sprinkler, Industrial;
81 sprinkler, Modern; 82 sprinkler, Scrapper; 83 a hose beside a pipe; 84 light tar under a steel bridge;
85 ladder vs weight  (each line reads "new since your last look"; joined here by ";")
```

`python3 src/RimMandrake/Utils/look_notes.py FlowWorks` (exit 0):

```
Look notes for FlowWorks: no pass of his is pinned (version/pins.json holds none): nothing to list.
```

## Known, not fixed: you need not report these

- **Station 31, the moat.** The bar still reads "playing a colony through a season on the full list". The cut of the
  season words is ruled, but it is not applied to FlowWorks. The commit of the ruling (`0d05feb3ca`) left the four locked
  mods alone, FlowWorks among them. `check_long_play_bars.py` still fails on this bar [measured 12:12 PM PST]. What is
  left for you at 31: open the sluice at the south end and unpause; the moat drains into the 8 m pit and the swimmer
  stands. Save part way, reload, and see that the moat, the swimmer and the water are as they were. No season of play
  and no raid is asked.
- **Raid bars:** none open in this version. Each raid bar moved to the next version (below).
- **Bars moved to the next version:** `inv_irrigation`, `canal_wets_two_squares`, `wetting_is_not_flood`,
  `wetness_probe`, `moat_raid_sequence`, `raiders_fetch_their_fallen`, `inv_raider_fetch_fallen`,
  `raiders_shelter_only_where_they_can_climb_out`, `raiders_break_a_winch_and_escape`: next version. No station shows them.
- **The pit cover that fades over a colonist** is on this map: **43, 44, 45**. Its owed station is no longer owed.
- **The retake of the wet captures** was owed for the 2026-11-25 map (`FLOWWORKS_WALK_MAP_20261125`, 84 stations). This
  save replaces that map. It was staged fresh this morning on a build that holds the water fix, so the old captures are
  not retaken. No zoomed capture of this save was taken or read before you opened it [measured: none on disk].
- **Five steel bridges stored in the Futuristic look** were a fault of the 2026-11-25 map (its stations 52, 53, 70, 78,
  84). This map was built after the fix, so **52, 53, 70, 78, 84** should show the default look. Not read in this save
  [guess ~80%].
- **Scrapper jetties:** the Scrapper art of both jetties is still listed as owed. Scrapper is the default look, so this
  is **58, 59, 74 to 77**.
- **The rope bridge's menu icon** and its blueprint still show the old solid plank deck. That picture is one you kept, so
  only you can replace it. The candidate is
  `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\RopeBridge\out\RM_SuspensionDeck_Rope.png`.
- **Digging in sand, mud and loose snow** is not yet refused on every dig path. At **8**, dig the soil squares.
- **A refused handover** can leave a puddle on a dug square for good.
- **Tide marks on a colonist, surface rings, short circuits under conductive liquid, the look of thin liquid sheets**:
  next version.

## What I noticed first

- **Station 84's sign** gives only the right-click way to light tar. The new Toss a flame button, the fix for your "How
  do you light Tar?", is not on the sign. Use the button. (A polish line, not a ticket.)
- **Station 84 holds a 1 m pool of tar in a pit, not a thin sheet.** The slower fire was made for the thin ground sheet.
  The fire front through tar in a channel or pool was left as it was, on purpose, until a live race showed whether it
  needed the same. The race in visit 14 tested the sheet against grass. If the pool at 84 burns fast, that is the old
  pool front, not a return of the sheet fault.
- **The moat bar's season words** are the one long-play wording still standing on this version (see Known). Your walk
  can decide the moat as the cut sentence reads.
- `build_match.py check --mod FlowWorks` now reads visit 15, which has no Exit block, so it lists all 41 checks as
  unreadable. Visit 14's own reading was 41 count, 0 to run. Your ok stands in for visit 15.
- No colonist lies in water on this map, so the sunk-body fix has no station. Only its live read in visit 14 passed.

Item ids named above, in order: `RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED`,
`RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_PYRELANDS_FLOWWORKS_NEXT` (the moat cut);
`RIMMANDRAKE_ADD_COVER_FADE_STATION_TO_NEXT_FLOWWORKS_LOOK_HE_JUDGES_IT` (cover fade);
`RIMMANDRAKE_RETAKE_WALK_MAP_WET_CAPTURES_FOUR_SHOW_FIXED_FAULT` (wet captures);
`RIMMANDRAKE_RESTAGE_WALK_MAP_STEEL_BRIDGES_FIVE_STATIONS_STILL_FUTURISTIC` (Futuristic steel bridges);
`RIMMANDRAKE_DRAW_SCRAPPER_JETTIES_HEAVY_BRIDGE_IN_HIS_PICKED_MANNER` (Scrapper jetties);
`RIMMANDRAKE_REPLACE_ROPE_BRIDGE_MENU_ICON_HIS_KEEP_HOLDS_OLD_PLANKS` (menu icon);
`RIMMANDRAKE_REFUSE_PITS_IN_LOOSE_GROUND_EVEN_BY_BRIDGE` (loose ground); `REFUSED_HANDOVER_DRAIN_FIX_PUDDLE_OVERSTAYS`
(puddle); `RIMMANDRAKE_ADD_LIQUID_TIDE_MARK_SURFACE_REACTION_AND_BODY_UNDER_SURFACE`,
`RIMMANDRAKE_SHORT_DROWNED_ELECTRONICS_LIKE_RAIN_DOES`, `RIMMANDRAKE_DESIGN_FLUID_THIN_SHEETS_TAR_SHOWED_MISTY_GREY`,
`RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND`, `RIMMANDRAKE_DESIGN_FLOWWORKS_WATER_WAVES_FOR_THE_NEXT_VERSION` (next
version). Not seen on the map (offline and harness work): `RIMMANDRAKE_CLAIM_FLOWWORKS_FOUR_BARS_SELFTESTS_RED_ON_MAIN`,
`RIMMANDRAKE_PROVE_FLOWWORKS_NINE_LIVE_ROWS_OWED_ONE_VISIT`, `RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS`,
`RIMMANDRAKE_FIX_FLOWWORKS_LIVE_SCRIPTS_UNDECLARED_BRIDGE_ARGS`, `RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS`,
`DROWNING_ESCAPE_FIX_READS_DECK_ABOVE`, `RIMMANDRAKE_PASS_WALK_CHECKS_ON_HIS_WORD_MOVE_REFUSES`. His walk 4 card event
`OWNER:1795661493888672544`; his ok today `OWNER:1795978973839072924`.

Sources read: `D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\stage_record.json`,
`D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\in_game\visit_14\SUMMARY.md` (and its `rows.jsonl`,
`strange.jsonl`: 0 open), `D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\look_cells\FLOWWORKS_WALK_VISIT14_20261129.json`,
`D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\walk_brief\walk_4_result.md`,
`D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\walk_brief\station_principles.md`,
`D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\VERSION.json`, `walk_map.py --dry-run` (the station cells),
`git log` on `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks` since 2026-11-25 12:23 PM PST, and the open FlowWorks items.
