# BOUNDARY: one planet tile as one line, read and written whole through the bridge, Design Version 0.1.0

Code: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldStateCore.cs`, `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldStateTools.cs`.
Tests: `src/RimMandrake/Utils/selftest_world_state_core.py`, which builds the first file without the game and runs its units.
Bridge calls: `jawa/world_state_get`, `jawa/world_state_put`, `jawa/world_selection`. First user: the Map Table
(`design/specs/2026-12-28-map-table/boundary.md`), whose undo and replay need the exact state of a tile and not a guess at it.

## ACCEPTS (the only inputs this is built for)

- **a-tile-of-the-surface.** A tile of the planet's own layer. Orbit is not read.
- **the-running-game.** The second file runs only inside the game and is proven there: 21,872 tiles read, 28 edits of
  every kind undone and done again with no tile different (ArchBig, December 28).

## DOES NOT SURVIVE (not promised)

- **a-def-that-is-gone.** A biome, mutator or landmark that no loaded mod knows is refused with its name.
- **an-exact-pollution-after-a-save.** The game itself saves pollution as a short number: 0.5 comes back as 0.5000076.

## PROMISES (each one is owed a test of the same name)

- **a-tile-line-comes-back-whole.** Every field of a tile, its mutators in their order and a landmark name with any sign in it, survives the way to a line and back, in every locale.
- **a-bad-line-is-refused-with-its-cause.** A short line, a number that is not finite, a river distance over one byte, a link with no def, or a repeated mutator is refused, and the answer names the cause.
- **a-link-keeps-both-ends.** A write that would leave a river or road link on one tile only, between tiles that do not touch, or of two sizes is refused before anything is written.
