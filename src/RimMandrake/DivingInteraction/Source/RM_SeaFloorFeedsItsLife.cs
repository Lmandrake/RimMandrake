using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.DivingInteraction
{
    // The water of a sea floor carries food: everything above rains down, and the small life of the floor picks through it.
    // So an animal of the floor's own sea, standing in that water, is fed by it before it starves. It still eats first
    // whatever it finds (a plant, a carcass), because the water feeds only at the engine's urgent-hunger line. A hunter
    // lives by its hunt and gets nothing.
    //
    // MEASURED 2027-01-01 on a fresh map of each floor, one day: of 97 animals of the Scald 26 were left, and not one corpse.
    // Its plants are inedible, a beast of 0.05 body size empties its stomach in some hours, and the engine sends a starving
    // wild animal off the map (Animal think tree, LeaveIfStarving). The essarn of the Grey Sea fell from 66 to 1.
    [HarmonyPatch(typeof(Need_Food), nameof(Need_Food.NeedInterval))]
    public static class Patch_SeaFloorFeedsItsLife
    {
        public static void Postfix(Need_Food __instance, Pawn ___pawn)
        {
            if (!___pawn.Spawned || !___pawn.RaceProps.Animal || ___pawn.RaceProps.predator
                || __instance.CurLevelPercentage >= __instance.PercentageThreshUrgentlyHungry
                || !RM_DivingSettings.masterEnabled || !RM_DivingSettings.seaFloorFeedsItsLife
                || !RM_SeabedFloorLife.IsFloorMap(___pawn.Map)
                || ___pawn.Map.Biome.CommonalityOfAnimal(___pawn.kindDef) <= 0f)
            {
                return;
            }
            __instance.CurLevel = __instance.MaxLevel;
        }
    }
}
