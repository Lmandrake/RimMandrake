// Where the ship waits when it arrives on a new map. "...so we don't have to build hoaky landing pads into every map" (the owner,
// 2026-12-31): the ground as it grew is asked first, and nothing on it is touched. A map with no place at any turn of the ship (a tile that
// is all mountain) opens a hollow with a ragged edge where the least rock must go, before the plants grow, so that they grow in it too.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public static class RM_Arrival
    {
        internal const string FreeVar = "RM_ShipPlaceIsFree", NoClearingVar = "DontGenerateClearedGravShipTerrain";
        private const int HollowMin = 2, HollowMax = 9;

        public struct Place { public IntVec3 root; public int turns; public bool natural; public int opened; }

        internal static HullShape Hull(IEnumerable<IntVec3> cells) { return HullShape.From(cells.Select(c => new KeyValuePair<int, int>(c.x, c.z))); }

        /// <summary>What must go for the ship to stand, as a price. Water and lava can only be filled in, so they cost the most.</summary>
        private static int Cost(byte code)
        {
            switch ((FieldCode)code)
            {
                case FieldCode.Free: return 0;
                case FieldCode.Edge: case FieldCode.Zone: return -1;
                case FieldCode.MountainRock: case FieldCode.MountainRoof: return 1;
                case FieldCode.Trunk: return 3;
                default: return 1000;
            }
        }

        /// <summary>A place for the hull: the nearest to `near` that the ground has, the ship's own turn first; else a hollow is opened.
        /// `near` invalid: any place near the middle of the map. `used`: ground another step took, left alone, and ruins with it, when there is other ground.</summary>
        public static Place Find(Map map, HullShape hull, IntVec3 near, List<CellRect> used)
        {
            var reader = new RM_FieldReader(map);
            while (!reader.Step(1000f)) { }
            int w = reader.w, h = reader.h, allowed = RM_CrushKernel.WaterAllowance(hull.cells, GravshipLandingSettings.waterOverhangShare);
            var shapes = new HullShape[4];
            shapes[0] = hull;
            for (int i = 1; i < 4; i++) shapes[i] = shapes[i - 1].Turned();
            var built = new bool[w * h];
            for (int i = 0; i < built.Length; i++) built[i] = map.edificeGrid[i] != null && !reader.rock[i];
            // A ship that has its place stays on it while the place is good. UsedRects can hold that very ground for this ship.
            if (near.IsValid && RM_FieldKernel.Stands(reader.codes, built, w, h, hull, near.x, near.z, allowed)) return At(near.z * w + near.x, w, 0);
            byte[] kept = reader.codes;
            if (used != null)
            {
                kept = (byte[])reader.codes.Clone();
                // A ruin that no rectangle names is ground of its own as well: the ship can crush it, but the player chooses that.
                for (int i = 0; i < kept.Length; i++) if (kept[i] == (byte)FieldCode.Free && built[i]) kept[i] = (byte)FieldCode.Zone;
                foreach (CellRect r in used) foreach (IntVec3 c in r.ClipInsideMap(map)) kept[c.z * w + c.x] = (byte)FieldCode.Zone;
            }
            IntVec3 goal = near.IsValid ? near : map.Center;
            foreach (byte[] codes in kept == reader.codes ? new[] { kept } : new[] { kept, reader.codes })
                for (int t = 0; t < 4; t++)
                {
                    FieldAnswer a = RM_FieldKernel.Solve(codes, w, h, shapes[t], allowed);
                    if (a.places == 0) continue;
                    // Not always the very middle: a random place of the middle ground, as the base game does.
                    if (!near.IsValid)
                    {
                        var middle = new List<int>();
                        int reach = w * w / 25;
                        for (int i = 0; i < a.anchors.Length; i++)
                            if (a.anchors[i] && Off(i, w, goal, shapes[t]) < reach) middle.Add(i);
                        if (middle.Count > 0) return At(middle.RandomElement(), w, t);
                    }
                    int x = goal.x, z = goal.z;
                    if (!near.IsValid) { x -= (shapes[t].minX + shapes[t].maxX) / 2; z -= (shapes[t].minZ + shapes[t].maxZ) / 2; }
                    return At(RM_FieldKernel.Nearest(a.anchors, w, h, x, z), w, t);
                }
            int best = -1, turn = 0; long least = long.MaxValue;
            for (int t = 0; t < 4; t++)
            {
                int at = RM_FieldKernel.Cheapest(reader.codes, w, h, shapes[t], Cost, goal.x, goal.z, out long price);
                if (at >= 0 && price < least) { best = at; turn = t; least = price; }
            }
            if (best < 0) return new Place { root = IntVec3.Invalid };
            Place p = At(best, w, turn);
            p.natural = false;
            p.opened = Open(map, reader, shapes[turn], p.root, allowed);
            return p;
        }

        private static long Off(int root, int w, IntVec3 goal, HullShape s)
        {
            long dx = root % w + (s.minX + s.maxX) / 2 - goal.x, dz = root / w + (s.minZ + s.maxZ) / 2 - goal.z;
            return dx * dx + dz * dz;
        }

        private static Place At(int root, int w, int turns) { return new Place { root = new IntVec3(root % w, 0, root / w), turns = turns, natural = true }; }

        private static int Open(Map map, RM_FieldReader reader, HullShape hull, IntVec3 root, int allowed)
        {
            int w = reader.w, h = reader.h, n = 0;
            var on = new bool[w * h];
            var under = new HashSet<IntVec3>();
            int wet = 0; bool bad = false;
            foreach (KeyValuePair<int, int> c in hull.Cells())
            {
                var cell = new IntVec3(root.x + c.Key, 0, root.z + c.Value);
                int i = cell.z * w + cell.x;
                on[i] = true; under.Add(cell);
                if (reader.codes[i] == (byte)FieldCode.DeepWater) wet++;
                else bad |= Cost(reader.codes[i]) >= 1000;
            }
            // Rock goes with a ragged border, a trunk only where the hull itself comes down.
            bool rock = under.Any(c => reader.codes[c.z * w + c.x] == (byte)FieldCode.MountainRock || reader.codes[c.z * w + c.x] == (byte)FieldCode.MountainRoof);
            bool[] open = rock ? RM_FieldKernel.Hollow(on, w, h, HollowMin, HollowMax, map.Tile.GetHashCode() ^ map.uniqueID) : on;
            for (int i = 0; i < open.Length; i++)
            {
                if (!open[i]) continue;
                IntVec3 cell = map.cellIndices.IndexToCell(i);
                if (!cell.InBounds(map, 1)) continue;
                Building e = map.edificeGrid[i];
                if (rock && e != null && RM_LandingJudge.IsRock(e.def)) { e.Destroy(DestroyMode.Vanish); n++; }
                RoofDef roof = map.roofGrid.RoofAt(i);
                if (rock && roof != null && roof.isNatural) map.roofGrid.SetRoof(cell, null);
                if (!on[i]) continue;
                List<Thing> things = map.thingGrid.ThingsListAt(cell);
                for (int k = things.Count - 1; k >= 0; k--) if (RM_LandingJudge.IsGreatTrunk(things[k])) { things[k].Destroy(DestroyMode.Vanish); n++; }
            }
            // The last resort, for a map that is all deep water or lava: the base game's own clearing, which lays ground under the hull.
            if (bad || wet > allowed) GravshipPlacementUtility.ClearArea(map, IntVec3.Zero, under, GravshipPlacementUtility.ClearMode.AllButNonTreePlants);
            RM_LandingJudge.Forget();
            return n;
        }

        private static void Take(Map map, Gravship ship, Place p)
        {
            for (int i = 0; i < p.turns; i++) ship.Rotation = ship.Rotation.Rotated(RotationDirection.Clockwise);
            MapGenerator.PlayerStartSpot = p.root;
        }

        internal static void Reserve(Map map, Gravship ship)
        {
            // Nothing is reserved: a reserved rectangle stays bare when the plants grow, and shows the shape of the ship. The last step finds the
            // ship a place beside the ruins that came.
            Place p = WithRegions(map, () => Find(map, Hull(ship.Foundations.Keys), IntVec3.Invalid, Used()));
            if (!p.root.IsValid) return;
            Take(map, ship, p);
            Say(map, "chosen", p);
        }

        internal static void Settle(Map map, Gravship ship)
        {
            Place p = WithRegions(map, () => Find(map, Hull(ship.Foundations.Keys), MapGenerator.PlayerStartSpot, Used()));
            if (!p.root.IsValid) return;
            Take(map, ship, p);
            foreach (IntVec3 c in ship.Foundations.Keys)
                if ((c + p.root).InBounds(map) && !(c + p.root).Roofed(map) && map.fogGrid.IsFogged(c + p.root)) map.fogGrid.FloodUnfogAdjacent(c + p.root);
            Say(map, "settled", p);
        }

        private static List<CellRect> Used() { return MapGenerator.GetOrGenerateVar<List<CellRect>>("UsedRects"); }

        private static Place WithRegions(Map map, System.Func<Place> ask)
        {
            bool regions = map.regionAndRoomUpdater.Enabled;
            map.regionAndRoomUpdater.Enabled = true;
            try { return ask(); }
            finally { map.regionAndRoomUpdater.Enabled = regions; }
        }

        private static void Say(Map map, string what, Place p)
        {
            Log.Message("[RimMandrake.GravshipLanding] arrival map " + map.Tile + ": place " + what + " at " + p.root + ", " + p.turns + " quarter turns, "
                + (p.natural ? "on the ground as it is." : "a hollow opened, " + p.opened + " rocks and trunks gone."));
        }
    }
}
