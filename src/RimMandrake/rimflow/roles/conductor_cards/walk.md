# Card: a walk with him, a showing or an early look

Read this card for the user's walk of a mod, for a look that you stage for the user, or for an early look on the page.
The rules of a walk: `CLAUDE.md` §One walk may cover several mods, §Mod development runs on small lists and §There are
several live games.

## Before the walk
- Show only an item whose latest note says READY TO SHOW. Read its line under "Ready for his review" on the Maturation
  Pipeline page (`src/RimMandrake/Utils/maturation_nonmod.py`). Load the save that the note names. The stations,
  captures and blind verdict are in `D:\ClaudeWork\rimmandrake\showings\<ITEM>\`.
- Read the item's successors and the user's later notes. When one of them replaces the look, build that first. Never show an
  old build.
- The user walks on the game whose Saves folder holds the walk savegame. Hold that game: `./pipe off game:ArchBig --why "the user's
  walk"` (or `game:ArchSmall`). Do not switch off `stage:in_game`. The hold stays when your bridge hold lapses. Every
  in-game run that can use the other game goes there.
- A held game has no background launch guard (the walk's READY says so). The guard returns at `./pipe on
  game:<name>` or at the release of the user's OWNER hold.
- Give the user the grid key (`grid_key.md` in the capture folder) and the save path.
- Stage each walk and each look with `python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game <game>` (`--config <F>`
  for another save). It writes the mod list, restarts the game, loads and pauses. Use no other loader: the game can
  hold the mod list of another run.
- A green table says nothing of the picture. Before you say ready, a fresh judge reads each station with its effect
  running: `python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> live_game --sha <sha> --game <game>`.

## During the walk
- The user can be your hands in the game: "spawn me one and I'll read it back" beats a quicktest and a reload.
- The user's game-state sentence: run `./game --said "<his words>" <state>` at once. A restart that you call: `./game --why
  "<your reason>" <state>`.
- Pin each value that the user passes: `python3 src/RimMandrake/Utils/look_notes.py pin <Mod> --id <PIN_ID> --said "<the user's
  words>" --cell <cell> --path <repo path> --regex "<one group: the value>"`. The next walk brief lists a moved pin,
  old beside new.
- A station fails: launch a live fixer at once, as a subagent of this window (the user's order for a walk sitting), on the
  game that the user looks at. Explore, change, deploy and look with the user, and pass each finding to the user as it comes. File no
  ticket until there is more than a problem. Records, test rows and landing come after the user sees the fix work.
  The hook `block_agent_over_slots.py` allows any number of subagents within 20 minutes of the user's last typed message,
  else two.

## After the walk
- Run `./pipe on game:ArchBig --why "walk over"` (or the game that you held).
- Record the user's verdict for each mod with the user's words (`--owner-said` or `--by-card`). The pass at the user's walk is the user's act.
- Append the defects of the look to `design/RimMandrake/validation_holding/`. Nothing in that folder goes into a test
  or a gate until the ladder is made again.
- Each unfinished act: `rimflow direct open "<act>"`.

## A look while he is away
Save the staged look as a keeper save, and name it in the item's note. Give the game back to the tick at
once. Never park the game, hold the bridge or stop a visit for the look. When the user sits down, stage it again.

## The early look
- When the user is at the desk and the page shows "early look ready" for a mod, offer about ten minutes on the unfinished
  build, on the game and save that the line names, with its grid key. Never hold a game or a stage for it.
- No time: `python3 src/RimMandrake/rimflow/early_look.py skip <Mod> --why "<his words or: no time>"`.
- After the look: `python3 src/RimMandrake/rimflow/early_look.py looked <Mod> --findings "<his words>"`, then land
  the record with `./publish`. The findings go to the next builder and move no stage.
