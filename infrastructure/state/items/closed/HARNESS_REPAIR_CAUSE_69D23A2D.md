# HARNESS_REPAIR_CAUSE_69D23A2D

Filed by testq ingest.repair() (TESTQ_REPAIR_FIX_TICKETS_NAME_THEIR_PASS). A harness fault: the run measured nothing for what it held, so no verdict was recorded.

## spec

- cause signature: `repeat: INVALID/LOAD: exit #): <path> <path> Invalid argument): whole-list swap #-`
- job `J20261213T074736Z-854795`, attempt `J20261213T074736Z-854795.a1`, mod GimmeSomeSlack, host stevedesktop, outcome INVALID/LOAD
- chains held without a verdict: the whole job (no sheet)
- runner note: exit 1): /mnt/c/Program Files/Python313/python.exe: Invalid argument): whole-list swap 2026-12-13T07:48:33Z $ infrastructure/stevedesktop/rw_game.sh down host_guard: RUNNER holds stevedesktop gen 3539 (inherited) BLIND: the process list did not answer (exit 1): /mnt/c/Windows/System32/WindowsPowerSh
- read the sighting: `python3 src/RimMandrake/Utils/testq/testq.py show J20261213T074736Z-854795`
- later sightings land as `seen again in testq <attempt>` notes on this item: re-run those jobs too.

## classify

Decide the class FIRST, from the sighting, before changing any code. Prior from the cause kind `repeat`: HARNESS.
- ENVIRONMENT (the host: SIMD fault, reboot, disk) was checked at filing: 57 known fault window(s) in fault_windows.json, none overlaps the run (2026-12-13T07:47:39Z .. 2026-12-13T07:50:40Z). If the host still did it, drop this item with that evidence; never change the harness for a host fault.
- MOD: the mod under test stopped the harness reading it. File a finding or item on the mod and supersede this one; the harness is not changed.
- SITE: the test site (map, fixture, quiet hold, a surprise event) did it. Fix the staging, not the check.
- HARNESS: the harness's own code. Fix it here.

## verify

Pass = the chains that held the fault, re-run, yield a verdict (only those: a chain that gave its verdict is not run again). After the fix is published, queue it again, once:

    python3 src/RimMandrake/Utils/testq/testq.py submit GimmeSomeSlack --purpose commission --by BENCH --sha <the fix's published sha> --profile tier:gimmesomeslack_flowworks

and when it finishes: `python3 src/RimMandrake/Utils/testq/retest.py passed <new job id> HARNESS_REPAIR_CAUSE_69D23A2D` exits 0 (the run is DONE, rows carry PASS/FAIL/SKIP, and none carries this cause). A FAIL verdict passes this item: a real FAIL is a verdict.

## negative control

`python3 src/RimMandrake/Utils/testq/retest.py passed J20261213T074736Z-854795 HARNESS_REPAIR_CAUSE_69D23A2D` must exit 1 both before and after the fix: the original sighting still carries the cause. If it exits 0, the fix silenced the detector.

## forbidden

- heal: no retry, auto-restart or self-repair that turns the fault into a pass without removing its cause.
- tolerance: no widened timeout, threshold or budget that lets the same fault through unseen.
- drop the check: no removed row, chain, `retest.CAUSES` pattern or validity test; no row re-labelled to escape it.

## criteria

- the class is recorded on this item (note) with its evidence before the fix;
- `retest.py passed <re-run job> HARNESS_REPAIR_CAUSE_69D23A2D` exits 0 on a job run at the fix's sha;
- the negative control above exits 1.
