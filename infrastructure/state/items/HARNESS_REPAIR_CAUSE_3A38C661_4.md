# HARNESS_REPAIR_CAUSE_3A38C661_4

Filed by testq ingest.repair() (TESTQ_REPAIR_FIX_TICKETS_NAME_THEIR_PASS). A harness fault: the run measured nothing for what it held, so no verdict was recorded.

## spec

- cause signature: `HARNESS: stale_load, the running load is not the composed list, which the worker could not restart away`
- job `J20261225T132833Z-3d65b9`, attempt `J20261225T132833Z-3d65b9.a1`, mod FlowWorks, host stevedesktop.b, outcome INVALID/HARNESS
- chains held without a verdict: the whole job (no sheet)
- runner note: stale_load (after a restart onto the composed list): the running load is not the composed list: loaded but not composed: mandrake.rm.southdrawsfront; game log kept at /mnt/d/RimTest/testq.b/attempts/J20261225T132833Z-3d65b9.a1/Player.log, last exception: 2026-12-25 05:34:09.880 ERROR [Verse] Excepti
- read the sighting: `python3 src/RimMandrake/Utils/testq/testq.py show J20261225T132833Z-3d65b9`
- later sightings land as `seen again in testq <attempt>` notes on this item: re-run those jobs too.

## classify

Decide the class FIRST, from the sighting, before changing any code. Prior from the cause kind `HARNESS`: HARNESS.
- ENVIRONMENT (the host: SIMD fault, reboot, disk) was checked at filing: 57 known fault window(s) in fault_windows.json, none overlaps the run (2026-12-25T13:29:13Z .. 2026-12-25T13:35:57Z). If the host still did it, drop this item with that evidence; never change the harness for a host fault.
- MOD: the mod under test stopped the harness reading it. File a finding or item on the mod and supersede this one; the harness is not changed.
- SITE: the test site (map, fixture, quiet hold, a surprise event) did it. Fix the staging, not the check.
- HARNESS: the harness's own code. Fix it here.

## verify

Pass = the chains that held the fault, re-run, yield a verdict (only those: a chain that gave its verdict is not run again). After the fix is published, queue it again, once:

    python3 src/RimMandrake/Utils/testq/testq.py submit FlowWorks --chains toggle_river_steam_pyrelands,toggle_river_steam --purpose guard --by BENCH --sha <the fix's published sha> --row-item toggle_river_steam=RIVER_STEAM_ANIMATION_1 --row-item toggle_river_steam_pyrelands=RIVER_STEAM_ANIMATION_1 --profile targeted

and when it finishes: `python3 src/RimMandrake/Utils/testq/retest.py passed <new job id> HARNESS_REPAIR_CAUSE_3A38C661_4` exits 0 (the run is DONE, rows carry PASS/FAIL/SKIP, and none carries this cause). A FAIL verdict passes this item: a real FAIL is a verdict.

## negative control

`python3 src/RimMandrake/Utils/testq/retest.py passed J20261225T132833Z-3d65b9 HARNESS_REPAIR_CAUSE_3A38C661_4` must exit 1 both before and after the fix: the original sighting still carries the cause. If it exits 0, the fix silenced the detector.

## forbidden

- heal: no retry, auto-restart or self-repair that turns the fault into a pass without removing its cause.
- tolerance: no widened timeout, threshold or budget that lets the same fault through unseen.
- drop the check: no removed row, chain, `retest.CAUSES` pattern or validity test; no row re-labelled to escape it.

## criteria

- the class is recorded on this item (note) with its evidence before the fix;
- `retest.py passed <re-run job> HARNESS_REPAIR_CAUSE_3A38C661_4` exits 0 on a job run at the fix's sha;
- the negative control above exits 1.
