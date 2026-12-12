# Installed native incubation arithmetic

Code: `src/RimMandrake/LeaningScrub/selftest_native_hatcher_progress.py`.
Tests: `src/RimMandrake/LeaningScrub/selftest_native_hatcher_progress.py`.
Command: `python3 src/RimMandrake/LeaningScrub/selftest_native_hatcher_progress.py`.

## PROMISES

- **actual_native_progress**: The full actual installed native 1.6 and 1.7
  CompHatcher.CompTick bodies run unchanged over the loaded three-day duration
  and four starting progress regions. Every non-damaged native addition is
  monotonic and reaches its hatch edge within the conservative IEEE Single
  accumulation bound. A damaged egg without a conversion def does not grow.

Offline simulation: yes, exact native source compiled with isolated nonexecuted
Unity edges and a counting hatch edge. This decides arithmetic and boundary
calling only. It does not decide native spawned offspring, damaged conversion
or claim three days elapsed in a live game. Those need actual live readings.
