# Ignition Absorb Census — One Page

- **Work item:** `RIMMANDRAKE_CENSUS_EVERY_SMOKE_WIND_GAS_MENTION_IGNITION_ABSORBS_THEM`
- **Date:** 2026-12-01
- **Full row table:** `design/specs/2026-12-01-ignition-absorb-census/census.tsv`
- **Counter & scanner:** `design/specs/2026-12-01-ignition-absorb-census/census.py`
- **Owner's words (about 8:42 PM PST 2026-12-01):**
  > "We also need to absorb ALL the many smoke, wind, and gas mentions throughout the other biomes and mods. That's a big part of this mod too... explosive knockback for example."

---

## 1. The Census: Coverage, Method, and Counts

Every count below comes from `census.py` (`coverage`, `scan`, and `count --strict`), never from scrolling.

### Scope and Coverage

| Area | Scope scanned | Tracked files | Present in clone | Missing | Raw keyword hit files | Raw hit lines | Real mentions kept |
|---|---|---:|---:|---:|---:|---:|---:|
| **Code (`code`)** | `src/RimMandrake/`, `src/RimStarWars/`, `src/RimUtinni/` (all `.cs`, excluding `rimflow`, `Utils`, `bridgetools`, `RimDefDump`, `LoadTracer`, `NullTexTrace`, `Tests`/`Selftests`, `obj`/`bin`) | **2,966** MEASURED (`census.py coverage`) | **2,966** MEASURED | **0** MEASURED | **1,458** MEASURED (`census.py scan`) | **13,257** MEASURED | **243** MEASURED (`census.py count`) |
| **Defs & Patches (`defs`)** | Same `src/` trees (all `.xml`, excluding `About.xml`, `LoadFolders.xml`, tooling/tests) | **2,969** MEASURED (`census.py coverage`) | **2,969** MEASURED | **0** MEASURED | **1,329** MEASURED (`census.py scan`) | **7,029** MEASURED | **128** MEASURED (`census.py count`) |
| **Design Text (`design`)** | All `design/` `.md`/`.txt` (all 45 `design/concepts/` folders including held mods & every `version/next_version/`, all non-Ignition `design/pre_design_concepts/`, `design/Jawa/`, `design/RimMandrake/`, `design/RimUtinni/`, `design/RimStarWars/`, `design/specs/`, `design/MOVING_DUNES_DESIGN.md`, `design/V2_DREAMS.md`; excluding `in_game/`, `evidence/`, `art/`, `validation_walks/`, and this census folder) | **3,262** MEASURED (`census.py coverage`) | **3,262** MEASURED | **0** MEASURED | **2,253** MEASURED (`census.py scan`) | **28,452** MEASURED | **78** MEASURED (`census.py count`) |
| **Total** | All three areas | **9,197** MEASURED | **9,197** MEASURED | **0** MEASURED | **5,040** MEASURED | **48,738** MEASURED | **449** MEASURED (`0` errors, `0` PENDING) |

**Search words (`census.py`, 43 stems):** `smoke`, `smog`, `soot`, `haze`, `fume`, `gas`, `vapour`, `vapor`, `miasma`, `spore cloud`, `wind`, `gale`, `gust`, `breeze`, `storm`, `draft`, `draught`, `updraft`, `plume`, `ash`, `ember`, `cinder`, `fire`, `burn`, `ignite`, `ignition`, `flame`, `blast wave`, `shock`, `whoosh`, `choke`, `cough`, `suffocat`, `breath`, `lung`, `mask`, `vent`, `geyser`, `chimney`, `steam`, `scald`, `spark`, `smoulder`, `smolder`.

**Dropped decorative hits and false friends:** Every raw hit was read in context and dropped when the word was UI/code noise, planet/folder naming, or prose decoration:
- **Code (`1,458` hit files -> `243` rows across `56` mods):** dropped **~1,215** hit-bearing files ESTIMATE (remainder of `1,458` files after `243` rows in `~160` kept files) consisting of UI `Window`/`DoWindowContents`, pawn `Drafted`, `LayerMask`/bitmasks, weapon/event `fire`, `Ash'karr` strings, FlowWorks hose winding, `LuminousPigment` "Deepfire", `AtmosphericBase` lamp-colour palettes (`Breath`/`Spark`/`Ember`), `GravshipLanding` fog-of-war, `BeskarArmorer`/`CathedralPass` Imperial suspicion `heat`, `SWBestiary` `CompKilnBelly`, and the `Miasma` namespace name.
- **Defs (`1,329` hit files -> `128` rows):** dropped **526** hit-bearing files (`2,457+` raw lines plus `1,327` decorative thought-text lines in `PawnFlavorPhase2_ThoughtDef.xml`) MEASURED in `RimStarWars` + `RimUtinni`, and **~675** hit-bearing files (`~1,900+` defs) ESTIMATE in `RimMandrake` (`Ash'karr`, `Smokeleaf`, boilerplate `Flammability`/`ArmorRating_Heat`, `AtmosphericBase` lamp palettes, electric `CompHeatPusher` machines, non-airborne venoms/shocks, `lunge`/`soothe`/`gaskets`/`flamboyant`).
- **Design text (`2,253` hit files -> `78` rows):** dropped **423** pipeline/process spec directories wholesale MEASURED, plus **962** false-friend occurrences MEASURED across the `482` concept/biome/pre-design files (`draft`/Draftprints `395`, `window`/windfall `234`, `Wildsteam`/Steam Workshop/Stormtrooper `89`, weapon/trigger `fire` `53`, `Ash'karr` `44`, electric `shock` `28`, `Miasma` folder `28`, `lunge`/sloghog `cough` `25`, poetic `breath` `22`, alpha `mask` `18`, other prose `26`) and **4,989+** false-friend hits MEASURED across `design/Jawa/` + `design/specs/` + `design/RimMandrake/` (`window` `3,478`, `draft` `602`, `Ash'karr` `370`, `Steam` Workshop `268`, trigger `fire` `189`, context `burn` `37`, art `mask` `26`, `smoke test` `19`).

