Pipeline code that starts a unit must call control.launch_unit (never a bare systemd-run) and be listed in work_starters.STARTERS or NOT_STARTERS; selftest_control.py (about 20 min under load) and selftest_work_starters_census.py catch it, but the 120 s door defers both, so a bare systemd-run landed in 1458c54b66ce and held the verified pointer from 7:49 PM PST on 2026-12-09. Run those two tests yourself before you publish such code.
item: RIMMANDRAKE_RESCUE_STUCK_VERIFIED_POINTER_BEFORE_PIPELINE_FLAILS
home: skills/rimworld-modding or the control store boundary page
