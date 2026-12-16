# Whole waste read: defdump_db_tick.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 141.
Read all 225 lines (8,911 bytes) at origin/main `da3d5308ee4ecee030b2fa4fcfc4318ccc4d9dbe` on
2026-12-16, by detached waste worker w3 on the Work Desktop (macOS). Source SHA256:
`0333b6c6ffae10c521ededbad698870ec4a516193abf8c9d61b51ad56391e3bc`. The source's newest commit is
`eb3145a4283c7e904b3f5ec1ed883bbf623e5522`.

## Before the read

The newest clean record of this file is `infrastructure/state/code_review/BENCH.jsonl`, dated 2026-11-28
(the fresh read of `eb3145a428`); the queue's old read is `OUTSIDE_REVIEWER.jsonl:1193`, 2026-12-03. No
reads/ report or clean record dated after 2026-12-11 covers this file, so the read was owed. The 2026-11-27
flag was unflagged on 2026-11-28 (test gap, not instability). The selftest's own flag
(`flags/OUTSIDE_REVIEWER.jsonl:18`) belongs to queue position 305 and is not cleared here.

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-defdump-db.timer` (every 30 min, `OnBootSec=8min`) runs
`rm-defdump-db.service`, which runs `defdump_db_tick.py tick` from the dispatch clone. The search over
`src/`, `infrastructure/` and `design/` found no other code caller. `check` and `show` are reached only by hand and by
the page (`design/specs/2026-11-26-defdump-db-tick/boundary.md`, promise check-tells-the-cases-apart). No
deadman or ops-watch row calls `check`; this read does not judge whether one should.

## Measurements

These were taken on the Mac against fake captures in a temp root (the selftest's `capture()` helper). The real
`measure build` was used, from `MEASURE_SKILL_HOME=~/dev/MandrakeWorkflows/skills/measuring-large-artifacts`.

- A tick on a current db, with 30 captures present: **6.5 ms**, 5 `os.listdir` calls, 2 file opens, no subprocess.
  The tick's `newest_capture` lists the captures once, and DumpDB's currency check lists them twice more (at open
  and in `.stale`). Three listings of one small directory every 30 min is not significant.
- `check` on the same root: 1.3 ms, 5 listings, 2 opens.
- The module import: `doorbell` 8.6 ms is the largest import (`python3 -X importtime ... show`).
- First tick (absent db, 30 captures): 0.18 s including one `measure build` subprocess.
- `reading.json` is overwritten in place each tick (temp file and `os.replace`), so it cannot grow. Nothing is
  appended.

## Findings

- **Two deciders of "the newest capture", duplicate-decider, listed (not fixed).** `newest_capture` in this file
  (line 66) counts a capture only when it has `manifest.json`. `split_capture_layout` in the measure skill
  (`measure/dumpdb.py:1957`), which DumpDB's `_staleness` and `measure build` use, counts any directory with a
  capture-id name. The two give different answers for a capture directory that has no `manifest.json` yet (a
  capture being written, or a crashed write). Reproduced: with one built capture and a newer empty capture
  directory, each of 3 ticks ran `measure build` (3 builds, about 0.06 s each, each exiting 1 with
  `FileNotFoundError`) and wrote `build_failed`. While the capture is younger than the grace, `check` reads 0
  (`stale ... grace 7200 s`). After that, `check` reads 1 and names it. Cost on the timer path: one failed subprocess
  per 30 min while such a directory exists. The cost is small, and `check` reports the fault, so the waste is not
  significant. The fix is that both use one rule. That fix changes what the tick and `check` read, and the second
  decider lives in another repo (MandrakeWorkflows), so the fix is not small under this read's rules.
  Under the page, a crashed capture write is a rare failure (polish, `not handled:` a capture directory with no
  manifest makes every tick fail its build until the capture is pruned or completed).
- Wasteful work: none significant (measured above).
- Growth with no bound: none (`reading.json` is overwritten).
- Dead code: none. Each function and each of the three subcommands is reached by the timer, by the page or by the
  selftest. `capture_age_s`'s `now` argument is passed by `check`.
- Stale requirement: none found. The `RM_DEFDUMP_DB_DIR` override is used by the selftest.

## Tests

`python3 src/RimMandrake/Utils/selftest_defdump_db_tick.py` exits 2 (UNMEASURED, skill not found) on this Mac
without `MEASURE_SKILL_HOME`. `~/.claude/skills/` has no `measuring-large-artifacts` link on this machine. The exit 2
is the selftest naming that it could not look, not a failure. With `MEASURE_SKILL_HOME` set, it passed **6 of 6**.
No code changed, so before and after are the same run.

## NOT READ

- Live sizes: the size of the live dump root, the capture count on it, and the build time of a real capture.
  The service comment records 68.7 s and 173 MB peak on 2026-11-26. This Mac has no live dump and no systemd, so the
  live cost is COULD NOT LOOK.
- Whether the timer is enabled and firing on the game machine: COULD NOT LOOK (no systemd here).
- The measure skill's `build` and `DumpDB` internals beyond the currency path: outside this file.
