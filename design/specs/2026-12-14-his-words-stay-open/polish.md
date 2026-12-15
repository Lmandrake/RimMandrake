# polish: his words stay open

- `src/RimMandrake/rimflow/seat_restart.py` (`_compact_conductor_wake`): `_wake_said_lines()` runs before `log_head` with `rest_reserve` omitting `log_head_bytes`, so 55 open entries in `infrastructure/state/said/said.jsonl` fill the 8 KiB `WAKE_BYTES` cap and omit `CONDUCTOR LOG` (risk: a compact Conductor wake hides Conductor log lines while `said.jsonl` holds many open entries).
