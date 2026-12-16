# Whole waste read: finish.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 120.
I read all 275 lines (12,027 bytes) at origin/main `4f846acc93797b03e70a5f36b9804da85ceae70c` on 2026-12-16.
Source SHA256: `38a39669ae84f228e21cc4f1d520738fa29d8d84ca43edfa91d3919e60de6596`. Detached waste worker w1
did the read on the Work Desktop (macOS).

## Before the read

The file exists. Its newest commit is `a6867eef1c`. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1393` (2026-12-05), which is before the rule date. No
`reads/` report covered this file, so the read was still owed. The page is
`design/specs/2026-11-23-one-landing-command/boundary.md`.

## Recurring caller

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
`list_dispatch.py` → `finish.py`. `list_dispatch.py` does not import `finish.py`. The Work, Take and lane-cause
briefs (`list_dispatch.py:4993`, `:5072`, `:5323`) tell a launched worker to run it once per item close. That makes
this a landing path: one call per item closed through the Workshop line, not one per timer firing. The ledger
shards hold 5 close reasons in `finish.py`'s fixed form (`closed at <sha> (outcome check holds|no outcome check)`)
[measured: grep over `infrastructure/state/ledger/events/*.jsonl`]. So the recorded call rate is low.

## Measured cost of one run

- **Subprocess starts.** I drove a scripted runner through `finish.finish` with three paths and an outcome check:
  12 commands (3 `git ls-files`, 1 fetch, 2 merge-base, 1 publish, 1 log, 1 diff, 1 `list_effect check`, 1 note,
  1 close) [measured]. `git ls-files` runs only for a named path that does not exist on disk (a tracked deletion),
  so in an ordinary landing it runs once per deleted path, not once per path. The merge-base calls dedupe through
  `dict.fromkeys`. No loop starts a subprocess for each item where one call would answer for all.
- **Ledger replays.** The real path replays the ledger at most twice: once in `item_at(ROOT)` before landing, and
  once in `item_at(<check tree of origin/main>)` after landing. The local ledger has 119,024 events (63 MB of
  shards); one `read_clone`+`replay` takes 0.57 s + 0.77 s = 1.34 s [measured on this clone]. The second replay
  reads a different tree (the landed main, which another clone may have moved) on purpose, and its result decides
  the outcome check (page promise **the-outcome-check-stands-in-the-path**). The first replay refuses a held or
  closed item before any publish runs: a check that can refuse, placed before slow work. Both are wanted. Saving
  1.34 s per close at about 5 closes in the record is polish, not a Problem.
- **Check trees.** `check_landed` takes up to two `publish.full_head_tree` trees. It takes the second only when main
  moved past the published commit between landing and checking. Kept trees are reused (`publish.py:3094`), so this
  is the designed cost, not waste.

## Findings

- Wasteful work: none significant. The counts above.
- Growth with no bound: none. `finish.py` writes only through `./publish` and rimflow verbs; it appends no store of
  its own.
- Dead code: none found. Every function is reached from `finish`/`main`. Each CLI flag (`--live`, `--seat`,
  `--evidence`, `-m`) is named in the `list_dispatch.py` briefs or on the page. The `effect=` and `run=` parameters
  serve the offline selftest (`selftest_finish.py:54`, `:144`), as the page's ACCEPTS states.
- Two deciders of one fact: none found. Landing proof is delegated to `./publish`'s receipt plus git ancestry. Item
  state comes from `model.replay`. The ledger-subject match calls `ledger_landing.subject`, not a copy of it.
- Requirement that is gone: none found. `RACE` matches the door's current refusal words, and the page's LIMITS
  section names the evidence for the retry bound (26 lost races).

Fixes: none.

## Tests

`python3 src/RimMandrake/Utils/selftest_finish.py`: `PASS 9/9 finish promises` (1.47 s). Code unchanged, so there
is no after-run.

## NOT READ

- I did not run a real `finish.py` close, a real `./publish` or `full_head_tree`. Their wall time per close on the
  Mac or on SteveDesktop is COULD NOT LOOK (no item was mine to close).
- I did not measure the live timer firing rate of `rm-clone-return.timer` (systemd is not on macOS). That rate does
  not change this verdict, because `finish.py` runs per worker close, not per firing.
- I did not read `list_effect.py`, `publish.py` or `cli.py close` whole here. They have their own queue entries.
