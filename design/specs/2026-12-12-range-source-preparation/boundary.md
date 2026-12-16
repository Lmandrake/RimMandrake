# Saved range source preparation

Stateful pipeline: offline simulation yes. Scripted driver/module transports exercise preparation ordering, saved proof restoration and file fingerprints without a bridge. Actual existing-source compatibility belongs to its mod's native check.

Code: `src/RimMandrake/Utils/range_live.py`, `src/RimMandrake/Utils/selftest_range_source_preparation.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-range-source-preparation.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/selftest_range_source_preparation.py.json`, `design/specs/2026-12-12-range-source-preparation/boundary.md`.
Tests: `src/RimMandrake/Utils/selftest_range_source_preparation.py`.

## PROMISES
- **fresh_source_before_build**: an optional declared preparation module runs once before a fresh range's maps are built. The returned proof is available to the mod stage and is retained with its original staged input manifest. A missing or invalid preparation refuses; nothing supplies a guessed proof.
- **reuse_never_reloads_source**: an unchanged saved rehearsal and every visit retain their original staged proof, without running source preparation or modifying its history. A changed fingerprint is provenance for a visit and does not reload source preparation.
- **preparation_inputs_stale_range**: the preparation module, its static imports and every explicitly declared repository input contribute to the range fingerprint; a visit keeps the original saved proof when that fingerprint changes. A rehearsal stages changed bays in the standing save with fresh preparation.
- **preparation_stays_in_repository**: declared module and inputs are regular repository files with no traversal or link outside the repository. A missing file names itself before a module is imported.

The gap: LeaningScrub must load a genuine prior unmodded source before its original range maps exist; loading that source while a saved range is read destroys its original map scope. A module receives the already-owned Scene session after the initial disposable stage is opened and before the range driver builds maps. Native source preparation still obeys live-gate, game ownership, build-match and source-copy guards. These hooks add no world generator, tier change, game acquisition or model launch. The default for a range with no preparation declaration is unchanged.

Ranges: fresh versus matching/missing/stale saved proof; rehearse versus visit; successful versus failing/non-JSON module result; module/input/import changes; absent files and path/symlink escapes. The transport checks do not execute game code or prove mod acceptance.

Check: `python3 src/RimMandrake/Utils/selftest_range_source_preparation.py`. Worst faults must be0; case counts print with the reading.
