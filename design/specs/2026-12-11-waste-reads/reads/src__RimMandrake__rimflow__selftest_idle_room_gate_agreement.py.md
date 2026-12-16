# waste read 315 (light): src/RimMandrake/rimflow/selftest_idle_room_gate_agreement.py

- source sha256: `1ee8448d584e1424d2ba71ae3ea9024fc2687d61f897b43e9e56d9635317127c`
- origin/main sha at read time: `d973a8c8e0cc54c62312ee9f44b5386e464abf0f`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide
  (`--include *.py/*.json/*.md/*.sh`) for `selftest_idle_room_gate_agreement`, and separately
  `src/RimMandrake/Utils/systemd` and `infrastructure/*/` — the only hits are the pipeline's own
  test/glob registration under `pipeline_tests.d/`, its own queue/boundary-page mentions, and
  prior outside-reviewer log/ledger entries recording past clean reviews. No module imports it
  and no systemd unit or infra script calls it as a dependency.

## Findings

- No dead code found. Checked every top-level import (`copy`, `itertools`, `json`, `os`,
  `subprocess`, `sys`, `tempfile`, `types`, `Path`) against the body: each is used. Checked
  every `ticket()` field (`state`, `blocked`, `effect`, `verdict`, `depth`, `waits_on`, `out`,
  `title`, `mod_work`, `needs`) against `list_dispatch.py`: each is read there.
- No fix made.

## Tests

- Ran `python3 -I src/RimMandrake/rimflow/selftest_idle_room_gate_agreement.py` before any
  change (no change made, so only one run needed): `ok` on all three checks — alarm catch,
  grid reaches room gates (503 held rows in 864 cells), no ticket held at a room gate reads
  startable beside free room (864 cells).

## NOT READ

- `list_dispatch.py`'s internals beyond grepping for the ticket-field names this selftest sets
  (not this file's job on a light pass).
