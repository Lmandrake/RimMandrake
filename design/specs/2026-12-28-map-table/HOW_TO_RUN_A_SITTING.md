# How to run a sitting at the Map Table

For the Conductor. The user looks at the planet in the running game, clicks a tile and says what is wrong. You type one
command; the globe changes in about 3 to 5 seconds, and the change goes on a list with the user's words. Every change can be
taken back. The user's look decides; you offer picks. Design Version 0.1.0.

Run everything from your seat clone (`/home/mandrake/rm/bench`, level with origin/main). `<sitting>` is a new short name, such as `dec28`.

## Open the table (about 2 minutes; the user can keep working until step 4)

1. Take the game: `python3 src/RimMandrake/rimflow/game_lock.py claim ArchBig --for "map table sitting" --with-owner "<the user's words>"`
2. Load the mods of the planet: `RM_GAME_INSTANCE=a python3 src/RimMandrake/Utils/modset_builder.py --tier worldmap --apply --by maptable`
   If the claim says that the companion is old, also run, with the game down: `python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance ArchBig`
3. Start it: `timeout 700 python3 src/RimMandrake/Utils/game_instance.py launch ArchBig --wait --front "map table sitting"`
   Never start it before step 2: on a list without Harmony, ArchBig hung at the start on December 28.
4. Copy the save and show the globe: `./maptable start <sitting>`. It copies `ASHKARR_NAMES_SMALL_2026-12-31`; that file is never written.

## The talk

| the user says or does | you type |
|---|---|
| clicks a tile: "what is this?" | `./maptable here` |
| "make this Abyss", "and the ring round it" | `./maptable biome here Abyss --said "<words>"`, `./maptable biome here+1 Abyss --said "..."` |
| "higher", "flat", "a mountain" | `height here +200` · `hills here flat` · `hills here mountains` |
| "this river runs the wrong way" | `river turn here` (or `river turn here <new mouth tile>`) |
| "a river from here to the sea" | `river add <source>,<mouth> Creek` (source first; it finds the way between) |
| "this creek must go" | `river remove-all here` · one tile only: `river remove here` |
| "a road", "no road" | `road add <tile>,<tile>` · `road remove here` |
| "take this mark off", "off everywhere in this biome" | `mutator remove here <mark>` · `mutator remove biome:<biome> <mark>` |
| "a landmark here", "call it ..." | `landmark set here <def> <name>` · `landmark name here <name>` · `landmark remove here` |
| "move this town", "rename it" | `place move here <tile>` · `place name here <name>` · `place add here <faction> <name>` · `place remove here` |
| "this land is called ..." | `region name here <name>` · `region new here+4 <name>` · `region label here <tile>` · `region size here 12` |
| "no, back" | `./maptable undo` (the last one) · `undo 7` (that one) · `undo <stop>` (a whole stop) |

Put `./maptable` before each. Add `--said "<the user's words, whole>"` to every edit. `<tiles>` can also be
`region:Darkreach`, `biome:RM_Wastes&arc>90`, `mutator:X`, `all`; `./maptable --help` lists every form. `arc` is the
distance in degrees from the point under the sun; past 90 is the dark.

After each edit, read what it prints. `THIS EDIT BREAKS A RULING` names the tile and the ruling: say it to the user in one
sentence, and let the user choose. `NOT DONE` means that nothing was written, and says why.

## The tour (22 stops, worst first: `TOUR.md` beside this page)

`./maptable tour` lists the stops and which are done. For each one: `./maptable go <stop>` moves the camera and prints what is
wrong and the pick. Say both in your own words. On a yes: `./maptable take <stop> --said "<words>"`. On a no: go on, or type
the user's own edit. `./maptable go <stop> 2` shows the second place of a stop. Four things to know:

- `night-repaint` changes 1,265 tiles in one edit. A judge found five places in it odd; show those places and smooth nothing over.
- Take `night-repaint` before the six stops after it: they mend what it leaves.
- Marks, rain, pollution shares and town names are hardly drawn on the globe. Point the user at the panel of the clicked tile, or say the number.
- Marks and landmark density come last. Those need the user's taste, and no command does them whole.

