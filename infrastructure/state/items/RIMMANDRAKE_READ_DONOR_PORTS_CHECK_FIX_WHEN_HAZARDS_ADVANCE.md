# RIMMANDRAKE_READ_DONOR_PORTS_CHECK_FIX_WHEN_HAZARDS_ADVANCE

## spec
The fix e385937bdc (and its docstring polish e345324772) of
`src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py`, with its new test
`src/RimMandrake/EnvironmentalHazards/selftest_live_retired_mutator_ports.py`, owes one fresh read (CLAUDE.md, Code is
clean when its promises are tested). On 2026-12-09 the read could not look: both readers refused with `NOT ADVANCING:
EnvironmentalHazards is not on the advancing list` (`one_mod_rule.not_advancing`, the owner's ruling of 9:28 AM PST
2026-12-02). The files are a live-check harness, not shipped game content, but they sit in the mod's folder, so
`fresh_read_beside.check_stops` counts the read as that mod's game work. A launched run cannot pass the gate:
`control.gate_order` refuses an order that a launched run gives itself, and the work bundle that made the fix was
launched with no ordered fix.

The read runs when one of these holds: the Conductor window orders it
(`fresh_reader.py read --ordered "<why>"` from the Conductor window), a helper is launched with
`detached_helper.py launch --ordered-fix`, or EnvironmentalHazards joins `mod_pipeline.advancing`.

    python3 src/RimMandrake/rimflow/fresh_reader.py read --fix e34532477245a923d05874549e4f950eb2d5e463 src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py src/RimMandrake/EnvironmentalHazards/selftest_live_retired_mutator_ports.py

## criteria
- C1 L0: a sealed fresh-read verdict covers both files at e345324772 or later.

## verify
Close with `rimflow close RIMMANDRAKE_READ_DONOR_PORTS_CHECK_FIX_WHEN_HAZARDS_ADVANCE --sha <the read's sha> --evidence <verdict path>`.

## refs
file: src/RimMandrake/EnvironmentalHazards/live_retired_mutator_ports.py
file: src/RimMandrake/EnvironmentalHazards/selftest_live_retired_mutator_ports.py
