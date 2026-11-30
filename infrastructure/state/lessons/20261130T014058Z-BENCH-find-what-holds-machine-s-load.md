To find what holds a machine's load average, sample runnable threads by systemd unit for about 2 minutes (ps -eLo stat,cgroup every 0.5 s). One ps snapshot misleads: on Archmagi 2026-11-29 one snapshot showed 6 runnable processes at load 20, because the load came in bursts of short timer and selftest processes (CPU pressure: 10 s average 0.24, 60 s average 17.5).
item: OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL
home: NONE
