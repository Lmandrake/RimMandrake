# Whole waste read: door_cache_tracer.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 105.
Read all 419 lines (15,632 bytes) at origin/main `f658596da4abb88f1de402bce08184ab29489b0d` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w8. Source SHA256:
`f8fe14244b46187b7b6a2124f8613396be968f4541c2d701d28cbf57355ea994`.

## Before the read

The source matched origin/main; its newest commit is `9eee06c48a` (2026-12-09). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3898` (2026-12-09T15:08Z), before the rule date, and no
reads/ report covered this file, so this read was owed. The file is not flagged.

## Recurring caller

The tracer runs only when `RM_DOOR_CACHE_TRACE` is set. `door_result_cache.DoorResultCache._arm_env` sets it,
and `sitecustomize.py:200-202` installs the tracer in every Python process of an isolated whole-tree `./publish`
check while the cache mode is `shadow` (the default) or `enforce` (`publish.py:3476-3480`). That is the landing
path: every ordinary publish of a tree check, and the queue's static timer chain through
`rm-clone-return.timer` → `detached_helper.py` → `publish.py` → `door_result_cache.py`. The only reader of its
output is `door_result_cache.analyse_trace` (`door_result_cache.py:356-600`); the trace directory is a
`mkdtemp` that is removed after analysis (`door_result_cache.py:1098-1111`).

## Measurements (this machine)

- **Per-call overhead.** A loop of 20,000 `open`+`read`+`os.stat` calls took 41.2 µs/iteration untraced and
  35.8 µs/iteration traced: the difference is inside run-to-run noise; no measurable overhead.
- **One real traced check.** `selftest_coverage_delta.py` under the tracer: rc 0, 1.23 s traced against 1.75 s
  untraced (noise; no measurable slowdown). One trace of 143,333 bytes: 275 reads (275 stat snapshots, one per
  unique path), 133 writes, 59 listings, 90 probes, 18 import dirs, 235 imports, 153 env names, 259 modules.
  The trace is transient (removed after analysis), so its bytes do not accumulate.
- **Growth.** Every collection is a set or dict keyed by path or name and lives for one process; nothing grows
  across runs. No unbounded growth.

## Findings

- **Dead output field, listed (polish).** `linked` (`_linked`, filled by the `os.readlink` wrapper) is written
  to every trace and has 0 readers: `grep '"linked"'` in `door_result_cache.py` and its selftest finds none; the
  readlink path is also added to `probed`, which is read. Measured cost: 3 entries, 100 bytes of a 143,333-byte
  transient trace. `argv` and `pid` in the payload are likewise unread by `analyse_trace`; they serve as
  diagnostics of a transient file. Not fixed: the saving does not pass Test 1 (worth the touch).
- **Two deciders of the probe set, listed (polish).** The tracer writes `probed` as `_probed - _read - _listed`
  per process (`_dump`), and `analyse_trace` subtracts reads and listings again over the union of all
  processes (`door_result_cache.py:549`). The per-process subtraction is redundant for line 549, but
  `door_result_cache.py:470` also reads `probed`, so removing it could change what a check reads. A change to
  what a check reads is not a small fix: reported, not made.
- No wasteful work on the hot path met the evidence bar: `_note_read` stats each unique path once,
  `_has_python_shebang` reads at most 256 bytes once per non-Python `Popen`, and audit events outside
  `_WANTED` return on one frozenset lookup.
- No retired requirement found: every hook family maps to a promise of
  `design/specs/2026-12-09-complete-input-key-reuse/boundary.md` §8 (opens, probes, listings, imports, env,
  children, artifacts).

## Tests

`python3 src/RimMandrake/Utils/selftest_door_result_cache.py`: `ok: selftest_door_result_cache - 0 failed`
(6.1 s). No code changed, so no after run and no fresh read is owed.

## NOT READ / COULD NOT LOOK

- Cache hit and miss rates of shadow mode: the store `shadow.jsonl` lives on the Linux publish hosts; COULD NOT
  LOOK from macOS. Whether the measured check above (`clock: true`, `env_whole: true`) is a typical
  uncacheable check, and how often the `taint:wall_clock` refusal fires fleet-wide, is UNMEASURED.
- Linux-only behaviour (`/proc`, cgroup slices around the check) was not exercised on this machine.
- `door_result_cache.py` and `sitecustomize.py` were read only where they call or consume this file; each has
  its own queue entry.
