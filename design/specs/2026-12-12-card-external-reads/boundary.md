# A card cannot carry an external read through a Git delta

Code: `design/specs/2026-12-12-card-external-reads/evidence.json`, `src/RimMandrake/rimflow/report_cards.py`, `src/RimMandrake/rimflow/selftest_card_external_reads.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-card-external-reads.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_card_external_reads.py.json`, `design/specs/2026-12-12-card-external-reads/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_card_external_reads.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_card_external_reads.py`.

## PROMISES

- **external_reads_stay_open**: An input outside the repository cannot be proved unchanged by a Git delta. The read is retained and conservatively touched, including an external CompHatcher.cs, a missing external file, a relative escape, and native Windows absolute paths. Present untracked or ignored repo inputs also require a reread; a linked input that Git cannot version as its actual content is conservative too.
- **versioned_reads_use_the_real_delta**: A regular absolute path inside the repository is normalized to its relative Git path. Unchanged, changed, removed and directory inputs use the actual repository diff. Empty readsets and absent managed record folders do not mean that all files were read. Unknown refs, a missing repository, or a failed Git call remain COULD NOT LOOK, including external-only and empty readsets.
- **current_completion_and_unknowns_keep_their_contract**: An external input reopens an older-commit completion so the current exit must be reread. A completion already recorded on the current commit keeps the existing fast path; this delta repair does not invent an always-open card or a content-hash completion protocol. Unknown refs and unreadable Git are COULD NOT LOOK, never an unchanged delta. No stage, criterion, card cap, or completion writer changes.

Range before code: disposable Git commits A/B/C; a tracked native-source fixture,
an unrelated change, a real source change and removal; absolute and relative
inside paths, an outside shared-prefix path, absent external paths, Windows and
UNC source paths, relative escape, untracked/ignored source, direct symlink,
directory reads, empty reads, missing managed record folders, unknown refs and
Git execution failure. The actual card reader is exercised on same and changed
commits. No game, deploy, native SDK edit, or acceptance evidence is produced.
