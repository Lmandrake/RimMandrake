# BOUNDARY: the RimWorld version guard, Design Version 0.1.0

Code: `src/Directory.Build.props` (the games' setting `RimWorldExpectedVersion`, the build's setting
`RimWorldReferenceVersion`, and the choice of `RimWorldManaged`),
`src/RimMandrake/Utils/game_version.py`, `src/RimMandrake/Utils/game_versions.json`, `src/RimMandrake/Utils/modset_builder.py` (`restore_full`), `src/RimMandrake/Utils/modlist_swap.py` (`restore`) (the games kept on another
version), `src/RimMandrake/Utils/game_paths.py` (`game_data`, `GAME_DATA`), `src/RimMandrake/Utils/stone_buildstats.py`,
`src/RimMandrake/Utils/game_instance.py` (`launch`, `install`, `version_guard`, `a_config_dir`), `src/RimMandrake/bridgetools/build.py` (`version_refusal` and the `RimWorldDir` it passes), `infrastructure/stevedesktop/rw_game.sh` (`up` of game a, its exe and its log), `src/RimMandrake/Utils/ops_watch.py` (`rimworld_version_reading`, the key
`disk.rimworld_version_off`) and its target in `src/RimMandrake/Utils/ops_watch_rules.json`, and since 2026-12-04
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBench.BridgeTools.csproj` (`JawaRimWorld`) and
`src/RimMandrake/bridgetools/closure_scan.py` (`CORE_ASSEMBLIES`) and `src/RimMandrake/Utils/modcheck/runner.py`
(`stamp_list_version`, called by `compose_test_list`).
Item: `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`, written 2026-12-03. At 1:38 PM PST that day Steam
replaced ArchBig's RimWorld 1.6 with 1.7.5028 rev893. Steam's public branch had moved to 1.7, and
`AutoUpdateBehavior` 0 let the update in. A launch of ArchSmall was refused, and every C# build of the repo failed (660
CS errors), before anybody read a version. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_game_version_guard.py`. This page covers only these parts of the files named.

Later the same day the Conductor ordered (ct_000591, ct_000594): ArchBig and Steve1 stay on 1.7 while the owner
explores 1.7; ArchSmall and Steve2 stay on 1.6; every reader of game DATA for our work gets 1.6; and the standing reading
also watches the Workshop mods that a 1.6 game loads. The owner, about 3:18 PM PST: *"WE SHOULD NOT cause all of our
validation suites to go red on default, that's a huge amount of tokens for unknown problems. Let's do selective probe
testing only."* So the reading rings one fixed alarm item and starts nothing else.

On 2026-12-04 the owner said *"I don't think we need to keep any 1.6 Rimworld instances around anymore..."* and *"I
don't think we want 1.6 on SteveDesktop anymore, do we? Nor a bridge/companion for 1.6 there or anywhere..."*
(RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX). The games' setting became 1.7, the
companion's main target became 1.7 (net10.0), and the mods kept compiling against 1.6 through a second setting
(strategy §6 of `design/specs/2026-12-03-rimworld-1-7-move/strategy.md`: our net472 DLLs load on 1.7 unchanged).
ArchSmall moved to 1.7 on 2026-12-05 (dc9276d9ae), leaving no game on 1.6, and the 1.6 companion branch was deleted.

## ACCEPTS (the only inputs this is built for)

- **the-version-setting.** The element `RimWorldExpectedVersion` in `src/Directory.Build.props` holds one RimWorld
  `major.minor`, the version every game runs (since 2026-12-04 `1.7`); `game_version.expected()` reads it. The element
  `RimWorldReferenceVersion` in the same file holds the `major.minor` whose assemblies the mods compile against and
  whose Data the def readers read (today `1.6`); MSBuild and `game_version.reference()` read it. Every tool that stages
  a build already carries that file. `RM_RIMWORLD_VERSION_FILE` names another file (a props file, or one line), for a
  test only.
- **the-games-kept-on-another-version.** `src/RimMandrake/Utils/game_versions.json`, `games`: game name ->
  `major.minor`, for each game that runs another version than the project's. A game not named expects the project's.
  `RM_GAME_VERSIONS_FILE` names another file, for a test only.
- **a-game-install.** A folder that holds `Version.txt`, whose first word is `major.minor.build` (for example
  `1.6.4871 rev590`). Each game's install is `game_instance.game_dir(<game>)`: Steam's for ArchBig and Steve1, the
  game's own copy for ArchSmall and Steve2.
- **a-steam-manifest.** For a Steam-managed install, `<steamapps>/appmanifest_294100.acf` beside `common/RimWorld`,
  read only.

## DOES NOT SURVIVE (not promised)

- **a-version-change-inside-a-major-minor.** A 1.6 build that is not 1.6.4871 passes. The guard compares
  `major.minor` only.
