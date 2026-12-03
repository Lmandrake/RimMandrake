# WB-item-RIMMANDRAKE-SIZE-BUILDER-STOP-FROM-MEASURED-TOKENS-PER-BAR-20261203-160848

State: done, one member.

| member | class | outcome | commits |
|---|---|---|---|
| RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR | REAL | fixed, tests first | f111d91d63d, 0fa48c16a8e, 192abbeb4c6, 09c7c044f35; reader repairs 88686d5fcdc, f9cea8cf5f1 |

- Group 1 (the 75.1M stop): `live_ceiling` counted the live builder at its launch cap (75M, the whole line, by
  `holder_cap`). A live run now counts at its read transcript spend. `run_view` took no end from a remote run's
  `host_end`, so 197 SteveDesktop runs never ended and their spend reached no version record.
- Group 2 (the sizing): `spend_lines.py` and the tick step `size_spend_lines`. Page
  `design/specs/2026-12-03-spend-line-at-lock/boundary.md`.
- Live readings: reading.json `spend_lines` at 1:54 PM PST 2026-12-03; Ignition's 9,866,130-token remote builder
  recorded in `design/concepts/Ignition/version/run_spend.jsonl` (271ddf26494).
