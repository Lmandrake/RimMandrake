# Polish — `design/specs/2026-11-24-record-readers/boundary.md`

- `src/RimMandrake/rimflow/selftest_record_readers.py` (`t_all_records_in_a_tick_scope_reads_each_record_once`, line 138): docstring still says "while the folder's listing and modification time stand", whereas the code and lines 171-184 test the `ALL_RECORDS_KEEP_S` keep window (folder mtime no longer invalidates the snapshot because `.alive.json` renewals rewrite in the folder).