**Could not be read (`UNMEASURED`, never zero):**
- Live game behaviour, FPS/tick costs, and real burn fire counts (`UNMEASURED`: no game run permitted).
- Binary textures/audio/media (`UNMEASURED`: excluded by clone sparse-checkout; zero `.cs`/`.xml`/`.md`/`.txt` files excluded).
- Third-party `Custom Gas Types` internal gas-grid implementation (`UNMEASURED`: outside this repo).
- `in_game/`, `evidence/`, and `design/validation_walks/` logs (`UNMEASURED`: excluded by `census.py` as run artifacts, not source/design definitions).

### Summary Counts (`census.py count --strict`, all MEASURED)

| Area | `ABSORB` | `DECLARE` | `READS` | `STAYS` | `HIS` | **Total** |
|---|---:|---:|---:|---:|---:|---:|
| `code` | 23 | 57 | 47 | 108 | 8 | **243** |
| `defs` | 3 | 64 | 5 | 49 | 7 | **128** |
| `design` | 14 | 27 | 13 | 21 | 3 | **78** |
| **Total** | **40** | **148** | **65** | **178** | **18** | **449** |

**By state today (MEASURED):** `built and running` = **348** (`ABSORB` 24, `DECLARE` 106, `READS` 52, `STAYS` 151, `HIS` 15); `built and off` = **44** (`ABSORB` 6, `DECLARE` 23, `READS` 6, `STAYS` 9, `HIS` 0); `designed` = **34** (`ABSORB` 8, `DECLARE` 12, `READS` 4, `STAYS` 7, `HIS` 3); `only promised in text` = **23** (`ABSORB` 2, `DECLARE` 7, `READS` 3, `STAYS` 11, `HIS` 0).

**By kind (MEASURED):** `source` = **111**, `weather` = **99**, `harm` = **61**, `look` = **60**, `tool` = **57**, `transport` = **49**, `text` = **12**.

**Unique mods / biomes / areas touched (MEASURED):** **93** (largest: `Pyrelands` 45, `FlowWorks` 34, `EnvironmentalHazards` 32, `ExplosiveKnockback` 18, `LeaningScrub (held)` 15, `UtinniPatches` 13, `CreatureBehaviors` 12, `Cauldron (held)` 12, `TheForge` 12, `TerminalBiomes` 12, `DivingInteraction` 11).

---

## 2. Where Every Row Goes (By His 2026-11-30 Rulings)

### `ABSORB` — 40 rows (23 code, 3 defs, 14 design)
Ignition owns the behaviour. Nothing leaves a shipping mod until Ignition is a sound home, and what moves takes its bars and tests with it:
- **Pyrelands (13 built rows: `C011`, `C012`, `C014`, `C018`, `C019`, `C021`, `C022`, `C023`, `C026`, `C027`, `X007`, `X013`, `X019`; plus designs `D029`, `D031`–`D034`, `D036`):** Moves ONLY after Ignition v1 is proven sound (taking `fire_catches_and_runs`, `pyre_smoke_weather_chokes`, `inv_ash_field`, `pyre_fire_no_flee`, `firefoam_sprayer_reaches_the_fruit`). Moves: `RM_BurnKernel` wind-driven fire spread, `WindBearing`, fire front/history/instigator tracking, `RM_FE_SmokeChoke` lung condition, `PyrelandsAshSand` + `PyrelandsAshDust` + fresh-burn soil bonus, `PyrelandsFireSense` + `RM_PyreStepAwayFromFire`, `FirefoamSprayer` + `PyrelandsFoamPath`, and unopened Pyrelands 0.3.0 wind/plume/ash-storm/controlled-burn/ember-shower designs. Biome data (standing burn, arson debt, fire-front clock schedule, weathers, plants, fauna) stays in Pyrelands and declares/reads.
- **FlowWorks (`C038`, `D011`, `D012`, `D020`, `D021`):** `RM_TossFlame` ("the tossed brand" + burning oil-soaked rag) leaves FlowWorks at FlowWorks' next version (taking its bar/scene; FlowWorks requires Ignition). The 2026-11-27 tar-smoke-and-gas-on-wind design moves whole to Ignition.
- **MandrakePatches (`C205`, `C206`):** Drafted `LightOrder` ("Set fire to..." + `lightOrderPlants`) leaves MandrakePatches when Ignition ships and unifies with Ignition's fire-lighting / controlled-burn orders.
- **EnvironmentalHazards (`C091`):** `RM_MapComponent_ThresholdSmokeColumn` (single decorative fleck over ≥20 blazes) is retired when Ignition ships real multi-fire plumes.
- **Held / off custom fire & gas engines (`C106`–`C108`, `C110`, `C153`, `C180`, `C217`, `C218`, `C221`, `D054`):** Held `Cauldron` (`RM_VentGas` custom byte grid, `RM_VentGasFront` combustion, renderer, generic vent-capping of `RM_GasTap`), held `LeaningScrub` (second `Fire.TrySpread` wind patch in `RM_TheLean.cs:254-279`), held `FeverWood` (`RM_OilBoil` projectile/lightning/fire spark-ignition engine), and compiled-but-off `PropaneLakeMechanics` (`MapComponent_GasSaturationTracker`, `TriggerFlashover`, `Patch_GasSaturationDeflagration` gunfire muzzle-flash ignition) all unify into Ignition when those mods lift/advance; each mod keeps its own biome/vent/weather defs and declares against Ignition.
- **Cross-biome wind-on-fire & Ignition core (`D013`, `D014`):** Ignition's offline engine proof and shared wind-on-fire consolidation.

