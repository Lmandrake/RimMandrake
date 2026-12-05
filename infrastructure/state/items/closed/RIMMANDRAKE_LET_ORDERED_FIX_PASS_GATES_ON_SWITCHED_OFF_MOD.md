# RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD

## spec
On 2026-12-05 the owner ordered a required two-line fix in FlowWorks while FlowWorks was switched off by `./pipe off`.
Three gates refused the ordered work: `detached_helper.py launch` (refused by control even with `--despite-off`), the
Tweak command (`tweak.py`, `control_read`, about lines 360-365) and the fresh reader (`fresh_reader.py:366`,
`beside.check_stops`, "COULD NOT LOOK: OFF by pipe"). Each gate must take a fix that the owner or the Conductor
ordered, record the order, and leave the mod off for every other act. Then run the owed fresh read of the fix
8c74c497b50e (FlowWorks humanlike guard).

## verify
For each of the three gates: a test that is red today (an ordered fix on a switched-off mod is refused) and green after;
a planted case shows that a run with no order is still refused.

## criteria
The three tests pass on main, and the fresh read of 8c74c497b50e has its sealed result.

## refs
file: src/RimMandrake/rimflow/tweak.py
file: src/RimMandrake/rimflow/fresh_reader.py
file: src/RimMandrake/rimflow/detached_helper.py
