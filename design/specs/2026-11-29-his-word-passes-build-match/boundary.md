# BOUNDARY: his word passes the build match (`maturation.py evaluate`, clauses `build_match` and `walk_checks_stand`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation.py` (`owner_override`, the clauses `build_match` and `walk_checks_stand` in
`evaluate`, `advance`,
`his_word_line`, and `main`'s `show` and `next`). Tests of the same names:
`src/RimMandrake/rimflow/selftest_his_word_build_match.py`. The build match itself has its own page:
`design/specs/2026-11-21-rerun-only-related/boundary.md`.

Item `RIMMANDRAKE_LET_HIS_WORD_PASS_BUILD_MATCH_HE_WALKS_ON_HIS_OK`. On 2026-11-29 his card answer "My ok: walk the
current build" could not move FlowWorks from Stage 6 to Stage 7: `maturation.py advance` refused on `build_match`
("visit 15 has no Exit block to read"), because the clause had no owner override. The clause `exit_met` had one.
Item `RIMMANDRAKE_PASS_WALK_CHECKS_ON_HIS_WORD_MOVE_REFUSES`: after that fix the next move, Stage 7 to Stage 8, refused
the same event on `walk_checks_stand` ("could not look: visit 15 gives no build match (its exit reads absent)"). The
same rule now passes that clause too. The
larger idea (a human "this is ok" skips the automated checks) is a Pre-Design Concept,
`design/pre_design_concepts/human_ok_skips_automated_checks.md`; this page builds none of it beyond the one clause.

## ACCEPTS

- **his-owner-event.** `--owner-said OWNER:<tsn>`: an event on the OWNER shard that carries `ownerSaid` or `byCard`
  (`owner_event`).
- **a-visit-reading.** The current in-game visit's opening time (the stage record) and its evidence files under
  `version/in_game/visit_<N>/`; the build match reading of `read_ingame_exit`, or none when the visit has no Exit block;
  at `pre_human`, the reading of `walk_owed` (the checks owed, and what could not be read).

## DOES NOT SURVIVE

- **a-hand-written-owner-event.** An agent that writes an OWNER event with his words and no `role_unit` (a window, not
  a launched run) passes the rule. The guard is the ledger's provenance flags and the Conductor's review of each card.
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
