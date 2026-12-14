# Polish: one game lock (a record; nobody takes lines from it)

- `driver_lock` keeps every broken lock aside as `DRIVER_LOCK.json.broken.<stamp>.<pid>`; game a's scratch folder held
  about 270 of them on 2026-11-21, and nothing ever deletes one.
- `rimflow bridge take` and `release` refuse his OWNER hold with exit 2 (`die`'s default), not 3 as `game_lock.py`
  does; no caller reads the code apart from 0 (fresh read, 2026-11-21).
- `host_guard.py take` refuses his OWNER hold with exit 75, not 3 (fresh read, 2026-11-21).
- `driver_lock._fence_identity` records no distro, so a Windows caller judges a WSL fence by its age only (60 s)
  (fresh read, 2026-11-21).
- `model.game_a_lock_path` and `model.game_a_lock_record` serve any game now; the `game_a` in their names is out of date.
  `model.bridge_gate` sets the module-global `EVENTS` from `RIMFLOW_LEDGER` as a side effect of a read-only gate
  (fresh read, 2026-11-29).

- `src/RimMandrake/rimflow/selftest_game_lock.py` (`t_a_span_of_the_hold_history_is_read_or_said_unread`): `tempfile.mkdtemp()` is not removed on exit.
