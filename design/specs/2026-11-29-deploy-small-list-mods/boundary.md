# BOUNDARY: a visit deploys every repo mod of the mod's small list, and a row records the build of each, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/build_match.py` (`list_repo_mods`, `list_builds`, the `list_builds` field of `identity`,
the list rule of `judge_row`) and `src/RimMandrake/rimflow/maturation.py` (`list_deploy_args`, `deploy_state`, `deploy_paths`,
`_named_in_repo`, `LIST_DEPLOY`, `LIVE_IN_RUN_RULE`, `BRIDGE_RULES`, `bridge_rules`), and
`src/RimMandrake/rimflow/maturation_autonomy.py` (`live_rules`, which renders `bridge_rules`). Item: `RIMMANDRAKE_DEPLOY_SMALL_LIST_MODS_BEFORE_VISIT_ASH_FIX_NEVER_REACHED_GAME`,
written 2026-11-29. Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_deploy_small_list.py`.
The deploy step's other promises stay on `design/specs/2026-11-20-launch-refusal-wait-and-deploy/boundary.md`.

Why: FlowWorks in-game visit 14 failed `sc_canal_fire` at 6:29 PM PST 2026-11-28 on a Pyrelands patch. Pyrelands is
inside the composed mod Baroque Biomes (`mandrake.rm.biomes`), which is on the FlowWorks small list. The Pyrelands fix
`cffdcdf2a8` landed at 7:38 PM PST. The rerun at 12:13 AM PST 2026-11-29 on ArchBig recorded MOD FAILURE, "same cause as
before". At 12:50 AM PST the plan `deploy_custom_mods.py --instance ArchBig --compose biomes` showed
`Biomes/Pyrelands/Assemblies/FireEcologyHook.dll` and its `.srchash` older than main. Cause, measured in the code and in
`D:\ClaudeWork\rimmandrake\dispatcher\maturation\game_deploy\FlowWorks.log` on Archmagi: every FlowWorks visit deploy ran
`deploy_custom_mods.py --mod FlowWorks`. `deploy_state` read only the mod under test, and `deploy_paths` named only
`src/RimMandrake/FlowWorks` and `bridgetools`. So a change to another mod of the list never read as drift and never made
a deploy stale. The last ArchBig deploy was at 5:43 PM PST, before the fix. The row named only FlowWorks' build.

## ACCEPTS (the only inputs this is built for)

- **a-small-list-file.** `design/concepts/<Mod>/version/small_list.json`: `tier` (a `modset_builder` tier) and `also`
  (packageIds). A mod with no such file has a list of one: the mod itself.
- **our-about-files.** `src/{RimMandrake,RimStarWars,RimUtinni}/<Mod>/About/About.xml`. The repo mods of a list are the
  closure of the tier's `want` (plus `also` and the mod itself) over the `modDependencies` of these files. A mod that no
  About.xml here names (a DLC, a workshop mod) is not a repo mod and is not deployed by us.
- **the-compose-file.** `src/RimMandrake/Biomes.compose.json`. A member of the current `compose_wave` deploys inside
  Baroque Biomes. Baroque Biomes' own packageId (`about.packageId`) depends on the union of its members' dependencies.
- **a-deploy-plan.** The text `deploy_custom_mods.py` prints in plan or `--apply` mode (the 2026-11-20 page).

## DOES NOT SURVIVE (not promised)

- **a-check-that-reads-a-mod-off-its-list.** A row records only the mods of the list. A check that reads a mod that is
  not on its small list is a fault of the list (`small_list.py check`), not of this record.
- **an-xml-drift-in-another-list-mod-after-the-deploy.** The row's record of another list mod compares its deployed
  `.srchash` stamps and DLLs with the source of the row's commit. A def or patch changed in the game folder by hand,
  after the deploy, with the same DLL, is not seen in the row. The deploy before each visit reads every loaded file.
- **a-list-mate-the-check-reads-without-declaring-it.** A check that runs code of a list-mate that the mod under test
  does not depend on (the bridge's tools, say), and that declares no path of it, keeps its row when that list-mate
  changes. Declare the path in `exercises.json`.
- **a-row-written-before-this-record.** A row with no `list_builds` is judged as before: what other mods it ran on is
  unknown, and it is not sent back for that alone.

## PROMISES (each one is owed a check of the same name)

- **the-list-names-each-repo-mod.** `list_repo_mods` gives every repo mod of the tier's closure: for FlowWorks'
  `flowworks_list`, FlowWorks, GimmeSomeSlack, Patches and Baroque Biomes (with every member, Pyrelands included).
  An unreadable small list, an unknown tier or an unreadable compose file is could-not-look, never a list of one.
- **the-plan-reads-every-repo-mod-of-the-list.** `deploy_state` runs one plan for the whole list:
  `--compose biomes --with <each other repo mod>` when Baroque Biomes is on the list or the mod is composed, else
  `--mod <each>`. A drifting DLL of another list mod (Pyrelands in Baroque Biomes) reads `drift`, and the fix line names
  the whole command.
- **a-list-mod-dll-deploys-with-the-game-down.** On a fake game folder, with the game up: the game is stopped, the
  `--apply` covers the list mod's DLL, the game is started, and the plan reads current again.
- **an-unwritten-file-never-reads-done.** On a fake game folder, a file the `--apply` cannot write (locked) gives
  `fail`, and the text names that file and why. A visit never launches on that result (`launch_mod` refuses a repaired
  result that is not `ok`).
- **a-list-mod-change-makes-the-deploy-stale.** `deploy_paths` names the source folder of each repo mod of the list, so
  a commit to a member of Baroque Biomes after a FlowWorks deploy reads the deploy stale (`deploy_stale`).
- **a-row-records-each-list-mod.** `identity` writes `list_builds`: for each repo mod of the list but the mod under
  test, its packageId, its deployed folder, and `current` (true when each deployed `.srchash` and the DLL beside it
  equal the source of the row's commit, false when one differs, null when it could not be read), with `why`.
- **a-row-on-a-stale-list-mod-does-not-count.** `judge_row` does not count a row whose `list_builds` names a mod that
  was not current, or could not be read, when no list-mate relation was read: the check runs again, and the reason
  names the mod.
- **a-stale-list-mate-the-check-does-not-read-keeps-the-row.** With the list-mate relation (`list_mate_relation`, set
  by `visit_relation` for the Stage 6 exit), a row whose stale list-mate the check reads nothing of still counts. A
  stale list-mate sends the row back when its build could not be read, when the mod under test needs it (its
  About.xml's `modDependencies`, closed; `list_repo_mods(own=True)`), when the check declares no path in the repository
  (in the table or in `exercises.json`, or the declarations cannot be read), or when a declared path lies in or above
  the list-mate's source folder. Item `RIMMANDRAKE_FIX_STALE_LIST_MATE_VOIDS_ALL_LIVE_ROWS`: Ignition visit 1 on
  2026-12-04 sent all its passed rows back for a GimmeSomeSlack change. GimmeSomeSlack is on Ignition's list only
  because the bridge's companion tools need it, and no Ignition check reads it.
- **the-name-search-is-one-pass.** The search for repo files that name a game-only texture (`_named_in_repo`) runs one
  `git grep` whatever the number of names, and gives the same names as the search of one pattern per name. Baroque
  Biomes is now on the FlowWorks path, and on SteveDesktop its copy held thousands of game-only textures: one pattern per
  name timed out at 120 s and the plan read could-not-look (2026-11-29). One pass took 4 s.
- **the-brief-deploys-the-list.** The builder's and the driver's briefs name the one command that reads and deploys the
  whole list with the game down for a DLL (`maturation.py game-repair <Mod> --game <name> --kind visit --purpose …`),
  never `deploy_custom_mods.py --mod <Mod>` alone.

## LIMITS

None of its own. The plan and the deploy keep the limits of the 2026-11-20 page.

## Offline simulation: yes

The checks run the real `deploy_state`, `game_repair`'s repair and `identity` against a fake game folder in a temp
tree, a fake deploy tool that copies between that folder and a temp source tree, and the fake game operations of
`selftest_launch_wait_and_deploy.py`. The live half (a deploy to ArchBig) is UNRUN on this run, with its command on the
item.
