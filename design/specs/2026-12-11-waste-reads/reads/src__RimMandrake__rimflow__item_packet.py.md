# Whole waste read: item_packet.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 80.
Read all 440 lines (21,358 bytes) at origin/main `91ed770e5655108fa5b6981e3120a0af4cc97507` on
2026-12-16, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`a76827f2a0bab4756c69833bc06d8f3a92777f11f9d51b6043626c68e9a7b485`.

## Before the read

`git pull --rebase` left the clone level with origin/main. The newest review record of the file is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:12` (2026-11-24); no clean record and no `reads/` report
dated after 2026-12-11 covers it, so the read was owed. The flag remains debt; this read neither clears it nor
declares the component CLEAN.

## Recurring caller

The queue's static timer chain (`rm-clone-return.timer` -> `detached_helper.py return --all` -> this file) is
not a caller: `return_clone` and `return_all` make no call to `item_history`, `mark_fresh`, `brief_message` or
`item_packet` [measured: 0 matches in each function body]. The real recurring callers are on the launch path:
`detached_helper._launch_locked` calls `mark_fresh` (`role_of`) and then `brief_message` -> `item_history` ->
`gather` + `packet` once per detached launch that is not a fresh-start role; `left_open_continue.py` calls
`role_of` per continuation. Launches come from the dispatchers' timers, so every finding below is on a launch path.
Launch cadence was not measured (no systemd on this Mac): per-day totals are NOT READ.

## Findings, each measured on this clone's ledger (118,949 events, 13,484 items, 975 open)

- **Whole-ledger read and fold for one item, wasteful, listed.** `gather` reads every shard (`model.read_clone`)
  and folds the whole ledger (`model.replay`) to show one item. One `gather` of this ticket took 3.43 s wall;
  separately, `read_clone` 0.43 s and `replay` 0.79 s; each of the three largest-history items took 2.5-2.6 s.
  `ledger_index.share()` does not help a single launch: 8.69 s on the first call (it builds the kept state),
  2.16 s on the second. The launch itself makes no other fold [measured: the only `replay` in
  `detached_helper.py` is outside `_launch_locked`], so there is no fold to share. A per-item read would need a
  second interpretation of the fold (state, runs, outstanding criteria and `caused_by` links come from other
  events), which `model.replay`'s docstring names as the source of an earlier defect. Not small: listed.
- **Commit search over all history, wasteful, listed.** `commits()` runs `git log --grep` over all 89,034
  commits: 1.04 s, 102 matching lines for this ticket. A `--max-count` would make `commits_more` (the count of
  older commits the packet promises to name) wrong, so the fix changes what the packet says. Listed.
- **Kept parts exceed the budget, rot of the LIMIT, listed.** `BUDGET_CHARS = 12000` guards per-turn rereads,
  yet 30 of 975 open items render over it, by 198,570 characters in total; the largest is 42,793 characters
  (`RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE`, 32 of its 43 notes decisive). Of the excess text,
  247,837 characters are kept notes and 106,469 are runs: `RIVER_STEAM_ANIMATION_1` carries 204 runs, all
  non-pass, in 35,678 characters. The page's promise `decisive-notes-are-kept` keeps every non-pass run and every
  decisive note whatever the budget, so a fix changes a promise. Not small: listed for the page's owner.
- **The LEFT OUT line grows the packet it trims, wasteful, listed.** Notes are named as ranges, but each
  dropped commit, run and linked item, and each line that lost a cost sentence, is named one by one. Across the
  30 over-budget items the LEFT OUT lines total 24,669 characters; one item's line is 11,467 characters (578
  parts). Grouping them changes the rendered text that the page's `holds-the-item` and the redaction count
  promise; listed rather than fixed.
- **Polish.** `level()` calls `git rev-parse --git-path FETCH_HEAD` (13 ms) where `.git/FETCH_HEAD` would do
  for a non-worktree clone; `text_of` re-cleans title and state on each render (2 renders measured).
  `clean()` ran 6,830 times for a 2,271-note item; `packet` took 0.32 s there and 0.004 s for this ticket.

No dead code, duplicate decider or retired requirement met the evidence bar: `GITLOG` and `SHOW` are used in
rendered text, every `BOOKKEEPING` and `STAMPS` name is read, and `role_of` is the one decider of the
fresh-start role (`detached_helper` and `left_open_continue` both call it).

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_item_packet.py`: PASS, 0 failed, on origin/main
`91ed770e56`.

## NOT READ

Launch cadence and so the daily cost of the 3.4 s per launch (no systemd here: COULD NOT LOOK). The packet's
tokens per run turn were inferred from characters, not measured on a model. `selftest_item_packet.py` is its
own queue entry (position 205) and was not read here. Behaviour inside `model.replay` and `spend_talk` was not
read.
