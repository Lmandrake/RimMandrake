# Selftest headers and unreadable fallback review

Code: `src/RimMandrake/Utils/run_selftests.py` and `src/RimMandrake/Utils/publish.py` (`door_bypass`).
Tests: `src/RimMandrake/Utils/selftest_unreadable_fallbacks.py`.

## Accepts

A readable selftest can declare a `# selftest-tier: deployed` tag in its first 40 lines.
The contained runner uses cgroup v2 memory counters. The publish door accepts a host bypass file with a reason.

## Does not survive

A header read error stops tier selection. The runner can start one test when its own queue is idle, even when it cannot
measure the slice. A contained run with an unreadable OOM count and an otherwise passing exit reports CRASH.

## Promises

- **unreadable-header-refuses-tier-selection.** A directory at a test path raises a read error from `tier_of`.
  `select_tier` reports the path and refuses the selection. A readable, untagged file still selects `default`.
- **unreadable-slice-refuses-a-second-worker.** Admission waits when another test runs and `memory.current` is unreadable.
- **admission-reads-slice-after-worker-reservations.** If a worker allocates memory while admission reads its
  reservation, the slice reading includes that allocation before admission decides.
- **unreadable-events-cannot-pass.** The wrapper's unreadable `memory.events` cannot support a contained PASS.
- **unreadable-bypass-runs-checks-with-a-diagnostic.** The publish door runs checks when the host bypass file is
  absent or unreadable. It reports the path and error only for the unreadable file. A readable reason still bypasses.
- **the-review-covers-the-historical-findings.** The review records all 20 findings from `759147ef80` with a caller and
  disposition. Any retained lint match has a reason in the allowlist.

## Caller review

The lint at `759147ef80` exited 1 and reported these 20 sites beyond its allowlist. File names below are relative to
`src/RimMandrake/Utils/`. The whole-tree lint remains the outcome check.

| File | Function | Disposition | Caller and effect |
| --- | --- | --- | --- |
| `publish.py` | `door_bypass` | Fixed and retained | The tree and pipeline doors run their checks without a bypass reason. A read error now reports its cause and keeps those checks enabled. |
| `run_selftests.py` | `_head` | Fixed | `tier_of` used empty text as evidence of the default tier. `select_tier` now refuses an unreadable header with its path. The suite also refuses if its later evidence-eligibility read fails. |
| `run_selftests.py` | `load_peaks` | Retained | `estimate` and `cap_for` use the unknown-peak estimates and caps. A lost measurement supplies no peak and gives no verdict. |
| `run_selftests.py` | `load_timings` | Retained | `_suite` orders tests using its default duration for a test with no timing. `save_timings` can rebuild the advisory data from results. |
| `run_selftests.py` | `_is_file` | Retained | `_only_names` splits an overlong comma list after `ENAMETOOLONG`. The exception branch refuses other stat errors. |
| `run_selftests.py` | `_rel` | Retained | A lexical path outside the root has no relative key. The callers omit repo-keyed data for that path. |
| `run_selftests.py` | `_read_int` | Retained | `probe_harness` rejects an unknown cap. `admit` reserves a running worker's full estimate without a reading for that worker. `_slice_in_use` preserves an unknown slice reading. The wrapper carries an unknown peak or cap as null. |
| `run_selftests.py` | `_kv` | Fixed and retained | `_slice_in_use` gives no reclaimable-cache credit without `memory.stat`. `_harness_child` now preserves a missing OOM count as unknown, and `classify` refuses a PASS on that reading. |
| `run_selftests.py` | `_slice_in_use` | Fixed | `admit` previously budgeted an unreadable live working set as zero. It now waits while another test runs. |
| `run_selftests.py` | `_signal_code` | Retained | `classify` gets false for a number outside the known signal enum. This is a pure enum lookup. |
| `run_selftests.py` | `dep_hash` | Retained | `quick_select` keeps a test whose selected dependencies could not be hashed. A saved null hash cannot be reused. |
| `run_selftests.py` | `load_quick` | Retained | `quick_select` runs tests without a prior PASS and matching hash. Losing the optional file removes all skip candidates. |
| `run_selftests.py` | `_known_start` | Retained | It reports setup failure and disables known-result reuse for the run. No ledger answer is taken from the failed setup. |
| `run_selftests.py` | `_cov_clone` | Retained | `run_one` loses the optional source trace. Without coverage evidence the test can cover only itself for a close. |
| `scene.py` | `Session._stage_kind` | Separate repair | Scene receipts distinguish a stage read error from an absent stage. `RIMMANDRAKE_KEEP_UNREADABLE_SCENE_STAGE_KIND_EXPLICIT` landed the fix at `a9182dee2d9` and extended the test at `95e00d333bd`. |
| `seat_sync.py` | `_restore_noreplace` | Retained | `_unpark_added` and `_reset_keep_moved` mark the path as stuck and keep the parked copy when restore fails. |
| `test_budget.py` | `door_log_path` | Retained | `record` skips the unavailable advisory timing source. The budget reads the other sources and estimates time for checks without samples. |
| `test_budget.py` | `tip_reds` | Retained | `door_budget` gets no exemptions from an unreadable tip-state file. The selected checks can run at the door or be deferred to the tip check under the usual budget. |
| `verified_pointer.py` | `_age_s` | Retained | `guarding` treats an invalid timestamp as unknown and requires valid fresh evidence before enabling the budget. |
| `verified_pointer.py` | `laid_paths` | Retained | `ops_clocks.overlay_lines` exempts only paths whose bytes can be verified as an overlay. A failed lookup leaves every status line visible. |
