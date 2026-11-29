# RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE

Pyrelands Stage 6: in-game acceptance visit 1, one live driver on ArchSmall. The brief is written by
`maturation.py brief Pyrelands`; the record is `design/concepts/Pyrelands/version/in_game/visit_1/`.

## refs
file: design/concepts/Pyrelands/version/in_game/visit_1/rows.jsonl
new: design/concepts/Pyrelands/version/in_game/visit_1/SUMMARY.md
tier: pyrelands

## spec
The brief of `maturation.py brief Pyrelands` (spec §4 Stage 6 of design/specs/2026-11-13-maturation-pipeline.md): run
the 43 stage-6 in-game checks of design/concepts/Pyrelands/version/test_table.json and the owed cases, look beyond them,
diagnose each FAIL in the sitting, and stage the labelled walk savegame.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next Pyrelands` reads the visit's SUMMARY.md exit block against the files.

## criteria
- every stage-6 check has a row in visit_1/rows.jsonl, classed when not PASS
- strange.jsonl exists; each row explained or filed
- SUMMARY.md carries the exit block
