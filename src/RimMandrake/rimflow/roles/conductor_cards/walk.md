# Card: a walk with him, a showing or an early look

Read this card when he sits down to walk a mod, when you stage a look for him, or when the page shows an early look.
The rules of a walk: `CLAUDE.md` §One walk may cover several mods, §Mod development runs on small lists and §There are
several live games.

## Before the walk
- Show only an item whose latest note says READY TO SHOW. Read its line under "Ready for his review" on the Maturation
  Pipeline page (`src/RimMandrake/Utils/maturation_nonmod.py`). Load the save that the note names. The stations,
  captures and blind verdict are in `D:\ClaudeWork\rimmandrake\showings\<ITEM>\`.
- Read the successors of the item and his later notes on the subject. When a successor or a later note replaces the
  look, build that first. Never show an old build.
- He walks on the game whose Saves folder holds the walk savegame. Hold that game: `./pipe off game:ArchBig --why "his
  walk"` (or `game:ArchSmall`). Do not switch off `stage:in_game`. The hold stays when your bridge hold lapses. Every
  in-game run that can use the other game goes there.
- The background launch guard is off for a held game: the walk's READY says so, and it comes back at `./pipe on
  game:<name>` or the release of his OWNER hold, if the game still runs.
- Give him the grid key (`grid_key.md` in the capture folder) and the save path.
- Stage each walk and each look with `python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game <game>` (`--config <F>`
  for another save). It writes the mod list, restarts the game, loads and pauses. Use no other loader: the game can
  hold the mod list of another run.
- A green table says nothing of the picture. Before you say ready, a fresh judge reads each station with its effect
  running: `python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> live_game --sha <sha> --game <game>`.

## During the walk
- He can be your hands in the game: "spawn me one and I'll read it back" beats a quicktest and a reload.
- His game-state sentence: run `./game --said "<his words>" <state>` at once. A restart that you call: `./game --why
  "<your reason>" <state>`.
- Pin each value that he passes: `python3 src/RimMandrake/Utils/look_notes.py pin <Mod> --id <PIN_ID> --said "<his
  words>" --cell <cell> --path <repo path> --regex "<one group: the value>"`. The next walk brief lists a moved pin,
  old beside new.
- A station fails: launch a live fixer at once, as a subagent of this window (his order for a walk sitting), on the
  game that he looks at. Explore, change, deploy and look with him, and pass each finding to him as it comes. File no
  ticket until there is more than a problem. Records, test rows and landing come after he has seen the fix work.
  The hook `block_agent_over_slots.py` allows any number of subagents within 20 minutes of his last typed message,
  else two.

## After the walk
- Run `./pipe on game:ArchBig --why "walk over"` (or the game that you held).
- Record his verdict for each mod with his words (`--owner-said` or `--by-card`). The pass at his walk is his act.
- Append the defects of the look to `design/RimMandrake/validation_holding/`. Nothing in that folder goes into a test
  or a gate until the ladder is made again.
- File the unfinished joint work as one item.

## A look while he is away
Save the staged look as a keeper save, and name the save in the note of the item. Give the game back to the tick at
once. Never park the game, hold the bridge or leave a visit stopped for the look. When he sits down, stage it again.

## The early look
- When he is at the desk and the page shows "early look ready" for a mod, offer about ten minutes on the unfinished
  build, on the game and the save that the line names, with its grid key. Never hold a game or a stage for it.
- No time: `python3 src/RimMandrake/rimflow/early_look.py skip <Mod> --why "<his words or: no time>"`.
- After the look: `python3 src/RimMandrake/rimflow/early_look.py looked <Mod> --findings "<his words>"`, then land
  the record with `./publish`. The findings go to the next builder and move no stage.
