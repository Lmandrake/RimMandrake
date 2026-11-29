# Detached run records: a read makes no folder, boundary page

Code: `src/RimMandrake/rimflow/detached_helper.py` (`runs_dir`, `_remade`, `record_path`, `read_record`, `write_record`,
`reserve_record`). Tests: `src/RimMandrake/rimflow/selftest_record_reads_make_no_folder.py` (offline). Item:
`RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING`. Measurement: `design/specs/2026-11-26-slow-actions/wsl_move.md`.

Why: `runs_dir` made its folder (`os.makedirs`) on every call, and `record_path` calls it, so every read of a run record
made one mkdir round trip to the Windows drive. One dry pipeline tick on 2026-11-28 made 3,983 of them. The one-hour
census of that day counted about 654,000 mkdir, rename and remove calls an hour on `dispatcher\` itself, from the tick,
the status page, the ticket lane, account-plan, run-alive and quiet-scan. One mkdir of a folder that exists cost 0.30 to
0.34 ms there at load 6 (Archmagi and SteveDesktop).

## ACCEPTS

- `runs_dir(root=None)`: `root` is a dispatcher state folder; None is `doorbell.state_dir()`.

## DOES NOT SURVIVE (not handled)

- **a-folder-removed-under-another-writer.** A program outside this module that writes into a `runs_dir` path after the
  folder was removed in the same process gets FileNotFoundError. The folder is not removed in normal operation; only
  tests remove a state folder.

## PROMISES (each one is owed a test of the same name)

- **a-record-read-makes-no-folder.** After the first call for a state folder in a process, `runs_dir`, `record_path` and
  `read_record` make no folder. Reads still return the record; each unit keeps its own path.
- **a-write-lands-after-its-folder-is-gone.** `write_record` and `reserve_record` make the folder again when a write
  finds it gone, and the record lands. `runs_dir` of a state folder that the process has not seen still makes it.
