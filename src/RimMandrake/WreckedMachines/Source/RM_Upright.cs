using RimWorld;
using Verse;

namespace RimMandrake.WreckedMachines
{
    /// <summary>0.2.7 (his walk of 2026-12-25): a machine of this mod that a player cannot turn (the emanators, the distillation
    /// modules) has one picture, and a Graphic_Single turns with the thing's facing: put down facing south, it is drawn upside
    /// down. Every spawn of such a machine - a wreck, a reinstall, a grade swap, a staging call, and a machine a save already holds
    /// (the load respawns it) - takes the def's defaultPlacingRot, on the same cells it would have covered.</summary>
    [HarmonyLib.HarmonyPatch(typeof(GenSpawn), nameof(GenSpawn.Spawn),
        new[] { typeof(Thing), typeof(IntVec3), typeof(Map), typeof(Rot4), typeof(WipeMode), typeof(bool), typeof(bool) })]
    public static class Patch_UprightSpawn
    {
        /// <summary>Proof only (hook UprightOff): off lets a south-facing machine through, to make the "old save" of the proof.</summary>
        public static bool off;

        public static void Prefix(Thing newThing, ref IntVec3 loc, ref Rot4 rot)
        {
            ThingDef def = newThing?.def;
            if (off) return;
            if (def == null || def.rotatable || rot == def.defaultPlacingRot) return;
            if (def.GetCompProperties<CompProperties_WreckedMachine>() == null) return;
            Upright(def, ref loc, ref rot);
            newThing.Rotation = rot;            // not spawned yet: the setter only stores it
        }

        /// <summary>The cell and facing that cover the same cells as (loc, rot) with the def's placing facing.</summary>
        public static void Upright(ThingDef def, ref IntVec3 loc, ref Rot4 rot)
        {
            Rot4 want = def.defaultPlacingRot;
            CellRect was = GenAdj.OccupiedRect(loc, rot, def.size);
            for (int dx = -2; dx <= 2; dx++)
                for (int dz = -2; dz <= 2; dz++)
                {
                    var c = new IntVec3(loc.x + dx, 0, loc.z + dz);
                    if (GenAdj.OccupiedRect(c, want, def.size) == was) { loc = c; rot = want; return; }
                }
            rot = want;                         // no exact match (cannot happen for sizes up to 5): keep the cell
        }
    }
}
