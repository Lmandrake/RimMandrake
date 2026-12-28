# Card: a walk with him, a showing or an early look

Read before a walk, staged look or early look. The Maturation Pipeline is retired: a HanSolo build's walk follows
`hansolo.md` §Games and walks. Nothing writes that pipeline's page, starts its look (`family:walk_look`) or stages a
walk by itself.
Walk rules: `design/RimMandrake/maturation_context.md` §One walk may cover several mods, `CLAUDE.md` §Mod
development runs on small lists and §There are several live games.

## Before the walk
- Show only an item whose latest note says READY TO SHOW. Load the save the note names. The stations,
  captures and blind verdict are in `D:\ClaudeWork\rimmandrake\showings\<ITEM>\`.
- Read the item's successors and the user's later notes. When one replaces the look, build it first. Never show an
  old build.
- Hold the game with the walk save: `./pipe off game:ArchBig --why "the user's walk"` (or `game:ArchSmall`). Never switch off `stage:in_game`. The hold outlasts your bridge hold; other runs take the free game.
- A held game has no background launch guard; it returns at `./pipe on game:<name>` or OWNER hold release.
- Give the user `grid_key.md` (in the capture folder) and the save path.
- Stage every walk and look with `python3 src/RimMandrake/Utils/walk_stage.py <Mod> --game <game> --despite-hold "the user's walk"` (`--config <F>`
  for another save; passes the pipe hold above). `walk_stage.py` sets the mod list, restarts, loads, pauses and labels each station: write each
  `test_now` in `walk_stage.json` first. Use no other loader.
- A green table says nothing of the picture. `walk_stage.py` prints READY only after fresh judges read close tiles of
  every station with its LOOK and TEST NOW lines in `walk_look.passes` independent passes and no pass named a fault;
  else NOT READY lists each defect with its tile and how many passes named it (`walk_look.md` in the capture folder).
  Read a look's progress from the last look's defects that it still names, never from two fault counts. Never show a NOT READY or a `STAGED` (`--stage-only`) walk to the user. Fix
  the faults, or look again at the same captures: `python3 src/RimMandrake/rimflow/walk_look.py judge <capture folder>`.
  Page: `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md`.
- Offer a mod's walk only when this arrival's look record reads READY on the build of now
  (`design/concepts/<Mod>/version/walk_brief/walk_look_arrival_<N>.json`; `maturation.py next <Mod>` names it). Never
  offer the walk to move it on.
  Enforcement: none, no program stages or judges a walk by itself since the retirement.

## During the walk
- The user can be your hands: "spawn me one and I'll read it back" saves a quicktest and reload.
- The user's game-state sentence: run `./game --said "<his words>" <state>` at once. A restart you call: `./game --why
  "<your reason>" <state>`.
- Pin each value the user passes: `python3 src/RimMandrake/Utils/look_notes.py pin <Mod> --id <PIN_ID> --said "<the user's
  words>" --cell <cell> --path <repo path> --regex "<one group: the value>"`. The next walk brief lists a moved pin,
  old by new.
- A station fails: launch a live fixer at once as a detached worker (`detached_helper.py launch --direct`) on the
  game in view. A subagent holds this window from its restart. Name in its brief the game and `--despite-hold "the
  user's walk"` for its claim. Stay with the user and read the fixer's findings as they come. Explore, change, deploy
  and look together. File no ticket until there is more than a problem. Record and land after the user sees the fix
  work.

## After the walk
- Run `./pipe on game:ArchBig --why "walk over"` (or the game you held).
- Record each mod's verdict in the user's words (`--owner-said` or `--by-card`). The pass at the walk is the user's act.
- Append the look's defects to `design/RimMandrake/validation_holding/`. Nothing in that folder goes into a test
  or a gate until the ladder is made again.
- Each unfinished act: `rimflow direct open "<act>"`.

## A look while he is away
Save the staged look as a keeper save named in the item's note. Release the game at once. Never park the game, hold the bridge or stop a visit for the look. When the user sits down, restage it.
Enforcement: none, no program sees a look staged for later.

## The early look
- When the user is present and the page shows "early look ready", offer a short look at the unfinished build.
  Use the game and save that the line names, with its grid key. Never hold a game or a stage for it.
- No time: `python3 src/RimMandrake/rimflow/early_look.py skip <Mod> --why "<his words or: no time>"`.
- After the look: `python3 src/RimMandrake/rimflow/early_look.py looked <Mod> --findings "<his words>"`, then land
  the record with `./publish`. The findings go to the next builder and move no stage.
