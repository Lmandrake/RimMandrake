# The Codex art night of 2026-12-30: what was drawn, what passed, and what is still owed

Line `RIMMANDRAKE_FILL_THE_CODEX_ART_QUEUE_BEFORE_ITS_REFILL`. Work stopped at 9:57 PM PST for the restart of Archmagi, went on the same
night, and ended on 2026-12-31 when the painter stopped taking new pictures: its own backstop refuses a new picture at 99% of the week used
(`WEEKLY_REFUSE` in `src/RimMandrake/Utils/artpipe/artpiped.py`, ruled 2026-09-23). Codex had not refilled. Nothing is installed in a mod.

| what | list here | state here |
|---|---|---|
| the game's own pictures, painted again, and borrowed drawings in our mods | `extra.json` (what the program does not read from the game by itself) | `vanilla_repaint_states.txt` |
| things of ours in `src/` that show a stand-in of the game | `wishes_StandIns.json` | `stand_in_states.txt` |
| things in the builders' mods that show a stand-in | `wishes_BuilderStandIns.json` | `stand_in_states.txt` |
| grounds of ours that show a ground of the game | `wishes_GroundStandIns.json` | `stand_in_states.txt` |
| wishes written into the builders' own lists (side views, second and third wordings) | `wishes_added_to_builder_lists.json` | `builder_wishes.py list` |
| pictures that passed their own judge and that a second judge of the contact sheet called broken | `dropped_by_the_sheet_judge.txt` | install none of them |

Contact sheet (a sample, after the dropped pictures left it): `D:\ClaudeWork\art\codex-night-2026-12-30\look.html`.

## Where the pictures lie

The passed pictures of the game lie in `D:\ClaudeWork\rimmandrake\vanilla_repaint\passed\`; no mod reads them, and no one has decided which
mod ships them. The dropped ones lie beside it in `dropped\`. A passed stand-in needs its picture in the mod and its `texPath` changed; the
wish's `def` and `put` name both.

## To draw more

The stand-in lists live in their own folder, which the half-hourly feeder does not read, so each call needs that folder:

    HANSOLO_HOME=/mnt/d/ClaudeWork/rimmandrake/standins python3 src/RimMandrake/Utils/artpipe/builder_wishes.py feed --cap 100
    HANSOLO_HOME=/mnt/d/ClaudeWork/rimmandrake/standins python3 src/RimMandrake/Utils/artpipe/builder_wishes.py deliver
    ~/.venvs/rwgfx/bin/python3 src/RimMandrake/Utils/repaint/vanilla_repaint.py order <thing id>...
    ~/.venvs/rwgfx/bin/python3 src/RimMandrake/Utils/repaint/vanilla_repaint.py judge --judges 6 --until-done

Nine sheets (snowy plant forms and one command sign) and one stand-in (the vivid-skin gene sign) were taken out of the queue undrawn, so that
nothing is drawn with nobody to judge it. `vanilla_repaint.py list` shows their things as open.

## Left as it is

- A subject that the image service refused stays refused: it is never ordered again and never reworded.
- Pictures of named characters and creatures of a film or game franchise were not ordered after the context of the run was compacted: the
  droid assembly stations, the droid portrait signs, the battle-droid bodies and the second try of the swimming blixus. Earlier in the night
  droid pictures of that kind were painted over borrowed drawings.
- No mod was changed. Which mod ships the repaint of the game, and the doors and walls, wait for the user.
