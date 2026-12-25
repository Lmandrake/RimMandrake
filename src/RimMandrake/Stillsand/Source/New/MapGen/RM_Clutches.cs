using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // Bar 8: "Some clutches are canteens, some hatch as you come near." The wild roster alone leaves a landing with
    // no clutch to find, so the map is given a few half-buried clutches out on the open sand. Each is one kind of
    // egg: a water clutch (eggs that are a drink) or a trap clutch (eggs that hatch when something living comes
    // close). They look alike from a distance; at least one of each is laid.
    public class RM_GenStep_Clutches : GenStep
    {
        public List<ThingDef> waterEggs = new List<ThingDef>();
        public List<ThingDef> trapEggs = new List<ThingDef>();
        public IntRange clutches = new IntRange(3, 4);
        public IntRange eggsPerClutch = new IntRange(2, 4);
        public float minFromStart = 22f;
        public float maxFromStart = 70f;
        // ST-2 (review_001): no trap clutch within 60 cells of the landing; water clutches may lie nearer
        public float trapMinFromStart = 60f;
        public float trapMaxFromStart = 115f;
        public float spacing = 20f;
        public int attempts = 400;

        public override int SeedPart => 631880241;

        public static readonly List<string> last = new List<string>();

        private static bool Sand(Map map, IntVec3 c)
        {
            if (!c.InBounds(map) || c.Roofed(map) || c.GetEdifice(map) != null || !c.Standable(map)) return false;
            string t = map.terrainGrid.TerrainAt(c)?.defName;
            return t == "Sand" && c.GetFirstItem(map) == null;
        }

        public override void Generate(Map map, GenStepParams parms)
        {
            last.Clear();
            if (!RM_StillsandScope.EggClutches || map == null || map.IsPocketMap) return;
            waterEggs.RemoveAll(d => d == null); trapEggs.RemoveAll(d => d == null);
            if (waterEggs.Count == 0 && trapEggs.Count == 0) return;
            IntVec3 start = RM_MapGenUtil.StartOr(map, map.Center);
            if (!start.InBounds(map)) start = map.Center;
            int want = clutches.RandomInRange;
            List<IntVec3> placed = new List<IntVec3>();
            for (int n = 0; n < want; n++)
            {
                // the first is water, the second a trap, the rest either
                bool trap = n == 1 || (n > 1 && Rand.Bool);
                List<ThingDef> pool = trap ? trapEggs : waterEggs;
                if (pool.Count == 0) pool = trap ? waterEggs : trapEggs;
                ThingDef egg = pool.RandomElement();
                bool isTrap = trapEggs.Contains(egg);
                float lo = isTrap ? trapMinFromStart : minFromStart, hi = isTrap ? trapMaxFromStart : maxFromStart;
                for (int i = 0; i < attempts; i++)
                {
                    IntVec3 c = CellFinder.RandomCell(map);
                    float d = c.DistanceTo(start);
                    if (d < lo || d > hi || c.DistanceToEdge(map) < 8) continue;
                    if (placed.Any(p => p.DistanceTo(c) < spacing)) continue;
                    if (RM_MapGenUtil.Reserved(CellRect.CenteredOn(c, 3))) continue;
                    if (GenRadial.RadialCellsAround(c, 2.9f, true).Any(x => !Sand(map, x))) continue;
                    int count = eggsPerClutch.RandomInRange, laid = 0;
                    foreach (IntVec3 x in GenRadial.RadialCellsAround(c, 1.5f, true).InRandomOrder())
                    {
                        if (laid >= count) break;
                        Thing t = ThingMaker.MakeThing(egg);
                        t.SetForbidden(true, false);
                        if (GenPlace.TryPlaceThing(t, x, map, ThingPlaceMode.Direct)) laid++;
                    }
                    placed.Add(c);
                    last.Add((isTrap ? "trap " : "water ") + egg.defName + "x" + laid + "@" + c + " d=" + c.DistanceTo(start).ToString("0"));
                    break;
                }
            }
        }
    }
}
