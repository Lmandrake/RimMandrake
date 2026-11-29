# Polish: scan-shares-folders

- `src/RimMandrake/Utils/modset_builder.py` `scan(keep=True)` (lines 1328, 1332, 1347, 1373) hands out shallow copies:
  the `deps`, `after` and `before` lists of each record are shared with the kept map, so a caller that appends to
  `scan(keep=True)[pid]["deps"]` changes the next kept scan (measured by a fresh reader, 2026-11-28). risk: none
  today; the two `keep=True` callers (`small_list.py`, `rimflow/build_match.py`) never edit these lists in place. Fix
  when the file is next changed: copy the three lists where a copy is handed out, and add a selftest that appends to
  `deps` and asserts the next kept scan does not show it.
