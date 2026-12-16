# Whole waste read: selftest_door_result_cache.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 42.
Read all 794 lines (37,848 bytes) at origin/main `af3964ea8d0e4ad5af9c46830d192d15bd498784` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w11. Source SHA256 before:
`ce2b2e70152c882215b8e11a1d2fd449c3ddac251b45831d5ad7645c4e63cd4b`; after the repair (783 lines):
`2a02bf145de2dc0c6cc93b48e38e2d50cd33268fdb8c84ffefa96707dec3051b`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3934`,
2026-12-09, before the rule date. No `reads/` report covered this file. The file's newest commit was
`eb42cd94b9` (2026-12-09).

## Recurring callers

The file is the selftest of `door_result_cache.py` (page
`design/specs/2026-12-09-complete-input-key-reuse/boundary.md`, 9 promises). It runs at `./publish`
when a declared input changes (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_door_result_cache.py.json`:
the page, `door_result_cache.py`, `door_cache_tracer.py`, `sitecustomize.py`, `publish.py`; budget 15 s),
and in the nightly (recorded 12.1 s in `design/specs/2026-12-11-tests-earn-their-place/inputs/nightly.json`).
The queue's static timer chain reaches it through `rm-clone-return.timer` → `detached_helper.py` →
`publish.py`. Nothing imports it.

## Findings

- **Dead code, `dead`, fixed.** The helper `_run_count` had 0 call sites (AST name count over the file;
  `grep -rn _run_count` over the repo found no other definition or caller). The imports `stat` and
  `threading` had 0 uses (AST count). The local `side_counter` was created only to assert that it stays
  absent; the assert tested no code ("sanity: unused temp path stays absent"). All four were deleted (11 lines).
  The checks dropped from 57 to 56; the dropped check was the tautology.
- **Wasteful work: none significant.** Measured on this Mac, per case (in-process, `time.monotonic`): the
  nine cases took 0.14–1.44 s each, 3.86 s in total; the whole run took 4.67 s (exit included) alone, and
  7.97–8.92 s under `/usr/bin/time` while other workers loaded the machine. CPU time was 0.92–0.98 s user.
  The run starts 29 subprocess calls (source count of `subprocess.run`, `Popen` and `_make_runner(`). Each
  call exercises a separate promise (a real traced child), so none repeats work that its answer does not need.
  The fixed sleeps (0.2 s pub2 wait, 0.02 s polls) are bounded fixture waits. `import publish` measured 40 ms.
- **Growth with no bound: none.** All writes go to `tempfile.TemporaryDirectory` trees and to the
  `cachetest-` root under `~/.cache/publish-selftest`, which `atexit` removes. Measured: the folder held 6
  entries before two runs and 6 after; none of the 6 entries come from this file (`lockroot-*`, `tmp*` from other tests).
- **Two deciders / retired requirement: none found.** `_clean_env`'s key list is repeated inside two worker
  scripts that run as separate processes; the repeat is a fixture, not a decider of a live fact (polish).

## Tests before and after

`python3 src/RimMandrake/Utils/selftest_door_result_cache.py`: before (origin/main) `ok: ... 0 failed`, 57 ok;
after `ok: ... 0 failed`, 56 ok. `boundary_check.py <page> --tests <this file>`: `promises covered 9 of 9`.
The deletion is of dead code with no behaviour, so no failing-first test applies.

## NOT READ

`door_result_cache.py`, `door_cache_tracer.py` and `sitecustomize.py` themselves (each has its own queue
entry or record). The live shadow store `/home/mandrake/rm/door-result-cache/shadow.jsonl` on Archmagi
(growth of the production cache): COULD NOT LOOK from this Mac. Cgroup and `rm-verifier.slice` behaviour: COULD NOT LOOK (macOS has no systemd).
