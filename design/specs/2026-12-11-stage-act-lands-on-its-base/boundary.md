# Boundary: a tick act lands a stage move only on the record it read

Code: `land_base`, `LAND_BASE_MOVED`, `_OriginMoved` and the default landing of `_move_and_land` in
`src/RimMandrake/rimflow/maturation_autonomy.py`, and `expect_base` (`LAND_EXPECT`) in
`src/RimMandrake/Utils/land.sh`. Tests: each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_stage_act_lands_on_its_base.py`. Item
`RIMMANDRAKE_RUN_LOSS_TRIAL_C_LOSE_RESULTS_IN_SCRATCH`.

The failure, found by trial C on 2026-12-11 (`design/specs/2026-11-29-one-week-of-mods/trial_c_result.md`): the
Maturation tick's acts (autocard, autoexit, autovisit, autogameonly) land with `land.sh -m`. That mode puts the clone's
own bytes of each path on origin's tip, so it merges nothing. When the tick's clone did not see origin's newer stage
record (its sync was refused), a replayed act wrote its stale record over origin's. A run's `in_game -> in_game` move
that had landed in between was erased from the record. Archmagi's dispatch clone read `sync: REFUSED` at 5:52 PM PST
on 2026-12-11, so a refused sync is a real state.

Offline simulation: no. This code is a landing guard, not a state machine. The tests run the real land.sh and the real act
on real git repos in a temp folder.

## ACCEPTS (the only inputs this is built for)

- **a-tick-act-landing.** `_move_and_land` with no `land` function of the caller's: its own land.sh landing of the
  files that one stage move wrote under `design/concepts/<mod>/`.
- **a-land-expect-list.** `LAND_EXPECT` in land.sh's environment: lines `<blob> <path>`, where blob is a git blob id
  or `absent`.

## DOES NOT SURVIVE (not promised)

- **a-caller-land-function.** A caller that passes its own `land` (the selftests) lands as that function does.
- **the-mod-ledger.** The mod ledger's files (`design/concepts/<mod>/ledger/`) carry no base: its shards are
  union-merged, and its views are printed from them.
- **a-stale-clone-stays-stale.** A clone whose sync stays refused gets no act landed until it syncs. This page keeps the
  record whole. The stale clone is the tick's own reading (`stale_clone_line`).

## LIMITS

- None of its own. land.sh's git calls and its push keep their own limits.

## PROMISES (each one is owed a test of the same name)

- **an-act-on-a-stale-clone-never-overwrites-origins-record.** When origin changed a file that the act writes since
  the clone read it, the act lands nothing. `_move_and_land` puts every file back byte for byte and raises
  `MovedMeanwhile`, so the tick reads the row as `settling`, with no failed try. Origin keeps its record.
- **an-act-on-a-level-clone-lands-as-today.** On a clone level with origin, the act lands its move as before.
- **land-expect-refuses-a-path-origin-changed.** land.sh with `LAND_EXPECT` exits 2 and pushes nothing when origin's
  tip holds other bytes at a named path, or any bytes where the line says `absent`. The refusal names the path. The check runs on
  each landing commit that land.sh builds before a push, so a push that lost a race to origin is checked again. When every line holds, it lands.
- **a-landing-without-expect-lands-as-today.** With no `LAND_EXPECT`, land.sh lands as before.

Later lists beside this page: `polish.md`; `next_version.md` (none yet).
