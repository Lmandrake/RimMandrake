# BOUNDARY: the tick takes the game-only exit itself, after the version's offline Problems (maturation_autonomy.py _road_back, version_bugs, gameonly_and_land, execute; maturation_dispatch.py pilot_holders; Stage 6 game items), Design Version 0.2.0

Code: `src/RimMandrake/rimflow/maturation_autonomy.py` (`_road_back`, `version_bugs`, `read_version_bugs`,
`gameonly_key`, `gameonly_and_land`, the `autogameonly` act in `resolve` and `execute`, `fixer_brief` for
`fix_for="version"`) and `src/RimMandrake/rimflow/maturation_dispatch.py` (`pilot_holders`, `road_back_holder` with a `game`, `NO_SLOT_AUT`), and,
from version 0.2.0, the Stage 6 end of `_road_back` with `game_items_run` in `maturation_autonomy.py`, and in
`maturation_dispatch.py` the in-game launch's `game_items` in `execute` (its `game_item_runs` booking),
`launch_stage` and `game_items_text`. **This page covers only what the tick does when every open road-back item
needs a game: at an offline stage, and at Stage 6 once their fixer runs are spent.** Item
`RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS`. Measured 2026-11-20: FlowWorks sat at Stage 3
(offline_build) for 515 minutes with 10 open road-back items, all `game-up` or `bridge`. The tick read `game_only` and only
printed `maturation.py advance FlowWorks --to in_game --game-only ...` for a hand, though a read-only evaluate of that
move passed every clause. The blind-exit reader (`design/specs/2026-11-19-maturation-game-only-blind-exit/boundary.md`)
is a separate page. Version 0.2.0, item `RIMMANDRAKE_BUILD_TICK_STARTS_LIVE_RUN_WHEN_FIXER_SPENT_NEEDS_GAME`,
written 2026-12-06: the tick paused Graffiti at Stage 6 (`fixer_spent`, 21:29Z) on one road-back item that
only the running game shows, whose one offline fixer run could not see it, while ArchBig and ArchSmall were
free; visit 2 sat 45 min with 5 checks owed until the Conductor launched a run by hand. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_tick_game_only_exit.py`.

## ACCEPTS (the only inputs these parts are built for)

- **a-game-only-road-back.** An open `s["road_back"]` whose items (`M.ledger_items_caused_by`: `{id, needs}`) all have
  `needs` in `M.LIVE_NEEDS`, on a row whose stage is in `M.OFFLINE_STAGES`.
- **a-version-problem.** A ledger item of kind `bug` whose title starts `<mod id> <version>` followed by a character that
  is not a word character or a dot (`FlowWorks 0.1.0, Convergent (a Problem): ...`), in no live-game window.
- **an-act-booking.** `st["mods"][mod]["steward"][<ver>|<stage>|game_only|<sha12 of the sorted ids>]`, as `execute`
  books it: `at`, `failed`, `tries`, `items`, `landed`.

## DOES NOT SURVIVE (not handled)

- **a-problem-titled-by-display-name.** A version Problem titled by the mod's display name (`Gimme Some Slack 0.1.1: ...`)
  and not by its id is not read as the version's, so the exit does not wait on it.
- **a-problem-of-another-kind.** A version Problem filed as kind `task` or `owed` is not read; the review files Problems
  as kind `bug`.
- **a-move-that-writes-outside-the-mod.** A move whose writes land outside `design/concepts/<mod>/` (its top-level files,
  `version/` top level and `ledger/`) is landed and put back only for the files inside those folders.

## PROMISES (each one is owed a test of the same name)

- **game-only-road-back-takes-the-exit.** With no open version Problem, the row is the act `autogameonly` (`aut` and
  `decision`), with `game_only_items` the open ids, a steward key `<ver>|<stage>|game_only|...`, no `fix_item` and no
  Needs Conductor line. The act is in `ACTS` and in `NO_SLOT_AUT`, so it takes no run slot.
- **a-record-not-sent-from-stage6-takes-no-exit.** The exit is taken only when the record holds a move from `in_game`
  (`M.came_from_stage6`, the rule the move's `game_only` clause reads too). On a record that holds none (a road back that
  outlived its version: Pyrelands 0.3.0 came to `offline_build` from preflight under a 0.2.0 road back) or that cannot be
  read, the game-only items hold nothing: the row names them in `game_only_items`, takes no act, and the stage runs.
- **version-bug-goes-before-the-exit.** With an open version Problem, the row is a `fixer` on it with `fix_for` set to
  `version`, and no exit is taken. Its brief is the version-Problem brief: it is never told to drop the item, and it never
  takes the bridge.
- **spent-version-bug-holds-the-exit.** When every open version Problem has had its one fixer run, the row reads
  `fixer_spent` with no `aut`. Its Needs Conductor line names the Problems and the hand move (`--game-only`).
- **unreadable-version-bugs-take-no-exit.** When the version Problems cannot be read, the row reads `blind` and takes no
  act.
- **version-bugs-read-by-title-kind-and-needs.** `version_bugs` returns only open items of kind `bug` in no live window
  whose title starts `<mod> <ver>`, not `<mod> <ver>1` and not another mod's. They are ordered by `created_index`. With
  no version, it returns None.
- **act-advances-and-lands.** `gameonly_and_land` moves the record to `in_game` by `DISPATCH`, with `game_only` confirmed
  on the named ids. It lands, in one landing, the stage record, `journal.md` and the other files the move wrote, all
  under `design/concepts/<mod>/`.
- **a-file-git-ignores-is-never-landed.** A file the move writes that git ignores (its own `.stage_move.lock`) is not
  handed to the landing. Measured 2026-11-20 9:24 PM PST: land.sh refused FlowWorks' whole game-only exit for that file.
- **unlanded-act-puts-files-back.** When the landing fails, every file the move changed is put back byte for byte, every
  new file is removed, and the act raises.
- **refused-act-raises-and-writes-nothing.** A move that `maturation.advance` refuses (here an open sibling item left
  unnamed: the `game_only` clause) raises with the refused clause. It writes no file and lands nothing.
- **execute-books-the-act-once.** `execute` runs the act once and books it under its steward key, with the items and the
  landing's line. The row reads `launched`.
- **pilot-holder-waits-for-the-version-problem-fixer.** At an offline stage, a pilot mod whose open road-back items all
  need a game, and whose version Problem still has its fixer run owed, gets no holder launch: its version-Problem
  `fixer` row stays as the autonomy layer wrote it. The fixer may change the build that the game-only items test.
- **a-spent-game-only-set-goes-to-a-free-game.** At an offline stage, a pilot mod whose open road-back items all need a
  game, and whose version Problems are spent (`fixer_spent`), gets one live holder run on those items, on the first
  free game by `pick_game` (`design/specs/2026-11-20-per-game-hold-own-install/boundary.md`). A game that a live
  in-game run drives, or that a launch of this tick took, is not free. The row reads `launch`, names the game in its
  why and in `holder_game`, and keeps no PAUSED Needs Conductor line. Why: when the version Problems are spent, no act
  of the pipeline changes the build, so the game-only items no longer wait for a changing build; they waited only for
  a hand. Measured 2026-11-20 8:19 PM PST: FlowWorks held 10 game-only items behind one spent Problem (an owner look at
  water colour), game a drove the Pyrelands visit, and game b was free, and nothing sent work to game b.
- **no-free-game-names-each-game.** When no game is free for that run, the row reads `no_game_free`, a wait (`WAIT`)
  that ends by itself when a game frees, with no Needs Conductor line. Its why and its `waits_on` name each game and
  the reason it cannot take the run. They never say "the live game".
- **the-offline-holder-run-drives-its-named-game.** `road_back_holder` with a `game` at an offline stage starts the run
  on that game: the live brief, the game's own section (`game_instance.brief`) and `RM_GAME_INSTANCE` for that game, and
  its launch line names the game. It does not refuse the game-only items.
- **a-spent-live-set-at-stage6-goes-with-the-visit-to-a-free-game.** At Stage 6 (`M.game_takeable`), when every
  open road-back item that holds the mod has `needs` in `M.LIVE_NEEDS` and has had its one fixer run, and no live
  run since the road back opened has carried them all (`game_item_runs`), the road back does not pause the mod:
  `_road_back` returns False with `row["game_items"]`, and the stage's own decision stands. That decision is the
  owed visit's driver from `decide_ingame`, on the first free game by `pick_game`, under every hold, switch, stage
  ceiling and spend stop it reads. `execute` passes the items to the launch, books the run in `game_item_runs`, and
  `launch_stage` opens the driver's brief with the items (`game_items_text`). When no game is free, the row stays
  `bridge_held`, a wait whose why names each game and its reason, with no Needs Conductor line. Once a run that
  carried them has ended with them still open, the row reads `fixer_spent`, the pause, as before. A run that
  carries them and is live keeps the row `live`.

Later lists beside this page: `polish.md` (two lines); `next_version.md` (none yet).
