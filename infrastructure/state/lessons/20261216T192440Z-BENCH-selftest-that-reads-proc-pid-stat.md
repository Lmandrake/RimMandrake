A selftest that reads /proc/<pid>/stat to see a live process, and counts OSError as 'not alive', reads PASS blind on macOS (no /proc). Example: selftest_cut_fetch.grandchild_alive. Do not trust its 'no live process' checks off Linux; use os.kill(pid, 0) for a portable reading.
home: NONE
