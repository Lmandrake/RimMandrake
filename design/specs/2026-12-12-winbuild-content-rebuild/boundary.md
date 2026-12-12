# Changed build inputs cannot reuse a stale staged assembly

Code: `src/RimMandrake/Utils/winbuild.py`, `src/RimMandrake/Utils/selftest_winbuild_stage_freshness.py`.
Tests: `src/RimMandrake/Utils/selftest_winbuild_stage_freshness.py`.
Command: `python3 src/RimMandrake/Utils/selftest_winbuild_stage_freshness.py`.

## PROMISES

- **native_same_second_change_restore**: A checksum-staged C# change and its
  restoration compile the actual changed and restored decisions even when each
  staged source has a whole-second timestamp older than the previous assembly.
- **compile_input_changes_force_rebuild**: Copied/deleted compiler source,
  project/import, reference and declared compiler-resource inputs request native
  MSBuild Rebuild. An unchanged stage or unrelated documentation remains
  incremental. No timestamp is moved into the future and no sleep is required.
- **pending_input_changes_survive_failure**: A partial rsync retry, failed stage
  or failed compiler cannot discard an already-copied compiler-input change.
  A later unchanged staging still rebuilds; success clears the pending request.
- **legacy_cache_rebuilds_once**: An existing staged cache with old or missing
  compiler-content provenance rebuilds once even when checksum staging copies
  nothing. After success, verified unchanged staging stays incremental.

The native range is a temporary Windows .NET console assembly, source decisions
1→2→1 and a stale legacy cache, real checksum rsync, real Windows MSBuild, and execution of each actual
resulting DLL. Controlled source timestamps reproduce coarse filesystem ordering
without waiting. Protocol cases vary source/reference/project/resource/deletion,
unrelated text, retry output, compilation failure and a later unchanged stage.
The allowed stale decisions and dropped rebuild requests are zero. Tests do not
deploy, clean production caches, alter game state or change real repositories.

## Evidence, 2026-12-12

The native RED executed [1, 1, 2, 2] against expected [1, 2, 2, 1]: both the
changed source and its restored source silently reused the wrong DLL. The third
compile explicitly builds decision2 as a planted-fault setup; the following
ordinary restored-source build must return1. After the repair all four native
executions matched, worst0 stale decisions, limit0, in5.4seconds. Protocol RED
also caught all six unforced compiler-input classes and a partial-copy retry
that discarded the changed-source signal. Those cases now pass, including
unchanged staging after compiler/staging failure, and success clearing pending
state. The follow-up legacy-cache RED read2 from unchanged restored source1;
the repair rebuilds that cache once and writes current content-rebuild provenance,
then accepts a verified unchanged stage incrementally. Its final native readings
are [1, 2, 2, 1, 1], worst0, limit0, five actual DLL executions. Existing
stage_content, stage_retry, stage_lock and dotnet_discovery selftests remain green.
Native build directories were temporary and removed.
