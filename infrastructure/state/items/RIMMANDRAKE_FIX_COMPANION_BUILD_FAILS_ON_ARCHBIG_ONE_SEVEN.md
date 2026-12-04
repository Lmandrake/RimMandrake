# RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN

Found by the Conductor at its wake of 4:36 AM PST 2026-12-04, from the journal of `testq-tick.service`.

## spec
The test lane of SteveDesktop stages the bridge companion DLL (JawaBench.BridgeTools) with
`src/RimMandrake/Utils/testq/companion_stage.py`. Since Steam made ArchBig RimWorld 1.7.5028 (1:38 PM PST 2026-12-03),
each pass of that stage fails. The journal shows one failure about every 90 seconds, for two source hashes (48c0c7fb6306,
ffe48496ab2d). The log `D:\ClaudeWork\rimmandrake\testq\companion_stage.log` ends:
`error : Assembly-CSharp.dll not found at C:\Program Files (x86)\Steam\steamapps\common\RimWorld\RimWorldWin64_Data\Managed`.

The cause is known (`design/specs/2026-12-03-game-version-guard/report_2026-12-03.md`, tool 7):
`src/RimMandrake/bridgetools/build.py` passes `RimWorldDir` only for a named game. For the default game (ArchBig) the
csproj falls to Steam's folder, which now holds 1.7 with another layout. The report listed the break and filed no ticket.

The harm: a change to the bridge's C# does not reach the SteveDesktop test lane, so Steve2 (1.6) runs an old companion.

The fix: the stage builds the 1.6 companion against a 1.6 install (ArchSmall's own copy,
`D:\ClaudeWork\rimmandrake\instances\b\game`, through `game_instance.py` or the game version guard, never a hard-wired
path). A build for the default game on a version that the companion does not target names the version and the game in
its error. Whether a companion for the 1.7 games is owed is not part of this ticket: the 1.6 companion on 1.7 is
UNMEASURED (the same report).

Offline simulation: yes. The stage's test gives the real stage code a fake build runner and a fake version reading.

## verify
`python3 src/RimMandrake/Utils/run_selftests.py --only selftest_companion_stage`, red before the fix. Then one real
pass of the stage on Archmagi: `companion_stage.log` ends with a staged companion for the current source hash.

## criteria
- With the default game on 1.7 and a 1.6 install present, the stage builds against the 1.6 install. Today this check
  is red: the build fails.
- The journal of `testq-tick.service` shows `companion_stage: staged <hash>` for the current source, and no new
  `failed` line in the 10 minutes after the fix lands.
- A build for a game whose version the companion does not target fails with an error that names the game and both
  versions.

## refs
file: src/RimMandrake/Utils/testq/companion_stage.py
file: src/RimMandrake/bridgetools/build.py
