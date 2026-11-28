# The Blue Desert: old text carried verbatim before the old files were deleted (2026-11-28)

The owner chose by card on 2026-11-28 to delete the old Blue Desert design files. Their choices page
(`design/concepts/BlueDesert/rewrite_choices.md`) said that the sections below had no other home and must move before the files went.
They are copied here unchanged. Each old file's path and last commit are in
`design/RimMandrake/old_biome_files_deleted_2026-11-28.md`; read the whole old file with `git show <commit>:<path>`.

---

## From the old Blue Desert page 'blue desert hydrocarbon life': 1. Engine facts

(last commit `73e628e2d0`)

## 1. Engine facts that shape every def below (MEASURED from source)

These are the findings the build must not rediscover. Each names the file it was read from.

### 1a. Nothing spawns on ice unless a wild plant ignores fertility

`TerrainDef Ice` has `<fertility>0</fertility>` (`Core/TerrainDefs`, merged). The biome's
`terrainsByFertility` is Ice from −999 to 999, so **every cell is fertility 0**.
`WildPlantSpawner.CheckSpawnWildPlantAt` (`Source/RimWorld/WildPlantSpawner.cs:413`)
refuses a cell when `!HaveAnyPlantsWhichIgnoreFertility && FertilityAt(c) <= 0`, and
`GetDesiredPlantsCountAt` (line 720) multiplies the biome's `plantDensity` by cell
fertility — **0 × anything = 0 desired plants** — unless
`HaveAnyPlantsWhichIgnoreFertility`, which is `AllWildPlants.Any(p => p.plant.completelyIgnoreFertility)`
(line 212), in which case fertility is treated as 1.

