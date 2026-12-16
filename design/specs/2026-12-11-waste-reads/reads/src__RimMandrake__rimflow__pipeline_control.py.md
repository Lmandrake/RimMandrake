# Whole waste read: pipeline_control.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 32.
Read all 1,030 lines (45,608 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 between 07:00 and 07:20 PST, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256:
`70e8efc3ea9e4e1e8d81dd78c6b6e6d4cf68f352022fc221d47adc744aa997d8`. The source's newest commit is
`3d0e6d1bbe80ac78ac1cef953cdd10647161035f`.

## Before the read

`git pull --rebase` succeeded; the source matched origin/main. No `reads/` report covered this file. The newest clean
record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3832` (2026-12-08), before the rule date. The later
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:575` (2026-12-08) remains debt; this historical waste read
neither clears the flag nor declares the component CLEAN.

## Recurring callers

The module is a library of the control store's consumable accounts plus the `pipe set|add|reset|limit|undo` verbs
(`control.py main` hands these to `PC.main`). The recurring paths that reach it:

- `rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`) runs `maturation_dispatch.py tick --apply`. Each tick reads
  `PC.used`/`PC.limit` for every consumable a decision touches (blind and in-game visit counts, stage spend, launch
  tries, steward and fixer runs, chain runs; callers in `maturation_dispatch.py`, `maturation_autonomy.py`,
  `maturation.py`, `coverage_judge.py`, `spend_lines.py`, `refusal_contract.py`, `testpilot_route.py`), and calls
  `PC.state()` then `PC.off(...)` once per launch row (`maturation_dispatch.py:11179-11182`).
- The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py` → `control.py` → this file) reaches the module
  by import only; `control.py` imports it for `import_live` (opening balances), `show <Mod>` (the consumable census)
  and the count verbs.
- `control.py show <Mod>` calls `PC.do_show(PC.Ctx(), m)`; `run_end_wake.py` runs `control.py show` with no mod, which
  does not enter `do_show`.

## Measured findings

Measurements ran on a control store restored from `infrastructure/state/control/acts.jsonl` (1,204 acts, 16 live
switch rows) with an empty pipe-control and dispatch directory, by counting calls through wrappers.

- **One store read per `off()` call, wasteful, listed (not significant).** `off()` opens the SQLite store and reads every
  live switch row on each call: 1.0 store read per call, 3.05 ms per call (100 calls). The tick calls it once per
  launch row; launches per tick are bounded by the count of advancing mods (12 in this store's census). At the
  measured cost this is under 40 ms per tick. The tick also passes `st=PC.state()`, which `off()` ignores (its
  docstring says so): the `PC.state()` call at `maturation_dispatch.py:11179` folds the old journal for nothing
  (0.007 ms per call with no journal; its cost on the live dispatch folder is COULD NOT LOOK on this Mac, which has
  no `/home/mandrake/rm` dispatch state). The fix lies in the caller, not in this file; polish there.
- **`do_show` re-reads the store and the stage record per consumable, wasteful, listed (not on a timer path).**
  One `do_show(ctx, mod)` made 63 store reads and 21 consumable measurements for 16 consumables, and called
  `maturation.load` 12 times for one mod; the whole board (12 mods) made 153 `maturation.load` calls in 9.62 s.
  Causes: `reading()` calls `used()` twice and `limit()` once (three store opens each), the `mark` line in
  `do_show` re-runs each measure to get its default limit, and `Ctx.stage`/`Ctx.version` are not cached while
  `Ctx.facts` and `Ctx.coverage` are. Its only callers are `pipe show` typed by a person and `control.py show <Mod>`
  typed by a person; no timer, landing, launch or store loop reaches `do_show` (searched `src/` and
  `infrastructure/` for `do_show`, `PC.Ctx(` and `control.py show <Mod>` invocations). By the method this is polish.
- **Dead code, listed.** `queue_order()` and `off_mods()` have zero callers outside this file (grep over `src/`,
  `skills/`, `design/specs/`, `infrastructure/agents/`); `isolated()` is reached only by `queue_order()`. The
  `st=` arguments of `used`, `limit`, `off`, `off_mods` are documented as "accepted for old callers and not read";
  one caller still passes one (`maturation_dispatch.py:11182`). The queue verb and its readers moved to
  `control.py` (slice 3); the module docstring still lists `queue_order` and `pipe queue`. The outside review of
  2026-12-01 (`design/specs/2026-11-29-one-control-store/review_2026-12-01_dispositions.md:34`) already judged
  `queue_order()` unused and ruled its removal fails test 1; this read adds `off_mods()` and `isolated()` to the
  same list. Not deleted here: the old journal still backs `pipe undo pc_...` and `pipe log`'s queue lines, and
  `selftest_pipeline_control.py` exercises the journal fold, so a deletion is a design change of the store's
  retirement, not a local fix.
- **Stale requirement, listed.** The pc_ journal (`control.jsonl`, `act`, `fold`, `state`, `journal`, `_CACHE`)
  now carries only the queue section, which `control.py` superseded with its SQLite `queue` table
  (`control.py:2515`, "the queue (slice 3)"). Live use of the old journal on the dispatch host: COULD NOT LOOK (no
  dispatch state folder on this Mac). The repo's records hold 0 `pc_` act ids (grep of `infrastructure/state`).
  Retiring the journal changes what `pipe undo` and `pipe log` read, so it is not a small fix.

No unbounded-growth finding: the journal is appended only by `pipe undo pc_...` and the selftest. No duplicate
decider met the evidence bar: `off()` checks the control layer before the owner layer while `control.blocking()`
orders owner first; both block, and the outside review recorded this as a wording difference, not a different
answer.

## Fixes and tests

No code changed. Selftests on unchanged origin/main, all green:
`python3 src/RimMandrake/rimflow/selftest_pipeline_control.py` (PASS, 0 failures),
`python3 src/RimMandrake/rimflow/selftest_steering_rest.py` (OK),
`python3 src/RimMandrake/rimflow/selftest_coverage_signoff.py` (PASS, 0 failures).
No fresh read is owed.

## NOT READ

The live dispatch host's `control.jsonl` size and the tick's real count of `off()` calls per firing were not
measured (COULD NOT LOOK on the Mac: no `/home/mandrake/rm` dispatch tree, no systemd). The callers' own waste was
read only at the call sites named above. `maturation.py`, `coverage_judge.py` and `control.py` were not re-read.
