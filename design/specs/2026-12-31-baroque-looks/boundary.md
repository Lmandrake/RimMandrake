# BOUNDARY: twelve things of a room are painted in each of the four looks of Baroque Basics, judged, and shown as four rooms, Design Version 0.1.0

Line: `RIMMANDRAKE_BAROQUE_BASICS_LOOKS_THE_PAINTER_S_PAGE_FOR_THE`, written 2026-12-31. What each look is: `design/concepts/BaroqueBasics/looks.md`.

Code: `src/RimMandrake/Utils/repaint/looks.py`, on the cut, the book and the queue door of `vanilla_repaint.py` (its page:
`design/specs/2026-12-30-vanilla-repaint/boundary.md`). Tests: `src/RimMandrake/Utils/repaint/selftest_looks.py`, each `t_` function one
promise by name. No test asks a live model or draws. The step that starts by itself: `looks.py tick` in `rm-artpipe-idle-fill.service`, every 30 minutes.

## ACCEPTS

- The page `looks.md`: four looks, each with its keys (`Materials:` to `Beside the strip:`) and one table line for each of the twelve things.
- The census of the game's pictures that `vanilla_repaint.py census` wrote.
- Finished pictures of ours in `src/` for the lower strip of a guide sheet.
- The work folder is `RM_LOOKS_WORK`, else `baroque_looks` under the data root of the project.

## PROMISES

- **the-page-is-the-order.** The words of a look and the line of a thing go into the order as the page has them. A look or a thing that the page
  lacks stops the order with its name.
- **one-thing-one-sheet.** All sides of one thing in one look stand on one guide sheet, so that one hand paints them at once. The lower strip shows
  finished pictures of the same look; nothing of the strip comes back as a side.
- **the-mask-follows-the-paint.** The painter marks the part that takes the material with magenta and the blanket of a bed with green. The mask is
  read from these marks, the picture keeps their light and shade as grey, and nothing of the marks' colour stays in the picture.
- **a-dyed-bed-changes-in-its-parts-only.** A new material changes the frame and nothing else; a new blanket colour changes the blanket and nothing
  else; pillow, mattress and fittings keep their colour.
- **a-thing-without-its-mark-is-no-pass.** A thing that takes a material and shows no magenta, a bed with no green, or a side that is missing is drawn
  again, whatever the judge said.
- **rounds-end.** A thing is drawn as often as `testing.art_eval.regen_rounds_before_escalate` says. A sheet that the image service refused for its
  safety rules is never ordered again.
- **a-hold-stops-an-order-and-a-second-round.** While `art:vanilla` is held (page `design/specs/2026-12-31-vanilla-hold/boundary.md`), an order ends
  with the reason, and the tick judges but orders nothing and tells nobody that all is settled. The first tick after the lift orders what waits.
- **no-verdict-is-no-pass.** A judge that gives no answer leaves the thing unjudged; the next tick asks again.
- **the-rooms-come-by-themselves.** When no thing waits for a painter or a judge, the tick draws the sheet of the four rooms and has it judged. A thing
  that this judge refuses is drawn again while it has rounds left. Then one line in the Conductor's log names the sheet, the judge's words and each
  thing that did not pass. The line is written once for one state of the pictures.

## RETURNS

- `<work>/painted/<Look>/<Thing>_<side>.png` with the mask `<Thing>_<side>m.png` beside it (one side only: `<Thing>.png` and `<Thing>_m.png`), and
  `<work>/book.json`.
- `D:\ClaudeWork\art\baroque-basics-four-rooms-<date>\rooms_in_four_looks.png`.

## NOT PROMISED

- That a mod shows the pictures. No mod is changed here; the blanket that the player paints and the soot on the pillow are code of Baroque Basics.
- The sizes that the game stores. `repaint_mod.py` has them, and the mod part of Baroque Basics will use it.
