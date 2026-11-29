# BOUNDARY: his word passes the build match (`maturation.py evaluate`, clauses `build_match` and `walk_checks_stand`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation.py` (`owner_override`, the clauses `build_match`, `walk_checks_stand` and
`walk_build` in `evaluate`, `advance`, `his_word_move`, `his_word_line`, `walk_identity`, `walk_reading_identity`, and
`main`'s `show` and `next`) and `src/RimMandrake/rimflow/build_match.py` (`write_walk_reading`, command `walk-reading`). Tests of the same names:
`src/RimMandrake/rimflow/selftest_his_word_build_match.py`. The build match itself has its own page:
`design/specs/2026-11-21-rerun-only-related/boundary.md`.

Item `RIMMANDRAKE_LET_HIS_WORD_PASS_BUILD_MATCH_HE_WALKS_ON_HIS_OK`. On 2026-11-29 his card answer "My ok: walk the
current build" could not move FlowWorks from Stage 6 to Stage 7: `maturation.py advance` refused on `build_match`
("visit 15 has no Exit block to read"), because the clause had no owner override. The clause `exit_met` had one.
Item `RIMMANDRAKE_PASS_WALK_CHECKS_ON_HIS_WORD_MOVE_REFUSES`: after that fix the next move, Stage 7 to Stage 8, refused
the same event on `walk_checks_stand` ("could not look: visit 15 gives no build match (its exit reads absent)"). The
same rule now passes that clause too. Item `RIMMANDRAKE_RECORD_WALK_BUILD_SO_HIS_PASS_NOT_REFUSED`: at `his_walk` the clause
`walk_build` of the move to `passed` would refuse his pass ("visit 15's build match did not run"), because his word
replaced the visit that names the walk build. His word does not erase the build: the walk build then comes from a
reading of the staged walk itself (the walk reading), and the clause still refuses a pass that names no one build. The
larger idea (a human "this is ok" skips the automated checks) is a Pre-Design Concept,
`design/pre_design_concepts/human_ok_skips_automated_checks.md`; this page builds none of it beyond the one clause.

## ACCEPTS

- **his-owner-event.** `--owner-said OWNER:<tsn>`: an event on the OWNER shard that carries `ownerSaid` or `byCard`
  (`owner_event`).
- **a-visit-reading.** The current in-game visit's opening time (the stage record) and its evidence files under
  `version/in_game/visit_<N>/`; the build match reading of `read_ingame_exit`, or none when the visit has no Exit block;
  at `pre_human`, the reading of `walk_owed` (the checks owed, and what could not be read).

