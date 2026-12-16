# Whole waste read: selftest_maturation_record.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 209.
Read all 528 lines (32,002 bytes) at origin/main `4f52ee052da5a8edde6f7bcf0c14fe3c9271bd1d` on
2026-12-16 between about 09:58 and 10:06 PST, on the Work Desktop (macOS), by detached waste worker w11.
Source SHA256: `13d906ce62d883f3fa11c907a53669ec7c7781f308a6dcfba1e47cae79fa5067`. The source's newest commit is
`23db798b43` (2026-12-02). origin/main moved to `51d09aae83b24540df2fc6117660c0e91429f9df` during the read; the
source is unchanged there.

## Before the read

The file exists on origin/main. No `reads/` report covers it. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1494` (2026-12-05). The flag of 2026-11-28
(`infrastructure/state/code_review/flags/BENCH.jsonl:118`) was lifted at `:335` (2026-12-04, test gap). No clean
record dated after 2026-12-11 settles this read; this read neither adds nor clears a flag.

## Callers

- `./publish` runs this file when a change touches its one declared input,
  `design/specs/2026-11-19-maturation-record/boundary.md`
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_record.py.json`, `seconds: 1.6`).
  That is the only recurring caller: a landing path. The page and this file changed together in 14 commits since
  2026-11-01 (`git log --since=2026-11-01`), so the landing path runs it a few times a month.
- The queue records no timer chain (`timer_chain: []`). No `.timer` or `.service` under `src/RimMandrake/Utils/systemd`
  or `infrastructure/` names the file (grep: no hit).
- Nothing imports it. It imports `maturation`, `selftest_maturation` (fixtures), `concept_tree` and `conductor_acts`.

## Measurements (macOS, machine load average 22-25 during the runs)

- Whole run, three times: 10.38 s, 7.55 s, 9.99 s wall; 1.46 s user, 2.59 s sys, peak RSS 156 MB
  (`/usr/bin/time -l`). 64 `ok` lines, 0 FAIL, rc 0, `PASS selftest_maturation_record`.
- Per test (one in-process run): `t_build_facts_owes_the_game_side_build` 2.24 s,
  `t_build_facts_refuses_what_evaluate_refuses` 1.85 s, `t_spend_write_holds_the_mod_lock` 1.51 s,
  `t_next_version_refuses_evidence_a_slim_clone_does_not_hold` 1.34 s, `t_next_version_waits_for_his_scope_answer`
  0.73 s; the other six are each under 0.4 s.
- Subprocesses in one whole run: 127 (117 `git -C`, 10 `git rev-parse`), counted by wrapping `subprocess.run`.
  Of these, 50 per `ST.copy_mods` call (25 `git show` of fixture files plus the stub build and certificate),
  called twice: 100. The slim-clone test starts about 10 `git` processes for its own two repos.
- `ST.copy_mods` alone: 0.75 s, 0.80 s, 0.96 s on three calls; under the instrumented run it took 5.5-6.1 s,
  so its time here is dominated by machine load, not by its own work.

## Findings

No finding is significant. Each cost is either a wait that the promise reads, or fixture work done once per test
that needs it.

- **Fixture copy twice per run, listed (polish).** The two `build_facts` tests each call `ST.copy_mods`, 50
  subprocesses and 0.75-0.96 s each, unloaded. Sharing one copied root across the two tests would save one call
  (about 0.8 s, 50 subprocesses) per run, but the second test writes a csproj and a DLL into the root and the
  first writes `scenes.json` and a ledger shard, so sharing changes what each test reads. On a landing path
  run a few times a month, not worth the touch. Not changed.
- **The 1.5 s lock wait, listed (not waste).** `t_spend_write_holds_the_mod_lock` joins the writer thread for
  1.5 s while the lock is held (line 52). The promise is that `add_spend` waits; the wait is the reading.
  Shortening it would change what the check reads. Not changed.
- **Door budget row, listed (not changed).** The pipeline test row declares 1.6 s; the measured run here is
  7.6-10.4 s on a machine at load 22-25. The row was measured elsewhere; changing it changes what the publish
  gate reads. COULD NOT LOOK at the run on the machine that measured it.
- **Dead code: none found.** All 11 `t_` functions are in `main()`'s list once. Every helper (`check`, `fresh`,
  `owner_shard`, `rollover_root`, `_epoch`) has a caller in the file. `SWITCH_LAST_V1`/`SWITCH_FIRST_V2` are still
  read: they now pin that a row's time no longer decides its unit (`t_spend_rows_carry_their_unit`,
  `t_stage_spend_sums_one_unit`), the rule that retired the time switch.
- **Two deciders, retired requirements: none found.** The file decides no fact; it reads `maturation.py`'s.
- **Growth with no bound / temp leak: none.** All test roots are under one `mkdtemp` (`TMP`), removed at the end
  of `main()`. Measured: 0 `selftest_maturation_record_*` folders in `$TMPDIR` before and after the runs;
  `git status --porcelain` of the clone empty after the runs (no repo write).
- **Polish, not changed:** `contextlib`/`io` are imported inside four tests instead of once at the top;
  `os.environ["MATURATION_CLOCK"]` is set in two tests and never restored (no named live write or wrong reading:
  the process exits after `main()`).

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_record.py` on unchanged origin/main: PASS, 64 ok, rc 0, three
runs. No code changed, so there is no after run.

## NOT READ

- The run on Archmagi or SteveDesktop, where `./publish` measured the 1.6 s row: COULD NOT LOOK from this Mac.
- The time of these tests on an unloaded machine: COULD NOT LOOK (load average 22-25 from parallel waste workers).
- `maturation.py`, `selftest_maturation.py` and the other modules it calls: their own queue entries
  (`maturation.py` has its whole-read record, `queue.md` §maturation.py).
