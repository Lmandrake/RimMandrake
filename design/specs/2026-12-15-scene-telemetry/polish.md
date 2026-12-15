# Polish notes: scene telemetry

- `src/RimMandrake/rimflow/judge_beside.py` (`TEST_FAULT_KINDS`): `scene_telemetry.reading` emits `kind: "site"` for site breaches and starving/breaking pawns, while `TEST_FAULT_KINDS` allows only `staging`, `instrument`, `harness`, `timing`. risk: a live judge that copies `reading.kind == "site"` into `test_fault_kind` is refused by `check_fault_source` until it picks one of the four kinds.
