# Next version: a run's clone at its return and its reuse

Lines that this page should also accept or survive. None is a bar of Design Version 0.1.0.

- The sweep `rm-clone-return` should also return the clone of a run whose finish step never ran (record `running`, unit
  dead, `detached_helper.unit_reading` "dead"), and it should run on SteveDesktop, which launches its own detached runs
  and has no dispatch deploy. Seen 2026-11-28: SteveDesktop clone
  `/home/mandrake/rm/runs/clones/RIMMANDRAKE_STEADY_FIRST_PASS_CALIBRATION_SELFTEST_READS_REAL_PICTURES.det` stood 31 h
  after its run's unit stopped. Item `RIMMANDRAKE_SWEEP_DEAD_RUN_CLONES_FINISH_NEVER_RAN`.
