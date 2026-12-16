# Complete-input-key test result reuse boundary

Code: `src/RimMandrake/Utils/door_result_cache.py`, `src/RimMandrake/Utils/door_reads_hook/door_cache_tracer.py`.
Also touches: `src/RimMandrake/Utils/door_reads_hook/sitecustomize.py` (loads `door_cache_tracer` only when `RM_DOOR_CACHE_TRACE` is set) and `src/RimMandrake/Utils/publish.py` (first slice: retries of one publish's isolated whole-tree checks).

Item: `RIMMANDRAKE_KEY_TEST_RESULTS_BY_COMPLETE_INPUTS_NOT_BYTES_ALONE` (plan `design/specs/2026-12-03-publish-gate-cost/03-merged.md` B2; `02-gpt.md` B2).

The cache accepts an isolated whole-tree check execution (test path, arguments, immutable checkout tree, normalized environment, Python interpreter, platform, and runner/format version). It observes every Python file open, stat/lstat/access/readlink probe, directory listing, import lookup, environment read, child process, and surviving output artifact of the check. Only green (`rc == 0`) runs with a complete, untainted observation are stored. A stored green is reused only when every observed input still matches and every produced artifact is present or atomically restored with matching bytes and mode. Shadow mode is the default: would-be hits still run the check and compare verdict, dependencies, and artifacts against the stored record, evicting on any disagreement. Missing, corrupt, or unreadable cache entries always read as a miss and never block or pass a check falsely.

Offline simulation is yes. Local temporary trees and real Python subprocesses exercise every invalidation case, concurrent execution lease, worker death (`SIGKILL`), artifact restoration/refusal, shadow disagreement detection, and `publish.tree_checks` retry flow without touching the live game or shared fleet state.

## Promises

- **shadow_mode_verifies_and_evicts_disagreement.** In default `shadow` mode, a retry with matching complete inputs records a would-be hit, still runs the check, records `shadow_agree` when verdict, dependencies, and artifacts match, and records `shadow_disagree` and evicts the record when the real run disagrees.
- **missing_probed_file_appearing_invalidates.** A stored green is not reused (reads a miss in both shadow and enforce mode) when a previously missing file that the check probed (`exists`, `stat`, `lstat`, `access`, or failed `open`) now exists.
- **listed_directory_gaining_member_invalidates.** A stored green is not reused when a directory the check listed (`os.listdir`, `os.scandir`, `glob.glob`, `Path.iterdir`, or `os.walk`) gains a member.
- **env_or_interpreter_change_invalidates.** A stored green is not reused when an environment variable the check read (or walked) differs, or when the interpreter path, version, or binary fingerprint differs.
- **lost_executable_bit_invalidates.** A stored green is not reused when a script whose mode the check inspected or that the check executed loses its executable bit, even though its file bytes are unchanged.
- **concurrent_publishes_share_one_run.** Two concurrent publishes asking the same complete input key coordinate on a per-key execution lease (`flock` + atomic lease state) so the check runs once and both receive the green result.
- **dead_lease_worker_reads_miss_not_green.** When the worker holding a per-key execution lease dies mid-run (e.g. `SIGKILL`), the kernel releases the lease lock without committing a green record; the key reads a miss (never green) and a waiter runs the check itself.
- **artifact_producing_check_not_reused_without_artifact.** A check whose run wrote a surviving artifact that the next check needs is never reused without that artifact: if the artifact blob is captured and valid it is restored with exact bytes and mode on reuse; if the artifact is missing, corrupt, uncaptured, or restoration is unavailable, the key reads a miss and the check runs again to create the artifact.
- **publish_retries_isolated_whole_tree_checks.** `publish.tree_checks` integrates the cache for isolated whole-tree checks: default `shadow` mode observes and compares retries without skipping execution; `enforce` mode reuses matching isolated whole-tree checks across retries (even when an unrelated file changes) and misses on any input change; unisolated checks (opaque non-Python child, network, git internals, wall clock, read-write path) refuse caching and always run.
- **lookup_fingerprints_each_input_once.** One lookup over a bucket fingerprints each input path (file, absent path, probe, listing, artifact target) at most once and shares that reading across the bucket's records; a later lookup reads the paths again. The hit-or-miss answer is the same as when each record is checked alone.

## Limits

- **MAX_RECORDS_PER_BUCKET = 8** (per `(test, args, platform)` bucket). Danger: unbounded cache growth across branches and retries fills disk. Evidence: `known_results.py` keeps 6 records per test (`RECORDS_PER_TEST = 6`) for branch switching and reverts; 8 bounds disk per check while covering concurrent branch retries, and eviction only causes a safe cache miss.
- **MAX_ARTIFACT_BYTES = 16 * 1024 * 1024** (16 MiB per single captured artifact file). Danger: a check writing a multi-gigabyte scratch file inside the tree would exhaust cache disk space. Evidence: whole-tree check outputs are small text/JSON stamps; any larger surviving output refuses capture and forces a safe cache miss rather than reusing without the artifact.
- **LEASE_POLL_S = 0.05** (`# budget: ends no work: poll interval while waiting for a sibling process holding the same per-key execution lease; exits immediately when the lock frees or the caller's deadline passes`). Danger: polling slower wastes wall time on shared hits; polling tighter burns CPU.
- **MAX_CACHE_ENTRIES = 500** (prune oldest bucket files when record files exceed 500). Danger: stale buckets from renamed/deleted tests accumulate indefinitely on disk. Eviction only causes a safe cache miss.
