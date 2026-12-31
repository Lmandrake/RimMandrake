using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>The ways to count what a place gives.</summary>
    public enum RM_Way
    {
        Goods,      // items on the ground and in crates, by market value
        Things,     // the named things; one that can be hacked counts until it is hacked, a way down until somebody has gone in
        Junk,       // old wrecks and boxes that can be taken apart
        Ore         // ore in the rock; the ore that a deep scanner finds has no end
    }

    // What a marked place gives, counted when its map is made and again when the map goes. Page: design/specs/2026-12-30-marked-places/boundary.md.
    // A map under a hatch of the place is counted too, when it is made, and goes with the map above it.
    public class RM_PlaceStock : MapComponent
    {
        Dictionary<RM_Way, Dictionary<string, int>> first;      // null: this map is not at a marked place, or it was made before this feature
        List<string> saved;                                     // "Goods Silver 200"

        public RM_PlaceStock(Map map) : base(map) { }

        static readonly RM_Way[] Ways = (RM_Way[])Enum.GetValues(typeof(RM_Way));
        static readonly FieldInfo beenEntered = AccessTools.Field(typeof(MapPortal), "beenEntered");

        static Map Above(Map m) => (m.Parent as PocketMapParent)?.sourceMap;

        static RM_KnownPlaces.Place PlaceOf(Map m) => RM_KnownPlaces.Of?.At((Above(m) ?? m).Tile);

        public override void MapGenerated()
        {
            RM_KnownPlaces.Place p = PlaceOf(map);
            if (p != null && p.kinds.Any(k => !k.neverSpent)) first = Ways.ToDictionary(w => w, w => Count(map, w, NamesOf(p)));
        }

        public override void ExposeData()
        {
            if (Scribe.mode == LoadSaveMode.Saving) saved = first == null ? null : first.SelectMany(w => w.Value.Select(kv => w.Key + " " + kv.Key + " " + kv.Value)).ToList();
            bool counted = first != null;
            Scribe_Values.Look(ref counted, "counted");
            Scribe_Collections.Look(ref saved, "first", LookMode.Value);
            if (Scribe.mode != LoadSaveMode.LoadingVars || !counted) return;
            first = Ways.ToDictionary(w => w, w => new Dictionary<string, int>());
            foreach (string row in saved ?? new List<string>())
            {
                string[] c = row.Split(' ');
                if (c.Length == 3 && Enum.TryParse(c[0], out RM_Way w) && int.TryParse(c[2], out int n)) first[w][c[1]] = n;
            }
        }

        static HashSet<string> NamesOf(RM_KnownPlaces.Place p) => new HashSet<string>(p.kinds.SelectMany(k => k.gifts).SelectMany(g => g.things));

        // ---------------------------------------------------------------- counting
        static Dictionary<string, int> Count(Map m, RM_Way way, HashSet<string> names)
        {
            var o = new Dictionary<string, int>();
            void Add(Thing t, int n) { o.TryGetValue(t.def.defName, out int had); o[t.def.defName] = had + n; }
            foreach (Thing t in m.listerThings.AllThings)
            {
                switch (way)
                {
                    case RM_Way.Goods:
                        if (IsGoods(t)) Add(t, t.stackCount);
                        else if (t is Building_Casket box) foreach (Thing inside in box.GetDirectlyHeldThings()) if (IsGoods(inside)) Add(inside, inside.stackCount);
                        break;
                    case RM_Way.Things:
                        if (names.Contains(t.def.defName) && StillGives(t)) Add(t, 1);
                        break;
                    case RM_Way.Junk:
                        if (IsJunk(t)) Add(t, 1);
                        break;
                    case RM_Way.Ore:
                        if (t is Mineable && t.def.building.isResourceRock) Add(t, 1);
                        break;
                }
            }
            return o;
        }

        static bool IsGoods(Thing t) => t.def.category == ThingCategory.Item && !(t is Corpse) && t.def.BaseMarketValue > 0f && !t.def.IsWithinCategory(ThingCategoryDefOf.Chunks);

        static bool StillGives(Thing t)
        {
            CompHackable hack = t.TryGetComp<CompHackable>();
            var portal = t as MapPortal;
            return RM_KnownPlacesKernel.StillGives(portal != null, portal != null && (bool)beenEntered.GetValue(portal), hack != null, hack != null && hack.IsHacked);
        }

        // the wrecks of a dumping ground, ours or the base game's (which our maps no longer show): no door, nothing that links to its neighbours (a wall, a fence, wire), and nothing that somebody owns
        static bool IsJunk(Thing t) => t.def.category == ThingCategory.Building && t.Faction == null && t.def.building != null && t.def.building.IsDeconstructible
                                       && !t.def.building.isNaturalRock && !t.def.IsDoor && !(t.def.graphicData != null && t.def.graphicData.Linked) 
                                       && (t.def.defName.Contains("Wreck") || t.def.defName.StartsWith("Ancient"));

        static double Worth(RM_Way way, string name) => way == RM_Way.Goods ? DefDatabase<ThingDef>.GetNamedSilentFail(name)?.BaseMarketValue ?? 0.0 : 1.0;

        /// <summary>What was there at first and what is left, on this map and on the maps under it.</summary>
        static void Measure(Map top, RM_KnownPlaces.Place p, RM_MarkGift gift, out double atFirst, out double left)
        {
            atFirst = left = 0.0;
            var names = new HashSet<string>(gift.things);
            foreach (Map m in Find.Maps)
            {
                if (m != top && Above(m) != top) continue;
                Dictionary<string, int> was = m.GetComponent<RM_PlaceStock>()?.first?[gift.way];
                if (was == null) continue;
                if (gift.way == RM_Way.Things) was = was.Where(kv => names.Contains(kv.Key)).ToDictionary(kv => kv.Key, kv => kv.Value);
                atFirst += RM_KnownPlacesKernel.Left(was, was, n => Worth(gift.way, n));
                left += RM_KnownPlacesKernel.Left(was, Count(m, gift.way, names), n => Worth(gift.way, n));
            }
        }

        /// <summary>The place that this map has emptied, or null.</summary>
        static RM_KnownPlaces.Place Emptied(Map m, List<string> say)
        {
            RM_KnownPlaces k = RM_KnownPlaces.Of;
            RM_KnownPlaces.Place p = m == null || Above(m) != null ? null : k?.At(m.Tile);
            if (p == null || k.StateOf(p) == RM_PlaceState.Spent || m.GetComponent<RM_PlaceStock>()?.first == null) return null;
            var kinds = new List<bool?>();
            foreach (RM_MarkKindDef kind in p.kinds)
            {
                var gifts = new List<double[]>();
                foreach (RM_MarkGift g in kind.gifts)
                {
                    Measure(m, p, g, out double atFirst, out double left);
                    gifts.Add(new[] { atFirst, left, g.leftAtMost });
                    say?.Add(kind.defName + " " + g.way + " " + left.ToString("0") + " of " + atFirst.ToString("0"));
                }
                kinds.Add(kind.neverSpent ? null : RM_KnownPlacesKernel.Stripped(gifts));
            }
            return RM_KnownPlacesKernel.Spent(kinds) ? p : null;
        }

        // ---------------------------------------------------------------- the map goes: count while it is whole, write when it is gone
        public static void Patch(Harmony h) => h.Patch(AccessTools.Method(typeof(Game), nameof(Game.DeinitAndRemoveMap)),
            prefix: new HarmonyMethod(typeof(RM_PlaceStock), nameof(Going)), postfix: new HarmonyMethod(typeof(RM_PlaceStock), nameof(Gone)));

        static void Going(Map map, out RM_KnownPlaces.Place __state)
        {
            __state = null;
            try { __state = Emptied(map, null); }
            catch (Exception e) { Log.ErrorOnce(RM_BiomesMod.LogPrefix + "what is left of a marked place cannot be counted, its sign stays as it is: " + e, 0x524d5053); }
        }

        static void Gone(RM_KnownPlaces.Place __state)
        {
            if (__state != null) RM_KnownPlaces.Of.Strip(__state);
        }

        // ---------------------------------------------------------------- the bridge
        /// <summary>The count of the current map, and whether the clan would leave it stripped.</summary>
        public static string Stock()
        {
            Map m = Find.CurrentMap;
            var say = new List<string>();
            RM_KnownPlaces.Place p = Emptied(m, say);
            Dictionary<RM_Way, Dictionary<string, int>> first = m?.GetComponent<RM_PlaceStock>()?.first;
            return "spent=" + (p != null) + " | " + string.Join("; ", say) + " | " + (first == null ? "not counted" : string.Join("\n", first.Select(w => w.Key + ": "
                + string.Join(", ", w.Value.OrderByDescending(kv => kv.Value * Worth(w.Key, kv.Key)).Take(40).Select(kv => kv.Key + " " + kv.Value)))));
        }
    }
}
