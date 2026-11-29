# BOUNDARY: a stage ceiling release stays a reading of the spend while its live runs spend, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py`, `live_growth`, `ceiling_gate` (its `units`), `reserve_refused`
(its `stage_live`), `reading` (the `stage_live` key) and the `release` command. Item:
`RIMMANDRAKE_KEEP_CEILING_RELEASE_VALID_WHILE_LIVE_RUN_SPENDS`. Written 2026-11-29. Each promise has a test of its name
in `src/RimMandrake/rimflow/selftest_release_live_run.py`, on the real `decide_ingame` share path (the measured
FlowWorks visit 14 reading of `selftest_visit_share.py`) and the real `release` command.

The event: release `rel-953a3da217d0` read FlowWorks' Stage 6 spend at 253.8M weighted tokens (11:59 PM PST
2026-11-28) so that a share could take checks on ArchSmall. The visit's driver was live and kept spending. At 1:44 AM
PST the spend was 261.3M, past `READ_SLACK` (125k weighted tokens), so the gate read the release stale and no share ran
while ArchSmall sat free.

Offline simulation: yes. The gate is a pure function of the release records, the stage's counted spend by run and the
live runs; the test drives the real code on fixtures with a fake clock.

## ACCEPTS (the only inputs the gate is built for)

- **the-reading.** The tick's `reading.json` row of the mod: its `stage`, `stage_tokens` and `stage_live` (the counted
  spend of each run live on the mod at that tick, from `live_units` and the stage box).
- **a-release-record.** One `releases.jsonl` line. A record the `release` command made since this page may hold `live`
  ({unit: weighted tokens}) and `seen_tokens`. A record with no `live` is read as before this page.
- **the-stage-units.** The stage's counted spend by run, as `stage_spent(..., units=True)` reads it (void runs and runs
  from before the arrival off, as the stage-ceiling page says).

## DOES NOT SURVIVE (not promised)

- **a-run-started-between-the-reading-and-the-release.** It is not in the reading's `stage_live`, so its spend is not
  forgiven and the release reads stale. A new release from the next reading frees it.
- **a-reading-from-another-tick.** The release command compares the read with the last reading only. A read that
  matches an old reading is consistent with that reading's per-run numbers, so the gate stays exact; nothing checks
  the reading's age.
- **an-offline-build-release-while-the-builder-spends.** The offline build's gate passes no `units` and its row carries
  no `stage_live`, so a release there names no live run and reads as a record with no `live`: past `READ_SLACK` of
  later spend it is stale (`next_version.md`).

## PROMISES (each one is owed a test of the same name)

- **a-live-runs-spend-keeps-the-release.** A release whose record names the runs live at its read stays usable while
  those runs spend on: the gate compares the read with the spend now less those runs' growth since the read
  (`live_growth`), and sizes the release against that same spend at the read.
- **a-wrong-read-is-still-refused.** A release whose read differs by more than `READ_SLACK` from the spend at its read
  (now, less the live runs' growth) is refused stale, with the words "a release read ..., the spend is now ...".
- **a-run-started-after-the-release-is-not-forgiven.** Spend by a run that the record does not name counts against the
  read as before.
- **a-release-with-no-live-record-keeps-the-slack.** A record with no `live` reads exactly as before this page: within
  `READ_SLACK` of the spend now it releases, past it it is stale.
- **the-reading-names-the-live-runs.** A row that `reserve_refused` gates (the blind challenge and in-game acceptance)
  carries `stage_live`, and the reading keeps it, with the live runs only (an ended run is not named).
- **the-release-records-the-live-runs-it-read.** The `release` command records `live` and `seen_tokens` from the
  reading only when its `--read-tokens` is within `READ_SLACK` of the reading's `stage_tokens` at that stage: the
  releaser proves that the number read was the current one. A read that does not match records no `live`, and the gate
  refuses it stale.

Later lists beside this page: `polish.md` (none yet) and `next_version.md`.