- **a-walk-reading.** `version/walk_brief/walk_build_arrival_<N>.json` (N: the record's `pre_human_arrivals`), written
  by `build_match.py walk-reading --mod M --savegame PATH`: `{mod, arrival, readings: [{at, by, mod_sha, mod_hash,
  game_build, active_mods, game, walk_game, deployed_folder, savegame, modsconfig, why[]}]}`. The writer reads files
  only (the deployed folder, Version.txt, the save's modIds, ModsConfig.xml on ArchBig), never the bridge.

## DOES NOT SURVIVE

- **a-hand-written-owner-event.** An agent that writes an OWNER event with his words and no `role_unit` (a window, not
  a launched run) passes the rule. The guard is the ledger's provenance flags and the Conductor's review of each card.
- **a-walk-reading-made-off-the-walk.** The walk reading is the staged walk's files at the moment it is written. A
  redeploy before the reading, or a second game on another list, gives a reading of that build; a reading written
  after a redeploy differs from the first and the clause refuses (two builds), but a single late reading is believed.
- **evidence-written-after-his-word-by-a-clock-skew.** The rule compares his event's `tsn` with file times on this
  machine. A clock that is wrong by more than the gap can order them wrongly.

## PROMISES (each one is owed a test of the same name)

- **his-newer-word-passes-build-match.** His OWNER event passes the clause `build_match` under the one rule that also
  passes `exit_met` (`owner_override`): the event is on the OWNER shard with his words or card, no launched run wrote it
  (no `role_unit`), and it is newer than the visit's opening and the visit's newest evidence file. His event passes no
  other clause by this rule: `steward_confirms` still refuses without the steward's word.
- **older-or-launched-word-leaves-build-match-refused.** With no OWNER event, with one older than the visit's reading,
  or with one that a launched run wrote, `build_match` refuses as it did before this page. The same rule refuses a
  launched run's event for `exit_met`.
- **move-records-checks-standing-on-his-word.** A move that passes `build_match` on his word records
  `build_match_on_his_word` on the move: his event id, the checks the build match listed to run at that moment, any
  deploy it owed first, and its reading ("visit N has no Exit block to read" when the visit has none). The move's
  journal entry, `maturation.py show` and `maturation.py next` print it in one line while the record stands at
  `pre_human` or later after that move, so a later reader sees which checks nobody ran on the walked build.
- **his-newer-word-passes-walk-checks-stand.** At `pre_human`, his OWNER event that passes `owner_override` (the same
  rule, against the current visit's opening and its newest evidence file) passes the clause `walk_checks_stand` of the
  move to `his_walk`, both when `walk_owed` names checks owed and when it could not read them. No second rule exists.
- **older-or-launched-word-leaves-walk-checks-stand-refused.** With no OWNER event, with one older than the visit's
  reading, or with one that a launched run wrote, `walk_checks_stand` refuses as it did before this page.
- **his-word-passes-no-other-walk-clause.** His event passes no other clause of that move: `walk_brief` still refuses
  with no brief, `order` still refuses a move two stages on, `version` a record for another Design Version, and `hold`
  a Conductor hold on the stage.
- **move-records-walk-checks-standing-on-his-word.** A move to `his_walk` that passes `walk_checks_stand` on his word
  records `build_match_on_his_word` on the move with `clause: walk_checks_stand`: his event id, the checks `walk_owed`
  named owed (`to_run`), what it could not read (`unread`), and its reading. The move's journal entry, `maturation.py
  show` and `maturation.py next` print it in one line (the newest such move of this arrival speaks) while the record
  stands at `his_walk` or later; when no check could be listed, the line says the checks owed could not be read.
- **his-word-walk-build-reads-the-walk-reading.** At `his_walk`, when a move of this arrival carries
  `build_match_on_his_word` (`his_word_move`, the same moves `his_word_line` reads), `walk_identity` takes the walk
  build from the arrival's walk reading, not from the visit: the clause `walk_build` of the move to `passed` passes on
  a reading whose readings all name one build with `mod_sha`, `mod_hash`, `game_build` and `active_mods`, and the pass
  record's `build` names that build and the reading's path (`walk_reading`). No second override rule exists: the
  trigger is the move that `owner_override` already let through.
- **no-walk-reading-refuses-and-names-its-command.** With his word on the arrival and no walk reading (or one that
  holds no readings, or a reading that names no one of the four fields, or a reading with its own `why`), `walk_build`
  refuses, and its observed reading, path to pass and fix name `build_match.py walk-reading --mod <Mod> --savegame`.
- **two-builds-in-the-walk-reading-refuse.** A walk reading whose readings name two builds (any of the four fields
  differs) names no walk build: `walk_build` refuses and says how many builds it names.
- **without-his-word-walk-build-reads-the-visit.** With no move of this arrival on his word, `walk_identity` reads the
  last visit as before this item, and a walk reading on disk is not read.
- **his-word-passes-no-other-pass-clause.** The walk reading passes only `walk_build`: `owner_said` still refuses with
  no OWNER event, `pass_record_new` still refuses with a pass record on disk, and `raid_bars_decided` reads as before.
- **walk-reading-command-writes-the-walk-build.** `build_match.write_walk_reading` (the `walk-reading` command) writes
  one reading of `walk_build`'s fields and the source sha whose .srchash stamps the deployed folder holds
  (`walk_source`; a deploy owed is a `why`), and, on ArchBig, a `why` when ModsConfig's list differs from the save's.
  A second call adds a second reading; it never writes over the first.
