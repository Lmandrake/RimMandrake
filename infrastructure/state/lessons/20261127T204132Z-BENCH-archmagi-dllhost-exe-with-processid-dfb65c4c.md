On Archmagi, the dllhost.exe with /Processid:{DFB65C4C-B34F-435D-AFE9-A86218684AA8} is WSL's Plan9FileSystem (vp9fs.dll), the server for /mnt/c and /mnt/d. Its CPU and reads are the cost of WSL access to the Windows drives (0.93 core-hours and 19.6 GB in one hour).

Measured again 2026-12-13 1:52 AM PST: that dllhost took 1.08 CPU over 20 s (0.35 CPU at 1:27 AM) and 93 CPU-hours since 12-09, while Windows read 87% busy (12 CPUs) and WSL's cgroups summed 4.2 to 5.9 CPUs; vmmemWSL took 8.5. Who fills it: the Maturation tick stats 35,743 files a minute (1,526 About.xml on /mnt/c at 4.8 ms each, 9,488 run-record stats on /mnt/d), measured with cProfile of one tick (54 s wall); 2.0 tasks sat in a 9p request at once (wchan p9_client_rpc, 1,480 samples over 300 s).
item: RIMMANDRAKE_FIND_LOAD_USERS_RM_TIMERS_ONLY_TEN_PERCENT
home: NONE
