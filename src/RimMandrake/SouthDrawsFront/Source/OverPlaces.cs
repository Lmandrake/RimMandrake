using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Runtime.CompilerServices;
using RimWorld;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

namespace RimMandrake.SouthDrawsFront
{
    // Where another mod lays a picture over the plants and buildings and under the pawns: the dark under a great forest, the murk of
    // the Abyss, a great root, the leaves of a canopy. The mod wants the player to see the people there. In the band they would lie
    // under that picture, so a pawn on such a cell draws in the kernel's second band, over it, and what stands south of the pawn is
    // drawn once more over it (SouthernPlantsOverAnimals.cs). An item or a corpse goes there too when the picture lies under the
    // Item layer, as vanilla has it; an item gets no copies.
    // The places are read from the pictures themselves: from the map layers when they are made, and from big meshes that a mod draws
    // every frame, where they lay in this frame or the one before.
    public static class OverPlaces
    {
        private class Cells
        {
            public ushort[] pictures;     // per cell: how many printed pictures lie over it
            public ushort[] underItems;   // of those, the ones under the Item layer
            public readonly List<Seen_> frame = new List<Seen_>();
            public readonly HashSet<(int, int, int, int)> tiles = new HashSet<(int, int, int, int)>();
            public readonly Dictionary<int, bool> before = new Dictionary<int, bool>();   // cells whose count changed since the last frame: were pictures over it?
            public bool any, reprintAll;
        }

        private struct Seen_
        {
            public float x0, x1, z0, z1, y;
            public int frame, since;
        }

        private class Printed
        {
            public Map map;
            public Cells counted;         // where the cells below were counted: Reset throws that away
            public readonly List<int> cells = new List<int>();
            public bool underItems;
        }

        private static readonly ConditionalWeakTable<Map, Cells> maps = new ConditionalWeakTable<Map, Cells>();
        private static readonly ConditionalWeakTable<LayerSubMesh, Printed> prints = new ConditionalWeakTable<LayerSubMesh, Printed>();
        private static readonly FieldInfo LayerMap = typeof(MapDrawLayer).GetField("map", BindingFlags.Instance | BindingFlags.NonPublic);
        private const float Tile = 24f;          // cells: a larger picture covers a whole land and has clear places in it
        private const float ClearVeil = 0.01f;   // alpha
        private const int Stays = 30;            // frames

        internal static Map MapOf(MapDrawLayer layer) => (Map)LayerMap.GetValue(layer);

        private static Cells For(Map map)
        {
            if (!maps.TryGetValue(map, out Cells c))
            {
                int n = map.cellIndices.NumGridCells;
                maps.Add(map, c = new Cells { pictures = new ushort[n], underItems = new ushort[n] });
            }
            return c;
        }

        /// <summary>Is there such a picture anywhere on this map? Then the pictures of southern things are kept for the copies.</summary>
        public static bool Any(Map map) => map != null && maps.TryGetValue(map, out Cells c) && c.any;

        private static void First(Cells c)
        {
            if (!c.any)
                c.any = c.reprintAll = true;
        }

        /// <summary>A map layer is made again: its old pictures no longer count.</summary>
        internal static void Forget(LayerSubMesh mesh)
        {
            if (!prints.TryGetValue(mesh, out Printed p) || p.cells.Count == 0)
                return;
            if (p.map != null && maps.TryGetValue(p.map, out Cells c) && c == p.counted)
                foreach (int i in p.cells)
                {
                    c.pictures[i]--;
                    if (p.underItems) ItemsChange(c, i, -1);
                }
            p.cells.Clear();
        }

        internal static void Remember(Map map, LayerSubMesh mesh, float x0, float x1, float z0, float z1, float y)
        {
            Cells c = For(map);
            First(c);
            Printed p = prints.GetOrCreateValue(mesh);
            p.map = map;
            p.counted = c;
            if (p.cells.Count == 0)
                p.underItems = y < K.LayerAltitude(K.ItemLayer);
            foreach (int i in Over(map, x0, x1, z0, z1))
            {
                p.cells.Add(i);
                c.pictures[i]++;
                if (p.underItems) ItemsChange(c, i, 1);
            }
        }

        private static IEnumerable<int> Over(Map map, float x0, float x1, float z0, float z1)
        {
            int ax = Mathf.Max(0, Mathf.FloorToInt(x0 + 0.01f)), bx = Mathf.Min(map.Size.x - 1, Mathf.FloorToInt(x1 - 0.01f));
            int az = Mathf.Max(0, Mathf.FloorToInt(z0 + 0.01f)), bz = Mathf.Min(map.Size.z - 1, Mathf.FloorToInt(z1 - 0.01f));
            for (int z = az; z <= bz; z++)
                for (int x = ax; x <= bx; x++)
                    yield return z * map.Size.x + x;
        }

        private static void ItemsChange(Cells c, int cell, int by)
        {
            if (!c.before.ContainsKey(cell))
                c.before.Add(cell, c.underItems[cell] > 0);
            c.underItems[cell] = (ushort)(c.underItems[cell] + by);
        }

