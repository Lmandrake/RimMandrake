# Card: a walk with him, or a staged look

Read before a walk or a staged look. A HanSolo walk has its own manual: `hansolo.md` §Games and walks, `~/hansolo/SOLOWALK.md`.
Its tools keep the game for the walk from the set-up to `walk.py end`, held or not. Never release a set-up's hold by hand: run
`walk.py begin` inside it. Enforced by: `game_lock.py` (`keep --walk`, `run --hand-over`).
Rules: `CLAUDE.md` §Mod development runs on small lists and §There are several live games.

## Before
- Read the item's successors and the user's later notes. When one replaces the look, build it first. Never show an
  old build.
- Hold the game with the walk save: `./pipe off game:ArchBig --why "the user's walk"` (or `game:ArchSmall`). The hold
  outlasts your bridge hold; other runs take the free game. `walk_stage.py` writes this hold at READY when none stands.
- A held game has no background launch guard; it returns at `./pipe on game:<name>` or OWNER hold release.
- A held game is heard once its window is in front, its music never; it is silent again at the same release and at every start.
  Read it with `python3 src/RimMandrake/Utils/launch_behind.py sound <game>`. Enforced by: `launch_behind.py`, `selftest_launch_behind.py`.
- Stage it with `python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game <game> --despite-hold "the user's walk"`
  (`--config <F>` for another save). `walk_stage.py` sets the mod list, restarts, loads, pauses and labels each station:
  write each `test_now` in `walk_stage.json` first. Use no other loader.
- `walk_stage.py` READY says nothing of the picture. Show the captures to a fresh judge (`rm-judge`) and fix the faults
  before the user walks the save. Never show a NOT READY or a `STAGED` (`--stage-only`) walk to the user.
- Give the user `grid_key.md` (in the capture folder) and the save path.

## During
- The user can be your hands: "spawn me one and I'll read it back" saves a quicktest and reload.
- The user's game-state sentence: run `./game --said "<his words>" <state>` at once. A restart you call: `./game --why
  "<your reason>" <state>`.
- A station fails: launch a live fixer at once as a detached worker (`detached_helper.py launch --direct`) on the
  game in view. A subagent holds this window from its restart. Name in its brief the game and `--despite-hold "the
  user's walk"` for its claim. Stay with the user and read the fixer's findings as they come. Explore, change, deploy
  and look together. File no ticket until there is more than a problem. Record and land after the user sees the fix
  work.

## After
- Run `./pipe on game:ArchBig --why "walk over"` (or the game you held).
- Record each mod's verdict in the user's words (`--owner-said` or `--by-card`). The pass at the walk is the user's act.
- Each unfinished act: `rimflow direct open "<act>"`.

## A look while he is away
Save the staged look as a keeper save named in the item's note, and give the game back at once. Never park the game or
hold the bridge for the look. When the user sits down, restage it.
