# A ticket is filed with its order: `rimflow file --blocked-on`, `--wait-until`, `--independent`, `file-set`

Items `RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY` (the order in the same act) and
`RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE` (a filing whose facts suspect an order states one; a set
is filed as one act).

Code: `cmd_file`, `_filing_order`, `_block_event` and `_wait_event` in `src/RimMandrake/rimflow/cli.py`;
`check_chain` and the rule of the `wait` event in `src/RimMandrake/rimflow/model.py`. Tests:
`src/RimMandrake/rimflow/selftest_file_order.py`; the model's rule also in `selftest_model.py`
(`t_a_proposed_item_takes_a_wait`).

Order signals: `src/RimMandrake/rimflow/order_signals.py` (the four signals, the replay, `at_filing`, `plan_problems`,
`unordered_sets`, `order_line`); `_order_suspected`, `_say_order` and `cmd_file_set` in `cli.py`; the order check of
`.claude/hooks/filing_refusal_before_stop.py`. Tests: `src/RimMandrake/rimflow/selftest_order_signals.py`, which
`selftest_file_order.py` also runs (one tests file for this page).

## Why

On the night of 2026-11-30 a run filed 19 ordered tickets, then wrote their blocks and waits in later acts and later
publishes. `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED` stood on origin with no block and no
wait for 35 minutes, and the Codex lane sent it to Codex at 2:11 AM PST, out of its order. A lane reads origin, so
an order that lands after its ticket comes too late for every tick in between.

(The two other tickets of that night were blocked on origin 15 minutes before the lane took them; that fault was the
Codex lane's, fixed by the promise `a parked ticket is never sent` of `design/specs/2026-11-27-codex-lane/boundary.md`.)

A filer does not think of the order. On 2026-11-30 the account-plan ticket of the control store was filed at 09:39Z
with no order; its block came at 10:16Z, after Codex had taken it. Its outcome check read
`src/RimMandrake/rimflow/control_settings.py`, a file that the open ticket `RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME`
was to make, and its title said "Group 3 step 8". Both facts were on the page at filing time.

The four signals, measured by a replay over the 2585 filings of 2026-11-16 to 2026-11-30 (the `ORDER SIGNALS REPLAY:`
note on the item; `python3 src/RimMandrake/rimflow/order_signals.py replay`): **reads-made** (the new check reads a
path that does not exist, and an open ticket's refs or check name it) and **step-in-set** (an earlier ticket of the
same run under the same `--caused-by` parent, a step word with a number in a title of the set) return a filing.
**shared-files** (0 of its 250 firings got a block) and **named-ticket** (fires on 24% of all filings) are measured
only; their numbers are on `polish.md` beside this page.

Offline simulation: yes. The selftest runs the real `cli.py` on a throwaway ledger and reads the item back with the
real replay and the real `list_home.parked`, the rule of every offer path.

## ACCEPTS

- `rimflow file <ID> --for <SEAT> --title "..." [--blocked-on <ITEM>]... [--block-until built|validated|done]
  [--block-reason "..."] [--wait-until <YYYY-MM-DD or ISO time> --wait-reason "..."]` and every other flag of `file`.
- `--blocked-on` names a predecessor item; repeat it for several. With no `--block-reason`, the reason is
  `filed in order: follows <ITEM>...` (a missing reason is a fault of form; the tool writes it).
- `--independent "<why>"`: the filer says no order is needed. It goes with no `--blocked-on` or `--wait-until`
  (both at once are refused, nothing written).
- `rimflow file-set <plan.json>`: `{"tickets": [{"id", "for", "title", "blocked_on": [<ID>...] | "independent":
  "<why>", and kind, needs, effect, holds_why, spec, caused_by, not_now, block_reason}], "caused_by", "not_now",
  "set"}`. A ticket is ordered when it names a predecessor (in the set or filed) or another ticket of the set names it.
- A note whose text starts `INDEPENDENT:` on a ticket that is filed already: its `--independent`, given after the
  filing, for the Stop hook's check of a set. The same note on the parent, by the run that filed the set: the whole
  set is independent.
- `--wait-until` takes `--wait-reason` (the command returns the missing flag to the same run at once, and writes
  nothing).
- A wait on a `proposed` item, from `file` or from `rimflow wait`: the list lanes take proposed tickets as they stand,
  so a proposed ticket waits with no claim. (Before, the model refused it and a run had to claim, wait and release,
  each a publish.) A finished item (`done`, `dropped`, `superseded`, `built`, `validated`) still takes no wait.

## DOES NOT SURVIVE

- A ledger write that fails between the file event and its order (a full disk, a killed process): the ticket
  stands with its file event alone, as it would after a plain `file`. `rimflow block` and `rimflow wait` still write
  the order by hand.

- A ticket's prose written after its filing: the signals read the prose that is on disk at `rimflow file`, and the
  item's prose often comes later. reads-made reads the check and step-in-set the titles, both given at filing.
- A filing run with no unit (a window): its run is the seat's filings with no unit within one hour.
- A path that a check reads is found in a `cmd:` check by its form (a top folder of the repo, or a folder and a file
  suffix). A path in another form is not read, and its signal does not fire.

## PROMISES

- **a filed ticket carries its order in one act**: one `file` command with `--blocked-on` and `--wait-until` writes
  the file event, the block and the wait, all three in this seat's shard, so one `--publish` lands them in one
  commit. The first replay that sees the ticket sees it blocked and waiting, and `list_home.parked` reads it parked;
  no tick can see the ticket without its order.
- **the order is the same as block and wait write**: the block that `file` writes carries the fields that
  `rimflow block --on` writes (`on`, `also_on`, `until`, `reason`, kind item), and its wait those of `rimflow wait`
  (`until` in UTC, `reason`).
- **a refused order writes nothing**: a `--blocked-on` that names the ticket itself, or that closes a cycle of live
  waits, a `--wait-until` that is not a date or is not ahead of now, or a wait reason that the defer door refuses:
  the command writes no event at all, not even the file event, and says why.

- **the-replay-counts-each-signal-and-its-true-orders**: `order_signals.py replay` folds the real ledger with the real
  `model.replay`, computes each signal of every filing of the last N days against the tickets open at that moment
  (paths read on the git history at that time), and counts per signal: fired, blocked within one day, blocked later,
  never blocked, and the block names the signalled ticket; and the same for filings with no signal.
- **a-suspected-order-is-returned-to-the-filer**: a helper run's `rimflow file` with no `--blocked-on`, no
  `--wait-until` and no `--independent`, on which reads-made or step-in-set fires, writes nothing and exits 6. The text
  names each signal, the other ticket and the path, and the two ways to pass (`--blocked-on <ID>`,
  `--independent "<why>"`). The return is recorded as a filing refusal of the run, so the Stop hook keeps the run until
  it files the ticket. Each way to pass files it; when no signal fires, the filing is as before.
- **the-owner-and-conductor-file-with-a-note**: a filing with the owner's words or card, or with no run unit (the
  Conductor window), is never returned: the tool files it and writes the signals as a note on it that starts
  `ORDER SUSPECTED:`.
