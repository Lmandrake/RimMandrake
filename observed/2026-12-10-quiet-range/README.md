# Quiet saved ranges — stopped with production evidence incomplete

Item: `RIMMANDRAKE_BUILD_QUIET_TEST_MAPS_SAVED_AFTER_REHEARSAL`.
Scope: Parts A/B of `design/specs/2026-12-10-lean-live-visits/design.md`.
Fleet migration is Part G and the separate item
`RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`.

The control store ordered an at-easy-spot stop, act `ct_000048`, carrying
Archmagi act `ct_000928`. The run stopped; no continuation is authorized.
Implementation, affected offline tests, code reads, four skill upgrades and five
repair lessons are landed. The deciding full Ignition rehearsal is INCOMPLETE.
No complete current 13-scenario/27-bar production record, final eight-check site
proof, final saved-after-rehearsal evidence or final artifact read is claimed.
The ticket remains open.

## Safe stop and exact remainder

`stop-safe-state.json` records Steve1 reloaded from `RM_Range_Ignition.rws`, a
250-tick Normal null PASS, paused state at tick 18250, and both environment pins
and the calm profile released. Root checked the actual file hash and released
the outer game hold. The game-lock query then read Steve1 FREE. The 18-mod work
list was left in place. No game was focused or put in fullscreen.

`ignition-rehearsal-at-stop.json` preserves the interrupted production record.
The full run was stopped in `dn_steady_works`; production coverage, per-scene
wall times and total renewals are unconfirmed. `production-initial-save.json`
is the initial staged save measured during the first scene. Its actual hash
still matched the restored file at stop. The snapshot proves an initial saved fixture. The final save after a complete
rehearsal remains unverified.

`production-preflight.json` and `runtime-mod-list.json` preserve builds,
companion, defs and the dependency-complete 18-mod session measured at the
20:39 preflight. Input hash of the interrupted run:
`19648d20723d34444e9fe361305a9d033ae71290355ac85f00ce01149e7ab626`.
The source runtime record is
`/mnt/d/RimTest/data/scratch/scene_ranges/Ignition/rehearsal.json`.
The restored save is
`/mnt/c/Users/sjlewis/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/Saves/RM_Range_Ignition.rws`,
SHA256 `8039adbe8fce1964c2cdf7ce296b3fc4f3f6110da2d55c5f12043e382d293793`.

A newly authorized work item could decide the remaining evidence with the full
rehearsal, current gate check, final site proof and saved-range restore. This
stopped run starts none of those steps. The prior full-run driver command was
`python3 src/RimMandrake/Utils/range_live.py rehearse Ignition --game Steve1 --speed Ultrafast`.
The disk check is `python3 src/RimMandrake/Utils/range_live.py check Ignition`.
The site-proof command is `python3 src/RimMandrake/Utils/prove_quiet_range.py --game Steve1 --mod Ignition --reuse-stage --out <absolute-output-file>`.
Live mutations run inside a named game hold. An actual visit remains unseen;
`range_live.py visit MOD --game GAME [--scene SCENARIO]` uses saved stages after
the existing live gate opens. Rehearsal observations grant no mod acceptance card.

## Finished offline acceptance

`offline-acceptance.json` records actual comparator calls using synthetic game
censuses and real file fingerprints. The clean range passes; individually
planted fire, hostile and weather return SITE with the interferer named. A
changed XML def changes the fingerprint and rebuilds before a stale save loads.
The fire bay has granite walls, a nonflammable floor and a separating firebreak.
These observations simulate the Python protocol, never a RimWorld save or mod
acceptance verdict.

`red-first.txt` preserves the original preimplementation import, firebreak and
gate failures. `range-tests.txt` and `fan-post-reader-tests.txt` preserve the
latest 43 range tests, 26 Ignition adapter tests, 38 original collector tests and
changed fan catalog. `utility-range-tests.txt` records six tests for four bays,
seven check IDs and 25 bar observations. `scene-library-tests.txt` records 60
shared-library checks. Other text logs cover affected relay, map setup,
live-plan, build-card and native control checks. The seven primary promises are
in `design/specs/2026-12-10-quiet-range/boundary.md`.

