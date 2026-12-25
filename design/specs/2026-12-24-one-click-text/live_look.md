# One live look at the one-click texts, 2026-12-24

Game: Steve4 on Guardian. Lock: claimed 15:55 PST, released 16:31 PST (generation 46). The game is restored: the seven kept mod
folders are back, the two added ones (MovingDunes, Stillsand) are removed, ModsConfig is restored; my save and my
screenshots are removed from it. Patched mods, 19 in the list with the game and its expansions. Seven of seven SEEN.

The scene was staged on a copy of a Stillsand save: creatures, walls and the still were spawned; the skeleton is the
map's own. The game was paused, except for 1,980 ticks run before pictures 6 (and the thick wall of 4).
The first pictures were thrown away: the mod copy had no art, so the art of the Stillsand run's `mod/` was added to the
copy on Guardian and the game started again. The code and the texts were not touched.

| n | thing | pane, word for word from the bridge (`\|` = new line) | card rows read | pictures | verdict |
|---|---|---|---|---|---|
| 1 | oommok, calm | Female, age 48 \| It moves as a shadow moves on a sundial. It walks round your walls as round a stone. | see 2 | `1_oommok_pane.png` | SEEN, as expected |
| 2 | the same oommok | see 1 | Huge creature: Breadth 6 cells; Squeezes through gaps of 3 cells; Walks through walls of up to 600 hit points; Smashes walls up to 5 cells thick; Held by walls 6 cells thick; Restlessness 0% (its explanation is open) | `2_oommok_card.png` | SEEN, all six rows |
| 3 | thrumbo | Female, age 50 \| It is in no hurry. It goes round what stands in its way. | Breadth 2 cells; gaps of 1 cells; walls of up to 200 hit points; smashes 1 cells thick; held by 2 cells thick; Restlessness 0% | `3_thrumbo_pane.png`, `3_thrumbo_card.png` | SEEN, as expected; fault 1 |
| 4 | wooden wall, one cell thick; a second one six cells thick | (empty: no line at all, both walls) | Holds huge creatures: none (one cell); up to breadth 6 (six cells) | `4_wall_pane.png`, `4_wall_card.png`, `4_thickwall_pane.png`, `4_thickwall_card.png` | SEEN, as expected; fault 1 |
| 5 | drazzik, drum forced by `RM_DrumProbe` | Female, age 12 \| Egg progress: 0% \| You feel phantom footfalls through the sand, slow and uneven, of something fat and wounded. A duumma is nearby. \| The sand is not lying right here. | Description tells the bait and how to know it by its rhythm; no row of its own | `5_drazzik_pane.png`, `5_drazzik_card.png` | SEEN, both sentences; fault 2 |
| 6 | solar still with a chicken egg, in the sun | Sun: 70% \| Water beads under the glass, drawn out of the chicken egg (unfert.). \| Stores: Chicken egg (unfert.). | Water drawn so far: 23% (0% before the ticks ran) | `6_still_pane.png`, `6_still_card.png` | SEEN; fault 3 |
| 7 | oommok skeleton | There is good bone in it yet, for whoever takes it apart. | Deconstruction leaves: giant bone x60 | `7_skeleton_pane.png`, `7_skeleton_card.png` | SEEN, as expected |

## FAULTS (as found; see the note after them)

1. "1 cells": the thrumbo's card says "1 cells" and "1 cells thick", and the wall's explanation says "The wall is 1 cells
   thick here". Keys `RM_GiantCard_Cells`, `RM_GiantCard_CellsThick`, `RM_WallCard_Holds_Desc`. Pictures `3_thrumbo_card.png`, `4_wall_card.png`.
2. The drazzik's two sentences stand in the other order than the brief expects: the footfalls first, "The sand is not
   lying right here." below them. Picture `5_drazzik_pane.png`.
3. The still's pane still opens with a figure, "Sun: 70%". It is ours (`Stillsand/Source/RM_SunPowered.cs` line 131) and
   the rule wants figures on the card; the card has no row for it. Picture `6_still_pane.png`.

## Game log

Error lines that name RM_ or HugeThings: 0. The log holds one error in all, "Could not resolve cross-reference to
Verse.SpecialThingFilterDef named AllowCorpsesMechanoid"; it names no mod, but that name is used in Stillsand's
`Defs/ThingDefs_Buildings/RM_SolarStill.xml`. This is the log of the start with the art, up to the end of the look.

## What became of the faults

1. Fixed in HugeThings on RimMandrake main the same day: the card rows pick "1 cell" or "N cells", and the wall's
   explanation is reworded. Handed to the Stillsand builder as a patch for its copy.
2. No fault: the brief of the look named the two sentences in the other order. Two comps write them; each is one line.
3. The look ran on a copy of the Stillsand run's mods of about 12:30 PM PST. The run folder no longer prints "Sun:" in
   the still's pane, and its def no longer names `AllowCorpsesMechanoid`.

The pictures named in the table (14 PNG files) were kept outside the repo and are not part of this record.
