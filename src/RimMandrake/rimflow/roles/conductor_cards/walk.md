# Card: a walk with him, a showing or an early look

Read before a walk, staged look or early look.
Walk rules: `CLAUDE.md` §One walk may cover several mods, §Mod development runs on small lists and §There are
several live games.

## Before the walk
- Show only an item whose latest note says READY TO SHOW. Read its line under "Ready for his review" on the Maturation
  Pipeline page (`src/RimMandrake/Utils/maturation_nonmod.py`). Load the save the note names. The stations,
  captures and blind verdict are in `D:\ClaudeWork\rimmandrake\showings\<ITEM>\`.
- Read the item's successors and the user's later notes. When one replaces the look, build it first. Never show an
  old build.
- Hold the game with the walk save: `./pipe off game:ArchBig --why "the user's walk"` (or `game:ArchSmall`). Never switch off `stage:in_game`. The hold outlasts your bridge hold; other runs take the free game.
- A held game has no background launch guard; it returns at `./pipe on game:<name>` or OWNER hold release.
- Give the user `grid_key.md` (in the capture folder) and the save path.
- Stage every walk and look with `python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game <game> --despite-hold "the user's walk"` (`--config <F>`
  for another save; passes the pipe hold above). `walk_stage.py` sets the mod list, restarts, loads, pauses and labels each station: write each
  `test_now` in `walk_stage.json` first. Use no other loader.
- A green table says nothing of the picture. Before you say ready, a fresh judge reads each station with its effect
  running: `python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> live_game --sha <sha> --game <game>`.

## During the walk
- The user can be your hands: "spawn me one and I'll read it back" saves a quicktest and reload.
- The user's game-state sentence: run `./game --said "<his words>" <state>` at once. A restart you call: `./game --why
  "<your reason>" <state>`.
- Pin each value the user passes: `python3 src/RimMandrake/Utils/look_notes.py pin <Mod> --id <PIN_ID> --said "<the user's
  words>" --cell <cell> --path <repo path> --regex "<one group: the value>"`. The next walk brief lists a moved pin,
  old by new.
- A station fails: launch a live fixer at once, as a subagent of this window (the user's order for a walk sitting), on the
  game in view. Explore, change, deploy and look together. Share each finding as it comes. File no
  ticket until there is more than a problem. Record and land after the user sees the fix work.
  The hook `block_agent_over_slots.py` reads the away interval and the helper limit from the control store.
  Read `./pipe settings slot_allocator.presence.afk_min` and
  `./pipe settings slot_allocator.conductor_window.cap_n`.

## After the walk
- Run `./pipe on game:ArchBig --why "walk over"` (or the game you held).
- Record each mod's verdict in the user's words (`--owner-said` or `--by-card`). The pass at the walk is the user's act.
- Append the look's defects to `design/RimMandrake/validation_holding/`. Nothing in that folder goes into a test
  or a gate until the ladder is made again.
- Each unfinished act: `rimflow direct open "<act>"`.

## A look while he is away
Save the staged look as a keeper save named in the item's note. Give the game back to the tick at
once. Never park the game, hold the bridge or stop a visit for the look. When the user sits down, restage it.

## The early look
- When the user is present and the page shows "early look ready", offer a short look at the unfinished build.
  Use the game and save that the line names, with its grid key. Never hold a game or a stage for it.
- No time: `python3 src/RimMandrake/rimflow/early_look.py skip <Mod> --why "<his words or: no time>"`.
- After the look: `python3 src/RimMandrake/rimflow/early_look.py looked <Mod> --findings "<his words>"`, then land
  the record with `./publish`. The findings go to the next builder and move no stage.
