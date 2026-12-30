# What dropping the disk cache of Linux gives Windows on Archmagi (2026-12-30, 1:21 to 1:30 PM PST)

`samples.tsv`, one line each 5 s: Unix time; free memory of Windows (MB); memory that WSL holds in Windows (MB); then of Linux:
free, disk cache, program memory (MB each); read from the disk and written to it since the start of WSL (MB each).
Act A at 1798665820: `echo 1 > /proc/sys/vm/drop_caches`. Act B at 1798666051: the same, then `echo 1 >
/proc/sys/vm/compact_memory`. The jump of free memory to 14.6 GB at 1798666119 is a game that ended, not act B.
The table and what follows from it stand in `src/RimMandrake/Utils/host_memory.py`.
