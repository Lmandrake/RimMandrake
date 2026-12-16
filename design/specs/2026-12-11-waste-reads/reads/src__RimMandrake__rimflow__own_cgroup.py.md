# Whole waste read: own_cgroup.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 186.
Read all 41 lines (1,856 bytes) at origin/main `21e5a60d58e40d0253d7d302cba52b4702f3b627` on 2026-12-16
(Work Desktop, macOS, detached worker w10). Source SHA256:
`1340cc07f18900c911650398f6ef183b0990c35bf59bd98c88e3bba01cd95bdf`.

## Before the read

The source's newest commit was `780839407e` (2026-12-02). The newest review record is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:184` (2026-12-02, same SHA256 as read); there is no
clean record after 2026-12-11 and no earlier report in `reads/`, so this read was owed. This historical waste
read neither clears that flag nor declares the component CLEAN.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` (`take_clone`,
line 1000). Other recurring callers that import the module: `maturation.py` (history reads, line 8380),
`maturation_dispatch.py` (seat sync, `git log --raw`, spend landing), `list_dispatch.py` and `list_effect.py`
(each list command), `ticket_preflight.py`, `build_match.py`, `maturation_rescue.py` and `testq/ingest.py`.
Every one calls `own_cgroup.run` once for each child process it starts.

## Findings

- **Per-call re-reading of a fixed fact. Polish, not fixed.** `run` reads `/proc/self/cgroup` and calls
  `shutil.which("systemd-run")` on every call, but neither answer changes while the process lives. Measured on
  this Mac with `timeit` (2,000 calls each): `shutil.which` 21.5 µs, `my_service` reading a planted cgroup file
  70.1 µs, and `my_service` on Darwin 0.04 µs. That is about 92 µs on Linux for each call. Against it, one
  `subprocess.run(["true"])` took 18.0 ms (200 calls), and the `systemd-run` scope start that the Linux path adds
  is larger still. The overhead is therefore under 0.6% of the child start it wraps. A cache would add state for
  no measured gain, and the code-review method says to remove before you add. Linux numbers: COULD NOT LOOK
  (this Mac has no `/proc` and no systemd); the 70 µs file read is a stand-in for the real `/proc` read.
- **Dead code:** none. `MEMORY_MAX`, `REFUSED`, `scoped` and `my_service` are all reached from `run`, and the
  selftest drives all four. A search of `src/` for `own_cgroup.` found only `run` used by callers.
- **Two deciders:** none. `pager._cgroup`, `scratch_clone.seat`, `clone_mem_probe.own_cgroup`,
  `job_clone_return.active_job` and `harness_run.py` each read `/proc/self/cgroup` for a different fact: the
  caller's role, its seat, its cgroup filesystem path, its own job unit, and the harness slice. None of them
  decides "the user service this process is in".
- **Growth with no bound:** none. The module writes nothing.
- **Stale requirement:** none. The 4G line still guards the WSL VM that the boundary page
  `design/specs/2026-11-24-tick-children-own-cgroup/boundary.md` names. The Darwin branch serves the Work
  Desktop and the Mac publish path (`6118649375`).

## Tests

`python3 src/RimMandrake/rimflow/selftest_own_cgroup.py` before the read: `0 of 51 checks failed`, exit 0.
No code changed, so no after run and no fresh read is owed.

## NOT READ

The Linux path was not exercised live: a real `systemd-run --user --scope` start, the `BindsTo` and `MemoryMax`
effect, and the refused-scope fallback against a real systemd. The wall time of the scope start on Archmagi or
SteveDesktop was not measured. These need a Linux seat.
