# BOUNDARY: raid tests are paused (raid_pause.py), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/raid_pause.py` (the rule and the switch), `src/RimMandrake/rimflow/raid_pause.json` (the
switch), and its use in `src/RimMandrake/Utils/rimbridge_client.py` (every bridge call) and
`src/RimMandrake/Utils/modcheck/suite.py`, `runner.py` (a chain). Item `RIMMANDRAKE_ENACT_NO_RAID_TESTS_UNLESS_FORCED_CHEAPER_TEST_FIRST`. The rule:
`design/RimMandrake/standing_rulings.md` §The cheapest test that decides the bar. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_raid_pause.py`.

Words: a **raid** is a set of hostile pawns that attack by their own will: a raid incident, a mech cluster, or spawned pawns
under an assault or siege lord. A hostile pawn that a scene holds, places or moves by an order is not a raid. A **raid
scene** is a test of the test table whose `stages_raid` says what it stages. The **pause** is on while `raid_pause.json`
says `"paused": true`.

## ACCEPTS (the only inputs this is built for)

- **the-switch.** `raid_pause.json`: `paused` (true or false), `why`, `allow` (a list of item ids), `chains` (`{mod: {chain:
  what it stages}}`, the modcheck chains that stage a raid).
- **a-tagged-test.** `tests.<id>.stages_raid` of a test table: a text that says what the scene stages.
- **a-bridge-call.** A tool name and its arguments, as `RimBridge.call` takes them.

## DOES NOT SURVIVE (not promised)

- **a-raid-from-inside-a-mod.** A proof in a mod's C# that fires a raid itself makes no refused call. The table tag is the only
  stop for it.
- **a-call-inside-a-batch.** A raid call carried as data inside another tool's argument is read only when its text names the
  raid tool.
- **an-untagged-scene.** A raid scene with no tag starts, and stops at its first raid call with the PAUSED word. The tag
  is then owed on the table.
- **a-false-tag.** `stages_raid` is read as present, never as true.
- **a-fast-lift.** A process that read the switch before a lift keeps its reading until it ends.

## PROMISES (each one is owed a test of the same name)

- **raid-call-refused.** While the pause is on, the client refuses each of these before a byte is sent, with the word `PAUSED:
  raid tests wait for the tools`: `jawa/fire_raid` and `jawa/raid_shape_fire` unless `dryRun` is true; `jawa/fire_incident`,
  `jawa/storyteller_fire` and `jawa/incident_schedule` of a raid incident that are not dry runs; `jawa/spawn_mech_cluster`;
  `jawa/lord_assault_spawn`; `jawa/lord_set_job` to an assault or siege job; a debug action whose path names a raid.
- **other-calls-pass.** A dry run, a hostile pawn that is spawned or ordered, and a non-raid incident pass.
- **allowed-item-may-stage.** A process whose `RM_RAID_FOR` names an item of `allow` may stage a raid (the work that builds the
  raid tools). An item that is not in `allow` may not.
- **chain-is-not-run.** While the pause is on, a chain listed in `chains` or stopped by a refused raid call records its
  skipped rows with `execution: not_run`. Those rows read `NOT_RUN` with the pause word in the acceptance report. The other
  chains go on, and verification counts only executed rows. The test lane refuses a job whose every chain is paused.
- **switch-unreadable-is-paused.** A switch that is missing or cannot be read is a pause, and its reason is named. When
  the control store cannot be read (Windows python with no copy of it), the chains that the file lists stay listed, so a
  listed raid chain is still not run.
- **one-command-lifts.** `raid_pause.py lift --why`, `pause --why`, `allow ITEM --why` and `disallow ITEM --why` write the switch and
  land it. Exit 0 written and landed; 2 refused, nothing written (no why, or a role run); 4 written and not landed.
- **briefs-carry-the-rule.** The builder's, the driver's, the steward's and the Designer's briefs, the test pilot and the bridge driver
  carry the rule or its pointer.
- **census-lists-every-call.** `raid_pause.py census` lists each live script that names a raid call and each tagged test, with its
  bars and its last row. A script that cannot be read is named.

## LIMITS

None.

Lists beside this page: `polish.md`.
