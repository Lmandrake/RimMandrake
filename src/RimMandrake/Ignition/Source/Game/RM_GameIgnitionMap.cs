// The RimWorld map as the kernels see it (IIgnitionMap): fuel, dryness, air blocking, submersion and foam, read from the
// game's own state. The kernels decide; this adapter only reads and records.
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public sealed class RM_GameIgnitionMap : IIgnitionMap, IIgnitionKindMap
    {
        private readonly RM_IgnitionMapComponent comp;
        private readonly Map map;

        public RM_GameIgnitionMap(RM_IgnitionMapComponent comp)
        {
            this.comp = comp;
            map = comp.map;
        }

        public int Width => comp.Width;
        public int Height => comp.Height;

        /// <summary>The weather's dryness: rain and snow wet the ground; a dry clear day is fully dry.</summary>
        public double GlobalDryness
        {
            get
            {
                float rain = map.weatherManager.RainRate;
                float snow = map.weatherManager.SnowRate;
                return IgnitionMath.Clamp(1.0 - 0.8 * rain - 0.5 * snow, 0.15, 1.0);
            }
        }

        public bool InBounds(Cell2 c) => c.X >= 0 && c.Y >= 0 && c.X < comp.Width && c.Y < comp.Height;

        public FuelKind FuelAt(Cell2 c)
        {
            if (!InBounds(c)) return FuelKind.Bare;
            int i = comp.Idx(c.X, c.Y);
            if (comp.FuelSpent(i)) return FuelKind.Burned;
            if (comp.IsFloatingSpill(i)) return FuelKind.Dry;
            if (comp.wetness[i] >= RM_IgnitionMapComponent.WetFuelThreshold) return FuelKind.Wet;
            IntVec3 cell = RM_IgnitionMapComponent.IV(c);
            TerrainDef terr = cell.GetTerrain(map);
            if (terr != null && terr.IsWater) return FuelKind.Water;
            Building ed = cell.GetEdifice(map);
            if (ed != null)
            {
                // the stuffed stat: def.BaseFlammability ignores the stuff, so a granite or plasteel wall read as wood
                float edFlam = ed.GetStatValue(StatDefOf.Flammability);
                if (ed is Building_Door) return edFlam > 0f ? FuelKind.Door : FuelKind.Stone;
                if (ed.def.Fillage == FillCategory.Full) return edFlam > 0f ? FuelKind.Wood : FuelKind.Stone;
            }
            Plant p = cell.GetPlant(map);
            if (p != null && p.def.BaseFlammability > 0f)
            {
                if (p.def.plant.IsTree) return FuelKind.Wood;
                if (p.def.plant.harvestTag == "Standard" && p.def.plant.Sowable && p.Growth > 0.5f) return FuelKind.Green;
                if (p.def.plant.visualSizeRange.max >= 1.2f) return FuelKind.Brush;
                return FuelKind.Dry;
            }
            if (comp.HasDeclaredGroundFuel(i)) return FuelKind.Dry;
            // a puddle of fuel carries the front over bare ground (0.2.0; with the moving front on, nothing else does)
            if (RM_IgnitionSettings.fireKindsBehaviourEnabled && comp.SpillKindAt(cell) != RM_FireKind.None) return FuelKind.Dry;
            return FuelKind.Bare;
        }

        /// <summary>Each kind of fuel catches and lasts in its own way; dry grass and brush as before (RM_FireKindKernel).</summary>
        public FuelProfile ProfileAt(Cell2 c, FuelKind fuel, FuelProfile today) => comp.FrontProfile(RM_IgnitionMapComponent.IV(c), fuel, today);

        public void SetFuel(Cell2 c, FuelKind fuel)
        {
            if (fuel == FuelKind.Burned) comp.MarkBurned(comp.Idx(c.X, c.Y));
        }

        public double DrynessAt(Cell2 c)
        {
            if (!InBounds(c)) return 0.0;
            int i = comp.Idx(c.X, c.Y);
            // a floating declared fuel burns on the water: its wetting never dampens it
            double wet = comp.IsFloatingSpill(i) ? 0.0 : comp.wetness[i];
            return IgnitionMath.Clamp(GlobalDryness * (1.0 - wet), 0.0, 1.0);
        }

        public bool BlocksAir(Cell2 c)
        {
            if (!InBounds(c)) return true;
            Building ed = RM_IgnitionMapComponent.IV(c).GetEdifice(map);
            if (ed == null) return false;
            if (ed is Building_Door door) return !door.Open;
            return ed.def.Fillage == FillCategory.Full;
        }

        public bool IsSubmerged(Cell2 c)
        {
            if (!InBounds(c)) return false;
            if (comp.IsFloatingSpill(comp.Idx(c.X, c.Y))) return false;
            if (comp.IsDeclaredSubmerged(comp.Idx(c.X, c.Y))) return true;
            TerrainDef terr = RM_IgnitionMapComponent.IV(c).GetTerrain(map);
            return terr != null && terr.IsWater;
        }

        public bool HasFirefoam(Cell2 c)
        {
            if (!InBounds(c)) return false;
            IntVec3 cell = RM_IgnitionMapComponent.IV(c);
            var things = cell.GetThingList(map);
            for (int k = 0; k < things.Count; k++)
                if (things[k].def == ThingDefOf.Filth_FireFoam) return true;
            return false;
        }

        // the game keeps no breach list: a burned-through wall or door is really destroyed, and Air reads rooms from the game
        public void RecordBreach(Cell2 c)
        {
        }
    }
}
