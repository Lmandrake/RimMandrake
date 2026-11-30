# Pipes at pits, the buried pipe, the liquid intake and the pump: the offline study (2026-11-30)

Item `RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP`. Written 2026-11-30 from 7:17 AM PST by a detached BENCH
helper on the Conductor's brief. Design and his words: `fountain_design_2026-11-30.md` beside this file. No C#, no def, no
game run. Everything here is Python in `src/RimMandrake/FlowWorks/model/pipes_at_pits/`.

His fear, in his words: *"I need some design discussion with you on the feasibility of this, to keep it from getting so
complex we end up in another nightmare dev loop for pipes alone: that's not desired."*

## The answer in five lines

- **One height function covers the whole space.** `p = max(d, B)` (dug depth, bury depth), drawn from line segments over
  the pit picture that ships today. The sweep found **0 failures** of its invariants over 3,200 straight crossings, 19,200
  liquid reads, 3,000 random grids with random nets and 9,516 digs. It took five rule fixes to get there; each is below.
- **Where the picture is weak, a rule is named:** a climb out to the south is nearly invisible (the pit draws that wall as
  a thin lining); a pipe under an opaque liquid or in the earth shows only in a pipe overlay; at 20 m the climb looks like
  2.5 m (the wall picture saturates) and only the floor's shade tells the depth.
- **One pump anywhere is enough today, by about 800 times.** A basic pump lifts 10,000 L an hour; a sprinkler head asks
  12.5 L an hour; the only pressure is a yes/no "a working pump is on the net" (file and line below). His belief is correct.
- **Recommendation:** pipe follows the ground with a span over gaps of 1-2 cells; the buried pipe is the same function;
  the intake is a fixed Intake port that a pump draws through, limited by the pump's lift; the pump becomes a rate (the
  Conductor's proposal, kept, with three simplifications) plus a lift depth.
- **The C# would need 24 cases** (11 pure geometry branches, 8 game adapters, 4 pump, 1 intake). One of them carries the
  real risk of a loop: printing the pipe as a styled ribbon where it meets today's atlas at the rim. It needs one look in
  the game.

## What the code does today (read 2026-11-30)

Paths are under `src/RimMandrake/FlowWorks/` unless stated.

**The pipe and the pipe net.**
- `RM_UniversalPipe` is one def drawn from a linked atlas (`Defs/Machinery/RM_LiquidLogistics.xml:23-40`: `Graphic_Single`
  atlas, `linkFlags Custom3`, altitude `FloorEmplacement`). Work to build 60 (`:54`). Four looks through the style picker
  (`Source/Machinery/PipeLook.cs:21`).
- A pipe net is a graph: pipes join cardinally, fittings and machines 8-way (`Source/Machinery/RM_LineLook.cs:43-60`).
  A pump, converter, adapter, reactor, sprinkler head and bath bench are a Machine on it; a tank is a Tank
  (`Source/Machinery/RM_LiquidNet.cs:117-140`). Nothing in the net reads depth or route length.
- The ruled design of 2026-10-20 (`design/RimMandrake/flowworks_pipes_across_pits_design_2026-10-20.md` P2, P4) is built:
  rigid pipe is **refused on any dug cell** (`Source/Machinery/RM_LineCrossingMath.cs:73-95`, row `Excavated`), and a
  committed dig **destroys** a rigid pipe on the cell (`Source/Machinery/RM_LineDigBreakMath.cs:14`, message `:59`).
  This conflicts with his four lines of today; see the first question at the end.

**The pipe span and the bridge cable.**
- A pipe pole span is Gimme Some Slack's aerial line of kind Pipe: a parabola sampled about every 0.5 cell
  (`src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMath.cs:150`, `SpanCurve`), cached as a ribbon mesh
  (`src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_MapComponent_Aerial.cs:1049-1096`). It is already drawn from line
  segments. Pipe numbers: max span 12 cells, sag 2 %, girth 0.14 cell (`Source/Machinery/RM_PipePoleMath.cs:13,17,21`).
  A pipe span has a material per pipe look (`src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMaterials.cs:157-165`).
- A suspension bridge's cables are drawn by the deck art from straight segments: `RM_DeckArt.Run`
  (`Source/Pits/Suspension/RM_DeckArt.cs:661`) prints one textured segment from a point to a point, each end lifted on
  screen by its own height, tiled along its length as rotated `Printer_Plane.PrintPlane` quads (`:686`), with a shadow
  mode. This is the printer the pipe's segments need: the same call, the pipe-span material, and (because it prints
  through `PrintPlane`) the submerge split applies to it as it does to every print on a dug cell.

**A dug cell.**
- Each cell holds a dug depth in notches (0.5 m) in a byte grid (`Source/RM_MapComponent_Excavation.cs:50`,
  `ExcavatedDepthAt` `:354`) and its liquid in decilitres (`WaterDlAt` `:1534`; surface in metres `:1546`). A pit is a
  depth on this grid, not a building (`infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md`;
  `design/RimMandrake/standing_rulings.md` §A pit is a SUPERDEEP cell). The absolute "pit" is 4 notches (2 m); the
  deepest dig is 40 notches (20 m) (`Source/RM_DigDepthMath.cs:28,41`). One notch of one cell is 1,000 L
  (`Source/RM_Volume.cs:43`).
- The pit picture draws, inside the deeper cell, a north face (at most 0.62 cell), side faces (at most 0.29 cell) and a
  thin south lining (at most 0.08 cell) (`Source/RM_WallFaceMath.cs:26,29,48`). Its offline twin is `model/pitdraw.py`;
  this study reads its tables from the C# file, so the two cannot drift.
