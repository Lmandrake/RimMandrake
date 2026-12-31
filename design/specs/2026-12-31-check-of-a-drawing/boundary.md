# BOUNDARY: the check of a finished drawing, and the way back for one that a wrong check refused

Code: `skills/generating-rimworld-sprites/scripts/validate_sprite.py` (the check), `order_flags`, `_check_size_and_validate` and
`recheck` in `src/RimMandrake/Utils/artpipe/artpiped.py`, `is_sheet` and `new_outline` in `common.py` beside it, the sheet rule
of `art_finish.py`. Tests: `src/RimMandrake/Utils/artpipe/selftest_check_of_a_drawing.py`, each `t_` function one promise by name.
The scale rule for a square redraw: `skills/generating-rimworld-sprites/scripts/selftest_rule_canvas.py`.

The check compares a drawing with the `reference` of its job. Without a word about the order it takes the drawing for one
building sprite that lies where the reference lies. A drawing with no reference is not compared.

## ACCEPTS, on a row of `fill_queue.py`

- `no_subject` that begins "a sheet of": a sheet of several pictures that a tool cuts apart. `no_subject` with any other words says
  only that no def is known: a builder's wish for a new tank carries it, and the tank stands on the map.
- `outline: "new"`: the order turns the reference into something of another outline.
- `background`: anything but `transparent` orders an opaque picture.

## PROMISES

- **a_sheet_of_parts_is_not_held_against_the_place_of_its_guide.** Place, spans, aspect and area of the guide are not compared.
- **a_drawing_that_stands_on_the_map_is_held_against_it.** All of them are, for a def and for a builder's wish.
- **a_sheet_is_refused_for_what_harms_a_sheet.** An empty picture, one that is the guide unchanged, a wrong canvas, a solid ground
  where a clear one was ordered, a wide haze, and a part that meets the canvas edge where the guide leaves room.
- **a_guide_that_fills_its_canvas_may_be_answered_in_kind.** A corner or an edge that the guide of a sheet fills is no fault.
- **a_picture_that_was_ordered_opaque_owes_no_transparency.**
- **a_drawing_on_the_canvas_that_was_ordered_is_judged_at_its_scale.** When it is a whole multiple or divisor of the reference on
  both axes. Another canvas is refused.
- **an_order_for_a_new_outline_is_not_refused_for_it.** A subject that reaches under `NEW_OUTLINE_MIN_REACH` of the reference on
  both axes is refused: it was drawn too small.
- **the_finish_leaves_the_parts_of_a_sheet_where_they_were_painted.** Neither centred, nor scaled to the height of the guide, nor
  shrunk into a margin.
- **a_drawing_that_was_refused_wrongly_comes_back_with_no_new_drawing.** `artpiped.py --recheck ID...` judges it by the check of
  today and moves it from `failed/` to `done/`. The picture keeps every byte, the manifest keeps the old reasons in `rechecked`,
  and no row of spend is written.
- **a_drawing_that_is_still_refused_stays_where_it_is.** So does one that ended for another reason than the check.

## Why

Counted on 2026-12-31 in the manifests since 2026-12-25. Of 493 refused sheets of face parts, 376 were refused for nothing but
place and size, and 354 of those had been moved by our own finish: it took a sheet with a filled top row for a turned view of one
thing and centred it. Another 100 were refused for solid corners that their guide has too. Of 275 refused builders' wishes, 129 lay on the
canvas that was ordered, two or more times the size of the old picture. No code changed between the good night and the bad day: the
night's drawings had no reference or kept their place, and the day's were nearly all sheets of faces and heaps of bottles.

## LIMITS

- `NEW_OUTLINE_MIN_REACH` 0.70: danger: a tree that stands on the map at half its size. Three such trees read 0.61 or less, the
  smallest of 353 other changed pictures 0.76.
- `EDGE_NEAR` 1% of the canvas: danger: a part cut off by the edge. Two good garment sheets had a guide that ended nearer than that.

## DOES NOT SURVIVE

- A sheet whose filer writes other words into `no_subject`: it is judged as one sprite.
- A part painted into the wrong cell of its sheet. The tool that cuts the sheet measures that.