- **a-launch-that-does-not-go-through-game-instance.** A start by hand, by Steam, or by a tool that runs
  `RimWorldWin64.exe` itself is not checked. `rw_game.sh up` reads the guard for game a (`game_version.py refuse a`)
  and starts a named game through `game_instance.launch`; `./game` starts nothing.
- **a-csproj-that-sets-its-own-managed-folder.** `JawaBench.BridgeTools.csproj` reads `RimWorldManagedDir`, and a build
  given `/p:RimWorldManaged=...` names its own folder: the props do not choose for them. `build.py` checks the
  companion's install itself (the promise below); a `dotnet build` of that csproj by hand is not checked.
- **a-workshop-mod-whose-1-6-files-go-in-another-way.** The Workshop check reads `supportedVersions` and the version
  folders (and `LoadFolders.xml`) of each loaded mod. A mod that keeps both but empties its 1.6 folder is not seen.
- **a-mod-loaded-from-both-places.** A mod whose packageId is in the game's own `Mods` folder is read there, and its
  Workshop copy is not checked.
- **steam-acting-between-two-readings.** The standing reading runs on the ops_watch beat. Steam can update a game
  between two beats.
- **a-reading-of-steve-before-its-clone-has-this-file.** SteveDesktop's games are read through its own clone's
  `game_version.py`. Until that clone holds the file, SteveDesktop reads UNMEASURED with that reason.

## PROMISES (each one is owed a test of the same name)

- **a-reader-of-game-data-gets-the-expected-version.** `game_paths.GAME_DATA` (read lazily, `from game_paths import
  GAME_DATA` included) is the `Data` folder of the first install that reads the reference `major.minor`
  (`RimWorldReferenceVersion`, not the games' version), and, when no install here reads it, of the first that reads the
  games' version (SteveDesktop from 2026-12-04, both games 1.7, no 1.6 install its Windows python can reach): the caller's own
  install, then game a's (Steam's), then each named game's own copy, then a copy under `<agent storage root>/backups`
  (`RM_GAME_BACKUPS_ROOT` in a test). When an install reads another version and none reads either, the read
  raises `WrongRimWorldData`, naming each install and its version. When no install's version can be read at all, it is
  the caller's own path, as before. A tool that reads no game data imports `game_paths` as before.
- **a-game-may-be-kept-on-another-version.** A game named in `game_versions.json` launches on its named version and is
  refused on the project's; a copy for a game of the project's version from it is still refused, and the refusal names
  the game that expects the version.
- **game-a-s-list-is-read-on-every-machine.** `game_instance.a_config_dir()`, the Config folder whose `ModsConfig.xml`
  the Workshop check reads for game a, is `RM_GAME_A_USERDATA`'s when that is set, else the default user's LocalLow
  (Archmagi's), else the one Windows user's LocalLow that holds RimWorld's Config (SteveDesktop's, read over ssh with no
  test-centre environment). With two such users and no default it guesses none.
- **a-workshop-mod-that-lost-the-version-rings.** `game_version.workshop_check` names each Workshop mod that a game
  expecting the project's version loads (its `ModsConfig.xml`, less the mods of the game's own `Mods` folder; each folder
  read by the mod's own `packageId`, never a dependency's that its `About.xml` names first) and whose
  `supportedVersions` lacks that version, or which has a newer version folder and none of that version (no
  `LoadFolders.xml` entry either). A Workshop or list that cannot be read is could-not-look. The standing reading counts
  each such mod by name. A mod named under `workshop_measured` -> `<major.minor>` in `game_versions.json`, with the
  evidence that it works on that version though it does not declare it (Cherry Picker on 1.7: probe 3 of the 1.7 move),
  is returned under `known` with that evidence and is not counted.

- **a-list-that-lost-the-version-is-not-written.** `game_version.list_refusal(config, game, install)` gives a refusal
  text when a stored list, written onto a game, would load a Workshop mod that `workshop_check` counts as lost for the
  version that game expects (a mod under `workshop_measured` is not counted); a list, Workshop or setting that cannot be
  read is a refusal too, with its reason; else None. The two writers of `ModsConfig.FULL.LATEST.xml`,
  `modset_builder.py --restore-full` (`restore_full`) and `modlist_swap.py --restore --apply` (`restore`), ask it for
  the game they write (`list_refusal_here`, `RM_GAME_INSTANCE`) and write nothing on a refusal unless given
  `--despite-lost "<why>"`. The danger: one hand `--restore-full` put the 1.6-era FULL.LATEST (79 Workshop mods with no
  1.7) on ArchBig on 2026-12-15 06:37Z and the standing reading rang (`OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ`); the
  owner ruled 2026-11-24 that the full list is no longer needed. Its test runs `selftest_full_list_lost_refused.py`.
