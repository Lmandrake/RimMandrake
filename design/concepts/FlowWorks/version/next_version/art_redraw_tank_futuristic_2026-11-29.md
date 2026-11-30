# FlowWorks: the Futuristic liquid tank redrawn without the bar that never moves (2026-11-29)

Item: `RIMMANDRAKE_REDRAW_FUTURISTIC_TANK_NO_FAKE_BAR_WINDOW_MIDDLE`. Nothing is installed: the Futuristic tank body is
art that he kept, so only his look at this redraw replaces it.

## His words (about 11:20 PM PST 2026-11-29)

> The tank fill gauge: Option b sight glass on scrapper and industrial, option a inset window on modern and futuristic.
> Futuristic needs to be redone so it does not have a meaningless horizontal bar that never moves (deceptive), then the
> inset window can be in the middle like Modern.

## What was removed from the body

The kept body is `src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/Tank/Futuristic/RM_LiquidTank.png`. It
carried three marks that read as a level or a meter and never move:

- the horizontal cyan bar, part filled, across the side (his "meaningless horizontal bar");
- the screen with a rising curve (a graph that never changes), with its two status lights;
- in each of the two latches, a cell of four cyan segments (it reads as a charge meter).

Each redraw is an edit of the kept picture, not a new design (`redraw.py` beside the pictures). Each removed mark is
filled row by row from the white shell on its left and right, so the shell's shading and its horizontal seams run on
through the hole. Every other pixel is the kept pixel: the shape, the white shell, the end caps, the feet, the foot
lights and the 2x2 footprint are unchanged. The inset window is option A of the gauge sheet
(`g6_tank_gauge.py`, form A), now centred on the side at x 256 of 512, as the Modern tank has it.

## What is offered

Each picture: two copies of the 2x2 tank side by side, water at 70 percent (left) and fuel at 30 percent (right).
Folder: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/redraw_tank_futuristic/`.

| mark | what | staged pair | body alone | judge |
|---|---|---|---|---|
| now | the kept body, with the bar | `tank_Futuristic_now.png` | (the kept texture) | reference |
| A1 | plain shell: bar, screen and both latches off | `tank_Futuristic_A1.png` | `body_Futuristic_A1.png` | KEEP, the judge's pick |
| A2 | bar and screen off; the latches stay, each segment cell now one round status lamp | `tank_Futuristic_A2.png` | `body_Futuristic_A2.png` | KEEP |
| A3 | plain shell; the screen's two status lights stay on a small dark plate right of the window | `tank_Futuristic_A3.png` | `body_Futuristic_A3.png` | KEEP |

The body files have no window: the game draws the window and its liquid over the body.

## The judge

GPT through `gpt_consult.py` (the sheet's judge, `judge.py`), a model that made none of these pictures, against
`design/RimMandrake/art_judge_brief.md` and his words. It saw each pair, a 32 px per cell play copy, the alpha view, a
true-scale panel beside a vanilla human, the tank as it ships and the Modern tank with its window.

- A1 KEEP: "The fixed bar, curve screen and segmented cells are gone. The inset window is centered on the side and
  shows distinct liquid levels. No visible removal smear, ghost, broken seam or change to the shell, caps, feet or
  footprint."
- A2 KEEP: "The retained latches have individual round lamps rather than segmented displays; their short slits read as
  mechanical details."
- A3 KEEP: "The two round lights on their small plate read as status indicators, not a level display."
- Pick: A1, "It most clearly emphasizes the centered working fill window while preserving the kept tank's shape and
  leaving no competing display."

Verdict file: `infrastructure/state/delegated/2026-11-29/flowworks_next_art_redraw_tank_futuristic.json`. No picture
failed, so none was removed. One round, no redraw.

## The pick image

`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_redraw_tank_futuristic_pick.png`

Its row: the tank as it ships ("now, with the bar"), then A1, A2 and A3, each with the window in the middle.
Question and references: `flowworks_redraw_tank_futuristic.question.json` and `.references.json` in the folder above.

## What failed

Nothing failed. No picture was made with Codex `$imagegen`: a pixel edit of the kept picture keeps every other pixel
of the art he kept, which a generated edit does not promise.

## Nits

- A1 and A3 keep a faint smooth highlight where the screen was; it reads as the shell's gloss, not a mark.
