# SteveDesktop WSL memory restart: deferred while runs are active

Ticket: `RIMMANDRAKE_STEVEDESKTOP_WSL_MEMORY_BOUND_C_USERS_SJLEWIS`.
Measured 2026-12-15 21:48:52 to 21:49:00 PST, on SteveDesktop WSL.
Code read at origin/main `4edafa3d1cc7549e44ababa20f92c2cab7d698b5`; the sampler and its PowerShell reader match that revision.

## Restart precondition: FAIL

`hostname` printed `SteveDesktop`. `uptime -s` printed `2026-12-12 23:40:53`.
`cat /mnt/c/Users/sjlewis/.wslconfig` showed `memory=28GB`, `swap=16GB`, and
`autoMemoryReclaim=gradual`, with its comment dated 2026-12-14.
`free -h` printed 62 GiB total memory, 11 GiB used, 49 GiB buff/cache and 51 GiB available.
The WSL memory bound has not taken effect.

`python3 src/RimMandrake/rimflow/detached_helper.py status` showed five inactive refused runs.
That command alone did not establish idleness: `ps -eo pid,ppid,lstart,args` showed 13 active
Codex executable processes, including this job (PID 915772) and other jobs (PIDs 443693,
506311, 540246, 611021, 868657, 881801, 888755, 892521, 900022, 902906, 905597, 929923).
The using-stevedesktop skill states that `wsl --shutdown` ends every run on the machine.
No shutdown was issued; the ticket remains open.

## Baseline before restart

Command: `python3 design/RimMandrake/stevedesktop_fourth_game_2026-12-14/sample.py 1 0`.
Exit 0. Windows free memory was 45.5 GB of 127.9 GB. vmmem held 63.94 GB private,
61.91 GB working set. NVIDIA reported 930 MiB used and 10,098 MiB free of 11,264 MiB.
No RimWorld process appeared in the PowerShell process reading. The sampler's game rows
were stale (Steve1 7,491 seconds; Steve2 21,358 seconds; Steve3 19,803 seconds).
Telemetry also reported Steve1 down because PID 9964 was gone. The old game rows do not
establish running games.

This reading precedes restart and was taken without three running games. The baseline cannot establish
post-restart room for Steve4. The prior study's 47.8 GB free-memory criterion and largest measured
game size of 23.9 GB remain the comparison rule; Steve4 is not enabled by this record.

## Remaining work on the same ticket

From a host outside SteveDesktop WSL, establish that every SteveDesktop run has ended,
checking active provider processes as well as detached-helper status. Then restart SteveDesktop
WSL through the Windows door and verify the effective memory total. Take the requested sampler
reading again under the three-game workload used by the prior study. Decide Steve4 by the
same Windows-memory and graphics-memory rule. Any required live-game work remains open under
the job's stop instruction. No code or machine configuration changed in this run.

## Raw baseline row

```json
{"t": "2026-12-15 21:49:00", "ps": ["WIN_FREE_GB=45.5 TOTAL_GB=127.9", "PROC vmmem pid=41192 priv_GB=63.94 ws_GB=61.91 gpu_ded_MB=0 start= path=", "GPU_DED_ALL_MB=1342"], "nvidia": "930 MiB, 10098 MiB, 11264 MiB, 5 %", "wsl_load": ["22.47", "13.11", "10.00"], "games": {"Steve1": {"file": "tps_20261216T030934Z_d62bb70261014c8d8f83ea7f61e09d24_9964_000.jsonl", "age_s": 7491, "sample": {"utc": "2026-12-16T03:44:09.197Z", "state": "paused", "fps": 58.7, "tps": 0, "gapMaxMs": 31.3, "simMs": 0.2, "heapMB": 1050.6, "speed": "Paused", "frames": 294, "dReal": 5.007}}, "Steve2": {"file": "tps_20261215T233114Z_f83524daaa054eb3afc936181bcb4059_43608_000.jsonl", "age_s": 21358, "sample": {"utc": "2026-12-15T23:53:06.404Z", "state": "paused", "fps": 59.1, "tps": 0, "gapMaxMs": 31.8, "simMs": 0.2, "heapMB": 978.9, "speed": "Paused", "frames": 296, "dReal": 5.011}, "curMap": 0}, "Steve3": {"file": "tps_20261216T001145Z_a7d8ce3f9f8e4b609665beebd1de8e47_43356_000.jsonl", "age_s": 19803, "menu": "Entry", "menu_utc": "2026-12-16T00:11:48.972Z"}}}
```
