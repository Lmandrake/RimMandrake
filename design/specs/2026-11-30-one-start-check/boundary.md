# One check decides if work may start on a ticket

Item `RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE`.

Code: `src/RimMandrake/rimflow/start_check.py` (the check), and its callers: `_start_door` (used by `_claim` and
`start`) in `src/RimMandrake/rimflow/cli.py`, `hand_park_hold` in `src/RimMandrake/rimflow/detached_helper.py`,
`_decide`, `gather`, `old_facts` and `onboard_facts` in `src/RimMandrake/rimflow/list_dispatch.py`, `parked` in
`src/RimMandrake/rimflow/codex_lane.py` and `src/RimMandrake/rimflow/list_home.py`, `ready_split` in
`src/RimMandrake/rimflow/work_bundle.py`, `ledger_items_of` and `decide` in `src/RimMandrake/rimflow/red_dispatch.py`,
`waiting` in `src/RimMandrake/rimflow/left_open_continue.py`. Tests: `src/RimMandrake/rimflow/selftest_start_check.py`.

## Why

Each program that started work on a ticket read the ticket's block by its own code. On 2026-11-30 the Codex lane read
only `blocked`, and so sent two tickets that were blocked on an open ticket to Codex. A census of the same morning
(the ticket's note `CENSUS RESULT:`) found more starters with their own reading or none: `rimflow claim` and
`rimflow start` (a warning only), a hand launch (no reading), the red fixer launch (no dated wait), and the
continuation of a LEFT OPEN run (no block).

Offline simulation: yes. The selftest builds ledgers in memory (and, for the ledger door and the hand launch, a
throwaway ledger on disk with the real `cli.py`), and runs the real decision code of each launcher on them.

## Words

- A ticket is **parked** when one of three things holds: a block that holds whose blocker is still open, a block that
  holds with no open blocker, or a dated wait (`rimflow wait`) whose date is ahead or cannot be read. A block holds by
  `priority.block_holds`, the one rule of blocks; this page adds no rule of its own.
- A **launcher** is a program or a ledger verb that starts, claims, continues or bundles work on a ticket.

## ACCEPTS

- `check(items, it, now)`: `items` is a ledger world's items (`{id: Item}`), `it` one Item of it or None, `now` epoch
  seconds.
- `facts(items, it, now)`: the same inputs. `check_facts(d, now)`: a dict of the form that `facts` returns, which is
  the form of the ticket lane's tick facts (`waits_on`, `blocked`, `blocked_reason`, `wait_until` in epoch seconds,
  `wait_reason`, `wait_unreadable`). A dict that lacks a field reads that field as absent.
- `rimflow claim <ID>` and `rimflow start <ID>`, each with an optional `--despite-park "<why>"`.
- `detached_helper.py launch ... [--despite-park "<why>"]`.
- `rimflow provider <ID> --to codex|gemini|claude|none [--reason]` and `rimflow file ... --provider codex|gemini|claude`.
  `check`, `check_facts` and `may_start` take an optional `starter` (default `claude`).

## DOES NOT SURVIVE

- A ledger that cannot be read at a hand launch: the launch is refused, and the refusal says the ledger could not be
  read and names `--despite-park`. A program launcher that cannot read the ledger stops by its own rule, as before.
- A block or a wait written after a launcher read the ledger and before its run claims: the run's own `rimflow claim`
  then refuses it, so the run stops at its first step.

## PROMISES

- **a parked ticket may not start**: `check` returns a refusal for each of the three parked cases and for a wait date
  that cannot be read. The refusal names its kind (`waits_on`, `blocked`, `waiting`), says why in one line, and for a
  block on an open ticket names that ticket. `check` returns None for a ticket with no block and no wait, a block that
  ended by its own rule, a wait whose date passed, and an item that is not in the ledger. A block takes precedence
  over a wait.
- **the tick facts give the same answer**: `check_facts(facts(items, it, now), now)` equals `check(items, it, now)` in
  kind and reason, for every case of the promise above.