`./maptable shot <name>` saves a picture and prints where. `./maptable check` holds the whole planet against every ruling.

## Close the table

1. Keep the list: `./maptable land`. It commits `world/map_table/<sitting>.jsonl` and pushes it. **The list is the product.** Land it at each pause too.
2. `python3 src/RimMandrake/Utils/game_instance.py stop --force --instance ArchBig --for "the map table sitting is over"`
3. `RM_GAME_INSTANCE=a python3 src/RimMandrake/Utils/modset_builder.py --restore-own maptable`
4. `python3 src/RimMandrake/rimflow/game_lock.py release ArchBig`

The game's copy is not the finished planet: the mods of the planet are not the shipping list. The list is applied at the final paint
(`BIOME_PAINT_ONCE_AT_THE_END_1`), on a fresh copy: `./maptable start <new name>`, then
`./maptable replay world/map_table/<sitting>.jsonl --save-as <save name>`. A replay refuses whole when a tile is not as the list found it.

The lists run in this order: `dec29b.jsonl`, `rules_repaint_2.jsonl` (the repaint by the user's rules), `start_name.jsonl`, then one of `marks_on_real_planet.jsonl`
and `marks_with_islands.jsonl` (the marked places; the second one also makes the eight lone islands), then `names_on_real_planet.jsonl` (the names of
lands and seas and the mark of the Fall Line; it stands on the planet with the islands). After an edit on the ground of the
second list, make the second list again from a new dump: `repaint_boundary.md` beside this page has the command.

## The save of the campaign

A save made here lacks the people, the faiths and the goods of every mod that is not loaded. So the planet goes back into the full save as the game wrote it:

1. Save the finished planet here: `./maptable replay <the last list> --save-as <small>`.
2. `python3 src/RimMandrake/Utils/maptable/carry.py <the full save.rws> <small.rws> <a new name.rws>`. It takes the tiles, the landmarks, the regions and the names
   of the settlements, the asteroids when the small save holds more of them, and leaves every other byte.
3. Prove it: `./maptable start <a new name> --from <the new save>` and the same with the old save, each in a game that has just started. The planet reads as the
   list says, and the new save's log has no error that the old one's lacks. Then `canon.yml` may name the new save.

With no game free, a list that changes only marks, links, landmarks and the region of a tile can be written by program:
`python3 src/RimMandrake/Utils/maptable/offline.py <save.rws> world/map_table/<sitting>.jsonl <a new name.rws>`. Load the new save in a game before anybody relies on it.
`world/map_table/kiln.jsonl` (the crater of the Kiln) was the first; it stands on `ASHKARR_NAMES_SMALL_2026-12-31`.

## When something goes wrong

- **The game closed or froze.** Start it again (step 3 of the opening), then `./maptable resume <sitting>`: fresh copy, whole list, go on.
- **"Something else changed N tiles".** Somebody edited in the game itself. `./maptable adopt --said "<why>"` puts it on the list.
- **`here` says that nothing is selected.** Ask for a click on the tile, not on the label.
- **An empty panel on a clicked tile** is the stop `rivers-missing-from-the-maps`: `./maptable river mend here`.
- **The user states a new rule.** One new entry in `src/RimMandrake/Utils/maptable/promises.py` with its planted fault in
  `selftest_maptable.py`; the head of the first file says how. `./maptable check` then names every tile that breaks it.

## Tickets that join the sitting (ticket sweep 2026-12-28)

These open tickets are worldmap work. Read each with `rimflow show <ID>` before the sitting.

- `BIOME_PAINT_ONCE_AT_THE_END_1`: the final paint, which applies the list of the sitting.
- `WORLD_REMAKE_FINAL_STEP_1`
- `BIOME_LANDMARK_REFINEMENT_1`
- `WORLDMAP_DOCS_PASS_1`
- `MINERAL_MATRIX_DESIGN_ROUND_TWO_SPARSER`: the user's review of the rebuilt mineral matrix still waits.

Enforcement: none, a list of agenda items for a sitting that the Conductor runs.
