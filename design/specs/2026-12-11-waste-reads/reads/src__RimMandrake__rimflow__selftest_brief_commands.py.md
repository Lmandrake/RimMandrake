# Whole waste read: selftest_brief_commands.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 276.
Read all 240 lines (11,060 bytes) at origin/main `87a895648814938638dd36f5346697f44b08830a` on 2026-12-16
(about 11:00-11:20 PST) by detached waste worker w10 on the Work Desktop (macOS); the file was unchanged at
origin/main `dec59d316025daa14c8ac30738ae9c0a692c6f0d`. Source SHA256 read:
`89e05a3f09a83a07253a244bc03bf9beccb3b8bed7972221652c909f018097bd` (newest commit `2f5b8bb136`, 2026-11-23).
After the fix: `2f4937bf5de1b457b06ad2c5256894e02f4b225c4fd368aef8756068e94c6aa7` (248 lines, 11,231 bytes).

## Before the read

The older clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1252` (2026-12-03); no flag
names the file; no reads/ report or clean record after 2026-12-11 covers it. The adjacent report
`src__RimMandrake__rimflow__brief_commands.py.md` (position 124) covers the module under test, not this file.

## Recurring caller

No timer chain (queue.json `timer_chain: []`). The caller is the landing: `./publish` runs the test whenever a change
touches one of its seven declared inputs (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_brief_commands.py.json`:
brief_commands.py, detached_helper.py, cli.py, maturation.py, lessons.py, publish.py and the boundary page).
Those inputs had 650 commits from 2026-11-16 to 2026-12-16 (`git log --since=2026-11-16 --format=%h -- <inputs> | wc -l`),
so the test runs at about 20 landings a day. That is a landing path, so a waste finding here is significant.

## Measured finding

- **Wasteful work: the real-tool answer was rebuilt for every check. Fixed.** `got()` with no `parsers` calls
  `brief_commands.filled`, which builds the four real parsers (cli, maturation, publish, lessons) every time.
  One run made 23 real-tool `filled` calls and 5 `brief_message` calls, and each `brief_message` calls `filled`
  again and reads the item cards (`card_capture.item_cards`). Counted with a wrapper around both functions.
  cProfile of the old run: 2.61 s in total, of which `brief_message` took 1.40 s (5 calls) and `got` took 0.91 s (34 calls).
  The answer for fixed arguments cannot change inside one run, so `got()` with no arguments now keeps the
  first answer for the run. The two `brief_message` calls with identical arguments in
  `t_every_detached_launch_carries_the_lines` now share one result. Calls with `parsers=` still build a fresh answer
  every time, and `t_a_launch_never_fails_on_the_lines` still calls `brief_message` itself while `filled` is
  patched to raise. After the fix: 4 real-tool `filled` calls (1 from `got`, 3 inside `brief_message`) and 4 `brief_message` calls.
  User CPU fell from 0.67-0.68 s to 0.45-0.47 s (`/usr/bin/time -p`, three runs each). Wall time on this
  loaded machine ranged 3.6-9.7 s before and 1.6-4.1 s after. Other workers ran on the machine at the same time,
  so the wall-time numbers are noisy, and no saving per day is claimed.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_brief_commands.py`: `PASS: 0 failed`, 45 checks, rc 0, before and after.
This file is itself the selftest and has no selftest of its own. The deciding check was a call-count probe
(real-tool `filled` calls must be 4 or fewer). The probe loaded the file in place. It failed on the old file
(23 calls) and passed on the new file (4). The probe script stays in agent scratch storage and was not committed.

## Other categories and unknowns

No dead code, no second decider, no growth with no bound, and no gone requirement. The file writes nothing and
reads only parsers and the item cards. `FAILS` is a list owned by the run. `fake(n_other=120)` builds 120 flags for each of six
verbs. That is the declared point of `t_the_text_stays_short`, so it is not waste.
NOT READ: the time cost of the 3 remaining `brief_message` card reads (each one depends on the current card
store; kept because each check reads the launched message); whether `./publish` really ran this test at each of
the 650 commits (the input-match decision at each landing was not replayed); Linux timing (macOS only).
