# HARNESS_REPAIR_CAUSE_4847DE7F

Filed by testq ingest.repair() (TESTQ_REPAIR_FIX_TICKETS_NAME_THEIR_PASS). A harness fault: the run measured nothing for what it held, so no verdict was recorded.

## spec

- cause signature: `DEPLOY: olds stevedesktop gen # (inherited) REFUSED: graceful stop of pid # not sent (ga`
- job `J20261211T221839Z-28e13b`, attempt `J20261211T221839Z-28e13b.a1`, mod LeaningScrub, host stevedesktop, outcome INVALID/DEPLOY
- chains held without a verdict: the whole job (no sheet)
- runner note: olds stevedesktop gen 3465 (inherited) REFUSED: graceful stop of pid 34852 not sent (game_instance exit 3): REFUSED: Steve1 is held: OFF (game:Steve1, act ct_000944 at 2026-12-11 02:22:53 PM PST): the user's walk: Ignition 0.2.0, his words 2:14 PM PST 2026-12-11: If so I'm happy to do that as well  
- read the sighting: `python3 src/RimMandrake/Utils/testq/testq.py show J20261211T221839Z-28e13b`
- later sightings land as `seen again in testq <attempt>` notes on this item: re-run those jobs too.

## classify

Decide the class FIRST, from the sighting, before changing any code. Prior from the cause kind `DEPLOY`: HARNESS.
- ENVIRONMENT (the host: SIMD fault, reboot, disk) was checked at filing: 57 known fault window(s) in fault_windows.json, none overlaps the run (2026-12-11T22:21:10Z .. 2026-12-11T22:24:12Z). If the host still did it, drop this item with that evidence; never change the harness for a host fault.
- MOD: the mod under test stopped the harness reading it. File a finding or item on the mod and supersede this one; the harness is not changed.
- SITE: the test site (map, fixture, quiet hold, a surprise event) did it. Fix the staging, not the check.
- HARNESS: the harness's own code. Fix it here.

## verify

Pass = the chains that held the fault, re-run, yield a verdict (only those: a chain that gave its verdict is not run again). After the fix is published, queue it again, once:

    python3 src/RimMandrake/Utils/testq/testq.py submit LeaningScrub --chains edge_fixes,patches --purpose guard --by BENCH --sha <the fix's published sha> --row-item edge_fixes=SCRUB_BLOOM_FIX_MANHUNTER_GETS_SHY --row-item patches=LEANINGSCRUB_VISSLER_ARM_SCAVENGERS_1 --profile targeted

and when it finishes: `python3 src/RimMandrake/Utils/testq/retest.py passed <new job id> HARNESS_REPAIR_CAUSE_4847DE7F` exits 0 (the run is DONE, rows carry PASS/FAIL/SKIP, and none carries this cause). A FAIL verdict passes this item: a real FAIL is a verdict.

## negative control

`python3 src/RimMandrake/Utils/testq/retest.py passed J20261211T221839Z-28e13b HARNESS_REPAIR_CAUSE_4847DE7F` must exit 1 both before and after the fix: the original sighting still carries the cause. If it exits 0, the fix silenced the detector.

## forbidden

- heal: no retry, auto-restart or self-repair that turns the fault into a pass without removing its cause.
- tolerance: no widened timeout, threshold or budget that lets the same fault through unseen.
- drop the check: no removed row, chain, `retest.CAUSES` pattern or validity test; no row re-labelled to escape it.

## criteria

- the class is recorded on this item (note) with its evidence before the fix;
- `retest.py passed <re-run job> HARNESS_REPAIR_CAUSE_4847DE7F` exits 0 on a job run at the fix's sha;
- the negative control above exits 1.
