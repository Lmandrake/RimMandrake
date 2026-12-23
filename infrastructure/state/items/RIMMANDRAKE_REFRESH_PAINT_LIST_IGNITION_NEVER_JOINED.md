# The world-painting mod list lacks Ignition, which Baroque Biomes requires

## refs
file: infrastructure/state/modlists/ModsConfig.PAINT.RULED_2026-10-20.xml
file: infrastructure/state/modlists/PAINT.reasons.json
file: src/RimMandrake/Utils/selftest_paint_list.py

## spec
Pyrelands and The Sump, two parts of the joined Baroque Biomes, require `mandrake.rm.ignition` (Pyrelands since
2026-12-06, commit 74758fafc05). The painting list holds `mandrake.rm.biomes` and not Ignition, so a game started on the
painting list misses a required mod. The same test wants each member on `ModsConfig.FULL.LATEST.xml`, and that full list
does not hold Ignition either.

1. Save the full list again from a game whose mod list holds Ignition.
2. Put `mandrake.rm.ignition` before `mandrake.rm.biomes` in the painting list.
3. Give Ignition its reason in `PAINT.reasons.json`: need CLOSURE, kind dep, of `mandrake.rm.biomes`.

## verify
`python3 src/RimMandrake/Utils/selftest_paint_list.py` is red today with one failure: "CLOSURE gap: mandrake.rm.biomes
hard-depends on mandrake.rm.ignition, which is not a member".

## criteria
`python3 src/RimMandrake/Utils/selftest_paint_list.py` exits 0.
