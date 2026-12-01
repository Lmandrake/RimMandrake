A wrapper selftest that calls a slow suite through subprocess must not pass its own timeout= below the runner's hang guard (run_selftests.PER_TEST_TIMEOUT_S): the inner TimeoutExpired reads a slow pass as CRASH, not UNMEASURED. selftest_swim_shore_reach had timeout=580 on a suite that took 335 s alone and more under the nightly's shared dotnet_lock. Also: a check that greps for a name must not match its own grep argv; test it once the file is tracked.
item: SELFTEST_FIX_SWIM_SHORE_REACH_QNSJ
home: design/specs/2026-11-22-selftest-deadline/boundary.md
