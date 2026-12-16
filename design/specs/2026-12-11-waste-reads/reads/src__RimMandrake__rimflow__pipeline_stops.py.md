# Whole waste read: pipeline_stops.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 173.
Read all 91 lines at origin/main `75cb8d8e57832a59e6437fa1e555e6483eb53090` on 2026-12-16 (Work Desktop,
detached worker w6). Source SHA256: `6bb5ef763feb90b3a0578b12562293edbb13b72fed35cc9930ec57f7be94f928`.
The source's newest commit is `8cd0ce3c03515a17f22b13a6cb3ad41fa1197934`.

## Before the read

No reads/ report covered this file. The newest clean records found are for its pipeline_files and
selftest registrations (`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2613` and `:3080`, 2026-12-05),
both before 2026-12-11, so the read was owed.

## Recurring caller and measured findings

The only recurring caller is `src/RimMandrake/Utils/maturation_now.py::stops_text`, which `read_mod` calls once
for each versioned mod on a full (non-tick) page build. The tick path passes `tick=True` and skips it.
`rm-maturation-page.timer` runs the page build on change and every 15 min (`OnUnitInactiveSec=15min`). The
`count` CLI is run by hand only.

- **Per-build cost, no significant waste, no fix.** Each call does one `os.path.exists` and, for a mod with a
  record, one JSON load of a small file. Today one mod has a record (`design/concepts/Ignition/version/pipeline_stops.json`,
  5,595 bytes, `12 pipeline stops (+1 unclassed)`). Measured `reading` + `line_text(short=True)` over all 47
  folders under `design/concepts/` took 0.249 ms per whole page build, averaged over 100 builds. Even with no
  caching, the file costs well under 1 ms of a 15-minute timer, so a cache would add state without saving
  anything that matters.
- **Growth with no bound: none.** The record has one row per stop of the current version, and that list
  belongs to the record. The file writes nothing.
- **Dead code: none.** All three functions are reachable: `record_path` and `reading` are used by the
  CLI and the page, and `line_text` (long and short) is used by the CLI and by `stops_text`.
- **Two deciders of one fact: none.** UNMEASURED and COULD NOT LOOK are decided only in `reading`, and the
  page adds only an exception catch (`stops_text`) that shows COULD NOT LOOK.
- **A requirement that is gone: none.** `design/specs/2026-12-04-pipeline-stops/boundary.md` and the
  `conductor_measure.py` named in the docstring both exist.

## Tests

`python3 src/RimMandrake/rimflow/selftest_pipeline_stops.py`: ALL PASS, rc 0, before the read. No code was
changed, so there is no after-run.

## NOT READ

The live page build under systemd (`rm-maturation-page.service`) was not run. This is macOS, with no systemd
and no live store, so the measurement used this clone's `design/concepts/` tree. A full page build's total
time and the timer's real firing cadence: COULD NOT LOOK on this machine.
