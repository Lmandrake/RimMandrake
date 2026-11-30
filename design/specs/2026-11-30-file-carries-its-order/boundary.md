# A ticket is filed with its order: `rimflow file --blocked-on`, `--wait-until`

Item `RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY`.

Code: `cmd_file`, `_filing_order`, `_block_event` and `_wait_event` in `src/RimMandrake/rimflow/cli.py`;
`check_chain` and the rule of the `wait` event in `src/RimMandrake/rimflow/model.py`. Tests:
`src/RimMandrake/rimflow/selftest_file_order.py`; the model's rule also in `selftest_model.py`
(`t_a_proposed_item_takes_a_wait`).

## Why

On the night of 2026-11-30 a run filed 19 ordered tickets, then wrote their blocks and waits in later acts and later
publishes. `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED` stood on origin with no block and no
wait for 35 minutes, and the Codex lane sent it to Codex at 2:11 AM PST, out of its order. A lane reads origin, so
an order that lands after its ticket comes too late for every tick in between.

(The two other tickets of that night were blocked on origin 15 minutes before the lane took them; that fault was the
Codex lane's, fixed by the promise `a parked ticket is never sent` of `design/specs/2026-11-27-codex-lane/boundary.md`.)

Offline simulation: yes. The selftest runs the real `cli.py` on a throwaway ledger and reads the item back with the
real replay and the real `list_home.parked`, the rule of every offer path.

## ACCEPTS

- `rimflow file <ID> --for <SEAT> --title "..." [--blocked-on <ITEM>]... [--block-until built|validated|done]
  [--block-reason "..."] [--wait-until <YYYY-MM-DD or ISO time> --wait-reason "..."]` and every other flag of `file`.
- `--blocked-on` names a predecessor item; repeat it for several. With no `--block-reason`, the reason is
  `filed in order: follows <ITEM>...` (a missing reason is a fault of form; the tool writes it).
- `--wait-until` takes `--wait-reason` (the command returns the missing flag to the same run at once, and writes
  nothing).
- A wait on a `proposed` item, from `file` or from `rimflow wait`: the list lanes take proposed tickets as they stand,
  so a proposed ticket waits with no claim. (Before, the model refused it and a run had to claim, wait and release,
  each a publish.) A finished item (`done`, `dropped`, `superseded`, `built`, `validated`) still takes no wait.

## DOES NOT SURVIVE

- A ledger write that fails between the file event and its order (a full disk, a killed process): the ticket
  stands with its file event alone, as it would after a plain `file`. `rimflow block` and `rimflow wait` still write
  the order by hand.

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

## LIMITS

None. The command adds no deadline, count or cap.
