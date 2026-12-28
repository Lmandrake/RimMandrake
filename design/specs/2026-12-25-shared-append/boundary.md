# BOUNDARY: append to a file that several programs write, and lose no record

Code: `src/RimMandrake/Utils/shared_append.py`. Tests: `src/RimMandrake/Utils/selftest_shared_append.py`.
Line: `RIMMANDRAKE_ART_REGISTRY_TWO_RECORDS_WRITTEN_WITHIN_2`. The measurement: `measure_loss.py` beside this page.

The user saw warnings of torn lines in the art registry on 2026-12-25. Each torn line was the end of a longer record that a shorter
one had covered.

The cause: a Windows drive in WSL (`/mnt/d`, file system 9p) has no atomic `O_APPEND`. The kernel writes at the size that
it keeps for the file, and that size can lag. Three readings of 2026-12-25 on a scratch file on `/mnt/d`, 1200 records of 8 programs:

| how the record is written | nobody reads the file | two programs read it meanwhile |
|---|---|---|
| `O_APPEND`, no lock | 909 lost | 971 lost |
| `O_APPEND` under an exclusive lock | 0 lost | 2 to 15 lost |
| this module | 0 lost | 0 lost (also 0 of 10,200 with four readers) |

So a lock alone is not the repair: a program that only reads the file can set the kept size back, and the next record under the
lock covers the last one. A record of one program takes 8 ms, as before; with eight programs at once a record takes 3 to 5 ms.

Offline simulation: yes. A kept size that lags is a fake `fstat` in the tests. Four tests write on the real drive, because only it loses records.

## ACCEPTS

- `append(path, data, sync=False)`: text or bytes, whole records with their line ends. `sync` waits for the disk.
- `read(path)`: the bytes up to the real end, for a reader that decides something from the file.
- `rewrite(path, change)`: another content for the whole file, while others append.
- `torn_since(path, at)`, `drop_torn(path)`, and the commands `add` (from stdin), `torn` and `drop-torn`.
- `append_rolled(path, data, max_bytes)`: `append` to a log with a bound. Past the bound the file moves to `path.1`.
  `parts(path)` gives a reader the files, the live one first; `dropped_before(path)` gives the time up to which rows are gone.

## The rolled log

Danger: a log with no bound fills the work disk. A plain "rename past the size, then append" loses rows when two programs
write: both see the large file, and the second rename puts the new, small file over the full `.1`. So each record of a
rolled log is written under a lock file (`path.lock`, made with `O_EXCL`), which Windows Python and Linux both honour.
Readings of 2026-12-28 on `/mnt/d`: plain appends of 8 programs lost 859 of 4000 rows from Windows Python and 2952 of 4000
from Linux; four Windows and four Linux writers on one rolled log with one roll lost 0 of 3200 in each of 6 runs. A record
takes 0.2 ms from Windows Python and 12 ms from Linux. The three logs of the bridge client use it (`bridge_sessions.jsonl`,
`bridge_calls.jsonl`, `bridge_split.jsonl`).

## PROMISES

- **no_record_is_lost_among_many_programs.** Eight programs write and three read, on the Windows drive.
- **no_record_is_lost_among_threads_of_one_program.**
- **a_size_that_lags_covers_no_record.** Too small or too large: the end is read from the file itself.
- **a_write_on_the_drive_passes_the_kernels_copy.** `O_DIRECT`: no page that another reader holds takes part.
- **a_read_goes_to_the_real_end.**
- **a_rewrite_loses_no_record_of_a_writer.** A writer that waited sees the new file and appends to it. A crash leaves the old file.
- **a_replaced_file_gets_the_record.** A log that its owner rolls to `.1` while a writer waits loses nothing.
- **a_torn_tail_stays_alone_on_its_line.** After a crash in the middle of a record the next record starts its own line.
- **a_write_that_is_cut_short_goes_on**, and a write that stops raises `OSError`. It is never silent.
- **a_file_and_its_folder_are_made.**
- **a_rewrite_waits_out_a_file_that_is_briefly_gone.** On 9p an open right after a replace can say there is no file.
- **a_roll_loses_no_row_of_many_programs.**
- **a_rolled_log_stays_bounded_and_names_what_it_dropped.** Two files; the time of the newest dropped row stands in `path.trimmed`.
- **a_lock_that_a_dead_writer_left_does_not_stop_the_log.**
- **a_lock_that_stays_held_costs_no_row.** Past the wait the row is appended and nothing is rolled.
- **a_roll_that_the_system_refuses_costs_no_row.** Windows refuses to rename a file that another program holds open.
- **torn_lines_are_counted_once_and_taken_out.** The file as it was stays beside it. A run of zero bytes is counted too: the kept
  size was past the real end, and a record may be lost there. The whole record that follows it on the same line stays.
- **the_command_line_adds_what_comes_in.** For a program of another machine that writes over ssh.
- **every_writer_of_the_conductor_log_goes_this_way.** `conductor_log_guard.append` is the way in; the test finds a bare `open(log, "a")`.

## WHO USES IT

Each file here lies on `/mnt/d` and has more than one program that appends to it. All its writers use this module, because one bare
writer can still cover a record of the others.

- Art: `registry.jsonl`, `throughput.jsonl`, `collected.jsonl`. `artreg.py` parses each line of the registry once for each process, so a
  torn line gives one warning for each process, and `artreg.py restore` writes lost events again from the queue's own files
  (tests: `artpipe/selftest_artreg.py`).
- The Conductor: its log, `records.jsonl`, the hand-off journal, the cards, the inbox of the owner door, the spool of the user's words.
- The dispatcher and the runs: its journal, run ends, voids, refusals, hand acts, Operations escalations, the told ledger, wrap-up runs, prose
  runs, Truestore answers, the metronome's beats, `publish_door.jsonl`, the close evidence, the list journals.
- Accounts and doors: the usage series, the plan log, the pager log, the review receipts, the consult rounds.

The job watcher counts the torn lines of the art files, the journals and the beats, and tells the Conductor when one appears
(`design/specs/2026-12-25-job-watcher/boundary.md`).

## LEFT OUT

- The rimflow ledger and the art ledger lie in git clones on ext4, where `O_APPEND` is atomic; they hold their own lock.
- A series that one program writes at each tick (`ops_watch/series`, `streams/series.jsonl`): one writer. A reader can still set its kept size back:
  with one writer and two programs that read without a pause, 2 of 400 records were lost. The torn lines of these files since 2026-12-21: none.
- `route_journal.jsonl` is written whole to a new file each time, so its size never lags.

## DOES NOT SURVIVE

- A writer that does not use this module, for example an old clone that still runs. It can cover a record of a program that does.
- Windows Python: it has no `flock`, so there `append` is a plain append. `append_rolled` is safe there: it holds the lock file.
- A clone with an older bridge client writes the bridge logs without the lock file, and can cover a row of one that holds it.
- Lines that were lost before 2026-12-25 11:21 PM PST in files other than the art registry: three beats of the metronome are gone.
- A record of the same length that covers another leaves no torn line. `artreg.py restore` finds it for the art registry; no other file has such a check.
