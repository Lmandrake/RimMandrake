A guard that tells a live reader from a test's stub by comparing os.getloadavg with a copy taken at import time is wrong when the test stubs os.getloadavg before it imports the guarded module: the copy is then the stub, and the stub reads as live. Compare with the C function itself (posix.getloadavg), which a stub of the os attribute does not replace (machine_line.loadavg, 2026-11-30).
item: RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR
home: skills/rimworld-modding/references/project-engine-facts.md
