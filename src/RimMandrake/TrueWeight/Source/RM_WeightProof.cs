using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>Questions that a test asks of a running game (one text in, one text out). Nothing here runs by itself. live_trueweight.py is the one caller.</summary>
    public static class RM_WeightProof
    {
        private static string N(float v) => v.ToString("R", System.Globalization.CultureInfo.InvariantCulture);

        private static List<string> table;
        /// <summary>"0 400": rows 0 to 399 of a table of what every thing of this game weighs (the first ask of row 0 makes the table). A built thing has a row for each of its first stuffs.
        /// It comes through the bridge and not as a file: a headless game runs on another machine.</summary>
        public static string Masses(string part)
        {
            string[] a = part.Split(' ');
            int from = int.Parse(a[0]);
            if (from == 0 || table == null) Read();
            return string.Join("\n", table.Skip(from).Take(int.Parse(a[1])));
        }
        private static void Read()
        {
            table = new List<string>();
            {
                table.Add("defName\tmod\tkind\tstuff\tmass\tsize\tprice\tcost");
                foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                {
                    RM_Bodies.Body b = RM_Bodies.Of(d.IsCorpse ? d.ingestible?.sourceDef : d);
                    string kind = b != null ? (d.IsCorpse ? "corpse " : "") + b.kind : d.category.ToString();
                    float size = b != null ? (d.IsCorpse ? d.ingestible.sourceDef : d).race.baseBodySize : 0f;
                    var stuffs = new List<ThingDef> { null };
                    if (d.MadeFromStuff && d.category == ThingCategory.Building)
                    {
                        string first = RM_Masses.Inputs.FirstOrDefault(p => p.Key == d).Value is RM_ThingIn t ? RM_Masses.Kernel.DefaultStuff(t) : null;
                        foreach (string s in new[] { first, "WoodLog", "Steel", "BlocksGranite", "Gold" })
                        {
                            ThingDef x = s == null ? null : DefDatabase<ThingDef>.GetNamedSilentFail(s);
                            if (x != null && x.stuffProps.CanMake(d) && !stuffs.Contains(x)) stuffs.Add(x);
                        }
                    }
                    foreach (ThingDef s in stuffs)
                    {
                        string cost = "", price = "";
                        if (d.BuildableByPlayer || d.recipeMaker != null)
                        {
                            try { if (s != null || !d.MadeFromStuff) cost = string.Join(";", d.CostListAdjusted(s).Select(c => c.thingDef.defName + ":" + c.count)); price = N(StatWorker_MarketValue.CalculatedBaseMarketValue(d, s)); }
                            catch (Exception e) { cost = "ERROR " + e.GetType().Name; }
                        }
                        table.Add(string.Join("\t", d.defName, d.modContentPack?.Name ?? "", kind, s?.defName ?? "", N(d.GetStatValueAbstract(StatDefOf.Mass, s)), N(size), price, cost));
                    }
                }
            }
        }

        /// <summary>"Muffalo": the mass of a living one, grown and newborn, of its corpse, and its pack and pull.</summary>
        public static string Body(string race)
        {
            PawnKindDef k = race == "Human" ? PawnKindDefOf.Colonist : DefDatabase<PawnKindDef>.AllDefsListForReading.First(x => x.race.defName == race);
            var s = new StringBuilder();
            foreach (float age in new[] { 0f, -1f })
            {
                Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(k, Faction.OfPlayerSilentFail, forceGenerateNewPawn: true, fixedBiologicalAge: age < 0f ? k.race.race.lifeStageAges.Last().minAge + 1f : 0.001f));
                s.Append((age < 0f ? "grown" : "newborn") + " size " + N(p.BodySize) + " mass " + N(p.GetStatValue(StatDefOf.Mass) - MassUtility.GearAndInventoryMass(p)) + " pack " + N(MassUtility.Capacity(p)) + " pull " + N(RM_Bodies.Pull(p)) + "; ");
                p.Destroy();
            }
            return s.ToString();
        }

        private static Thing Wagon(string size) => ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(size == "large" ? "RM_WagonLarge" : "RM_WagonLight")).MakeMinified();

        /// <summary>"large 4 Muffalo 100": opens the game's own caravan window on the map, takes one person, four muffalos, a large wagon and 100 bars of steel,
        /// and reads what the window says. "none" for no wagon. A fifth word "send" presses the window's own send: two people load and go (Gone tells how far they are).</summary>
        public static string Window(string spec)
        {
            string[] a = spec.Split(' ');
            int beasts = int.Parse(a[1]), steel = int.Parse(a[3]);
            bool send = a.Length > 4 && a[4] == "send", open = a.Length > 4 && a[4] == "stay", sent = false;
            Map map = Find.CurrentMap;
            var mine = new List<Thing>();
            IntVec3 at = map.mapPawns.FreeColonistsSpawned.First().Position;
            PawnKindDef kind = DefDatabase<PawnKindDef>.AllDefsListForReading.First(x => x.race.defName == a[2]);
            for (int i = 0; i < beasts; i++)
                mine.Add(GenSpawn.Spawn(PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, Faction.OfPlayer, forceGenerateNewPawn: true, fixedBiologicalAge: kind.race.race.lifeStageAges.Last().minAge + 1f)), CellFinder.RandomClosewalkCellNear(at, map, 6), map));
            if (a[0] != "none") mine.Add(Put(Wagon(a[0]), at, map));
            for (int left = steel; left > 0;) { Thing t = ThingMaker.MakeThing(ThingDefOf.Steel); t.stackCount = Math.Min(left, t.def.stackLimit); left -= t.stackCount; mine.Add(Put(t, at, map)); }
            var w = new Dialog_FormCaravan(map);
            try
            {
                Find.WindowStack.Add(w);
                // a headless game opens no window: the list that PostOpen makes is then made here
                if (w.transferables == null) typeof(Dialog_FormCaravan).GetMethod("CalculateAndRecacheTransferables", AccessTools.all).Invoke(w, null);
                Pawn who = map.mapPawns.FreeColonistsSpawned.First();
                var take = new HashSet<Thing>(mine) { who };
                if (send) take.AddRange(map.mapPawns.FreeColonistsSpawned.Take(2));
                foreach (TransferableOneWay t in w.transferables) { int n = t.ThingDef == ThingDefOf.Steel ? steel : t.things.Where(take.Contains).Sum(x => x.stackCount); t.ForceTo(Math.Min(n, t.MaxCount)); }
                typeof(Dialog_FormCaravan).GetMethod("Notify_TransferablesChanged", AccessTools.all).Invoke(w, null);
                float cap = w.MassCapacity, use = w.MassUsage;
                float speed = (float)AccessTools.PropertyGetter(typeof(Dialog_FormCaravan), "TilesPerDay").Invoke(w, null);
                string why = (string)AccessTools.Field(typeof(Dialog_FormCaravan), "cachedMassCapacityExplanation").GetValue(w), how = (string)AccessTools.Field(typeof(Dialog_FormCaravan), "cachedTilesPerDayExplanation").GetValue(w);
                if (send)
                {
                    var near = new List<PlanetTile>();
                    Find.WorldGrid.GetTileNeighbors(map.Tile, near);
                    PlanetTile to = near.First(n => !Find.World.Impassable(n));
                    AccessTools.Field(typeof(Dialog_FormCaravan), "startingTile").SetValue(w, to); AccessTools.Field(typeof(Dialog_FormCaravan), "destinationTile").SetValue(w, to);
                    sent = (bool)AccessTools.Method(typeof(Dialog_FormCaravan), "TryFormAndSendCaravan").Invoke(w, null);
                }
                return (send ? "sent " + sent + " " : "") + "capacity " + N(cap) + " usage " + N(use) + " person " + N(MassUtility.Capacity(who)) + " tilesPerDay " + N(speed) + " biome " + map.Biome.defName + "\n" + why + "\n---\n" + how;
            }
            finally { if (!open) w.Close(false); if (!sent && !open) foreach (Thing t in mine) if (!t.Destroyed) t.Destroy(); }
        }
        /// <summary>Where the caravans are that were sent: still loading on a map, or on the world with their mass numbers and goods.</summary>
        public static string Gone(string _)
        {
            var s = new StringBuilder();
            foreach (Map m in Find.Maps) foreach (Verse.AI.Group.Lord l in m.lordManager.lords) if (l.LordJob is LordJob_FormAndSendCaravan j)
                s.AppendLine("loading " + l.CurLordToil.GetType().Name + " capLeft " + N(CaravanFormingUtility.CapacityLeft(j)) + " left " + string.Join(", ", j.transferables.Where(t => t.CountToTransfer > 0).Select(t => t.CountToTransfer + " " + t.ThingDef.defName))
                    + " | " + string.Join("; ", l.ownedPawns.Select(p => p.LabelShort + " " + p.CurJobDef?.defName + " " + N(MassUtility.InventoryMass(p)))));
            foreach (Caravan c in Find.WorldObjects.Caravans) if (c.IsPlayerControlled)
                s.AppendLine("gone capacity " + N(c.MassCapacity) + " usage " + N(c.MassUsage) + " pawns " + c.PawnsListForReading.Count + " goods " + string.Join(", ", CaravanInventoryUtility.AllInventoryItems(c).GroupBy(t => t.GetInnerIfMinified().def.defName).Select(g => g.Sum(t => t.stackCount) + " " + g.Key)));
            return s.Length == 0 ? "nobody" : s.ToString();
        }
        private static Thing Put(Thing t, IntVec3 at, Map map) 
        {
            GenPlace.TryPlaceThing(t, at, map, ThingPlaceMode.Near, out Thing put);
            put = put ?? t; map.areaManager.Home[put.Position] = true; map.fogGrid.Unfog(put.Position);       // the window lists goods in the home area only
            return put;
        }

        /// <summary>"large 6 Muffalo 1000": a caravan on the world with that team and load: its mass numbers, and what each neighbour tile costs, with the wagon and without.</summary>
        public static string Caravan(string spec)
        {
            string[] a = spec.Split(' ');
            PawnKindDef kind = DefDatabase<PawnKindDef>.AllDefsListForReading.First(x => x.race.defName == a[2]);
            var ps = new List<Pawn> { PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, Faction.OfPlayer) };
            for (int i = 0; i < int.Parse(a[1]); i++) ps.Add(PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, Faction.OfPlayer, forceGenerateNewPawn: true, fixedBiologicalAge: kind.race.race.lifeStageAges.Last().minAge + 1f)));
            Caravan c = CaravanMaker.MakeCaravan(ps, Faction.OfPlayer, Find.CurrentMap.Tile, true);
            try
            {
                if (a[0] != "none") CaravanInventoryUtility.GiveThing(c, Wagon(a[0]));
                for (int left = int.Parse(a[3]); left > 0;) { Thing t = ThingMaker.MakeThing(ThingDefOf.Steel); t.stackCount = Math.Min(left, t.def.stackLimit); left -= t.stackCount; CaravanInventoryUtility.GiveThing(c, t); }
                var s = new StringBuilder("capacity " + N(c.MassCapacity) + " usage " + N(c.MassUsage) + " stuck " + (c.MassUsage > c.MassCapacity) + " ticksPerMove " + c.TicksPerMove + "\n");
                var near = new List<PlanetTile>();
                Find.WorldGrid.GetTileNeighbors(c.Tile, near);
                foreach (PlanetTile n in near)
                {
                    if (Find.World.Impassable(n)) continue;
                    float d = RM_Wagons.Draft(c.Tile, n, out string ground);
                    s.AppendLine(n.tileId + " " + Find.WorldGrid[n].PrimaryBiome.defName + " ground " + ground + " draft " + N(d) + " with " + Caravan_PathFollower.CostToMove(c, c.Tile, n) + " without " + Caravan_PathFollower.CostToMove(c.TicksPerMove, c.Tile, n));
                }
                return s.ToString() + TilesPerDayCalculator.ApproxTilesPerDay(c);
            }
            finally { c.Destroy(); }
        }

        /// <summary>Opens a window for a picture, in a game that draws: "settings", "hold Shuttle" (that craft and 900 steel), "caravan large 4 Muffalo 400". "wagons" stands both wagons
        /// in their three views beside a muffalo and gives the cell of the first. What it makes stays on the map.</summary>
        public static string Show(string what)
        {
            Map map = Find.CurrentMap; IntVec3 at = map.mapPawns.FreeColonistsSpawned.First().Position;
            if (what == "settings") { Find.WindowStack.Add(new Dialog_ModSettings(LoadedModManager.GetMod<RM_TrueWeightMod>())); return "open"; }
            if (what.StartsWith("hold "))
            {
                var t = (ThingWithComps)GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(what.Substring(5))), CellFinder.RandomClosewalkCellNear(at, map, 12), map);
                t.SetFaction(Faction.OfPlayer);
                for (int i = 0; i < 12; i++) { Thing g = ThingMaker.MakeThing(ThingDefOf.Steel); g.stackCount = 75; Put(g, at, map); }
                var d = new Dialog_LoadTransporters(map, new List<CompTransporter> { t.GetComp<CompTransporter>() });
                Find.WindowStack.Add(d); Goods(d);
                foreach (TransferableOneWay x in (List<TransferableOneWay>)AccessTools.Field(d.GetType(), "transferables").GetValue(d)) if (x.ThingDef == ThingDefOf.Steel) x.AdjustTo(x.MaxCount);
                AccessTools.Method(d.GetType(), "CountToTransferChanged").Invoke(d, null);
                return "open";
            }
            if (what == "wagons")
            {
                IntVec3 c = at + new IntVec3(-9, 0, 6);
                foreach (IntVec3 x in CellRect.FromLimits(c.x - 3, c.z - 4, c.x + 21, c.z + 10)) { if (!x.InBounds(map)) continue; foreach (Thing t in x.GetThingList(map).ToList()) if (!(t is Pawn)) t.Destroy(); map.roofGrid.SetRoof(x, null); map.fogGrid.Unfog(x); map.terrainGrid.SetTerrain(x, TerrainDefOf.Sand); }
                for (int row = 0; row < 2; row++) for (int i = 0; i < 3; i++)
                    GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(row == 0 ? "RM_WagonLarge" : "RM_WagonLight")), c + new IntVec3(i * 6, 0, row * 6), map, new[] { Rot4.East, Rot4.South, Rot4.North }[i]).SetFaction(Faction.OfPlayer);
                GenSpawn.Spawn(PawnGenerator.GeneratePawn(DefDatabase<PawnKindDef>.GetNamed("Muffalo"), Faction.OfPlayer), c + new IntVec3(17, 0, 0), map);
                return c.ToString();
            }
            string said = Window(what.Substring(8) + " stay");
            // The window hands over to the planner of routes as it opens; this puts the window back, without a route.
            var w = (Dialog_FormCaravan)AccessTools.Field(typeof(WorldRoutePlanner), "currentFormCaravanDialog").GetValue(Find.WorldRoutePlanner);
            Find.WorldRoutePlanner.Stop(); CameraJumper.TryHideWorld();
            if (w != null) Find.WindowStack.Add(w); else w = Find.WindowStack.WindowOfType<Dialog_FormCaravan>();
            if (w == null) return "no caravan window\n" + said;
            Goods(w); return said;
        }
        /// <summary>Turns a loading window to its page of goods.</summary>
        private static void Goods(Window w) { FieldInfo f = AccessTools.Field(w.GetType(), "tab"); f.SetValue(w, Enum.Parse(f.FieldType, "Items")); }

        /// <summary>How many errors the log of this game holds, and the first lines of the last ones.</summary>
        public static string Errors(string _)
        {
            List<LogMessage> l = Log.Messages.Where(m => m.type == LogMessageType.Error).ToList();
            return l.Sum(m => m.repeats) + " errors " + string.Join(" | ", l.Skip(Math.Max(0, l.Count - 5)).Select(m => m.text.Split('\n')[0]));
        }

        /// <summary>Every shuttle of this game: a real one is made and asked for its hold and its room; an orbital one is then filled with room's limit and one stack more.</summary>
        public static string Shuttles(string _)
        {
            var s = new StringBuilder();
            Map map = Find.CurrentMap;
            foreach (KeyValuePair<ThingDef, string> k in RM_Holds.kinds)
            {
                var t = (ThingWithComps)ThingMaker.MakeThing(k.Key, k.Key.MadeFromStuff ? GenStuff.DefaultStuffFor(k.Key) : null);
                CompTransporter c = t.GetComp<CompTransporter>();
                s.Append(k.Key.defName + " " + k.Value + " hold " + N(c.MassCapacity) + " room " + N(RM_Holds.Room(c)));
                if (RM_Holds.Room(c) > 0f)
                {
                    var stacks = new List<Thing>();
                    for (int i = 0; i < (int)RM_Holds.Room(c); i++) { Thing w = ThingMaker.MakeThing(ThingDefOf.Steel); w.stackCount = w.def.stackLimit; c.innerContainer.TryAdd(w, false); stacks.Add(w); }
                    float full = RM_Holds.Used(c), kg = c.MassUsage;
                    Thing extra = ThingMaker.MakeThing(ThingDefOf.Steel); extra.stackCount = extra.def.stackLimit;
                    c.innerContainer.TryAdd(extra, false); stacks.Add(extra);
                    string launch = "";
                    CompLaunchable l = t.GetComp<CompLaunchable>();
                    if (l != null)
                    {
                        c.groupID = 1;
                        bool overLaunch = l.CanLaunch(999f).Accepted;
                        c.innerContainer.Remove(extra);
                        bool fullLaunch = l.CanLaunch(999f).Accepted;
                        c.innerContainer.TryAdd(extra, false);
                        c.groupID = -1;
                        launch = " launchFull " + fullLaunch + " launchOver " + overLaunch;
                    }
                    string check = "";
                    if (map != null && CellFinder.TryFindRandomCell(map, cell =>
                        GenAdj.OccupiedRect(cell, Rot4.North, k.Key.size).InBounds(map)
                        && GenAdj.OccupiedRect(cell, Rot4.North, k.Key.size).Cells.All(x => x.Standable(map) && x.GetFirstBuilding(map) == null && x.GetFirstItem(map) == null && x.GetFirstPawn(map) == null), out IntVec3 at))
                    {
                        GenSpawn.Spawn(t, at, map, Rot4.North);
                        try
                        {
                            var d = new Dialog_LoadTransporters(map, new List<CompTransporter> { c });
                            var tr = new TransferableOneWay();
                            tr.things.AddRange(stacks);
                            tr.ForceTo(stacks.Sum(x => x.stackCount));
                            AccessTools.Field(typeof(Dialog_LoadTransporters), "transferables").SetValue(d, new List<TransferableOneWay> { tr });
                            bool overCheck = (bool)AccessTools.Method(typeof(Dialog_LoadTransporters), "CheckForErrors").Invoke(d, new object[] { new List<Pawn>() });
                            tr.ForceTo(stacks.Take(stacks.Count - 1).Sum(x => x.stackCount));
                            AccessTools.Field(typeof(Dialog_LoadTransporters), "massUsageDirty").SetValue(d, true);
                            bool fullCheck = (bool)AccessTools.Method(typeof(Dialog_LoadTransporters), "CheckForErrors").Invoke(d, new object[] { new List<Pawn>() });
                            check = " checkFull " + fullCheck + " checkOver " + overCheck;
                        }
                        finally { c.innerContainer.ClearAndDestroyContents(); if (t.Spawned) t.DeSpawn(); }
                    }
                    s.Append(" full " + N(full) + " kg " + N(kg) + check + launch);
                }
                s.AppendLine();
                c.innerContainer.ClearAndDestroyContents();
            }
            return s.ToString();
        }

        /// <summary>"AM_Pyramid": what the bill at a bench asks for the thing, beside the count of stuff on the thing.</summary>
        public static string Bill(string name)
        {
            RecipeDef r = DefDatabase<RecipeDef>.GetNamedSilentFail("Make_" + name); ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(name);
            return r == null || d == null ? "no bill" : "bill " + string.Join(";", r.ingredients.Select(i => N(i.GetBaseCount()))) + " def " + d.costStuffCount;
        }
        /// <summary>"goods=false": sets a switch or a number of the settings and writes the defs again. "defaults" sets them all back. "" reads them.</summary>
        public static string Set(string spec)
        {
            if (spec == "defaults") RM_WeightSettings.Defaults();
            else if (!spec.NullOrEmpty())
            {
                string[] a = spec.Split('='); FieldInfo f = typeof(RM_WeightSettings).GetField(a[0]);
                f.SetValue(null, f.FieldType == typeof(bool) ? (object)bool.Parse(a[1]) : float.Parse(a[1], System.Globalization.CultureInfo.InvariantCulture));
            }
            RM_TrueWeightStart.Write();
            return string.Join(" ", typeof(RM_WeightSettings).GetFields(BindingFlags.Public | BindingFlags.Static).Select(f => f.Name + "=" + f.GetValue(null)));
        }

        private static void Seed(ThingSetMaker m, int seed)
        {
            FieldInfo f = AccessTools.Field(m.GetType(), "nextSeed"); f?.SetValue(m, seed);
            if (AccessTools.Field(m.GetType(), "options")?.GetValue(m) is System.Collections.IEnumerable l)
                foreach (object o in l) if (AccessTools.Field(o.GetType(), "thingSetMaker")?.GetValue(o) is ThingSetMaker c) Seed(c, seed);
        }
        /// <summary>"40": that many rewards of 1,000 silver under a limit of 20 kg, the same ones each time: how many came out empty, what they weigh now, and what was in them.</summary>
        public static string Rewards(string n)
        {
            int empty = 0, all = int.Parse(n); float kg = 0f, worth = 0f; var what = new StringBuilder();
            for (int i = 0; i < all; i++)
            {
                var p = default(ThingSetMakerParams); p.totalMarketValueRange = new FloatRange(1000f, 1000f); p.maxTotalMass = 20f;
                List<Thing> l;
                Seed(ThingSetMakerDefOf.Reward_ItemsStandard.root, i + 1); Rand.PushState(i + 1);
                try { l = ThingSetMakerDefOf.Reward_ItemsStandard.root.Generate(p); } finally { Rand.PopState(); }
                what.Append("|" + string.Join(",", l.Select(t => t.stackCount + " " + t.def.defName)));
                if (l.Count == 0) empty++;
                foreach (Thing t in l) { kg += t.GetStatValue(StatDefOf.Mass) * t.stackCount; worth += t.MarketValue * t.stackCount; t.Destroy(); }
            }
            return "rewards " + all + " empty " + empty + " meanKg " + N(kg / all) + " meanSilver " + N(worth / all) + " counting " + RM_Masses.countingOld + " what " + what;
        }
    }
}
