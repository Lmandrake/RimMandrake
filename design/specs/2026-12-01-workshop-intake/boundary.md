# Workshop ticket intake boundary

Code: the Work selection and brief dispatch in `src/RimMandrake/rimflow/list_dispatch.py`, the intake brief in
`src/RimMandrake/rimflow/list_shape.py`, and the Workshop bundle brief in `src/RimMandrake/rimflow/work_bundle.py`.
The operator still writes splits through `rimflow shape`. Earlier split and attempt records remain readable.

## ACCEPTS

Open Workshop tickets with a current decision row, including tickets without checks that qualify for intake and
older tickets admitted by their home. Workshop bundles can contain tickets with and without existing checks.

## DOES NOT SURVIVE

A run or a check that cannot read its inputs cannot decide that the ticket is stale. The launcher can require
intake and the written split can validate its fields and check result. The worker supplies the judgment about what
current code and rulings mean for the ticket.

## PROMISES

- **due-tickets-start-work-with-intake.** A due ticket starts a Work run with the current-code filter and shape
  instructions before the fix. Prior size does not authorize a new shape-only run.
- **old-tickets-start-the-ordinary-work-bundle.** The old-home path gives its members a Work Bundle brief that
  filters and shapes them before work. A ready ticket with a check and an old ticket of its home can share that run.
  Unreadable, held, or ambiguous items gain no automatic drop.
- **intake-respects-the-game-pause.** Under the standing one-mod rule (his ruling of 2026-12-02), an active game work
  pause holds a homeless intake launch when `game_work` reads it as a non-advancing mod's game work (paths or heading)
  or unreadable, and an unreadable pause holds any homeless ticket. A homeless ticket that is not game work, and work
  with a known pipeline or machine home, can still proceed.
- **a-working-run-can-record-a-route.** A shape split can still route a part to the Conductor or owner, with its
  ask and resumption condition. The ledger projection keeps that part visible after the worker ends.
