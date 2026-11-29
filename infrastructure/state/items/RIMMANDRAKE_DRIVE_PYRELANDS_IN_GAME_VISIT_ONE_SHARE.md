# RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE

Pyrelands Stage 6: in-game visit 1, a share run on ArchBig for 17 undecided checks beside its driver
(RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE, on ArchSmall). Launched by the Dispatch step
(design/specs/2026-11-28-visit-share-free-game/boundary.md).

## refs
file: design/concepts/Pyrelands/version/in_game/visit_1/rows.jsonl
tier: pyrelands

## spec
Run the 17 checks the share brief names on ArchBig, skip any that already has a PASS or FAIL row of this visit, append
one row per run to visit_1/rows.jsonl and land it after each check. Write no other file of the visit folder.

## verify
Each of the 17 checks has a row of this run in visit_1/rows.jsonl with `game` ArchBig, or a PASS/FAIL row of another run.

## criteria
- each of the 17 checks has a row (this run's, or a PASS/FAIL row of another run of this visit)
- ArchBig's bridge and game lock released at the end