### `DECLARE` — 148 rows (57 code, 64 defs, 27 design)
The owning mod keeps its item, weather, creature, building, mask, or biome and declares against one of Ignition's 7 contracts (Section 5). Major groups:
- **Liquid fire & coatings:** FlowWorks burning tar/oil/chemfuel/astrofuel (`RM_LiquidFire`, off-by-default `RM_SheetFire`), buckets/hoses/sprinklers fluid-vs-fire responses, `LiquidIgnition` (including the propane zero-auto-ignite ban), `RM_TarCoated`, `RUT_TarBlaze`, and planned FlowWorks Tar Refinery & fountains.
- **Biome weathers & prevailing winds:** Pyrelands smoke/ash/cinderfall/black-rain weathers & fire-front clock, Wastes ash storm, TheForge plume fronts / gas wash / volcanic ash, LongShade `RM_SmokeHazeCondition` (real thin smoke, no shadow stretching), BlueDesert flammable hydrocarbon Haze, TheRot spore blooms, Miasma breath-tide & haze, Cauldron Vapour Bank & vent gas, FeverWood OilBoil haze, Stillsand `RM_DuneGale`, LeaningScrub winds, CrackedLands/Abyss/LongHunger/StarWarsPatches dust/dry-lightning storms, `AshkarrWeatherSuite` & `WeatherSuite` terminator wind bias, and `LanternDeeps` zero-wind cavern baseline.
- **Gas/smoke emitters & fixable text-promise gaps:** TileFeatures geysers (`RM_CompGeyserGas` — smoke geyser promises choking, `RM_SulfurFissure` text-only), `UtinniStatues` tar-burning statue, `FlameStatues`, `WreckedMachines` leaking smelters, `SWBestiary` `RSW_MutagenicNorphea` (promises scalding choking spray, emits `BlindSmoke`), `TheForge` `RM_VolcanicAshThought` ("SO hard to breathe" with 0 lung harm), `Wastes` Smolderback / unbuilt Thuffor, `PropaneLakeMechanics` vents/pipe ruptures, `GimmeSomeSlack` live fallen-wire fuel ignition, `LanternDeeps` methane fauna & fire-extinguishing Poolers, `KineticArms` cone push waves.
- **Breathing gear & air shields:** `Armoury` KotOR/Imperial/Sith/Mandalorian breath masks & helmets, `StarWarsRaces` surgical `RSW_GandMask`/`RSW_KelDorMask`, `Cauldron` `RM_VexxithSuitHelmet`, `Warcasket` helmet seal/breach, `UtinniPatches` `RUT_DryHood`/`SealedSuit` & `RM_Gene_A9_AmmoniaLungs`, `GS_SandP_Hood` (missing stat), `Scarlands` `RM_AerosolScreen`, and `ShipShields` `CompShieldParticulateScreen` (retiring string-reflection `RM_GasScreenBridge`).

### `READS` — 65 rows (47 code, 5 defs, 13 design)
The mod owns no air simulation and only reads Ignition's wind, burn history, air quality, or blast waves:
- **All 11+ wind readers unified onto one wind:** MovingDunes (`MapComponent_DuneField`), LeaningScrub (`RM_TheLean` leaning/debris/trees/sound), Stillsand (`RM_DuneGale` pawn drag & BoneHarp/SandListening audio), Scarlands (`RM_Settling`), Abyss (`RM_GustController` + `CompGharrek`), GimmeSomeSlack (`RM_MapComponent_Aerial` overhead wire sway), EnvironmentalHazards (`RM_MapComponent_GradientAxis`), CreatureBehaviors (`RM_TrackBuildupEraser`), ShipShields (`CompShieldParticulateScreen` wind gusts), FlowWorks fountains wind gauge, WeepingStones/RustCathedral/Webwork sound & wind-driven flora.
- **Burn front / `burnTick` / air readers:** Pyrelands fire-hawks, ScorchFruit, cinderclutch/slagback, and burn-line incidents; ExplosiveGrowth `burnTick` (retiring reflection into Pyrelands); SolarMirrors dust/ash fouling; EmpirePursuit `FuelBlastInvestigation`; Watchers smoke/gas cues; SleepingIce `RM_HeatDial`; ExplosiveKnockback `GasBurst` & explosion listeners.

### `STAYS` — 178 rows (108 code, 49 defs, 21 design)
Not Ignition's matter: hot-water Scald steam & boil suits (settled: stays on its exposure clock), DivingInteraction anoxic Chill seabed fire ban & self-oxidizing `RM_Fuselight` (submerged dive-pocket physics, not surface oxygen — Ignition must respect the ban without adding surface O2), MovingDunes sand drift/burial physics, DirectSun radiant heat/shadows, CreatureBehaviors footprints grid (serves Stillsand sand too), non-air sky doses (acid, rot, Sheen light, spores-on-soil), FlowWorks decorative river steam/pumps/canals/sluices, Rites & decorative smoke flecks, blast craters/flashes/fireballs/damage defs in EK, biome flora/fauna/recipes, and held/sleeping faction mechanics.

### `HIS` — 18 rows across 5 Real Forks (Only What His 2026-11-30 Rulings Do Not Decide)

