# conductor_assert.py boundary: the Conductor asserts that a check which passed passes again

Code: `src/RimMandrake/rimflow/conductor_assert.py`; the readers it is wired into: `src/RimMandrake/rimflow/build_match.py`
(`_split_early`, the row feed of every in-game reader), `src/RimMandrake/rimflow/maturation.py` (`read_ingame_exit`,
`ingame_to_run`, `read_exit`, `render_walk_brief`), `src/RimMandrake/rimflow/judge_certificate.py` (`certify`,
`run_offline`), `src/RimMandrake/rimflow/report_cards.py` (`read_states`, `reread_met`).
Tests: `src/RimMandrake/rimflow/selftest_conductor_assert.py` (one test per promise, by name).
Ruling: the user, 2026-12-10 about 11:45 PM PST, word for word: "Ruling: If you saw evidence that it had already passed
some number of checks, you should have the authority to ASSERT right now that it passes those checks agian, period,
overruling the judge and the testing scenarios. This is a vital new functionality. Make it happen." Standing ruling:
`design/RimMandrake/standing_rulings.md` §The Conductor may assert that a passed check passes again. Item:
RIMMANDRAKE_BUILD_CONDUCTOR_ASSERTS_PASSED_CHECKS_PASS_AGAIN.

## Why

FlowWorks 0.2.0 stood at the walk brief with 62 of 62 in-game checks PASS (visit 3, 10:37 PM PST 2026-12-10). A small
repair landed at 11:26 PM, and at 11:28 PM the tick sent the mod back to Stage 6 with 38 checks owed: a visit of hours.
The Conductor had the evidence of the passes and no way to say "these stand".

## The command and the record

    python3 src/RimMandrake/rimflow/conductor_assert.py pass <Mod> (--checks <id>[,<id>...] | --all-owed [--kind in_game|offline] | --card blind_challenge)
        --why "<the Conductor's reason>" [--except <id>[,<id>...]] [--dry-run]
    python3 src/RimMandrake/rimflow/conductor_assert.py show <Mod>      the assertions that stand now, and those that lapsed

The record is `design/concepts/<Mod>/version/conductor_asserted.jsonl`, one row per asserted check or card, written under
the mod record's own lock (`maturation._mod_lock`). A row holds: `mod`, `version`, `check` or `card`, `kind` (`in_game`,
`offline` or `card`), `identity` (what the assertion stands on), `carried_from` (where the pass is recorded, the build
or commit it passed on, and when), `newer_fail` (the newer FAIL it overrules, or null), `by: CONDUCTOR`, `ruling`, `why`,
`at`, and for an in-game check the `row` that the readers read.

The identity, by kind (the same identity the reader of that kind compares):

- **in_game**: `commit`, the commit of the clone that origin/main holds (`git merge-base HEAD origin/main`, else HEAD).
  The row that the readers read is the pass row with `mod_sha` set to that commit and an `asserted` field. It joins the
  row feed as an early row does (`build_match._split_early`): the visit open with no driver rows, else the next visit.
- **offline**: `build`, the decider's reads hash now (`judge_certificate.test_build`), and its `command`.
- **card**: `commit` as above, and `tests`, a hash of the card's checks in the test table with their run stamps removed.

## How long an assertion stands

It stands on the identity it names, by the ordinary rule of its kind. An in-game row counts while the change since its
commit touches nothing the check reads (`rerun_relation.relate`, as for any row). An offline assertion counts while the
decider's reads hash equals its `build`. A card assertion counts while no file that the card's checks read changed
since its commit (`report_cards.git_touched`) and the card's checks in the table are the same. A later real run of an
in-game check is a newer row and decides in place of the assertion. Then the check is owed by the ordinary rules, and
the Conductor may assert again.

## Who may assert

The Conductor window and the owner (`principal.who`). A launched run asserts only when the Conductor's order travels with
its launch: `detached_helper.py launch --ordered-fix "<why>"` puts the order in the run's admitted spec, and
`control.gate_order` reads it for the mod, as `./tweak` and the fresh reader do. The order is the Conductor's act, so the
run's assertion is too. Every other caller is refused, and nothing is written.

