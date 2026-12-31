# The Codex art night of 2026-12-30: what was filed, and how the rest is brought in

Line `RIMMANDRAKE_FILL_THE_CODEX_ART_QUEUE_BEFORE_ITS_REFILL`. Work stopped at 9:57 PM PST for the restart of Archmagi, with 7% of Codex left.
Drawn sheets, books and lists lie on `D:` and outlive the restart.

| what | list here | state here |
|---|---|---|
| the game's own pictures, painted again | none; the program reads the game | `vanilla_repaint_states.txt` |
| things of ours in `src/` that show a stand-in of the game | `wishes_StandIns.json` | `stand_in_states.txt` |
| things in the builders' mods that show a stand-in | `wishes_BuilderStandIns.json` | `stand_in_states.txt` |
| grounds of ours that show a ground of the game | `wishes_GroundStandIns.json` | `stand_in_states.txt` |

`extra.json` is the list of five Droidworks droid pictures that still show a donor's drawing.

## After the restart

The painter draws the filed jobs by itself. The stand-in lists live in their own folder, which the half-hourly feeder does not read, so nobody
judges them until this runs (repeat until it says nothing is left):

    HANSOLO_HOME=/mnt/d/ClaudeWork/rimmandrake/standins python3 src/RimMandrake/Utils/artpipe/builder_wishes.py deliver
    ~/.venvs/rwgfx/bin/python3 src/RimMandrake/Utils/repaint/vanilla_repaint.py judge --judges 6 --until-done

Each passed stand-in then needs its picture in the mod and its `texPath` changed; the wish's `def` and `put` name both. The passed
pictures of the game lie in `/mnt/d/ClaudeWork/rimmandrake/vanilla_repaint/passed/`; no mod reads them, and no one has decided which mod ships them.
