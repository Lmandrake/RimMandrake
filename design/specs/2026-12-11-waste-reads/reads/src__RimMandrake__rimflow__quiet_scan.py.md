# Whole waste read: quiet_scan.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 46.
Read all 806 lines (36,573 bytes) at origin/main `acbb1fa860293a41becd03a5d347117ba4794b14` on 2026-12-16 on the
Work Desktop (macOS), detached worker w3. Source SHA256 before the fix:
`bf4b4a2e0e8d17dfdb0cae0b20764f060d0f7d42cceaa2bbee5ad066fd37b734`.

## Before the read

No `reads/` report covered this file. Its only review record is the historical flag
`infrastructure/state/code_review/flags/BENCH.jsonl:19` (2026-11-24); no clean record dated after 2026-12-11 exists.
The flag stays; this waste read does not clear it or declare the component CLEAN. Newest source commit: `8a63d8d0a2`.

## Recurring callers

- `rm-quiet-scan.timer` (every 10 min) -> `rm-quiet-scan.service` -> `quiet_scan.py tick --apply`: `gather` ->
  `gather_files` on every tick that reaches it.
- `work_desktop_door.sh quiet-files` -> `door_files_doc` -> `gather_files`, polled by `gemini_worker.py`
  (`door_quiet_files_reading`).
- The queue's static chain: `rm-clone-return.timer` -> `detached_helper.py` -> `control.py` -> this file.
- `next` (each scan run's per-file call) also runs `gather`.

## Findings

- **Hashing files that can never be picked, wasteful, fixed.** `gather_files` read and SHA-256'd every tracked file that
  has a review record hash. That included files that changed in the last `quiet_days` days and flagged files. `candidates`
  drops both sets whatever their bytes are, so those hashes decide nothing. Measured on this clone's real tree and the
  real review store (restored control store): 7,118 files hashed per gather, 1,125 of them changed or flagged
  (45.35 MB of 119.7 MB read). Hashing only those 1,125 took about 0.11 s of about 0.97 s of hashing per gather.
  After the fix 5,993 files are hashed. The candidates are 3,765 both times, in the same order, compared against the
  old module loaded from origin/main. One gather takes 1.8 to 3.3 s here, and run-to-run noise is larger than the
  saving, so no elapsed-time gain is claimed. The gain is 1,125 fewer file reads per tick (about 162,000 a day at the
  timer's 10-minute rate when every tick reaches `gather_files`; ticks that stop at an earlier gate were not measured).
- **`ends.jsonl` parsed twice per gather, wasteful, fixed.** `gather_files` called `ends()` twice, once for the ended
  hashes and once for the (run, path) pairs. It now does one parse. The live book's size is NOT READ (it is on
  Archmagi, which this Mac cannot reach by name), so the saving is a count (2 -> 1 parse), not bytes.
- The test `t_gather_hashes_only_files_it_may_pick` failed on the old code (4 files hashed, want 1) and passes on the
  new code (1 file hashed, 1 `ends.jsonl` read, same candidates). Page promise
  **gather-hashes-only-files-it-may-pick** added to `design/specs/2026-11-24-quiet-scan/boundary.md`.

## Listed, not fixed

- **`next` repeats the whole gather per file, listed.** Each `next` runs `gather` (a fetch, the full hash pass and
  `git log`) to pick one file, `files_per_run` (4) times per run. The fix would cache across calls, which changes what a
  check reads. It is not small, so it was not made.
- **`ticks.jsonl` grows without a bound, listed.** One line per tick, about 144 lines a day; no reader in the repo
  reads it (grep: only the writer at `quiet_scan.py` `tick`). The daily byte growth is NOT READ (live store on Archmagi).
  This read does not delete history or invent an age limit.
- **`brief_text` is read only by its selftest, polish.** `launch_argv` passes the role path, and no runtime caller
  uses `brief_text`. The test uses it to check the brief. Kept.

No duplicate-decider or retired-requirement finding met the evidence bar. `landed_cfg` and `load_cfg` both apply the
same two overlays, but they read different sources (origin/main and the working file), so they are two readers, not two
deciders.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_quiet_scan.py` 14/14 PASS on unchanged origin/main (with a restored
control store in `RM_CONTROL_DB`; without one, `gather_files` raises Blind on holds, and that comes from the
environment, not the file). After: 15/15 PASS. `boundary_check.py` covers 15 of 15 promises.
`selftest_gemini_worker.py` 68/68 PASS after. `selftest_work_desktop_door.py` shows the same 3 FAILs on unchanged
origin/main and on the fix. The FAILs are pre-existing: `pipeline_pause` reads its pause state under `/mnt`, which
is read-only on macOS, so the door answers PIPELINE PAUSED here.

## NOT READ

The live Archmagi state (`ticks.jsonl`, `ends.jsonl`, `picks.jsonl` sizes and growth), enabled timers and the tick
gate mix on Archmagi, and the elapsed time on Archmagi's disk. This Mac has no systemd, no `/mnt` and no name for
Archmagi, so these are COULD NOT LOOK, not zero.