## Offline simulation: yes, and why

Every reader here is a program over files and git: the row feed, the change relation, the certificate, the cycle exit
and the cards. The tests build a throwaway git repository with one mod and read what the real code answers. No game is
needed, because an assertion runs nothing in a game.

## ACCEPTS

- A mod whose stage record, test table and records read; check ids of its test table; the card `blind_challenge`.
- A clone with or without `origin/main` (without it, the commit is HEAD).

## DOES NOT SURVIVE

- A record file that cannot be read: `standing` reads no assertion (each check reads as it did before the assertion),
  and `show` says the record could not be read.
- A commit that git cannot resolve in the clone that reads: the change relation reads it unreadable, so the check is
  owed (the ordinary rule).

## PROMISES

- **an-asserted-row-names-its-evidence.** `pass --checks` writes one row per asserted check to
  `conductor_asserted.jsonl` with `check`, `kind`, `identity`, `carried_from`, `newer_fail`, `by: CONDUCTOR`, `ruling`,
  `why` and `at`, and prints, per check, the check, where the pass is recorded, the build or commit it passed on, and
  when. The row stands alone: it names the mod, the version and the ruling.
- **a-check-with-no-pass-is-refused-its-neighbours-asserted.** A check with no recorded PASS in this mod version is
  refused by name, with where a pass would be recorded. The other checks of the same call are asserted.
- **a-newer-fail-is-asserted-and-shown.** A check whose newest row is a FAIL and which has an older PASS is asserted;
  the output and the row's `newer_fail` name the FAIL (where, when, on which build).
- **a-dry-run-writes-nothing.** `--dry-run` prints what it would assert and what it would refuse, and writes no record
  and no ledger event.
- **only-the-conductor-or-its-order-asserts.** The Conductor window and the owner assert; a launched run asserts only
  with the Conductor's order in its admitted spec (`control.gate_order`); any other caller is refused and nothing is
  written. No call asks for the owner's words.
- **the-act-is-a-ledger-event-for-the-digest.** A written assertion makes one ledger event with `--per-ruling` naming the
  ruling's item and a `why` that starts `delegated:` (the daily digest reads those) and holds the Conductor's why.
- **all-owed-takes-what-the-readers-owe.** `--all-owed` asserts the in-game checks that `walk_owed` owes, and while the
  mod is in in-game acceptance the checks its open visit would run (`ingame_to_run`); and the offline deciders the
  certificate refuses. `--except` leaves the named ones out.
- **an-asserted-ingame-check-is-not-owed-before-the-walk.** After a change that touches a check, `walk_owed` owes it;
  after the assertion it does not, and an UNRUN row it carried is met.
- **an-asserted-ingame-check-meets-the-visit.** With the mod in in-game acceptance and the visit owed, the visit's checks
  to run leave out an asserted check, and an exit of asserted rows reads met, each asserted check counted as a pass with
  the words "asserted by the Conductor on <time>, not run again (passed on <build> at <time>)". An asserted check over a
  newer FAIL, a kind reading of its runs, or a scene verdict ledger also counts as a pass.
- **a-later-change-reowes-an-asserted-ingame-check.** A change after the assertion that touches what the check reads
  makes `walk_owed` and the visit owe it again.
- **an-asserted-offline-check-certifies.** The certificate reads an asserted decider's `ran_on_this_build`, `green` and
  `red_seen` as PASS with the assertion's words; a later change to what the decider reads refuses it again.
- **the-certificate-rerun-leaves-an-asserted-check-alone.** `run_offline` in its resume form (the tick's cert-rerun) does
  not run or stamp an asserted decider while the assertion stands.
- **an-asserted-card-meets-its-exit.** `--card blind_challenge`, given an earlier completion of that card in this
  version, makes the cycle's exit (`read_exit`) read met, the card read complete (`read_states`) and its re-read met
  (`reread_met`); a later change to what the card's checks read opens it again. Any other card is refused with the
  path to pass (assert its checks).
- **the-walk-brief-names-each-asserted-check.** The walk brief's text names each asserted check that stands as "asserted
  by the Conductor, not run again", and `show` gives the count of those that stand.