        /// <summary>A big picture that a mod draws every frame.</summary>
        internal static void Seen(Map map, float x0, float x1, float z0, float z1, float y)
        {
            Cells c = For(map);
            First(c);
            int now = Time.frameCount;
            int since = now;
            for (int i = c.frame.Count - 1; i >= 0; i--)
            {
                Seen_ s = c.frame[i];
                bool same = s.x0 == x0 && s.z0 == z0 && s.x1 == x1 && s.z1 == z1 && s.y == y;
                if (same)
                    since = s.since;
                if (same || now - s.frame > 1)
                    c.frame.RemoveAt(i);
            }
            c.frame.Add(new Seen_ { x0 = x0, x1 = x1, z0 = z0, z1 = z1, y = y, frame = now, since = since });
            // A drifting mist never stays: it must not print the items of its path again and again.
            if (now - since < Stays || y >= K.LayerAltitude(K.ItemLayer) || x1 - x0 > Tile || z1 - z0 > Tile
                || !c.tiles.Add((Mathf.RoundToInt(x0 * 4f), Mathf.RoundToInt(x1 * 4f), Mathf.RoundToInt(z0 * 4f), Mathf.RoundToInt(z1 * 4f))))
                return;
            foreach (int i in Over(map, x0, x1, z0, z1))   // items are printed: a picture that stayed so long is taken to stay
                ItemsChange(c, i, 1);
        }

        private static bool InFrame(Map map, Cells c, IntVec3 at, bool items)
        {
            float x = at.x + 0.5f, z = at.z + 0.5f;
            int now = Time.frameCount;
            foreach (Seen_ s in c.frame)
            {
                if (now - s.frame > 1 || x < s.x0 || x > s.x1 || z < s.z0 || z > s.z1 || items && s.y >= K.LayerAltitude(K.ItemLayer))
                    continue;
                if (s.x1 - s.x0 <= Tile && s.z1 - s.z0 <= Tile || SouthernPlantsOverAnimals.VeilAt == null
                    || SouthernPlantsOverAnimals.VeilAt(map, x, z).a > ClearVeil)
                    return true;
            }
            return false;
        }

        /// <summary>Does a pawn on this cell stand under such a picture?</summary>
        internal static bool Pawns(Map map, IntVec3 at)
        {
            return maps.TryGetValue(map, out Cells c) && at.InBounds(map)
                && (c.pictures[map.cellIndices.CellToIndex(at)] > 0 || c.frame.Count > 0 && InFrame(map, c, at, items: false));
        }

        /// <summary>Does a corpse on this cell lie under a picture that vanilla's order has it over? It is drawn every frame, so the
        /// southern things are copied over it as over a pawn.</summary>
        internal static bool Corpses(Map map, IntVec3 at)
        {
            return Items(map, at) || maps.TryGetValue(map, out Cells c) && c.frame.Count > 0 && InFrame(map, c, at, items: true);
        }

        /// <summary>Does an item on this cell lie under a picture that vanilla's order has it over? (Not under a dark that covers a
        /// whole land: an item is printed and gets no copies, so there it lies in the dark with the plants beside it.)</summary>
        internal static bool Items(Map map, IntVec3 at)
        {
            return maps.TryGetValue(map, out Cells c) && at.InBounds(map) && c.underItems[map.cellIndices.CellToIndex(at)] > 0
                && (SaysWhatIsPainted == null || !SaysWhatIsPainted() || SouthernPlantsOverAnimals.Painted(map, at));
        }

        /// <summary>Does another mod say (at SouthernPlantsOverAnimals.Stands) on which cells its pictures are solid? A picture is a
        /// square with clear places: beside the root in it, an item keeps its row. When nobody says it, the whole square counts, for an
        /// item under a root is lost to the player.</summary>
        internal static Func<bool> SaysWhatIsPainted;

        /// <summary>When a frame's things are drawn: print again what the new pictures changed.</summary>
        public static void FrameDone(Map ___map)
        {
            if (___map == null || !maps.TryGetValue(___map, out Cells c))
                return;
            if (c.reprintAll)
                ___map.mapDrawer.WholeMapChanged(MapMeshFlagDefOf.Things);
            else
                foreach (KeyValuePair<int, bool> kv in c.before)
                {
                    // A layer that was made again as it was takes its pictures away and lays them down: nothing changed.
                    if (kv.Value == c.underItems[kv.Key] > 0)
                        continue;
                    IntVec3 at = ___map.cellIndices.IndexToCell(kv.Key);
                    foreach (Thing t in at.GetThingList(___map))
                        if (t.def.category == ThingCategory.Item)
                        {
                            ___map.mapDrawer.MapMeshDirty(at, MapMeshFlagDefOf.Things);
                            break;
                        }
                }
            c.reprintAll = false;
            c.before.Clear();
        }

        /// <summary>For the live probe: how many cells lie under printed pictures (all, and those under the Item layer), and the pictures
        /// that are drawn each frame, as x0 x1 z0 z1 y.</summary>
        internal static string Told(Map map)
        {
            if (!maps.TryGetValue(map, out Cells c))
                return "none";
            int under = 0, items = 0;
            for (int i = 0; i < c.pictures.Length; i++)
            {
                if (c.pictures[i] > 0) under++;
                if (c.underItems[i] > 0) items++;
            }
            string all = under + " cells, " + items + " under items";
            for (int i = 0; i < c.frame.Count && i < 12; i++)
            {
                Seen_ s = c.frame[i];
                all += ", " + string.Join(" ", s.x0.ToString("F1", inv), s.x1.ToString("F1", inv), s.z0.ToString("F1", inv), s.z1.ToString("F1", inv), s.y.ToString("F4", inv));
            }
            return all;
        }

        private static readonly CultureInfo inv = CultureInfo.InvariantCulture;

        /// <summary>The order was switched: every place is read again.</summary>
        internal static void Reset(Map map)
        {
            maps.Remove(map);
        }
    }
}
