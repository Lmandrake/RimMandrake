# RIMMANDRAKE_CARRY_ORDERED_FIX_INTO_FRESH_READER_REPAIR_SESSION

## spec
A failure happened on 2026-12-05 at about 12:25 PM PST. The Conductor ran
`fresh_reader.py read --ordered "<order>" --fix 8c74c497b50e <two FlowWorks files>`. The read itself passed the stop
on FlowWorks ("ordered fix ... passes mod:FlowWorks"). The reader sealed two findings. Then the reader's repair session
was blocked: "FlowWorks is stopped by pipe act ct_000395. The repair session has no recorded ordered-fix exception."
The command ended COULD NOT LOOK. So the order given with `--ordered` does not reach the repair session of the reader.
Carry the order into every session that the reader starts for that read (repair, publish, re-check). Then finish the
read of 8c74c497b50e: the two sealed findings are repaired and published, and the item
RIMMANDRAKE_READ_FLOWWORKS_GUARD_WITH_CONDUCTOR_ORDER closes. The same gap may exist for `./tweak --ordered` and its
review repair: check it and repair it the same way.
Also in scope, by the owner's word of 2026-12-05 ("You ARE my authority when I'm not around"): the launcher's NOT
ADVANCING refusal takes the same `--ordered-fix` order from the Conductor window. Machine-safety brakes (the load
line, the disk floor, the spend stop) stay as they are.

## verify
A test, red today: an ordered read whose reader repairs a finding on a switched-off mod publishes its repair. A planted
case: a repair session with no order on its read is still refused. The same pair for the NOT ADVANCING refusal.

## criteria
The tests pass on main; `fresh_reader.py holds` on the two FlowWorks files reads 0.

## refs
file: src/RimMandrake/rimflow/fresh_reader.py
file: src/RimMandrake/rimflow/detached_helper.py
