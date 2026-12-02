# WB-pipeline-operations-20261202-202413 (pipeline:operations)

State: DONE, 1 of 1 member ended.

- `OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF`: REAL. Archmagi cleaner start 2026-12-02T20:04Z read
  `rm_scratch_gb 80.21 over 60` on 41 young Codex/Gemini-lane clones (none past the 24 h TTL), / at 55.4%, pool floor
  margin 217 GB. The Conductor accepted OPS DECISION OP-20261202T1020Z (OWNER.jsonl 16:33Z): rm_scratch_gb becomes a
  reading. Fix 602cfa09e1 (sanity json, guard test red on the parent with 5 FAIL). Polish f8c8a59941 (two apply runs
  that wait out one dry run reap once; CHECK_TREE comment; three polish lines taken). Fresh reader: test gaps only,
  repaired at 2ed17a43a7; scratch_reap.py is FLAGGED (no read). Live: Archmagi start 2026-12-02T22:00:57Z, problems [],
  rm_scratch_gb 77.08. Guard recorded (`--at 602cfa09e1^`), closed at 2ed17a43a7 `--ring-class tool-fault`.
- Not a member, same cause: `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` is held by a Conductor-seat detached run; left to it.

Next: nothing.
