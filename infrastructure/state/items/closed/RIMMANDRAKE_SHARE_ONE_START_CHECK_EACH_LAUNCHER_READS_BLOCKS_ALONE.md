# RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE

Each program that starts work on a ticket decides by its own code if the ticket is blocked. One of them read the block
wrongly, and two blocked tickets were built early. The owner asked on 2026-11-30 if a block is a true relationship that
code honours. It is, but only where each launcher reads it correctly.

## spec

What is true today (MEASURED 2026-11-30, by reading the code and the ledger):

- A block is a ledger event (`block`, `kind=item`, `on=<ticket>`). The ticket lane's tick computes it in code
  (`list_dispatch.block_facts`). A block whose blocker is still open is written as `waits_on`, with `blocked` false.
- Three programs each hold their own function that reads those facts: `list_dispatch.py` (`parked`, line 1992),
  `codex_lane.py` (`parked`, line 130) and `list_home.py` (`parked`, line 323). `work_bundle.py`, `red_dispatch.py`,
  `left_open_continue.py` and `maturation_dispatch.py` hold the words `blocked` or `waits_on` (a count by grep; the
  Conductor did not read what each use decides, so the worker confirms each).
- `detached_helper.py` (a hand launch) reads no block: `waits_on`, `blocked` and `block_facts` appear 0 times in it.
- The failure: `codex_lane.py` read only `blocked`. On 2026-11-30 it sent
  `RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE` and `RIMMANDRAKE_SEND_STORE_ACTS_TO_DAILY_DIGEST_WITH_UNDO`
  to Codex while each was blocked on an open ticket (blocks at 09:45Z and 09:46Z, taken at about 10:13Z and 10:22Z).
  Fix of that one reader: `406bae3e36`.

The outcome owed: one function answers "may work start on this ticket now, and if not, why". Every program that starts
work on a ticket calls that one function: the ticket lane, the Codex lane, the list offer, the work bundle, the red
fixer launch, the continuation of a LEFT OPEN run, and a hand launch. A hand launch of a blocked ticket is refused with
the reason and its path to pass (a flag that names why the Conductor launches it anyway).

Level that is enough: the launchers named above. Do not redesign the block itself.

## verify

Acceptance test: none at filing. Reason: the Conductor window writes no code and no test. The worker writes it first
and sees it red on the base:

- one census test lists every launcher and fails when a launcher decides "blocked" without the shared function (red on
  the base for each launcher that has its own reading);
- one case per launcher: a ticket blocked on an open ticket is not started; red on a planted fault that restores a
  private reading of `blocked` only.

## criteria

- The shared function has its boundary page promise, with a test of the same name.
- Each launcher's own reading is deleted, not kept beside the shared one.
- `./publish` prints PUBLISHED; the fresh reader of the fix is filed.

## refs

file: src/RimMandrake/rimflow/list_dispatch.py
file: src/RimMandrake/rimflow/codex_lane.py
file: src/RimMandrake/rimflow/list_home.py
file: src/RimMandrake/rimflow/detached_helper.py

## Found on his second question (2026-11-30, about 5:50 AM PST): "Are there any other places we should check that should honor blocking tickets but do not? Let's check now."

Read by the Conductor in the code at that time (MEASURED where a line is named):

- **The ledger's own door does not refuse.** `rimflow claim` writes `claim` and `start` on a blocked ticket and prints
  only a warning: "is BLOCKED (...). Claimed anyway; unblock it if that is stale." (`src/RimMandrake/rimflow/cli.py`,
  function `_claim`). Every worker passes this door, so today only the worker's reading of that line protects a blocked
  ticket. The door must refuse a claim or a start of a ticket whose block holds or whose dated wait is ahead. The
  refusal names the blocker and its path to pass: unblock with a reason, or a flag that only the Conductor window or the
  owner may use. A block that ended by its own rule still releases itself at the claim, as today.
- **`red_dispatch.py` reads no dated wait.** It parks an alarm ticket on `blocked` (line 335) and has 0 mentions of
  `wait_until`. A fixed alarm ticket that waits for the next nightly could get a second fixer on a repeat ring.
- **A hand launch reads no block** (`detached_helper.py`: 0 mentions of `blocked` and `waits_on`).
- **`left_open_continue.py`:** its `blocked` gate is the switch of the control store, not the ticket's block. If it reads
  the ticket's block at all is UNMEASURED: read it.
- **Honours it today:** `list_dispatch.py` (the tick), `list_home.py` (`parked`, through `priority.block_holds`),
  `work_bundle.py` (lines 529 to 539 and 1825), `codex_lane.py` since `406bae3e36`.
- **One rule already exists:** `priority.block_holds(world, item, now)` and `priority.release_reason`. Build the shared
  check on them; do not write a new rule.

Part 0 of the work is the full census: every program and every ledger verb that starts, claims, continues or bundles
work on a ticket, each with one verdict (honours a block and a dated wait: yes, no, or not a starter) and its file and
line. Write it as a note on this ticket that starts `CENSUS RESULT:` and publish it before the build, because the owner
waits for it.
