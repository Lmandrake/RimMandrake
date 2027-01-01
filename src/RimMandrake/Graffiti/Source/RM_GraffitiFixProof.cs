using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Graffiti
{
    /// <summary>Fix pass probes (inbox 2026-12-17 fix pass): one line per review finding, "ID PASS|FAIL detail". Written against game and mod
    /// members that exist in both the 0.2.0 build and the fixed one (private ones by reflection), so the same probe runs red on the old
    /// build and green on the new. Phases: Instant (no ticks), Setup (then the caller steps ~6000 ticks) and Check, SetupLoad (then save and
    /// load) and AfterLoad, SwitchSetup (then ~2500 ticks) and SwitchCheck. Debug colony, rows z 150..246, x 40..130.</summary>
    public static class RM_GraffitiFixProof
    {
        private static Map Map => Find.CurrentMap;
        private static List<Pawn> Colonists => Map.mapPawns.FreeColonistsSpawned.ToList();
        private static object Get(object o, string n) => AccessTools.Field(o.GetType(), n).GetValue(o);
        private static object GetS(Type t, string n) => AccessTools.Field(t, n).GetValue(null);
        private static string Line(string id, bool pass, string detail) => id + " " + (pass ? "PASS" : "FAIL") + " " + detail;

        private static IntVec3 WallRow(int k, int len, string stuff = "", bool roof = false)
        {
            int z = 150 + 6 * k;
            RM_GraffitiV020Proof.Wall("40," + z + "," + len + "," + stuff + (roof ? ",roof" : ""));
            return new IntVec3(40, 0, z - 1);       // first paint cell
        }

        private static IEnumerable<Faction> Enemies => Find.FactionManager.AllFactions.Where(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HostileTo(Faction.OfPlayer));

        private static Pawn Member(Faction f)
        {
            Pawn p = PawnGenerator.GeneratePawn(f.def.basicMemberKind ?? PawnKindDefOf.Villager, f);
            Find.WorldPawns.PassToWorld(p, RimWorld.Planet.PawnDiscardDecideMode.KeepForever);
            return p;
        }

        private static Filth_Mark At(IntVec3 c) => c.GetThingList(Map).OfType<Filth_Mark>().FirstOrDefault();
        private static ThingDef D(string n) => DefDatabase<ThingDef>.GetNamed(n);
        /// <summary>Dates a filth's last coat a day back: the game's cleaner leaves paint thickened in the last 600 ticks alone.</summary>
        private static void Old(Filth f) { if (f != null) AccessTools.Field(typeof(Filth), "growTick").SetValue(f, Find.TickManager.TicksGame - 60000); }

        public static string Instant(string args)
        {
            var o = new List<string>();
            void Run(string id, Func<string> f) { try { o.Add(f()); } catch (Exception e) { o.Add(id + " ERROR " + e.GetType().Name + ": " + e.Message); } }
            Pawn a = Colonists[0], b = Colonists[1];
            Faction e1 = Enemies.First(), e2 = Enemies.Skip(1).First();

            Run("B-F3", () =>
            {
                IntVec3 c0 = WallRow(0, 22);
                for (int i = 0; i < 10; i++) Filth_Mark.MakeMark(c0 + new IntVec3(1 + 2 * i, 0, 0), Map, D("RM_Graffiti_IdeoSigil"), a);
                var byLook = new Dictionary<int, HashSet<string>>();
                foreach (Filth_Mark m in Map.listerThings.ThingsOfDef(D("RM_Graffiti_IdeoSigil")).OfType<Filth_Mark>().Where(m => m.Position.z == c0.z))
                {
                    int v = (int)Get(m, "variant");
                    Material fm = Get(m, "cachedFrameMat") as Material;
                    if (!byLook.ContainsKey(v)) byLook[v] = new HashSet<string>();
                    byLook[v].Add(fm?.mainTexture?.name ?? "none");
                }
                bool differ = byLook.Count > 1 && byLook.Values.Select(s => string.Join("+", s)).Distinct().Count() > 1;
                return Line("B-F3", differ, "frames by look: " + string.Join(" ", byLook.Select(kv => kv.Key + "=" + string.Join("+", kv.Value))));
            });

            Run("A-F7", () =>
            {
                IntVec3 c0 = WallRow(1, 22);
                for (int i = 0; i < 8; i++) Filth_Mark.MakeMark(c0 + new IntVec3(1 + 2 * i, 0, 0), Map, D("RM_Graffiti_IdeoSigil_StencilBox"), a);
                var cols = new Dictionary<int, HashSet<string>>();
                foreach (Filth_Mark m in Map.listerThings.ThingsOfDef(D("RM_Graffiti_IdeoSigil_StencilBox")).OfType<Filth_Mark>().Where(m => m.Position.z == c0.z))
                {
                    int v = (int)Get(m, "variant");
                    var copies = Get(m, "cachedIconCopies") as Material[];
                    if (!cols.ContainsKey(v)) cols[v] = new HashSet<string>();
                    cols[v].Add(copies != null && copies.Length > 1 ? ColorUtility.ToHtmlStringRGB(copies[1].color) : "none");
                }
                bool differ = cols.Count > 1 && !cols[0].SetEquals(cols.First(kv => kv.Key != 0).Value);
                return Line("A-F7", differ, "second copy colour by look: " + string.Join(" ", cols.Select(kv => kv.Key + "=" + string.Join("+", kv.Value))));
            });

            Run("A-F6", () =>
            {
                string setup = RM_GraffitiProof.BreachPick("noglyph");
                int i0 = setup.IndexOf("glyphWall (");
                string[] xyz = setup.Substring(i0 + 11, setup.IndexOf(')', i0) - i0 - 11).Split(',');
                IntVec3 wall = new IntVec3(int.Parse(xyz[0].Trim()), 0, int.Parse(xyz[2].Trim()));
                IntVec3 lureAt = wall + IntVec3.North;
                foreach (Filth_Mark old in lureAt.GetThingList(Map).OfType<Filth_Mark>().ToList()) old.Destroy();
                Filth_Mark lure = Filth_Mark.MakeMark(lureAt, Map, D("RM_Graffiti_RaiderLure"), Member(e1), staged: true);
                if (lure == null) return "A-F6 ERROR lure not placed at " + lureAt + " | " + setup;
                bool Drawn(Faction f)
                {
                    Lord lord = LordMaker.MakeNewLord(f, new LordJob_DefendPoint(wall), Map);
                    try
                    {
                        var grid = (BreachingGrid)AccessTools.Method(typeof(RM_GraffitiProof), "NewBreachGrid").Invoke(null, new object[] { Map, lord, Rand.Int, true });
                        Thing on = grid.FindBuildingToBreach();
                        return on != null && on.Position.AdjacentTo8WayOrInside(lureAt);
                    }
                    finally { Map.lordManager.RemoveLord(lord); }
                }
                bool own = Drawn(e1), other = Drawn(e2);
                bool taunt = RM_GraffitiSettings.breachBiasEnabled;
                RM_GraffitiSettings.breachBiasEnabled = false;
                bool ownTauntOff;
                try { ownTauntOff = Drawn(e1); } finally { RM_GraffitiSettings.breachBiasEnabled = taunt; }
                return Line("A-F6", own && !other && ownTauntOff, "lure by " + e1.Name + " @" + lureAt + ": own band drawn " + own + ", other band drawn " + other + ", own with taunt switch off " + ownTauntOff);
            });

            Run("B-F4", () =>
            {
                Filth_Mark lure = Map.listerThings.ThingsOfDef(D("RM_Graffiti_RaiderLure")).OfType<Filth_Mark>().FirstOrDefault(m => m.makerFaction == e1);
                if (lure == null) return "B-F4 ERROR no lure (A-F6 places it)";
                IntVec3 edge = RaiderLure.EdgeCellFor(lure, Map);
                var rows = new List<string>();
                int ok = 0, n = 0;
                foreach (string mode in new[] { "EdgeWalkInGroups", "EdgeWalkInDistributed", "EdgeDropGroups", "RandomDrop", "CenterDrop" })
                {
                    PawnsArrivalModeDef def = DefDatabase<PawnsArrivalModeDef>.GetNamedSilentFail(mode);
                    if (def == null) continue;
                    n++;
                    IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, Map);
                    parms.faction = e1; parms.raidArrivalMode = def; parms.spawnCenter = IntVec3.Invalid;
                    def.Worker.TryResolveRaidSpawnCenter(parms);
                    bool drawn = parms.spawnCenter == edge;
                    if (drawn) ok++;
                    rows.Add(mode + "->" + parms.raidArrivalMode.defName + "@" + (parms.spawnCenter.IsValid ? parms.spawnCenter.x + "," + parms.spawnCenter.z : "none"));
                }
                return Line("B-F4", ok == n, "drawn " + ok + " of " + n + " to " + edge + " | " + string.Join(" ", rows));
            });

            Run("A-F9", () =>
            {
                var comp = GameComponent_GraffitiMemory.Get;
                var list = (List<RM_InsultMemory>)Get(comp, "memories");
                Faction f = e2;
                list.RemoveAll(m => m.faction == f);
                list.Add(new RM_InsultMemory { faction = f, since = Find.TickManager.TicksGame, goneSince = -1 });
                bool was = RM_GraffitiSettings.factionMemoryEnabled;
                RM_GraffitiSettings.factionMemoryEnabled = false;
                try { comp.Refresh(); } finally { RM_GraffitiSettings.factionMemoryEnabled = was; }
                bool kept = list.Any(m => m.faction == f);
                list.RemoveAll(m => m.faction == f);
                return Line("A-F9", !kept, "record kept with memory switched off: " + kept);
            });

            Run("A-F10", () =>
            {
                WallPlane.PaintedPortrait(a, 0);
                var cache = (System.Collections.IDictionary)GetS(typeof(WallPlane), "Portraits");
                int before = cache.Count;
                AccessTools.Method(typeof(GraffitiSocial), "ResetForGame").Invoke(null, null);
                return Line("A-F10", cache.Count == 0, "painted heads cached " + before + " -> after a new game's reset " + cache.Count);
            });

            Run("A-F11", () =>
            {
                IntVec3 c0 = WallRow(2, 12);
                IntVec3 bed = c0 + new IntVec3(1, 0, 0), chunk = c0 + new IntVec3(4, 0, 0), floor = c0 + new IntVec3(7, 0, 0), wall = c0 + new IntVec3(10, 0, 0);
                foreach (IntVec3 c in new[] { bed, chunk, floor, wall }) Filth_Mark.MakeMark(c, Map, D("RM_Graffiti_Tag_A"), a);
                Thing t = ThingMaker.MakeThing(ThingDefOf.Bed, ThingDefOf.WoodLog); t.SetFaction(Faction.OfPlayer);
                GenSpawn.Spawn(t, bed, Map, Rot4.South);      // head at the wall, foot away from it
                GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.ChunkSlagSteel), chunk, Map);
                Map.terrainGrid.SetTerrain(floor, DefDatabase<TerrainDef>.GetNamed("WoodPlankFloor"));
                FilthMaker.RemoveAllFilth(floor, Map);       // what Frame.CompleteConstruction does when a floor is finished
                Thing w = ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel); w.SetFaction(Faction.OfPlayer);
                GenSpawn.Spawn(w, wall, Map);
                bool b1 = At(bed) != null, b2 = At(chunk) != null, b3 = At(floor) != null, b4 = At(wall) == null;
                return Line("A-F11", b1 && b2 && b3 && b4, "kept under bed " + b1 + ", under chunk " + b2 + ", new floor " + b3 + "; a wall built on the cell takes it " + b4);
            });

            Run("A-F12", () =>
            {
                IntVec3 c0 = WallRow(3, 10);
                for (int i = 0; i < 3; i++) Old(Filth_Mark.MakeMark(c0 + new IntVec3(1 + 3 * i, 0, 0), Map, D("RM_Graffiti_IdeoSigil"), a));
                IntVec3 dirtAt = c0 + new IntVec3(4, 0, -2);
                FilthMaker.TryMakeFilth(dirtAt, Map, ThingDefOf.Filth_Dirt);
                Thing dirt = dirtAt.GetThingList(Map).FirstOrDefault(x => x.def == ThingDefOf.Filth_Dirt);
                Old(dirt as Filth);
                var wg = (WorkGiver_Scanner)DefDatabase<WorkGiverDef>.GetNamed("CleanFilth").Worker;
                Job job = dirt == null ? null : wg.JobOnThing(b, dirt, true);
                int marks = job?.targetQueueA?.Count(q => q.Thing is Filth_Mark) ?? -1;
                // the game's own "Clean room": a closed, roofed 5x5 room holding two sigils
                int x0 = 100, z0 = 150;
                CellRect r = new CellRect(x0, z0, 7, 7);
                foreach (IntVec3 c in r)
                {
                    foreach (Thing th in c.GetThingList(Map).ToList()) if (!(th is Pawn) && th.def.destroyable) th.Destroy();
                    Map.terrainGrid.SetTerrain(c, TerrainDefOf.Concrete);
                    Map.areaManager.Home[c] = true;
                    Map.roofGrid.SetRoof(c, RoofDefOf.RoofConstructed);
                }
                foreach (IntVec3 c in r.EdgeCells)
                {
                    Thing piece = c == new IntVec3(x0 + 3, 0, z0) ? ThingMaker.MakeThing(ThingDefOf.Door, ThingDefOf.Steel) : ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel);
                    piece.SetFaction(Faction.OfPlayer);
                    GenSpawn.Spawn(piece, c, Map);
                }
                Map.fogGrid.ClearAllFog();
                // 0.2.2: the debug map's ground differs per colony; one had rock or water at the door and no one could reach the room (C's "-1").
                // A colonist is stood on a cleared cell at the door.
                IntVec3 doorstep = new IntVec3(x0 + 3, 0, z0 - 1);
                foreach (Thing th in doorstep.GetThingList(Map).ToList()) if (!(th is Pawn) && th.def.destroyable) th.Destroy();
                Map.terrainGrid.SetTerrain(doorstep, TerrainDefOf.Concrete);
                Pawn stand = Colonists.FirstOrDefault(p => !p.Downed);
                if (stand != null) { stand.jobs?.StopAll(); stand.Position = doorstep; stand.Notify_Teleported(true, true); }
                Old(Filth_Mark.MakeMark(new IntVec3(x0 + 2, 0, z0 + 5), Map, D("RM_Graffiti_IdeoSigil"), a));
                Old(Filth_Mark.MakeMark(new IntVec3(x0 + 4, 0, z0 + 5), Map, D("RM_Graffiti_IdeoSigil"), a));
                FilthMaker.TryMakeFilth(new IntVec3(x0 + 3, 0, z0 + 2), Map, ThingDefOf.Filth_Dirt);
                Room room = new IntVec3(x0 + 3, 0, z0 + 3).GetRoom(Map);
                var gather = AccessTools.Method(AccessTools.TypeByName("RimWorld.FloatMenuOptionProvider_CleanRoom"), "GetRoomFilthCleanableByPawn");
                int roomMarks = -1, roomAll = -1, reach = 0;
                foreach (Pawn p in Colonists)       // the first colonist who can reach the room
                {
                    if (p.CanReach(new IntVec3(x0 + 3, 0, z0 + 3), PathEndMode.OnCell, Danger.Deadly)) reach++;
                    var list = gather.Invoke(null, new object[] { room, p }) as List<Filth>;
                    if (list == null || list.Count == 0) continue;
                    roomMarks = list.Count(f => f is Filth_Mark); roomAll = list.Count;
                    break;
                }
                // Fix pass 0.2.2 (review C's probe note, "Clean room took -1 marks of -1"): -1 is no reading at all (no colonist could reach the
                // room, as on a map where an earlier probe walled them in), so it says so and is not a verdict on the mod.
                if (marks == 0 && roomAll < 0)
                    return "A-F12 SITE no colonist reached the test room (" + reach + " of " + Colonists.Count + " could; dirt in it " + (roomAll >= 0) + "): Clean room unmeasured";
                return Line("A-F12", marks == 0 && roomMarks == 0 && roomAll > 0, "forced clean of one dirt queued " + marks + " protected marks; Clean room took " + roomMarks + " marks of " + roomAll + " things");
            });

            Run("A-F14", () =>
            {
                IntVec3 c0 = WallRow(4, 8);
                Filth_Mark.MakeMark(c0 + new IntVec3(2, 0, 0), Map, D("RM_Graffiti_ThrowUp_A"), a);
                Pawn pr = PawnGenerator.GeneratePawn(e1.def.basicMemberKind ?? PawnKindDefOf.Villager, e1);
                GenSpawn.Spawn(pr, c0 + new IntVec3(2, 0, -1), Map);
                pr.guest.SetGuestStatus(Faction.OfPlayer, GuestStatus.Prisoner);
                bool active = DefDatabase<ThoughtDef>.GetNamed("RM_Graffiti_ViewedHostileMark").Worker.CurrentState(pr).Active;
                pr.Destroy();
                return Line("A-F14", !active, "a prisoner of " + e1.Name + " beside the colony's throw-up feels \"enemy graffiti nearby\": " + active);
            });

            Run("A-F17", () =>
            {
                IntVec3 c0 = WallRow(5, 16);
                var rows = new List<string>();
                bool all = true;
                int k = 0;
                foreach (string ter in new[] { "StrawMatting", "Marsh", "WaterShallow", "Soil" })
                {
                    TerrainDef td = DefDatabase<TerrainDef>.GetNamedSilentFail(ter);
                    if (td == null) continue;
                    int made = 0;
                    for (int i = 0; i < 3; i++)
                    {
                        IntVec3 c = c0 + new IntVec3(1 + k * 4 + i, 0, 0);
                        Map.terrainGrid.SetTerrain(c, td);
                        if (Filth_Mark.MakeMark(c, Map, D("RM_Graffiti_TallyMarks"), a) != null) made++;
                    }
                    k++;
                    rows.Add(ter + " " + made + "/3");
                    if (made < 3) all = false;
                }
                return Line("A-F17", all, string.Join(", ", rows));
            });

            Run("A-F18", () =>
            {
                bool kid = RaidExitTaggerMod.IsLeavingToil(new LordToil_KidnapCover());
                bool steal = RaidExitTaggerMod.IsLeavingToil(new LordToil_StealCover());
                return Line("A-F18", kid && steal, "kidnap cover counts as leaving " + kid + ", steal cover " + steal);
            });

            Run("A-F19", () =>
            {
                IntVec3 c0 = WallRow(6, 6);
                Faction f = e2;
                Filth_Mark m = Filth_Mark.MakeMark(c0 + new IntVec3(2, 0, 0), Map, D("RM_Graffiti_ThrowUp_A"), Member(f));
                bool was = f.defeated;
                f.defeated = true;
                var comp = GameComponent_RaiderPressure.Get;
                bool recorded;
                try
                {
                    comp.Refresh();
                    recorded = ((System.Collections.IList)Get(comp, "entries")).Cast<RM_PressureEntry>().Any(x => x.faction == f);
                }
                finally { f.defeated = was; m?.Destroy(); comp.Refresh(); }
                return Line("A-F19", !recorded, "a defeated faction's mark starts a return record: " + recorded);
            });

            Run("A-F20", () =>
            {
                IntVec3 c0 = WallRow(7, 6);
                bool was = RM_GraffitiSettings.paintingEnabled;
                RM_GraffitiSettings.paintingEnabled = false;
                bool vis; AcceptanceReport rep;
                try { var des = new Designator_PaintGraffitiMark(); vis = des.Visible; rep = des.CanDesignateCell(c0 + new IntVec3(2, 0, 0)); }
                finally { RM_GraffitiSettings.paintingEnabled = was; }
                return Line("A-F20", !vis && !rep.Accepted, "painting off: designator shown " + vis + ", order accepted " + rep.Accepted + " (" + rep.Reason + ")");
            });

            Run("A-F21", () =>
            {
                var des = new Designator_PaintGraffitiMark();
                Find.WindowStack.Windows.OfType<FloatMenu>().ToList().ForEach(w => w.Close(false));
                des.ProcessInput(new Event());
                FloatMenu menu = Find.WindowStack.Windows.OfType<FloatMenu>().FirstOrDefault();
                if (menu == null) return "A-F21 ERROR no menu opened";
                var opts = (List<FloatMenuOption>)Get(menu, "options");
                // 0.3.6: any creed's glyph nobody here may paint (it skipped on every colony that held the tunneler creed)
                ThingDef none = DefDatabase<ThingDef>.AllDefs.Where(d => d.defName.StartsWith("RM_Graffiti_Glyph_")).OrderBy(d => d.defName)
                    .FirstOrDefault(d => Colonists.All(p => !GraffitiPool.PainterMayPaint(d, p)));
                string lab = none?.label;
                FloatMenuOption o = opts.FirstOrDefault(x => lab != null && x.Label.ToLower().StartsWith(lab.ToLower()));
                menu.Close(false);
                if (none == null) return "A-F21 SKIP every creed glyph has a hand here";
                return Line("A-F21", o != null && o.Disabled, none.defName + " (nobody's faith) offered as \"" + o?.Label + "\" disabled " + o?.Disabled);
            });

            Run("A-F22", () =>
            {
                FloatRange f1 = D("RM_Graffiti_Paste_Flyer").filth.disappearsInDays, f2 = D("RM_Graffiti_Paste_Wanted").filth.disappearsInDays;
                return Line("A-F22", f1.max <= 0f && f2.max <= 0f, "game timer on paste-ups " + f1 + " / " + f2);
            });

            Run("A-F23", () =>
            {
                IntVec3 c0 = WallRow(8, 1);
                IntVec3 rockAt = c0 + new IntVec3(4, 0, 1);
                Thing rock = null;
                for (int i = -1; i <= 1; i++)     // three cells of rock: a lone one is a stub, which the brush refuses
                {
                    Thing r = ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Granite"));
                    GenSpawn.Spawn(r, rockAt + new IntVec3(i, 0, 0), Map);
                    if (i == 0) rock = r;
                }
                Map.fogGrid.ClearAllFog();
                IntVec3 paint = rockAt + IntVec3.South;
                Filth_Mark m = Filth_Mark.MakeMark(paint, Map, D("RM_Graffiti_Tag_A"), a);
                if (m == null) return "A-F23 ERROR no mark on the rock face at " + paint;
                SmoothableWallUtility.SmoothWall(rock, a);
                return Line("A-F23", At(paint) != null, "mark on rock after smoothing: " + (At(paint) != null) + " (wall now " + rockAt.GetEdifice(Map)?.def.defName + ")");
            });

            Run("A-F24", () =>
            {
                IntVec3 c0 = WallRow(9, 10);
                Pawn raider = Member(e1);
                var marks = new List<Filth_Mark>();
                for (int i = 0; i < 3; i++) marks.Add(Filth_Mark.MakeMark(c0 + new IntVec3(1 + 3 * i, 0, 0), Map, D("RM_Graffiti_Tag_B"), raider));
                int before = (int)GetS(typeof(GraffitiSocial), "messagesSent");
                var ans = AccessTools.Method(typeof(GraffitiSocial), "Notify_Answered");
                foreach (Filth_Mark m in marks.Where(x => x != null)) ans.Invoke(null, new object[] { m, b, false, false, true });
                int sent = (int)GetS(typeof(GraffitiSocial), "messagesSent") - before;
                foreach (Filth_Mark m in marks.Where(x => x != null && !x.Destroyed)) m.Destroy();
                return Line("A-F24", sent <= 1, "messages for " + marks.Count(x => x != null) + " enemy marks scrubbed as chores: " + sent);
            });

            Run("A-F25", () =>
            {
                IntVec3 c0 = WallRow(10, 4);
                IntVec3 c = c0 + new IntVec3(2, 0, 0);
                for (int i = 0; i < 5; i++) Filth_Mark.MakeMark(c, Map, D("RM_Graffiti_TallyMarks"), a);
                int thick = At(c)?.thickness ?? 0;
                Filth_Mark sixth = Filth_Mark.MakeMark(c, Map, D("RM_Graffiti_TallyMarks"), b, ordered: true);
                return Line("A-F25", sixth != null && At(c)?.maker == b, "five coats (" + thick + "), a sixth by " + b.LabelShort + ": " + (sixth != null ? "painted, maker now " + At(c)?.maker?.LabelShort : "refused"));
            });

            Run("A-F26", () =>
            {
                IntVec3 c0 = WallRow(11, 4, "", true);
                IntVec3 c = c0 + new IntVec3(2, 0, 0);
                Filth_Mark m = Filth_Mark.MakeMark(c, Map, D("RM_Graffiti_Tag_A"), a);
                ModExtension_Graffiti ext = m.def.GetModExtension<ModExtension_Graffiti>();
                float indoor = RM_GraffitiKernel.WeatherDays(ext.form, m.hasCraft ? m.craft : RM_GraffitiKernel.Normal, false, m.thingIDNumber);
                m.placedTick = Find.TickManager.TicksGame - (int)(0.62f * indoor * GenDate.TicksPerDay);
                int under = m.WeatherStepNow(out float f0);
                Map.roofGrid.SetRoof(c, null);
                int open = m.WeatherStepNow(out float f1);
                return Line("A-F26", open <= under + 1 && f1 < 0.5f, "0.62 of its indoor life: step " + under + " (fade " + f0.ToString("0.00") + ") roofed, step " + open + " (fade " + f1.ToString("0.00") + ") the moment the roof is off");
            });

            Run("A-F27", () =>
            {
                float s1 = D("RM_Graffiti_IdeoSigil").GetStatValueAbstract(StatDefOf.Cleanliness), s2 = D("RM_Graffiti_Piece").GetStatValueAbstract(StatDefOf.Cleanliness), s3 = D("RM_Graffiti_Vandal").GetStatValueAbstract(StatDefOf.Cleanliness);
                return Line("A-F27", s1 == 0f && s2 == 0f && s3 < 0f, "Cleanliness: sigil " + s1 + ", piece " + s2 + ", vandal scrawl " + s3);
            });

            Run("A-F28", () =>
            {
                IntVec3 c0 = WallRow(12, 14);
                Pawn p = Colonists.Last();
                IntVec3 stand = c0 + new IntVec3(6, 0, -3);
                p.jobs.StopAll();
                p.Position = stand;
                p.Notify_Teleported();
                var area = new Area_Allowed(Map.areaManager, "fixproof");
                Map.areaManager.AllAreas.Add(area);
                foreach (IntVec3 c in CellRect.CenteredOn(stand, 2)) area[c] = true;     // stops two cells short of the paint row
                Area had = p.playerSettings.AreaRestrictionInPawnCurrentMap;
                p.playerSettings.AreaRestrictionInPawnCurrentMap = area;
                bool found; IntVec3 cell;
                try { found = GraffitiJobUtility.TryFindWallMarkCell(p, out cell); }
                finally { p.playerSettings.AreaRestrictionInPawnCurrentMap = had; area.Delete(); }
                return Line("A-F28", !found || area[cell], p.LabelShort + " kept to an area two cells short of the wall: recreation cell " + (found ? cell.ToString() : "none"));
            });

            return string.Join("\n", o);
        }

        /// <summary>The walk save's fix pass wall at z 240 (tools/walk_scene.sh): a bed against a tag (62), a chunk on a piece (66), tags on straw
        /// matting (68, 69) and marsh (70), a smoothed rock face with its tag (74..78), luminous sigils (81, 84, 87) and stencil runs (89, 91).</summary>
        public static string WalkWall(string args)
        {
            Pawn a = Colonists.OrderByDescending(p => p.skills?.GetSkill(SkillDefOf.Artistic)?.Level ?? 0).First();
            RM_GraffitiV020Proof.Wall("60,240,13,BlocksGranite");
            RM_GraffitiV020Proof.Wall("80,240,13,BlocksGranite");
            var o = new List<string>();
            Filth_Mark.MakeMark(new IntVec3(62, 0, 239), Map, D("RM_Graffiti_Tag_A"), a);
            Thing bed = ThingMaker.MakeThing(ThingDefOf.Bed, ThingDefOf.WoodLog); bed.SetFaction(Faction.OfPlayer);
            GenSpawn.Spawn(bed, new IntVec3(62, 0, 239), Map, Rot4.South);
            Filth_Mark.MakeMark(new IntVec3(66, 0, 239), Map, D("RM_Graffiti_Piece"), a);
            GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.ChunkSlagSteel), new IntVec3(66, 0, 239), Map);
            foreach (int x in new[] { 68, 69 }) Map.terrainGrid.SetTerrain(new IntVec3(x, 0, 239), DefDatabase<TerrainDef>.GetNamed("StrawMatting"));
            Map.terrainGrid.SetTerrain(new IntVec3(70, 0, 239), DefDatabase<TerrainDef>.GetNamed("Marsh"));
            foreach (int x in new[] { 68, 69, 70 }) Filth_Mark.MakeMark(new IntVec3(x, 0, 239), Map, D("RM_Graffiti_TallyMarks"), a);
            Thing mid = null;
            for (int x = 74; x <= 78; x++) { Thing r = ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Granite")); GenSpawn.Spawn(r, new IntVec3(x, 0, 240), Map); if (x == 76) mid = r; }
            Map.fogGrid.ClearAllFog();
            Filth_Mark.MakeMark(new IntVec3(76, 0, 239), Map, D("RM_Graffiti_Tag_B"), a);
            SmoothableWallUtility.SmoothWall(mid, a);
            Filth_Mark.MakeMark(new IntVec3(81, 0, 239), Map, D("RM_Graffiti_IdeoSigil"), a, luminous: true);
            Filth_Mark.MakeMark(new IntVec3(84, 0, 239), Map, D("RM_Graffiti_IdeoSigil_DripFrame"), a, luminous: true);
            Filth_Mark.MakeMark(new IntVec3(87, 0, 239), Map, D("RM_Graffiti_IdeoSigil_StencilBox"), a, luminous: true);
            Filth_Mark.MakeMark(new IntVec3(89, 0, 239), Map, D("RM_Graffiti_IdeoSigil_StencilBox"), a);
            Filth_Mark.MakeMark(new IntVec3(91, 0, 239), Map, D("RM_Graffiti_IdeoSigil_StencilBox"), a);
            foreach (int x in new[] { 62, 66, 68, 69, 70, 76, 81, 84, 87, 89, 91 })
            {
                Filth_Mark m = At(new IntVec3(x, 0, 239));
                o.Add(x + ":" + (m == null ? "none" : m.def.defName.Replace("RM_Graffiti_", "") + "/look" + Get(m, "variant") + (m.Luminous ? "/lum" : "")));
            }
            return "WALKWALL by " + a.LabelShort + " | " + string.Join(" ", o);
        }

        // ── ticked: A-F2 unforced orders, A-F15 a slave's spree ──
        private static IntVec3 ordersAt, spreeWall;
        private static Pawn slave;
        private static int slaveMarksBefore;

        public static string Setup(string args)
        {
            var o = new List<string>();
            ordersAt = WallRow(13, 10);
            o.Add(RM_GraffitiV020Proof.Orders(ordersAt.x + 2 + "," + ordersAt.z + ";2;any;plain;3"));
            WorkTypeDef art = DefDatabase<WorkTypeDef>.GetNamed("Art");
            Find.PlaySettings.useWorkPriorities = true;     // 0.2.2: without manual priorities Art 1 reads 3 and waits behind the hauling
            // as a player who wants the wall painted sets it: Art first for whoever can do it (nobody is handed the job)
            foreach (Pawn p in Colonists) if (!p.WorkTypeIsDisabled(art)) { p.workSettings.EnableAndInitialize(); p.workSettings.SetPriority(art, 1); }
            o.Add("art hands: " + string.Join(" ", Colonists.Select(p => p.LabelShort + "=" + (p.WorkTypeIsDisabled(art) ? "off" : p.workSettings.GetPriority(art).ToString()))));
            RM_GraffitiV020Proof.Wall("170,200,20");          // far from the other probes: a spree paints whatever wall is near
            spreeWall = new IntVec3(170, 0, 199);
            Faction e1 = Enemies.First();
            slave = PawnGenerator.GeneratePawn(e1.def.basicMemberKind ?? PawnKindDefOf.Villager, e1);
            GenSpawn.Spawn(slave, spreeWall + new IntVec3(5, 0, -1), Map);
            slave.guest.SetGuestStatus(Faction.OfPlayer, GuestStatus.Slave);
            slave.equipment?.DestroyAllEquipment();
            bool started = slave.mindState.mentalStateHandler.TryStartMentalState(DefDatabase<MentalStateDef>.GetNamed("RM_GraffitiPaintingSpreeState"), forceWake: true);
            slaveMarksBefore = Map.listerThings.AllThings.OfType<Filth_Mark>().Count(m => m.maker == slave);
            o.Add("slave " + slave.LabelShort + " joy need " + (slave.needs?.joy != null) + ", spree started " + started);
            return string.Join("\n", o);
        }

        public static string Check(string args)
        {
            var o = new List<string>();
            int painted = 0;
            for (int i = 0; i < 2; i++) if (At(ordersAt + new IntVec3(2 + 3 * i, 0, 0)) != null) painted++;
            int waiting = Map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere).Count(d => d.target.Cell.z == ordersAt.z);
            o.Add(Line("A-F2", painted == 2, "two orders nobody forced: painted " + painted + ", still waiting " + waiting));
            int made = Map.listerThings.AllThings.OfType<Filth_Mark>().Count(m => m.maker == slave) - slaveMarksBefore;
            o.Add(Line("A-F15", made > 0, "a slave on a spree painted " + made + " marks (in state " + slave?.MentalStateDef?.defName + ")"));
            return string.Join("\n", o);
        }

        // ── save and load: A-F13 a memorial ordered for the dead, A-F16 a mark on a stub ──
        public static string SetupLoad(string args)
        {
            var o = new List<string>();
            IntVec3 c0 = WallRow(15, 6);
            Pawn dead = PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, Faction.OfPlayer);
            GenSpawn.Spawn(dead, c0 + new IntVec3(3, 0, -3), Map);
            dead.Kill(null);
            var des = new Designator_PaintGraffitiMark();
            AccessTools.Field(typeof(Designator_PaintGraffitiMark), "chosenMark").SetValue(des, RMGraffitiDefOf.RM_Graffiti_Memorial);
            AccessTools.Field(typeof(Designator_PaintGraffitiMark), "chosenSubject").SetValue(des, dead);
            IntVec3 c = c0 + new IntVec3(2, 0, 0);
            AcceptanceReport rep = des.CanDesignateCell(c);
            if (rep.Accepted) des.DesignateSingleCell(c);
            var subs = (Dictionary<IntVec3, Pawn>)Get(MapComponent_GraffitiOrders.For(Map), "subjects");
            o.Add("memorial order for dead " + dead.LabelShort + " at " + c + ": accepted " + rep.Accepted + ", subject " + (subs.TryGetValue(c, out Pawn s) ? s?.LabelShort : "-"));
            // a two-cell wall at (60,245),(61,245); a lure-like mark on (61,244); the first wall cell taken down
            CellRect r = new CellRect(58, 241, 6, 6);
            foreach (IntVec3 x in r) { foreach (Thing t in x.GetThingList(Map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy(); Map.terrainGrid.SetTerrain(x, TerrainDefOf.Concrete); Map.areaManager.Home[x] = true; }
            foreach (int x in new[] { 60, 61 }) { Thing w = ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel); w.SetFaction(Faction.OfPlayer); GenSpawn.Spawn(w, new IntVec3(x, 0, 245), Map); }
            Map.fogGrid.ClearAllFog();
            Filth_Mark m = Filth_Mark.MakeMark(new IntVec3(61, 0, 244), Map, D("RM_Graffiti_Tag_A"), Colonists[0]);
            new IntVec3(60, 0, 245).GetEdifice(Map)?.Destroy();
            o.Add("stub mark placed " + (m != null) + ", standing " + (At(new IntVec3(61, 0, 244)) != null));
            return string.Join("\n", o);
        }

        public static string AfterLoad(string args)
        {
            var o = new List<string>();
            IntVec3 c = new IntVec3(42, 0, 150 + 6 * 15 - 1);
            var subs = (Dictionary<IntVec3, Pawn>)Get(MapComponent_GraffitiOrders.For(Map), "subjects");
            Pawn s = subs.TryGetValue(c, out Pawn p) ? p : null;
            o.Add(Line("A-F13", s != null, "after a load the memorial order's subject is " + (s?.LabelShort ?? "null")));
            o.Add(Line("A-F16", At(new IntVec3(61, 0, 244)) != null, "after a load the mark on the stub stands: " + (At(new IntVec3(61, 0, 244)) != null)));
            return string.Join("\n", o);
        }

        // ── A-F20 mid-job: switching painting off stops the brush in hand ──
        private static IntVec3 switchCell;
        private static bool paintingBefore = true;

        public static string SwitchSetup(string args)
        {
            IntVec3 c0 = WallRow(16, 6);
            switchCell = c0 + new IntVec3(2, 0, 0);
            string ord = RM_GraffitiV020Proof.Orders(switchCell.x + "," + switchCell.z + ";1;RM_Graffiti_Piece;plain");
            string work = RM_GraffitiV020Proof.Work(switchCell.x + "," + switchCell.z + ",1,1");
            paintingBefore = RM_GraffitiSettings.paintingEnabled;
            RM_GraffitiSettings.paintingEnabled = false;     // restore-check: ok it stays off while the painter walks; SwitchCheck, the script's next step, puts the prior value back in its finally; no file is written
            return ord + "\n" + work + "\npainting switched off";
        }

        /// <summary>SwitchWalk: the painter is put on the order's job while far from it, then painting is switched off on the way;
        /// read SwitchCheck ~120 ticks later (too soon to arrive). Unlike SwitchSetup it does not wait on the pawn's own schedule.</summary>
        public static string SwitchWalk(string args)
        {
            IntVec3 c0 = WallRow(16, 6);
            switchCell = c0 + new IntVec3(2, 0, 0);
            string ord = RM_GraffitiV020Proof.Orders(switchCell.x + "," + switchCell.z + ";1;RM_Graffiti_Piece;plain");
            WorkGiverDef wgDef = DefDatabase<WorkGiverDef>.AllDefs.First(d => d.giverClass == typeof(WorkGiver_PaintGraffitiDesignated));
            var wg = (WorkGiver_PaintGraffitiDesignated)wgDef.Worker;
            Pawn p = Colonists.FirstOrDefault(x => wg.HasJobOnCell(x, switchCell, true));
            if (p == null) return ord + "\nREFUSED no colonist can take the order";
            Job job = wg.JobOnCell(p, switchCell, true);
            if (job == null) return ord + "\nREFUSED no job for " + p.LabelShort;
            job.workGiverDef = wgDef;
            job.playerForced = true;
            p.jobs.StartJob(job, JobCondition.InterruptForced);
            int dist = p.Position.DistanceToSquared(switchCell);
            paintingBefore = RM_GraffitiSettings.paintingEnabled;
            RM_GraffitiSettings.paintingEnabled = false;     // restore-check: ok it stays off while the painter walks; SwitchCheck, the script's next step, puts the prior value back in its finally; no file is written
            return ord + "\nstarted " + p.CurJobDef?.defName + " on " + p.LabelShort + " distSq " + dist + "\npainting switched off";
        }

        public static string SwitchCheck(string args)
        {
            try
            {
                Pawn still = Colonists.FirstOrDefault(p => p.CurJobDef == RMGraffitiDefOf.RM_PaintGraffitiJob && p.CurJob.targetA.Cell == switchCell);
                return Line("A-F20b", At(switchCell) == null && still == null, "a piece ordered, then painting switched off as the painter set out: painted " + (At(switchCell) != null)
                    + ", still at it " + (still?.LabelShort ?? "nobody"));
            }
            finally
            {
                RM_GraffitiSettings.paintingEnabled = paintingBefore;
            }
        }
    }
}
