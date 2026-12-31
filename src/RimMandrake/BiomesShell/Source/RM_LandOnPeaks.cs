using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Biomes
{
    // A SHIP LANDS ON IMPASSABLE MOUNTAINS (the user, 2026-12-31: "We should ensure we can land on the mountains where the contagion the forge dwell").
    // Page: design/specs/2026-12-31-land-on-peaks/boundary.md.
    // TileFinder.IsValidTileForNewSettlement refuses each tile with Hilliness.Impassable, for a gravship too. In that one method the read of the hills
    // asks HillsFor instead. The tile itself never changes: the globe draws the peaks, and people on foot cannot cross them, as before.
    [StaticConstructorOnStartup]
    public static class RM_LandOnPeaks
    {
        static int swapped;

        static RM_LandOnPeaks()
        {
            try
            {
                new Harmony("mandrake.rm.biomes.landonpeaks").Patch(AccessTools.Method(typeof(TileFinder), nameof(TileFinder.IsValidTileForNewSettlement)),
                    transpiler: new HarmonyMethod(typeof(RM_LandOnPeaks), nameof(Swap)));
                if (swapped != 1) Log.Error(RM_BiomesMod.LogPrefix + "a ship may be refused on impassable mountains: this version of the game reads the hills "
                                            + swapped + " times where it judges a landing tile, not once");
            }
            catch (Exception e)
            {
                Log.Error(RM_BiomesMod.LogPrefix + "a ship cannot land on impassable mountains: " + e);
            }
        }

        /// <summary>The hills of a tile, as the rule for a new landing or settlement sees them.</summary>
        public static Hilliness HillsFor(Tile tile, bool forGravship) =>
            RM_BiomesSettings.landOnPeaks && forGravship && tile.hilliness == Hilliness.Impassable ? Hilliness.Mountainous : tile.hilliness;

        static IEnumerable<CodeInstruction> Swap(IEnumerable<CodeInstruction> code)
        {
            FieldInfo hills = AccessTools.Field(typeof(Tile), nameof(Tile.hilliness));
            foreach (CodeInstruction c in code)
            {
                if (c.opcode == OpCodes.Ldfld && Equals(c.operand, hills))
                {
                    c.opcode = OpCodes.Ldarg_2; c.operand = null;                // forGravship; the tile stands on the stack
                    yield return c;
                    yield return new CodeInstruction(OpCodes.Call, AccessTools.Method(typeof(RM_LandOnPeaks), nameof(HillsFor)));
                    swapped++;
                    continue;
                }
                yield return c;
            }
        }
    }
}
