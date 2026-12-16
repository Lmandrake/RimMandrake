# Whole waste read: scene_core.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 169.
Read all 111 lines (4,732 bytes) at origin/main `cf3c5e76367761569bcd783d7fbaf4589f504886` on
2026-12-16 by detached worker w9 on the Work Desktop. Source SHA256:
`7deceb1c57d0aaca35e641a4ad2b899f8007df0d27e477ce729ddfe6171349f6`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1428`,
2026-12-06; no clean record or reads/ report after 2026-12-11 covered the file, so the read was owed.
The file has no flag. Its newest commit is `9ab96d20ec` (2026-12-04).

## Recurring caller

The queue's static timer chain is `rm-clone-return.timer` -> `rm-clone-return.service` ->
`detached_helper.py` -> `scene.py` -> `scene_core.py`. In `detached_helper.py`, `scene.py` appears only in
help text (line 194), not as an import, so a timer firing does not load this module [measured: grep].
Real callers import it when a live scene or a judge runs: `scene.py`, `scene_names.py`, `scene_hands.py`,
`scene_world.py`, `scene_cond.py`, `scene_fake.py`, `rimflow/scene_judge.py`, `rimflow/judge_beside.py`
(lazy imports) and selftests. The module itself does no I/O, starts no process and has no loop or wait.

## Findings (the five kinds)

- **Wasteful work: none significant.** Import costs 7.9 ms cumulative, 5.4 ms of which is the `json`
  import (`python3 -X importtime`, macOS) [measured]. `json` is needed only by `text()`, but every importer
  of the scene library already loads `json`, so a lazy import would save nothing. Per-call costs:
  `text(str)` 0.04 us, `text(dict)` 1.2 us, `Receipt.as_dict` 0.29 us (`timeit`, 100,000 calls) [measured].
  These costs are small compared with one bridge round trip.
- **Growth with no bound: none.** No module-level state accumulates. `Receipt` lists grow per receipt and
  are released with it.
- **Dead code: none.** Each exported name has callers outside the file: `Refused`, `NotBuilt`, `Fault`,
  `ReplyLost`, `CallFailed`, `Receipt`, `Value`, `Reply`, `RunResult`, `text`, `NOT_APPLICABLE` [measured: grep
  of imports over `src/`]. `STATES` has no outside reference but `Value.__init__` uses it internally, so it is live.
- **Two deciders of one fact: none.** The value-state set (`STATES`) and the "unreadable is never 0/false" rule
  are decided only here.
- **Requirement that is gone: none found.** The page `design/specs/2026-11-23-scene-library/boundary.md` still governs.

Polish, not fixed: none worth the touch.

## Tests

No code changed, so there is no before and after. Run on the unchanged origin/main:
`selftest_bridge_relay.py` PASS (10/10). `selftest_scene_library.py` 93 ok, 1 FAIL
(`test_open_refuses_owner_hold_under_an_inherited_take`): the test reads the live control store, which
holds a real Temporary Stop on `game:ArchSmall` (act ct_000035, "his walk"). That stop changes the lock
state the test expects. The failure is pre-existing and does not involve this file.
`selftest_scene_runner_core.py` UNMEASURED: there is no dotnet.exe on this Mac.

## Not read

The callers were not read whole. A live scene's real call rate is not measured: COULD NOT LOOK (no
game or bridge on this Mac), and it does not change these findings, because the module does no work per tick.
