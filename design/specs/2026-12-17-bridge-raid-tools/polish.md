# Polish: bridge raid tools

- `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs` (`jawa/fire_raid`): Description omits its refusals (no map, unknown kind, count, spacingTicks, friendly, points, spawnCenter); risk: callers hit runtime errors instead of reading tool metadata.
- `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs` (`jawa/fire_raid`): `JawaBenchRaidTrace.Armed` reset runs outside `finally`; risk: an exception in `TryExecute` leaves raid trace hooks armed.
- `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRaidTools.cs` (`GenPre`/`GenPost`): no Harmony finalizer pops `open` on throw; risk: an exception inside `TryGenerateRaidInfo` leaks a stale row on `open`.
