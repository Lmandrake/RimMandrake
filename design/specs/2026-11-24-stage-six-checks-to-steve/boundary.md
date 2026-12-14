# BOUNDARY: a Stage 6 check goes to a Steve game by its own script, Design Version 0.1.0

Code: `src/RimMandrake/Utils/testq/stage6_checks.py` (the routes and the runner), `stage6_site.py` (the site, Windows
python), `proof_build.py`, `visit_rows.py`, and the parts that name them in `testq_blocks.py`, `schema.py`, `testq.py`,
`visit_feed.py`, `ingest.py` and `infrastructure/stevedesktop/worker.py`.
Items: `RIMMANDRAKE_SEND_STAGE_SIX_CHECKS_TO_STEVE_GAMES_NONE_CARRY_A_BLOCK`,
`RIMMANDRAKE_COUNT_LANE_RESULTS_WHERE_VISITS_DECIDE`, `RIMMANDRAKE_ROUTE_TESTQ_PROOF_BUILD_JOBS_TO_STEVE`.
Each promise has a test of its name in `src/RimMandrake/Utils/testq/selftest_stage6_checks.py`.

## The failure this guards

- **Measured 2026-11-24, 1:29 AM PST.** 0 of 206 Gimme Some Slack checks and 0 of 56 Explosive Knockback checks, and 10
  of 30 FlowWorks checks, carried a testq block. The block rule knew one route only: a modcheck chain. These checks are
  scripts. Both Steve games reran guards while four mods waited for an Archmagi game.

## ACCEPTS (the only inputs this is built for)

- **the-test-table.** A stage-6 entry of `version/test_table.json` with `kind`, `file`, `entry`, `command`, `tier`.
- **a-checks-job.** `selector {"checks": [ids]}`, profile `tier:<name>`, lane `stevedesktop`, `mod` the mod's folder.
- **the-worker-result.** A `testq.result/1` whose `checks` block holds the identity and each check's site.

## DOES NOT SURVIVE (not promised)

- **the-host-lacks-a-mod.** Whether SteveDesktop holds each mod of a tier is learned at the load. The job then reads
  INVALID/LOAD, which is could not look (`RIMMANDRAKE_ASK_LANE_IN_ONE_LINE_AFTER_HOST_FACTS` reads it before).

## PROMISES (each one is owed a test of the same name)

- **each-check-is-placed-once.** Each stage-6 check is one of: takeable, not the lane's (his full list, a look, a check
  bound to an Archmagi game, a paused raid), or could not look. The three counts sum to the checks. Each check that is
  not takeable names its cause.
- **the-four-mods-are-takeable.** On the committed tables, each of FlowWorks, Pyrelands, Explosive Knockback and Gimme
  Some Slack has more than zero takeable checks, and the count equals the number of committed blocks.
- **a-full-list-check-is-never-sent.** A `live_full` check, or one with `why_full_list`, gets no block.
- **no-entry-point-is-could-not-look.** A check whose entry is absent, whose script is not on disk, or whose script has
  no program verdict, reads could not look with that cause.
