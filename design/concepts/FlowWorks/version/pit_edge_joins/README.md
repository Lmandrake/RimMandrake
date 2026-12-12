# FlowWorks pit edge joins (his walk of 0.2.0, station 1, 2026-12-12)

His words, about 12:30 AM PST 2026-12-12, at station 1 ("Very large pit, many shapes"): "Here you can see the cliffs should
hit the side walls of the pit at the height they represent, NOT the top of the whole pit (farther down). At the southern edge
of the pit, the black highlights don't come together smoothly ... Many, many strange corners, black outlines sometimes come
together and sometimes overextend. Even the white highlights that show the "high" side often don't come together smoothly.
They are sometimes overlapping each other and add whiteness. Sometimes they don't come together all the way leaving an empty
notch. SO MANY joining problems to work out. Do this offline first."

## The cause

The relief draw had two deciders of one fact. `RM_PitReliefMath.PlanStep` sized every face with the old absolute stepped
curves, and then `RM_PitLookMath.NormalizeNestedWalls` overwrote only the north band and the two side strips with the drop law
of bar `pit_depth_reads_beside_pawn`. Every join size (where a riser meets a side wall, the corner pieces, where each black
line and lip band ends) stayed on the old curves, so the joins no longer met the faces they join. Codex review 1
(`codex_review.md`) confirmed this.

## The rule now

- Faces: every size, each join included, is the drop law of its own wall (`PlanStep`; `NormalizeNestedWalls` is deleted;
  `RM_UnderLiquid`'s relief face sizes use the same law).
- Outline: there is one width (0.035) for every piece. A line along an edge spans exactly where the higher floor touches that
  edge, so it stops at that floor's own side strip on all four sides. An outline corner square closes each L turn round a
  higher diagonal.
- Lip band: the band lies on this floor only. The north and south bands take the corners, and the west and east bands run
  between them. Beside a corner piece, the band starts along the piece's mitred foot. An inside corner gets one square.
- Foot wedges: where three floors meet at a corner, the taller face's foot runs into the shorter face at 45 degrees (Codex
  review 2, `codex_review_2.md`).

Model and checks: `src/RimMandrake/FlowWorks/model/pitedges.py` (sweep of 11 kinds x 4 sides x 6 height sets; 27578 cases;
new 0 failing, old 10 checks failing). Selftest: `src/RimMandrake/FlowWorks/selftest_flowworks_pit_edge_joins.py`. C# parity:
`Source/SelfTest/PitEdgeJoinChecks.cs` (508 squares, the C# against the model's golden).

## The join kinds, and what the old rules broke on each

| kind | old rules failed | changed |
|---|---|---|
| plateau 3x3 (his picture 1, the island) | corner meets band, corner meets strip, line spur, line width, lip overlap | corner pieces sized by the drop law, so they meet the strips and bands; one line width; lip bands laid once |
| plateau 1x1 (picture 5, the pillar) | the same five | the same |
| ridge 1 wide (picture 6) | corner meets band and strip, line gap, line spur, line width, lip gap, lip overlap | the same, and the lines end at the ridge's own strips; the rear shoulder is kept (`codex_review_2.md`) |
| pit in floor | line spur, line width, lip notch | one width; the inside-corner lip square |
| L-shelf at rim (pictures 2 and 4) | corner meets band and strip, face meets strip, line gap, line spur, line width, lip notch, lip overlap | the riser meets the side wall at its own depth ("the height they represent"); the south line stops at the strip as the north does |
| shelf beside rim | face meets strip, line gap, line spur, line width | the riser's ends sized by the drop law; lines end at the strips |
| three floors meet | face meets strip, foot step, line gap, line spur, line width, lip overlap | the foot wedges; the rest as above |
| stair unequal | corner meets band and strip, face meets strip, foot step, line gap, line spur, line width, lip overlap | the same |
| notch in rim (picture 3) | corner meets band and strip, line spur, line width | corner pieces by the drop law; no line across the open mouth |
| peninsula | corner meets band and strip, face meets strip, line gap, line spur, line width, lip overlap | as the plateau and the shelf |
| diagonal edge | corner meets band and strip, face meets strip, line gap, line spur, line width, lip notch, lip overlap | as all above |

## The second walk (stations 1 and 24, 2026-12-12)

His words (walk of 0.2.0, ArchBig, 2026-12-12), station 1: "Regions that are under water should also have their black frame
drawn underwater as well (this will help a lot). Most station 1 frame gaps are repaired. Northeast section of Station 1 has two
mysterious lines in the northern pit wall face." Station 24: "Graphical tangle around station 24 where a higher channel enters
a lower pit, at the corners where they touch."

- Frame under liquid: a line along an edge is spanned at the liquid's line (`FloorEdgeSpan` / `JoinLines`, argument `water`).
  A face of the higher floor shows only down to that line, so the line runs on over the drowned part to the face that shows.
  Before, the line stopped where the dry face would reach the edge, so it ended short in open water. The rule is the same
  for clear liquid (lines on top of the sheet), opaque liquid and tar. Model sweep `wet_sweep` (every join kind at two height
  sets, station 1's west half, the channels, waterlines 0 to 12): new 0 failing; the rules before fail `line_gap`.
- The two lines in the north wall face: the damp bank band of a brim-full cut (`WetEdges`) was laid along the whole edge
  of every neighbour whose wall the liquid drowns whole. That included a neighbour holding liquid itself (a 3 m step beside
  a 3.5 m step holding 0.5 m), whose north wall face it crossed. Now the band lies only on a neighbour holding no liquid (its
  floor at the line: `LaysBankBand`), and only on its floor pieces (`BankBand`).
- The channel's mouth: where a shallower cut opens into a deeper one, the deeper square has no north band (its north
  neighbour is as deep), and its side strip stood full height beside the channel's north band. A 45-degree wedge sat at the
  top of the strip. Now a corner piece stands there (`PlanStep`: wherever the north square hangs no band and the square
  beside hangs a north band). It is as wide as the north square's strip and as tall as that band, and the strip starts along
  its mitred foot. The strip foot wedges (north-west and north-east) are gone. Model sweep `channel_cases` (every pair of
  depths 1 to 16; one and two squares wide; flush with either wall; four sides): new 0 failing; the rules before fail
  `step_beside_band`.
- Kept: the black step line along the channel-to-pit edge (the same step line as every other step of station 1), and the
  width step at the mouth's south corner (the hidden south wall of the deeper square).

## The sheet

`D:\ClaudeWork\rimmandrake\showings\flowworks_pit_edge_joins_20261212\`: every kind before and after on all four sides (two
height sets), the station's west half, and the places of his six pictures.

## Not tested

- The picture in the game (his next look).
- Opaque liquid in a square (level above 0) through the joins: the lip bands are drawn from the dry plan only (the lines are
  spanned at the liquid's line since the second walk).
- Soot (scorch) on a foot wedge is not drawn.
- The cast shadow's march (`PointTop`) reads a wedge as floor.
