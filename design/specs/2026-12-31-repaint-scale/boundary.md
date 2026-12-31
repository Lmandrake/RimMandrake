# BOUNDARY: every thing of the base game's art is counted in groups that a player knows, with its state and the parts of it that act, Design Version 0.1.0

Line: `RIMMANDRAKE_THE_PAGE_THAT_SHOWS_HIM_THE_SCALE_OF_THE`, written 2026-12-31. The user asked for "a simple presentation for me to understand
the scale of this undertaking, what's already done"; this program gives the numbers of that page, and later work reads its list.

Code: `src/RimMandrake/Utils/repaint/scale.py`, on the census, the tier rule and the book of `vanilla_repaint.py` (its page:
`design/specs/2026-12-30-vanilla-repaint/boundary.md`). Tests: `src/RimMandrake/Utils/repaint/selftest_scale.py`, each `t_` function one promise
by name. No test reads the game, asks a model or draws. Nothing starts this program by itself: a run that needs a new count calls `scale.py count --fresh`.

## ACCEPTS

- The census of the game's pictures that `vanilla_repaint.py census` wrote (`census.json`, and `extra.json` for pictures of our mods that still
  show a borrowed drawing), and the book of the repaint (`book.json`), in the work folder of `vanilla_repaint.py`.
- `design/concepts/BaroqueBasics/styles_families.json`: which def takes four looks and which takes two.
- The game's ThingDefs with their parents merged (`Utils/clothes/census.py load_defs`), for the parts of a thing that act.
- With `--fresh`: the game's defs and pictures, read again (`vanilla_repaint.read_game`).

## PROMISES

- **every-thing-has-one-group.** Every family of the census stands in one group and in no other. A family that the repaint does not paint stands
  in a group that says why it is outside. A family in a painted group that the repaint does not paint stops the count with its path.
- **the-state-is-the-books.** A thing is painted when its verdict in the book is PASS; not right when the verdict is REDO; refused when the image
  service would not draw it (REFUSED: no further round helps); with the painter when it is ordered and has no verdict; open when the book
  does not hold it.
- **the-sums-agree.** The things and the pictures of all groups are those of the census. The five states of the painted groups add up to the
  things of the painted groups, and so do their pictures. A thing outside the undertaking has no state.
- **what-acts-is-read-from-the-def.** The tags of a thing come from its merged def: its class, its comps and its building lines. A comp line with
  no lines inside it counts like any other. A fuel line that switches the game's out-of-fuel sign off gives no such tag.
- **one-acting-family-for-one-thing.** A thing that acts stands in one acting family, by the first rule that fits; a thing in which nothing acts
  stands in none. A turret or a machine that a player cannot build stands with the found things.
- **a-menu-sign-is-no-bench.** A menu sign carries the name of the bench that it stands for. It counts as a picture to paint; it takes no look
  and has no acting part.
- **a-stale-census-stops-the-count.** With `--fresh`, when the game holds a family that the census lacks, lacks one that the census holds, or
  holds another number of pictures for one, the count ends with `NOT COUNTED` and the first difference, and the list on disk stays as it was.
- **the-count-changes-nothing.** `count` writes its list and nothing else: the census and the book stay byte for byte, and no order goes to a painter.

## RETURNS

- `design/concepts/BaroqueBasics/scale.json`: `counted` (the time of the count), `fresh` (whether the game was read again), `groups` (one line
  for each group: things, pictures, the five states in things and in pictures, how many take four looks or two, how many act, and `out`: why the
  group is outside, or empty), `total` and `outside`, `acting` (each acting family with its things and how often the game shows each sign today),
  `tags` (the words for each sign), and `things` (one line for each family: id, path, name, group, state, pictures, masks, looks, acting families).
- `scale.py show`: the same list as one table.

## NOT PROMISED

- That a group or an acting family is the right one for a thing in the user's eyes. The groups and the rule are this program's choice; the page
  `D:\ClaudeWork\rimmandrake\art\repaint-scale-2026-12-31` asks the user, and his answers lie beside it (`answers.jsonl`), not here. What the
  page asked, the key of each answer and the maker's pick for each: `design/concepts/BaroqueBasics/scale_questions.json`.
- What a look, a faction version or a working part costs in pictures. Those are estimates of the page (`build.py` in its folder).
- Clothing, effects, walls and the other groups outside are counted and named, not planned.
- That a class which draws its own bar is found by reading: the four classes in `BARS` were read once in the 1.7 source and are a fixed list.
