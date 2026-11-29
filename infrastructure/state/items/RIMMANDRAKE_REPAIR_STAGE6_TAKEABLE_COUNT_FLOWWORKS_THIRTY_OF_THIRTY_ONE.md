# RIMMANDRAKE_REPAIR_STAGE6_TAKEABLE_COUNT_FLOWWORKS_THIRTY_OF_THIRTY_ONE — a stale derived testq block on a check that no program reads

`selftest_stage6_checks.py` read "FlowWorks: 30 takeable, 31 blocks committed". The 31st block is on
`sc_tank_port_first_hose`. `stage6_checks.place` puts that check at NO_LOOK, because no route reads a verdict from a
`scene.py accept` file. A derived block is rewritten on every `testq_blocks.py apply`, and that apply drops it.

## refs
file: design/concepts/FlowWorks/version/test_table.json
file: src/RimMandrake/Utils/testq/selftest_stage6_checks.py

## spec
Drop the stale derived block, so the check reads 30 of 30. Do it with `testq_blocks.py apply FlowWorks`, never by hand.

## verify
`python3 src/RimMandrake/Utils/testq/selftest_stage6_checks.py` passes.

## criteria
- FlowWorks has exactly as many committed testq blocks as takeable checks.
