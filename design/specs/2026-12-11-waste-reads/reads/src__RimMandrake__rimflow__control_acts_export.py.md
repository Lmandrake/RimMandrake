# Whole waste read: control_acts_export.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 123.
Read all 226 lines at origin/main `8d30d6a4c3c47e409cb880b407310eb75bb0f706` on 2026-12-16 (about 08:40–08:56 PST),
by a detached waste-read worker (w6) on the Work Desktop. Source SHA256:
`fa4324b96f194c0e1842025c98f91f25e004c51e2ad6bd1d671e9c9e5ae413e9`.

## Before the read

No reads/ report and no clean code_review record dated after 2026-12-11 covered this file. The newest clean
records are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2541` (2026-12-05, the pipeline_files entry).
The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:234` (2026-12-03, same SHA256 as read here) remains
debt; this read neither clears it nor declares the file CLEAN. The source's newest commit is `b12c523af6` (2026-12-03).

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-control-acts-export.timer` runs `rm-control-acts-export.service` every 15 minutes
(96 runs per day) from the dispatch clone on Archmagi. Other importers: `control_copy.py` (reads the published
snapshot only, does not import), `selftest_control_settings.py` and the acceptance check. Whether the timer is
enabled on Archmagi: COULD NOT LOOK (this run is on macOS, no systemd).

## Measurements

A store was rebuilt here from `infrastructure/state/control/acts.jsonl` (`control_settings.restore`, 1,207 acts,
rev 1,207) and one `run(dry=True)` was made against this clone's origin, with `subprocess.run` counted.
- `_read_store`: 0.045 s, one pass (no reread), acts text 1,242,707 bytes, copy 51,723 bytes.
- Whole dry run: 2.375 s, of which the `git fetch` is most; 6 subprocesses (fetch, rev-parse, cat-file+show twice);
  result `unchanged`.
- `_lost` on the full text against itself: 2.2 ms.
- `git show origin/main:acts.jsonl` 57.1 ms, `git cat-file -e` 22.5 ms (mean of 20 here).
- Act rate (from the file's `at_pacific`): 15–117 acts per day over 2026-12-07..16. Commits touching acts.jsonl on
  origin/main: 9–34 per day over 2026-12-12..16.

## Findings

- **Growth, listed, not fixed.** Each push writes the whole acts file as a new blob: 1,242,723 bytes raw, 160,346
  bytes zlib (one loose object). At 34 pushes on 2026-12-15 that is about 5.4 MB of loose objects per day in every
  clone until `git gc` packs them, where deltas against the previous version reduce it; packed growth was NOT
  MEASURED. The fix (append-only shards, or a rotation of the published file) changes what `control_copy.py`,
  `control_settings.restore` and the never-loses check read, so it is not a small local fix. History is kept.
- **Disk write to read back, listed, not fixed.** `_read_store` has `C.export_acts` write and fsync the whole
  1.24 MB export to a temp file, then reads it back, on every run, including the 96-per-day runs that find
  nothing to push: about 119 MB written per day (1,242,707 × 96), measured size times timer cadence. The fix needs
  `control.py` to return the text from the one function that owns the byte format (the `by_card` drop); doing it
  in this file would make a second decider of the published bytes. Listed for the owner of `control.py`.
- **Polish.** The unchanged check reads the published 1.2 MB file with `git show` (57 ms) where comparing
  `git hash-object --stdin` of the text with `git rev-parse <up>:<path>` would answer the same question; saving
  about 35 ms per run, not significant.
- **Polish.** `_published` calls `cat-file -e` then `show`: two subprocesses where one `show` with its exit code
  would do; 22.5 ms per call, twice per try.

No dead code, duplicate decider or retired requirement met the evidence bar: every constant and function has a
reachable caller, and each word list (`REJECT_WORDS`, `FETCH_RACE_WORDS`) carries its cause.

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_control_acts_export.py`: PASS.
`python3 src/RimMandrake/rimflow/acceptance/control_acts_export_breaks_accept.py`: PASS, 11 of 11 breaks rejected.

## NOT READ

The real push path against GitHub (only a dry run was made), the timer's live run time on Archmagi, packed
repository growth after `git gc`, and `control.py` / `control_snapshot.py` beyond `export_acts` and `build`.