- **a passed wait is read through the one check**: `passed_wait(facts, now)` returns the date of a wait that has passed,
  and None for a wait still ahead, a date that cannot be read and an absent wait. A launcher that acts on a passed wait
  (the ticket lane's take run, second look and reshape in `ready_bundles`) takes the date from it and never reads
  `wait_until` by its own code. Test: `t_a_passed_wait_is_read_through_the_one_check`.
- **every launcher asks the one check**: each launcher in the census list of the selftest calls `start_check`, defines
  no private `parked` or `block_facts`, and reads no `blocked`, `waits_on` or `wait_until` in its start decision
  except at a use that the census list names with its reason. Every program that launches a run with
  `detached_helper.py launch --by-program` is in the census list, as a launcher or as not a starter with its reason.
- **each launcher leaves a parked ticket unstarted**: a ticket blocked on an open ticket is not started by the ticket
  lane, the Codex lane, the list offer, the work bundle, the red fixer launch or the continuation of a LEFT OPEN run.
  Each case runs the launcher's real decision code twice: on the real check (not started), and on a planted check that
  reads only `blocked` (started). A case that the plant does not turn red is itself a failure of the test.
- **the ledger door refuses a parked claim or start**: `rimflow claim` and `rimflow start` of a parked ticket write
  nothing and exit non-zero. The refusal names the blocker and the two ways to pass: `rimflow unblock <ID> --reason`
  (or `rimflow unwait`), and `--despite-park "<why>"`. Only the Conductor window or the owner may give
  `--despite-park`; a launched run (`RM_ROLE_UNIT` set) that gives it is refused. A block that ended by its own rule
  still releases itself at the claim (`priority.release_reason`), and the claim goes on. A claim of a ticket that is
  already `doing` starts nothing and is not refused (a lease renewal).
- **a hand launch of a parked ticket is refused**: `detached_helper.py launch` with no `--by-program` refuses a parked
  ticket, starts no run, and prints the reason and the flag `--despite-park "<why>"`. With the flag, the launch goes
  on, its record keeps the why, and the run's own `rimflow claim` of that one ticket passes the door (the launch
  carries the Conductor's act to the run as `RM_START_DESPITE_PARK`, the ticket id and the why).

- **a lane pass reaches the run's claim**: the ticket lane launches a parked ticket only by its own two rules (an
  aged block with no end goes to its run, which settles the block first; the steward's lane-cause offer). Such a launch
  carries the pass for that one ticket (`RM_START_DESPITE_PARK`), so the run's own `rimflow claim` is not refused. A
  launch of a ticket that is not parked carries no pass.

- **an order to codex parks every other starter**: a ticket may carry the order "this runs on <provider>" (`codex`,
  `gemini`, `claude`), set at filing (`rimflow file ... --provider codex`) or on an open ticket (`rimflow provider <ID>
  --to codex|gemini|claude|none`). `check` returns the park `ordered` for every starter that is not that provider,
  before any other park; a starter is `claude` unless it names another. So `rimflow claim` and `rimflow start`, every
  `detached_helper.py launch` (a hand launch, a program's launch such as the ticket lane, a work bundle or a Shape run,
  and a launch for SteveDesktop, refused here and again by the host's own launcher after its `./sync`), the ticket
  lane (row `ordered`), the list offer, the red fixer launch and the continuation of a LEFT OPEN run leave it
  unstarted. Neither `--despite-park` nor a carried pass passes an order; the refusal names `rimflow provider`. The
  Codex lane asks as `codex` and takes a ticket ordered to Codex. The lane repairs unfinished checks on these
  orders as described in `design/specs/2026-12-03-codex-order-waits-moves/boundary.md`. Other Codex orders keep
  their existing gates and stopped states. A Claude run on the Codex route of one ticket (the Codex lane's
  lander) carries `RM_START_ROUTE="<ID>: codex"`, and its claim and launch pass. Seen 2026-12-01: four Claude Opus
  runs started on SteveDesktop on tickets whose order to Codex or Gemini lived only in their words.

## LIMITS

None. The check adds no deadline, count or cap.
