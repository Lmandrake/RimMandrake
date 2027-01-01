using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.DivingInteraction
{
    // SEA_DIVE_MAPS_BUILD_1. ENGINE ANSWER, MEASURED live 2026-09-26 (this
    // item's own ledger): a sea BiomeDef's <wildAnimals> never ambient-
    // spawns at a spawnable cell — the vanilla spawn chooser reads
    // BiomeAt(cell) per cell, and a sea biome's only cells are its
    // unstandable water, so its own wildAnimals list is never consulted at
    // a cell an animal could actually stand on. Design consequence, same
    // note: "dive/floor maps must seed their own cast via their generator
    // or a map component." This GenStep is that seeding.
    //
    // One class for all eight floor generators. On the sea-floor layer (RM_SeabedGenerator_*) it fills the floor to the
    // density of its biome; on the hatch's small pocket maps (RM_SeaDiveGenerator_*) it seeds by kind, and the engine's
    // Animals step fills after it.
    public class GenStep_SeaFloorFauna : GenStep
    {
        // Tuned low deliberately: these are pocket maps ~50x50, not a full
        // world tile, and every sea's animalDensity here is already small
        // (0.1-0.15). This is a placeholder population size — the exact
        // "how many bottom-walkers should a diver actually meet" number is
        // owed to a live walk with the owner, same posture as every other
        // sea-floor content decision on this item.
        public float countPerAnimalDensity = 20f;

        public override int SeedPart => 8362342;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_DivingSettings.masterEnabled)
            {
                return; // DIVING_SETTINGS_CONTRACT_1: master off seeds nothing
            }
            if (RM_SeabedFloorLife.IsFloorMap(map))
            {
                FillLikeTheSea(map);
                return;
            }

            BiomeDef biome = RM_SeaFloorIdentity.SeaBiomeOf(map) ?? map.Biome;
            if (biome == null)
            {
                return;
            }

            int totalToSpawn = Mathf.Max(1, Mathf.RoundToInt(countPerAnimalDensity * Mathf.Max(biome.animalDensity, 0.05f)));

            foreach (PawnKindDef kind in biome.AllWildAnimals)
            {
                float commonality = biome.CommonalityOfAnimal(kind);
                if (commonality <= 0f)
                {
                    continue;
                }

                // Stochastic rounding: floor(expected) plus a roll on the fraction, so a rare
                // species (0.01-0.04 commonality apex creature) keeps its chance and the count
                // has no jump at the old RoundToInt 0.5 boundary.
                float expected = totalToSpawn * commonality;
                int countForKind = Mathf.FloorToInt(expected);
                if (Rand.Chance(expected - countForKind))
                {
                    countForKind++;
                }

                for (int i = 0; i < countForKind; i++)
                {
                    if (!CellFinder.TryFindRandomCell(map, c => c.Standable(map) && !c.Fogged(map), out IntVec3 cell))
                    {
                        continue;
                    }

                    PawnGenerationRequest request = new PawnGenerationRequest(
                        kind,
                        null,
                        PawnGenerationContext.NonPlayer,
                        forceGenerateNewPawn: true,
                        canGeneratePawnRelations: false);
                    Pawn pawn = PawnGenerator.GeneratePawn(request);
                    GenSpawn.Spawn(pawn, cell, map);
                }
            }
        }

        // A floor of the sea-floor layer starts as full as its biome says (the sea's density x the floor factor x the
        // player's setting), in the kinds, weights and group sizes of the sea's own cast: the rule of the engine's Animals
        // step, run here at 900 because RM_ChillRimeTerraces (920) grows from the krellik that already stand on the floor.
        // The same spawner refills the floor later, so a floor starts at the level that it keeps.
        private static void FillLikeTheSea(Map map)
        {
            // danger: a cast whose every kind weighs 0 never fills the map; the engine's own step stops at the same count
            for (int i = 0; i < 10000 && !map.wildAnimalSpawner.AnimalEcosystemFull; i++)
            {
                if (!map.wildAnimalSpawner.SpawnRandomWildAnimalAt(RCellFinder.RandomAnimalSpawnCell_MapGen(map), canFlyIn: false))
                {
                    break;
                }
            }
        }
    }

    // A sea floor lies under its sea, so a creature of the water is at home on every cell of it. The engine asks for a cell of
    // water terrain on the map before it lets any waterSeeker kind spawn, and the floor is painted as walkable ground: all ten
    // kinds of the Scald are water seekers, and a Scald floor with no pool on it could never hold or regain one animal.
    [HarmonyPatch(typeof(WildAnimalSpawner), "CommonalityOfAnimalNow")]
    public static class Patch_SeaFloorIsWater
    {
        public static void Postfix(PawnKindDef def, Map ___map, ref float __result)
        {
            if (__result > 0f || !def.RaceProps.waterSeeker || ___map.terrainGrid.AnyWaterCells
                || !RM_DivingSettings.masterEnabled || !RM_SeabedFloorLife.IsFloorMap(___map))
            {
                return;
            }
            __result = ___map.Biome.CommonalityOfAnimal(def) / def.wildGroupSize.Average;
        }
    }
}
