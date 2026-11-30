# Biome definition sheets — the grammar

_Owner + BENCH, 2026-09-05. Owner: "Pick principles that drive the local reasoning
and then populate to them... make biomes that radiate a powerful artistic theme and
pseudo alien biological reasoning."_

🔴 **A biome's definition sheet is `design/Jawa/worldbuilding/biomes/<biome_name>.md` — that
one file, and it is what "the per-biome spec sheet" means** (owner, 2026-09-23, confirming the
convention this README had never written down). It carries the biome's definition, measurements,
planetary position, driving forces, terrain, temperature, its adapted biology and its hard bans —
the nine fields below. ⛔ Do not go looking for a separate per-biome specification document: there
isn't one, and hunting for it has cost a session.
🔑 **For the 22 biomes whose design was rewritten (each has a `design/concepts/<Biome>/rewrite_choices.md`), the design
is now `design/concepts/<Biome>/design.md`.**
The old sheets of 21 of them were deleted from this folder on 2026-11-28 (the Rust Cathedral's `the_rust_cathedral.md`
stays). What each rewrite kept and lost is in `design/concepts/<Biome>/rewrite_choices.md`, and
`design/RimMandrake/old_biome_files_deleted_2026-11-28.md` maps each old file to its last commit. The sea sheets and
the other sheets still in this folder keep the rule above.

Its companion `rosters/<biome_name>.json` is the
machine-readable species roster **derived from** the sheet (see *The sheet drives the roster*),
never a rival to it. Dated files like `warscar_turn3_development_2026-09-30.md` are **sitting
records** — the transcript of one design session, authority for what it ruled, not the sheet.

🔑 **The canonical worldmap CSV is `world/ASHKARR_WORLDMAP_tiles.csv`, always.**
Any `*_VIVIFIED_*` or `*_DRAFT_*` bundle under `world/` is a dated snapshot that
goes stale the moment the canonical CSV changes under it — never cite one in a
biome sheet for a region name or biome key (`STALE_VIVIFIED_WORLDMAP_CITED_1`).

## The generative rule: **energy regime × local anomaly**

Two measured facts about Ash'karr drive everything (`the_one_map.md`):
1. The tidal lock is a **POINT**, not a latitude band — θ=0° substellar, θ=180°
   antistellar, the torn seas around **θ 63-117°**.
2. 🔴 **Concentric biome rings about the substellar point are FORBIDDEN.** A
   bullseye planet is explicitly ruled out.

Those two are in tension: the physics wants rings, the aesthetics forbid them. That
tension IS the design engine:

> **θ sets the ENERGY BUDGET. TEMPERATURE sets what METABOLISM is possible.
> A local ANOMALY sets the IDENTITY.**
> Rings never form because the anomalies are scattered.

**Three axes, not two (owner, 2026-09-05):** temperature is *similar to θ but
independent of it* — altitude, wind, water and venting all decouple the two. It is
its own axis because it decides two things θ cannot:
1. **Which metabolisms are chemically available at all** (a reaction that runs at
   40 °C may simply not run at −40 °C, whatever the energy budget says), and
2. **Which non-biological processes are at work** — frost shatter, evaporation,
   sublimation, clathrate stability, what the wind can carry.

A biome is a *reasoned intersection* of a regime, a temperature, and an anomaly.

**Energy regimes** — deep dayside (eternal noon, no diurnal cycle at all) · mid
dayside · **terminator band** (permanent low-angle light, the water, and the
Stormwall, where the two wind cells meet: world definition §2c) · deep nightside (eternal dark, geothermal only).

**Anomalies that break the ring** — water · volcanism/vents · altitude · impact
scars · chemistry · wind corridors · and, uniquely to this world, **ancient wreck
fields**: on a scavenger planet, crashed tech is a legitimate ecological substrate.

A biome is a *reasoned intersection* of one regime and one anomaly. If you cannot
name both, the biome has no driving force and its art will drift ordinary — which
is exactly what went wrong with the poison forest.

## The lanes doctrine

