# BOUNDARY: every selftest starts with a clean environment

Code: `src/RimMandrake/Utils/selftest_env.py` (`KEEP_RM_VARS`, `DROP_NON_RM_VARS`, `STORE_VARS`, `clean_base`,
`clean_env`), `src/RimMandrake/Utils/run_selftests.py` (`_own_tmp`), `src/RimMandrake/Utils/publish.py` (`door_env`,
`_run_tree_checks`), `src/RimMandrake/Utils/publish_ejected_repair.py` (`validate`),
`src/RimMandrake/Utils/tip_check.py` (`_run`), `src/RimMandrake/Utils/door_result_cache.py` (`ENV_PER_RUN`,
`runner_version`), `src/RimMandrake/Utils/known_results.py` (`ENV_PER_RUN`, `_env_value`, `runner_version`).
Tests: `src/RimMandrake/Utils/selftest_clean_env.py`.

Item: `RIMMANDRAKE_ISOLATE_EVERY_SELFTEST_FROM_ALL_LIVE_STORES`. Evidence: between 2026-12-20 and 2026-12-25,
flags in `infrastructure/state/code_review/flags` recorded seven selftests going red on correct code from live
stores, locks, or inherited `RM_` variables (`selftest_no_owner_presence.py`, `selftest_review_identity.py`,
`selftest_timers_guard.py`, `selftest_tick_names_steve_games.py`, `selftest_work_router.py`,
`selftest_account_route.py`, `selftest_conductor_window.py`) and two writing outside their temp folder
(`selftest_statusline.py`, `selftest_conductor_reset_mode.py`).

## ACCEPTS (the only inputs this is built for)

- **a-runner-launch.** Any selftest or check started by `run_selftests.py`, the publish door (`publish.py` and
  `publish_ejected_repair.py`), or the tip check (`tip_check.py`, which runs checks through `publish._run_tree_checks`).
- **a-keep-list-variable.** An `RM_` variable named in `selftest_env.KEEP_RM_VARS` (runner tracing, slot, nesting,
  and machine-local read-only install or toolchain locators) or an ordinary non-`RM_` variable outside
  `selftest_env.DROP_NON_RM_VARS`.

## DOES NOT SURVIVE (not promised)

- **a-bare-python-invocation.** Running `python3 src/.../selftest_x.py` directly outside all three runners inherits
  the caller's shell environment unchanged.
- **a-hardcoded-live-path-with-no-env-override.** A module that opens a live file without consulting any environment
  variable or `test_process.under_test()` is not redirected by environment isolation alone.
- **winbuild-on-linux-tmp.** `RM_DATA_ROOT` is dropped rather than pointed at a Linux temp folder because Windows
  `dotnet.exe` mod tests require a Windows-accessible build root resolved by `rmpaths.py`.

## PROMISES (each one is owed a test of the same name)

- **inherited-rm-variables-are-dropped-by-all-three-runners.** A probe selftest that prints `RM_ACCOUNT_ROUTE`,
  `RM_HOST_SWITCH_FILE`, and an arbitrary `RM_CUSTOM_SENTINEL`, run through `run_selftests.py`, the publish door
  (`publish._run_tree_checks`), and `tip_check.py` (`tip_check.check`) with all three set to sentinels in the parent
  environment, receives none of the sentinels.
- **store-and-lock-variables-point-at-per-test-scratch.** In all three runners, every variable in
  `selftest_env.STORE_VARS` points inside the test's own `TMPDIR` scratch folder, never a live store. Every runner sets
  `RM_UNDER_SELFTEST` to `1`.
- **named-keep-list-variables-survive-unchanged.** Variables on `selftest_env.KEEP_RM_VARS` (such as `RM_STEAMAPPS`
  and `RM_NATIVE_DOTNET`) and ordinary non-`RM_` variables pass through unchanged in all three runners.
- **non-rm-live-leaks-are-dropped.** Inherited non-`RM_` live state variables (`GABP_SERVER_PORT`, `GABP_TOKEN`,
  `RIMFLOW_SEAT`, `RIMFLOW_LEDGER`, `AUGUR_SNAPSHOT`, `AUGUR_LIVE_DIR`) never reach the child selftest.
- **caches-ignore-per-test-store-paths.** `door_result_cache.ENV_PER_RUN` and `known_results.ENV_PER_RUN` include
  every key of `selftest_env.STORE_VARS`, and `known_results._env_value` reads the cleaned base environment so dropped
  inherited `RM_` variables and per-test scratch store paths do not cause spurious cache misses or disagreements.
- **probe-check-catches-leaked-sentinel.** Running the probe check against an uncleaned environment where a sentinel
  for `RM_ACCOUNT_ROUTE` or `RM_HOST_SWITCH_FILE` reaches the probe fails loudly.

## OFFLINE SIMULATION: no

All three runners execute real planted probe selftests in temporary directories and repositories. Plain tests decide
each promise.