1. **`HIS-1` — Do vanilla `GasGrid` clouds (`BlindSmoke`, `ToxGas`, `RotStink`, `DeadlifeDust`) drift on Ignition's wind?** (`7` rows: `C133`, `C135`, `C182`, `X050`, `X063`, `X116`, `X121` — Wastes casks, Greentide stench grenade, GelatinousSlime gene, TheRot fauna, Armoury KotOR poison grenades, StarWarsPatches smoke/tox launchers.)
   - **Reading A (Drift on Ignition wind):** No frozen vanilla clouds sitting next to moving Ignition plumes. *Cost:* tactical smoke screens blow away fast in gales, and compatibility with third-party `Custom Gas Types` must be checked.
   - **Reading B (Leave vanilla `GasGrid` static):** Smoke launchers and third-party gas mods behave exactly like vanilla. *Cost:* visually odd when a smoke grenade hangs still beside a roaring wind-bent plume.
2. **`HIS-2` — Who owns shared soot on buildings/floors (`RM_FE_Charred`) and soot on pawns (`RM_KnockbackSoot`)?** (`4` rows: `C004`, `C005`, `X002`, `X003`.)
   - **Reading A (`ABSORB` into Ignition):** Both fire and blasts paint through one soot system; EK declares blast soot into Ignition. *Cost:* moves passed EK 0.2.0 bars `blast_show_soot_on_things` and `blast_show_soot_on_pawns` when EK advances, and defNames live in saves.
   - **Reading B (`STAYS` in Explosive Knockback):** EK keeps its passed soot bars untouched. *Cost:* Ignition either duplicates a second soot system for wildfires or moves soot code into `_Shared`.
3. **`HIS-3` — What grid does ash lie on, and does deep ash bury low grass?** (`3` rows: `C020`, `C061`, `X015` — `PyrelandsAshCover`, `SectionLayer_DuneSand`, `EmberGrass.xml`.)
   - **Reading A (Stay on `SandGrid` with a sand/ash ledger + single renderer, and hide low grass under deep ash):** One pathing/snow-depth grid for sand and ash, and ash storms truly "bury everything like snow". *Cost:* reverses passed Pyrelands bar `grass_still_seen_under_ash` at deep ash and requires a shared layer with MovingDunes.
   - **Reading B (Own ash grid, or keep grass poking through deep ash):** Preserves `grass_still_seen_under_ash` and separates renderers. *Cost:* either duplicates sand/snow pathing/melting logic or an ash storm never visually buries grass.