⇒ **Every Blue Desert plant sets `<completelyIgnoreFertility>true</completelyIgnoreFertility>`.**
Without it, restoring `plantDensity 0.33` changes nothing and the biome stays bare with a
number that reads healthy. This is also why the three donor plants currently in
`RUT_BlueDesert.wildPlants` (`AB_ToxiGrass`, `AB_CrystalHorn`, `PoisonPlantTallGrass`)
have never spawned and never will on their own — they are ordinary fertility plants.
(Once OUR plants make the map-wide flag true, the donor rows become spawnable in
principle; whether they *should* be there at all is the §6 ban-1 tension the def's own
comment flags, and it is the owner's — §10.)

### 1b. 1.6 plants carry their own temperature band; the default kills anything at −42 °C

`PlantProperties` (`Source/RimWorld/PlantProperties.cs`): `minGrowthTemperature 0`,
`minOptimalGrowthTemperature 6`, `maxOptimalGrowthTemperature 42`, `maxGrowthTemperature 58`
are per-def fields. `PlantUtility.GrowthRateFactorFor_Temperature` lerps between them.
And `Plant.LeaflessTemperatureThresh = minGrowthTemperature + Rand(−18, −10)`
(`Plant.cs:526`); below it the plant goes leafless, and with `dieIfLeafless` it dies.
The biome's median is −42.6 °C (sheet §0), summer maximum below 0 °C on every tile.

⇒ Our plants write the whole band below the phase line (§6). `dieIfLeafless false`,
`growMinGlow 0` + `growOptimalGlow 0` (the cave-plant idiom, `Plants_Cave.xml:7–8`;
`PlantUtility.GrowthRateFactorFor_Light` returns 1 when min == optimal == glow), and
`dieIfNoSunlight false` (default is TRUE — `Plant.cs:214` kills a plant unlit for
450,000 ticks). ⛔ **Not** `cavePlant true`: cave plants are only offered where
`GoodRoofForCavePlant` (`WildPlantSpawner.cs:415`), i.e. under thick roof.

### 1c. Vanilla fire does not know it is cold — "hard to ignite" is authored

`Source/Verse/FireUtility.cs` contains no reference to temperature or snow (searched).
Ignition and spread run on the `Flammability` stat. The sheet's *"cold enough that
starting them burning is very hard"* is therefore **not free from the engine**; it is
written as a low `Flammability` on every native def (§6: `0.05`; fauna §3–§5: `0.1`).
That is the correction §0a rule 1 allows: the sentence stays true in play only because
the defs make it true. Nothing else on the sheet was found engine-false.

### 1d. Two ways to explode a pawn on death — and only one ignores life stage

- `race.deathAction.workerClass = DeathActionWorker_BigExplosion`
  (`Source/RimWorld/DeathActionWorker_BigExplosion.cs`, re-read 2026-09-21): radius is
  `1.9 / 2.9 / 4.9` chosen by `ageTracker.CurLifeStageIndex == 0 / == 1 / else`, damage
  `Flame` at def default, **no XML knob**. `goo_boom_commission.md` §3b's trap holds
  unchanged: a def with fewer than three `lifeStageAges` never reaches 4.9.
- `HediffCompProperties_ExplodeOnDeath` (`Source/RimWorld/HediffCompProperties_ExplodeOnDeath.cs`):
  `explosionRadius`, `damageDef`, `damageAmount (−1 = def default)`, `destroyGear`,
  `destroyBody`. Its worker `Notify_PawnKilled` calls
  `GenExplosion.DoExplosion(Pawn.Position, Pawn.Map, Props.explosionRadius, Props.damageDef, Pawn, Props.damageAmount)`
  — **a fixed radius, no life-stage term**. No vanilla XML uses it (searched all
  `Defs/**/*.xml`), so there is no precedent def to copy, but the class is Core and
  the fields are as listed.
- A hediff can be given at generation with zero C#: `PawnKindDef.startingHediffs`
  (`Source/Verse/PawnKindDef.cs:253`, `List<StartingHediff>`; `StartingHediff` has
  `def`, `severity?`, `chance?`, `durationTicksRange?`), applied by
  `PawnGenerator.cs:1269` for every non-newborn generation.

⇒ **Fauna detonation uses `startingHediffs` → a hediff carrying
`HediffCompProperties_ExplodeOnDeath`.** This is the reuse of the vhessk finding: pick
the mechanism whose radius is not a function of `CurLifeStageIndex`, and then the
three-stage workaround is unnecessary. The cost is that a juvenile detonates at the
adult radius (§10 lists it as open).

### 1e. `CompExplosive` cannot go on a plant, and on a pawn it is a trap

- `CompProperties_Explosive.ConfigErrors` yields `"CompExplosive requires Normal ticker type"`
  (`CompProperties_Explosive.cs`); plants tick `Long` (`Plants_Bases.xml:13`) and
  `Plant` overrides only `TickLong` (`Plant.cs:810`). A red config error per def, and
  the wick would never count down anyway (`CompExplosive.CompTick` only).
- On a pawn: `Thing.hitPointsInt` is initialised to **−1** (`Thing.cs:37`) and
  `Thing.PostMake` only sets HitPoints when `def.useHitPoints` (`Thing.cs:777`), which
  every animal has `false`. `CompExplosive.PostPostApplyDamage` then reads
  `parent.HitPoints (−1) <= StartWickThreshold` as TRUE on the first scratch and lights
  the wick. Vanilla's one pawn with the comp, `Mech_Apocriton`
  (`Biotech/Races_Mechanoids_SuperHeavy.xml:97`), sidesteps it with
  `chanceNeverExplodeFromDamage 1` + `explodeOnKilled true`, i.e. it uses the comp
  purely as a death hook.

⇒ Plants get a small custom comp (§2b); pawns use the hediff route (§1d). `CompExplosive`
is used only on the **item** (§7), where it is the right tool and vanilla's own.

### 1f. Warm-reactivity on fauna is free: it is heatstroke

`OrganicStandard` (`HediffGiverSetDef`) carries `HediffGiver_Heat` → `Heatstroke`.
`HediffGiver_Heat.OnIntervalPassed` (`Source/Verse/HediffGiver_Heat.cs`) raises severity
whenever `AmbientTemperature > SafeTemperatureRange().max`, and
`GenTemperature.SafeTemperatureRange` = comfortable range ± 10 (`GenTemperature.cs:87`).
Heatstroke kills; death fires §1d. **So a native with `ComfyTemperatureMax −11` gets
heatstroke above −1 °C — butane's boiling point (sheet §3) — and detonates when it dies
of it.** Bring one indoors and the room does the rest. Vanilla precedents for the cold
end: `ComfyTemperatureMin −100` on `Races_Mechanoid.xml:11`, `Odyssey/Races_Drones.xml:11`,
`Anomaly/Races_Entities_Misc.xml:9`; on organics, Penguin −70 (`Odyssey/Races_Animal_Birds.xml:1245`),
Thrumbo/Moose −65.

### 1g. Grazing, cutting and killing are three different destroy modes

- Eating: `Thing.Ingested` → `IngestedCalculateAmounts` (`Plant.cs:603`: whole plant
  taken when `nutritionWanted >= growth × Nutrition`) → `Destroy()` with the default
  `DestroyMode.Vanish` (`Thing.cs:2005ff`).
- Cutting/harvesting: `Plant.PlantCollected` → `Destroy(DestroyMode.KillFinalizeLeavingsOnly)`
  (`Plant.cs:652`).
- Damage to 0 HP: `DamageWorker.Apply` → `victim.Kill(dinfo)` → `Plant.Kill` →
  `KillFinalize` (`DamageWorker.cs:116ff`, `Plant.cs:706`).

⇒ The charge comp (§2b) fires **only on `KillFinalize`**. A Swallower swallowing a plant
whole (Vanish) is safe; a colonist cutting one (LeavingsOnly) is safe; a bullet, a
flame, a neighbouring blast (KillFinalize) is not. That is the sheet's whole
Swallower mechanism — *"keeping oxygen, and hence the risk, away until the anaerobic
gut"* — expressed as destroy modes, with no special case.

### 1h. Flame explosions heat rooms

`DamageDef Flame` carries `explosionHeatEnergyPerCell 15` (merged def). A detonation
inside an enclosure warms it, which pushes every other native in the room across §1f's
line. That is the chain reaction indoors, for free.

---
