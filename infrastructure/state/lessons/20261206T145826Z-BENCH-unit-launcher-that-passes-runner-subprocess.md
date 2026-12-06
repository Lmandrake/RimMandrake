A unit launcher that passes runner=subprocess.run to control.launch_unit skips control's test-process guard (it refuses a real start only when runner is None), so a selftest that reaches the launcher starts a REAL systemd unit: on 2026-12-06 selftest_maturation_dispatch started rm-look-cal-1796568919 (stopped before it ran calibrate). Default a launcher's runner to None and let control pick subprocess.run.
item: RIMMANDRAKE_FIX_BLIND_LOOK_REFUSED_EVERY_BAR_ON_PACKET_FAULTS
home: src/RimMandrake/rimflow/control.py launch_unit docstring
