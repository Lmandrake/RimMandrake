# BOUNDARY: one blind round per mod version, new tests only, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation.py` (`round_scope`, `scoped_offline_bars`, `left_blind_forward`,
`no_round_why`, the `one_round` clause of `evaluate`, the round counter in `advance`, the round reading in
`blind_facts`, the in-scope bars in `read_exit`, and the scope, exit and one-round text of `blind_brief_text`),
`src/RimMandrake/rimflow/maturation_autonomy.py` (the `cycle_limit` route), `src/RimMandrake/rimflow/pipeline_control.py`
(the `blind_cycles_total` reading) and `src/RimMandrake/rimflow/maturation_dispatch.json`
(`blind_auto_cycles_per_visit`).
Item: `RIMMANDRAKE_TRIM_BLIND_CHALLENGE_ONE_ROUND_NEW_TESTS_ONLY`, written 2026-11-30. His card of 11:58 PM PST
2026-11-29 (OWNER:1796025599905464933): "One round, new tests only (Recommended)". The one-week study
(`design/specs/2026-11-29-one-week-of-mods/one_page.md` §4) measured 5 blind cycles in the week, 2 to 12 h each, with
9 Problems found, all against a check, and 0 faults in a mod.
Ruling: `design/RimMandrake/standing_rulings.md` §One blind round per mod version, new tests only.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_blind_one_round.py`.

## ACCEPTS (the only inputs this is built for)

- **a-stage-record.** `version/stage_record.json` as `maturation.py` writes it. A version that `next-version` opened
  names its previous version in `seeded.from_version`. A record with no `seeded.from_version` is a first version.
- **a-passed-previous-version.** The previous version's pass commit carries the git tag `mod/<Mod>/v<version>`
  (`PASS_TAG`). The tag holds that version's `version/test_table.json` and the bar sources that its bars name
  (`tree.json`, `record.json`).
- **a-test-table.** `version/test_table.json` with `bars[]` (`id`, `source`, `proves_at`, `decides`,
  `offline_decides`) and `tests{}` (`kind`, `stage`, `file`, `command`, `reads`).

## DOES NOT SURVIVE (not promised)

- **a-bar-renamed.** A bar whose id changed reads as a new bar, and its old id is gone. The round challenges it. That
  costs a round's share of time, and nothing slips.
- **a-change-in-code-only.** A bar whose words, stage and checks are unchanged is out of scope, even when the code
  that its checks read changed. This is the cost that his card names: "an older weak test is not challenged again".
  The judge certificate still asks every offline decider green on the build at the door (`certificate`).
- **words-outside-the-word-keys.** The words of a bar are the first of `experience`, `text`, `statement`,
  `criterion` and `what` on the node of its id in its source file. A change elsewhere in that node does not put the
  bar in scope.

## PROMISES (each one is owed a test of the same name)

- **a-bar-reads-its-words-from-an-inventory-node.** A record.json inventory node holds its bar's words under `what`;
  `_node_words` reads them, so a bar whose inventory words changed is in scope and the blind judge gets the words, not
  the bar's id. ExplosiveKnockback 0.3.0, 2026-12-06: without `what`, 43 of the look's 72 bars reached the judge as
  their bare id, and the round missed `blast_show_scales_with_damage` and `blast_show_switches_off_clean`, whose words
  changed (VERSION.json `bars_changed`).
- **a-first-version-challenges-every-bar.** For a record with no previous version, `round_scope` puts every bar of the
  table in scope, and the brief and the exit read every offline bar.
- **a-next-version-challenges-only-new-or-changed-bars.** For a next version, `round_scope` puts a bar in scope when
  it is absent from the previous version's table, when its words changed, when its `proves_at` or deciders changed, or
  when one of its deciders is new or its `kind`, `stage`, `file`, `command` or `reads` changed. Every other bar is out
  of scope. `read_exit` checks only the offline bars in scope. An out-of-scope offline bar that reads red in the block
  or has no rerun row does not hold the exit.
- **an-unreadable-previous-version-narrows-nothing.** When the previous version's tag or table cannot be read, every
  bar is in scope, and the reading names why (`could_not_look`). A failure to look never narrows the round.
- **the-brief-names-the-scope.** The blind brief lists each bar in scope with its reason, names the bars out of scope
  as not challenged in this round, and asks lane 1, the reruns, the planted faults and the Exit block for the bars in
  scope only.
- **the-brief-of-a-homed-mod-names-its-code-in-its-homes.** For a mod built inside other mods' folders
  (`design/concepts/<Mod>/code_home.json`), the blind brief names the mod's kernels, settings and defs in its homes
  (each home's `only`, or its whole folder) and no other file of those folders (item
  `RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`).
- **no-second-round-opens-on-its-own.** After the round of a version has a record, a move into the blind challenge that
  would open a second round is refused (clause `one_round`) unless `--conductor-decision` names the Conductor's call.
  The Dispatch step launches at most one automatic round per visit (`blind_auto_cycles_per_visit` 1).
- **a-re-entry-after-the-round-opens-no-round.** A move into the blind challenge from another stage, when the version
  already left the blind challenge forward once, opens no round: the counters stay, the move carries
  `round_not_opened`, and `blind_facts` reads the exit met from the done round, so no judge is owed.
- **a-version-with-nothing-new-opens-no-round.** A move into the blind challenge of a next version whose scope is
  empty opens no round, and `blind_facts` reads the exit met with the reason "no bar is new or changed".
- **the-exit-still-asks-each-repair-validated.** In the round, a FIXED mod Problem still owes one fresh reader of its
  fix before the exit reads met (`fix_reader_owed`), as before this page.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
