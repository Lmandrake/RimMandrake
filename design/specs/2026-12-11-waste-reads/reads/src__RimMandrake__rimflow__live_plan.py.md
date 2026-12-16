# Whole waste read: live_plan.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 106.
Read all 326 lines (15,517 bytes) at origin/main `6f16b51568f9e709d66fec0795db9f530305519e` on
2026-12-16 by detached waste worker w7 on the Work Desktop (macOS). Source SHA256 before the repair:
`dab930f81a8305e502ee65fd775845b17ae824c5f5d66beceeb802198b8d37e1`; after:
`552bc02a5d08177591b547e26e25a506bacb773a272fa6d71d1e278daef6386c`.

## Before the read

The file exists; its newest commit was `86e20b3c09`. The newest review records are the clean record
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-06, of the file's pipeline_files glob) and the flag
`infrastructure/state/code_review/flags/BENCH.jsonl:264` (2026-12-03). No read report or clean record dated after
2026-12-11 covered the file, so the read was owed. The old flag stays as debt; this read does not clear it.

## Recurring callers

- `report_cards._live_gate` calls `live_plan.read` once per gate read; the queue's static timer chain is
  `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `report_cards.py` → `live_plan.py`.
  `report_cards.live_gate` is also called by `range_live.py` (rehearse, plant-fire and the other verbs), by
  `maturation.py live-row` (through `acceptance_gate`) and by `report_cards.py live-gate`.
- `maturation_autonomy._live_plan_owed` calls `live_plan.read` on the maturation tick, only for a row whose stage
  exit reads met and whose next stage is `in_game`.
- `range_live.py` and `sitting_step.py` call only the pure `parse`.
- Enabled timers and firing rates were not measured (macOS: no systemd here). COULD NOT LOOK.

## Measured findings

- **The page read twice in one `read()`, wasteful, fixed.** `read` opened `version/live_plan.md` in text mode for the
  parse, then `landed` opened the same file again in binary mode to compare its bytes with origin/main's. Measured by
  counting `open` calls on all 10 real plans in the repo (DirectSun, ExplosiveKnockback, FlowWorks, GimmeSomeSlack,
  Graffiti, Ignition, LeaningScrub, Pyrelands, UtilityCreatures, WreckedMachines): 2 page opens per `read` before,
  1 after (4 file opens → 3 in total per `read`). `read` now reads the bytes once, decodes them as a text-mode open
  does (UTF-8, universal newlines), and passes the bytes to `landed(root, mod, mine)`; `landed` called with no bytes
  reads the file as before. The saving is one small file read per gate read, a minor cost, but the fix stays in the file.
  Test: `t_read_opens_the_page_once` in `selftest_live_plan_gate.py` failed on the old code (`page_opens: 2`) and passes
  on the new (1). The same test covers a CRLF page, which still reads OK.
  Output identity: the full `read()` result of the 10 real plans and of an absent mod was dumped as JSON before and
  after; the dumps were byte-identical (`cmp`).

## Listed, not fixed

- **Three git subprocesses per `read`** (`rev-parse`, `ls-tree`, `show`): measured 3 per call, about 63 ms mean
  for the three over 20 runs on this machine. `git cat-file` or one `show` with a ref could answer in fewer calls, but the
  three calls separate "origin/main absent", "page not in origin/main's tree" and "tree unreadable", which the promise
  `a-plan-is-landed-only-on-origin` tests (r3, r4, r5). Fewer calls would change what the check reads on the failure
  paths, so it is not a small fix. Listed as polish, not significant: one gate read costs about 63 ms.
- **`_json` called from `report_cards.fast_add_check`** reads the test table, and `read` reads it again in the same
  `_live_gate` call: 2 whole reads of `test_table.json` per non-fast-add gate read (counted in the source). The fix needs a
  change across two files (report_cards would pass the table in), so it is not this read's to make; the tables are small.
  Listed.

## Other categories

- Unbounded growth: none. The module writes only the draft page, once, and never appends.
- Dead code: none found. Every public name (`rel_path`, `path_to_pass`, `parse`, `check`, `landed`, `read`, `draft_text`,
  `_json`, `TABLE`, `OK`, `REFUSED`, `CNL`, `PLAN`) has a caller in `src/` (grep over `--include=*.py`).
- Two deciders of one fact: none found. `report_cards.live_card_gate` reads `live_plan.read`'s state rather than
  deciding landedness itself.
- Stale requirement: none found. The owner's 2026-12-03 order the module serves still stands in `CLAUDE.md`
  §The test is built with the item.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_live_plan_gate.py` 0 of 16 failed;
`python3 src/RimMandrake/rimflow/selftest_report_cards.py` PASS: 0 failed.
After: `selftest_live_plan_gate.py` 0 of 17 failed (the new test included); `selftest_report_cards.py` PASS: 0 failed.

## NOT READ

The callers' code beyond their calls into this module. Real firing rates of the timers and the tick (macOS: COULD NOT
LOOK). Whether the 10 plans are the full set on other clones. No daily saving is claimed.
