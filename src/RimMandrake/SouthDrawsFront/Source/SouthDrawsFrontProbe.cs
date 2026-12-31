using System.Collections.Generic;
using System.Globalization;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    /// <summary>Where the pictures of each thing went while the probe looked: their box on the map and their heights, as they were
    /// given to the graphics card or written into the map mesh.</summary>
    internal class Captured
    {
        public struct Pictures
        {
            public float x0, x1, z0, z1, lo, hi;
        }

        public readonly Map map;
        public readonly Dictionary<Thing, Pictures> of = new Dictionary<Thing, Pictures>();     // printed in the map mesh
        // Drawn in real time, in the last frame only: a thing that moves, or that a mist passes, has other heights in each frame.
        private readonly Dictionary<Thing, Pictures> drawn = new Dictionary<Thing, Pictures>();
        private int frame = -1;

        public Captured(Map map) => this.map = map;

        public void Point(Thing t, float x, float z, float y) => Point(of, t, x, z, y);

        /// <summary>The printed and the drawn pictures of each thing, together.</summary>
        public Dictionary<Thing, Pictures> Together()
        {
            foreach (KeyValuePair<Thing, Pictures> kv in drawn)
            {
                Point(kv.Key, kv.Value.x0, kv.Value.z0, kv.Value.lo);
                Point(kv.Key, kv.Value.x1, kv.Value.z1, kv.Value.hi);
            }
            drawn.Clear();
            return of;
        }

        private void Point(Dictionary<Thing, Pictures> of, Thing t, float x, float z, float y)
        {
            if (t == null || t.Map != map)
                return;
            if (!of.TryGetValue(t, out Pictures p))
                p = new Pictures { x0 = x, x1 = x, z0 = z, z1 = z, lo = y, hi = y };
            p.x0 = Mathf.Min(p.x0, x); p.x1 = Mathf.Max(p.x1, x); p.z0 = Mathf.Min(p.z0, z); p.z1 = Mathf.Max(p.z1, z);
            p.lo = Mathf.Min(p.lo, y); p.hi = Mathf.Max(p.hi, y);
            of[t] = p;
        }

        public void Quad(Thing t, Vector3 center, Vector2 size)
        {
            Point(t, center.x - size.x * 0.5f, center.z - size.y * 0.5f, center.y);
            Point(t, center.x + size.x * 0.5f, center.z + size.y * 0.5f, center.y);
        }

        public void Drawn(Thing t, Mesh mesh, Matrix4x4 m, float y)
        {
            if (mesh == null)
                return;
            Bounds b = mesh.bounds;
            float halfX = Mathf.Abs(m.m00) * b.extents.x + Mathf.Abs(m.m02) * b.extents.z, halfZ = Mathf.Abs(m.m20) * b.extents.x + Mathf.Abs(m.m22) * b.extents.z;
            float x = m.m03 + m.m00 * b.center.x + m.m02 * b.center.z, z = m.m23 + m.m20 * b.center.x + m.m22 * b.center.z;
            if (frame != Time.frameCount)
            {
                drawn.Clear();
                frame = Time.frameCount;
            }
            Point(drawn, t, x - halfX, z - halfZ, y);
            Point(drawn, t, x + halfX, z + halfZ, y);
        }
    }

    public static partial class SouthDrawsFrontPatches
    {
        // One that walks from row to row goes behind the things of the southern row about halfway: nearer than this, either may be in front.
        private const float HalfWay = 0.94f;   // of Band's walking foot: 0.73 of the way
        private const int MostNamed = 30, NamedOfPair = 4;   // the answer travels as one line through the bridge

        /// <summary>Live probe, step one (prove_draw_order_live.py, by jawa/static_call): from now on note where each picture goes,
        /// and make the map mesh again. Let the game draw a few frames, then ask Probe.</summary>
        public static string ProbeStart()
        {
            Map map = Find.CurrentMap;
            if (map == null)
                return "map=none";
            Band.Capture = new Captured(map);
            Band.MovedOwned = Band.MovedLoose = 0;
            map.mapDrawer.RegenerateEverythingNow();
            return "started";
        }

        /// <summary>Step two: every two things on the current map whose pictures meet while one stands a row south of the other (or most of
        /// one: HalfWay). "pairs=kindSouth>kindNorth:right/wrong,..." counts them by kind; "wrong=south|north|zS|zN|yS|yN|sides of S|sides of N" names those
        /// where the southern one is not in front (larger y = in front). A southern thing drawn again over a pawn under a
        /// forest's dark counts as right. Allocates; never per frame.</summary>
        public static string Probe()
        {
            CultureInfo inv = CultureInfo.InvariantCulture;
            var sb = new StringBuilder();
            sb.Append("setting=").Append(SouthDrawsFrontSettings.southDrawsFront ? 1 : 0).Append(";pawnRouted=").Append(pawnRouted ? 1 : 0)
              .Append(";printRouted=").Append(printRouted ? 1 : 0).Append(";realtimeRouted=").Append(realtimeRouted ? 1 : 0)
              .Append(";picturesRouted=").Append(picturesRouted ? 1 : 0).Append(";layersRouted=").Append(layersRouted ? 1 : 0)
              .Append(";overRouted=").Append(overRouted ? 1 : 0).Append(";movedOwned=").Append(Band.MovedOwned).Append(";movedLoose=").Append(Band.MovedLoose);
            Captured seen = Band.Capture;
            Band.Capture = null;
            if (seen == null || seen.map != Find.CurrentMap)
                return sb.Append(";captured=none").ToString();
            var things = new List<(Thing t, Captured.Pictures p, Band.Row r, string kind)>();
            foreach (KeyValuePair<Thing, Captured.Pictures> kv in seen.Together())
                if (kv.Key.Spawned && kv.Key.Map == seen.map && Band.RowOf(kv.Key, seen.map, out Band.Row r))
                    things.Add((kv.Key, kv.Value, r, Kind(kv.Key)));
            things.Sort((a, b) => a.p.z0.CompareTo(b.p.z0));
            sb.Append(";captured=").Append(things.Count).Append(";overPlaces=").Append(OverPlaces.Told(seen.map));
            var count = new SortedDictionary<string, (int right, int wrong)>();
            var left = new SortedDictionary<string, int>();
            var named = new StringBuilder();
            int wrongs = 0;
            for (int i = 0; i < things.Count; i++)
                for (int j = i + 1; j < things.Count && things[j].p.z0 < things[i].p.z1; j++)
                {
                    var (a, b) = (things[i], things[j]);
                    if (a.r.foot > b.r.foot)
                        (a, b) = (b, a);
                    if (b.r.foot - a.r.foot < HalfWay || a.p.x0 >= b.p.x1 - 0.01f || a.p.x1 <= b.p.x0 + 0.01f || a.p.z0 >= b.p.z1 - 0.01f || a.p.z1 <= b.p.z0 + 0.01f)
                        continue;
                    bool right = a.p.lo > b.p.hi || !a.r.over && b.r.over && PawnOf(b.t) is Pawn pawn && SouthernPlantsOverAnimals.CopiedOver(a.t, pawn);
                    if (!right && b.r.over && !SouthernPlantsOverAnimals.Meets(a.t, new SouthernPlantsOverAnimals.Box { x0 = b.p.x0, x1 = b.p.x1, z0 = b.p.z0, z1 = b.p.z1 }))
                        continue;
                    string pair = a.kind + ">" + b.kind;
                    if (!right && b.r.over && !a.r.over && NoCopy(a.t, b.t))
                    {
                        left.TryGetValue(pair, out int l);
                        left[pair] = l + 1;
                        continue;
                    }
                    count.TryGetValue(pair, out (int right, int wrong) n);
                    count[pair] = right ? (n.right + 1, n.wrong) : (n.right, n.wrong + 1);
                    if (right)
                        continue;
                    if (wrongs++ < MostNamed || n.wrong < NamedOfPair)
                        named.Append(";wrong=").Append(a.t.def.defName).Append('|').Append(b.t.def.defName).Append('|').Append(a.r.foot.ToString("F2", inv)).Append('|')
                            .Append(b.r.foot.ToString("F2", inv)).Append('|').Append(a.p.lo.ToString("F5", inv)).Append('|').Append(b.p.hi.ToString("F5", inv)).Append('|')
                            .Append(Box(a.p, inv)).Append('|').Append(Box(b.p, inv))
                            .Append(b.r.over && PawnOf(b.t) is Pawn over ? " " + SouthernPlantsOverAnimals.CopiesTold(over) : b.r.over ? " item over" : "");
                }
            sb.Append(";left=");
            foreach (KeyValuePair<string, int> kv in left)
                sb.Append(sb[sb.Length - 1] == '=' ? "" : ",").Append(kv.Key).Append(':').Append(kv.Value);
            sb.Append(";wrongs=").Append(wrongs).Append(";pairs=");
            bool first = true;
            foreach (var kv in count)
            {
                sb.Append(first ? "" : ",").Append(kv.Key).Append(':').Append(kv.Value.right).Append('/').Append(kv.Value.wrong);
                first = false;
            }
            return sb.Append(named).ToString();
        }

        // README, "What is not in the order", for who lies in the second band: on a root that hides the southern thing, or the southern
        // thing is a plant of small pictures or moves.
        private static bool NoCopy(Thing south, Thing north)
        {
            return !(PawnOf(north) is Pawn pawn) || SouthernPlantsOverAnimals.OnPicture(pawn)
                || (south is Plant ? MatureCells(south.def) <= SouthDrawsFrontKernel.LargeSize : south is Building && south.def.drawerType != DrawerType.MapMeshOnly);
        }

        private static string Box(Captured.Pictures p, CultureInfo inv) =>
            string.Join(" ", p.x0.ToString("F2", inv), p.x1.ToString("F2", inv), p.z0.ToString("F2", inv), p.z1.ToString("F2", inv));

        private static Pawn PawnOf(Thing t) => t as Pawn ?? (t as Corpse)?.InnerPawn;

        private static string Kind(Thing t)
        {
            if (t is Pawn p)
                return (p.RaceProps.Humanlike ? "person" : PawnPictures.Cells(p) > SouthDrawsFrontKernel.LargeSize ? "bigAnimal" : "smallAnimal")
                    + (p.GetPosture() == PawnPosture.Standing ? "" : "Lying");
            if (t is Corpse)
                return "corpse";
            if (t is Plant)
                return MatureCells(t.def) > SouthDrawsFrontKernel.LargeSize ? "bigPlant" : "smallPlant";
            if (t is Building_Door)
                return "door";
            if (t is Building)
                return t.def.drawerType == DrawerType.MapMeshOnly ? "building" : "movingBuilding";
            return t.def.category == ThingCategory.Item ? t.def.thingCategories != null && t.def.thingCategories.Contains(ThingCategoryDefOf.Chunks) ? "chunk" : "item"
                : t is Fire ? "fire" : "other";
        }
    }
}
