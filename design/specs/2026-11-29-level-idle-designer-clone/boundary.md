# BOUNDARY: the orphan sweep reads a role clone that holds what landed from other clones, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/role_launch.py` (`concepts_behind`, `level_idle_clone`, and their call in the decide
tick before `chain_sweep`). Found and fixed under item `RIMMANDRAKE_ADMIT_DIRECT_SUN_WITH_TREE_AND_MOUNTAIN_SHADE`,
written 2026-11-29. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_designer_chain.py`.

Why: DirectSun sat at Designer stage 5 for 14 h (2026-11-28 18:14Z to 2026-11-29 08:10Z). The coverage judge had
stopped the concept (`REFUSAL_NOTHING_COULD_EVER_PASS`), and the Conductor released one more look with
`coverage_judge.py release` in a seat clone, landed as 6670ac2d24. The Designer's role clone (`~/rm/roles/Designer` on
Archmagi) moves only when one of its own units runs `./sync`. The orphan sweep reads the concept states in that clone,
so it read `blocked` for good, and no unit started that could sync it. Measured on Archmagi: the role clone at
65cb81bf7d read `blocked`, origin/main read `ready` with one release; after `./sync` in the role clone it read `ready`.

## ACCEPTS (the only inputs this is built for)

- **a-stage-machine-role-with-its-own-clone.** A schedule row with `stage_machine: designer_stage`, `chain_stages`
  true and a `clone` that `role_clones.is_role_clone` accepts, decided by the dispatcher tick in a clone that the
  dispatcher keeps level with origin/main.

## DOES NOT SURVIVE (not promised)

- **a-tick-clone-behind-origin.** When the tick's own clone is behind origin/main, the comparison sees only what that
  clone holds. A release that has not reached the tick clone reaches the role clone one pull later.
- **a-difference-the-sync-cannot-remove.** When the role clone holds newer unlanded state, or `./sync` refuses to move
  it, the same difference is synced once and not again; a new difference syncs again.

## PROMISES (each one is owed a test of the same name)

- **idle-clone-levelled.** When no run of the role is live, and a concept's `stage.json` in the tick clone differs from
  the role clone's or is absent from the role clone, the decide tick runs `role_clones.sync` on the role clone once,
  before the orphan sweep reads it. The same difference is not synced again on a later tick; a new difference is. A
  clone with a live run is never synced. A failed sync, or a comparison that cannot read its files, raises one alarm
  `role:<name>:clone_level`. A clone that is not a role clone is never synced. A role clone folder that does not exist
  is no clone yet (the first launch of the role makes it): the tick does not compare it, does not sync it and raises
  no alarm. Red on the parent: no sync was asked.
- **cap-quiet-while-role-off.** While a switch stands on `role:<name>`, a concept at its daily chain cap gets no
  request and no `role:<name>:chain_cap` alarm (`role_launch.chain_ask`, `role_switched_off`), and the cap is not
  marked as said: with the role on again and the concept still capped, the alarm rings once. Red on the parent: the
  alarm rang 43 min after the role was switched off (incident roles-20261206003418).

## LIMITS

None.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
