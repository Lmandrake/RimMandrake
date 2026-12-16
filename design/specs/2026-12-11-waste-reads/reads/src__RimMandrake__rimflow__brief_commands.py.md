# Whole waste read: brief_commands.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 124.
Read all 242 lines (11,000 bytes) at origin/main `8dba90f29ed02006bab6c690122e6c7fa6dda6e7` on
2026-12-16 (08:40-08:50 PST) by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`693ce98daea721b62e21f326f1507c4d244aa91f0efcf24ca3868ebed85485f2`; the source's newest commit is
`3b3d64f3a213ee616903f16f7a590e760942a000`; it was unchanged at origin/main `df878442a0b9fb2c469d2001224b4ffee2b0d787`.

## Before the read

The older clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1218` (2026-12-03); no flag
names the file, and no reads/ report or clean record after 2026-12-11 covers it.

## Recurring caller

One caller: `detached_helper.command_lines` (`src/RimMandrake/rimflow/detached_helper.py:2420`), called once by
`brief_message` (line 2507), which runs once per detached brief launch (line 2897). The queue's timer chain
runs from `rm-clone-return.timer` through `detached_helper.py`; that timer's service runs `detached_helper.py return --all`,
which imports the module chain but reaches `brief_message` only on a launch. So the cost is paid once per
detached launch, not per timer firing. The module is not imported at the top of `detached_helper.py`
(the import is inside `command_lines`), so a timer firing that does not launch pays nothing for it.

## Measurements (macOS, this clone)

- Whole CLI run (`python3 src/RimMandrake/rimflow/brief_commands.py X_ITEM`), `/usr/bin/time -l`, three runs:
  0.18, 0.20, 0.23 s real; 39.5-40.0 MB maximum resident set. Exit 0, empty `could_not_look`.
- Of that, building the four parsers: rimflow `cli.build_parser` 74.9 ms, `maturation.build_parser` 94.9 ms,
  publish 13.1 ms, lessons 1.3 ms (first call each; dominated by importing `cli` 93 ms and `maturation` 86 ms
  cumulative per `python3 -X importtime`).
- `filled` with the parsers already built: 2.8 ms; `_render` ran once (level 2 fitted: 8,426 chars under
  `MAX_CHARS` 12,000); `_help` ran 102 times.
- Each parser is built once per `filled` call; each store is read zero times (the module reads no file or store and
  starts no subprocess).

## Findings

- **Repeated `_help` calls, wasteful, polish.** `_also` calls `_help(a)` up to twice per flag for the condition and once
  more for the value (4 call sites), 102 calls per launch. The whole render costs 2.8 ms of a 200 ms launch,
  so the repeated calls are not significant. Listed, not fixed.
- **Parser imports, wasteful, not a finding.** The 170 ms of `cli`/`maturation` imports are the module's purpose
  (the lines come from each tool's own parser so they cannot drift); one build per launch is the minimum.
- Dead code: none. Each helper (`_blank` 5 uses, `_word` 4, `_flag_takes_value` 5, `_verb_parser` 2) has call sites; every
  `SPEC` tool is in `TOOLS`; `parsers=` is used by `selftest_brief_commands.py:97`; `main` is the documented CLI.
- Duplicate decider: `OWNER_FLAGS` lists the three owner flags here; no second list of them was found in
  `src/RimMandrake` outside selftests (grep). Spend wording is decided by `spend_talk.is_spend`, called, not copied.
  The extra `"weighted" in h.lower()` test in `_help` widens, not repeats, that decider. None.
- Unbounded growth: none; the module writes nothing.
- Stale requirement: none found; the four tools and their verbs are live parsers (each built without error above).

No significant finding: no code changed.

## Tests

`python3 src/RimMandrake/rimflow/selftest_brief_commands.py`: rc 0, `PASS: 0 failed` (before; no code change, so
no after run).

## NOT READ

- The launch path on SteveDesktop's Linux dispatch clone (the real caller): not measured; macOS timings only.
- How many detached launches happen per day: not measured, so no daily cost is claimed.
- `selftest_brief_commands.py` is its own queue entry (position 276) and was not read for waste here.
