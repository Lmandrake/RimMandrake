# WB-cause-RIVER-STEAM-ANIMATION-1-20261206-063716 (cause:RIVER_STEAM_ANIMATION_1)

Worker: detached BENCH run, clone HARNESS_REPAIR_CAUSE_4E52E202_3.det.

## Group 1: HARNESS_REPAIR_CAUSE_4E52E202_3 (done)

- Class HARNESS: modcheck runs as python.exe on SteveDesktop and died at `import fcntl` in control_snapshot.py
  (raid_pause.switch -> control_settings.overlay_step -> control_snapshot).
- Fix f864badf52 (published in 6c23784167): fcntl only in the Archmagi push lock; worker.control_copy_env hands
  python.exe the WSL copy through WSLENV /p; an unreadable store keeps raid_pause.json's chains. Polish fb469bdcdf,
  6254b8218a, 6c23784167; test deadline 037283ce9d.
- Re-run J20261206T070326Z-1e9cc0 at 037283ce9d: DONE, PASS 1, UNMEASURED 4 (the map is TemperateForest, not a Pyrelands
  river map: a site need that RIVER_STEAM_ANIMATION_1 already records). `retest.py passed` exit 0; the negative control
  on J20261206T010504Z-617442 exit 1.
- Fresh read f864badf52: two findings, both withdrawn by the reader; nothing on worker.py.
