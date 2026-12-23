# Handoff: detached lander RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE, refreshed 2026-12-23 10:38 PST

The run is still working; this file is for a successor if the run dies.

- NEXT: `RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE`: live checks run on Contagion 1.0.1 (ArchSmall) and SleepingIce 0.2.4 (ArchBig); Miasma 1.0.1 waits for a Guardian game. Next action: finish the Contagion walk copy (signs apart, `CompZhoolHaze` haze is not visible, CO1-1 live proof), then read `~/hansolo-scratch/lander/si1.log` and `si2.log`.
- Brief: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/rm-detached-bench-rimmandrake-hansolo-lander-miasma-contag-1798044768.brief.md`.
- The user's orders of 2026-12-22 are quoted in the brief ("I wanted you to fix them here on Nomad, not trigger fixes on Archmagi"; "Or at least as much here as possible, then a fix lander on Archmagi for efficiency"; "Make sure to leave notes in the mod logs on what you did so future agents aren't confused.").
- Builder runs: `~/hansolo/runs/SleepingIce-20261222T175932Z` and `~/hansolo/runs/Contagion-20261222T180407Z` on Archmagi, `~/hansolo/runs/Miasma-20261222T180349Z` on Guardian.
- Check lists: `/mnt/d/ClaudeWork/scratch/nomad-fix-{Miasma,Contagion,SleepingIce-r003}/LANDER.md`. Checkers: Contagion `tools/check101.py`, SleepingIce `tools/check024.py`, Miasma `tools/check101.py`.
- Files as they were before the lander: `~/hansolo-scratch/lander/base_*.tar` on each machine.
- Contagion live results so far: CO1-2, 3, 4, 5, 8, 9, 10, 11, 12, 13 PASS; CO1-14 (haze not visible) open; CO1-1 needs its live proof; CO1-6 is the sign move; CO1-7 belongs to FlowWorks (`outbox/flowworks_request.md`).
- Contagion's walk copy is made from `Contagion_lander_w1` in the running ArchSmall game and is saved under a NEW name (`Contagion_walk_2`), then copied to ArchBig's Saves.
- Holds: ArchSmall for `SOLO: Contagion helper`, ArchBig for `SOLO: SleepingIce helper`; both are released with the run's `tools/release.sh` or `tools/deploy.sh restore` and the lock's release. Guardian user unit `miasma-lander-holder` waits for Steve1, Steve3 or Steve4, writes `~/hansolo-scratch/lander/WON`, and releases when `RELEASE_NOW` exists beside it.
- Temporary saves to delete: `Contagion_lander_tmp`, `Contagion_lander_w1`, `HS_SleepingIce_lander_tmp`.
- Walk saves of the user are never loaded over or deleted: see the brief.
- The harness `~/hansolo/harness/walk.py` has a new plan key `"weather": "own"` with a test in `selftest_walk.py`.
