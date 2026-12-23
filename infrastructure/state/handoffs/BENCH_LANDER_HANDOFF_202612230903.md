# Handoff: detached lander RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE, 2026-12-23 09:03 PST

The run is still working; this file is for a successor if the run dies.

- NEXT: `RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE`: Miasma 1.0.1, Contagion 1.0.1 and SleepingIce 0.2.4 are copied into the three builder runs and built with 0 errors; nothing is checked live yet. Next action: win a game through the queue and run each `LANDER.md` check.
- Brief: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/rm-detached-bench-rimmandrake-hansolo-lander-miasma-contag-1798044768.brief.md`.
- Builder runs: `~/hansolo/runs/SleepingIce-20261222T175932Z` and `~/hansolo/runs/Contagion-20261222T180407Z` on Archmagi, `~/hansolo/runs/Miasma-20261222T180349Z` on Guardian.
- Check lists: `/mnt/d/ClaudeWork/scratch/nomad-fix-{Miasma,Contagion,SleepingIce-r003}/LANDER.md`.
- Files as they were before the lander: `~/hansolo-scratch/lander/base_*.tar` on each machine.
- Changes the lander made on top of the Nomad changes: Contagion `RM_MapComponent_ContagionSky.cs` (gawpsack floor filled at once, letter text); Miasma `RM_SeaBreath.cs`, `RM_MothersPrice.cs`, `RM_DeltaSurge.cs`.
- Queue places: Archmagi `~/hansolo-scratch/lander/q_*.log` (ArchBig for SleepingIce, ArchSmall for Contagion); Guardian user unit `miasma-lander-holder` (Steve3, Steve1 or Steve4; writes `~/hansolo-scratch/lander/WON`; releases when `RELEASE_NOW` exists beside it). A successor stops these first or takes them over.
- No game is held at this time.
- SleepingIce tools still default to ArchBig; `inbox/20261223T120516Z_conductor_no_fallback_to_archbig.md` orders the repair before the next deploy.
- Walk saves of the user are never loaded over or deleted: see the brief.
