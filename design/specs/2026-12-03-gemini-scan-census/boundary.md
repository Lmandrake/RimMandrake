# The census of pipeline files that the outside reviewer has not read — Boundary

Code: `src/RimMandrake/rimflow/gemini_scan_census.py`.
Tests: `src/RimMandrake/rimflow/selftest_gemini_scan_census.py`.
Item: `RIMMANDRAKE_ENACT_GEMINI_READS_UNREAD_PIPELINE_CODE_FIXES_FIRST` (the owner's ruling of about 5:00 PM PST
2026-12-02: the Gemini worker on the Work Desktop reads all pipeline code that it has not yet read; code that it
already read is not sent again; a fix or a build of a pipeline item comes before blind code review).
Rule: `design/RimMandrake/standing_rulings.md` §A boundary page before pipeline code, the item "Gemini reads every
pipeline file that it has not read".
Offline simulation: yes. The tests build a throwaway git tree with its own rows, records and flags, and run the real
program on it.

Why this exists: the Work Desktop sends its own census by the door. Its base moved between two reports (1,136 files
matched at 5:54 PM PST, 1,877 at 10:59 PM PST, 2026-12-02). Archmagi had no program that could read the same count.
This program reads it from git, with the same rules on both machines.

## ACCEPTS

- The tree at `--root` (default: this repo), or the tree that `CODE_REVIEW_STATUS_ROOT` names.
- The pipeline file globs of that tree: `src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/` through
  `shared_lists.need_pipeline_tests`. A glob matches a path as `publish.py` matches it (`fnmatch.fnmatch`).
- The tracked files of that tree (`git ls-files`), plus tracked mod C# files listed under `unread` in any tracked Tweak receipt (`design/concepts/*/version/tweaks/*.json`). An untracked file is not counted here.
- The review records of `infrastructure/state/code_review/*.jsonl` and the flags of
  `infrastructure/state/code_review/flags/*.jsonl`, through `code_review_status.read_records` and
  `code_review_status.flags`.
- `--ext .py,.sh` narrows the census to those file kinds. `--list` prints each file left, one on each line.

## DOES NOT SURVIVE

- Which model made a read. A record names the seat `OUTSIDE_REVIEWER` and no model. The Work Desktop also reads with
  its third-party pool (the Conductor's orders 22 and 23 of 2026-12-02 and 2026-12-03). The census counts those reads
  as read.
- A read that the reviewer did not record with `code_review_status.py`. A read with no record is unread here.

## PROMISES (each one is owed a test of the same name)

- **a-read-counts-only-at-current-bytes.** A matched file counts as read when a review record of the seat
  `OUTSIDE_REVIEWER` (the record's `reviewer.seat`, or its `seat` when it has no reviewer) holds the SHA-256 of the
  file's current bytes. A record at older bytes, or a record of another seat, leaves the file unread.
- **a-flagged-file-is-not-owed.** A file that is flagged now (any seat's flag shard) counts as flagged, never as
  left: nobody reviews a FLAGGED file again. An unflag returns it to the count.
- **only-tracked-matched-files-count.** The census counts each tracked file that a pipeline glob matches, and no other
  file.
- **zero-left-is-exit-zero.** Exit 0 means that no matched file is left; exit 1 means that one or more is left. The
  last line is `RESULT: <n> left of <m> matched` in both cases.
- **could-not-look-is-exit-two.** When git, the globs, the records, the flags or the bytes of a matched file cannot be
  read, the program prints `COULD NOT LOOK:` with the cause and exits 2. It never prints a count of zero for that.
- **the-list-puts-code-first.** `--list` prints the files left in the order of the Conductor's order 22: code and units
  (`.py`, `.cs`, `.sh`, `.ps1`, `.service`, `.timer`, no extension), then the pages (`.md`), then the data (`.json`,
  `.jsonl`), then any other kind; by path within each group.
- **tweak-unread-csharp-files-join-the-census.** Each tracked mod C# file listed under `unread` in a tracked Tweak
  receipt joins the matched set. That file counts as left until a review record holds the SHA-256 of its current bytes
  (or the file is flagged). Once read at its current bytes, the file counts as read and leaves the `--list` output.

## LIMITS

- None. The program reads local files and one `git ls-files` call. The selftests' own hang guard is the call deadline
  of `run_selftests.py`.
