# live-debugging-proof-harness: evidence

The active files hold the rules. This file holds evidence that still matters. Everything else is in git.

## LeaningScrub 0.1.0, Stage 6, visit 1 (Steve1, 2026-12-13 to 2026-12-14)

- 60 rehearsal attempts in 26 hours gave no counted row; 66 root faults, 2 of them in the mod. Full evidence:
  `skills/live-acceptance-design/references/history.md` and `old-designs:design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md`.
- The quiet-range rules added to §Quiet range rehearsal (now `references/quiet-range.md`) came from that visit's rehearsals 47 to 53: the hazard hold
  and churn (c424a09de6, f46752dce0), the hold lost at a stage's reload and at each map switch (d2e9e5ece0, 2e379520bf),
  the reload mark and pin expiry in long loads (e951752d0c), the load tick (cd12be5026), and the gate and fingerprint by
  scene with `--scene` staging one scene (a44ed666ff).
- The time pin against the real clock: WreckedMachines' range port, 2026-12-12. Pins during a long pending run: the
  Ignition quiet-range build, `observed/2026-12-10-quiet-range/ash-storm-pin-expiry.json`.
- The 99.7 s tick on map 3 and the 108 GB allocator read as about 70 KB a tick (perf.md): `jawa/map_comp_timing allMaps`
  (d8b58a0189, d51a7715c0), `jawa/alloc_probe` on the thread counter (5dcd294fbd), the EnvironmentalHazards fix
  3192edab8c.
- The control on another list (§Before you trust any run): DirectSun, ArchSmall, 2026-12-13.
