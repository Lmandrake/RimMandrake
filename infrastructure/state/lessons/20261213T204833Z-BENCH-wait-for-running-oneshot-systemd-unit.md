To wait for a running oneshot systemd unit (rm-list-dispatch.service) to end, loop on 'systemctl --user show -p ActiveState --value <unit>' until it reads inactive or failed. 'systemctl is-active -q' exits non-zero while a oneshot reads 'activating', so a 'while is-active' loop ends at once and the Result= it prints is the PREVIOUS run's (seen 2026-12-13: Result=success read while the 12:45 tick was still running).
distinct: that lesson is a missing unit read as stopped; this one is a running oneshot read as ended
item: RIMMANDRAKE_FIX_STANDARD_SCAN_FINDINGS_OF_LIST_DISPATCH
home: infrastructure/state/facts/instrument_traps.md
