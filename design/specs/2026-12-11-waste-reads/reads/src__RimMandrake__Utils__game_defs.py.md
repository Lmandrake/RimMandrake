# Whole waste read: game_defs.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 96.
Read all 331 lines (17,059 bytes in the queue record) at origin/main `19e24fe70c5143123879ae4670931c5428661cb6` on
2026-12-16 between 08:05 and 08:20 PST, on the Work Desktop (macOS), by detached waste worker w8. Source SHA256:
`539f959b2b03871711f690ba2523d23ff5f77b85e454fa15736ce2c71728020a`; newest source commit `ee6c8e11340d40ab7edddd644d38419291c78e85`.

## Before the read

`git pull --rebase` succeeded on the second try (the first try failed with a GitHub connection reset). The file exists.
No `reads/` report covers it. The last review record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:283`,
2026-12-04. No clean record dated after 2026-12-11 names the file. The flag remains debt.
This historical waste read neither clears the flag nor declares the component CLEAN.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
`ticket_preflight.py` → `game_defs.py`. `ticket_preflight._game()` keeps one `game_defs.default()` for each process, and
`_def_checks` calls `ask(type, name)` without `reuse_source`. It does this for each type of each `def:` declaration in the dump.
`ticket_preflight` then reads only whether the verdict is `CUT`. Other callers: `stage_check.Check` (reuse_source=True, answers
cached), `scene_names` (reuse_source=True), and `cherrypick_build` (`census`, `defined`, `index`; a hand-run command, not a timer).
Enabled timers were not measured: this Mac has no systemd.

## Measured findings

All timings are from this Mac's clone, with the real SHIP cut list, the def index and `src/`.

- **The source walk is repeated in a CUT-only question. Wasteful, listed (the fix is in the caller, outside this file).**
  `read_ours(src)` took 2.10 s here. It walks 1,682 directories and parses 2,944 Defs/Patches XML files, and it yields
  9,536 defNames and 136 packageIds. The walk alone is 0.31 s, so XML parsing is most of the cost. When `reuse_source`
  is False, `ask()` clears `_ours` for every non-CUT answer, and `defined()` then walks the source again. Five sample asks
  (one CUT, four IN_GAME) made 4 walks in 4.32 s. The five live items with a `def:` line made 1 to 2 walks each,
  0.7 to 3.2 s per item. With `reuse_source=True` they made 0 walks after the first, in 0.0 s. `ticket_preflight` reads only
  `verdict == "CUT"`, and `defined()` never decides that verdict, so each walk on that path is spent work whose result is
  thrown away. The fix is local to `ticket_preflight.py`: pass `reuse_source=True`, or ask `cuts().cut()` directly.
  That changes a file outside this read's one-file scope, and ticket_preflight's own whole read (position 20) is already
  published. So it is listed here, not fixed. The cost is paid once for each `def:` type at each helper launch preflight,
  and only on launches whose item declares a `def:` line. The launch count each day was NOT MEASURED.
- **A bare `ask()` re-reads the source by design. Polish, no change.** The docstring and `t_source_is_read_again_on_the_next_call`
  state this promise: a single question sees a def added to the source since the last one (the flag of 2026-12-04).
  Keeping the promise is correct. The waste above comes from the caller's choice, not from this file.

## Checked and found no finding

- `census()` read the 583 SHIP cut keys in 1.75 s, with 594 `defined` calls, 0 orphans and 0 unmeasured. It walks the source once
  (`_ours` is cleared once, at the start). `uncovered()` was called 0 times, because every key resolved before that branch.
  On a run with a gap, `uncovered()` would be computed again on each ABSENT-bound key. That is a set difference over ~136 ids
  and was not measured as material.
- Dead code: `VERDICTS` is referenced only in a docstring, and nothing else checks its value. It is a 1-line declaration that
  documents the verdict set, not a dead path; polish only. `read_full_list` has 0 callers outside this file, but it is used
  by `full()`. `long_path` has 2 importers.
- Two deciders: `ticket_preflight` uses `defindex` for presence and `game_defs` only for the cut. This split is documented
  in `ticket_preflight` and is not a second decider of the same fact.
- Unbounded growth: no state is written; the caches live only for the process.

## Tests

`python3 src/RimMandrake/Utils/selftest_game_defs.py`: PASS, 49 checks, 0 failures, on unchanged origin/main. No code changed, so
no after-run was needed.

## NOT READ

The `def_index_build.py` and `cherrypicker.py` internals (other queue positions), the Windows python.exe cost over the WSL
share (the docstring says about 25 s for each walk; COULD NOT LOOK from this Mac), live timer cadence and the count of
helper launches each day (no systemd here; COULD NOT LOOK), and enabled-unit state.
