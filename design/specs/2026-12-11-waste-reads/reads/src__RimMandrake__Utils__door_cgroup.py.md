# Whole waste read: door_cgroup.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 110.
Read all 357 lines (13,907 bytes) at origin/main `fed48b2cf7e691e4349289a63527dbb607a0b470` on
2026-12-16, on the Work Desktop (macOS). Source SHA256:
`b542f336672502659310d1163f388780ba15b3326c31a3293a112cad3e1d3ad0`.

## Before the read

No reads/ report covered this file. The newest clean record of the source is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3915` (2026-12-09), which comes before the rule date, so this
read was owed. The source's only commit is `eebe3cff17`; the file is unchanged since that 2026-12-09 review (same sha256).

## Recurring callers

- Landing: `publish.py::_run_tree_checks` (lines 3461-3601) calls `in_verifier_slice`, `bounded_info` once per publish
  process, and `run` once per door check.
- Timer: `rm-tip-check.service` -> `tip_check.py` -> `test_budget.workers_now` -> `bounded_info` (cached per process).
- `treecheck_slots.check_slot` -> `bounded_info` (cached) for each check slot.
- The queue's timer chain through `control.py` is only a string: `control.py:3915` names the file in a census
  dictionary and imports nothing from it. `detached_helper.py` does not import the module either.

## Findings

- **No significant wasteful work, measured where it can run here.** For each check, `run` starts one wrapper interpreter
  (`python3 -I door_cgroup.py --_child`) inside the scope. The wrapper is the only process that can read the scope's
  `memory.events` before the scope goes away, so it is required. Wrapper start-up, as the median of 30 runs on this Mac:
  60.2 ms, against 52.4 ms for a bare `python3 -I` that imports the same stdlib modules. The module adds about 8 ms
  per check (the `progress_guard` import is about 3.8 ms by `-X importtime`). `bounded_info` caches `probe` under a
  key of slice, disable and memory env settings, so a publish starts one probe scope, not one for each check.
  Probe and scope cost on Linux: COULD NOT LOOK (no systemd-run and no cgroup v2 on macOS).
- **Growth with no bound: none.** The module appends to no file. `_install_slice` writes the slice unit only when
  it is missing or has changed. `_CACHE` holds one entry for each distinct env key in a process. `_SEQ` is a counter.
- **Dead fields, polish.** The wrapper report has 8 keys. `run` reads `oom_kill`, `oom_group_kill`, `peak` and `cap`;
  `ok` and `placement` are read by `probe`. `max_events` and `rc` have no reader: `publish.py:3601` throws away the
  returned report (`_rep`), and a grep of `src/` for `max_events` finds only this file, the separate run_selftests
  harness and the unrelated `conds.py`. The cost is about 30 bytes of stderr per check, which is not significant, so
  the finding is listed and not fixed.
- **Duplicate code, listed (not a duplicate decider).** `run_selftests.py` (lines 202-430) has its own copy of the
  same mechanism: `_cgroup_of`, `_read_int`, `_kv`, the marker split and a `_child` wrapper. The two copies decide
  placement for different slices (`rm-door-checks.slice` against the harness slice) with different markers, so no
  input makes them disagree on one fact. Merging them is a fix that crosses files, so it is listed for a later
  bundle and not done in this read.
- **Stale requirement: none.** The load-average fallback in `treecheck_slots` and `test_budget` is still live for
  hosts with no cgroup (this Mac reads `(None, 'no Linux cgroup v2 here')`).

## Tests before and after

`python3 src/RimMandrake/Utils/selftest_door_cgroup.py`, run before any change on unchanged origin/main: rc 1, 1 red.
`unbounded-fallback-...: no systemd-run -> (None, 'no Linux cgroup v2 here')` failed. The problem is in the test:
on a host with no Linux cgroup v2, `probe` returns at the platform gate before the `shutil.which` branch that the case
patches. This red already existed and does not depend on the host's state; it shows on any non-Linux host. Repair, in
`selftest_door_cgroup.py` only: the case now also patches `sys.platform` and `Path.exists`, so it reaches the
systemd-run branch on any host. After the repair: rc 0, 11 ok, `GREEN: 0 red`. `door_cgroup.py` is unchanged.

## NOT READ

Linux behaviour: probe latency, the cost of a scope for each check, OOM containment and the reaping by
`_reap_other_procs`. The selftest skips 5 live cases here because this Mac has no cgroup v2. The slice unit file and
`publish.py`'s handling of `oom_why` were read only at their call sites.
