# Whole waste read: check_once.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 98.
Read all 408 lines (16,982 bytes) at origin/main `85ea539d8a48172c47a2704b0716a0aaec6229d9` on
2026-12-16, by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`abe6e5286e2b95ffa461babe53a4677229687685eb63e8b0ca691f7c831210d2`, which matches origin/main; the file's newest
commit is `b29e411f3f24c95dc8304f9f90a712509074c132`.

## Before the read

The older read is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1222` (clean, 2026-12-03, the same
SHA256). No report in `reads/` and no clean record after 2026-12-11 covered this file, so the read was owed.
The file has no open flag. `reads/src__RimMandrake__rimflow__list_shape.py.md` cites `check_once.py:382` but does
not read this file.

## Recurring callers

- `list_effect.py:815-816` (the `rm-list-effect` timer) and `list_dispatch.py:4895-4896` (the `rm-list-dispatch`
  timer, also reached from `rm-clone-return.timer` through `detached_helper.py`, as the queue's timer chain shows).
  Both call `run_many` once in each beat, on the ledger world the beat already holds.
- `acceptance/list_tick_slim_accept.py:106-113` (an acceptance run, not a timer).
- `main` (the command line) has no caller in a timer, hook or script. A search of `src`, `design`, `infrastructure`
  and `skills` for `check_once.py ` and `check_once.py --` found only prose. It is a hand tool, so any waste in it
  is polish.

## Measurements (this Mac, the live ledger of this clone, a scratch store outside the repo)

The probe called `run_many` with all open items' checks, as `list_effect` does, three beats in a row against one
scratch store. No game, bridge or model was used.

- The open items' effects: 59. With their shape parts expanded: 123 distinct checks per beat. By form: 53 named
  commands, 32 `list_shape.py holds` checks answered in process, 4 path checks and 2 that cannot be named before
  the run.
- Beat 1: 60.7 s (ran 64, path 13, unnamed 33, in_process 32). Beat 2: 70.2 s (kept 39, ran 25). Beat 3: 94.4 s
  (kept 34, ran 30). Wall time differs between beats because of machine load from other workers: a reading of
  load, not of this file. Whole process (world load and two beats): 132 s real, 81 s user, 60 s sys, peak memory
  footprint 389 MB (`/usr/bin/time -l`).
- The reasons that checks ran every time in beat 3 (`checks.unnamed_why`): 11 a shell operator or expansion, 9 a
  python process that runs git, 5 a python process that runs waypoint, 2 another program (grep, sh), 2 ssh,
  1 sqlite3, 1 an expansion in double quotes, 1 a clause that left no record, 1 a process ended without its record.
  The page promises each of these (§a-check-whose-reads-cannot-be-named-runs-every-time). Naming more of them is
  hook work in `check_reads_hook/sitecustomize.py`, not waste in this file.
- Kept-result validation: 10 `kept()` calls took 8.4 ms in total, with 10 to 33 recorded reads per entry (289 path
  signatures, 76 distinct). This cost is far below one check's run.
- Verdicts across the 12-check sample were the same in beat 1 and beat 2.

## Findings

- **Wasteful work: none significant.** Each distinct check runs at most once per beat (`dict.fromkeys`, line 359).
  Shape parts are added to the same batch, and `holds_text` reads them from `res` (line 382), so the ledger is not
  replayed for each shape check. The kept store is read by key, one file per check (line 253), never whole. No
  subprocess is started for each item beyond the check itself. No value inside a loop stays the same on each pass.
- **Growth with no bound: polish.** The store (`<list_effect dir>/check_kept/`) gets one `.json` and one `.lock` for
  each distinct (root, check text) and never removes them. A closed item's entries stay. The scratch store held
  43 `.json` and 64 `.lock` files after three beats. No code reads the store whole (only `kept()` by key), so the
  growth costs only disk, not time per beat. The live Desktop store's size: COULD NOT LOOK (this Mac's
  `list_effect.sdir()` resolves to `/mnt/d/...`, which does not exist here).
- **Dead code: polish.** The `now` argument of `run_one` (line 294) has no caller that passes it: `run_many` passes
  `None` (line 373), and the `holds_text` lambda leaves it out (line 382). A search of `src` for `run_one` of this
  module found no other caller, and the selftest calls only `run_many`, `plan`, `shape_id` and `sig`. The
  freshness check also ignores `now` and uses `time.time()` (line 309). A deletion of one argument changes no
  output, so it was left as polish and not fixed here.
- **Two deciders of one fact: none to fix.** `sig()` is computed both here (line 155) and in
  `check_reads_hook/sitecustomize.py:40`, by design: the hook runs inside a check's own process and cannot import
  this module. Selftest `t_the_hook_and_the_beat_key_a_path_alike` pins the agreement.
- **A requirement that is gone: none.** Both timers named in the docstring are the current ticket lanes (the
  timer chain above), and the Maturation Pipeline did not retire them.

## Fixes and tests

No code changed, so this read needs no fresh read.
`python3 src/RimMandrake/rimflow/selftest_check_once.py`: exit 0 (11.75 s real) before the read. It was not run
again after the read because nothing changed.

## NOT READ

- The live Desktop store's size and the rate of new entries per day: COULD NOT LOOK on this Mac.
- `check_reads_hook/sitecustomize.py` was read only at the `sig` lines; it is a separate queue entry.
- The timers' real beat times on their own machine were not measured. The wall times above come from this Mac
  under the load of other workers.