Travel on Ash'karr runs on **lanes**: in a hostile biome, safe movement is a
named, ownable, contestable STRUCTURE, never open ground. The motif is
deliberate and recurs across the sheets — the Fever Wood's **boughways**
(canopy roads with tolls, the ground left to the brave and the poor,
`design/concepts/FeverWood/rewrite_choices.md` (old Fever Wood sheet; deleted 2026-11-28)), the Greentide's **root causeways** (the giants' roots
are the road system, and the fights happen on it, `design/concepts/Greentide/rewrite_choices.md` (old Greentide sheet; deleted 2026-11-28)), the
Sump's poured-tar **mouse-lines** (`design/concepts/TheSump/rewrite_choices.md` (old Sump sheet; deleted 2026-11-28)), the Grey Deep's **pillar
navigation** (the masons' salt pillars as the only bearings in the murk,
`the_grey_deep.md`), and the dayside's **oasis strings** (caravan travel
pegged to water, the tirbak as its mount, `design/concepts/WeepingStones/rewrite_choices.md` (old Weeping Stones sheet; deleted 2026-11-28; §12 and the claim law kept verbatim in design/concepts/WeepingStones/old_text_carried_2026-11-28.md)). It is named
here once so future content — quests, raids, roads, caravan events, dungeon
approaches — **cites the motif rather than reinventing it**: when a new biome
or mechanic needs movement, ask first *what is this biome's lane, who owns
it, and what does walking off it cost?*

## The sheet template (nine fields)

1. **What it is** — one paragraph, the place as a person would describe it.
2. **Planetary position** — the θ band + the anomaly. *(Added: this is what makes
   the reasoning derivable rather than decorative.)*
