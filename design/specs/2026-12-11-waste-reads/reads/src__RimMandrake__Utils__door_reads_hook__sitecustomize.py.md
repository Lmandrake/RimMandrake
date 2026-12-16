# Whole waste read: door_reads_hook/sitecustomize.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 135.
Read all 202 lines (9,774 bytes) at origin/main `ad42cd40395bf24ac24161ca0c4aedca1775b3d9` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w2. Source SHA256:
`e071f30220414fdd8589619c9b43e387ce7734174891a454f604a843b3ab486d`.

## Before the read

The source matched origin/main; its newest commit is `eb42cd94b9` (2026-12-09). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:339` (2026-12-02T01:52Z), before the rule date, and no
reads/ report covered this file, so this read was owed. The file is not flagged.

## Recurring caller

`door_reads.hook_env` (`door_reads.py:111-118`) puts `door_reads_hook/` first on `PYTHONPATH` and sets
`RM_DOOR_READS` / `RM_DOOR_READS_ROOT` for each tree check of `./publish`. Python then imports this file at the
start of every Python process of the check, children included. That is the landing path (every `./publish`), and
the queue's timer chain through `rm-clone-return.timer` → `detached_helper.py` → `publish.py`. The record file it
appends to is read once by `door_reads.py` after the check. The file also chains `live_settings_guard` (when
`RM_TEST_LIVE_SETTINGS_REPORT` is set), the shadowed system `sitecustomize`, and `door_cache_tracer` (read at
position 105).

## Measurements (this machine)

- **Per-call overhead of the audit hook.** 20,000 `open`+`read(1)` of one repo file: 48.8 / 42.2 µs per iteration
  unhooked against 67.1 / 47.9 µs hooked (two runs each); 2,000 `os.listdir` of the repo root: 144.5 / 68.0 µs
  unhooked against 69.3 / 70.0 µs hooked. The differences are inside run-to-run noise: no measurable overhead.
  The `seen` set wrote each path once (4 record lines for 44,000 calls).
- **Process start.** Median of 30 `python3 -c pass` starts: 38.8 ms with no hook dir, 32.2 ms with the hook dir
  and the hook off, 32.8 ms with the hook on (noise). `python3 -X importtime` puts the file's own import at
  about 15 ms self time with the hook on in one sample and 2.7 ms in another, almost all of it the `json` import
  (31.8 ms cumulative cold in the first sample); the chained system `sitecustomize` path does one `isfile` per
  `sys.path` entry. No finding: `json` is needed only by `child()` for `C` lines, but a lazy import would save
  low milliseconds per Python child, and Test 1 (worth the touch) does not pass.
- **One real hooked check.** `selftest_door_result_cache.py`: 6.55 / 6.62 s unhooked against 7.26 / 15.66 s hooked
  (the 15.66 s outlier did not repeat: noise from a loaded machine running other workers). Its record held
  102 lines, 8,699 bytes: 76 `R`, 2 `D`, 2 `C`, 22 `X` (21 are the selftest's own `-I`-style children).
- **Growth.** `seen`, `busy` and `memo` live for one process; `memo` stops growing at 100,000 entries
  (`sitecustomize.py:64`). The record file is one per check and is read once. No unbounded growth.

## Findings

- No wasteful work met the evidence bar: audit events outside `WATCH` return on one frozenset lookup; `inside()`
  caches `realpath` per (cwd, path); each (kind, path) is written once.
- **Two deciders of "this folder is the hook", listed (polish).** `_chain` skips any `sys.path` folder named
  `door_reads_hook` (`sitecustomize.py:180`), and `door_reads._is_door_reads_hook` (`door_reads.py:103-108`)
  decides the same by realpath, or by name plus a `sitecustomize.py` inside. They differ only on a folder named
  `door_reads_hook` with no `sitecustomize.py` in it, which no call site makes. Not a fix owed.
- **fd listing on macOS, listed (polish, not handled).** `os.listdir(fd)` / `os.scandir(fd)` resolve the fd by
  `os.readlink("/proc/self/fd/N")` (`sitecustomize.py:141`). With no `/proc` (macOS) the `OSError` is swallowed by
  the hook's catch-all, so the listing is dropped with no `X` line. Publish tree checks run on the Linux hosts;
  no selftest exercises this branch (`grep proc/self/fd selftest_door_reads.py`: 0 hits). Not waste; not fixed.
- No dead code: every branch maps to an event of `WATCH` or a line kind of the docstring; the two `sys._rm_*`
  guards are reached on every start (re-import guard and the chain's cross-checkout recursion guard, `eb42cd94b9`).
- No retired requirement: the docstring's four line kinds are the ones `door_reads.py` parses
  (page `design/specs/2026-11-26-door-reads/boundary.md`).

## Tests

`python3 src/RimMandrake/Utils/selftest_door_reads.py`: `GREEN: 0 red` (13.2 s), rc 0. No code changed, so no
after run and no fresh read is owed.

## NOT READ / COULD NOT LOOK

- Linux-only behaviour (`/proc/self/fd`, the `rm-verifier.slice` cgroups around a check) was not exercised on this
  machine: COULD NOT LOOK.
- The fleet-wide cost over all tree checks of one `./publish` on the Linux publish hosts is UNMEASURED; the
  measurements above are one machine and two checks.
- `live_settings_guard.py`, `door_cache_tracer.py` and `door_reads.py` were read only where they meet this file;
  each has its own queue entry.