4. **`HIS-4` — How do Ignition and Explosive Knockback split the 0.3.0 `Whoosh` air-passability wave and blast smoke?** (`3` rows: `C001`, `D015`, `D016`.)
   - **Reading A (Ignition owns the air-passability flood & short-lived real `BlastSmoke`; EK executes physical throws/knockback only):** One wall/door/corner air-passability engine for smoke, gas, and blast whooshes, and blast smoke stops being purely cosmetic. *Cost:* EK 0.3.0 whoosh requires Ignition and barrage smoke needs an air-load budget (90 puffs/s cap).
   - **Reading B (EK keeps standalone `RM_KnockbackWhoosh` Dijkstra flood + cosmetic `DrawSmoke` reading Ignition's wind):** EK stays leaner on air load and owns its whole blast show. *Cost:* two separate wall/open-door air-passability engines and blast smoke stays meaningless decoration.
5. **`HIS-5` — Can extreme wind-driven wildfires breach fixed stone/metal walls (`OR-07`)?** (`1` row: `D030`, `Pyrelands/version/next_version/owner_lore_2026-12-01.md`.)
   - **Reading A (Non-flammable stone/metal walls & firebreaks hold per `MetalNonFlammable`):** Respects physical material law and Empire walled footholds; Pyrelands nomadism is driven by heat, choking plumes, and ember spotting *over* walls rather than walls burning. *Cost:* weakens the "fixed walls never survive" lore line unless over-wall embers/smoke are lethal enough.
   - **Reading B (Extreme wildfires destroy/breach fixed stone/metal walls):** Enforces Pyrelands nomadism directly. *Cost:* breaks physical material rules (`GUIDING_PRINCIPLES` #1) and threatens permanent Empire/campaign footholds.

---

## 3. Explosive Knockback — Whole Audit

All **18** Explosive Knockback rows (`C001`–`C010`, `X001`–`X005`, `D015`–`D017`, MEASURED) were read line-by-line across C#, XML, and design specs:

| Mechanism in Explosive Knockback | Where (path & lines) | State today | What it does with air, smoke, dust, or fire | Class |
|---|---|---|---|---|
| Blast smoke column `DrawSmoke` | `RM_KnockbackShow.cs:232-266` (`C001`), `RM_KnockbackBlast_Flecks.xml:84-124` (`X001`) | Built & running | Spawns `RM_KnockbackBlastSmoke` flecks (90/s barrage budget), bent by hardcoded `50° * WindSpeed` (no wind bearing!). Pure decoration today. | `HIS-4` (`X001` stays VFX) |
| Expanding distortion ripple & flash/fireball/debris | `RM_KnockbackShow.cs:171-211` (`C002`, `C003`) | Built & running | Visual shock ring (`RM_KnockbackBlastRipple`), flash, fireball, sparks, dirt/stone debris. No air push. | `STAYS` |
| Blast soot on buildings/floors & pawn soot overlay | `RM_KnockbackSoot.cs:56-398` (`C004`, `C005`), `RM_KnockbackSoot.xml` (`X002`), `RM_KnockbackSoot_Charred.xml` (`X003`) | Built & running | Paints buildings/floors using Pyrelands' `RM_FE_Charred` and applies washable `RM_KnockbackSoot` hediff on pawns. Passed EK 0.2.0 bars. | `HIS-2` |
| Craters, scorch filth & DamageDef force patches | `RM_KnockbackShow.cs:328-386` (`C006`), `RM_KnockbackBlast_Scars.xml` (`X004`), `RM_Knockback_DamageDefs.xml` (`X005`) | Built & running | 12 ground blast scar filth defs and knockback force tuning per DamageDef. | `STAYS` |
| Hardcoded Cauldron vent-gas reflection | `RM_KnockbackCompat.cs:87-95,119-125` (`C007`) | Built & running | Reflects by string name onto Cauldron's `RM_MapComponent_VentGas.Ignite` to turn gas flashes into knockback. Violates cross-mod contract rule. | `READS [AirWave]` |
| `GasBurst` multi-cell shove | `RM_MapComponent_Knockback.cs:1033-1083` (`C008`) | Built & running | Consumes multi-cell gas ignition flash cells and shoves nearby pawns and loose items outward. | `READS [AirWave]` |
| Explosion knockback & `IsFire` filter | `RM_Patch_DamageWorker_ExplosionKnockback.cs:49-54,76-79` (`C009`) | Built & running | Reads every explosion's radius/damage and checks `IsFire` to tune knockback & blast show. | `READS [AirWave]` |
| Thrown-item landing (`RM_ThingFlyer_Knockback`) | `RM_ThingFlyer_Knockback.cs:333,359,420` (`C010`) | Built & running | Throws loose items/pawns with landing dust; currently has **no hook** for a burning or volatile item lighting what it lands on. | `READS [IgnitionLaw]` |
| `RM_KnockbackWhoosh` expanding air wave (EK 0.3.0, unopened) | `2026-11-27-knockback-big-blast-whoosh/design.md` (`D015`), `scope_proposal_0.3.0.md` (`D016`) | Designed (unopened) | Expanding ring at `32 cells/s`, Dijkstra flood through open doors (blocked by walls/closed doors), throws dust/leaves/loose items, bends nearby flames outward, shakes buildings. | `HIS-4` |
| Blast Show "Later" list | `2026-11-24-knockback-blast-show/design.md:109-144` (`D017`) | Designed | Roof dust puffs, craters, plus heat shimmer / steam / ash rings (air-owned if built). | `STAYS` (shimmer/ash read Ignition) |
| **Gaps today (not yet built anywhere)** | — | Missing | (1) Blasts do **not** push or clear existing smoke/gas plumes ("blast takes a breath"); (2) High-overpressure blasts do **not** snuff small nearby flames; (3) Thrown burning objects do **not** ignite dry fuel on landing. | Addressed by `[AirWave]` & `[IgnitionLaw]` |

**Two-way contract between Ignition and Explosive Knockback:**
- **What Ignition must offer Explosive Knockback:**
  1. `Wind` query (bearing + speed) so any blast smoke or kicked-up dust bends with the real wind instead of hardcoded `50° * WindSpeed`.
  2. `AirWave.OnGasFlash(map, flashCells, strength)` event so `GasBurst` reacts to *any* flammable gas/vapour flash (Cauldron, PropaneLake, FeverWood, BlueDesert, chemfuel vapour) without string-reflecting on Cauldron (`C007` retired).
  3. `AirWave.PushPlume(map, origin, radius, impulse)` (or shared air-passability flood under `HIS-4 A`) so a blast visibly shoves/clears smoke and gas pockets outward through open doors and optionally snuffs small fires in its overpressure ring.
  4. Optional `SmokeSource` burst registration (`HIS-4 A`) with a barrage rate-cap so big blasts leave brief choking smoke without choking CPU during bombardments.
- **What Explosive Knockback must offer Ignition:**
  1. `OnBlastWave(map, origin, radius, isFire, strength)` callback from `RM_Patch_DamageWorker_ExplosionKnockback` so Ignition can bend/snuff nearby flames, kick up ground ash/embers, and push smoke plumes when *any* explosion goes off.
  2. `OnThrownThingLanded(map, thing, cell)` callback from `RM_ThingFlyer_Knockback` so Ignition can ignite flammable ground/liquids/gas if a blast hurled a burning item or lit fuel cask.
  3. Shared soot transfer if `HIS-2 A` is chosen (otherwise EK keeps soot standalone).

---

## 4. What the 2026-11-29 Boundary Table Missed or Has Wrong Now

Checked directly against `design/specs/2026-11-29-ignition-exploration/ignition_boundary_table.md` (`78` rows: `38` Part A, `10` Part B, `30` Part C):

### A. Now Wrong or Stale After the 2026-11-30 Rulings
1. **Part A, `RM_TossFlame` (line 35) & Part C, toss-a-flame (line 96):** Listed as "FlowWorks with no Ignition cannot light a moat by hand" / optional. **Now settled:** FlowWorks will **require Ignition**, and `RM_TossFlame` moves to Ignition.
2. **Part A, FlowWorks `RM_SheetFire` (line 31):** Listed as active alongside `RM_LiquidFire`. **Measured:** `RM_SheetFire` is **built and off** (`sheetOverflowEnabled = false` in `FlowWorks` settings).
3. **Part C, vanilla `Fire` (line 85):** Hedged as "owns, if Ignition is more than the Small Engine". **Now settled:** every vanilla fire changes; Ignition is the whole of fire, smoke, gas, and ash.
4. **Part C, Pyrelands 0.3.0 & EK 0.3.0 (lines 29, 36, 86–90):** Treated as future mod versions. **Now settled:** neither 0.3.0 opens; their fire/wind work is designed in Ignition, and nothing Pyrelands ships today leaves Pyrelands until Ignition is a sound home.
5. **Part A, `RM_FE_SmokeChoke` (line 27):** Did not yet include his 2026-11-30 ruling that heavy smoke must be able to **kill** (with a clear warning letter) and make pawns scatter from terrible plumes.
6. **Part C, MovingDunes wind lock / planet wind (lines 108–109):** Still treated Ash'karr's prevailing wind direction as an unresolved fork; `ASHKARR_WORLD_DEFINITION.md §2c` settled it (terminator -> sub-solar).
7. **Oxygen / back-draught & gas-in-pipes (main concept §6):** Ruled out (no oxygen, no back-draught; gas in pipes/tanks is an experiment only).

### B. `UNMEASURED` Items Now Resolved
1. **Part A, `PropaneLakeMechanics` (line 59):** Marked held status `UNMEASURED` and only noticed `RotStink`. **Measured:** it is **compiled and off** (`ModsConfig.FULL.LATEST.xml`), and contains a **full custom flammable gas saturation grid (`0-100`), wind decay, `TriggerFlashover`, pressurized jet-flame `CompPipeRupture`, gunfire muzzle-flash `Patch_GasSaturationDeflagration`, and `IncidentWorker_SaturationHeistRaid`** (`C217`–`C223`, `X101`–`X102`, `D062`).
2. **Part C, `SolarMirrors` mirror dust (line 112):** Marked `UNMEASURED`. **Measured:** `RM_MapComponent_MirrorLight.cs:581` + `RM_MirrorDust.xml` actively foul unroofed mirrors up to `-60%` reflectivity during `Sandstorm`, `RM_DuneGale`, `RM_IceSandDrift`, `RM_ScrubWind`, `AshFall`, `Cinderfall`, and `WastesAshStorm` (`C194`–`C195`, `X084`).

### C. Whole Systems, Mods, and Mentions Missed by the 2026-11-29 Table
1. **Second wind-driven `Fire.TrySpread` patch:** `LeaningScrub/Source/RM_TheLean.cs:254-279` (`C153`) patches vanilla `Fire.TrySpread` to bias fire downwind, competing directly with Pyrelands' patch.
2. **Second manual fire-lighting order:** `MandrakePatches/Source/LightOrder/LightOrder.cs:134-192` (`C205`, `C206`) adds a drafted right-click "Set fire to..." order (plus off-by-default `lightOrderPlants`) beside FlowWorks' `RM_TossFlame`.
3. **Full spark-ignition vapour engine in `FeverWood`:** `RM_OilBoil.cs:23-281` (`C180`) is not just a sky-dose weather — it patches `Projectile.Launch`, `Projectile.Impact`, and `WeatherEvent_LightningStrike`, plus scans active `Fire`, to flash-ignite 8-cell BFS fire across oil-boil vapour.
4. **4+ extra wind readers beyond the "seven wind conventions" (Part C, line 109):** `Stillsand` `RM_DuneGale` (`C164`–`C166`, strongest wind factor `2.6+1.6`, resolves 8-dir Downwind via reflection, **drags unroofed light pawns downwind & off-map**), `GimmeSomeSlack` overhead wire sway (`C199`), `Abyss` `RM_GustController` + `CompGharrek` (`C170`–`C172`), `EnvironmentalHazards` `RM_MapComponent_GradientAxis` (`C085`), `CreatureBehaviors` `RM_TrackBuildupEraser` (`C066`), `FlowWorks` 2026-11-30 fountain wind gauge (`D019`), `StarWarsPatches` `RSW_SW_Sandstorm`/`RSW_SW_DrySandstorm` (`X120`), and `AshkarrWeatherSuite` Hadley/Stormwall geometry (`C228`, `D004`).
5. **Entire breathing-gear / gas-mask ecosystem across all 3 mod trees:** Zero rows in the 2026-11-29 table. Found across `Armoury` (`X118`, `X119`), `StarWarsRaces` surgical `RSW_GandMask`/`RSW_KelDorMask` (`X124`), `Cauldron` `RM_VexxithSuitHelmet` (`X076`), `Warcasket` helmet seal & air-hazard breach (`C210`, `X088`), `UtinniPatches` `RUT_DryHood`/`SealedSuit` & `RM_Gene_A9_AmmoniaLungs` (`X105`, `D066`), `DivingInteraction` `RM_ChillHeatedSuit` (`X089`), `SWBestiary` `RSW_Thranta` (`-1.0` tox vulnerability, `X122`), and `GS_SandP_Hood` text-promise gap (`D043`).
6. **Explosive Knockback's soot, Cauldron reflection, and 0.3.0 Whoosh:** Part A line 36 and Part C line 102 only mentioned blast smoke and "blasts light liquids / soot mark". Missed `RM_KnockbackSoot.cs` (borrowing Pyrelands' `RM_FE_Charred` + pawn soot hediff), `RM_KnockbackCompat.cs:87` hardcoded Cauldron reflection, `GasBurst`, and the full `RM_KnockbackWhoosh` expanding-air wave design (`C004`–`C010`, `X002`–`X003`, `D015`–`D016`).
7. **`DivingInteraction` anoxic Chill fire ban:** `RM_ChillFireGate`, `RM_MapComponent_ChillOxygenation`, `RM_SelfOxidizingExtension` (`RM_Fuselight`), and `RM_NonCombustionExtension` (`C188`–`C193`, `X089`–`X090`, `D046`). Ignition must respect submerged non-combustion without adding surface oxygen.
8. **Other missed emitters, hooks, and text-promise gaps:**
   - `KineticArms` directional cone push-wave blasts (`C211`, `X091`).
   - `GimmeSomeSlack` live fallen-wire fuel ignition (`C201`–`C202`).
   - `FlameStatues` (`X093`), `UtinniStatues` tar-gas burning statue (`X112`), `WreckedMachines` 4-grade leaking smelter design (`D053`), `FlowWorks` 4-grade Tar Refinery smoke/flame/shimmer design (`D023`).
   - `LanternDeeps` methane-detonating fauna, pentane trail fuse, fire-extinguishing `RM_CompPooler`, and zero-wind `RM_DeepCalm` (`C124`–`C126`, `X057`–`X058`, `D057`).
   - `EmpirePursuit` `FuelBlastInvestigation` (`C235`), `Rites` `Patch_FireStarted`/`Patch_ExplosionOccurred` (`C231`–`C232`), `ExplosiveGrowth` `burnTick` reflection (`C113`), `CreatureBehaviors` `RM_ReactionSuppression` (`C067`), `SleepingIce` `RM_HeatDial` (`C194`–`C195` / `C161`), `Webwork` fire-as-architecture & unbuilt R16 inhaled silk dust (`D068`–`D070`), `Wastes` Smolderback / unbuilt Thuffor / Sootgrazer / Cinderwire (`C132`, `D064`–`D065`), `UtinniPatches` `RUT_PropaneRain` (`rainRate=0`) & held vent workshops (`X106`, `D060`), `ResearchRetag` & `PawnFlavor` `CGT_*` Custom Gas Types patches (`X113`–`X115`).
   - **New text-promise mismatches found (beyond TileFeatures' smoke geyser):** `TheForge` `RM_VolcanicAshThought` ("SO hard to breathe", 0 lung harm, `X044`), `SWBestiary` `RSW_MutagenicNorphea` ("scalding, choking spray" emitting harmless `BlindSmoke`, `X123`), `TileFeatures` `RM_SulfurFissure` (promises blinding/choking fumes, `0` emitter code, `X086`), `Exposure Gear` `GS_SandP_Hood` (lore promises breathing filter, missing stat, `D043`), `UtinniPatches` `RUT_WindowAdobe` (promises ventilation, `0` airflow effect, `D067`).

---

## 5. The Smallest Set of Ignition Contracts

**7 contracts** owned by Ignition give every single one of the `213` `DECLARE` + `READS` rows (`148` DECLARE, `65` READS) a clean home without any mod naming another mod's items:

1. **`Wind`** — One instantaneous map wind (bearing `0–360°`, strong speed scale well above vanilla, gust/calm state, windbreak-lee query); worlds declare prevailing bias, weathers declare gale/calm overrides, readers query it. **61 rows** (`27` DECLARE, `34` READS across `27` mods — MEASURED, `census.py count`; e.g., `C013`, `C057`, `C066`, `C085`, `C152`–`C160`, `C164`–`C166`, `C170`–`C172`, `C199`, `C228`, `X104`, `X120`, `D004`, `D019`, `D057`).
2. **`GasSource`** — Vents, geysers, vats, plants, creatures, volatile fuels, casks, and weathers declare gas/vapour/spore kind (weight, flammable window, toxicity/irritation, colour, cycle) and emission rate. **53 rows** (`49` DECLARE, `4` READS across `23` mods — MEASURED; e.g., `C042`, `C067`, `C073`, `C079`, `C080`, `C109`, `C114`–`C117`, `C128`, `C132`, `C219`–`C222`, `X022`, `X046`, `X053`, `X076`–`X079`, `X085`–`X086`, `X101`, `X123`, `D059`–`D065`).
3. **`IgnitionLaw`** — One table for what lights what (spark, arc, gunfire muzzle flash, open flame, concentrated sun, self-oxidizing, zero-auto-ignite bans like propane), the tossed brand & fire-lighting orders, sticky-flammable coatings, and per-fluid liquid-on-fire responses (water vs oil/tar vs foam). **48 rows** (`45` DECLARE, `3` READS across `18` mods — MEASURED; e.g., `C010`, `C028`, `C037`, `C039`–`C041`, `C049`, `C089`, `C096`–`C098`, `C124`–`C125`, `C192`–`C193`, `C201`–`C202`, `C219`–`C220`, `X011`, `X038`, `X057`, `X101`, `X120`, `D027`, `D038`).
4. **`BreathingHarm`** — One lung condition (coughing -> choking -> collapse -> death with warning letter), roof/door/sealed-room air rules, and pawn scatter from terrible plumes; apparel/genes declare protection via `ToxicEnvironmentResistance`/`immuneToToxGasExposure`/`VacuumResistance`; air-dome screens (`RM_AerosolScreen`, `CompShieldParticulateScreen`) register blocking/scrubbing boundaries (retiring `RM_GasScreenBridge`). **45 rows** (`40` DECLARE, `5` READS across `22` mods — MEASURED; e.g., `C073`, `C080`, `C086`, `C087`, `C111`, `C128`, `C130`, `C183`–`C184`, `C210`, `C228`–`C230`, `X023`, `X044`, `X076`, `X088`, `X105`, `X118`–`X119`, `X124`, `D043`, `D066`).
5. **`AshAndBurn`** — Ash deposition/washout, ash storm declarations, and public reads of active fire fronts (`FireCount`, `BurnCenter`, `WhoLitIt`/instigator) and `burnTick` soil history. **39 rows** (`18` DECLARE, `21` READS across `17` mods — MEASURED; e.g., `C013`, `C015`, `C028`, `C030`, `C033`–`C034`, `C075`, `C077`, `C113`, `C130`–`C131`, `C161`, `C194`–`C195`, `C204`, `C229`–`C230`, `C235`, `X008`–`X010`, `X066`, `X084`, `D035`, `D045`).
6. **`SmokeSource`** — Burning things, vanilla/liquid fires, tar blazes, hearths/chimneys, leaking smelters, statues, weathers, and blasts declare smoke kind (colour, thickness, harm, plume height) and rate. **37 rows** (`31` DECLARE, `6` READS across `17` mods — MEASURED; e.g., `C035`–`C037`, `C090`, `C092`, `C102`, `C119`–`C120`, `C138`, `C196`, `C203`–`C204`, `C239`, `X006`, `X022`–`X023`, `X045`, `X059`, `X085`, `X093`, `X112`, `D023`, `D052`–`D053`).
7. **`AirWave`** — Air passability (walls, closed doors, open doors, diagonal corners, sealed rooms), blast/kinetic push on smoke/gas/flames, and multi-cell fuel/gas flash events handed to Explosive Knockback (retiring EK's hardcoded Cauldron reflection). **7 rows** (`3` DECLARE, `4` READS across `4` mods — MEASURED: `C007`, `C008`, `C009`, `C036`, `C211`, `C235`, `X091`).

**Three reciprocal contracts owned by other mods that Ignition reads/declares against:**
- **DirectSun** owns "air dims the sun" (Ignition's smoke declares dimming, never stretching shadows).
- **MovingDunes** owns drift and burial of loose granular materials (Ignition declares ash as a material, pending `HIS-3`).
- **FlowWorks** owns fluid height/pit depth (Ignition reads cell depth for heavy sinking gas once heavy gas ships).

---

## 6. Input for the Designer: What Ignition v1 Needs vs. What Waits

His v1 watch list is clear: **fire you can fight, made vicious by the wind; plumes to avoid; pawns that scatter; a reason for gas masks.**

### Must Be In or Declared from Ignition v1 (to be a sound home)
1. **One `Wind` service** (`0–360°`, strong gale range above vanilla, world prevailing bias + weather override + calm/gust query) — pure math, immediately usable by Ignition's own fire/plumes and ready for every mod's next version.
2. **One wind-driven fire law on every vanilla `Fire`** (fast downwind run, upwind creep, flanking, wet/firebreak stops, respecting `DivingInteraction`'s submerged non-combustion ban without adding surface O2) — proven offline first (`D013`).
3. **Real plumes (`SmokeSource` + `AirWave` room/door passability):** every burning cell and declared emitter (including FlowWorks liquid fire, `RUT_TarBlaze`, TileFeatures smoke geyser) feeds visible, wind-bent smoke that enters open doors, stops at sealed walls/closed doors, and dims sight (`ShotReport` cover).
4. **One lethal lung condition & pawn scatter (`BreathingHarm`):** coughing -> choking -> collapse -> death with a clear warning letter; pawns steer around fire and scatter out of terrible plumes; existing gas masks/helmets/suits across `Armoury`, `StarWarsRaces`, `Cauldron`, `Warcasket`, and `UtinniPatches` work automatically by reading standard `ToxicEnvironmentResistance` / `immuneToToxGasExposure` / `VacuumResistance`.
5. **The core `IgnitionLaw` table & player fire orders:** spark/flame/muzzle-flash ignition rules (preserving the propane zero-auto-ignite ban), fluid-on-fire response hook (so water fights wood fire without trivially snuffing burning oil/tar), and the **tossed brand** + **set-fire / controlled-burn** orders (so FlowWorks and MandrakePatches have a sound home ready to hand off to).
6. **Public `AshAndBurn` read seam & `AirWave` hooks:** `FireCount`, `BurnCenter`, `WhoLitIt`, `burnTick`, and `OnBlastWave` / `OnGasFlash` callbacks so Pyrelands, ExplosiveKnockback, SolarMirrors, and EmpirePursuit have clean contracts waiting.

### Waits Until After Ignition v1 Is Proven Sound (v1.1 / v2 / Next Mod Versions)
1. **Moving Pyrelands' passed code (`13` `ABSORB` rows):** Stays untouched in Pyrelands during v1. Moves (with its bars and tests) only after Ignition v1 is live and proven sound; Pyrelands 0.3.0 wind/plume/ash-storm features are built directly in Ignition instead.
2. **Moving `RM_TossFlame` out of FlowWorks (`C038`) and `LightOrder` out of MandrakePatches (`C205`–`C206`):** Hand off at each mod's next version once Ignition v1 ships the replacement orders.
3. **Explosive Knockback whoosh/soot/smoke migration (`HIS-2`, `HIS-4`):** Waits on his ruling on `HIS-2` and `HIS-4` and on EK's next version (though Ignition v1 should already expose `Wind`, `OnBlastWave`, and `OnGasFlash`).
4. **Held & off biome engines (`Cauldron` vent gas & gas tap, `LeaningScrub` lean/fire patch, `FeverWood` oil-boil, `Stillsand` DuneGale, `PropaneLakeMechanics` saturation grid):** Wait until each held/off mod lifts or advances; Ignition v1 only needs the `GasSource`, `Wind`, and `IgnitionLaw` contract shapes ready.
5. **Heavy sinking gas in pits, ash storms / MovingDunes ledger (`HIS-3`), fire whirls, pyrocumulus storms, planetary pressure tides, world-map smoke, gas-in-pipes experiment, and Deep Desert Tribes fire raids (`PyrelandsMechanics`):** Explicitly v1.1 / v2 / experiment / sleeping faction work per his rulings.
