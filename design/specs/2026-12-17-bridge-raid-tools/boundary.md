# Boundary for the bridge raid tools: `jawa/raid_catalog`, `jawa/raid_trace`, `jawa/screen_cells` and the richer `jawa/fire_raid`

Code: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRaidTools.cs` and `jawa/fire_raid` in `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`.
Selftest: `python3 src/RimMandrake/Utils/selftest_bridge_raid_tools.py`.
Item: `RIMMANDRAKE_BUILD_RICH_RAID_TOOLS_INTO_THE_BRIDGE`. The owner, 2026-12-17 about 10:10 PM PST: "please build that into the Bridge right now ... Make it a rich capability: what faction, what strength, etc... List the kinds of raids available and allow selection."

## Accepts

- `jawa/raid_catalog points faction`: a current map. It reads what can raid that map now.
- `jawa/raid_trace action=arm|read|status|off since=N`: any game state. It records only while armed.
- `jawa/screen_cells max pawnsOnly`: a current map with the map view drawn.
- `jawa/fire_raid` takes the old parameters plus `kind`, `count` (1 to 10), `spacingTicks` (60 to 600000), `seed` (pawnGroupMakerSeed) and `raidNeverFlee`. `dryRun` defaults to true.

## Does not survive

- Infestation and mech-cluster incidents never call `TryGenerateRaidInfo`, so `jawa/raid_trace` and the `groups` of `jawa/fire_raid` do not see them. `jawa/raid_catalog` marks those kinds `traced:false`.
- Raids 2..count of `jawa/fire_raid` are queued on `Storyteller.incidentQueue`. The storyteller's own gates (and any pause or calm gate) can still hold them. `queued[]` reports whether each one was added, not whether it arrived.
- `firstTargetCell` is the targetA cell of the first job that any raider of the group starts. A raider whose first job has no cell target leaves it null.
- `jawa/screen_cells` maps cell centres only. A thing larger than one cell is placed at its Position cell.

## Promises

- **every_tool_says_what_it_refuses.** Each of the three new tools, and `jawa/fire_raid`, has a description that names what it refuses. The read tools start with "READ ONLY".
- **fire_raid_stays_a_dry_run_by_default.** `dryRun` defaults to true. The real firing still goes through `JawaBenchAwareness.BridgeBegin` / `TryExecute` / `finally BridgeEnd`.
- **every_kind_names_a_real_incident.** Each raid kind maps to an IncidentDef, and each strategy kind maps to a RaidStrategyDef, and each name exists in the 1.6 defs read for this page. An unknown kind is refused with the list of kinds.
- **the_trace_hooks_follow_the_hook_rules.** The five hooks are on `src/RimMandrake/bridgetools/HOOKS.md`, contained, thread-checked and `__runOriginal`-aware. A postfix whose prefix never ran counts an orphan.
- **the_trace_is_registered_as_test_only.** `jawa/raid_trace` is FTestOnly in CAMPAIGN (arm refused, read/status/off allowed), and read/status are declared reads for the run lock.
- **the_trace_records_the_group_fields.** A trace row carries faction, strategy, arrivalMode, pointsBeforeFactor, pointsAfterFactor, pawnCount, spawnCell, firstTargetCell and ticksToArrive.
- **screen_cells_matches_capture_overlay.** `jawa/screen_cells` returns the keys that `capture_overlay.py` requires: success, screen, cellPx, origin, view, and things with id, def, x, z, sx and sy.

## Live proof

See `design/specs/2026-12-17-bridge-raid-tools/live_proof.md`.
