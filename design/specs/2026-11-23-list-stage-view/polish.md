# Polish of list_pipeline (a record; nobody fixes these lines)

- src/RimMandrake/rimflow/list_pipeline.py: the page's ACCEPTS and stage order omit the mod_work fact, which stage_of checks before stopped; reason() groups a mod_work wait as "waiting on a named event".
- src/RimMandrake/rimflow/list_pipeline.py: a `done` item with verdict `unmeasured` reads `closed` (the closed state comes first), against the wording of unmeasured-is-never-closed-or-ready; `section` passes open items only, so no caller reaches it.
- design/specs/2026-11-23-list-stage-view/boundary.md: lane-row-to-verdict omits `alarm_clear_wait` from its `holds` list (`list_pipeline._HOLDS` includes it).
- src/RimMandrake/rimflow/selftest_list_pipeline.py: lines 257-259 duplicate the `taken` direct-line check already in the loop at line 241.
