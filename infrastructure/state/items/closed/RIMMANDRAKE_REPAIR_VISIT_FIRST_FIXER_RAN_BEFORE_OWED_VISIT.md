# RIMMANDRAKE_REPAIR_VISIT_FIRST_FIXER_RAN_BEFORE_OWED_VISIT

## spec

At 2:08 PM PST 2026-11-28 the tick launched a road-back fixer
(`rm-detached-bench-rimmandrake-check-flowworks-visit-staged-1795903703`) on
`RIMMANDRAKE_CHECK_FLOWWORKS_VISIT_STAGED_TAR_SHEET_IN_FIRE_SCENE` in place of FlowWorks in-game visit 14. ArchBig and
ArchSmall were both free, and the visit was owed since 4:48 PM PST 2026-11-27. That item is `kind owed`, for the
Conductor, and its work reads the record of visit 14, so nothing can do it before the visit ends.

`visit_first.py show FlowWorks` read "on the path 5". All five are on the path by the class "filed by a visit, a
steward or his walk". The other four come from his walk (a walk station, art, a menu icon that he kept, the walk map),
and no scene of visit 14 reads what they change.

Narrow the class. A ticket goes before an owed visit only when the visit must see its result. These do not:

- a ticket of `kind owed` (no pipeline layer launches a fixer on it);
- a ticket whose work reads the result of the owed visit;
- a ticket from his walk that changes nothing that a scene of the owed visit reads or exercises. It is owed before his
  walk, and runs after the visit starts.

The full brief: `D:\ClaudeWork\rimmandrake\conductor\briefs\visit_first_on_path_too_wide_20261128.md`. This item folds
the Conductor's hand acts ct_000315 to ct_000320.

## verify

Offline selftests in `selftest_visit_first.py` on a fixture of the 2:08 PM PST 2026-11-28 FlowWorks records: each new
case red on the parent commit, green on the fix, and one planted fault seen red for each new check. Then
`visit_first.py show FlowWorks` and `visit_first.py replay FlowWorks` read after `./publish`.

## criteria

- On the fixture, the tick's decision code picks visit 14, not a fixer on any of the five tickets.
- `visit_first.py show FlowWorks` gives each of the five tickets a side and a reason that a person can read.
- The walk tickets are worked before his walk, after the visit starts; the report names the layer that starts them.
- The boundary page states the new rule, and each new promise has a test of the same name.

## refs

file: src/RimMandrake/rimflow/visit_first.py
file: src/RimMandrake/rimflow/selftest_visit_first.py
file: src/RimMandrake/rimflow/list_dispatch.py
file: src/RimMandrake/rimflow/work_bundle.py
file: src/RimMandrake/rimflow/maturation_dispatch.py
file: design/specs/2026-11-28-visit-first/boundary.md
