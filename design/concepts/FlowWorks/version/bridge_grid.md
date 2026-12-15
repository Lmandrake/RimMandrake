# The bridge and jetty grid: one standing save for every later look at FlowWorks' bridges

His order of 2026-12-15 (said.py S20261215T174619Z-9946): "Just set up a reusable savegame that shows all of that easily In a
grid so we can reuse It forever after to check things."

## The save

- Name: `FLOWWORKS_BRIDGE_GRID`. It is built by `src/RimMandrake/FlowWorks/northstar/bridge_grid.py build`, on FlowWorks'
  small list `flowworks_list`.
- It is a standing save of FlowWorks (`range_saves.json` in this folder, bay `bridge_grid`). The game's copy is under the
  game's `Saves` folder. A gzip copy is committed at `range_saves/FLOWWORKS_BRIDGE_GRID.rws.gz`;
  `python3 src/RimMandrake/Utils/range_saves.py copy FlowWorks` puts it back on a game that lacks it.
- Columns, west to east: the four looks, Scrapper, Industrial, Modern, Futuristic.
- Rows, south to north: rope bridge (one look only), timber, steel, steel grated, heavy, heavy grated, steel jetty, heavy
  jetty, timber drawbridge lowered and raised, steel drawbridge lowered and raised, and two corner rows (a steel or heavy
  bridge with a jetty off each anchor, so two decks meet at a corner).
- Each cell: the thing running east-west on the left and north-south on the right, over deep water, each end on ground; a
  jetty cell holds four jetties, one reaching each way. One colonist stands on the east-west steel deck of each column.
- The map is paused, at noon, under a clear sky. It has no hostile, wild animal, lord or game condition
  (`range_saves.py scan FlowWorks --save FLOWWORKS_BRIDGE_GRID`: 0 interferers).
- A label (`jawa/review_label`, tag `fw_bridge_grid`) names each cell's row and look; the labels are kept in the save's
  sign sidecar.
- `python3 src/RimMandrake/FlowWorks/northstar/bridge_grid.py plan` prints the cell rectangles. The offline promises
  (every deck or jetty def shown, every span square over water, every end on ground) are
  `src/RimMandrake/FlowWorks/northstar/selftest_bridge_grid.py`.

## Reload and retake every cell

Hold the game's driver lock (`python3 src/RimMandrake/rimflow/game_lock.py claim --any --for "<why>"`). Run the game on
FlowWorks' small list (`modset_builder.py --tier flowworks_list --apply`), and let `RM_GAME_INSTANCE` name the game. From
WSL, the command runs under Windows Python, because the bridge listens on Windows loopback:

```
python.exe "$(wslpath -w src/RimMandrake/FlowWorks/northstar/bridge_grid.py)" capture --load FLOWWORKS_BRIDGE_GRID
```

One picture per cell (96 px a cell, captioned with its row and look) goes to `Transient/flowworks_bridge_grid/<date_time>/`,
with `index.json`. `--only <row keys>` takes some rows; `--out <folder>` names the folder. The run takes about 45 seconds.

## Rebuild

A new bridge or jetty def turns the selftest red until a row shows it (`ROW_DEFS`) or `NOT_A_ROW` says why not. After such
a change, rebuild the grid on a fresh map, then record the new bytes:

```
python.exe "$(wslpath -w src/RimMandrake/FlowWorks/northstar/bridge_grid.py)" build --fresh-map --save FLOWWORKS_BRIDGE_GRID
python3 src/RimMandrake/Utils/range_saves.py reason FlowWorks --save FLOWWORKS_BRIDGE_GRID --reason placement --evidence "<the new row>"
python3 src/RimMandrake/Utils/range_saves.py restage FlowWorks --file "<the game's FLOWWORKS_BRIDGE_GRID.rws>" --game <Game> --evidence "<the rebuild>"
```

A save that a later scan finds with an interferer takes `--reason interferer` the same way.

The build takes about one minute.
