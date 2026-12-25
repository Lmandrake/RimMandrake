using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.HugeThings
{
    /// <summary>
    /// Owner, 2026-12-25: "Virtually all of these plants need Huge Things to click on properly. And their central click box is
    /// misaligned." and "every biome tester map should just have Huge Things from now on". So every plant drawn larger than one
    /// cell is clicked on its picture and gets a selection box around its picture, with no word from its own mod. For the click
    /// only: nothing is blocked, no comp is added and nothing is saved. A plant with RM_HugePlantExtension keeps its own way.
    ///
    /// Cost. Vanilla walks EVERY thing of the group WithCustomRectForSelector at every click, so these plants never join that
    /// group. One click looks at the cells whose plants can reach the pointer (RM_LargePlantClickKernel.SearchBox): the work
    /// grows with the largest plant def, never with the number of plants. Nothing runs between clicks. A picture is read once,
    /// at the first click near it.
    /// </summary>
    public static class LargePlantClicks
    {
        private const int MaskTexels = 64;      // a 20-cell giant: a third of a cell for each texel

        private static readonly HashSet<ThingDef> defs = new HashSet<ThingDef>();
        private static readonly Dictionary<Texture, PictureMask> masks = new Dictionary<Texture, PictureMask>();
        private static float maxSide, maxVisual;

        public static int Count => defs.Count;

        public static bool Active => RM_HugeThingsSettings.PlantSelectionActive && defs.Count > 0;

        /// <summary>The largest side the plant is drawn at, in cells.</summary>
        public static float MatureSide(ThingDef def) => (def.graphicData?.drawSize.x ?? 1f) * def.plant.visualSizeRange.max;

        /// <summary>Why a plant def is not clicked by its picture; null when it is.</summary>
        public static string WhyNot(ThingDef def)
        {
            if (def?.plant == null) return "no plant";
            if (def.GetModExtension<RM_HugePlantExtension>() != null) return "opted in by its own mod";
            if (def.thingClass == null || !typeof(Plant).IsAssignableFrom(def.thingClass)) return "thingClass is not a Plant";
            if (!def.selectable) return "not selectable";
            if (MatureSide(def) <= RM_LargePlantClickKernel.Large) return "drawn in one cell";
            return null;
        }

        public static void OptOut(ThingDef def)
        {
            if (def != null) defs.Remove(def);
        }

        public static void Init()
        {
            defs.Clear();
            maxSide = maxVisual = 0f;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.plant == null || WhyNot(d) != null) continue;
                defs.Add(d);
                maxSide = Mathf.Max(maxSide, MatureSide(d));
                maxVisual = Mathf.Max(maxVisual, d.plant.visualSizeRange.max);
            }
        }

        private struct Picture
        {
            public HugeQuad Quad;
            public PictureMask Mask;
            public bool Flip;
        }

        private static readonly List<Picture> drawn = new List<Picture>();

        /// <summary>The squares, pictures and mirroring that Plant.Print draws for this plant now, its Rand draws replayed in its order
        /// (1.6 and 1.7: for each mesh the jitter, the mirroring, the picture of a Graphic_Random). A plant of maxMeshCount 1
        /// stands on its cell's south edge; one of 4, 9, 16 or 25 puts that many pictures into its cell as it grows.</summary>
        private static List<Picture> Drawn(Plant p)
        {
            drawn.Clear();
            Graphic g = p.Graphic;
            if (g == null) return drawn;
            float visual = p.def.plant.visualSizeRange.LerpThroughRange(p.Growth), side = p.def.graphicData.drawSize.x * visual;
            int most = p.def.plant.maxMeshCount, count = Mathf.Max(1, Mathf.CeilToInt(p.Growth * most)), across = Mathf.RoundToInt(Mathf.Sqrt(most));
            Rand.PushState();
            try
            {
                Rand.Seed = p.Position.GetHashCode();
                foreach (int at in PlantPosIndices.GetPositionIndices(p))
                {
                    Vector3 jitter = Gen.RandomHorizontalVector(most == 1 ? 0.05f : 0.3f / across);
                    var pic = new Picture { Flip = Rand.Bool };
                    if (most == 1)
                    {
                        pic.Quad = RM_HugeFootprintKernel.Quad(p.Position.x, p.Position.z, p.def.graphicData.drawSize.x, visual, jitter.x, jitter.z);
                    }
                    else
                    {
                        pic.Quad.MinX = p.Position.x + (at / across + 0.5f) / across + jitter.x - side / 2f;
                        pic.Quad.MinZ = p.Position.z + (at % across + 0.5f) / across + jitter.z - side / 2f;
                        pic.Quad.Size = side;
                    }
                    Graphic one = g is Graphic_Random many && many.SubGraphicsCount > 0 ? many.SubGraphicAtIndex(Rand.Range(0, many.SubGraphicsCount)) : g;
                    Texture t = one.MatSingle?.mainTexture;
                    if (t != null)
                    {
                        pic.Mask = MaskOf(t);
                        drawn.Add(pic);
                    }
                    if (--count <= 0) break;
                }
            }
            finally
            {
                Rand.PopState();
            }
            return drawn;
        }

        private static PictureMask MaskOf(Texture t)
        {
            if (masks.TryGetValue(t, out PictureMask m)) return m;
            m = Read(t) ?? PictureMask.Whole();
            masks[t] = m;
            return m;
        }

        /// <summary>The game keeps no readable copy of a picture, so it is drawn small and read back. Null: this game cannot draw
        /// (a headless one).</summary>
        private static PictureMask Read(Texture t)
        {
            if (SystemInfo.graphicsDeviceType == UnityEngine.Rendering.GraphicsDeviceType.Null) return null;
            RenderTexture rt = RenderTexture.GetTemporary(MaskTexels, MaskTexels, 0, RenderTextureFormat.ARGB32), was = RenderTexture.active;
            Texture2D copy = null;
            try
            {
                Graphics.Blit(t, rt);
                RenderTexture.active = rt;
                copy = new Texture2D(MaskTexels, MaskTexels, TextureFormat.RGBA32, false);
                copy.ReadPixels(new Rect(0f, 0f, MaskTexels, MaskTexels), 0, 0, false);
                Color32[] px = copy.GetPixels32();
                var alpha = new byte[px.Length];
                for (int i = 0; i < px.Length; i++) alpha[i] = px[i].a;
                return PictureMask.FromAlpha(alpha, MaskTexels, MaskTexels);
            }
            finally
            {
                RenderTexture.active = was;
                RenderTexture.ReleaseTemporary(rt);
                if (copy != null) Object.Destroy(copy);
            }
        }

        /// <summary>Is the point on the plant's picture (slack: or this near to it, in cells)?</summary>
        public static bool Hit(Plant p, Vector3 at, float slack)
        {
            foreach (Picture pic in Drawn(p))
                if (RM_LargePlantClickKernel.Hit(pic.Quad, pic.Mask, pic.Flip, at.x, at.z, slack)) return true;
            return false;
        }

        /// <summary>The box that the selection draws around the plant's picture; null when the plant is not one of these.</summary>
        public static CellRect? SelectRect(Plant p)
        {
            if (!Active || !p.Spawned || !defs.Contains(p.def)) return null;
            CellBox b = new CellBox(p.Position.x, p.Position.z, p.Position.x, p.Position.z);
            foreach (Picture pic in Drawn(p))
                b = RM_HugeFootprintKernel.Union(b, RM_LargePlantClickKernel.SelectBox(p.Position.x, p.Position.z, pic.Quad, pic.Mask, pic.Flip));
            return CellRect.FromLimits(b.MinX, b.MinZ, b.MaxX, b.MaxZ);
        }

        /// <summary>Put the large plants at the point into what the game found there.</summary>
        public static void AddTo(List<Thing> found, Vector3 at, TargetingParameters clickParams, ITargetingSource source)
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            IntVec3 clicked = at.ToIntVec3();
            if (clicked.InBounds(map) && clicked.Fogged(map)) return;
            CellBox b = RM_LargePlantClickKernel.SearchBox(at.x, at.z, maxSide, maxVisual);
            CellRect cells = CellRect.FromLimits(b.MinX, b.MinZ, b.MaxX, b.MaxZ).ClipInsideMap(map);
            List<Thing> hits = null;
            foreach (IntVec3 c in cells)
            {
                if (c.Fogged(map)) continue;
                List<Thing> here = map.thingGrid.ThingsListAtFast(c);
                for (int i = 0; i < here.Count; i++)
                {
                    if (here[i] is Plant p && defs.Contains(p.def) && Hit(p, at, RM_LargePlantClickKernel.Slack) && clickParams.CanTarget(p, source))
                        (hits ?? (hits = new List<Thing>())).Add(p);
                }
            }
            if (hits == null) return;
            var things = new Dictionary<int, Thing>();
            var listed = new List<ClickThing>(found.Count);
            var byThing = new Dictionary<Thing, ClickThing>();
            foreach (Thing t in found)
            {
                if (byThing.ContainsKey(t)) continue;
                listed.Add(byThing[t] = AsClick(t, things));
            }
            var plants = new List<ClickThing>(hits.Count);
            foreach (Thing t in hits)
            {
                if (!byThing.TryGetValue(t, out ClickThing k)) k = AsClick(t, things);
                k.OnPicture = Hit((Plant)t, at, 0f);
                plants.Add(k);
            }
            found.Clear();
            foreach (int id in RM_LargePlantClickKernel.Order(listed, plants)) found.Add(things[id]);
        }

        private static ClickThing AsClick(Thing t, Dictionary<int, Thing> things)
        {
            Thing at = t.SpawnedParentOrMe ?? t;
            int id = things.Count;
            things[id] = t;
            return new ClickThing { Id = id, Pawn = at is Pawn, Altitude = at.def.Altitude, RootZ = at.Position.z };
        }
    }

    /// <summary>A click of the player's Selector, and only that: in 1.6 and 1.7 no other caller asks for mustBeSelectable, so a right
    /// click, an order's target and an ability's target stay the game's own. First of the postfixes, so the one that drops
    /// repeats sees the whole list.</summary>
    [HarmonyPatch(typeof(GenUI), nameof(GenUI.ThingsUnderMouse))]
    public static class Patch_GenUI_ThingsUnderMouse_LargePlants
    {
        [HarmonyPriority(Priority.First)]
        public static void Postfix(List<Thing> __result, Vector3 clickPos, TargetingParameters clickParams, ITargetingSource source)
        {
            if (__result == null || clickParams == null || !clickParams.mustBeSelectable || !LargePlantClicks.Active) return;
            LargePlantClicks.AddTo(__result, clickPos, clickParams, source);
        }
    }

    /// <summary>
    /// Read-only bridge probe of the promise, through the game's own click call:
    ///   jawa/static_call RimMandrake.HugeThings.LargePlantClickProbe Click current|x,z     the click list at 9 points of that plant
    ///   jawa/static_call RimMandrake.HugeThings.LargePlantClickProbe Map current           every large plant of the map: clicked at
    ///                                                                                    visible texels of its picture
    ///   jawa/static_call RimMandrake.HugeThings.LargePlantClickProbe Defs                each plant def larger than a cell
    /// </summary>
    public static class LargePlantClickProbe
    {
        private static readonly TargetingParameters Player = new TargetingParameters
        {
            mustBeSelectable = true, canTargetPawns = true, canTargetBuildings = true, canTargetItems = true,
            mapObjectTargetsMustBeAutoAttackable = false
        };

        public static string Defs()
        {
            var sb = new System.Text.StringBuilder();
            int large = 0;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.plant == null || LargePlantClicks.MatureSide(d) <= RM_LargePlantClickKernel.Large) continue;
                large++;
                string why = LargePlantClicks.WhyNot(d);
                if (why != null) sb.Append("; ").Append(d.defName).Append(": ").Append(why);
            }
            return "large=" + large + " byPicture=" + LargePlantClicks.Count + " others" + (sb.Length == 0 ? "=none" : sb.ToString());
        }

        public static string Click(Map map, IntVec3 root)
        {
            Plant p = null;
            foreach (Thing t in root.GetThingList(map)) if (t is Plant q) p = q;
            if (p == null) return "FAIL no plant at " + root;
            var sb = new System.Text.StringBuilder(p.def.defName + " side " + (p.def.graphicData.drawSize.x * p.def.plant.visualSizeRange.LerpThroughRange(p.Growth)).ToString("0.##")
                + " box " + (p.CustomRectForSelector?.ToString() ?? "null"));
            float side = Mathf.Max(1f, LargePlantClicks.MatureSide(p.def));
            for (int i = 0; i < 9; i++)
            {
                Vector3 at = new Vector3(root.x + 0.5f + (i % 3 - 1) * side * 0.3f, 0f, root.z + (i / 3 + 0.5f) * side / 3f);
                List<Thing> under = GenUI.ThingsUnderMouse(at, 1f, Player);
                sb.Append(" | ").Append(at.x.ToString("0.0")).Append(',').Append(at.z.ToString("0.0")).Append(LargePlantClicks.Hit(p, at, 0f) ? " on" : " off").Append(" at ")
                  .Append(under.IndexOf(p)).Append(" of ").Append(under.Count).Append(" first ").Append(under.Count > 0 ? under[0].def.defName : "none");
            }
            return sb.ToString();
        }

        public static string Map(Map map)
        {
            if (map != Find.CurrentMap) return "FAIL map is not the current map (a click reads Find.CurrentMap)";
            var all = new List<Plant>();
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
                if (t is Plant p && LargePlantClicks.WhyNot(p.def) == null && !p.Position.Fogged(map)) all.Add(p);
            int step = Mathf.Max(1, all.Count / 400), asked = 0, found = 0, first = 0, covered = 0, clear = 0, clearHit = 0;
            string miss = null;
            var worst = 0.0;
            var watch = new System.Diagnostics.Stopwatch();
            var total = new System.Diagnostics.Stopwatch();
            for (int k = 0; k < all.Count; k += step)
            {
                Plant p = all[k];
                float side = p.def.graphicData.drawSize.x * p.def.plant.visualSizeRange.LerpThroughRange(p.Growth);
                for (int i = 0; i < 16; i++)
                {
                    Vector3 at = new Vector3(p.Position.x + 0.5f + ((i % 4 + 0.5f) / 4f - 0.5f) * side, 0f, p.Position.z + (i / 4 + 0.5f) / 4f * side);
                    if (!at.ToIntVec3().InBounds(map) || at.ToIntVec3().Fogged(map)) continue;
                    bool on = LargePlantClicks.Hit(p, at, 0f);
                    watch.Restart();
                    total.Start();
                    List<Thing> under = GenUI.ThingsUnderMouse(at, 1f, Player);
                    total.Stop();
                    worst = System.Math.Max(worst, watch.Elapsed.TotalMilliseconds);
                    asked++;
                    int n = under.IndexOf(p);
                    if (!on)
                    {
                        clear++;
                        if (n == 0 && at.ToIntVec3() != p.Position && !LargePlantClicks.Hit(p, at, RM_LargePlantClickKernel.Slack)) clearHit++;
                        continue;
                    }
                    if (n < 0) { if (miss == null) miss = p.def.defName + " at " + p.Position + " clicked at " + at; continue; }
                    found++;
                    if (n == 0) first++;
                    else if (under[0] is Plant q && q.Position.z <= p.Position.z || under[0].def.Altitude > p.def.Altitude || under[0] is Pawn) covered++;
                }
            }
            return "plants=" + map.listerThings.ThingsInGroup(ThingRequestGroup.Plant).Count + " large=" + all.Count + " clicks=" + asked + " onPicture=" + (asked - clear)
                + " found=" + found + " first=" + first + " behindAnother=" + covered + " missed=" + (miss ?? "none") + " clearClicks=" + clear + " clearSelected=" + clearHit
                + " msPerClick=" + (asked == 0 ? 0 : total.Elapsed.TotalMilliseconds / asked).ToString("0.000") + " worstMs=" + worst.ToString("0.0");
        }
    }
}
