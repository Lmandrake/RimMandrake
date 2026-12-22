using RimWorld;
using Verse;

namespace RimMandrake.Cauldron
{
    // The burning trail, moved from the Lantern Deeps' slick to the Cauldron by the user on 2026-12-22 ("Move Burning slime
    // trail trick to Cauldron"). The zisska carries it: the biome's low sulphur-eater, and the one that spits fire.
    // Each cell it leaves gets Filth_Fuel. That is vanilla's LiquidFuel: it burns, and it dries by itself after 1500 ticks,
    // so the fuse is only ever as long as the last few steps and a herd cannot cover a map with fuel.
    public class RM_CompProperties_FuelTrail : CompProperties
    {
        public ThingDef filth;

        public RM_CompProperties_FuelTrail()
        {
            compClass = typeof(RM_CompFuelTrail);
        }
    }

    public class RM_CompFuelTrail : ThingComp
    {
        private IntVec3 last = IntVec3.Invalid;

        public ThingDef Filth => ((RM_CompProperties_FuelTrail)props).filth;

        public override void CompTickInterval(int delta)
        {
            base.CompTickInterval(delta);
            // 15 ticks: a zisska takes about 27 to cross a cell, so no cell is missed.
            if (parent.Spawned && parent.IsHashIntervalTick(15, delta)) Step();
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            last = IntVec3.Invalid;
        }

        /// <summary>Lays fuel on the cell left since the last call; true when it did.</summary>
        public bool Step()
        {
            IntVec3 pos = parent.Position;
            if (pos == last) return false;
            IntVec3 left = last;
            last = pos;
            if (!RM_CauldronSettings.zisskaTrailEnabled || Filth == null || !left.IsValid || !left.InBounds(parent.Map)) return false;
            // no propagation: a herd on one path keeps one trail instead of a widening pool
            return FilthMaker.TryMakeFilth(left, parent.Map, Filth, shouldPropagate: false);
        }

        // validation.py zisska.zisska_lays_burning_trail: walks a new zisska up to three cells east, counts the fuel on the
        // cells it left, then takes the animal and the fuel away. "moved=N fuel=N flammable=0|1", or why it could not look.
        public static string ProofTrail(Map map)
        {
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_Zisska");
            if (map == null || kind == null) return "no map or kind";
            if (!CellFinder.TryFindRandomCell(map, c => c.DistanceToEdge(map) > 10 && Dry(map, c) && Dry(map, c + IntVec3.East)
                    && Dry(map, c + new IntVec3(2, 0, 0)) && Dry(map, c + new IntVec3(3, 0, 0)), out IntVec3 start))
                return "no dry row of four cells";
            Pawn p = (Pawn)GenSpawn.Spawn(PawnGenerator.GeneratePawn(kind), start, map);
            RM_CompFuelTrail comp = p.TryGetComp<RM_CompFuelTrail>();
            if (comp == null)
            {
                p.Destroy();
                return "moved=0 fuel=0 flammable=0 (no trail comp on the zisska)";
            }
            comp.Step();
            for (int i = 1; i <= 3; i++)
            {
                p.Position = start + new IntVec3(i, 0, 0);
                comp.Step();
            }
            int fuel = 0;
            bool burns = false;
            for (int i = 0; i < 3; i++)
            {
                Thing f = (start + new IntVec3(i, 0, 0)).GetFirstThing(map, comp.Filth);
                if (f == null) continue;
                fuel++;
                burns |= f.FlammableNow;
                f.Destroy();
            }
            p.Destroy();
            return "moved=3 fuel=" + fuel + " flammable=" + (burns ? 1 : 0);
        }

        private static bool Dry(Map map, IntVec3 c)
        {
            return c.InBounds(map) && c.Standable(map) && c.GetFirstPawn(map) == null && c.GetFirstThing(map, ThingDefOf.Filth_Fuel) == null
                && FilthMaker.CanMakeFilth(c, map, ThingDefOf.Filth_Fuel);
        }
    }
}
