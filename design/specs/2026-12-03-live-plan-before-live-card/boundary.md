# BOUNDARY: a live card opens only after the build card, the offline card and a landed live plan (live_plan.py; report_cards.py `live_card_gate`, `live_gate`, `live-gate`; maturation.py `live-row`; maturation_autonomy.py the move into in-game acceptance), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/live_plan.py` (new), `src/RimMandrake/rimflow/report_cards.py`,
`src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/rimflow/maturation_autonomy.py`. Tests of the same names:
`src/RimMandrake/rimflow/selftest_live_plan_gate.py`. Item:
`RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST`. Rule: `CLAUDE.md` §The test
is built with the item; the live tests come last.

The failure (2026-12-03): the Ignition 0.1.0 builder fixed a few things, deployed, ran a batch of 6 to 12 live scenes,
read the red rows and fixed again, eight times in nine hours. 4.47 of its 7.16 hours inside tool calls were live scene
runs. Its 19 scenes were one for each bar, written before the mod had game-side code. The owner (about 9:05 AM PST
2026-12-03): *"The build should completely finish. Then the offline tests should completely finish. Then live testing.
... I want dense overlapping minimal live test scenarios as a prerequisite before any live testing."*

The question: when may the live card of a mod version start, and what must its live plan show?

## The live plan page

The run that builds an item writes the item's offline test and the PASS and FAIL readings of its bar; those readings go into the matrix of the live plan. The dense live plan holds the scenarios. The first live pass runs every scenario of the plan once, and later passes run only the scenarios whose inputs changed. The Stage 6 exit counts the newest standing verdict of each check, from any visit (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stages 3 and 6).

`design/concepts/<Mod>/version/live_plan.md`. `python3 src/RimMandrake/rimflow/live_plan.py draft <Mod>` writes its
frame (it refuses to overwrite a page). The parts that the program reads:

```
version: <the locked Design Version>

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| <name> | <stage-6 check ids of the test table, comma separated> | <bar ids> | <readings> | <readings> |

## Matrix

| bar | decided by |
|---|---|
| <bar id> | <scenario names, comma separated>, or `offline: <offline check id>` |
```

Prose anywhere else on the page is for people; the program does not read it.

## ACCEPTS (the only inputs these parts are built for)

- **a-plan-page.** The page above, as one UTF-8 file.
- **a-version.** `version/locked_bars.json` (the locked bar ids and their version) and `version/test_table.json` (the
  checks: a live check is a test whose kind starts with `live`).
- **the-cards.** The card states that `report_cards.states_with_rereads` reads.
- **a-git-clone.** A clone with `origin/main`: the plan is landed when `origin/main` holds the page with the same bytes
  as the clone.

## DOES NOT SURVIVE (not handled)

- **a-stale-origin-ref.** The clone's `origin/main` ref is read as it is; nothing fetches. A plan landed by another
  clone after the last fetch reads not landed until this clone fetches (`./publish` and `./sync` fetch).
- **a-plan-that-lies.** The program cannot see that a scenario really stages what its row says. The program reads the matrix,
  the names and the readings as written. The fresh judges and his walk read the play.
- **a-scene-run-by-hand.** A scene script run straight from a shell does not ask the gate. Its PASS row is refused by
  `live-row` unless game authorization and the current COMPLETE saved range are confirmed.
  Authorized non-pass rows remain recordable with an incomplete range.
  Game permission alone never counts a rehearsal as an acceptance run.

## UNCHANGED

- The fast add's own rules: its row does not wait for the cards. Its check must still be in a scenario of the plan.
- A Tweak runs no live test.
- Stage 6 rows (`visit-row`) and the change relation: a later pass runs only the checks that the repairs touch.

## PROMISES (each one is owed a test of the same name)

- **a-plan-decides-every-locked-bar.** `live_plan.check` refuses a plan whose matrix leaves a locked bar out, or names
  a bar that is not locked, and names each one.
- **a-plan-names-real-scenarios-and-checks.** `check` refuses a matrix entry that names no scenario of the page and is
  not `offline: <id>` of an offline check of the test table. The check also refuses a scenario that names a
  non-live check or disagrees with the matrix's bars.
- **each-scenario-has-its-readings-before-the-run.** `check` refuses a scenario with an empty or placeholder PASS or
  FAIL reading, or the same text for both, or with no bar.
- **a-plan-is-minimal.** `check` refuses a scenario each of whose bars another scenario also decides, and names the
  scenario and its bars.
- **a-plan-is-of-the-locked-version.** `check` refuses a page whose `version:` line is not the version of
  `locked_bars.json`.
- **a-plan-is-landed-only-on-origin.** `live_plan.read` says not landed when `origin/main` lacks the page or holds
  other bytes, and COULD NOT LOOK when git cannot be read; never landed on a guess.
- **the-live-card-waits-for-the-build-and-offline-cards.** `live_card_gate` reads REFUSED while the Offline build or
  the Blind challenge card does not read complete, and names each card and why; COULD NOT LOOK when a card could not
  be read. A card that reads open but whose exit reads met now counts as complete.
- **the-live-card-waits-for-a-landed-plan.** `live_card_gate` reads REFUSED while the plan is absent, refused or not
  landed, and its path to pass names the page, `live_plan.py draft` and `live_plan.py check`.
- **a-fast-add-row-waits-only-for-the-plan.** For a check whose test-table row has `fast_add`, the gate does not read
  the cards; it still needs the landed plan that runs that check.
- **live-row-refuses-a-run-the-gate-refuses.** `maturation.py live-row` requires OPEN game authorization and a check in the landed plan for every verdict.
  A PASS row additionally requires `report_cards.acceptance_gate` to confirm the current COMPLETE saved range.
  Refusal exits 2, writes nothing and prints the path to pass. Authorized non-pass rows remain recordable with an incomplete range.
- **the-move-into-in-game-waits-for-the-plan.** A met Blind challenge exit does not move the record into in-game
  acceptance while the plan is unlanded. The row names the path to pass
  (`live_plan_owed`, or the steward run below). With a landed plan, the move goes on as before.
- **an-owed-plan-starts-one-run-or-waits-on-the-builder.** When the plan is owed there, the row waits (decision `live`)
  on the mod's builder run while one is live, because that run writes the plan; with no run live, the tick starts one
  steward run of kind `live_plan` that drafts, checks and lands the plan and runs no live test; with another run live,
  or a plan that cannot be read, the row stays `live_plan_owed`. Danger: a mod reads PAUSED and rings
  MATURATION_PAUSED while its own builder is writing the plan, or stops for good with nobody to write it
  (OPS_MATURATION_MOD_PAUSED_FYEB_TQUY, FlowWorks 2026-12-10).
- **live-gate-cli-exits-by-state.** `report_cards.py live-gate <Mod>` prints the reading and exits 0 OPEN, 1 REFUSED,
  2 COULD NOT LOOK.

Later lists beside this page: `polish.md`.
