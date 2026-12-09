# The way in for a repair of the publish gate when the queue is full

Item `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT` (plan `03-merged.md` A2). Use it when a change that repairs
the publish gate (`publish.py`, `treecheck_slots.py`, `door_reads*.py`, `publish_tree_checks.json`, the pipeline test
list, or a check that is red at the tip and refuses others) has waited 10 minutes or more for a tree-check slot. The route
keeps every check of the change. Only the wait changes. Record each use as a note on the repair's item.

The exact commands that the Conductor used at 5:25 PM PST on 2026-12-03 are not on disk. The Archmagi clone
`door_fix_express` that landed `bdc15e7372bf` was removed afterwards. The commands below were run and timed on
2026-12-03 by this item's run (part "Exercised" below).

## Built-in route: `./publish --recovery <incident_id>` (preferred since `RIMMANDRAKE_RESERVE_RECOVERY_SLOT_IN_GATE_CODE_REPAIR_ALWAYS_RUNS`)

When an open publish incident is recorded in `told.jsonl` (cause `publish` or `tip_red`; check `rimflow incidents`),
use the gate's reserved recovery route directly:

    cd <the repair's clone>
    ./publish --recovery <incident_id> -m "<item>: <the repair>" <paths>

- Ordinary tree-check slots and ordinary check slots are counted apart from the reserved recovery slot
  (`.treecheck-slots/recovery`, `.check-slots/recovery`, kept tree `rm-treecheck-recovery`).
- The recovery publish takes its reserved tree slot, dedicated recovery tree, reserved check slots (default 2,
  `RM_PUBLISH_RECOVERY_CHECK_SLOTS`, bypassing the load cap), and push-lock priority at once, even when every ordinary
  slot is held and load is over the line.
- At most one recovery publish runs at a time; ordinary waiters keep moving on the ordinary gates.
- A `--recovery` claim with no open publish incident is refused before commit with its path to pass.
- When the gate's own code or `told.jsonl` is broken so `--recovery` cannot run or verify, fall back to Route 1 or
  Route 2 below.

## Route 1: the same machine, a slot that no waiter can take (by-hand fallback)

Since `f6b6c99df1`, a waiter takes a free slot that no live waiter ahead of it can take
(`treecheck_slots.reach_of`; promise `a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take`). A publish that sets a
count one higher than the machine's own count gets the next slot past every waiter at once, while the publishes with the
machine's count keep their order. It still runs all of its checks, and it still waits for the per-check line.

    cd <the repair's clone>
    RM_TREECHECK_SLOTS=$(( ${RM_TREECHECK_SLOTS:-2} + 1 )) ./publish -m "<item>: <the repair>" <paths>

- Use it only for a repair of the gate, with its item named in the message. One recovery publish at a time: the extra
  slot is one tree and one set of checks beside the machine's own count.
- It does not help when the gate's own code is the broken thing (a `treecheck_slots.py` that admits nobody, a crash
  before the slot). Then take route 2.

## Route 2: the other machine's door

The machines share `origin/main`; each has its own gate. A repair that waits at one machine's gate lands through the
other's. From SteveDesktop to Archmagi (the other way round, swap `archmagi-wsl` and `stevedesktop-wsl`):

    # 1. on the waiting machine: the commit of the repair, by sha
    git -C <the repair's clone> log -1 --format=%H
    # 2. on the other machine: a scratch clone, the commit fetched from the waiting clone over ssh, cherry-picked
    ssh archmagi-wsl
    cd ~/rm/dispatch && python3 src/RimMandrake/Utils/scratch_clone.py clone --name gate_repair "gate repair <item>"
    cd ~/rm/scratch/<SEAT>/gate_repair          # the path that clone printed
    git fetch mandrake@stevedesktop-wsl:<the repair's clone> <sha>
    git cherry-pick <sha>
    ./publish                                   # lands the commit with this machine's checks; prints PUBLISHED <sha>
    # 3. on the waiting machine: the repair is on origin/main now. Its own publish there still waits in the line;
    #    what it does when its turn comes (an empty replay or a conflict) is UNMEASURED.

- `./publish` on the other machine runs the same door checks as the waiting machine would. Nothing is skipped.
- Never stop, kill or restart another run's publish to make room.

## Exercised

- Route 2, 2026-12-03 8:28 PM to 8:51 PM PST: this page's first version, from the SteveDesktop clone of this item to
  Archmagi, while four publishes waited in SteveDesktop's line (each about 20 to 30 minutes of checks). Scratch clone 11 s;
  fetch over ssh and cherry-pick 4 s; `./publish` on Archmagi 1338 s, of which 736 s waiting for Archmagi's own slot (it
  was busy too) and 418 s of 39 pipeline checks. Landed `7b2b98d244`. Total 1355 s. Route 2 is only as free as the
  other machine's line.
- Route 1, 2026-12-03 from 8:53 PM PST: this page's second version landed by it; its times are in `trial_two_slots.md`,
  part "After".
