# Whole waste read: card_capture.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 73.
Read all 550 lines (23,654 bytes) at origin/main `75930e9125315136130282ffc2e6a600689c3046` on
2026-12-16 (07:50–07:54 PST, Work Desktop, macOS). Source SHA256:
`9626e89da6809af5dc0f6ecfc942d8c30890256fc6e2cc59b38a803cd9946297`.

## Before the read

The source matched origin/main. The newest clean record was the 2026-11-24 entry for this path in
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`. No report in `reads/` and no clean record dated after
2026-12-11 covered this file, so this read was owed. The source's newest commit is `7507de3463` (2026-11-24).

## Callers

- **Hook, on each answered card:** `.claude/hooks/capture_card_answer.py` → `hook_main` → `save`.
- **Launch path:** `detached_helper.py` `card_repair` (gate I3) and `card_footer` (in `brief_message` and
  `direct_message`); `maturation_autonomy.card_brief` (tick launches, also reached from `maturation_dispatch.py:8453`);
  `stop_resume.with_card_text` (resume, and `left_open_continue.py:1447`). Each one calls `item_cards`.
- **Close path:** `cli.py::_card_owed_or_die` (`item_cards` with the events already read, `close_missing`).
- **Ledger writes with `--by-card`:** `cli.py:6544` → `find`; `cli.py::_by_card_parts` uses `_pairs`, `norm`,
  `_words` and `_answer_hits`.
- **Readers:** `owner_rulings.py` (`flatten`), `incident.py::load_answers` (`store_path`), `card_reask.py`,
  `card_note.py` and `.claude/hooks/block_reasked_card.py`.
- **By hand:** the `show`, `ingest`, `recent` and `backfill` subcommands. No timer names the module directly; the
  timers reach it only through the launch functions above.

## Measured findings

- **Repeated ledger scan for each launch, wasteful, listed (the fix is outside this file).** `item_cards` with no
  `evs` reads every ledger shard line by line: 20 shards, 65,975,041 bytes. Each scan took 0.066–0.133 s over 5 runs
  (`time.perf_counter`), and 0.226 s for the item with the most card events (16). One `detached_helper` launch calls it twice,
  in `card_repair` and in `card_footer`. Count measured by wrapping `item_cards`: 2 calls, 0.157 s, on one by-card item. A tick
  launch first calls `maturation_autonomy.card_brief`, which scans once more: 3 scans for each launch, about 0.25–0.4 s
  (counted in the source, not timed end to end). The smallest change is for `detached_helper` to read the item's cards
  once and pass them to the footer. That change belongs in `detached_helper.py` and its callers, not in this file. Under
  the method's rule (a fix that does not stay in the file is returned, not built), the finding is returned. At timer launch
  rates the cost is under a second for each launch, so it is listed and not urgent.
- **Store read whole on each append, unbounded-growth, polish.** `save` reads `cards.jsonl` whole to dedupe by key
  before each append, and nothing trims the file. Measured on the Desktop: 2 lines, 3,315 bytes. The card store
  grows by one line for each answered card, at human pace. The hook took 0.09–0.16 s in each of 3 runs. The
  `agent_storage.py` subprocess took 0.20 s of a cold run (`/usr/bin/time -p`). The module import took 22 ms
  (`-X importtime`). This cost is not significant at its size and cadence. A store shared with other hosts was NOT READ.
- **`backfill` subcommand, polish (not dead).** No program, timer or test calls `backfill`; the module docstring
  documents it. The ledger holds 33 `card backfill` notes, from 2026-11-16 to 2026-11-17 (32 in OWNER.jsonl, 1 in BENCH.jsonl).
  A dry run here (`--since 2026-11-01`, empty store) read 1,952 relays and matched 0. The command is a documented
  hand tool, not a retired requirement, so this read deletes nothing.

## Other categories

- **Dead code:** a search of `src`, `.claude`, `skills` and `design` found a caller for every function. `_epoch`'s
  `except` that returns None is allowlisted in `could_not_look_allowlist.json` and is tested by
  `selftest_card_capture_reads.py`.
- **Two deciders:** `cli.py::_by_card_parts` scores questions with this module's helpers, `match` uses the same
  helpers, and the two weight the scores differently. They answer different questions (which event takes which part,
  and which stored card a relay names), so this is not a duplicate decider.
- **Stale requirement:** none found. The 2026-11-20 change of the launch gate from refuse to repair is in
  `detached_helper.card_repair`. `card_refusal` is still exercised by tests and names the text that the repair adds.

## Tests

No code changed. These selftests passed, run once at the read: `selftest_card_capture.py` (0 failures),
`selftest_card_capture_reads.py` (PASS), `selftest_card_brief_spend.py` (PASS, 0 failed),
`selftest_card_note.py` (ALL PASS (6)).

## NOT READ

- Timer firing rates and launch counts per day: there is no systemd on this Mac, so the daily scan cost is NOT READ.
- `find`'s transcript fallback on a seat with large transcript folders: measured only on this clone's folder
  (4 files, 4.3 MB). A Conductor seat's folder was NOT READ.
- No live card was asked or answered. The model-facing text of a real launch was not exercised.
