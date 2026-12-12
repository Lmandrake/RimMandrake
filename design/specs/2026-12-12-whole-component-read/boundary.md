# BOUNDARY: a read-only read of a map component's whole state, Design Version 0.1.0

Item `RIMMANDRAKE_READ_SHOCK_CELLS_INTO_FALLEN_WIRE_LOOK`. A live judge of GimmeSomeSlack's `sc_fallen_wire_curve_look`
(look `LOOK-GimmeSomeSlack-live_game-1-57d6d5`, 2026-12-12) could not decide the bar `fallen_wire_curves_onto_ground`. Its
last clause says that the cells where a fallen wire can shock a pawn are the cells where the wire is drawn. No read-only
read reached the 38 shock cells of `RM_MapComponent_Aerial` (`jawa/map_comp_read` wrote 12 entries of a collection) or the
points of the drawn wires (a list of objects inside a dictionary, written as type names).

Code: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderCore.cs` (`Render`, `Refusal`, `Cut`, the text
of a value) and `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchProofHookTools.cs` (`jawa/map_comp_read`:
its `limit`, `depth` and `cut`). The other readers of the render (`jawa/comp_read`, `jawa/thing_read`, `jawa/static_call`
in `JawaBenchCompanionProbeTools.cs`) keep the default. The judge's side, the contract key `comp_reads`, is a promise of
`design/specs/2026-12-01-stages-are-report-cards/boundary.md` (a-scene-contract-reads-a-map-component-whole).
Tests: `src/RimMandrake/bridgetools/selftest_render_core.py` (the units of `bridgetools/RenderCoreSelfTest` on the
production core, each with a planted fault that turns it red).

## ACCEPTS (the only inputs this route is built for)

- **a-member-of-the-current-maps-component.** `comp`, a substring of the type name of one map component of the current
  map, and `members`, field or property names of it (blank: every instance field).
- **a-limit-and-a-depth.** `limit`, the entries written of each collection, 1 or more (default 12), and `depth`, the levels
  of nested collections and objects written, 1 to 4 (default 1).

## DOES NOT SURVIVE (not promised)

- **a-collection-whose-enumerator-acts.** A collection is read by enumerating it. A mod's own collection type whose
  enumerator changes state would change it; the base library's collections do not.
- **a-getter-on-the-named-member.** A member that is a property is read by running its getter, as before. Below the member
  no getter runs, apart from `ToString` of a type that declares its own.
- **floats-in-the-text.** A number is written by its type's text; a type's own `ToString` may round (GimmeSomeSlack's `P2`
  writes two decimals).

## PROMISES (each one is owed a test of the same name)

- **a-default-read-writes-what-it-wrote-before.** With no `limit` and no `depth`, a read writes what `comp_read`,
  `map_comp_read` and `thing_read` wrote before 2026-12-12: the first 12 entries of a collection with ` (N total)` after
  a cut, a key/value pair, a nested collection and an object by their `ToString`.
- **a-whole-read-names-every-cut.** A collection with no more entries than `limit` is written whole, with no cut. A
  collection with more, at any level, is written to `limit` entries with ` (N total)`, and the reply's `cut[]` names the
  member. A reader that needs the whole collection stops on any name there.
- **a-deep-read-reaches-the-fields-of-nested-objects.** At depth 2 or more, a key/value pair is written `key => value`, a
  nested collection by its entries, and an object whose type has no `ToString` of its own as `{field=value, ...}` of its
  instance fields, to `depth` levels; a cycle ends at that depth. The game's own types (a Def, a Thing, a cell) are written
  as before, at every level.
- **a-limit-or-depth-out-of-bounds-is-refused.** A `limit` below 1, or a `depth` below 1 or above 4, is refused before
  the game is read.
- **map-comp-read-renders-through-the-core.** `jawa/map_comp_read` takes `limit` and `depth`, refuses them through
  `Refusal`, writes each member through `Render` with them, and names every cut member in `cut[]`; `ProbeRender` writes
  through `Render` with the defaults.

## LIMITS

- **depth, 4.** Danger: each level of a nested read multiplies the reply, and a reply that carries a map's object graph
  stalls the bridge on the game's main thread (a whole-map read is how the bridge livelocks the game:
  `jawa/inspect_string`'s note). Evidence of the need: the drawn points of a GimmeSomeSlack fallen wire sit four levels down
  (the dictionary, a cord's list of lays, a lay's fields, its list of points), 2026-12-12.

## Offline simulation: yes

The render is pure .NET with no game types (they come in through the leaf callback), so every rule runs offline on the
production file in `bridgetools/RenderCoreSelfTest`. Only the tool's main-thread read of a live map is left to the game.
