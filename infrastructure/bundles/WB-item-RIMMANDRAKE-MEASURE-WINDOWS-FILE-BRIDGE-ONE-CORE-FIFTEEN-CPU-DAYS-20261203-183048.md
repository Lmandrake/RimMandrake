# WB-item-RIMMANDRAKE-MEASURE-WINDOWS-FILE-BRIDGE-ONE-CORE-FIFTEEN-CPU-DAYS-20261203-183048

One member, a measurement. Page: `design/specs/2026-12-02-windows-file-bridge-cpu/measurement.md`. Scratch (raw
bpftrace output and run logs): `D:\ClaudeWork\scratch\p9meas_20261203`.

| member | outcome | commits | live reading |
|---|---|---|---|
| RIMMANDRAKE_MEASURE_WINDOWS_FILE_BRIDGE_ONE_CORE_FIFTEEN_CPU_DAYS | measured: dllhost.exe is Plan9FileSystem; 0.79 cores over 10 min on Archmagi; three largest callers: mirror refresh 28.9 % (about 20 % per hour), Lodestar sweep 24.5 %, RimMandrake pipeline state on D:\ClaudeWork\rimmandrake 26.2 % | 70abf69ba3, ae75978a5b | Archmagi sampler 600 s + 60 s; SteveDesktop bpftrace 300 s calibration |

Also filed: Lodestar ticket LODESTAR_INDEX_BACKUPS_ONCE_PER_SWEEP_NOT_PER_TREE (committed on Archmagi's Lodestar clone,
push pending there).
