# Whole waste read: spend_talk.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 183.
Read all 55 lines at origin/main `220e3746e655a3f4e902104013a4555f5c715547` on 2026-12-16 (about 09:29 PST, Work Desktop, detached worker w1).
Source SHA256: `98fdeb17ff7bde204ea77759b7e419013aea33042ba7c4483ef013b1fe5e99b1`. Newest source commit:
`ec49db3c3a` (2026-11-19). Newest clean record: `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, 2026-12-02
(before 2026-12-11, so this read was owed). No reads/ report covered the file before this one.

## Callers

The module has no timer of its own. These pipeline paths call it:
- **Launch and run-end paths:** `detached_helper.py` (the run-end item note, lines 4121-4123; the left-open filing, lines 3372-3388),
  `left_open_continue.py` (204, 254), `run_alive.py` (93), `item_packet.py::clean` (64-70),
  `brief_commands.py::_help/_also` (150-169), `card_capture.py` (339).
- **Hand tool:** `src/RimMandrake/Utils/finish.py` (59, 210).

## Measured findings

- **Cost per call, not significant.** `strip` on the whole repo `CLAUDE.md` (38,253 bytes, 447 sentences) took
  3.24 ms mean over 20 runs (macOS, python3, `timeit`). One `SPEND.search` runs per sentence, plus one `NEEDS` scan
  per spend sentence. Briefs and run tails are smaller than this input, and these paths run once per launch or run end.
  At that pace the cost is negligible. Listed, not fixed.
- **Double scan in `item_packet.clean`, polish.** `clean` calls `is_spend(line)` and then `strip(line)`, so each spend
  line is scanned twice. Only lines that state spend take the second scan, and at the measured cost per sentence this
  costs microseconds. The caller is `item_packet.py`, not this file. Polish.
- **Dead code, duplicate deciders, retired requirements: none found.** Every name the module defines (`SPEND`,
  `NEEDS`, `_SPLIT`, `is_spend`, `strip`) has a caller. The no-spend rule (owner 2026-11-16) still stands in
  `CLAUDE.md` §No launched agent is told its spend. `item_packet._PRICED` and the `"weighted"` test in `brief_commands._help`
  add to the `SPEND` patterns. They do not repeat them: each catches a form that `SPEND` lets through.
- **Growth with no bound: none.** The module keeps no state, has no store and has no loop over a store.

## Tests

Before (no code changed, so there is no after): `selftest_card_brief_spend.py` PASS (0 failed),
`selftest_item_packet.py` PASS (0 failed), `selftest_brief_new.py` ALL PASS (4). Run from `src/RimMandrake/rimflow`.

## NOT READ

- The callers' own waste: read only at their call sites.
- How often the launch and run-end paths fire on the live Linux fleet: COULD NOT LOOK from macOS (no systemd here).
  The measured cost per call holds whatever the rate is.
- The completeness of the regex (spend talk it misses): this read is for waste, not for correctness.
