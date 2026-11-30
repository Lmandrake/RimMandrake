# FlowWorks art of the morning of 2026-11-30: the railing in the game, the railing redrawn, his picks, the reels

Item `RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS`. His words (typed 2026-11-30, about 5:22 to 5:35 AM
PST) are in that item's prose and in this folder's `README.md`. Scripts and pictures:
`src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/redraw_1130/` (`redraw_1130.py steel | measure | reels | sheet`,
`judge_1130.py`, `gen_reel_modern.py`). The judge: GPT through `gpt_consult.py` (`judge.py`), a model that drew none of
these pictures. Verdict records: `infrastructure/state/delegated/2026-11-30/flowworks_next_art_redraw_1130_*.json`.

## What he must still pick

| what | pick image |
|---|---|
| Steel bridge, Scrapper: the south railing on the deck | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\flowworks_redraw_1130_steel_Scrapper_pick.png` |
| Steel bridge, Industrial | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\flowworks_redraw_1130_steel_Industrial_pick.png` |
| Steel bridge, Modern (shown for the first time) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\flowworks_redraw_1130_steel_Modern_pick.png` |
| Steel bridge, Futuristic | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\flowworks_redraw_1130_steel_Futuristic_pick.png` |
| The Modern hose reel in full deployment (the pipe's end hidden) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\flowworks_redraw_1130_reel_Modern_pick.png` |

Each pick image offers A (the redraw) or keeping the picture before. The judge's pick of the steel looks is Industrial.

## Part 1: the pawn on the deck, in the game

He asked whether the pawn hanging below the deck is "an artifact of the art pre-render" or in the game. It is in the
game.

- Where: ArchSmall, FlowWorks' small list (21 mods), the current FlowWorks build, a quicktest map. Per look, a 4-square
  east-west steel bridge over a pit dug 8 deep, railings on, one colonist on the second deck square, paused, no hostiles,
  zoom root 11 (60 px a cell).
- How: `src/RimMandrake/FlowWorks/northstar/live_steel_railing_pawn_depth.py`. The same three cells captured three times:
  the pit before the bridge, the bridge without the pawn, the bridge with the pawn. The pawn's rows are where the last two
  differ; the deck picture's south edge is the lowest row where the deck covers at least 70% of the cell's width. Both
  rows were checked by eye on the marked pictures.

| look | rows of the pawn below the deck's south edge (of 60 a cell) | capture, railings on | the same with the rows drawn |
|---|---|---|---|
| Scrapper | 12 (0.20 cell) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Scrapper_rails_on.png` | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Scrapper_rails_on_marked.png` |
| Industrial | 9 (0.15 cell) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Industrial_rails_on.png` | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Industrial_rails_on_marked.png` |
| Modern | 12 (0.20 cell) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Modern_rails_on.png` | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Modern_rails_on_marked.png` |
| Futuristic | 11 (0.18 cell) | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Futuristic_rails_on.png` | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\Futuristic_rails_on_marked.png` |

In the marked pictures, cyan is the deck picture's south edge and red is the pawn's lowest row. The readings are in
`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\part1_ingame\measure.json`.

- The deck picture ends 0.13 of a cell short of its cell's south edge. The pawn's body ends 0.05 of a cell past it.
- Also seen: today the game draws the south railing under the pawn (the pawn covers it), in every look. The README entry
  expects that until its C# lands.
- What moves the pawn onto the deck: a draw offset of the pawn, 0.2 of a cell north while it stands on a deck square of
  an east-west run, blended over the step on and off. A wider deck picture cannot do it alone. This is in the README
  entry "The south railing of the steel bridge draws over a pawn on the bridge". No C# was built.
- On the way: the GimmeSomeSlack DLL on ArchSmall was stale (each load logged `CordEntryExtension` not found for
  FlowWorks' `RM_IndustrialLiquidWorks.xml`). It was deployed and the game reloaded; the new log has no such line.

## Part 2: the south railing, its foot on the deck

- The change: the south railing band's lowest row is on the deck picture's south edge row, and the band rises from there
  over the deck. It is drawn after the pawn and the cables. The north railing, cables, towers and deck are his picks,
  unchanged; Modern keeps what ships.
- The pawn in the pre-render stands where the README entry says the game will draw it: its lowest row on the deck's
  south edge row (16 px of 128 higher than before). Each pick image says so.
- The 256 px south layers for the install: `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_<Look>[_<pick>]_rail_south_on_deck.png`. Not installed:
  the install needs the C# of the README entry.

The measurement (`redraw_1130.py measure`, from alpha; `redraw_1130/measure_steel.json`), at 256 px a cell:

| look | deck south edge row | band's lowest row, 2026-11-29 | verdict | band's lowest row, now | verdict | pawn pixels the band covers |
|---|---|---|---|---|---|---|
| Scrapper | 226 | 253 (27 below) | RED | 226 (0) | GREEN | 543 |
| Industrial | 227 | 253 (26 below) | RED | 227 (0) | GREEN | 973 |
| Modern | 224 | 253 (29 below; the shipped edge turned 180 degrees, as the game draws it) | RED | 224 (0) | GREEN | 1340 |
| Futuristic | 227 | 253 (26 below) | RED | 227 (0) | GREEN | 263 |

The judge (one round, `flowworks_next_art_redraw_1130_steel.json`): KEEP on all four. Its pick is Industrial B, where the
yellow bar and mesh show the foot on the deck and the overlap in front of the pawn most clearly. On Futuristic: "The dark
south railing band rests on the deck edge and rises over it. Its horizontal strands visibly cross the pawn's bottom hem."
Removed: none.

Pictures (each: railings off above, railings on below; and a 2x close-up, before above, the redraw below):

| look | redraw | close-up |
|---|---|---|
| Scrapper A | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Scrapper_A_foot_on_deck.png` | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Scrapper_A_closeup.png` |
| Industrial B | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Industrial_B_foot_on_deck.png` | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Industrial_B_closeup.png` |
| Modern (ships) | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Modern_foot_on_deck.png` | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Modern_closeup.png` |
| Futuristic B | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Futuristic_B_foot_on_deck.png` | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\steel_Futuristic_B_closeup.png` |

## Part 3: his picks, installed

Each through `art.py install` with his words as `--owner-said` (art ledger `infrastructure/state/art/events/BENCH.jsonl`),
landed at `46ab553b0a`. The paths are in the repo (its read-only copy on this machine is `D:\Luke\dev\RimMandrake\`).

| his words | installed | notes |
|---|---|---|
| "Tar body, pick A (short rounded)." | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Textures\RimMandrake\FlowWorks\UnderLiquid\RM_HiddenBodySign.png` | a new path: no code draws a corpse sign yet (README entries on the sign) |
| "For the firehose, option C." | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Textures\RimMandrake\FlowWorks\Hose\Styles\Modern\` : `Reel_Deployed.png`, `Reel_Deployed_north.png`, `Reel_Deployed_south.png`, `Reel_PumpHookup.png`, `Reel_PumpHookup_north.png`, `Reel_PumpHookup_south.png`, `Strand_Flat.png`, `Strand_Plump.png` | the warmer tan hose, red flanges, bright metal; every facing and both strands |
| "Steel drawbridge, modern: option B." | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Textures\Things\Building\FlowWorks\Drawbridge\RM_DrawbridgeGate_Open_Modern_east.png` | the game shows it only once a steel drawbridge's look outranks its material (README entry) |
| "Futuristic tank: Option A3." | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\Textures\RimMandrake\FlowWorks\Tank\Futuristic\RM_LiquidTank.png` | no bar; until the gauge code lands, the Futuristic tank shows no level |
| "Fountain: Approved, these are all excellent and should be kept as valid variants for the fountain." | nothing: no fountain building exists | recorded in the README entry "The fountain has three alternative designs"; the animation is his design with the Conductor |

No review sheet held these decisions as a decisions file, so `art.py enact` had nothing to carry out. No selftest pins
the replaced textures. Nothing was deployed after the installs.

## Part 4: the reel in full deployment

Each look composed from the art as it is (`redraw_1130.py reels`): the reel's deployed picture (drawSize 2.15, facing west
as drawn) on its cell; a pipe of the same look from the east, drawn first and ending at the reel's cell centre, as the
game draws a pipe under a building; the charged hose laid from the reel's outlet coupling four cells west to a nozzle.

| look | composed picture | judge |
|---|---|---|
| Scrapper | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Scrapper_deployed.png` | KEEP: the pipe's end is hidden, the hose leaves the outlet |
| Industrial | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Industrial_deployed.png` | KEEP, the judge's pick: "It conceals the supply connection and makes the reel-to-hose connection especially clear at both scales." |
| Modern (his pick C) | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Modern_deployed.png` | REDO: "The blue incoming pipe remains visible horizontally through the open frame beneath the drum, above the pedestal." |
| Futuristic | `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Futuristic_deployed.png` | KEEP |

Verdict record: `flowworks_next_art_redraw_1130_reels.json`.

Modern does not match his description. The game draws the pipe to the reel's cell centre, and in the Modern picture
the cell centre is the open space between the drum and the frame's bottom rail, above the thin pedestal. So the pipe
shows through the frame. The other three looks have a solid frame and base there.

The redraw (an image edit of his pick C through Codex `$imagegen`, `redraw_1130/gen_reel_modern.py`):

- Try 1, a wide plinth under the frame (`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Modern_deployed_wide_base.png`): the pipe still showed under
  the drum. Seen by its maker; not offered.
- Try 2, the plinth and a solid back panel between the flanges behind the drum
  (`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\reel_Modern_deployed_back_panel.png`, the picture alone `D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-29\redraw_1130\Reel_Deployed_Modern_back_panel.png`):
  the pipe's end is hidden. The judge's check of the repair: KEEP, "The east pipe disappears behind the solid reel panel,
  hiding its end. The tan deployed hose connects continuously to the west outlet." (`flowworks_next_art_redraw_1130_reel_modern_redraw.json`).
  Offered on the pick image above. Nothing is installed: his pick C is kept art, and it changes only on his pick. If he
  picks A, the stored picture and the north and south facings get the same plinth and back panel first.
- A mismatch that only code could fix: none. The code alternative (draw the pipe's end lower under a Modern reel) was not
  needed.

The walk station "a deployed reel of each look" is in the README, section "Stations owed to FlowWorks' next walk".

## Not done here

- C# for the railing (the south layer above the pawn, the pawn's draw offset), the sign's code, the gauge, the
  drawbridge's look wiring: README entries, next version.
- The fountain's animation: his design with the Conductor.
- Any walk.