- Anything lying on a dug floor is drawn under the liquid's sheet by one law (`Source/Superdeep/RM_SubmergeDraw.cs`,
  summary; twin `model/underliquid.py`). An opaque liquid hides it.

**The pump.**
- A pump is a **world mover**: each cycle of 250 ticks it lifts up to `levelsPerCycle` notches from a wet cell in its
  reach, or at an Intake hose end on its net, into the net's tanks (`Source/LiquidTypes/Building_LiquidPump.cs:95-140`
  `Tick`; sources `:203-232`). Small pump: 1 notch, reach 1.5 (the extension's defaults, `:12-16`; the def
  `Defs/LiquidTypes/ThingDefs/RM_LiquidPump.xml` sets none). Kludged station: 2, reach 4; repaired: 4, reach 4
  (`Defs/Machinery/RM_PumpingStation.xml:97-100,138-141`). One notch a cycle is 10,000 L an hour.
- A pump needs a tank (or an Outflow end) to put its lift in. It has no depth limit.
- Fixtures draw from the **tanks**, not from pumps. A sprinkler head pays 0.5 L per square per hour, 25 squares
  (`Source/Sprinklers/RM_SprinklerKernel.cs:43,49-53`).
- **Pressure is a yes/no:** a sprinkler sprays only if a working pump is a machine anywhere on its net component
  (`Source/Sprinklers/RM_Sprinkle.cs:33-45`; `Source/Sprinklers/RM_SprinklerKernel.cs:70`). Gravity levelling between two
  bodies stops while a working pump is on the net (`Source/Machinery/RM_Levelling.cs:309,418-428`).
- **What one pump adds:** the yes, plus 10,000 L an hour into tanks. **What a second pump adds:** nothing to the yes; its
  own lift into tanks (from its own reach). **Is one pump anywhere enough for every fixture?** Yes, today: one basic pump
  carries about 800 sprinkler heads, and tanks hold 16 kL (2x2) to 64 kL (tall) (`Defs/Machinery/RM_LiquidLogistics.xml:177`).
  His belief is measured true.

## Part 1: the height function

**The law** (`model/pipes_at_pits/heightfn.py`, its docstring is the full text):
- **height:** `p(cell) = max(d, B)`. `d` = dug depth (0 = ground), `B` = bury depth (0 = surface pipe). Seen when `d >= B`.
- **span:** a straight run of 1 to `SPAN_MAX` = 2 dug cells between two ground cells, crossed by a surface pipe with no
  turn or junction inside, is crossed level by one segment, the pipe span that exists (same sag and material). Every other
  dug cell is followed. The width alone decides (his frame); not the depth, not the liquid.
- **line:** on a seen floor cell the pipe runs through the middle of the floor that the pit picture leaves visible:
  between the side faces, below the north face and the north corner pieces, above the south lining. Read **dry**, so a
  change of liquid level never moves the pipe and never re-meshes it.
- **step:** between two cells at different heights, the pipe meets the shared edge on one line (the deeper cell's line,
  clamped into the floor band that both cells leave visible); then a **riser** crosses the deeper cell's wall art on that
  edge. The riser is the climb. Elbow marks sit at both ends of the riser.
- **liquid:** a seen pipe under liquid is a thing lying on the floor, drawn by the shipped submerge law.
- **drawn:** in the picture, a pipe in a pit is darkened half as much as the floor under it.

**The sweep** (`model/pipes_at_pits/sweep.py`): gap width 1-8, dug depth 1-40 notches (0.5-20 m), the pit's length along
the gap 1-6, east-west and north-south and both mirror senses, bury depth 0-4, liquid dry to brim in a clear and an opaque
liquid; then 3,000 random grids of 1-4 pits of random depth with random nets (turns, junctions, ends, buried parts), each
dug and filled again at a random pipe cell to four depths. Invariants, each checked on every layout:
- every step between two pipe cells at different heights has exactly one riser;
- no seen floor run lies on wall art (a face, a corner piece, the lining), by true distance against half the girth;
- no piece ends in the air (each end meets a piece, a joint, a collar or a cap);
- a seen piece meets a hidden one only at a collar;
- every seen floor cell has room for the pipe (worst: 0.42 x 0.30 cell; the pipe is 0.14);
- every pipe cell draws something (a piece through it, or a mark in it);
- the same inputs give the same pieces; the east-west mirror gives the mirrored pieces;
- a fill after a dig gives back the first picture exactly.
Result: **0 problems** (27 region scenes after the outside reading added three). Redraw after a dig: the pieces that change lie within **3 cells** (Chebyshev) of the dug cell
(`SPAN_MAX + 1`, from a span that starts or ends).

**Five rules the sweep forced** (each was a real fault before its fix; the false theories stay here):
1. A pipe in a pit shaded like the floor vanishes on a 4 m floor (first picture). Now darkened half as much.
2. A pipe on a floor that dives into a buried pipe under a cell dug less deep went over its own wall. Now it dives at the
   foot of that wall, with a collar there.
3. A jog on the shallower side of a step could climb onto that cell's own north face. Now the step's line is clamped into
   the band of floor both cells leave visible.
4. A buried pipe meeting a floor dug exactly to its bury depth had its collar half-way along. Now the collar is at the
   wall's foot, where it leaves the earth.
5. A span over a brim-full gap drew under the liquid. In the game the span is the aerial mesh, above the sheet; the
   picture now follows that.

