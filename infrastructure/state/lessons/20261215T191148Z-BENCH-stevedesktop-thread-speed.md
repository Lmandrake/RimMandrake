SteveDesktop's free CPUs do not make serial check work faster: one Python thread there runs about 2.4 times slower than on Archmagi (a sha1 and sum loop took 2.7 s against 1.1 s on 2026-12-15, with Archmagi at load 27 on 14 CPUs), and the tip check's checks took 1.7 times Archmagi's wall time on the same 3 workers and slice. A load-per-CPU reading compares how busy two machines are, never how fast they are: before you move serial work to the idler machine, time the same work on both.
item: RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE
home: infrastructure/stevedesktop/RUNBOOK.md
