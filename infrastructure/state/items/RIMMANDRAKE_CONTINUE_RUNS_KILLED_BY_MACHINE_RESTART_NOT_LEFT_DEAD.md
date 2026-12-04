# RIMMANDRAKE_CONTINUE_RUNS_KILLED_BY_MACHINE_RESTART_NOT_LEFT_DEAD

Found by the Conductor at its wake of 4:36 AM PST 2026-12-04, on `RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR`.

## spec
Archmagi's WSL powered off at 4:29 AM PST 2026-12-04 (`journalctl -b -1`: `systemd-poweroff.service`). The power-off
killed the detached run `rm-detached-bench-rimmandrake-build-ignition-first-version-1796385363`, the builder of
Ignition, the only mod that advances. The cause of the power-off is unknown.

What the machinery did after the boot:
- The run's record read `DEAD (unit inactive, finish never ran)`. No program had run `finish` for the run 9 minutes
  after the boot. The Conductor ran `detached_helper.py finish --unit <it>` by hand at 4:38 AM PST.
- After the finish, `left_open_continue.py plan --unit <it> --again` answered: `none ... killed runs are never
  continued (killed: unknown (- -))` (`left_open_continue.py`, the `res.startswith("killed")` branch).
- The Conductor relaunched the builder by hand at 4:41 AM PST. With no window awake, the mod would have stood still.

A machine restart is a system failure (`CLAUDE.md` §Stops that the work did not cause). A run that a machine restart
killed, on an item that is still open, must be finished and continued by a program, with no window and no hand.

The fix:
- Tell a restart kill apart from the other kills. A restart kill is a run whose record has no result of its own
  (`killed: unknown`), whose unit ended at or before the machine's boot time, and that no stop order, spend stop or void
  names. `detached_helper.py` already reads the boot time (`RL._boot_time`).
- `left_open_continue` plans a fresh continuation for a restart kill. The brief of the continuation says that a
  machine restart killed the run, lists the commits that the run landed, and quotes the run's last message when the
  record holds one.
- A kill by `./pipe stop --kill`, by the spend watchdog or by a void still plans none.
- After a boot, a program runs `finish` for each dead run (`maturation_dispatch.reap_dead` and
  `list_dispatch.reap_dead_lane_runs` exist). Measure the delay from the boot to the finish of a hand-launched run of
  seat CONDUCTOR. If no program reaches such a run, make one reach it.

Offline simulation: yes. The planner reads a run record and a clock. The tests give it a fake record, a fake boot time
and a fake unit state, and run the real planning code.

## verify
`python3 src/RimMandrake/Utils/run_selftests.py --only selftest_left_open_continue` (or the test file that holds the
new cases), red before the fix and green after it.

## criteria
- A record with result `killed: unknown`, an open item, and an end time at or before the boot time plans a fresh
  continuation. Today this check is red: the plan is none.
- The brief of that continuation names the machine restart and the commits that the killed run landed.
- A record killed by `./pipe stop --kill`, by the spend watchdog or by a void plans none.
- A restart kill whose item is closed plans none.
- A dead run of seat CONDUCTOR is finished by a program after a boot, with no window. The delay is measured and written
  on this item.

## refs
file: src/RimMandrake/rimflow/left_open_continue.py
file: src/RimMandrake/rimflow/detached_helper.py
file: src/RimMandrake/rimflow/maturation_dispatch.py
