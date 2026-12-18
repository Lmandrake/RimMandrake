# Saved quiet ranges with explicit map slots

Code: `src/RimMandrake/Utils/scene_modcheck.py`, `src/RimMandrake/LeaningScrub/colony_walk_range.py`, `src/RimMandrake/Utils/range_maps.py`, `src/RimMandrake/Utils/scene_range.py`,
`src/RimMandrake/Utils/range_live.py`, `src/RimMandrake/Utils/range_map_driver.py`,
`src/RimMandrake/Utils/selftest_range_maps.py`, `src/RimMandrake/Utils/selftest_static_game_state.py`,
`src/RimMandrake/Utils/selftest_scene_range.py`,
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeMapCore.cs`,
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs`,
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeTools.cs`,
`src/RimMandrake/bridgetools/selftest_range_map_core.py`,
`design/specs/2026-12-12-quiet-range-map-slots/boundary.md`.
Tests: `src/RimMandrake/Utils/selftest_range_maps.py`.
Command: `python3 src/RimMandrake/Utils/selftest_range_maps.py`.

## PROMISES

- **explicit_slots_preserve_single_map**: An omitted maps declaration keeps the
  existing single-map layout/protocol. Explicit slots name size, biome and a
  configured measured tile environment input, with every scene assigned once.
  Missing/duplicate tiles, unknown slots and oversized local layouts refuse.
  A slot never enlarges the declared250-cell maximum to make fixtures fit.
- **map_inputs_change_fingerprint**: Slot assignments, sizes, biomes and actual
  configured tile values contribute to the range fingerprint. A missing measured
  tile is unreadable, never guessed from a seed or selected automatically.
- **saved_map_identity_precedes_read**: Generation and emptying happen only
  before the baseline save. The record retains original mapId,tile,size,biome;
  load/read switches and validates the original before quiet,census,bind/read.
  Every slot has null and save/load checks; a missing/substituted map refuses.
- **inactive_maps_keep_needs**: Explicit holdNeeds tokens resolve over loaded
  maps: a ThingID or bare thingIDNumber first, else a pawn name (short, label or
  full, case aside); a token matching no pawn, or a name matching 2+ pawns, is
  refused naming the accepted forms and the candidates' ThingIDs, never dropped. Releasing the active
  bay's needs leaves every other map's original pawn held. Temperature/weather
  scope names the same explicit maps; old default current-map scope remains.
- **single_owned_firebreak_fits_actual_map**: A single hazardous bay whose
  ordinary neighboring-bay padding does not fit may use the existing eight-cell
  outer firebreak on its exclusively owned map. Every side retains all eight
  cells inside the actual declared bounds. Normal layouts retain their original
  positions; multiple bays and genuinely oversized scenes retain refusal.

Offline range: two250x250 maps carrying160x180 weather and96x96 colony fixtures,
wrong/missing identities and assignments, per-map coordinate overlaps, failed
generation/readback, inactive-map null faults, environment input changes and
single-map controls. Native generic selectors run their shipped C# without a
Unity player across map/pawn populations and missing/duplicate/ambiguous IDs.
The scope policy varies each selected map against every possible active-map
temperature/weather exclusion, including no exclusion. Absolute date is one
native global game clock: a time-disturbance scene releases its global pin for
all maps and reload restores the baseline afterward. No virtual per-map date
or replacement TickManager context is introduced. Inactive-map needs,
temperature and weather remain physically controlled during that disturbance.
Protocol fakes prove ordering and refusal, never game behavior. The permitted
lost originals, hidden staging calls and unprotected inactive pawns are zero.
No game, bridge, deploy or real save is opened by these offline tests.

The isolated-layout range varies both dimensions over the complete declared
3..250-cell scene range on250-cell maps, fire/smoke/explosion disturbances,
rectangular maps, exact eight-cell boundaries, oversized scenes and second-bay
controls. It changes neither the map size nor the existing neighboring-bay
separation rule. A224-cell isolated Vine bay fits with eight cells on each side.

## Contract

Optional `maps` is a list of `{name,size:[width,height],biome,tile_env}`.
Each scene assigns its primary slot with `map`; every actual configured tile
value is read before generation and enters the fingerprint. Optional
`tile_inputs` names additional measured environment inputs used by adapters
(for example the existing weather heading pair); exact values also enter the
fingerprint. A missing input refuses before fixture construction. These are
existing world tiles of the disposable test world, never a new world.

An adapter which stages additional maps returns `range_maps` with their native
`{name,mapId,tile,size,biome}` identities and restores home in finally. The
driver tracks every generation/drop while staging, requires every retained
generated map to be declared, and records their owning scene. Dropped control
maps do not become saved originals. All retained maps enter the native calm,
temperature/needs scope, the saved identity record and every subsequent null.
Read callbacks cannot generate/drop maps or select an unowned original.

Map switches close/re-arm the existing scene hand without a game reload,
validate actual map_info, and rebind the saved cast. Call wrappers on newly
created hands are removed on leaving the read. Rehearsal and a fresh driver's
visit load the original map IDs; the published summary retains these identities
and each null's actual map scope.

An explicit `aux_rects` list reserves additional same-map footprints.
`allow_map_edge=true` additionally permits dynamic edge footprints through
`session.range_claim_aux(rects)` during staging, before any edge write. Claims
remain inside actual map bounds, do not overlap another bay/scene claim, and
accumulate without dropping earlier claims. Save/load revalidates them. A needs
reader releases only its current owned bay/auxiliary cells; inactive maps keep
their original needs held even at identical coordinates.

Native arm success alone proves no control. Both one-map and explicit-map
drivers read actual control statuses, refuse COULD NOT ARM/REFUSED, and require
the declared weather/needs hold or deliberate exception. Native map scope and
the active weather/temperature exclusion are read back. Date scope is recorded
as global; only physical per-map weather/temperature fields differ by map.

## Evidence,2026-12-12

Observed REDs: the old shared-plane layout refused160x180+96x96 on250x250;
the old fingerprint ignored changed measured tile inputs; inactive-map scope
was absent; a success=true partial calm arm was accepted; a new hand retained
the closed read's wrapper; map re-arm dropped saved cast bindings; a later
auxiliary claim dropped an earlier owned footprint. Each regression is now
green through the production driver and scripted native protocol.

The shipped generic C# selector/exclusion policy passes2148cases without Unity,
covering selected IDs across map populations, missing/ambiguous IDs, canonical
and numeric aliases, and equal/unequal active exclusions. The four Python
promises include auxiliary identity loss, fresh-driver visit, all-map nulls,
read-generation refusal and active weather/temperature/global-time controls.
Existing quiet-range55tests, static-state171checks, and calm-profile11checks
plus all24fault plants pass. Actual1.7 companion compilation with the Windows
.NET10 SDK has0warnings/errors, an own-DLL-only bundle and embedded source hash
`f5d7edf3f29a5ffd`. This is build/protocol evidence; no live behavior is claimed.

Before the internal-reload repair: vary the active scene across both original slots and every weather/temperature/time disturbance. A reader branch loading its own original save must return to that scene map, rebind original IDs, and restore all-map quiet scope and the exact active exception before any clock advance. The same policy applies to colony/home ports and RangeBridge reloads. A default one-map adapter keeps its previous reload path. This extends saved_map_identity_precedes_read and inactive_maps_keep_needs; no new promise is added.

Before the fresh-map ownership repair: vary generation receipts across explicit fresh=false, pre-existing=true and absent freshness facts, for both primary slots and adapter-created auxiliary maps. Only wasAlreadyGenerated=false establishes a new range-owned map. A pre-existing or unread receipt refuses before selection, emptying, fixture writes or an ownership record. This extends saved_map_identity_precedes_read; no new promise is added.
