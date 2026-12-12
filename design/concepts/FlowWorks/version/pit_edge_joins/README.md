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

## The sheet

`D:\ClaudeWork\rimmandrake\showings\flowworks_pit_edge_joins_20261212\`: every kind before and after on all four sides (two
height sets), the station's west half, and the places of his six pictures.

## Not tested

- The picture in the game (his next look).
- Opaque liquid in a square (level above 0) through the joins: the lines and lip bands are drawn from the dry plan only.
- Soot (scorch) on a foot wedge is not drawn.
- The cast shadow's march (`PointTop`) reads a wedge as floor.
