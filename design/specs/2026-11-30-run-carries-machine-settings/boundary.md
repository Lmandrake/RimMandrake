# BOUNDARY: a detached run carries its machine's settings, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/detached_helper.py` (`MACHINE_ENV`, `machine_setenv`, used by `launch_argv` and
`return_argv`). Item `RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS`, written 2026-11-30. Each promise
has a test of its name in `src/RimMandrake/rimflow/selftest_detached_helper.py`.

Why: SteveDesktop's settings live in `infrastructure/stevedesktop/testcentre_env.sh`, which `.bashrc` sources. A
detached run's Bash tool runs a non-interactive bash from Claude Code's shell snapshot. Measured 2026-11-30 on
SteveDesktop (snapshot `snapshot-bash-1796029413251-ruu63r.sh`): the snapshot exports `PATH` only, so a run's own
`./publish` read none of those settings. Its door checks took two slots and made a text tree, where the machine keeps
one check tree by the owner's card of 2026-11-29.

The same file sets the machine's game paths (`RM_STEAMAPPS`, `RM_GAME_USERDATA`, `RM_GAME_LOGDIR`, `RM_DATA_ROOT`,
`RM_INSTANCES_ROOT`, and `WSLENV`, which carries their `/p` forms into a `python.exe` child). Measured 2026-12-01 on
SteveDesktop (item `RIMMANDRAKE_RESOLVE_MOD_LISTS_ON_STEVEDESKTOP_TWENTY_ONE_CHECKS_RERUN`): a unit without them read
Archmagi's `C:\Program Files (x86)\Steam` folder, an unrelated install there with no `Data` or workshop folder, so every
tier read "missing" and `overmeasure.py` could not judge Gimme Some Slack's checks. `build_match._resolve_tier` now names
an install with no `Data` folder as unset game paths (test in `src/RimMandrake/rimflow/selftest_build_match.py`).

## ACCEPTS (the only inputs this is built for)

- **a-launcher-that-has-the-settings.** The process that runs `detached_helper.py launch` has the machine's settings in
  its environment: an ssh command (`.bashrc` sources the file), or a unit that sources it (`rm-clone-return.service`,
  `rm-pool-room.service`).

## DOES NOT SURVIVE (not promised)

- **a-launcher-without-the-settings.** A launch from a process that never sourced the file carries nothing, and its run
  uses the defaults (two slots, a text tree).
- **a-setting-not-in-the-list.** Only the `MACHINE_ENV` names are carried.

## PROMISES (each one is owed a test of the same name)

- **a-run-carries-its-machines-settings.** Each `MACHINE_ENV` variable that the launcher's environment sets goes into
  the run's unit (`--setenv`), and into its return unit. A variable that the launcher does not set is not added.
- **a-run-carries-its-machines-game-paths.** The game-path variables of `MACHINE_ENV` that the launcher sets go into the
  run's unit. A named game's own value (`game_instance.env`: its `RM_GAME_USERDATA`, `RM_GAME_LOGDIR`, `WSLENV`) stands,
  and each name is set once.

## LIMITS

None.
