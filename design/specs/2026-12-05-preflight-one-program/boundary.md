# BOUNDARY: the preflight, one program for every mod (`preflight.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/preflight.py`. Tests: `src/RimMandrake/rimflow/selftest_preflight.py`, one test of each
promise's name. Item `RIMMANDRAKE_DIRECTSUN_0_1_0_PREFLIGHT_LOCK_BARS_TEST_TABLE`.

Stage 2 of the Maturation Pipeline checks a mod version's test table before the build starts. Until this page, each mod
had its own throwaway preflight program beside its version (`design/concepts/<Mod>/version/pilot_throwaway/`): eight
mods, eight programs. Their common core is the same in each: the table holds the locked bars, each bar names a deciding
test, each test is real or is owed to the build, the built offline tests pass. This program is that core. Its exit is
`maturation.read_preflight_exit`: the preflight passes, or each refusal that is left routes to Stage 3.

    python3 src/RimMandrake/rimflow/preflight.py run <Mod> [--write] [--no-run] [--root DIR]

It prints one line per refusal and writes `design/concepts/<Mod>/version/preflight.json` with `--write`. Exit 0: the
Stage 2 exit passes (no refusal, or each refusal routes to Stage 3). Exit 1: a refusal routes to Stage 1 or Stage 2.
Exit 2: could not look (no locked bars, or a file that does not parse). An absent test table is no could-not-look: it
is a Stage 2 refusal (exit 1), because this stage writes the table. No model, no game.

The table is a mod's design (which test decides which bar). Each mod writes its own table, by hand or by its own
generator (`design/concepts/DirectSun/version/make_test_table.py`). This program only checks it.

## ACCEPTS (the only inputs this is built for)

- **a-locked-version.** `version/VERSION.json` and `version/locked_bars.json` of the mod's concept folder.
- **the-common-table.** `version/test_table.json` in the form all eight earlier tables share: `tests` (an object keyed
  by test id, or a list of objects with `id`), each with `kind`, `stage`, `file`, `reads`, and as needed `entry`,
  `command`, `new`, `item`, `why_game`, `cheaper_why`, `whole_why`; `bars`, a list with `id`, `decides`, `supports`, and
  the true/false flags `every_decider_runnable_today`, `offline_green_today`, `any_test_runnable_today`.
- **the-concept-beside-it.** `scenes.json`, `record.json` and `version/bars.md` when they exist; a missing one skips its
  check, and the check says so.
- **the-ledger.** The item ids of `infrastructure/state/ledger/events.jsonl` (the frozen history) and
  `infrastructure/state/ledger/events/*.jsonl` (the per-seat shards), read via `model.ledger_files`.

## DOES NOT SURVIVE (not handled)

- **a-mod-own-clause.** A clause that only one mod has (Graffiti's settings count, a ship check's clause routing, the
  def dump) is not here. A mod that needs one keeps it in its own program beside its version.
- **a-command-that-is-not-python.** A built offline test whose `command` does not start with `python3 ` is not run; it
  is refused to Stage 2 with its path to pass (give the row a python3 command).
- **a-wrong-mapping.** The program does not judge whether a test truly decides its bar. A blind judge (Stages 4 and 5)
  does.
- **a-flaky-test.** A built offline test is run once. A red run is a red run.

## PROMISES (each one is owed a test of the same name)

- **a-sound-table-passes.** A table that holds exactly the locked bars, each with a real deciding test, every built
  offline test green, writes verdict `pass`, and `maturation.read_preflight_exit` reads it as passing.
- **work-owed-to-the-build-routes-to-stage-three.** A test marked `new`, a live test whose entry is not written yet,
  and a built offline test that runs red are each one refusal with route `Stage 3`, and the exit passes.
- **a-table-fault-routes-to-stage-two.** A missing or extra bar, a bar with no deciding test, a named test that the
  table does not define, a stage that is none of 2, 3, 4-5, 6, 8, a built test whose file or read is not real, a live
  test with no reason for the game, a scene that decides no bar, and an item that is not in the ledger are each a
  refusal with route `Stage 2`, and the exit refuses.
