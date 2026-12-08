# Polish beside `design/specs/2026-11-29-machine-load-watch/boundary.md`

- `src/RimMandrake/Utils/selftest_ops_watch_machine_load.py`: `TMP` (`tempfile.mkdtemp(prefix="selftest_ops_load_")`) is not removed on exit (register `atexit.register(shutil.rmtree, TMP, True)`).