**The region table.** Pictures are in the folder `D:\Luke\dev\RimMandrake\design\concepts\FlowWorks\version\next_version\pipes_at_pits_2026-11-30\`:
`<region>_x1.png` at 32 px a cell (a cell at RimWorld's default zoom on a 1080p screen is about 30-40 px [guess ~70%]),
`<region>_x4.png` at 128 px, `_overlay_x4.png` where a pipe is hidden, `dig_under_after_x4.png` for the dig. Every picture
was looked at before it went on this page.

| region | the rule | what is drawn | what may be placed | what the player reads | pictures |
|---|---|---|---|---|---|
| `flat` | Ground everywhere: p = 0. One flat segment per straight run; a turn is a vertex. | Today's pipe, unchanged. | Allowed (today). | A pipe on the ground. | `flat_x1.png`, `flat_x4.png` |
| `span` | A straight gap of 1..2 dug cells between two ground cells, surface pipe, no turn or junction or deck inside: ONE level segment bank to bank (the pipe span that exists, 2 % sag), with its shadow on the floor. | The span segment and its shadow; nothing on the floor. | Allowed on the gap cells (the pipe stands on the banks). | The pipe crosses the gap without going down. | `span_x1.png`, `span_x4.png` |
| `follow_shallow` | A gap wider than the span, or with a turn or junction in it: p = d, the pipe lies on the floor; a riser at each wall. At 0.5-1 m the risers are short: the angle down and up. | Run on the ground, a short riser over the side face (east-west) or the north face (north-south), a run on the floor, darkened half as much as the floor, a riser back up. | Allowed on every dug cell that holds no deck or cover. | The pipe dips through the canal and comes up the other side. | `follow_shallow_x1.png`, `follow_shallow_x4.png` |
| `follow_deep` | The same rule at any depth: the riser is drawn over the wall art that the pit already draws (the north face is at most 0.62 of a cell, a side face 0.29). The climb is the face, not a length in metres. | Riser over the side face (east-west) or down the north face (north-south); the climb out to the south is behind the south lining (0.045-0.08 cell) and reads only by its elbow and the change of shade. | Allowed. | The pipe climbs down the wall, runs on the floor, and climbs out. | `follow_deep_x1.png`, `follow_deep_x4.png` |
| `floor_north_wall` | A floor run in a cell whose north side is a wall: the line runs through the middle of the visible floor, below the north face, never on the face. Where the line changes, a jog (a short diagonal) on the shallower side. | Run on the floor below the face; jogs at the ends. | Allowed. | A pipe along the foot of the far wall, not painted on the wall. | `floor_north_wall_x1.png`, `floor_north_wall_x4.png` |
| `floor_side_wall` | A floor run along a west or east wall: the line runs between the side faces. | Run inside the side face. | Allowed. | A pipe along the foot of a side wall. | `floor_side_wall_x1.png`, `floor_side_wall_x4.png` |
| `convex_corner` | A floor run past a convex corner (a shallower block poking into the pit): the corner piece counts as a north feature, so the line below a block and below its corner piece is one straight line; a jog where it ends. | Run below the corner piece, jog after it. | Allowed. | The pipe skirts the corner. | `convex_corner_x1.png`, `convex_corner_x4.png` |
| `corner_floor` | A turn on the floor: a vertex at the floor cell's line point. | Run, turn, run. | Allowed. | A bend in the pit. | `corner_floor_x1.png`, `corner_floor_x4.png` |
| `corner_bank` | A turn on the bank, then down into the pit: the turn is on the ground; the riser is on the wall it meets. | Run, turn on the ground, riser down the north face. | Allowed. | The pipe turns at the edge and goes in. | `corner_bank_x1.png`, `corner_bank_x4.png` |
| `junction_floor` | A junction on the floor: a joint at the line point; each branch follows its own cells. | Three runs and a joint. | Allowed. | A tee in the pit. | `junction_floor_x1.png`, `junction_floor_x4.png` |
| `junction_gap` | A junction inside a gap narrow enough to span: no span (a span has no joint in the air); the whole gap is followed. | The follow picture, with the tee on the floor. | Allowed. | Joining a pipe in the gap pulls the run down to the floor. | `junction_gap_x1.png`, `junction_gap_x4.png` |
| `end_in_pit` | A pipe that ends in the pit: a cap at the floor cell's line point. | Riser, run, cap. | Allowed. | A pipe that stops in the pit (an outlet, a fixture). | `end_in_pit_x1.png`, `end_in_pit_x4.png` |
| `rim` | A pipe on the ground around a pit: p = 0; the pit draws its art inside its own cells, so nothing touches the pipe. | Flat runs. | Allowed. | A pipe along the edge. | `rim_x1.png`, `rim_x4.png` |
| `stepped` | A step between two floors: the same riser rule between two dug cells. | Riser over the deeper floor's wall art. | Allowed. | The pipe steps down a stepped pit. | `stepped_x1.png`, `stepped_x4.png` |
| `under_clear` | Liquid over the pipe: the pipe is a thing lying on the floor, drawn under the liquid's sheet by the shipped law (RM_SubmergeDraw: tinted by depth in a clear liquid). The pipe's line does not move with the level. | Pipe under a blue sheet; the riser parts above the line drawn over it. | Allowed. | A pipe on the bottom of a pool. | `under_clear_x1.png`, `under_clear_x4.png` |
| `under_opaque` | Opaque liquid (tar, oil) over the pipe: the sheet hides it (the shipped law); the pipe overlay shows it. The risers above the line stay drawn, so the player sees where it goes in and comes out. | Map: the risers down to the line; the floor run hidden. Overlay: the whole run. | Allowed. | The pipe dives into the tar; the overlay shows its route. | `under_opaque_x1.png`, `under_opaque_x4.png`, `under_opaque_overlay_x4.png` |
| `span_over_liquid` | A span over a full gap: the span is at ground height, never under the liquid. | Span over the sheet. | Allowed. | A pipe across a brim-full ditch. | `span_over_liquid_x1.png`, `span_over_liquid_x4.png` |
| `deck_refused` | A dug cell holds a pipe or a deck or cover, never both (nothing stands under a deck; a cover carries nothing): the later one is refused. Cross a decked pit on pipe poles. | The blueprint refused, with its reason. | Refused on the decked cells (the pipe may end on the bank). | The refusal names pipe poles. | `deck_refused_x1.png`, `deck_refused_x4.png` |
| `dig_under` | A pit dug under a pipe that exists, then filled in again: the function is read again from the new depths; no migration, no break. Only the pipe cells near the change are re-meshed (radius measured by the sweep). | Before: flat. After the dig: the follow (or span) picture. After the fill: flat again. | The pipe stays. (Today the dig breaks it: RM_LineDigBreakMath.cs:14. The owner rules which stands.) | Digging under a pipe lowers it into the pit; filling the pit lifts it back. | `dig_under_x1.png`, `dig_under_x4.png`, `dig_under_after_x4.png` |
| `buried_hidden` | A buried pipe (bury depth B, proposed 2 notches = 1 m) under ground: p = B > d, hidden. Where it meets a surface pipe, a dive collar on the shared edge (vanilla's hidden conduit pattern: not drawn on the map). | Map: the surface pipe, a collar at each end of the buried run. Overlay: the whole run. | Allowed where the ground can be dug (the canal's own rule); refused on a deck or cover. | The pipe dives into the ground and comes up again. | `buried_hidden_x1.png`, `buried_hidden_x4.png`, `buried_hidden_overlay_x4.png` |
| `buried_under_canal` | A buried pipe under a canal shallower than B: p = B > d, still hidden; nothing changes on the map. | Map: collars only. Overlay: the run. | Allowed. | The buried pipe passes under the canal. | `buried_under_canal_x1.png`, `buried_under_canal_x4.png`, `buried_under_canal_overlay_x4.png` |
| `buried_exposed` | A pit dug deeper than a buried pipe: inside the pit p = d (the pipe lies exposed on the floor); it leaves the earth on the wall at depth B, with a collar there, and climbs down the rest of the wall. | Collar on the wall face at B, riser below it, run on the floor. | Allowed (re-read; nothing breaks). | Digging uncovered the buried pipe; it sticks out of the wall. | `buried_exposed_x1.png`, `buried_exposed_x4.png`, `buried_exposed_overlay_x4.png` |
| `deep_narrow` | A gap wider than 2 at 20 m: followed. The picture is the same as at 2.5 m (the face saturates); the floor shade tells the depth. A player who wants it level builds pipe poles. | As follow_deep, darker floor. | Allowed. | The pipe goes all the way down and back. | `deep_narrow_x1.png`, `deep_narrow_x4.png` |
| `lone_cell` | A pipe cell with no pipe neighbour (alone on a floor or on the ground): a short capped stub through its line point (today's centre stub). | A capped stub. | Allowed. | A single pipe piece. | `lone_cell_x1.png`, `lone_cell_x4.png` |
| `fitted_gap` | A gap cell that a machine or fitting joins (8-way, from the bank): never spanned; followed, so the joint is on the floor, not in the air. | The follow picture. | Allowed. | A machine joined in the gap pulls the run down. | `fitted_gap_x1.png`, `fitted_gap_x4.png` |
| `natural_water` | Natural water (a lake, a river, the sea) is not a dug cell: the function reads it as ground, as the pit picture does. Placement stays today's: vanilla's terrain affordance decides (deep water carries none, so nothing stands on it; shallow water as today). | Today's pipe where it may stand. | As today (vanilla affordance). | A pipe on a shallow ford, as today. | `natural_water_x1.png`, `natural_water_x4.png` |
| `trench_lengthwise` | A pipe along a 1-wide trench: the line between both side faces (the visible floor is 0.42 cell wide at the deepest; the pipe is 0.14). | Run in the trench. | Allowed. | A pipe laid in a trench. | `trench_lengthwise_x1.png`, `trench_lengthwise_x4.png` |

**Rules with no picture of their own** (they decide play, not the look):
- A riser is not a ladder. A pipe on a wall changes no climb, no path cost and no room. A pit keeps its prisoners.
- The route never changes the flow (settled). The net stays the graph it is today; no piece above enters it.

**Where the function gives a bad picture or none, and the rule there:**

| region | the fault | the rule |
|---|---|---|
| climb out to the south (`riser_south`) | the pit draws its south wall as a lining of 0.045-0.08 cell, so the climb is nearly invisible | accept: the elbow mark and the change of shade show it; the pit itself shows that wall the same way |
| deep floor (`follow_deep`) | a pipe shaded like a 4 m floor vanished | darken the pipe half as much as the floor |
| 20 m against 2.5 m (`deep_narrow`) | the wall picture saturates at 2.5 m, so the climb looks the same | accept: the floor shade tells depth, as it does for the pit |
| opaque liquid (`under_opaque`) | the sheet hides the pipe | the pipe overlay; the risers above the line stay drawn |
| deep clear liquid (`under_clear`) | 2 m of water hides about 69 % of the pipe (the shipped law) | accept: that is what water does; the overlay shows the route |
| buried (`buried_*`) | hidden by design | collars where it dives or comes out; the overlay |
| decked or covered pit (`deck_refused`) | a pipe under a deck breaks "nothing stands under a deck" | refuse; pipe poles cross it |

## Part 2: the buried pipe

- **The same function.** `p = max(d, B)` with `B` = 2 notches (1 m) [a choice; tuning, not a bar]. Hidden while `d < B`.
  One bury depth per def; the player does not pick it per cell.
- **The dive picture:** where a surface pipe meets a buried one, a collar on the shared edge (a ring and a small mound).
  Where a dug pit reaches below `B`, the pipe comes out of the wall at `B` with a collar, climbs down the rest of the wall
  and runs on the floor (`buried_exposed`). Where a floor pipe meets a buried pipe under a cell dug less deep, it dives at
  the foot of its own wall.
- **How the player sees it:** vanilla's hidden conduit is the pattern (measured in RimSage, `HiddenConduit`: colour alpha 0,
  not targetable, not damageable by attacks, work 280 against 35 for the plain conduit, 2 steel against 1). The map shows
  only the collars; a **pipe overlay** shows the whole run while a pipe designator or a pipe is selected. No pipe overlay
  exists in FlowWorks today (searched: no overlay section layer under `Source/Machinery/`); it is one new adapter.
- **Labour against a surface pipe:** recommendation: the buried pipe's work to build = the surface pipe's 60 plus the dig
  of a pipe trench, a quarter cell wide, `B` notches deep: `60 + 0.25 x 2 x 3,200 = 1,660`, about 28 times a surface pipe
  (vanilla's hidden conduit is 8 times). He asked for "much more expensive"; the number comes from the dig's own
  `WorkPerNotch` (`Source/RM_DigDepthMath.cs:44`), so it moves with the dig's tuning [a choice; tuning, not a bar].
- **Placement:** where a canal may be designated (the dig's own ground rule), never on a deck or cover.
- **A pit dug deeper than the pipe:** the pipe is exposed and drawn on the wall and floor; nothing breaks
  (`buried_exposed`). A fill buries it again.
- **Recommendation:** build it, after the surface pipe at pits. It adds two geometry branches (dive, emerge), a def and
  the overlay; the overlay also serves the pipe under tar.

## Part 3: the liquid intake in a deep pool

His words: *"liquid intakes for deep pools a structure that can be built, so pipes can simply 'draw from' large deep
bodies. It would be designed to be buildable in deep liquid and provide a source for the network that pipes can connect
to."*

- **What exists:** a hose's Intake end already is a source for every pump on its net: a pump draws from the cell under or
  beside each Intake end, after its own reach (`Source/LiquidTypes/Building_LiquidPump.cs:203-232`), through the same
  exact draw (a dug cell's decilitres, a natural body's stock). The intake is **a fixed Intake port**: zero new draw code.
- **Does it lift by itself or need a pump?** Recommendation: **it needs a pump on its net.** A self-lifting intake is a
  second source of pressure and a second rate, which the pump model below already gives; it would reopen "pressure from
  height". The pump's lift (Part 4) is what makes a deep intake need a larger pump.
- **How deep is deep?** Recommendation: **no threshold.** It may stand on any cell that a pump can draw (a dug cell
  holding liquid, or a natural water cell). A depth threshold is a number that guards no danger. Measured: vanilla deep
  water carries **no terrain affordance at all** (RimSage, `Defs/Core/TerrainDefs/Terrain_Water.xml:41`, `WaterDeepBase`;
  `WaterDeep` lists none), so nothing, not even a heavy bridge, stands on it. The intake needs its own placement rule:
  a liquid cell that a pump can draw **and that touches a cell a pawn can stand on** (the builder works from there).
- **What happens when the level falls below it?** Recommendation: its mouth is at the floor of its cell, so it draws to
  the last decilitre (the pump's own rule, `POND_PUMP_FIX_LAST_DROP_COUNTS`). What stops it first is the pump's **lift**:
  as the level falls, the surface goes deeper; a pump whose lift is shallower than the surface stops with the readout "too
  deep for this pump". That is the reason for a larger pump at a deep pit, in the picture the player already sees.
- **How a pipe reaches it across deep liquid:** recommendation: the intake joins a pipe on any touching cell, 8-way, as a
  fitting does (`Source/Machinery/RM_PipePoles.cs:95-96` is the same rule for a pole). It stands at the edge of the deep
  liquid, not far out. Farther out is a later choice: the intake as a pipe-pole anchor (the span that exists), refused for
  now because it adds a second placement path and a second build job.
- **Check (from `README.md` beside this file):** a pool, an intake, a pipe and a tank: the tank fills and the pool's level
  falls by the same volume. The draw is the pump's, so this is the pump's existing ledger.

## Part 4: the pump

`model/pipes_at_pits/pumps.py`. Three models, each a pure step of one cycle:
- **today:** tanks feed fixtures with no limit, all or nothing per pulse; pumps fill tanks at their rate; a fixture runs
  only if any pump works; no lift limit.
- **rate** (the Conductor's proposal): the net delivers at most the sum of its working pumps' rates a cycle, shared among
  the fixtures in proportion to what each asks; the world is drawn first, tanks make up a shortfall, rate left over fills
  tanks. A pump draws from no source whose surface is deeper than its lift.
- **head** (the other answer): a tank is the pressure, like a water tower. Fixtures draw from tanks with no pump; pumps
  only lift into tanks, at their rate, from no deeper than their lift.

Pump classes for the model [a choice; tuning, not a bar]: small 2,500 L/h, lift 4 m; basic 10,000 L/h (today's rate),
lift 8 m; large 40,000 L/h (today's repaired station), lift 20 m. A sprinkler head 12.5 L/h (ruled). A fountain jet
3,600 L/h (1 L/s) [guess: the fountain is not designed yet]. Every net has a 4 kL tank unless it says otherwise.
Share delivered in the first hour / the last hour of a day:

| network | today | rate (the Conductor's) | head (the other answer) |
|---|---|---|---|
| small pump, 4 sprinklers | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| basic pump, 900 sprinklers | 1.00 / 0.89 | 0.89 / 0.89 | 1.00 / 0.89 |
| small pump, 1 fountain | 1.00 / 0.70 (126 flips) | 0.69 / 0.69 | 1.00 / 0.69 |
| basic pump, 1 fountain | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| basic pump, 3 fountains | 1.00 / 0.93 | 0.93 / 0.93 | 1.00 / 0.93 |
| 3 basic pumps, 3 fountains | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| large pump, 3 fountains | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| basic pump, 3 fountains, 64 kL tank | 1.00 / 1.00 | 0.93 / 0.93 | 1.00 / 1.00 |
| basic pump, 1 fountain, no tank | 0.00 / 0.00 | 1.00 / 1.00 | 0.00 / 0.00 |
| basic pump at a 12 m pit, 1 fountain | 1.00 / 1.00 | 1.00 / 0.00 | 1.00 / 0.00 |
| large pump at a 12 m pit, 1 fountain | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| basic + large at a 12 m pit, 3 fountains | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |

What the player sees in each:
- **today:** a fountain fed by too small a pump goes **on and off every cycle** (126 flips in a day): the draw is all or
  nothing. The jet cannot be a gauge. Pumps never matter while a tank holds liquid; a deep pit costs nothing.
- **rate:** the jet stands at its share (0.69, 0.93) at once and stays there; a second pump or a larger one raises it to
  full; a basic pump at a 12 m pit stops when its tank is empty, a large one does not. Pumps matter at every moment, even
  with a full 64 kL tank.
- **head:** the jet is full until the tank empties, then falls to the pump's share; pumps matter only as refill over hours
  and at depth. A big tank hides a small pump for a day.

The model's own checks pass (`pumps.py`): volume conserved under rate; a second pump raises the share; a pump draws
nothing from below its lift; no flicker under rate.

**Where the rate model breaks or opens a loop, and the simplification for each:**
- **The sharing rule.** Proportional sharing needs every ask of a cycle before any draw: a two-phase step. FlowWorks
  already has one per-component step per pump cycle (`Source/Machinery/RM_LiquidNet.cs:858`, `SettleTick`). Put the
  whole transaction there, in this order: the pumps lift into tanks; the budget is the sum of the working pumps' rates;
  whole pulses that are due (a sprinkler's hourly pulse, 125 dL) are served first, by a stable order; the continuous asks
  (a fountain) share the rest in proportion, each ask first capped by its own liquid's stock; integer decilitres, the
  remainder by largest fraction and then by a stable order; exactly the total given is debited. Modelled as
  `settle_recommended` in `pumps.py`: volume conserved to the decilitre; a sprinkler beside a fountain that takes the
  whole budget misses no pulse; three fountains sharing 1,000 L get 0.926 each; an oil fountain on a net with no oil
  takes no budget from the water fountain beside it.
- **Tanks.** Keep today's role: a pump fills tanks; fixtures draw from tanks; the budget caps only how much leaves the
  tanks to fixtures a cycle. The pump's lift and its push are one number used twice; the player cannot see the
  difference in a steady state, and it removes the coupling of lift and push. A net with no tank stays dead, as today.
- **Two liquids on one net.** One budget per net component, shared by ask across liquids, each ask first capped by its
  liquid's stock. No pump per liquid, no per-liquid budget (each would be a new loop).
- **Lift.** One comparison in the pump's source test: the source's surface depth (`WaterSurfaceMetresAt`, a natural
  body's surface) against the pump's lift. A readout says "too deep". No derating curve.
- **The numbers.** The model shows the reason exists only when fixtures ask on the scale of a pump. Sprinklers never
  will (800 heads a pump). A fountain at about 1 L/s does. The tuning of the fountain's ask and the pump classes is the
  Conductor's call, not a bar.

**The other answer for comparison** is the head model. It is smaller (delete the yes/no gate, add the lift test) and it
needs no sharing rule. It gives a weaker reason: a big tank hides a small pump, and the fountain is a gauge of the tank,
not of the pumps.

**Recommendation: the rate model**, with the four simplifications above. It is the only one of the three in which "more
or larger pumps" changes what the player sees at once, and in which the fountain's jet is a gauge of the pumps, which he
said he loves (*"a dynamic measure of the pressure/flow in your pipes"*). The lift gives the larger pump its place at a
deep pit and at the intake.

## The count of cases the C# would need

**24 cases.** Each geometry case is a branch of `heightfn.py` and ports as a Verse-free file with this sweep as its
golden table.

Pure geometry (11):
1. the height and seen test, `p = max(d, B)`;
2. the line point and band of a cell (the shipped wall-art tables, the corner pieces included);
3. a run between cells of one height (straight, or meeting the edge at a shared line);
4. a step: the riser over the deeper cell's wall art (one branch; three wall kinds from one table);
5. a step whose shallower side is buried (earth, collar, riser);
6. a step whose deeper side is buried (a dive collar on the edge);
7. a dive at the foot of a floor's own wall;
8. one height, one side buried (a floor dug exactly to `B`);
9. the span (straight gap of 1-2 cells, no pipe joint and no machine or fitting joined in it, both banks ground);
10. the merge (a flat run is one segment);
11. the marks (elbow, collar, cap, junction; a lone cell is a capped stub).

Game adapters (8):
12. print the pieces as a ribbon with the pipe-span material of the pipe's look, on cells where the line leaves today's
    plain centre run; today's atlas everywhere else. Print per cell: a piece is split at cell boundaries, so a re-mesh of
    3 cells and the submerge split of each cell stay local (the merge is only the model's form of "a flat run is one
    segment");
13. send that ribbon through the submerge split (a thing lying on the floor);
14. the pipe overlay (buried pipe, pipe under an opaque liquid);
15. re-mesh the pipe cells within 3 cells of a depth change;
16. placement: rigid pipe allowed on an open dug cell; refused under a deck or cover; a deck or cover refused over a floor
    pipe;
17. the dig no longer destroys a rigid pipe (`RM_LineDigBreakMath.BreaksOnDig`);
18. the buried pipe def (hidden, its cost, its ground rule) joining the net as a pipe;
19. a check that no climb, path or room reader sees a pipe on a wall (likely no code; a test).

Pump (4):
20. the per-component budget in `SettleTick`, shared by ask;
21. the lift test in the pump's source test;
22. the sprinkler: the yes/no gate becomes "its whole pulse is served first from the budget";
23. the readouts (pump: too deep; fixture: its share).

Intake (1):
24. the intake def and its placement rule, registered as a fixed Intake port in the pump's sources.

**Where it is not small:** case 12, though less than it looks: the segment printer exists (`RM_DeckArt.Run`, above). Printing the pipe as a ribbon beside today's atlas means two pictures of one pipe meet
at the rim. The ribbon's material is the pipe span's, already made and judged per look; but how the two meet can only be
judged in the game. Budget one look at a station of each of the four pipe looks before the rest of the adapters are
built. Every other case is a pure function with a golden table here, or a one-line change.

## Refused, because each opens a loop

- a mode that the player picks cell by cell; a flow loss by route; pressure from height (settled by him);
- the span decided by depth or liquid as well as width (each input multiplies the regions);
- the pipe's line moving with the liquid level (a re-mesh on every level change, and a pipe that wobbles);
- a riser drawn at its true length in metres (it would disagree with the pit's own stylised wall);
- the pipe shaded exactly like the floor (it vanishes at 4 m);
- automatic pipe poles over wide gaps (a building the player did not place); poles stay the player's;
- a bury depth that the player picks per cell;
- a self-lifting intake; an intake far out in the liquid on a span (for now);
- a flow solve over the net, a pump per liquid, a derating curve for lift, a first-come sharing order;
- a tankless net under the rate model (today's pump needs a tank; keep it).

## The outside reading

Run once on 2026-11-30 through `python3 src/RimMandrake/Utils/gpt_consult.py`, with this page (before this section), `heightfn.py`
and `pumps.py`. The prompt asked for a region the sweep missed (A) and a rule that opens a development loop (B), each with
a concrete case, at most 12 points. Its answer, whole:

> 1. **A — Isolated pipe disappears.** Put one pipe alone on a 4 m pit floor. `layout()` emits neither pieces nor marks for degree zero, so there is nothing to draw.
>
> 2. **A — Natural water is treated as ground.** Run pipes across three undug deep-water tiles. Their dug depths are all zero: the function produces an ordinary ground run, with no rule for underwater support, depth or refusal.
>
> 3. **A — Buried placement is not actually checked.** On a cell where the canal’s diggable test returns false, `layout()` still accepts a buried pipe: it never passes that test to `may_place()`. The sweep cannot establish the claimed ground restriction.
>
> 4. **A — Machine connections do not count against spans.** Connect an adjacent pump or fitting to the middle pipe of a one-cell gap. The game’s machine connection creates a branch, but `_straight_gaps()` counts only cardinal pipe neighbours and still selects a span. The airborne attachment has no geometry rule.
>
> 5. **B — Whole-run merging conflicts with local redraw.** A 200-cell flat run becomes one piece owned by its first cell. Dig beneath its middle: invalidating only three nearby cells can leave the original long piece cached. Keep drawing pieces local to cells or fixed render chunks.
>
> 6. **B — Merged pieces also cross liquid boundaries.** A single merged floor run can cross dry cells and a tar-filled cell, but carries only one owning cell. Applying that cell’s submerge law to the piece gives the wrong visibility elsewhere. Split drawing pieces at cell boundaries.
>
> 7. **B — The tested pump step differs from the recommendation.** With no tank, `step_rate()` feeds a fountain directly; the recommended rule forbids this. With an empty tank, separate pump and settlement ticks also make startup depend on execution order. Use one component transaction for filling, budgeting and tank withdrawals, and model that exact transaction.
>
> 8. **B — Sprinklers can starve under the sharing exception.** A small pump feeding one fountain spends its entire 250 L budget on the fountain’s proportional share. A sprinkler checking “budget left” afterward never sprays. Include due sprinkler pulses in the same allocation, with an explicit whole-pulse rule.
>
> 9. **B — One share cannot cover unavailable liquids.** Give a net water in its tanks, no oil, and equal water and oil requests. A common share promises oil that cannot be withdrawn; refunds and redistribution then need additional rules. First limit requests by available liquid stock, then distribute the single pump budget once.
>
> 10. **B — The lift cutoff can be crossed by one draw.** In one dug cell, a surface at 7.9 m passes an 8 m lift test; withdrawing 1,000 L lowers it another 0.5 m. The model never updates surface depth, so its checks miss this. Limit each withdrawal to the volume above the lift cutoff.
>
> 11. **B — Fractional sharing needs a ledger rule.** Three fountains sharing 1,000 L receive 333⅓ L each, which decilitres cannot represent. Independently rounding withdrawals and deliveries can lose volume. Allocate integer decilitres once, resolve the remainder by stable fixture order, and debit exactly that total.
>
> 12. **B — The intake model tests a different mouth position.** `intake_cases()` says a mouth 1 m down in a 4 m pool becomes dry when the surface reaches 1.5 m; the page puts that mouth on the 4 m floor. Remove independent mouth depth: use liquid remaining in the intake cell plus the pump’s lift test.

The ruling on each point:

| point | ruling | what changed |
|---|---|---|
| 1, a lone pipe cell draws nothing | **taken** | a lone cell is a capped stub (today's centre stub); new invariant "every pipe cell draws something"; region `lone_cell` |
| 2, natural water read as ground | **taken** as a rule; no code | natural water keeps today's placement (vanilla affordance; deep water carries none); the function reads it as ground, as the pit picture does; region `natural_water` |
| 3, the ground rule of a buried pipe is not checked | **taken** | `layout()` passes the game's dig test to the placement rule; selftest check: a buried pipe on ground that cannot be dug is refused |
| 4, a machine joined to a gap cell still spans | **taken** | a gap cell that a machine or fitting joins is never spanned; region `fitted_gap`; selftest check |
| 5, a merged run against a local redraw | **taken** | the C# prints per cell; the merge is the model's form only (C# case 12) |
| 6, a merged run across a dry and a tar cell | **taken** | the same: per cell, so each cell's submerge split is its own |
| 7, the modelled rate step differs from the recommendation | **taken** | `settle_recommended` models the recommended transaction exactly (tank as receiver, one component step, integer dL) |
| 8, a sprinkler starves beside a fountain | **taken** | whole pulses are served first; checked: no missed pulse |
| 9, a share promised in a liquid the net does not hold | **taken** | each ask is capped by its liquid's stock before the budget is shared; checked |
| 10, one draw crosses the lift cut-off | **refused**: not worth the touch | the overshoot is at most one cycle's draw (one notch in a 1-cell pit, less in a larger one), once, and the next cycle stops; no oscillation, no wrong state. Limiting the draw to the volume above the cut-off needs the level solver in the pump's source test |
| 11, fractional shares against integer decilitres | **taken** | largest remainder, stable order, exactly the total debited; checked: conserved to the decilitre |
| 12, the intake model tested a mouth depth the page does not have | **taken** | `intake_cases()` now has no mouth depth: dry, drawing, or too deep for the pumps' lift |

## Decisions that are the owner's

1. **His ruling of 2026-10-20 says a rigid pipe may not be built on any dug cell, and a dig under one destroys it
   (built: `Source/Machinery/RM_LineCrossingMath.cs:73-95`, `Source/Machinery/RM_LineDigBreakMath.cs:14`). His four lines
   of 2026-11-30 have the pipe climb down and run on the floor, and the Conductor's frame has a dig re-read the pipe. Do
   the four lines replace those two rules for rigid pipe?** Recommended: **yes**: rigid pipe may stand on an open dug cell
   and is re-read on a dig; decks and covers still refuse it, and pipe poles stay. Other: keep the 2026-10-20 rules, and
   use the function only for the picture of a pipe already on the ground over a span.
2. **The pump: is a pump a rate (more and larger pumps mean more fixtures at once and a higher fountain jet; a lift depth
   gives the larger pump its place at a deep pit)?** Recommended: **yes, the rate model** with the four simplifications
   on this page. Other: the head model (a tank is the pressure; pumps only refill; smaller, weaker reason).
3. **The intake: does it need a pump on its net?** Recommended: **yes**: it is a source that pumps draw through, and the
   pump's lift limits how deep it reaches. Other: an intake that lifts by itself at its own rate.

Calls that are not his and were taken here (logged as the Conductor's brief): `SPAN_MAX` = 2 cells; bury depth 1 m; the
buried pipe's work from the dig's own work per notch; the pipe darkened half as much as the floor; no depth threshold for
the intake; the model's pump classes and the fountain's ask (tuning, the Conductor's to set).

## Not done, and why

- No look in the game. The one picture risk (case 12, ribbon against atlas) needs it; this study was ordered offline.
- The pipe on a cell with spike stakes, a ramp or a ladder was not swept (each draws its own thing on the cell; the pipe
  would draw under it). Polish line, not a ticket.
- The fountain's real ask is a guess until the fountain is designed (`RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN`).

## How to run it again

```
python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/sweep.py --json <file> --pictures <dir>   # exit 0: every invariant holds
python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/selftest_heightfn.py                     # PASS
python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/selftest_heightfn.py --plant             # RED: a riser left out
python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/pumps.py --json <file>                    # the pump table
```
The sweep's result and the pump table as written for this page: `pipes_at_pits_2026-11-30/sweep_result.json` and
`pipes_at_pits_2026-11-30/pumps_result.json`.