- **the-expected-version-is-one-setting.** `game_version.expected()` returns the `major.minor` of the one
  `RimWorldExpectedVersion` element of `src/Directory.Build.props` (1.7), and `game_version.reference()` that of the one
  `RimWorldReferenceVersion` element (1.6); each is read apart. A file that is absent, a props file with no such
  element or with two, or a value that is not `<int>.<int>` raises `CouldNotLook` with the path: never a default.
- **a-launch-of-a-game-of-another-version-is-refused.** `game_instance.launch(<game>)` reads that game's
  `Version.txt` before it starts anything. On a different `major.minor` it raises `Refused`, and starts no process. The
  text names the game, both versions, and the two ways through: a game or a copy that reads the expected version (it
  names each 1.6 copy under `backups/` of the agent storage root), or a change to `RimWorldExpectedVersion`. A
  `Version.txt` that cannot be read refuses as well, with the reason.
- **rw-game-up-refuses-game-a-of-another-version.** `rw_game.sh up` for game a exits 3 with the refusal before it
  starts Steam or the game.
- **a-named-1-7-game-is-seen-up-by-its-own-port-line.** `game_instance.launch(<named game>, wait=True)` reads the
  game's own port line (`[RimBridge] ... on port <its port>`) in its `-logfile` (1.6) or in its folder's
  `Logs/Player.log`. 1.7 ignores `-logfile` and writes the user's default `Logs/Player.log`; `log_route.py` points that
  `Logs` at the named game's own folder during its start, so its port line lands in its own folder and no other game's
  log is read (design/specs/2026-12-04-one-log-per-game/boundary.md).
- **a-named-1-7-game-starts-past-the-driver-warning.** `game_instance.seed_def_settings` (run by `prepare`, before a
  named game starts) copies game a's `Config/DriverWarningDismissed.txt` into the named game's Config when it is absent
  or differs, so a 1.7 game does not stop at the outdated-driver dialog; a second seeding copies nothing.
- **a-composed-list-carries-the-version-of-its-game.** `modcheck/runner.compose_test_list` writes `<version>` as the
  version of the game that reads the list (`modset_builder.game_version`) when the file's major.minor differs, and adds
  it when absent; the same major.minor is kept, and a game version that cannot be read leaves the file's own stamp.
