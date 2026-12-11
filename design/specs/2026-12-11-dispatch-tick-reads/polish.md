# Polish: dispatch-tick-reads

- `design/specs/2026-12-11-dispatch-tick-reads/boundary.md`: line 63 cites `model.ITEM_RE`, which does not exist in `model.py` (`model.py:462` defines `ID_RE`, while `maturation.py:5837` and `helper_checkpoint.py:40` define `ITEM_RE`).