Utility Creatures remains explicitly UNRUN under the ticket verify clause.
`utility-rehearsal.json` records its source fingerprint at capture, individual
scenario declarations, exact command and prerequisite: load Utility Creatures'
`small_list.json`, then `python3 src/RimMandrake/Utils/range_live.py rehearse UtilityCreatures --game Steve1`.
No measured Utility Creatures result is claimed.

## Live diagnostics and retained negative evidence

Rehearsal measures whether an instrument yields a reading. PASS and FAIL are
readable observations; INVALID/UNMEASURED/SITE prevent successful rehearsal.
Selected diagnostics use the full range cast, a separate save and diagnostic
record, remain PARTIAL and never grant the production gate. Their historical
fingerprints do not contribute rows to a later full record.

- `contract-edges-red.txt` and `contract-edges-green.txt`: final save after scene
  reads/restores, pre-load held-def checking and cross-game reuse refusal.
- `trace-reparse-red.txt`, `trace-reparse-green.txt` and
  `trace-replay-benchmark.txt`: incremental trace reads retain replay without
  reparsing completed history. `steady-works-diagnosis.txt` and the exact
  `trace-breach-row.jsonl` attribute the duplicate-kind breach-row gap. A long
  synchronous hot-wall cooling call explains the stationary console clock.
- `range-alias-red.txt` and `range-alias-probe.json`: real all-13-bay save/load
  bindings after compressed natural rock changed IDs. Aliases are bay scoped;
  required compressed things use measured def/cell locators.
- `range-pins-during-long-rehearsal.json`, `ash-storm-pin-expiry.json` and renewal
  samples preserve the long pending-run expiry fault. `inflight-pin-proof.json`
  is a short positive proof, not proof beyond the original lease. The later
  actual ash-storm diagnostic completed with three renewals;
  `ash-storm-long-diagnostic.json` preserves the measured result. Active clock polling renews the
  arming driver's controls; expired and wrong-driver controls refuse.
- `fan-power-unreadable.json`, `fan-generator-red.txt`,
  `first-saved-load-red.txt` and `fan-reloaded-footprint.json`: a full run found
  six false powered baselines after reload minified overlapping generators.
  `fan-repair-tests.txt`, `fan-post-reader-tests.txt` and
  `fan-saved-replay-proof.json` preserve the repair and actual saved-load
  diagnostic: all seven powered fans read true, seven bars were readable and
  restored nulls passed. The observed fan FAIL remains a bar result.
- `historical-site-proof.json` is an early diagnostic snapshot, including the
  opening-front plant returning SITE with a fire ID. Its source and saved-file
  hashes are historical; this is no current final acceptance proof. The prior
  artifact reader found incomplete production and same-path proof-hash gaps;
  see `artifact-review-before-final.txt`. Later code separates proof saves,
  but the final current proof was not run before the stop.

The remaining initial-stage and compiler/control logs are historical evidence
of their named steps, not current production completeness or mod verdicts.

## Reads and skills

`fresh-reads.json` indexes immutable sealed code-reader decisions and repairs
using actual published fix identities, retaining original pre-publish seal
identities. `trace-fresh-read.txt` records the official skip for files already
FLAGGED on December 5. FLAGGED files receive no further blind read. The final
artifact read was not started because the stop ends this work.

Fresh-context curation upgraded `skills/rimbridge/SKILL.md`,
`skills/rimworld-live-review/SKILL.md`,
`skills/live-debugging-proof-harness/SKILL.md` (the .claude alias is the same
file), and `skills/rimworld-load-round/SKILL.md`: saved staging, first/final
saved-load nulls, control ownership and renewal, complete fixture footprints,
PARTIAL versus COMPLETE records and the actual saved-stage visit command.

The full published stack and local landing times are in
`/home/mandrake/rm/runs/conductor_jobs/9565ed28f4e84452a7dfacf408c99746/progress.md`.
The stopped live report is
`/home/mandrake/rm/runs/conductor_jobs/9565ed28f4e84452a7dfacf408c99746/live-finish-result.txt`.
