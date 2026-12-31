using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>What one kind of place gives: when at most this share of it is left, the place is stripped of it.</summary>
    public class RM_MarkGift
    {
        public RM_Way way;
        public List<string> things = new List<string>();     // for the way Things
        public float leftAtMost;
    }

    /// <summary>One of the kinds of place that a player would move the ship for.</summary>
    public class RM_MarkKindDef : Def
    {
        public static readonly string[] Signs = { "OldWorks", "Oasis", "Land", "Maw", "Vent" };

        public string sign;                                  // the family: from afar one sign stands for its neighbours of the same family
        public string picture;                               // the painted sign of this kind; a kind that can be stripped has <picture>_Spent beside it
        public float ofItsLand;                              // 0 to 1: how much of its colour it has from the land under it (a ruin that the land fills)
        public int order;                                    // of two kinds on one tile the lower one gives the sign
        public bool famous;                                  // known on day one
        public bool saysWhich;                               // the text names the mutator too ("ancient heat vent")
        public bool neverSpent;
        public List<RM_MarkGift> gifts = new List<RM_MarkGift>();
        public List<string> mutators = new List<string>();   // names of the game and of its mods; a name that is not loaded is skipped
        public List<string> landmarks = new List<string>();

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (!Signs.Contains(sign)) yield return "no family of the name " + sign;
            if (picture.NullOrEmpty()) yield return "no picture for its sign";
            if (neverSpent == gifts.Count > 0) yield return "says neither or both of neverSpent and gifts";
        }
    }

    /// <summary>On a landmark or a tile mutator of another mod: it is a place of this kind.</summary>
    public class RM_MarkedAs : DefModExtension
    {
        public RM_MarkKindDef kind;
    }

    // THE MARKED PLACES (the user by card, 2026-12-30: "Famous ones shown, the rest found by flying over them or landing near them both. You should be able
    // to look out the windows."). Page: design/specs/2026-12-30-marked-places/boundary.md. This class alone says which place the clan knows.
    public class RM_KnownPlaces : WorldComponent
    {
        public const int FlightTicks = 15, StandTicks = 250;

        public sealed class Place
        {
            public PlanetTile tile;
            public RM_MarkKindDef kind;                      // its own kind, which gives the sign
            public List<RM_MarkKindDef> kinds;               // all kinds on the tile, its own first
            public double[] at;
            public bool famous, byRoad, onDaySide;           // what the rules say of it
            public bool stripped;                            // the saved spent entry holds for what the tile holds now
            public string Name => Find.World.landmarks?[tile]?.name ?? kind.label;
        }

        // ---------------------------------------------------------------- what the save keeps: tile -> kind
        Dictionary<int, string> found = new Dictionary<int, string>(), spent = new Dictionary<int, string>();
        List<int> fromWindows = new List<int>(), fromGround = new List<int>();      // found and not yet told

        // ---------------------------------------------------------------- the places of this world, made again when the planet changes
        Dictionary<int, Place> places;
        double[][] flying;                                   // start, now, end of the ship that was seen last
        static int changes;                                  // counts up with each change of a landmark, a mutator, a find or a switch
        int madeAt = -1;

        public RM_KnownPlaces(World world) : base(world) { }

        public static RM_KnownPlaces Of => Find.World?.GetComponent<RM_KnownPlaces>();

        public override void ExposeData()
        {
            Scribe_Collections.Look(ref found, "found", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref spent, "spent", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref fromWindows, "fromWindows", LookMode.Value);
            Scribe_Collections.Look(ref fromGround, "fromGround", LookMode.Value);
            found = found ?? new Dictionary<int, string>(); spent = spent ?? new Dictionary<int, string>();
            fromWindows = fromWindows ?? new List<int>(); fromGround = fromGround ?? new List<int>();
        }

        public override void FinalizeInit(bool fromLoad) => PlanetChanged();

        public static void PlanetChanged() => changes++;
        public static int Version => changes;

        static PlanetLayer Ground => Find.WorldGrid?.Surface;

        public static double[] Direction(Vector3 v)
        {
            double l = Math.Sqrt((double)v.x * v.x + (double)v.y * v.y + (double)v.z * v.z);
            return new[] { v.x / l, v.y / l, v.z / l };
        }

        // ---------------------------------------------------------------- the kinds
        static Dictionary<Def, RM_MarkKindDef> kindOf;

        static Dictionary<Def, RM_MarkKindDef> KindOf
        {
            get
            {
                if (kindOf != null) return kindOf;
                kindOf = new Dictionary<Def, RM_MarkKindDef>();
                foreach (RM_MarkKindDef k in DefDatabase<RM_MarkKindDef>.AllDefsListForReading)
                {
                    foreach (string n in k.landmarks) Put(DefDatabase<LandmarkDef>.GetNamedSilentFail(n), k);
                    foreach (string n in k.mutators) Put(DefDatabase<TileMutatorDef>.GetNamedSilentFail(n), k);
                }
                foreach (LandmarkDef d in DefDatabase<LandmarkDef>.AllDefsListForReading) Put(d, d.GetModExtension<RM_MarkedAs>()?.kind);
                foreach (TileMutatorDef d in DefDatabase<TileMutatorDef>.AllDefsListForReading) Put(d, d.GetModExtension<RM_MarkedAs>()?.kind);
                return kindOf;
            }
        }

        static void Put(Def d, RM_MarkKindDef k) { if (d != null && k != null) kindOf[d] = k; }

        public static bool Marks(Def d) => d != null && KindOf.ContainsKey(d);

        /// <summary>The kinds on a tile: that of its landmark first, then those of its mutators by their order.</summary>
        static List<RM_MarkKindDef> KindsOn(Tile t, LandmarkDef landmark)
        {
            List<RM_MarkKindDef> o = null;
            if (t.mutatorsNullable != null)
                foreach (TileMutatorDef m in t.mutatorsNullable)
                    if (KindOf.TryGetValue(m, out RM_MarkKindDef k)) { o = o ?? new List<RM_MarkKindDef>(); if (!o.Contains(k)) o.Add(k); }
            o?.SortBy(k => k.order);
            if (landmark != null && KindOf.TryGetValue(landmark, out RM_MarkKindDef own))
            {
                o = o ?? new List<RM_MarkKindDef>();
                o.Remove(own); o.Insert(0, own);
            }
            return o;
        }

        // ---------------------------------------------------------------- the list
        public IReadOnlyCollection<Place> Places => (IReadOnlyCollection<Place>)Map().Values;

        Dictionary<int, Place> Map()
        {
            if (places != null && madeAt == changes) return places;
            madeAt = changes;
            places = new Dictionary<int, Place>();
            PlanetLayer pl = Ground;
            if (pl == null || world.landmarks == null) return places;
            double[] sun = Sun();
            var near = new List<PlanetTile>();
            for (int i = 0; i < pl.TilesCount; i++)
            {
                Tile t = pl[i];
                PlanetTile tile = pl.PlanetTileForID(i);
                LandmarkDef landmark = world.landmarks[tile]?.def;
                List<RM_MarkKindDef> kinds = KindsOn(t, landmark);
                bool stripped = false;
                if (spent.TryGetValue(i, out string was))
                {
                    RM_MarkKindDef k = DefDatabase<RM_MarkKindDef>.GetNamedSilentFail(was), landmarkKind = null;
                    if (landmark != null) KindOf.TryGetValue(landmark, out landmarkKind);
                    stripped = k != null && RM_KnownPlacesKernel.SpentStays(k, landmarkKind, kinds, x => x.neverSpent);
                    if (stripped) { kinds = kinds ?? new List<RM_MarkKindDef>(); kinds.Remove(k); kinds.Insert(0, k); }
                }
                if (kinds == null) continue;
                bool road = HasRoad(t);
                if (!road)
                {
                    pl.GetTileNeighbors(i, near);
                    foreach (PlanetTile n in near) if (HasRoad(pl[n.tileId])) { road = true; break; }
                }
                double[] at = Direction(pl.GetTileCenter(i));
                places[i] = new Place
                {
                    tile = tile, kinds = kinds, kind = kinds[0], at = at, famous = kinds.Any(k => k.famous), byRoad = road, stripped = stripped,
                    onDaySide = RM_KnownPlacesKernel.RoadTells(true, at, sun)
                };
            }
            return places;
        }

        static bool HasRoad(Tile t) => t is SurfaceTile s && s.Roads != null && s.Roads.Count > 0;

        /// <summary>The direction of the sun, or null when it moves.</summary>
        static double[] Sun()
        {
            if (!RM_AsteroidLine.SunStandsStill) return null;
            RM_AsteroidLine.SunPoint(out float la, out float lo);
            return RM_AsteroidLineKernel.Direction(la, lo);
        }

        // ---------------------------------------------------------------- THE ONE READER
        public RM_PlaceState StateOf(Place p) => StateOf(p, RM_BiomesSettings.placesShowAll);

        RM_PlaceState StateOf(Place p, bool showAll)
        {
            int i = p.tile.tileId;
            return RM_KnownPlacesKernel.State(showAll, p.famous, p.byRoad && p.onDaySide,
                found.TryGetValue(i, out string f) && f == p.kind.defName, p.stripped);
        }

        /// <summary>The marked place on a tile, or null.</summary>
        public Place At(PlanetTile tile) => tile.Valid && tile.Layer == Ground && Map().TryGetValue(tile.tileId, out Place p) ? p : null;

        /// <summary>True when a marked place lies there and the clan does not know it.</summary>
        public static bool Hides(PlanetTile tile)
        {
            RM_KnownPlaces k = Of;
            Place p = k?.At(tile);
            return p != null && k.StateOf(p) == RM_PlaceState.Unknown;
        }

        // ---------------------------------------------------------------- finding
        static double TileWidth(PlanetLayer pl) => pl.AverageTileSize / pl.Radius * Mathf.Rad2Deg;

        public override void WorldComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (now % FlightTicks == 0) LookFromTheShip();
            if (now % StandTicks == 0) LookFromTheGround();
            if (now % FlightTicks == 0 && fromWindows.Count + fromGround.Count > 0 && !Aloft()) Tell();
        }

        static Gravship Ship()
        {
            List<WorldObject> all = Find.WorldObjects.AllWorldObjects;
            for (int i = 0; i < all.Count; i++) if (all[i] is Gravship s && s.Faction == Faction.OfPlayer) return s;
            return null;
        }

        static bool Aloft()
        {
            var c = Find.World.GetComponent<WorldComponent_GravshipController>();
            return Ship() != null || WorldComponent_GravshipController.CutsceneInProgress || c != null && (c.IsGravshipTravelling || c.LandingAreaConfirmationInProgress);
        }

        static readonly FieldInfo startOf = AccessTools.Field(typeof(Gravship), "initialTile");

        void LookFromTheShip()
        {
            Gravship ship = Ship();
            if (ship == null)
            {
                if (flying != null) Discover(flying[0], flying[2], RM_BiomesSettings.placesFlightReach, fromWindows);      // the last ticks before it landed
                flying = null;
                return;
            }
            var start = (PlanetTile)startOf.GetValue(ship);
            PlanetLayer pl = Ground;
            if (!start.Valid || !ship.destinationTile.Valid || start.Layer != pl || ship.destinationTile.Layer != pl) { flying = null; return; }
            flying = new[] { Direction(pl.GetTileCenter(start)), Direction(ship.DrawPos), Direction(pl.GetTileCenter(ship.destinationTile)) };
            Discover(flying[0], flying[1], RM_BiomesSettings.placesFlightReach, fromWindows);
        }

        void LookFromTheGround()
        {
            foreach (Map m in Find.Maps)
                if (!m.IsPocketMap && (m.IsPlayerHome || m.mapPawns.AnyColonistSpawned)) LookFrom(m.Tile);
            foreach (Caravan c in Find.WorldObjects.Caravans)
                if (c.IsPlayerControlled) LookFrom(c.Tile);
        }

        void LookFrom(PlanetTile tile)
        {
            if (!tile.Valid || tile.Layer != Ground) return;
            double[] here = Direction(tile.Layer.GetTileCenter(tile));
            Discover(here, here, RM_BiomesSettings.placesStandReach, fromGround);
        }

        void Discover(double[] from, double[] to, float tiles, List<int> news)
        {
            double reach = tiles * TileWidth(Ground) + 1e-4;
            foreach (Place p in Map().Values)
            {
                if (StateOf(p, false) != RM_PlaceState.Unknown || RM_KnownPlacesKernel.FromPath(p.at, from, to) > reach) continue;
                found[p.tile.tileId] = p.kind.defName;
                if (!RM_BiomesSettings.placesShowAll) news.Add(p.tile.tileId);      // with every place shown it is no news, and it stays found
            }
        }

        // One quiet letter for all that was found, with a jump to each place, and one redraw of the planet.
        void Tell()
        {
            List<Place> a = fromWindows.Select(i => At(Ground.PlanetTileForID(i))).Where(p => p != null).ToList();
            List<Place> b = fromGround.Except(fromWindows).Select(i => At(Ground.PlanetTileForID(i))).Where(p => p != null).ToList();
            fromWindows.Clear(); fromGround.Clear();
            Redraw();
            if (a.Count + b.Count == 0) return;
            RM_FoundPlacesDef text = DefDatabase<RM_FoundPlacesDef>.AllDefsListForReading[0];
            var sb = new StringBuilder();
            if (a.Count > 0) sb.Append(text.fromWindows).Append('\n').Append(Lines(a));
            if (b.Count > 0) sb.Append(sb.Length > 0 ? "\n\n" : "").Append(text.fromGround).Append('\n').Append(Lines(b));
            List<PlanetTile> tiles = a.Concat(b).Select(p => p.tile).ToList();
            var letter = (RM_FoundPlacesLetter)LetterMaker.MakeLetter((a.Count + b.Count == 1 ? text.one : text.many).Formatted(a.Count + b.Count), sb.ToString(), text.letter, new LookTargets(tiles[0]));
            letter.tiles = tiles;
            Find.LetterStack.ReceiveLetter(letter);
        }

        static string Lines(List<Place> list) => string.Join("\n", list.Select(p => "  - " + Title(p) + ". " + p.kind.description));

        /// <summary>"Kossik's Store (old vault)"; the kind alone when the place has no name of its own.</summary>
        public static string Title(Place p)
        {
            string kind = KindText(p), name = p.Name;
            return (name == p.kind.label ? kind : name + " (" + kind + ")").CapitalizeFirst();
        }

        public static string KindText(Place p)
        {
            if (!p.kind.saysWhich) return p.kind.label;
            string which = p.tile.Tile.Mutators.Where(m => KindOf.TryGetValue(m, out RM_MarkKindDef k) && k == p.kind).Select(m => m.Label(p.tile)).FirstOrDefault();
            return which.NullOrEmpty() ? p.kind.label : p.kind.label + ", " + which;
        }

        /// <summary>The painted pieces follow what is known: one redraw of three layers of the surface.</summary>
        public static void Redraw()
        {
            changes++;
            ExpandableLandmarksUtility.Notify_WorldObjectsChanged();
            WorldRenderer r = Find.World?.renderer;
            if (r == null || Ground == null || Current.ProgramState != ProgramState.Playing) return;
            r.SetDirty<WorldDrawLayer_Terrain>(Ground);
            r.SetDirty<WorldDrawLayer_Hills>(Ground);
            r.SetDirty<WorldDrawLayer_Landmarks>(Ground);
        }

        // ---------------------------------------------------------------- spent
        /// <summary>The clan has left a place with nothing more to take. Its giving mutators go, so that a second map there is not a full store again.</summary>
        public void Strip(Place p)
        {
            Tile t = p.tile.Tile;
            string title = Title(p);
            foreach (TileMutatorDef m in t.Mutators.ToList())
                if (KindOf.TryGetValue(m, out RM_MarkKindDef k) && !k.neverSpent) t.RemoveMutator(m);
            spent[p.tile.tileId] = p.kind.defName;
            found.Remove(p.tile.tileId);
            Redraw();
            Messages.Message(DefDatabase<RM_FoundPlacesDef>.AllDefsListForReading[0].stripped.Formatted(title), new GlobalTargetInfo(p.tile), MessageTypeDefOf.NeutralEvent, false);
        }

        // ---------------------------------------------------------------- what the game's own map may show
        static Dictionary<PlanetTile, Landmark> shown;
        static int shownAt = -1;
        static bool shownAll;
        static WorldLandmarks shownOf;

        public static Landmark ShownLandmark(Tile t) => ShownAt(Find.World.landmarks, t.tile);

        public static Landmark ShownAt(WorldLandmarks all, PlanetTile tile)
        {
            Landmark l = all?[tile];
            return l != null && Marks(l.def) && Hides(tile) ? null : l;
        }

        public static List<TileMutatorDef> ShownMutatorsNullable(Tile t)
        {
            List<TileMutatorDef> all = t.mutatorsNullable;
            if (all == null || all.Count == 0 || !Hides(t.tile)) return all;
            return all.Where(m => !Marks(m)).ToList();
        }

        public static IList<TileMutatorDef> ShownMutators(Tile t) => (IList<TileMutatorDef>)ShownMutatorsNullable(t) ?? Array.Empty<TileMutatorDef>();

        public static Dictionary<PlanetTile, Landmark> ShownAll(WorldLandmarks all)
        {
            if (all == null) return null;
            if (shown == null || shownOf != all || shownAt != changes || shownAll != RM_BiomesSettings.placesShowAll || shown.Count > all.landmarks.Count)
            {
                shown = all.landmarks.Where(kv => kv.Value?.def == null || !Marks(kv.Value.def) || !Hides(kv.Key)).ToDictionary(kv => kv.Key, kv => kv.Value);
                shownAt = changes; shownOf = all; shownAll = RM_BiomesSettings.placesShowAll;
            }
            return shown;
        }

        /// <summary>The methods of the game that show a landmark or a mutator to the player.</summary>
        public static readonly string[] Readers =
        {
            "RimWorld.Planet.WorldInspectPane:GetLabel", "RimWorld.Planet.WorldInspectPane:get_TileInspectString", "RimWorld.Planet.WITab_Terrain:ListGeometricDetails",
            "Verse.CellInspectorDrawer:DrawWorldInspector", "RimWorld.Dialog_WorldSearch:InitializeSearchSet", "RimWorld.Planet.ExpandableLandmarksUtility:get_LandmarksToShow",
            "RimWorld.Planet.WorldDrawLayer_Landmarks:Regenerate", "RimWorld.Planet.WorldDrawLayer_Terrain:Regenerate", "RimWorld.Planet.WorldDrawLayer_Hills:Regenerate"
        };
        static int swapped;
        public static string patched = "";

        public static void Patch(Harmony h)
        {
            foreach (string name in Readers)
            {
                MethodInfo m = AccessTools.Method(name);
                if (m != null && typeof(System.Collections.IEnumerable).IsAssignableFrom(m.ReturnType) && name.EndsWith("Regenerate")) m = AccessTools.EnumeratorMoveNext(m);
                swapped = 0;
                try { if (m != null) h.Patch(m, transpiler: new HarmonyMethod(typeof(RM_KnownPlaces), nameof(Swap))); }
                catch (Exception e) { Log.Error(RM_BiomesMod.LogPrefix + "an unknown place can show in " + name + ": " + e); continue; }
                if (swapped == 0) Log.Error(RM_BiomesMod.LogPrefix + "an unknown place can show in " + name + ": this version of the game reads the planet in another way there");
                patched += name.Split(':')[0].Split('.').Last() + "=" + swapped + " ";
            }
            var stale = new HarmonyMethod(typeof(RM_KnownPlaces), nameof(PlanetChanged));
            h.Patch(AccessTools.Method(typeof(Tile), "AddMutator"), postfix: stale);
            h.Patch(AccessTools.Method(typeof(Tile), "RemoveMutator"), postfix: stale);
            h.Patch(AccessTools.Method(typeof(WorldLandmarks), "RemoveLandmark"), postfix: stale);
            h.Patch(AccessTools.PropertySetter(typeof(WorldLandmarks), "Item"), postfix: stale);
        }

        static IEnumerable<CodeInstruction> Swap(IEnumerable<CodeInstruction> code)
        {
            MethodInfo landmark = AccessTools.PropertyGetter(typeof(Tile), "Landmark"), mutators = AccessTools.PropertyGetter(typeof(Tile), "Mutators"), item = AccessTools.PropertyGetter(typeof(WorldLandmarks), "Item");
            FieldInfo list = AccessTools.Field(typeof(Tile), "mutatorsNullable"), all = AccessTools.Field(typeof(WorldLandmarks), "landmarks");
            foreach (CodeInstruction c in code)
            {
                string to = null;
                if (c.opcode == OpCodes.Call || c.opcode == OpCodes.Callvirt)
                    to = Equals(c.operand, landmark) ? nameof(ShownLandmark) : Equals(c.operand, mutators) ? nameof(ShownMutators) : Equals(c.operand, item) ? nameof(ShownAt) : null;
                else if (c.opcode == OpCodes.Ldfld)
                    to = Equals(c.operand, list) ? nameof(ShownMutatorsNullable) : Equals(c.operand, all) ? nameof(ShownAll) : null;
                if (to != null)
                {
                    c.opcode = OpCodes.Call; c.operand = AccessTools.Method(typeof(RM_KnownPlaces), to);
                    swapped++;
                }
                yield return c;
            }
        }

        // ---------------------------------------------------------------- the bridge (jawa/static_call)
        public static string Info()
        {
            RM_KnownPlaces k = Of;
            if (k == null) return "no world";
            var sw = System.Diagnostics.Stopwatch.StartNew();
            changes++;
            int all = k.Map().Count;
            double made = sw.Elapsed.TotalMilliseconds;
            string Count(RM_PlaceState s) => k.Places.Count(p => k.StateOf(p) == s).ToString();
            return "places=" + all + " unknown=" + Count(RM_PlaceState.Unknown) + " known=" + Count(RM_PlaceState.Known) + " spent=" + Count(RM_PlaceState.Spent)
                   + " famous=" + k.Places.Count(p => p.famous) + " road=" + k.Places.Count(p => p.byRoad) + " roadByDay=" + k.Places.Count(p => p.byRoad && p.onDaySide)
                   + " found=" + k.found.Count + " untold=" + (k.fromWindows.Count + k.fromGround.Count) + " showAll=" + RM_BiomesSettings.placesShowAll
                   + " flight=" + RM_BiomesSettings.placesFlightReach + " stand=" + RM_BiomesSettings.placesStandReach + " aloft=" + Aloft()
                   + " tileWidth=" + (Ground == null ? 0 : TileWidth(Ground)).ToString("0.0000") + " listMs=" + made.ToString("0.0") + " signs=" + RM_PlaceSigns.Drawn.Count + " | " + patched;
        }

        /// <summary>One line for each place: tile, state, why, kinds, name.</summary>
        public static string List()
        {
            RM_KnownPlaces k = Of;
            return k == null ? "no world" : string.Join("\n", k.Places.OrderBy(p => p.tile.tileId).Select(p => p.tile.tileId + "\t" + k.StateOf(p) + "\t"
                + (p.famous ? "famous " : "") + (p.byRoad ? p.onDaySide ? "road " : "nightroad " : "") + (k.found.ContainsKey(p.tile.tileId) ? "found" : "") + "\t"
                + string.Join(",", p.kinds.Select(x => x.defName)) + "\t" + Title(p)));
        }

        /// <summary>After a direct write to the landmarks or mutators of the planet.</summary>
        public static string Refresh() { Redraw(); return Info(); }

        /// <summary>What the game shows of a tile: landmark | mutators | the text of the inspect pane.</summary>
        public static string Shows(string tile)
        {
            Tile t = Ground[int.Parse(tile)];
            string pane = RM_PlaceSigns.PaneText(t.tile);
            return (ShownLandmark(t)?.name ?? "none") + " | " + string.Join(",", ShownMutators(t).Select(m => m.defName)) + " | " + pane + " | really " + (t.Landmark?.def.defName ?? "none") + " "
                   + string.Join(",", t.Mutators.Select(m => m.defName)) + " | drawn=" + ShownAll(Find.World.landmarks).ContainsKey(t.tile);
        }
    }

    public class RM_FoundPlacesDef : Def
    {
        public LetterDef letter;
        [MustTranslate] public string one, many, fromWindows, fromGround, stripped, state, stateSpent, oneMore, more;
        [MustTranslate] public string jump;
    }

    /// <summary>One option for each place. It stays in the stack, so that the player can jump to the next one.</summary>
    public class RM_FoundPlacesLetter : ChoiceLetter
    {
        public List<PlanetTile> tiles = new List<PlanetTile>();

        public override IEnumerable<DiaOption> Choices
        {
            get
            {
                RM_KnownPlaces k = RM_KnownPlaces.Of;
                string jump = DefDatabase<RM_FoundPlacesDef>.AllDefsListForReading[0].jump;
                foreach (PlanetTile t in tiles)
                {
                    RM_KnownPlaces.Place p = k?.At(t);
                    if (p == null) continue;
                    yield return new DiaOption(jump.Formatted(p.Name.CapitalizeFirst())) { action = () => CameraJumper.TryJumpAndSelect(new GlobalTargetInfo(t)), resolveTree = true };
                }
                yield return Option_Close;
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref tiles, "tiles", LookMode.Value);
            tiles = tiles ?? new List<PlanetTile>();
        }
    }
}