3. **Driving forces** — the physical/chemical engine, in one sentence.
4. **How the biology adapted** — the consequence. Mechanism, not adjectives.
5. **Always true** — invariants.
6. **Never true** — 🔴 HARD BANS, written checkable (owner's ruling): a linter must
   be able to flag a def that violates one.
7. **Uniquely available** — what only this biome gives the player.
8. **Inhabited objects** — what structures, ruins and wrecks occur, and why here.
9. **Artistic theme** — palette, silhouette language, quality of light. The thing
   that makes it *radiate*.

## The sheet drives the roster (owner's ruling)

The definition is the **admission test**. Nothing lives in a biome that its
reasoning does not justify — flora and fauna are populated TO the principles, not
inherited from whatever mod shipped them. Two standing bans apply everywhere:

- 🔴 **The recognizability rule** (`creature_recognizability_rule.md`): if a player
  can instantly name what it is meant to be, it does not belong on this planet.
- 🔴 **THE LUSH RULE, three-part** (owner, 2026-09-05 — corrected; an earlier
  "lush = water-high biomes" phrasing was WRONG and is struck):
  1. **Dayside: lush exists ONLY along rivers and coasts.** It is a THIN LINE on
     the map, never a region — a green edge against the vast empty dune. Away from
     water there is nothing.
  2. **The terminator is NOT lush. It is SOLITARY.** Its character is sparse,
     lonely and singular; never write it as an abundant green belt.
  3. **The nightside has a DIFFERENT definition of lush** — dense, but built of
     very alien life forms rather than green plants. A future nightside-lush biome
     is the owner's stated intent.


## 🔴 The Star Wars icon carve-out (owner, 2026-09-05)

> "Iconic Star Wars status protects completely."

The recognizability rule disqualifies **terrestrial** referents, never in-universe
ones. A bantha, a dewback, an astromech reading as exactly what it is *is the
campaign working*, not a violation. Iconic Star Wars creatures and droids are
exempt from the cut rule outright — and their recognizability is an asset to be
sought, not a defect to be corrected.

---

## Progress — which biomes are defined (updated 2026-09-05)

The owner works these **one at a time, in conversation**: BENCH opens with where the biome
stands and a proposed driving mechanism, the owner rules and adds, one more pass, done.
Order is by **similarity — slowly vary** (owner, 2026-09-05).

| sheet (a `design/concepts/` design replaced its old sheet here on 2026-11-28) | biome def | status |
|---|---|---|
| `design/concepts/Cauldron/design.md` (the old Cauldron sheet was deleted 2026-11-28) | `Cauldron` | ✅ done |
| `design/concepts/Stillsand/design.md` (the old Stillsand Dune Sea sheet was deleted 2026-11-28) | `ExtremeDesert` → `RM_Stillsand` — the Dune Sea is a REGION within the Stillsand, not a biome (owner, typed, 2026-09-27, `STILLSAND_DESIGN_SITTING_1` Q13) | ✅ done |
| `terminator_sea.md` | Twilight Sea + Grey Sea (`RUT_TwilightSea`/`RUT_GreySea`, `LIQUID_BIOMES_MAP_1`) | ✅ sheet done for these two; ⚠️ **this row previously said "the three seas" — the Scald is the third and has NO biome sheet** (checked 2026-09-06, `LIQUID_BIOMES_MAP_1_RECONCILIATION.md` §2); `terminator_sea.md` uses the Scald only as a comparison foil, it does not define it |
| `design/concepts/SleepingIce/design.md` (the old Sleeping Ice sheet was deleted 2026-11-28) | `RUT_SleepingIce` (own def, inherits vanilla `IceSheet`; 802 tiles MEASURED — the deep-night highland) — FROZEN 2026-09-24, carries the world until Phase B's repaint; content now lives in the standalone `mandrake.rm.sleepingice` mod's own `RM_SleepingIce` (`NIGHTSIDEICE_RM_MOD_BUILD_1`) | ✅ first pass 2026-09-05; **second pass 2026-09-06** — dirty ice, the thaw pulse, tunnelers, the six reconciliations; first-pass ecology unchanged |
| `fall_line.md` | **injection layer** over `ExtremeDesert` | ✅ done — no new BiomeDef |
| `design/concepts/Stillsand/design.md` (the old Stillsand Deep Desert sheet was deleted 2026-11-28) | `ExtremeDesert`, far ring | ✅ done |
| `design/concepts/LongShade/design.md` (the old Long Shade sheet was deleted 2026-11-28) | `Desert` | ✅ done |
| `design/concepts/LeaningScrub/design.md` (the old Leaning Scrub sheet was deleted 2026-11-28) | `AridShrubland` | ✅ done 2026-09-05 |
| `design/concepts/Wastes/design.md` (the old Wastes sheet was deleted 2026-11-28) | `Wasteland` | ✅ done 2026-09-05 — the dryland ladder is complete |
| `design/concepts/Abyss/design.md` (the old Abyss sheet was deleted 2026-11-28) | `AB_RockyCrags` (Abyss, 1,170 tiles MEASURED on V26 — earlier "1,225" and "4,440" here were stale; the sheet's own §0 is the number's home) | ✅ done 2026-09-06 — donor content incorporated wholesale, the Dark's physics ratified |
| `design/concepts/TheRot/design.md` (the old Rot sheet was deleted 2026-11-28) | `AB_MycoticJungle` ("The Rot", owner-named; 1,939 tiles MEASURED) | ✅ done 2026-09-06 — the planet's gut; nightside-lush honored; gene-reactor mechanic RESERVED for `AB_GelatinousSuperorganism` |
| `design/concepts/GelatinousSlime/design.md` (the old Slime sheet was deleted 2026-11-28) | `AB_GelatinousSuperorganism` ("The Slime", owner-named; 96 tiles MEASURED) | ✅ done 2026-09-06 — the living registry; Assailant-sibling of The Rot; gene machine, slime rain, Slime Pit |
| `assailant_weapon_remnants.md` | `HorrorWastes` ⛔ DISSOLVED · `AB_OcularForest` → the Overdrive site | ✅ ruled 2026-09-06 — neither is a biome: Horrors = raiding faction + injected dungeons; Ocular = named site + custom dungeon |
| `design/concepts/Contagion/design.md` (the old Contagion sheet was deleted 2026-11-28) | `AB_OcularForest` ("the Contagion", owner-named; moves to the peaks above the green — placement item open) | ✅ done 2026-09-06 — the weapon at open throttle; the UV cage; the Burn and the Bloom |
| `design/concepts/BlueDesert/design.md` (the old Blue Desert sheet was deleted 2026-11-28) | `BiomeGRimond` ("Blue Desert", name kept; Deadstone's receiving ground as a lobe mosaic) | ✅ done 2026-09-06 — the phase boundary; hydrocarbon biology; the ice hands up the weapon; 🔴 no bullseye |
| `the_propane_lakes.md` | `AB_PropaneLakes` + Umbra, the antistellar cap (1,589 tiles MEASURED) | ✅ done 2026-09-06 — two solvents; the reconnection aurora and the electrojet tap; the terramanufacture history; the war lab and the crater ending |
| `design/concepts/LanternDeeps/design.md` (the old Lantern Deeps sheet was deleted 2026-11-28) | `BMT_CrystalCaverns` ⛔ NOT a worldmap biome — an **injected underground layer** beneath any ≤ −40 °C nightside map | ✅ ruled 2026-09-06 — lanternstone, kyber, the Shard-minds in the dead's technology, the mindstone race; the surface tiles re-homed to the ice sheet and the Blue Desert |
| `BMT_FungalForest` | ⛔ DISSOLVED 2026-09-06 (an underground def wearing 425 surface tiles) | raided into `design/concepts/TheRot/rewrite_choices.md` (old Rot sheet; deleted 2026-11-28; §7b kept verbatim in design/concepts/TheRot/old_text_carried_2026-11-28.md) §7b (the spore-warfare kit, fungal materials, marsh fungi); tiles merge into the Rot (and the Wasteland at Sootreach sector 9) — `FUNGALFOREST_RAID_MERGE_1` |
| `design/concepts/CrackedLands/design.md` (the old Cracked Lands sheet was deleted 2026-11-28) | `ZBiome_Badlands` ("the Cracked Lands", owner-named; 1,086 tiles MEASURED) | ✅ done 2026-09-06 — the flood; soil in the shade; the fliers' feeding country; Moisture Farmers only; the roads. **Enrichment backfilled 2026-09-06** — time-sorted bestiary; water chimes; discovery surveys; NEVER-the-bottom; explosive growth ruled world-wide (`EXPLOSIVE_PLANT_GROWTH_1`) |
| `design/concepts/WeepingStones/design.md` (the old Weeping Stones sheet was deleted 2026-11-28) | `ZBiome_DesertOasis` ("the Weeping Stones", owner-named; 236 tiles MEASURED) | ✅ done 2026-09-06, enrichment included — dew+relic engine; biome+landmarks architecture; the truce and the claim law; the comb convergence; the recapture ladder; seep oases; the singing vanes |
| `design/concepts/Greentide/design.md` (the old Greentide sheet was deleted 2026-11-28) | `BiomeCypreJungle` ("the Greentide", owner-named; 191 tiles MEASURED, all river) | ✅ done 2026-09-06, four rounds, enrichment included — water is the only argument; STEAM and the Roil; NO truce; the dying river and its graves; blowers, domes, the habitable band; the Greatboles; owner: "I really like how this one turned out" |
| `design/concepts/Webwork/design.md` (the old Webwork sheet was deleted 2026-11-28) | `AB_FeraliskInfestedJungle` ("the Webwork", owner-named; 172 tiles MEASURED, bimodal rain) | ✅ done 2026-09-06, two rounds — the drunk river; a biome-sized creature of shade; the Wyyyschokk/Feralisk canon; the light-moat; Shokkweave IS hyperweave, sole source; the three wars; NOT the Greentide, by inversion. **Owner+nest sitting 2026-09-23/24** (`webwork_owner_and_nest_2026-09-23.md` + flora/fauna rosters): invented `RM_Ollathrix` owner (Wyyyschokk becomes its Utinni skin), thrixweave, nest on every map, egg economy + campaign black market; all 16 rulings in §0/§6 |
| `design/concepts/Warscar/design.md` (the old Warscar sheet was deleted 2026-11-28) | `Scarlands` (name kept; 🔑 vanilla Odyssey, not a mod; 90 tiles MEASURED, all in the Scorch) | ✅ done 2026-09-06, two rounds — the Rakatan last stand (🔴 lore PARTITIONED §P/§GM, reveal-gated); the visible defense with no enemy; Glowers, plated grazers, the mynock comes home; rainbow pools; reclaimable droids; the curse as mechanics |
| `the_rust_cathedral.md` | `AB_MechanoidIntrusion` ("the Rust Cathedral"; 236 tiles MEASURED, one region, 211 flat — the plateau IS the works) | ✅ done 2026-09-06, two rounds, mostly ASSEMBLY of ruled canon (defers to `reconciled_lore/03_deep_history.md`) — 🔴 lore partitioned; naming settled (Forsakens=Rakatans=Ancients, Sentinels=mechanoids, Arsenal=faction); the hum; coolant canals + eels; living bolts; wall ladder; kyber-mind §GM |
| `design/concepts/Miasma/design.md` (the old Miasma sheet was deleted 2026-11-28) | `AB_MiasmicMangrove` ("the Miasma", owner-named; 92 tiles MEASURED, the deltas) | ✅ done 2026-09-07, three rounds — the lifeboat at the drain; breath-tide + moving salt line; the Working (no gene machine — the Slime's); fever-forged; rainbow flora that never lies; the attar; Wildsteam worship-pilgrimage |
| `design/concepts/FeverWood/design.md` (the old Fever Wood sheet was deleted 2026-11-28) | `COMIGO_GreaterSwamp_Tropical` ("the Fever Wood" — region name; def-label call at freeze review; 60 tiles MEASURED) | ✅ done 2026-09-07, one round + ratification — the held breath; water from below; the causeway vs the water; the sekkulaath (one aquifer, one creature; named and ambient since 2026-09-23, the whole animal rises only in the crater event, 2026-10-10); anti-Miasma by design |
| `design/concepts/TheSump/design.md` (the old Sump sheet was deleted 2026-11-28) | `AB_TarPits` ("the Sump", owner-named; 62 tiles MEASURED, night edge, elev 1 m) | ✅ done 2026-09-07, two rounds — the trap that remembers; R-H9's tar (Pyrelands-made, Sump-collected); the moat trade and Junker stations; the tar beast (third of the Patient family); sump-mice; wick-gardens; booby traps outweigh remains |
| `the_pyrelands.md` | `ZBiome_Grasslands` ("the Pyrelands", ruled 2026-08-15; 226 tiles MEASURED) | ✅ done 2026-09-07 — assembly on the fire canon + the built FireEcology mod; Rakatan quickgrass; four igniters (lightning, fire-hawks, furnace-beasts, deliberate hands); flame harvest, fire raids, the Sun-Debt reconciliation |
| `design/concepts/TheForge/design.md` (the old Forge sheet was deleted 2026-11-28) | `Volcano` 5 + `LavaField` 8 + `AB_PyroclasticConflagration` 31 — **one sheet, one massif** ("the Forge", owner-named) | ✅ done 2026-09-07 — the only unstolen fire; foundry towers (the god-project's smeltery, 🔴 partitioned); boiling closed rain; Beldons + tibanna; 🔴 the Imperial gas embargo as a campaign clock; two faiths, no correction |
| `the_scald.md` | `RUT_TheScald` (312 tiles, the dayside crater sea at arc ~35; FOUNDRY's waiting def now has its soul) | ✅ done 2026-09-07 — the boiler of the dayside; fouled heart, clean breath (the Contagion as the distillery's filter stage); crowncarpet mats, bottom-walker herds, silver shoals, bubble-sailors; the two-faith shore; salinity ruled fouled-not-toxic |
| `the_grey_deep.md` | the bottom of `RUT_GreySea` — design done, 🔵 implementation deferred to the diving mods (standing ruling) | ✅ done 2026-09-07, two rounds — the statuary; brine pools with shores; the pillar forest; the crusted ill-tempered giant; the ossuary shrimp; the soluble-mineral treasury |
| `the_twilight_deep.md` | the bottom of `RUT_TwilightSea` — design done, 🔵 implementation deferred to the diving mods | ✅ done 2026-09-07 — the last ordinary sea; the mat as roof (why the Twilight outlives the Grey); skylights; kelp forests + real crowding (scoped below the roof); dry-looking bottom rivers; 🔴 the Deepwater Compact revealed as ark-keepers, dwellings in v1, full settlement 🔵 v2 |
| **THE CAMPAIGN IS COMPLETE** | — | 🏁 **Every biome on Ash'karr — land, sea, and sea-bottom — has a ratified sheet** (2026-09-05 → 2026-09-07). Remaining sheet-adjacent work rides the items: the full plant-and-animal assignment pass, the mechanics kits, the Wednesday canon propagation, and the deferred diving-mod implementations. |
| `wreck_fields.md` | — | ⛔ superseded by `fall_line.md` |

### 🔑 The dryland ladder is ONE number: the sun's angle

Sun elevation is `90 − arc`; insolation scales as its sine. This is the instrument that
generated the deep desert and desert sheets and it should generate the rest.

| biome | sun above horizon | insolation vs overhead | shadow length | hilliness | temp |
|---|---|---|---|---|---|
| `ExtremeDesert` | 47.4° | 74% | 0.9× height | 1.0 | 48.3 °C |
| `Desert` | 14.4° | 25% | 3.9× height | **2.0** | 24.5 °C |
| `AridShrubland` | 9.2° | 16% | 6.2× height | 1.0 | 20.9 °C |
| `Wasteland` | −9.9° | 0% | — | 1.0 | 0.5 °C |

**Deep desert** = absence (distance from water). **Desert** = the shade economy, because the
terrain is hilly enough to cast shadows and the sun is high enough to make them matter.
**Arid shrubland** = where the shade economy *ends* — the terrain flattens again and the sun
drops to 16% of overhead, so nothing has to hide any more. **RULED 2026-09-18** (owner card,
worldmap docs pass: "Ratify the hinge") — this IS the dryland-ladder hinge; the sheets were
already written to it, so nothing repaints.

### Arid shrubland — done

Sheet: `design/concepts/LeaningScrub/design.md` (the old Leaning Scrub sheet of 2026-09-05, three passes, was deleted 2026-11-28). The taint question resolved by the
Hadley-cell ruling: the stormwall's toxins precipitate AT the terminator, so the fog reaching
the shrubland is the last **clean** water on the approach. The def's scatter is owed to the
band mend (in the sheet's Owed section) — plume-painted, never a bullseye, folding into
`WORLDMAP_DESERT_BAND_REPAIR_1`.

## The enrichment pass — standard since 2026-09-06 (owner: "I think we skipped this step")

A sheet is not done at field 9. Four more, written in the same conversation loop
(owner's pass owed on all of it), with `design/concepts/WeepingStones/rewrite_choices.md` (old Weeping Stones sheet; deleted 2026-11-28; §12 and the claim law kept verbatim in design/concepts/WeepingStones/old_text_carried_2026-11-28.md) and `design/concepts/CrackedLands/rewrite_choices.md` (old Cracked Lands sheet; deleted 2026-11-28)
as the worked examples:

10. **Bestiary sorts** — what KINDS of animals the engine produces, and how they
    divide the biome (rings in space, phases in time…). Sorts are the deliverable;
    per the owner's sequencing rule, actual animals wait for the full
    plant-and-animal assignment pass and any named now are gravy. Grade the standing
    cast (MEASURED off `design/Jawa/fauna/cast_assignment.csv`) against the sorts.
11. **Unique items, furniture, structures** — the engine made ownable and buildable:
    signature materials, trade goods, item-as-quest-seed, the structure ladder.
12. **Faction faces** — how each faction expresses itself here, derived from ruled
    doctrine (water states, settlement bans), never invented free.
    Plus **weather-and-sound** (field 4b/10b where the sheet lacks it): the engine as
    weather, and what the place sounds like — every biome so far has earned a
    signature instrument or silence.
