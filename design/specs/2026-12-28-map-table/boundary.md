# BOUNDARY: the Map Table, live edits of the planet with the user looking, Design Version 0.1.0

Code: `src/RimMandrake/Utils/maptable/cli.py`, `src/RimMandrake/Utils/maptable/edits.py`, `src/RimMandrake/Utils/maptable/game.py`, `src/RimMandrake/Utils/maptable/planet.py`, `src/RimMandrake/Utils/maptable/promises.py`, `src/RimMandrake/Utils/maptable/pump.py`, `src/RimMandrake/Utils/maptable/record.py`,
`src/RimMandrake/Utils/maptable/needs.py` (what the ground of a mark must be; its table is `mark_needs.csv` beside it), `src/RimMandrake/Utils/maptable/carry.py` (the planet of the small list into a copy of the full save),
`src/RimMandrake/Utils/maptable/offline.py` (a list of edits into a copy of a save, with no game).
Tests: `src/RimMandrake/Utils/maptable/selftest_maptable.py`, `src/RimMandrake/Utils/maptable/selftest_needs.py`, `src/RimMandrake/Utils/maptable/selftest_carry.py`, `src/RimMandrake/Utils/maptable/selftest_offline.py`. Launcher: `./maptable`. The one page to work from is
`HOW_TO_RUN_A_SITTING.md`; the tour is `tour.json`, and `TOUR.md` is that file to read.
Order: the user's words S20261228T215723Z-2137 (`rimflow said list`). Line: `RIMMANDRAKE_FINALIZE_THE_ASH_KARR_WORLDMAP_WITH_HIM_MAP_TABLE`.
The game side (reading and writing whole tiles) has its own page: `design/specs/2026-12-28-world-tile-state/boundary.md`.

## ACCEPTS (the only inputs this is built for)

- **one-planet.** The hand-made world save of Ash'karr, loaded as a copy. The tool makes no world.
- **one-hand.** One sitting at a time on one machine. The open sitting is one file in agent storage.
- **a-small-list.** The mod list `worldmap` of `modset_builder.py`. A save made on it lacks what absent mods own; `carry.py` brings its planet into a copy of the full save.

## DOES NOT SURVIVE (not promised)

- **a-finished-planet.** The product is the list of edits. The final paint applies it on the shipping list.
- **an-edit-made-by-hand-in-the-game.** The next edit stops and names it; it goes on the list only by `adopt`.
- **new-regions-after-a-restart.** A list whose new regions get other numbers in the new game cannot be resumed; the tool says so.
- **taste.** The checker decides only what a program can. Names, density and beauty are the user's.

## PROMISES (each one is owed a test of the same name)

- **an-edit-shows-at-once-and-keeps-his-words.** Each edit redraws the globe once and adds one row to the list: the tiles, before, after, his words.
- **undo-gives-the-first-planet-back.** Undoing every edit gives every tile, place and region back as it was.
- **undo-never-eats-a-later-edit.** An undo puts back only what its edit changed. When a later edit changed the same thing, the undo is refused and names that edit.
- **one-word-does-a-stop-and-one-word-takes-it-back.** `take <stop>` does all edits of a stop, and `undo <stop>` takes back those and no other.
- **the-list-gives-the-same-planet-again.** A replay of the list on a fresh copy gives the same tiles, places and regions, undone edits left out.
- **a-sitting-goes-on-after-the-game-closed.** `resume` does the list again on a fresh copy, and edits and undo go on from there.
- **other-ground-is-refused-whole.** When one tile is not as the list found it, a replay writes nothing.
- **a-change-from-outside-is-named.** When something else changed a tile, the next edit is refused and says so, and `adopt` puts the change on the list.
- **no-click-no-write.** With no tile selected, an edit of `here` writes nothing, in the game or on the list.
- **the-base-save-is-never-written.** `start` loads a copy, refuses a name that is taken, and leaves the bytes of the base save as they were.
- **the-copy-keeps-its-areas.** An area of a mod that the running game does not have is left out of the copy, and the tool names it. With such an area in it, the game throws away every area of the map, the map never finishes its load, and each later save keeps the loss.
- **a-broken-ruling-is-named-with-its-tile.** Each ruling is red on its planted fault with the tile named, and green on a planet that keeps the rulings.
- **a-ruling-without-a-planted-fault-is-refused.** A new entry in `promises.py` with no planted fault turns the tests red.
- **a-check-that-throws-is-not-a-pass.** A ruling whose check fails to run reads as a fault that says NOT READ.
- **a-river-edit-leaves-a-river-that-flows.** No add, turn or remove makes a step without a direction, or a link with one end; such an edit is refused. A step may fall by more than one, where a river splits and joins again. A river that has a flat step from before can still be edited.
- **the-river-of-the-globe-is-on-the-map.** A river edit keeps the mark that lays the river on the local map, and takes it off where no river shows.
- **the-heat-follows-the-height.** A change of height moves the heat by the ruled 5.5 degrees for each kilometre.
- **each-stop-can-be-shown-and-done.** Every stop of the tour has a real tile, a sentence of what is wrong, a pick, and commands that exist.
- **the-tour-page-says-the-tour-of-today.** `TOUR.md` is what `tour --page` writes from `tour.json`.
- **every-mark-is-true-of-its-tile** (`selftest_needs.py`). Each landmark and each mutator stands on ground that has what it needs: the biome, the heat, the hills, the water beside it, and for a landmark its own mutator. `mark_needs.csv` has one row for each kind; a kind with no row is a fault. The mend takes a false mark away, and a shore or a mountain gets the shape that its neighbours make.
- **the-planet-is-carried-and-all-else-stays** (`selftest_carry.py`). `carry.py` takes the tiles, the landmarks, the regions and the names of the settlements from the save of the small list, and the asteroids when that save holds more of them than the full one, and leaves every other byte of the full save. No asteroid goes on the place of another thing in orbit: an old one stays where it was, a new one is left out, and the program says how many. It writes a new file only, and refuses a save of another form.
- **a-list-is-written-without-a-game-or-refused** (`selftest_offline.py`). `offline.py` writes the marks, links, landmarks and regions of the tiles that a list names, and leaves every other tile and byte of the save. It refuses a save that is not as the list found it, an edit of any other field, a change of a landmark that is there, a settlement, and the name of a region. It reads the new save back before it writes the file. Danger: a save that is wrong in one tile and looks right.

## LIMITS

- **call.** `CALL_S` 900 s for one call to the game, the class `bridge_call` of `time_budget.py`. Danger: a dead game holds the command with no end. The longest call, the load of the world save, took under 17 s.
- **menu.** `MENU_S` 120 s for the game to go to its menu. Danger: the same. It takes under 10 s.
- **picture.** `SHOT_S` 60 s for a picture to land. Danger: the same. It takes under 3 s.
- **ask.** `ASK_S` 60 s for a small helper program (a path, the storage root). Danger: the same. Each answers in about half a second.
- **land.** `LAND_S` 3600 s for `land`. Danger: a push that hangs holds the sitting.
