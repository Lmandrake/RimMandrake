# Polish notes: scene telemetry

- `src/RimMandrake/rimflow/judge_beside.py` (`TEST_FAULT_KINDS`): `scene_telemetry.reading` emits `kind: "site"` for site breaches and starving/breaking pawns, while `TEST_FAULT_KINDS` allows only `staging`, `instrument`, `harness`, `timing`. risk: a live judge that copies `reading.kind == "site"` into `test_fault_kind` is refused by `check_fault_source` until it picks one of the four kinds.

- `design/specs/2026-12-15-scene-telemetry/boundary.md` (`a-scene-that-stages-a-pawn-reads-its-hunger`): says an unreached close reads `CANNOT TELL`. A socket error on cancel or pause actually yields `TEST FAULT` with `hunger:` in `unread`. risk: a test asserting `CANNOT TELL` on a failed close fails.
