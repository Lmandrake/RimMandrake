using RimWorld;
using Verse;

namespace RimMandrake.Webwork
{
    // The wrapped urraveth skeleton: seven plain building pieces laid as one body, scenery and shelter (a map site, never
    // a worldgen feature). Nothing in it is read and nothing in it falls.

    /// <summary>Places the urraveth on a Webwork map with chance RM_WebworkSettings.urravethSiteChance. The planet is
    /// never touched: this is a map GenStep, self-gated on map.Biome like RM_GenStep_WebworkNest.</summary>
    public class RM_GenStep_UrravethRemains : GenStep
    {
        public const int SiteWidth = 15, SiteHeight = 9;
        private const int EdgeMargin = 8;
        private const int PlacementAttempts = 200;

        /// <summary>The body, head east: (defName, min corner x, min corner z) inside the 15 x 9 site.</summary>
        public static readonly (string def, int x, int z)[] Layout =
        {
            ("RM_Urraveth_LimbPile", 1, 2),     // hind legs (z 2 touches the pelvis at z 4; at z 1 a bare row separated them)
            ("RM_Urraveth_LimbPile", 9, 1),     // forelegs
            ("RM_Urraveth_Pelvis", 0, 4),
            ("RM_Urraveth_RibSection", 3, 3),
            ("RM_Urraveth_RibSection", 6, 3),
            ("RM_Urraveth_NeckRun", 9, 5),
            ("RM_Urraveth_Skull", 12, 4),
        };

        public override int SeedPart => 518204377;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (map.Biome == null || map.Biome.defName != RM_GenStep_WebworkNest.WebworkBiomeDefName)
            {
                return;
            }
            if (!RollSite())
            {
                return;
            }
            PlaceSite(map);
        }

        /// <summary>The Mod Settings gate: enabled, then the per-map site chance.</summary>
        public static bool RollSite() => RM_UrravethKernel.RollSite(RM_WebworkSettings.urravethEnabled, RM_WebworkSettings.urravethSiteChance, Rand.Value);

        /// <summary>Everything after the biome and chance gates. Returns pieces placed, or -1 when nothing was.</summary>
        public int PlaceSite(Map map)
        {
            if (!RM_WebworkSettings.urravethEnabled)
            {
                return -1;
            }
            foreach (var row in Layout)
            {
                if (PieceDef(row.def) == null)
                {
                    Log.Warning("[RM Webwork] RM_GenStep_UrravethRemains: " + row.def + " not found; site skipped.");
                    return -1;
                }
            }
            if (!TryFindSite(map, out CellRect site))
            {
                Log.Message("[RM Webwork] RM_GenStep_UrravethRemains: no open " + SiteWidth + "x" + SiteHeight
                    + " ground on this map; no urraveth here.");
                return -1;
            }
            int placed = 0;
            foreach (var row in Layout)
            {
                ThingDef d = PieceDef(row.def);
                IntVec3 min = new IntVec3(site.minX + row.x, 0, site.minZ + row.z);
                CellRect probe = GenAdj.OccupiedRect(IntVec3.Zero, Rot4.North, d.size);
                IntVec3 center = new IntVec3(min.x - probe.minX, 0, min.z - probe.minZ);
                GenSpawn.Spawn(ThingMaker.MakeThing(d), center, map, Rot4.North, WipeMode.Vanish);
                placed++;
            }
            Log.Message("[RM Webwork] RM_GenStep_UrravethRemains: placed the urraveth (" + placed + " pieces) at " + site.CenterCell + ".");
            return placed;
        }

        private static ThingDef PieceDef(string name) => DefDatabase<ThingDef>.GetNamedSilentFail(name);

        private static bool TryFindSite(Map map, out CellRect site)
        {
            for (int i = 0; i < PlacementAttempts; i++)
            {
                IntVec3 c = CellFinder.RandomCell(map);
                CellRect r = new CellRect(c.x, c.z, SiteWidth, SiteHeight);
                if (!RM_UrravethKernel.SiteInMargin(r.minX, r.minZ, r.maxX, r.maxZ, map.Size.x, map.Size.z, EdgeMargin))
                {
                    continue;
                }
                bool ok = true;
                foreach (IntVec3 x in r)
                {
                    if (!x.Standable(map) || x.GetEdifice(map) != null || x.Roofed(map))
                    {
                        ok = false;
                        break;
                    }
                }
                if (ok)
                {
                    site = r;
                    return true;
                }
            }
            site = CellRect.Empty;
            return false;
        }
    }
}
