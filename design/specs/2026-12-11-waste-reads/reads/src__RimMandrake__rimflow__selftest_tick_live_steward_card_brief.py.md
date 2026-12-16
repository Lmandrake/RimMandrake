# Light waste read: selftest_tick_live_steward_card_brief.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 318.
Light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the whole repo
(`.py`, `.sh`, `.json`, `.yaml`, `.yml`, `.service`, `.timer`) and `src/RimMandrake/Utils/systemd/` and
`infrastructure/*/` for `selftest_tick_live_steward_card_brief` — every hit is either this file itself, the
queue/boundary/pipeline-test registration entries, or a design-spec inputs list; nothing imports it or calls it
as a function. It is a standalone offline selftest, run only as its own `python3 <file>` invocation (registered
in `src/RimMandrake/Utils/pipeline_tests.d/`), not by a timer, landing step or launch.

Read the whole file (147 lines). Source SHA256:
`855d0d8a552d2276f1dd0f748aef58bcd4aa16ab0dfbdaac4047a46e99c24121`. origin/main
`99489dc9f9fa31ab9acf36f8820c4e1492a1e554`.

## Findings

- **Dead code: none found.** Every import (`json`, `os`, `shutil`, `sys`, `tempfile`, `maturation_autonomy`,
  `maturation`, `card_capture`, `detached_helper`) is used. Every module-level constant (`MOD`, `VER`, `UNIT`,
  `KEY`, `CFG`, `CARDED`, `PLAIN`, `DESC`, `CARD`, `EV`) is read by at least one of the six tests. All six
  `t_*` functions are listed in `main()`'s `tests` list and so are exercised.
- Everything else (clock-advance shape, growth, two-deciders, stale requirements) is out of scope for a light
  pass; nothing in the single read suggested a named finding worth writing down as polish.

No code changed.

## Tests

Before and after (no change): `python3 src/RimMandrake/rimflow/selftest_tick_live_steward_card_brief.py` rc=0,
`PASS selftest_tick_live_steward_card_brief: 6 tests` both times.

## NOT READ

The imported modules (`maturation_autonomy.py`, `maturation.py`, `card_capture.py`, `detached_helper.py`) were
read only at the call sites this file exercises, not as whole files. No live/bridge check was run (file is
offline-only on temp roots by design).
