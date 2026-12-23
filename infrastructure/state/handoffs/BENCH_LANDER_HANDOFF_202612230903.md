# Handoff: detached lander RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE, refreshed 2026-12-23 11:58 PST

The run is still working; this file is for a successor if the run dies.

- NEXT: `RIMMANDRAKE_HANSOLO_LANDER_MIASMA_CONTAGION_SLEEPINGICE`: SleepingIce 0.2.4 and Contagion 1.0.1 are landed, each with `outbox/DONE`. Miasma 1.0.1 runs on Steve4 with every live check of review_001 passed except MIA1-8 (the walk save). Next action: finish `Miasma_walk4` with `tools/walk4_stage.py stage`, `tools/walk_plan4.py`, `tools/walk4_stage.py signs shots save`, then run `tools/check101.py drift`.
- Then: Miasma's `FINDINGS.md`, `BAR_STATUS.md`, `PROGRESS.md`, `NOTES.md`, `outbox/walk_request.md`, `outbox/DONE`; one Miasma line in `/mnt/d/ClaudeWork/hansolo/steward_scripts/nomad_sweep_progress.md`; one line in `/mnt/d/ClaudeWork/rimmandrake/conductor/log.md`; `Transient/RESULT.md`; `cli.py direct close`.
- Brief: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/rm-detached-bench-rimmandrake-hansolo-lander-miasma-contag-1798044768.brief.md`.
- The user's orders of 2026-12-22 are quoted in the brief ("I wanted you to fix them here on Nomad, not trigger fixes on Archmagi"; "Or at least as much here as possible, then a fix lander on Archmagi for efficiency"; "Make sure to leave notes in the mod logs on what you did so future agents aren't confused.").
- Miasma's builder run: `~/hansolo/runs/Miasma-20261222T180349Z` on Guardian (`ssh mandrake@stevedesktop-wsl`). Check list: `/mnt/d/ClaudeWork/scratch/nomad-fix-Miasma/LANDER.md`. Logs: `~/hansolo-scratch/lander/` on Guardian. One-call helper on Guardian: `bash /tmp/mi.sh tools/<script>.py ARGS`.
- Hold: Steve4 for `SOLO: Miasma helper`, by the Guardian user unit `miasma-lander-holder`. Release: the run's `tools/release.sh`, then `touch ~/hansolo-scratch/lander/RELEASE_NOW`. ArchBig and ArchSmall are released.
- Temporary save to delete on Steve4: `Miasma_lander_tmp`.
- Walk saves of the user are never loaded over or deleted: see the brief.
