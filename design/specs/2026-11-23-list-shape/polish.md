# Polish: the List Pipeline's Shape stage (a record; nobody works it)

- `write_fields` records the item check's `seen` as "fails" also when every check part came in by its `holds_why`.
  Nothing decides on that reading.
- `effect --clear` on a shaped item leaves it "shaped already", so `shape --enter` says it needs no Shape run. Shape it
  again with `--parts`, or give it a check.
- A live Shape run whose split is all routed fills no lane slot until it ends.
- A malformed `shape_from` raises in `due`, so the tick fails with a traceback.
- A part that holds both a check and a full route keeps the check; its route is dropped at the write and no note says so.
- A due item whose script was refused is tried for adoption again after each new event on the item, also while its Shape run
  is live; that tick reads `adopt_refused` instead of `live`.
- A Work run that shapes the item again with the default `--size small` makes an earlier `large` Shape run count as a Work
  run. No brief asks a Work run to shape.
- A routed item with no check that another party claims reads `claimed`, not `routed`, until the lease ends.

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- `src/RimMandrake/rimflow/list_shape.py` own_check: a two-item holds cycle (A holds B, B holds A) is not caught; no call site makes one.
- `src/RimMandrake/rimflow/list_shape.py` due: a `shape_from` that does not parse leaves None, and `filed < None` raises TypeError (config only).
- `src/RimMandrake/rimflow/list_shape.py` status_main assumes every part is a dict.
- `src/RimMandrake/rimflow/selftest_list_shape.py:31`: `os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ls_selftest_ld_")` leaves its temp dir on exit (no `atexit` or `finally` cleanup).
