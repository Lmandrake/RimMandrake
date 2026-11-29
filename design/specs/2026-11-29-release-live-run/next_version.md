# Next version beside design/specs/2026-11-29-release-live-run/boundary.md

- It should also keep an offline-build release a reading of the spend while the live builder spends: the two offline-build
  calls of `ceiling_gate` in `src/RimMandrake/rimflow/maturation_dispatch.py` pass no `units`, and their rows carry no
  `stage_live` (fresh read of 2026-11-29).
