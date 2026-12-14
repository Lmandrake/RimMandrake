A per-unit CPU sampler that takes the outermost .service/.scope cgroup reads user@1000.service as one unit and hides every unit under it: descend past user@1000.service. A journal 'Consumed 7.753s CPU time' parse that reads digits without the decimal point reads 7.753 s as 753 s (a 117-CPU total on a 14-CPU machine): use a regex with (\d+(?:\.\d+)?). Sum 'Consumed' lines by unit name with the pid and counter digits cut out (run-p<pid>-i<n>.scope, rm-door-check-<pid>-<n>.scope).

A unit's own Consumed line misses the scopes it starts: rm-selftests-nightly read about 4.6 min of CPU over an hour (2026-12-14) while its tests in rm-harness-<pid>-<n>.scope and rm-door-checks.slice took about 7 of 14 CPUs; read the slices' cpu.stat for a sweep's load.
item: RIMMANDRAKE_FIND_WHAT_HOLDS_ARCHMAGI_AT_ITS_LOAD_LINE_FOR
home: infrastructure/state/facts/instrument_traps.md
