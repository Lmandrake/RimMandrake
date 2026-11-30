# RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE

A ticket can be filed with no block although it must follow another ticket. On 2026-11-30 the account-plan ticket of
the control store was filed at 09:39Z with no order; its wait and block came at 10:15Z and 10:16Z, after Codex had
taken it. `rimflow file --blocked-on` (commit `ca672f28d9`) lets a filer state the order in the same act. Nothing yet
makes a filer think of the order.

## His words (2026-11-30, about 5:50 AM PST, at the keyboard)

> We should also ensure that the ticket filer checks that blocking has been filed correctly. What could we do to
> encourage tickets to have proper blocking relationships during filetime?

## spec

The Conductor's proposal. The owner may change it before the work starts; this ticket is blocked on
`RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE`, which changes the same file (`cli.py`).

All of it is deterministic Python. No model judges an order.

Part 1, measure first (a replay, no code in the filing path):
- Take every `file` event of the last 14 days. For each, compute the four signals below against the tickets that were
  open at that moment.
- Report, for each signal: how many filings it fires on; how many of those got a block within one day (a true order);
  how many never did. Include the three control store tickets of 2026-11-30 by name: each signal fires on them, or not.
- Write the table as a note on this ticket that starts `ORDER SIGNALS REPLAY:` and publish it.

The four signals of a suspected order:
1. **Shared files.** The new ticket's `## refs` name a file that an open ticket's refs also name.
2. **A check that reads what another ticket makes.** The new ticket's outcome check (`--effect`) reads a path that does
   not exist on origin, and an open ticket's refs or check name that path.
3. **A named ticket.** The new ticket's prose or title holds the id of an open ticket.
4. **A step in a set.** Two or more tickets of one filing run share a `--caused-by` parent, and a title or prose holds
   a step word with a number ("step 2", "group 3", "last").

Part 2, build what the replay supports:
- At `rimflow file`, when a signal fires and the filing states no order, the tool returns the filing to the same agent,
  in the same run. The return shows the evidence (which signal, which ticket, which file) and the two ways to pass:
  `--blocked-on <ID>`, or `--independent "<why no order is needed>"`. Nothing is filed until one of them is given.
- This is a fault of form (`CLAUDE.md` §A fault of form is repaired where it is found). It never refuses the owner or
  the Conductor window: for them the tool files, and writes the suspicion as a note on the ticket.
- When no signal fires, the filing is as today.
- A signal whose replay fires mostly on filings with no true order is not built as a return. Write it on `polish.md`
  with its numbers.
- `rimflow file` prints, after each filing, the order that now holds: what this ticket waits on, and what waits on it.
- A set: `rimflow file-set <plan.json>` files several tickets with their order as one act. A plan with two or more
  tickets states each edge, or the word independent with a reason. The set gets a record, so that a close can read
  which tickets form a set.
- A run that filed two or more tickets under one parent with neither an order nor `--independent` is held at its end by
  the Stop hook, as the fixer rule holds a run today, until each filing has one of them.

Level that is enough: the four signals and the set. Do not build a general dependency solver.

## verify

Acceptance test: none at filing. Reason: the Conductor window writes no code and no test. The worker writes each test
first and sees it red on the base:
- the replay is a program with its own selftest on a fixture ledger;
- a filing of a fixture ticket whose refs share a file with an open fixture ticket is returned with the evidence, and
  passes with `--blocked-on` and with `--independent`; red on the base, where it files silently;
- a planted fault (the shared-files signal removed) makes the test file silently again.

## criteria

- The replay table is on the ticket before any code of Part 2.
- The boundary page `design/specs/2026-11-30-file-carries-its-order/boundary.md` carries each new promise, with a test
  of the same name.
- `./publish` prints PUBLISHED; the fresh reader of the fix is filed.

## refs

file: src/RimMandrake/rimflow/cli.py
file: src/RimMandrake/rimflow/filing_gate.py
file: src/RimMandrake/rimflow/model.py
file: design/specs/2026-11-30-file-carries-its-order/boundary.md
