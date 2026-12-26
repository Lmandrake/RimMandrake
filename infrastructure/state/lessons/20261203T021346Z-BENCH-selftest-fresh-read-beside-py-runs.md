selftest_fresh_read_beside.py runs only the tests that its main() lists by hand: a new test_ method left out never runs and the file reads OK, so a red-first test looks green. Add the name to main() and check that the 'Ran N tests' count rose.

The same in selftest_job_watch.py: two new tests never ran; boundary_check.py <page> --tests <file> names a test that main() does not list.
item: RIMMANDRAKE_RESTART_QUIET_FILE_SCAN_3580_NEVER_READ
