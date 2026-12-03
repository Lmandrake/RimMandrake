On a machine without the unit, systemctl --user is-active <unit> prints 'inactive' (exit 4), the same word as a stopped unit. Read LoadState (systemctl show -p LoadState) before calling a timer stopped. testq.py steward run on SteveDesktop filed a false TICK_STOPPED alarm this way (fixed b8a1a9d04736).

A Type=oneshot systemd unit reads ActiveState=activating for its whole run, and 'systemctl is-active' exits non-zero then. A wait loop on 'is-active' ends at once and reads the previous Result. Wait while 'systemctl show -p ActiveState --value' says activating.
item: STEVE_LANE_MONITOR_PAUSE_FINDINGS
home: infrastructure/state/facts/instrument_traps.md
