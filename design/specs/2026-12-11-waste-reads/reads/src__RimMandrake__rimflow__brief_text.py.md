# Whole waste read: brief_text.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 153.
Read all 153 lines (7,126 bytes) at origin/main `79ae03361e5c69b0d95763fb32db8e0c609c32dd` on 2026-12-16 by detached
waste worker w7 on the Work Desktop (macOS). Source SHA256 read: `82595e3f55d91da604405e16095cdf20392df5582b344ba245c81181fcaa699f`;
after the repair: `600cbff6fb81b27ef88fd14ddc34831d6240eb26f89d507eb26e90bef785d1b9` (204 lines).

## Before the read

The older clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1219` (2026-12-03). The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:251` (2026-12-03, main-guard equality) stays debt; this read
neither clears it nor declares the file CLEAN. No reads/ report or later clean record covered the file.

## Recurring callers

- `rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`) → `maturation_dispatch._tick` → `judge_calibration_watch.tick`
  → `readings` → `refusal_contract.brief_hash` → `rule_bytes`, inside `tick_scope.scope(kept_dir=sdir()/kept)`.
  Also `maturation_dispatch.look_cal_key` and the calibrate pass (`brief_hash` at lines 4239 and 4465).
- The queue's static chain: `rm-clone-return.timer` (hourly) → `detached_helper.py` → `guiding_prose.py` →
  `refusal_contract.py` → this file.

## Findings

- **Each 60 s tick made the same seven answers again, wasteful, fixed.** The registry (17 families, 12 distinct
  briefs) names seven `.py` brief entries (1,217,882 bytes, `maturation.py` 626 KB and `judge_beside.py` 365 KB the
  largest). The 2026-12-11 tick-scope repair keeps `rule_bytes` only within one tick, so every tick parsed, walked
  and tokenized all seven again. Measured here (`cProfile`, `time.perf_counter`, python 3.12):
  `_rule_bytes` over the seven took 0.63–0.80 s per pass, 545,043 `ast.walk` steps;
  `brief_hash` over the 12 briefs took 0.610 s (min of 3) with no store and 0.002 s with a warm store.
  `judge_calibration_watch.readings()` in a tick scope fell from 4.27–5.63 s (7 makes) to 2.06–2.24 s (0 makes on
  ticks 2–4); the rest is the free-check subprocess, not this file. Repair: `rule_bytes` keeps each answer in
  `<kept_dir>/brief_text.pickle`, one slot per (path, roots), served only while the file's sha256, this module's
  source and `sys.version` are those it was made from. Outside a scope that keeps values nothing changes. Store size
  with the live registry: 613,372 bytes; one load 0.1 ms. The answer bytes are unchanged (same function makes them).
  Test `t_a_brief_file_is_made_once_across_ticks` (promise added to
  `design/specs/2026-11-24-brief-text-hash/boundary.md`): FAIL on origin/main (two makes in two ticks), PASS after.
- **Three whole AST walks per make, polish.** `_reads_docstrings` walks the tree twice, `_docstring_lines`
  once more (0.087 s + 0.038 s of `maturation.py`'s 0.19 s make). After the repair these run only when a brief file
  changes, so this is off the timer path. Listed, not fixed.
- **Kept slots for a brief entry that leaves the registry are not removed, polish.** The store has one slot per entry
  ever hashed; growth is bounded by the number of distinct brief entries (seven today), not by ticks. Listed.

No dead code, second decider or retired requirement met the evidence bar: every function has a caller in this file or
in `refusal_contract.py`; `reached_lines` is the single decider of reached statements (search `reached_lines|_binds`
over `src/`, one caller).

## Tests

Before (origin/main source): `selftest_brief_text.py` ALL PASS; `selftest_judge_authority.py` 0 failures;
`selftest_tick_reads.py` OK; with the new check added, origin/main's `brief_text.py` gives 2 FAIL.
After: `selftest_brief_text.py` ALL PASS (25 checks), `selftest_judge_authority.py` 0 failures,
`selftest_tick_reads.py` OK, `selftest_visit_delta_rerun.py` PASS.

## NOT READ

Times on Archmagi or SteveDesktop, where the dispatch tick runs: COULD NOT LOOK (measured on the Work Desktop only).
Whether `rm-maturation-dispatch.timer` is enabled there and how often each tick reaches `judge_calibration_watch.tick`:
not measured. The across-tick store was exercised only with a temporary `kept_dir`, not in a live tick.
