# Build Ignition: Fire & Air 0.1.0

## spec

Use the locked [Ignition plan](../../../design/concepts/Ignition/plan.md), the contracts, the test table and
the walk stations. Start when the Conductor admits the version after its readiness list reads READY.
One holder builds the complete version through the report cards with its usual stops and independent looks.

## verify

`design/concepts/Ignition/tree.json` with accepted tree hash `335d76c4b45caf4c65f8f8e55880456fdddf91918aef0c959382c0afcbc69b89`.
Use `design/concepts/Ignition/version/test_table.json` for the ordered bar tests and
`design/concepts/Ignition/scenes.json` for their assertions, controls and entry points.

## criteria

- Pass the shipped-kernel and census checks and make each locked bar's selected scene runnable.
- Record each later card's evidence on the actual build. A new check catches its planted fault before acceptance.
- The first visit keeps one early-look save and grid key on the small list.
- All locked bars reach verdict through their table. The owner decides the walk.
