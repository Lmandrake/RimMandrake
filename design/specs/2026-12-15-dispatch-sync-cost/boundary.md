# Dispatch clone synchronization: overlay import search cost

Code: `src/RimMandrake/Utils/verified_pointer.py`, `check_overlay_imports` and `_collect_import_refs`.
Tests: `src/RimMandrake/Utils/selftest_verified_pointer_overlay.py`.
Item: `RIMMANDRAKE_CUT_MATURATION_DISPATCH_SYNC_CLONE_S_COST_6_TO`.

`maturation_dispatch.sync_clone` calls `seat_sync`, which checks the verified overlay's imports before moving the
runner. The compatibility contract remains on `design/specs/2026-12-04-test-time-budgets/boundary.md`.
This page covers avoiding reads and expression walks that cannot enter that decision.

Offline simulation: yes. Temporary real Git repositories exercise overlay, incoming and hand-edited Python sources.
An untraced read-only A/B on Archmagi's actual runner also compares decisions and searched path counts.

## ACCEPTS

- The overlay import reader's existing inputs: a repository, head and target revisions, desired overlay blobs,
  overlaid Python paths, and hand paths. Files already selected as callers need no search to select them again.

## PROMISES

- **overlay_imports_grep_reads_only_python_callers.** The compatibility search reads only pipeline Python callers
  that can enter its decision, in bounded literal path batches. Mod assets, other non-Python files and selftests
  are not searched. Compatible and incompatible caller decisions stay the same.
- **collect_import_refs_skips_unbound_expressions.** The import reader walks no expression children when the scope
  has no bound repository module alias: such an expression adds no module attribute reference. Direct and nested
  imports still name their required exports. Scopes with aliases retain their guard and shadowing rules.
