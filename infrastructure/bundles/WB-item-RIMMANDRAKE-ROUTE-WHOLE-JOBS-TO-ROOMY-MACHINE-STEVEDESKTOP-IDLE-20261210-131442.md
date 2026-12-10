# Work bundle WB-item-RIMMANDRAKE-ROUTE-WHOLE-JOBS-TO-ROOMY-MACHINE-STEVEDESKTOP-IDLE-20261210-131442

- `RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE`: REAL (tool fault). Its live promise rang because
  live_line.check read only the timer's last firing, while on-change starts of rm-maturation-page.service kept the
  timer from firing. Guarded (selftest_live_run_in_flight, red first), fixed at 4278fecb, closed with the guard green.
- Same item, second group: stop act ct_000907 (mod:MachineLooks) stopped this item's Gemini job. Cause: overlay_whole_jobs
  never put an id-placed whole job in id_units. Fixed at 0b491967 (selftest_report_cards, red first).
- State: done. Nothing left open.
