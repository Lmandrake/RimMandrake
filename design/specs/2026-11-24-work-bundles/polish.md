# POLISH: work bundles (one line each, no ticket; beside `boundary.md`)

- risk: in `launch_remote`, a host bundle id equal to the held placeholder's id (the same second) lets `store_write` overwrite the live record.
- `holder_note` also counts blocked road-back items as "under a block with no end that sat idle"; the instructions it gives stay correct.
- Nothing writes `rec["sort_closed"]`, so an onboarding "done already" close reads `fixed` instead of `already_fixed`; both count as done.

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- `src/RimMandrake/rimflow/bundle_replay.py` the 1200 s match window between a launch and a bundle record does not say where the number comes from.