- **file-prints-the-order-that-holds**: after each filing, `rimflow file` prints `order now: <ID> waits on <...>;
  <...> waits on it` (or `nothing`), read from the ledger and the events that the command wrote.
- **a-set-files-with-its-order-as-one-act**: `rimflow file-set` checks the whole plan first (each ticket ordered or
  independent, each edge to a ticket of the set or one filed, no cycle, every door and outcome check), and a refusal
  writes nothing. It then writes each file event (each predecessor first) and its block in this seat's shard, so one
  `--publish` lands the set. Each file event carries the set's id (`set`); the item's `file_set` reads it.
- **a-run-with-an-unordered-set-is-held-at-its-end**: the Stop hook `filing_refusal_before_stop.py` blocks the end of a
  run that filed two or more tickets under one `--caused-by` parent while one of them has no order (a block on it or
  naming it) and no `--independent` (or `INDEPENDENT:` note). It names each ticket and the two repairs. It shares the
  hook's bound of two blocks. A note that starts `INDEPENDENT:` on the parent, written by the same run, covers its
  whole set in one act (a note by another run covers nothing). Measured 2026-11-30: 133 of the 670 runs that filed in
  the last 14 days filed such a set, mostly findings that need no order.

## LIMITS

- `WINDOW_RUN_S` = 3600 s in `order_signals.py`: not a limit that ends work. It groups a window's filings into one
  run for step-in-set (a window has no run unit); a filing of the same window more than an hour later is a new run.
- The Stop hook's two blocks (`MAX_BLOCKS`) are the hook's own bound, named there: an unbounded loop is worse than an
  unordered set.

No other deadline, count or cap.