- **a-table-missing-runnable-flags-routes-to-stage-two.** A table whose bar lacks a true/false
  `every_decider_runnable_today`, `offline_green_today` or `any_test_runnable_today`, carries a non-boolean value for
  one, or is refused by `maturation._table_runnable` is a `runnable_flags` refusal with route `Stage 2`, and the exit
  refuses; boolean `false` flags pass. (DirectSun's first table lacked these flags on 2026-12-05: `preflight.py` passed
  it while `maturation._table_runnable` refused it and blocked the builder for 30 min.)
- **a-support-only-scene-routes-to-stage-two.** An acceptance scene that only supports a bar (and decides none) is a
  refusal with route `Stage 2`, and the exit refuses.
- **an-interaction-removed-or-moved-scene-passes.** An `interaction` scene, a scene whose removal from the test table
  is recorded in `version/polish.md`, and an acceptance scene whose required bars are all outside this version's locked
  bars (moved to another mod) are not refused by `scenes_wired`.
- **a-whole-unit-declaration-is-refused.** A test that declares a folder, `*` or a whole tree with no `whole_why` is a
  refusal with route `Stage 2` (the rule of `design/specs/2026-12-04-tests-name-their-part/boundary.md`); the same row
  with `whole_why` passes.
- **a-bar-source-names-a-real-file.** A bar whose `source` (one or several, joined with `+`) names a `.json` that does
  not exist under `design/concepts/<Mod>/` is a `bar_sources_real` refusal with route `Stage 2`: the line names the bar,
  the evidence names the value and its path, the smallest fix names `version/test_table.json`. The bare names `record`
  and `tree` read as `record.json` and `tree.json` (the look reader accepts them), an `OWNER:` label and a value that
  is no `.json` are provenance and are not read. The same input is resolved again at the judged commit before any look
  starts (`judge_beside.dry_room_or_refuse`, page `design/specs/2026-12-03-mod-built-check/boundary.md`), because a
  table can change after this stage. (DirectSun 0.1.0 blind look, 2026-12-10: three launched looks STOPPED on one such
  value, each spending an automatic try.)
- **a-design-fault-routes-to-stage-one.** A locked file that no longer hashes to its pin in `bars.md`, an unlocked
  `VERSION.json`, and a `record.json` evidence path that is not real are each a refusal with route `Stage 1`.
- **a-legacy-ledger-item-passes.** An item recorded only in `infrastructure/state/ledger/events.jsonl` (and not in any
  per-seat shard under `events/*.jsonl`) passes both `record_evidence` and `items_real`; an item in neither is refused.
- **could-not-look-is-not-a-verdict.** No locked bars, or a table that does not parse, exits 2 and writes nothing.
- **an-absent-table-routes-to-stage-two.** A locked version with no `version/test_table.json` writes a record of
  this version, verdict `refuse`, with a `table_present` refusal and one `bars_complete` refusal per locked bar, each
  with route `Stage 2`; the exit refuses and the program exits 1. (UtilityCreatures 0.1.0 reached Stage 2 with no
  table on 2026-12-06; the program said COULD NOT LOOK, wrote nothing, and the mod paused with no route.)
- **no-run-is-unmeasured.** With `--no-run` a built offline test is not run; its check reads `unmeasured`, and the
  verdict is `refuse` with route `Stage 2` (run the preflight with its tests), never `pass`.

## LIMITS

- Each built offline test runs under a hang guard of 3600 s. Danger: a test that hangs holds the preflight run
  forever. Evidence: the longest run measured on 2026-12-05 is 52 s (`selftest_direct_sun.py`); the C# selftest of
  Direct Sun took 47 s with its build; 3600 s is more than 10 times either. A run stopped by the guard is
  `UNMEASURED`, and its refusal says the guard stopped it.

## Offline simulation

Yes: the selftest runs the real program over a hand-made mod in a temporary tree (a fake repository), with planted
faults. The program reads files and runs commands only; nothing of the game is in it.
