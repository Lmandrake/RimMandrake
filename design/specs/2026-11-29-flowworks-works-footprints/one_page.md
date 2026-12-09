# How many cells each FlowWorks works takes

Item: `RIMMANDRAKE_DESIGN_FOUR_WORKS_FOOTPRINTS_BY_USEFULNESS_WITH_HIM`. Written 2026-11-29, 11:40 PM PST, from the defs and
the C# of FlowWorks on origin/main of that hour. Design text only: no def, code or picture changed.

His words (about 11:30 PM PST 2026-11-29): *"We should do some design work to decide how many cells each of these
machines are, based on how useful they are. The pump should be VERY powerful compared to a little 1-cell pump. The Tar
Refinery should almost certainly be around 2x4."*

Folder of the defs below: `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Defs\`. Folder of the C#:
`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Source\`.

> **DECIDED 2026-12-09 (his words: "Go with the recommended values."):** every recommendation below stands, questions 1 to 5 of section 5 included. Goes in FlowWorks 0.2.0.

## The short answer

| works | today | recommended | why |
|---|---|---|---|
| Pumping station | 3 x 2, 4 times one small pump | **3 x 3**, square, **16 times** one small pump (Kludged 8 times), reach 6 | It is the most useful works: it stands on any map with liquid, and moves any liquid. Square: one picture per state, and it never turns wrong on a gravship. |
| Desalination plant | 3 x 2 | **4 x 3**, rotatable | On a map whose water is salt, it is the colony's water. It does the work of about 7 fueled stills (28 cells). |
| Detox works | 3 x 2 | **3 x 3**, square | Only it can clean acid water. It is useful on fewer maps than the other three, so it grows least. |
| Tar refinery | 3 x 2 | **2 x 4**, rotatable (his lean) | Only it turns tar into chemfuel, 60 chemfuel a day with no labour. 2 wide fits along a wall or a tar shore. |

Wrecked, Kludged and Repaired of one works always share one footprint. The game needs that: a Kludged works is built on
the exact cell of its wreck (`PlaceWorker_RM_OverRuin` in `Source\Machinery\RM_LiquidWorksRuins.cs`, line 32), and his
words ask for "the same machine in different states".

## 1. What each works is today

All four works come in three states. **Wrecked** is scattered at map generation, one of each works per map at most,
within 10 cells of its liquid (`Defs\Machinery\RM_LiquidWorksScatter.xml`; it needs the Environmental Hazards kit). The
player builds **Kludged** over the wreck (half rate), then **Repaired** over the Kludged works (full rate). The Mod
Setting `industrialWorksBuildAnywhere` (default off) lets a player build one anywhere.

Shared by every works today (`Defs\Machinery\RM_IndustrialLiquidWorks.xml`, abstract `RM_LiquidWorksRuinBase` and
`RM_LiquidWorksBase`; the pumping station has its own copy in `Defs\Machinery\RM_PumpingStation.xml`):

- footprint 3 x 2 cells, `rotatable` false, picture drawn 3 x 3 over it (`drawSize (3,3)`), one picture per state
  (`Graphic_Single`);
- impassable, fill 0.75;
- Wrecked: 300 HP, no power; Kludged: 80 steel and 3 components, work 4,000; Repaired: 180 steel and 8 components,
  work 8,000; both need Construction 8.
- The power cord comes in at a corner (Gimme Some Slack cord entry `Corners`).

A day is 60,000 ticks. One "level" of liquid is 1,000 L (`Source\RM_Volume.cs`, `LitresPerLevel`). A 2 x 2 tank holds
16,000 L (`RM_Volume.TankCapacity`: 4,000 L a square). A colonist drinks about 2.4 L a day at normal heat
(`Source\Thirst\RM_ThirstMath.cs`: need falls 0.8 a day, a full need is 3 L).

### Pumping station (`Defs\Machinery\RM_PumpingStation.xml`; pump code `Source\LiquidTypes\Building_LiquidPump.cs`)

| state | moves | reach | power | cost |
|---|---|---|---|---|
| Wrecked | nothing | — | — | its ruin holds a part-filled tank of fresh water, salt water or tar beside it (no pump) |
| Kludged | 2 levels a cycle of 250 ticks = 2,000 L a cycle = 480,000 L a day | 4 cells from its footprint | 400 W | 80 steel, 3 components |
| Repaired | 4 levels a cycle = 4,000 L a cycle = 960,000 L a day | 4 cells | 600 W | 180 steel, 8 components |

What it does: draws any liquid from water within reach, or from a hose Intake end, into every tank on its line; or, on
Pour, runs a tank into a dug channel. One port on each side for a hose (`Source\Machinery\RM_PumpPortMath.cs`). On Pour,
each hose Outflow end takes at most one level a cycle (`Building_LiquidPump.cs`, line 113).

### Desalination plant (`Defs\Machinery\RM_IndustrialLiquidWorks.xml`; converter `Source\Machinery\CompLiquidConverter.cs`)

Takes in up to 120,000 L a day at Repaired, 60,000 L at Kludged (`inputLitresPerDay` 120000 x `tierRate`). Power 900 W
in both states. What comes out is the liquid's own table (`Defs\LiquidTypes\LiquidDefs\RM_LiquidDefRegistry.xml`):

| input | rule | Repaired fresh water a day | Kludged |
|---|---|---|---|
| salt water | 600 L in, 400 L out | 80,000 L | 40,000 L |
| brine | 600 L in, 200 L out | 40,000 L | 20,000 L |
| boiling or icy water | 200 L in, 200 L out | 120,000 L | 60,000 L |

Ruin stock: a damaged one-cell pump and a part-filled tank of salt water or brine.

### Detox works (same files)

Takes in up to 80,000 L a day at Repaired, 40,000 L at Kludged. Power 700 W.

| input | rule | Repaired fresh water a day | Kludged |
|---|---|---|---|
| toxic water | 400 L in, 200 L out | 40,000 L | 20,000 L |
| acid water | 600 L in, 200 L out | 26,667 L | 13,333 L |

Ruin stock: a damaged pump and a part-filled tank of toxic or acid water.

### Tar refinery (same files)

Takes in up to 48,000 L of tar a day at Repaired, 24,000 L at Kludged. Power 800 W. Rule: 800 L of tar in, 200 L of
chemfuel out. So 12,000 L of chemfuel a day at Repaired, which is **60 chemfuel** (200 L a chemfuel,
`RM_Liquid_Chemfuel` `litresPerBottle`); 30 at Kludged. Ruin stock: a damaged pump and a part-filled tank of tar.

Every converter rate is multiplied by the Mod Setting `converterRateMultiplier` (default 1, `Source\Machinery\RM_MachinerySettings.cs`).
Every rate, power and cost above is marked PROVISIONAL in its def.

## 2. The small machines, and how many one works replaces

| machine | cells | what it does a day | power or fuel | cost | file |
|---|---|---|---|---|---|
| liquid pump | 1 x 1 | 1 level a cycle = 240,000 L a day, from the 8 touching cells | 150 W | 60 steel, 2 components, work 1,800; research Moisture pump; can be carried | `Defs\LiquidTypes\ThingDefs\RM_LiquidPump.xml` |
| sun-pan still | 2 x 2 | 6,000 L in, only in daylight under open sky (`RM_ConversionMath.SunFactor`): salt water to at most 3,000 L fresh; no brine | none | 40 steel, 20 wood | `Defs\Machinery\RM_LiquidStills.xml` |
| drip filter | 1 x 1 | 4,800 L in: toxic water to 1,600 L fresh; no acid water | none | 30 wood | same |
| fueled still | 2 x 2 | 24,000 L in: salt water to 12,000 L, brine to 6,000 L, toxic water to 8,000 L; no acid water | 12 wood or chemfuel a day | 90 steel, 2 components; research Brewing | same |
| vanilla biofuel refinery (for the tar refinery) | 3 x 2 | 70 wood to 35 chemfuel, 2,000 work a bill, needs a pawn | 170 W | vanilla | `RimWorld\Data\Core\Defs\ThingDefs_Buildings\Buildings_Production.xml`, `RecipeDefs\Recipes_Production.xml` |

The share of a day that the sun-pan works is `UNMEASURED` (it needs sky glow of at least 0.5). The figures below take
the full-day ceiling, so the sun-pan counts are the least.

How many small machines one **Repaired** works replaces today:

- **Pumping station: 4 one-cell pumps** (4 cells, 600 W). Kludged: 2. Per cell it is *weaker* than the small pump: 667 L
  a cycle per cell against 1,000 L. Its only gain is reach 4 instead of the touching cells. This is the gap his words
  name.
- **Desalination plant**, on salt water: 6.7 fueled stills (27 cells and 80 fuel a day), or at least 27 sun-pans
  (107 cells). On brine: 6.7 fueled stills; no sun-pan can.
- **Detox works**, on toxic water: 25 drip filters (25 cells), or 5 fueled stills (20 cells and 60 fuel a day). On acid
  water: no small machine can. The detox works is the only way.
- **Tar refinery**: no small machine refines tar. Its 60 chemfuel a day would take 120 wood and 3,400 pawn work in a
  vanilla biofuel refinery.

One finding that shapes the proposals: by output, each converter works already earns far more than its 6 cells. Even a
Kludged desalination plant makes water for about 16,000 colonists. So the converters do not grow to make more. They grow
to read as industrial machines, and their cost is the space that they take in a base. The pumping station is the one
works whose rate must change, because today it is weaker per cell than the small pump.

## 3. The proposals

Rules for every proposal:

- Wrecked, Kludged and Repaired keep one footprint.
- A non-square works becomes rotatable, with a picture for each facing. A square works may stay fixed-facing with one
  picture a state: `src\RimMandrake\Utils\gravship_rotation_audit.py` classes a square fixed-facing building
  `FIXED_FACING`, fine. Today all 8 Kludged and Repaired works are owed to `GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY`
  because a turned gravship turns their 3 x 2 anyway.
- The converter rates stay as they are (question 5). The pumping station's rate changes, because his words ask for it.

### Pumping station

**Recommended: 3 x 3, square, fixed facing. Repaired 16 levels a cycle (16 times the small pump), Kludged 8; reach 6.**

- Gains: Repaired moves 16,000 L a cycle, which fills a 2 x 2 tank in one cycle and a 100-square, 2 m pond's 400,000 L in
  25 cycles (about 2.5 hours of game time). Per cell it is 1.8 times the small pump, plus reach. A square has its
  centre on a cell, so its four hose ports sit at the middles of its sides (`RM_PumpPortMath.PortCell`). One picture
  per state (3 pictures).
- Costs: 9 cells instead of 6. The ruin needs a 3 x 3 dry site (5 x 5 with its margin) within 10 cells of liquid, so a
  map with only a thin creek finds fewer sites (how many fewer: `UNMEASURED`).
- A limit to know: on Pour, each hose Outflow end takes at most one level a cycle. So 16 times is real on Draw and on
  Pour into dug cells in reach. Through one Outflow hose it is still one level. Whether the hose and the tanks pass
  16,000 L a cycle on Draw is `UNMEASURED`; the live test `northstar\station_reach_live.py` is the place to read it.

Other choices:

- **4 x 4, 32 times** (Kludged 16), reach 8. Gains: a true landmark; drains a pond in a few cycles. Costs: 16 cells, the
  hardest ruin site to find, and a rate that no tank line can take in without many tanks.
- **Keep 3 x 2, 12 times** (Kludged 6). Gains: no new pictures for the footprint, no test moves. Costs: it stays
  non-square, so it still needs four facings (the gravship ticket), and it does not look bigger than it is.

### Desalination plant

**Recommended: 4 x 3, rotatable.**

- Gains: twice today's cells, still well under the 27 cells of the 7 fueled stills it replaces. A long machine reads as
  "banks of membranes and a boiler train" (its own description). Its long sides take an input tank and a product tank.
- Costs: 12 cells. Four facings in three states: 9 pictures if west is east mirrored, 12 if not. A 4 x 3 ruin site
  (6 x 5 with margin) near salt water.

Other choices:

- **4 x 4, square, fixed facing.** Gains: 3 pictures only, no gravship issue, pipes on every side. Costs: 16 cells, a
  big square block in a desert base.
- **Keep 3 x 2, made rotatable.** Gains: no tests move, the four-facing set already drawn on the art sheet
  (`design\concepts\FlowWorks\version\next_version\art_pick_images_2026-11-29.md`) stays usable. Costs: it reads as small
  as a vanilla biofuel refinery.

### Detox works

**Recommended: 3 x 3, square, fixed facing.**

- Gains: 3 more cells than today, for the only machine that cleans acid water. Settling tanks and filter beds sit well
  in a square. 3 pictures only, no gravship issue.
- Costs: 9 cells. A 3 x 3 ruin site near toxic or acid water.

Other choices:

- **Keep 3 x 2, made rotatable.** Gains: smallest change. Costs: four facings to draw anyway.
- **4 x 3, rotatable.** Gains: the same size as the desalination plant. Costs: 12 cells for the works that is useful on
  the fewest maps.

### Tar refinery

**Recommended: 2 x 4, rotatable (his lean).**

- Gains: 8 cells, two more than today. A tall heated column and a cracking train in a line. 2 wide fits along a wall
  or the edge of a tar lake, with tanks on its long sides. It is the colony's chemfuel: 60 a day with no labour, against
  a vanilla 3 x 2 refinery that needs a pawn and wood.
- Costs: four facings in three states (9 or 12 pictures). A 2 x 4 ruin site (4 x 6 with margin) near tar. A 2-cell end
  has room for only one connection.

Other choices:

- **3 x 4, rotatable.** Gains: a bigger column and room for a tank on each end. Costs: 12 cells for 60 chemfuel a day.
- **Keep 3 x 2, made rotatable.** Gains: smallest change. Costs: it is the vanilla refinery's size, against his lean.

## 4. What a change of footprint touches

Paths are under `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\` unless named otherwise.

- **Version.** FlowWorks 0.1.0 is locked, 52 of 56 bars met (`design\concepts\FlowWorks\version\VERSION.json`). A new
  footprint is a Divergent change: it goes in 0.2.0, beside `GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY`, and waits
  for his review of the 0.2.0 scope.
- **Order of work.** Decide the footprints before any works is drawn again. The art proof
  `RIMMANDRAKE_PROVE_ONE_MACHINE_THREE_STATES_ON_TAR_REFINERY` draws the tar refinery; if it draws at 3 x 2 and he picks
  2 x 4, it is drawn twice. The four-facing set on the art sheet of 2026-11-29 was drawn on 3 x 2; for each works whose
  footprint changes, that set is void.
- **Defs.**
  - `Defs\Machinery\RM_IndustrialLiquidWorks.xml`: `<size>` sits on the two shared abstract parents. Different sizes
    for the desalination plant, detox works and tar refinery need the size on each works' own defs (or a parent per
    works). Also `drawSize`, `rotatable` and `graphicClass` (`Graphic_Multi` for a rotatable works) on 9 defs.
  - `Defs\Machinery\RM_PumpingStation.xml`: `<size>` on `RM_PumpingStationBase` and, for the wreck, on
    `RM_PumpingStation_Wrecked` (it inherits 3 x 2 from `RM_LiquidWorksRuinBase`); `drawSize` on 3 defs; and
    `RM_PumpExtension` `levelsPerCycle` and `reach` on Kludged and Repaired.
  - `Defs\Machinery\RM_LiquidWorksScatter.xml`: the validator's `<size>` in each of the 4 GenStepDefs.
- **C#.**
  - `Source\Machinery\RM_LiquidWorksRuins.cs`: `PlaceWorker_RM_OverRuin` checks only that the Position matches
    (line 32). For a rotatable non-square works it must also check the facing, or a Kludged works turned 90 degrees
    over its wreck covers other cells. The scatter validator places every ruin facing north (line 166); that can stay.
    The ruin stock placement reads the def's size and needs no change.
  - `Source\Machinery\UnderCouplerReach.cs`: 8 rows for the pumping station, measured from today's pictures. Measure
    them again on the new pictures.
  - `Source\Machinery\RM_PumpPortMath.cs`, `Source\Machinery\RM_WreckedLinksProof.cs`: read the size from the def. No
    change.
- **Pictures.** `Textures\Things\Building\FlowWorks\Machinery\RM_<Works>_<State>`: 3 states for each works; a rotatable
  works adds `_north`, `_east`, `_south` (and `_west` unless mirrored). The hose port fittings on the pumping station
  pictures (`art_source\TankPorts\port_fittings.py`) are drawn again on the new art.
- **Interaction cell.** None of the four has one today (no `interactionCellOffset`). A pawn only builds, repairs and
  steals stock. No change.
- **Pipe ports.** Converters take pipes on every side. The pumping station has one hose port in the middle of each side;
  a 3 x 3 keeps that cleanly.
- **Gimme Some Slack cord entry.** `Corners` names no size and stays valid on any footprint and facing. The census
  `src\RimMandrake\GimmeSomeSlack\selftest_gss_cord_entry_census.py` runs again because the defs change.
- **A works on an existing save.** A works on a save loads with the new size at its old Position. It can then stand over
  a wall or pipe beside it [guess ~70%: the game does not refuse that overlap on load]. No canonical world save holds a
  works map (`infrastructure\state\CANONICAL_SAVE.md` names none), and all other saves are disposable, so the cost is a
  rebuilt walk savegame, not a migration.
- **Tests that read a footprint.**
  - `northstar\station_reach_live.py`: a 3 x 2 station at (4, 4), its tank touching the east end at (6, 4). New cells.
  - `northstar\station_port_live.py`: the east-side port of a 3 x 2 station. New port cell.
  - `review_map.py` (line 878): the four wrecks in one row at x 1, 5, 9, 13, a 4-cell pitch. Any works wider than 3
    overlaps the next one. New pitch.
  - `northstar\scenarios\c06_tar_seep.py` (line 21): three refinery states at x 3, 9, 15. A 2 x 4 fits that pitch.
  - `northstar\scenarios\c04_wet_quarry.py` (line 36): the wrecked station at (36, 37) on the quarry rim. A 3 x 3 may
    reach the pit edge: look at it again.
  - `northstar\extensions.py` chain `machinery_found_works`: a build check of the Kludged desalination plant on a 1 x 1
    rect. Whether `jawa/build_check` reads the def's size there is `UNMEASURED`.
  - `selftest_pump_station_ports.py` and `selftest_pump_station_ports_compiled.py` (rows `PY_PUMP_STATION_PORTS`,
    `T_PUMP_STATION_PORTS_COMPILED_OFFLINE` in `design\concepts\FlowWorks\version\test_table.md`): their fixture is a
    3 x 2; the port rule is general. They stay valid; a 3 x 3 case is the one to add.
  - `src\RimMandrake\Utils\gravship_rotation_owed.json` and `gravship_rotation_audit.py --check`: each works leaves the
    owed list when it is square or when its facings are drawn.
  - `selftest_wrecked_links_draw_in.py`: reads tags, not size. No change.

## 5. The questions that are his

1. **How powerful is the pumping station?** Recommended: 3 x 3, Repaired 16 times the one-cell pump, Kludged 8 times,
   reach 6. Other answers: 4 x 4 at 32 times (16 cells, a rate no small tank line can take), or 3 x 2 at 12 times (no new
   footprint, still four facings to draw).
2. **Is the tar refinery 2 x 4?** Recommended: yes, rotatable. Other answers: 3 x 4 (12 cells, a tank on each end), or
   keep 3 x 2. The art proof run should wait for this answer.
3. **How big is the desalination plant?** Recommended: 4 x 3, rotatable (9 to 12 pictures). Other answers: 4 x 4 square
   (3 pictures, 16 cells), or keep 3 x 2 made rotatable (the drawn facing set stays usable).
4. **How big is the detox works?** Recommended: 3 x 3, square (3 pictures). Other answers: keep 3 x 2 made rotatable,
   or 4 x 3 rotatable (12 cells for the least-used works).
5. **Do the converter rates grow with the cells?** Recommended: no. The rates already dwarf a colony's need (a Kludged
   desalination plant waters about 16,000 colonists). A bigger works is about how it reads and where it fits, not more
   output. If yes: each rate is retuned in 0.2.0, and the scenes that read a converter's output read again.

## Not in this page

- A wreck scattered in a random facing (today every ruin faces north).
- A load-time check that moves or flags a works whose new footprint overlaps another building on an old save.
- The water that sprinklers, canals and moats use a day, which is the real demand on a desalination plant
  (`Defs\Sprinklers\` was not read).
- Nit: the header comment of `Defs\Machinery\RM_LiquidWorksScatter.xml` says the validator takes the "3x2 (+1 margin)
  footprint"; it takes the `<size>` of each GenStepDef, which today is 3 x 2. True today; it goes stale with the change.
