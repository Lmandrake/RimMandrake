On a machine without the unit, systemctl --user is-active <unit> prints 'inactive' (exit 4), the same word as a stopped unit. Read LoadState (systemctl show -p LoadState) before calling a timer stopped. testq.py steward run on SteveDesktop filed a false TICK_STOPPED alarm this way (fixed b8a1a9d04736).

A Type=oneshot systemd unit reads ActiveState=activating for its whole run, and 'systemctl is-active' exits non-zero then. A wait loop on 'is-active' ends at once and reads the previous Result. Wait while 'systemctl show -p ActiveState --value' says activating.

To wait for a running oneshot systemd unit (rm-list-dispatch.service) to end, loop on 'systemctl --user show -p ActiveState --value <unit>' until it reads inactive or failed. 'systemctl is-active -q' exits non-zero while a oneshot reads 'activating', so a 'while is-active' loop ends at once and the Result= it prints is the PREVIOUS run's (seen 2026-12-13: Result=success read while the 12:45 tick was still running).
item: RIMMANDRAKE_FIX_STANDARD_SCAN_FINDINGS_OF_LIST_DISPATCH
item: STEVE_LANE_MONITOR_PAUSE_FINDINGS
home: infrastructure/state/facts/instrument_traps.md