- **a-paused-raid-is-never-sent.** A scene that carries `stages_raid` gets no block while raid tests are paused.
- **the-verdict-is-the-checks-own-row.** Each check of a run is a row of its own name. Only the script's own PASS or
  FAIL is a verdict. A crash, a timeout, no output, INVALID, ERROR, a site that was not verified, and a row that is
  missing read UNMEASURED with the cause. A script that loads its own site (its route makes none) and writes that site,
  verified, into its result file gives the row that site, so the row says the site was checked first. On a command
  that several checks share (Explosive Knockback's runner batches), each check reads its own entry scene and the scenes
  named after it (`<entry>_*`, its controls), never another check's scene; another check's failed scene explains the
  runner's non-zero exit only when the runner finished (its `VERDICT` line).
- **a-visit-job-runs-on-its-tier-only.** `schema.validate_job` refuses at submit a job that names a `visit` and selects
  anything but `checks` (chains, rows, item): a chain job runs on modcheck's own composed list, which is no tier's list,
  so each row it writes into a visit reads COULD NOT LOOK. A chain job with no visit (the filler's guard) is still made.
  Measured 2026-12-13: 87 such visit jobs, 23.4 h of Steve game time (2026-11-24..12-12), 111 rows, none counted
  (`design/RimMandrake/could_not_look_census_2026-12-13.md`).
- **a-look-check-is-never-sent.** A check that the mod's `version/judge_look_scenes.json` names is not the lane's
  (`stage6_checks.not_the_lanes` with the mod and the check): its verdict is a fresh judge's look beside the game, and a
  lane job starts no judge. It gets no block, and a submit of it is refused. Measured: 71 GimmeSomeSlack rows of
  2026-12-06..12 were lane runs of look checks, each COULD NOT LOOK.
- **one-run-serves-all-its-checks.** Checks that one command decides run that command once.
- **the-job-form-is-checked.** A checks job without a tier, on another lane, or with a second selector key is refused.
- **the-worker-publishes-each-check.** The worker runs the runner on the exact tier, publishes one row per check, and
  publishes INVALID/LOAD with every row UNMEASURED when the load is not the tier.
- **the-feed-sends-one-tier-at-a-time.** The visit feed queues one job whose checks share one tier and one build. A
  check that ran since the visit opened with PASS or FAIL is not sent again. A check that could not look waits and
  doubles its wait.
- **a-check-that-could-not-look-waits-for-a-change.** A check whose last run ended DONE and could not look is not sent
  again until something it reads changes between that job's source sha and origin/main (`repeat_guard.relevant(mod,
  None)` and `DONE_READS`: the mod, its walk, the test harness, the companion), the filler's rule
  (`repeat_guard.done_hold`); the feed names it in `spent` with why. A sha this checkout cannot read holds nothing, and
  a last run that did not end DONE holds nothing. Measured 2026-12-13: 203 of 308 lane COULD NOT LOOK rows were the same
  check again on the same mod_sha; on the done records, 95 of 246 reruns had nothing it reads changed.
- **a-visit-row-is-written-once.** A finished visit job adds one row per check to the open visit's `rows.jsonl`, once,
  with the game's name, the job and the build identity. A visit that moved on or closed gets no row. A job that
  did not end DONE ran no check, so it writes no row: its record in the queue says why.
- **a-late-lane-row-joins-the-next-visit-as-an-early-row.** Once the visit's `SUMMARY.md` carries a complete `## Exit`
  block (`ingame_rows`, `strange_open`, `savegame`, `exit_met`), `visit_rows.exit_written` reads the visit as awaiting
  its steward and `ingest` writes a lane verdict that comes after it to the `in_game/early_rows.jsonl` of the mod, stamped
  `before_visit` = visit + 1 (the build match reads it as a row of the next visit, after the open visit's own rows), once
  per job and check; the visit's own `rows.jsonl` is never changed. A skeleton `SUMMARY.md` or an incomplete Exit block
  still takes rows into `rows.jsonl`. Measured 2026-12-13 on GimmeSomeSlack visit 3: 173 lane verdicts ingested after
  the Exit block left 159 checks absent from `ingame_rows` (visit 3's exit read not_met) and, for 4 checks, stood newer
  than driver PASS rows of newer commits; the first repair dropped the 173 verdicts, which left 176 checks standing on
  rows of an older commit. A late verdict is a real run of a build the lane identified: it is kept, never dropped.
- **a-lane-row-never-opens-a-visit.** A visit folder that holds only the lane's rows reads as no visit: its live driver
  is still owed (`maturation.lane_rows_only`). Measured 2026-11-24: 3 rows of Steve1 in FlowWorks `visit_10` read as a
  visit that ended without its exit block, so the Dispatch step paused FlowWorks. A row of another writer, a torn row or
  another file beside them is a record, as before. The early look's grid key (`early_look_grid_key.md`) and a fresh
  reader's `fix_reviews.jsonl` are no driver's record: the folder reads the same with them or without them.
- **could-not-look-never-replaces-a-row.** An UNMEASURED row, a job that did not end DONE, and a row with no readable
  identity read COULD NOT LOOK. So does a row whose mod list is not its tier's list on an Archmagi install: the feed then
  sends the check again after its wait. A FAIL reads UNRESOLVED until someone classes it.
- **the-proof-build-never-touches-the-clone.** A job with `proof_build` builds with `-p:RmProofs=true` into the Windows
  stage, copies the DLL into the game only, and leaves the clone's `Assemblies` byte-identical. A build that fails is
  INVALID/DEPLOY, never a verdict. The next job without it deploys the release DLL again.
- **the-filler-does-not-repeat-a-chain-in-flight.** The filler leaves out the chains of the mod that a job runs or
  waits to run. Measured 2026-11-24: the filler gave Steve1 the four Pyrelands chains that Steve2 was still running
  (J20261124T051635Z, J20261124T053209Z), four times since 2026-11-22.
- **a-passed-guard-stands-on-the-one-relation.** A chain's PASS at another code version stays settled only when `rerun_relation.py`
  reads every stage-6 check of the chain as untouched since the PASS. A verdict at the same code version, or at the same
  identity for a run with no code versions, stands by the retest rule (`retest.py`), as before. A changed C# file that a check exercises, or a relation that
  cannot be read, runs the chain again. A kept answer (`relation_cache.json`) holds only for the same bytes. Tested in
  `selftest_guard_relation.py`. Measured 2026-11-24: path-only `reads` (the first rule) named only the test script, so
  a C# change left a guard settled; of 37 passed chains with a check, that rule settled 7 and the relation settles 26.
  A chain that no stage-6 check names is read by its own declaration (`chains` in `version/exercises.json`,
  `gaps.chain_specs`), else by its whole mod (`gapprobe.mod_reads`: the mod's folder, the folders of its dependency mods,
  the shared source that a csproj compiles, the Python it imports outside the harness). With neither, it runs again. A change
  of only another mod leaves it settled. Measured 2026-11-24 on the filler's record of 2026-11-17..24: of 236 reruns that
  passed again, 42 are spared before the declarations and 125 after; the other 111 changed something that the chain reads, or
  cannot be read. Checked by `acceptance/chain_reads_accept.py` (62 chains with two reruns or more: 15 spared before, 46
  after), with a planted change that must run each declared chain again.

Later lists beside this page: `polish.md`.