- **rw-game-up-starts-a-1-7-game-a.** `rw_game.sh up` starts the exe that game a's folder holds (`RimWorldWin64.exe`,
  else 1.7's `RimWorld.exe`), and `up --wait` reads the bridge port from the newer of `<logdir>/Player.log` and
  `<logdir>/Logs/Player.log` (1.7's place) written since the start.
- **a-launch-of-a-game-of-the-expected-version-goes-on.** A game whose `Version.txt` reads the expected
  `major.minor` launches as before.
- **no-copy-is-made-from-an-install-of-another-version.** `game_instance.install(<game>)` refuses a first copy and a
  `--refresh` from a source of another version (or of an unreadable version), and copies nothing.
- **a-kept-copy-takes-no-file-from-a-source-of-another-version.** When the named game already holds its own install,
  `install` copies none of the top-level files it lacks from a source of another version, and returns the kept copy
  unchanged.
- **the-reading-counts-each-game-off-the-expected-version.** `game_version.check()` gives one row per game of this
  machine (`game_instance.instances()`): its folder, its `Version.txt`, `match` true or false, or `could_not_look`; for
  a Steam-managed install also the manifest's `buildid`, `TargetBuildID`, `BetaKey` and `AutoUpdateBehavior`, and
  `steam_update_pending` when both build IDs are present and `TargetBuildID` differs from `buildid`.
  `TargetBuildID` `0` means no update is queued.
- **the-standing-reading-rings-one-fixed-alarm.** `ops_watch.rimworld_version_reading` writes
  `disk.rimworld_version_off`: MEASURED, the count of games, here and on each ssh host, that read another `major.minor`
  or that Steam will update, with a cause that names each. When no game could be read it is UNMEASURED, never 0. The
  rules' target on that key has `alarm` true and the fixed name `OPS_RIMWORLD_VERSION_OFF_RESTORE`.
- **the-companion-targets-the-version-its-game-expects.** `bridgetools/build.py` builds the companion for the
  `major.minor` that its game expects (`game_version.expected_for`: the game's line in `game_versions.json`, else the
  games' setting), and only for 1.7 (the 1.6 net472 branch is deleted). 1.7 is net10.0 against the install's own root
  assemblies (`Assembly-CSharp.dll`, `UnityStubs.dll`, `Waylith.UnityCompat.dll`) and RimBridgeServer's and Harmony's
  `1.7` folders, built with the .NET 10 SDK (`RM_DOTNET10`, else `<user>/.dotnet10/dotnet.exe`; kept apart from the
  shared `<user>/.dotnet`, so every other build keeps SDK 8). A game expecting 1.6 or whose install reads another
  version than it expects is refused (the promise below).
- **a-refresh-from-a-1-7-install-makes-a-whole-1-7-copy.** `game_instance.install(<game>, refresh=True)` from a 1.7
  install (it holds `RimWorld.exe` and no `RimWorldWin64.exe`), for a game that expects 1.7, copies every top-level file
  and the folders `Data`, `vulkan`, `BridgeTools` and `Mods`, and then deletes the 1.6 engine left in the copy
  (`RimWorldWin64.exe`, `UnityPlayer.dll`, `UnityCrashHandler64.exe`, `RimWorldWin64_Data`, `MonoBleedingEdge`), naming
  each deletion `-<name>` in its result. The copy's own `Mods` and `BridgeTools` stay, and `exe_in()` of the copy is
  `RimWorld.exe`. Other folders of the source (`ModsRetired`, asides) are not copied.
- **a-companion-build-for-a-game-of-another-version-is-refused.** `bridgetools/build.py` compiles the companion against
  the install of the game that it names (`--instance`, else `RM_GAME_INSTANCE`, else game a), and passes that install
  as `RimWorldDir` for game a too, so the csproj's default folder never decides. Before it writes, builds or deploys
  anything, it reads that install's `Version.txt`. The companion targets the `major.minor` its game expects. On another one,
  it exits non-zero with one error that names the game, both versions, the setting, and each game of this machine
  whose install reads the version it expects (`game_version.games_reading`), and builds nothing. A `Version.txt` that
  cannot be read refuses too, with the reason. A game that reads the version it expects builds as before.
- **the-build-reads-managed-assemblies-of-the-expected-version.** `src/Directory.Build.props` chooses
  `RimWorldManaged` from the first install, in order (Steam C:, Steam `D:\SteamLibrary`, ArchSmall's own copy, the
  1.6 backup of ArchSmall's copy, the 1.6 backup of Steve1's install, both under `D:\ClaudeWork\backups`), whose
  `Version.txt` starts with the reference `major.minor` (`RimWorldReferenceVersion`) and which holds
  `RimWorldWin64_Data\Managed\Assembly-CSharp.dll`. When the chosen folder's install does not read the reference
  version, the build stops with one error that names both versions and that setting.
- **a-build-without-a-c-workshop-finds-the-workshop-mods-of-the-expected-version.** On a machine with no Steam C:
  Workshop folder (SteveDesktop), `src/Directory.Build.props` sets `WorkshopRoot` to the `Mods` folder of the 1.6
  game's own copy (`$(_RwInstB)\Mods`), which holds the Workshop mods by id. A machine that holds the C: Workshop
  folder, a csproj that sets `WorkshopRoot` before the props, and a `/p:WorkshopRoot=` keep their own folder.

- **the-msbuild-probe-takes-a-dotnet-with-an-sdk.** The test of the promise above takes the first `dotnet` that lists
  an SDK (PATH, then `~/.dotnet`, then the Windows ones): a runtime-only `dotnet` gives no reading of the props.
- **an-msbuild-probe-that-cannot-take-its-reading-is-not-a-fail.** With no `dotnet` with an SDK, with an MSBuild that
  cannot run a trivial project, or with an MSBuild call that meets its 60 s deadline, the probe prints
  `COULD NOT LOOK` with the reason, records no FAIL, and the test's last line counts it. An MSBuild that runs and
  answers wrongly is a FAIL. Evidence: on 2026-12-03 the tip verifier's unit reached a runtime-only `dotnet` and read
  three FAILs on a sound main.

## LIMITS

- The ssh reading of a host has the hang guard of the load reading (`LOAD_SSH_MAX_S`, 30 s): a hung host holds the beat.
- The Workshop check keeps each Workshop folder's reading by the manifest id that `appworkshop_294100.acf` gives it,
  and each game's own `Mods` folder by its folder names, so a pass re-reads only the folders that Steam or a deploy
  changed. A cold read of Archmagi's 1268 folders took 10.4 s (their stats alone 5.8 s), against the ops sense phase's
  15 s kill, on 2026-12-03; it is paid once per machine, then a pass reads one manifest file. A background rebuild was
  tried first and dropped: its child died with the ops beat's systemd unit.

## Offline simulation: yes

The tests run the real `game_instance.launch` and `install` against fake installs (`fake_two_games.py`), the real
`game_version.check` against fake folders and manifests, and the real `ops_watch.rimworld_version_reading` with the
host reading canned. The MSBuild promise is read with the real `dotnet msbuild` on Archmagi (`winbuild.py`), red and
green, recorded beside the commit: a fake MSBuild would test nothing.
