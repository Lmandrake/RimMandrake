// JawaBenchRaidTools.cs - the raid catalogue, the raid trace and the screen-cell map.
//
// Item RIMMANDRAKE_BUILD_RICH_RAID_TOOLS_INTO_THE_BRIDGE (the owner, 2026-12-17: "Make it a rich capability: what faction,
// what strength, etc... List the kinds of raids available and allow selection"). Boundary page:
// design/specs/2026-12-17-bridge-raid-tools/boundary.md.
//
//  - jawa/raid_catalog (READ ONLY): what the world can raid with now - hostile factions and their point floors, every
//    RaidStrategyDef with CanUseWith, every PawnsArrivalModeDef with its strategy pairs, and the raid kinds that
//    jawa/fire_raid takes (each with the defs it needs and whether they are loaded).
//  - jawa/raid_trace: a Harmony prefix/postfix on IncidentWorker_Raid.TryGenerateRaidInfo. Each generated raid group is
//    one record: faction, strategy, arrival mode, points before and after AdjustedRaidPoints, spawn centre, pawn count,
//    first target cell (the first job target any raider takes) and ticks to arrive (the first raider spawned). The
//    infestation and mech-cluster workers do not call TryGenerateRaidInfo, so they are NOT traced; the trace says so.
//  - jawa/screen_cells (READ ONLY): the screen-pixel mapping of map cells, for capture_overlay.py.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchRaidTrace
    {
        internal const string HarmonyId = "mandrake.jawabench.raidtrace";
        internal const int Cap = 256;   // our own rule: a ring this size holds a long session of raids; older rows are cut and counted

        internal sealed class Row
        {
            public int Seq, Tick, PawnCount, ArriveTick = -1, TargetX = int.MinValue, TargetZ = int.MinValue;
            public string Worker, Incident, Faction, Strategy, Arrival, Result;
            public float PointsIn, PointsOut;
            public int SpawnX = int.MinValue, SpawnZ = int.MinValue;
            public HashSet<Pawn> Pawns = new HashSet<Pawn>();
        }

        internal static bool Installed, Armed;
        internal static string InstallError;
        internal static int NextSeq = 1, Cut;
        internal static readonly List<Row> Rows = new List<Row>();
        [ThreadStatic] static Stack<Row> open;

        internal static string Install()
        {
            if (Installed) return null;
            try
            {
                var h = new Harmony(HarmonyId);
                var gen = AccessTools.Method(typeof(IncidentWorker_Raid), nameof(IncidentWorker_Raid.TryGenerateRaidInfo));
                if (gen == null) return "IncidentWorker_Raid.TryGenerateRaidInfo not found";
                h.Patch(gen, prefix: M(nameof(GenPre)), postfix: M(nameof(GenPost)));
                var adj = AccessTools.Method(typeof(IncidentWorker_Raid), nameof(IncidentWorker_Raid.AdjustedRaidPoints));
                if (adj != null) h.Patch(adj, postfix: M(nameof(AdjPost)));
                var start = AccessTools.Method(typeof(Pawn_JobTracker), nameof(Pawn_JobTracker.StartJob));
                if (start != null) h.Patch(start, postfix: M(nameof(StartJobPost)));
                var spawn = AccessTools.Method(typeof(Pawn), nameof(Pawn.SpawnSetup));
                if (spawn != null) h.Patch(spawn, postfix: M(nameof(SpawnPost)));
                Installed = true;
                return null;
            }
            catch (Exception e) { InstallError = e.GetType().Name + ": " + e.Message; return InstallError; }
        }

        static HarmonyMethod M(string n) => new HarmonyMethod(typeof(JawaBenchRaidTrace).GetMethod(n, BindingFlags.Static | BindingFlags.NonPublic));

        internal static int Faults, Orphans, Skipped;
        static void Fault(Exception e) { Faults++; InstallError = "hook fault: " + e.GetType().Name + ": " + e.Message; }

        // __state carries the row from the prefix to its postfix (reentrancy: a nested raid generation gets its own row);
        // the open stack only lets AdjPost find the innermost row on the main thread.
        static void GenPre(IncidentWorker_Raid __instance, IncidentParms parms, out Row __state)
        {
            __state = null;
            if (!Armed || !UnityData.IsInMainThread) return;
            try
            {
                var r = new Row
                {
                    Seq = NextSeq++, Tick = Find.TickManager != null ? Find.TickManager.TicksGame : -1,
                    Worker = __instance.GetType().Name, Incident = __instance.def != null ? __instance.def.defName : null,
                    PointsIn = parms != null ? parms.points : -1f,
                };
                if (open == null) open = new Stack<Row>();
                open.Push(r);
                __state = r;
            }
            catch (Exception e) { Fault(e); }
        }

        static void AdjPost(float __result, bool __runOriginal)
        {
            if (!__runOriginal || !Armed || !UnityData.IsInMainThread) return;
            try { if (open != null && open.Count > 0) open.Peek().PointsOut = __result; }
            catch (Exception e) { Fault(e); }
        }

        static void GenPost(bool __result, IncidentParms parms, List<Pawn> pawns, Row __state, bool __runOriginal)
        {
            if (!UnityData.IsInMainThread) return;
            try
            {
                if (__state == null) { if (Armed) Orphans++; return; }   // armed between prefix and postfix: an orphan, counted
                if (open != null && open.Count > 0 && open.Peek() == __state) open.Pop();
                if (!__runOriginal) { Skipped++; return; }
                var r = __state;
                r.Result = __result ? "generated" : "refused";
                if (parms != null)
                {
                    r.Faction = parms.faction != null ? parms.faction.def.defName : null;
                    r.Strategy = parms.raidStrategy != null ? parms.raidStrategy.defName : null;
                    r.Arrival = parms.raidArrivalMode != null ? parms.raidArrivalMode.defName : null;
                    if (parms.spawnCenter.IsValid) { r.SpawnX = parms.spawnCenter.x; r.SpawnZ = parms.spawnCenter.z; }
                    if (r.PointsOut == 0f) r.PointsOut = parms.points;
                }
                if (pawns != null)
                {
                    r.PawnCount = pawns.Count;
                    foreach (var p in pawns) if (p != null) { r.Pawns.Add(p); if (p.Spawned && r.ArriveTick < 0) r.ArriveTick = r.Tick; }
                }
                Rows.Add(r);
                while (Rows.Count > Cap) { Rows.RemoveAt(0); Cut++; }
            }
            catch (Exception e) { Fault(e); }
        }

        static Row RowOf(Pawn p)
        {
            for (int i = Rows.Count - 1; i >= 0; i--) if (Rows[i].Pawns.Contains(p)) return Rows[i];
            return null;
        }

        static void SpawnPost(Pawn __instance, bool __runOriginal)
        {
            if (!__runOriginal || !Armed || Rows.Count == 0 || !UnityData.IsInMainThread) return;
            try
            {
                var r = RowOf(__instance);
                if (r != null && r.ArriveTick < 0 && Find.TickManager != null) r.ArriveTick = Find.TickManager.TicksGame;
            }
            catch (Exception e) { Fault(e); }
        }

        static void StartJobPost(Pawn_JobTracker __instance, Job newJob, bool __runOriginal)
        {
            if (!__runOriginal || !Armed || Rows.Count == 0 || newJob == null || !UnityData.IsInMainThread) return;
            try
            {
                var pawn = Traverse.Create(__instance).Field("pawn").GetValue<Pawn>();
                if (pawn == null) return;
                var r = RowOf(pawn);
                if (r == null || r.TargetX != int.MinValue) return;
                var t = newJob.targetA;
                if (!t.IsValid) return;
                var c = t.Cell;
                if (!c.IsValid) return;
                r.TargetX = c.x; r.TargetZ = c.z;
            }
            catch (Exception e) { Fault(e); }
        }

        internal static object Json(Row r) => new
        {
            seq = r.Seq, tick = r.Tick, worker = r.Worker, incident = r.Incident, result = r.Result,
            faction = r.Faction, strategy = r.Strategy, arrivalMode = r.Arrival,
            pointsBeforeFactor = r.PointsIn, pointsAfterFactor = r.PointsOut, pawnCount = r.PawnCount,
            spawnCell = r.SpawnX == int.MinValue ? null : (object)new { x = r.SpawnX, z = r.SpawnZ },
            firstTargetCell = r.TargetX == int.MinValue ? null : (object)new { x = r.TargetX, z = r.TargetZ },
            arriveTick = r.ArriveTick, ticksToArrive = r.ArriveTick < 0 ? (int?)null : r.ArriveTick - r.Tick,
            pawnsSpawnedNow = r.Pawns.Count(p => p != null && p.Spawned),
        };

        internal static List<object> Since(int since) => Rows.Where(r => r.Seq > since).Select(Json).ToList();
    }

    public sealed partial class JawaBenchTerrainTools
    {
        // The raid kinds jawa/fire_raid takes. Each maps to an incident and, for the strategy kinds, a RaidStrategyDef.
        // The defNames were read from the 1.6 defs (Core, Royalty, Anomaly); a def that is not loaded reads absent.
        internal static readonly string[][] RaidKinds =
        {
            new[] { "raid", "RaidEnemy", "" },
            new[] { "siege", "RaidEnemy", "Siege" },
            new[] { "sapper", "RaidEnemy", "ImmediateAttackSappers" },
            new[] { "breach", "RaidEnemy", "ImmediateAttackBreaching" },
            new[] { "smart", "RaidEnemy", "ImmediateAttackSmart" },
            new[] { "stage", "RaidEnemy", "StageThenAttack" },
            new[] { "infestation", "Infestation", "" },
            new[] { "mechcluster", "MechCluster", "" },
            new[] { "shamblers", "ShamblerAssault", "" },
            new[] { "psychicritualsiege", "PsychicRitualSiege", "" },
        };

        internal static string[] RaidKindRow(string kind)
        {
            string k = (kind ?? "raid").Trim().ToLowerInvariant();
            if (k == "") k = "raid";
            foreach (var r in RaidKinds) if (r[0] == k) return r;
            return null;
        }

        [Tool(
            "jawa/raid_catalog",
            Description =
                "READ ONLY. What the current map can be raided with NOW, so a caller can choose before jawa/fire_raid. " +
                "factions[]: every non-player faction with def, name, relation, hostile, defeated, canStageAttacks, " +
                "canRaidNow (IncidentWorker_RaidEnemy.FactionCanBeGroupSource at the given points, under a pushed Rand state so no draw moves the game), " +
                "minPoints (FactionDef.MinPointsToGeneratePawnGroup for Combat) and earliestRaidDays. " +
                "strategies[]: every RaidStrategyDef with canUseWith (Worker.CanUseWith at these points with the named or first raid-capable faction), " +
                "minimumPoints, minPawns and its arrival modes. arrivalModes[]: every PawnsArrivalModeDef with canUseWith, canUseOnMap, walkIn, " +
                "minTechLevel and pointsFactor at these points. kinds[]: the raid kinds jawa/fire_raid accepts (kind=) with the incident and " +
                "strategy each needs and whether they are loaded. Refuses with no current map.",
            ResultDescription =
                "success, points, probeFaction, factions[], strategies[], arrivalModes[], kinds[] {kind, incident, strategy, loaded, traced}, ticksGame.")]
        public static async Task<object> RaidCatalog(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Threat points to judge at. -1: the storyteller's current ThreatBig default.")] float points = -1f,
            [ToolParameter(Description = "FactionDef to judge strategies and arrival modes with. Empty: the first faction that can raid now.")] string faction = null)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string err; var map = MapOrNull(out err);
                if (map == null) return Fail(err);
                IncidentParms parms;
                try { parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map); }
                catch (Exception e) { return Fail("DefaultParmsNow threw: " + e.Message); }
                if (points > 0f) parms.points = points;
                var raidWorker = IncidentDefOf.RaidEnemy.Worker as IncidentWorker_RaidEnemy;
                var combat = PawnGroupKindDefOf.Combat;
                var factions = new List<object>();
                Faction probe = null;
                if (!string.IsNullOrEmpty(faction))
                {
                    var fd = DefDatabase<FactionDef>.GetNamedSilentFail(faction.Trim());
                    if (fd == null) return Fail("No FactionDef '" + faction + "'.", DefSuggestions<FactionDef>(faction));
                    probe = Find.FactionManager.FirstFactionOfDef(fd);
                    if (probe == null) return Fail("FactionDef '" + faction + "' exists but no such faction is in this world.");
                }
                Rand.PushState();
                try
                {
                    foreach (var f in Find.FactionManager.AllFactionsListForReading)
                    {
                        if (f == null || f.IsPlayer) continue;
                        bool can = false; string why = null; float minPts = -1f;
                        try { can = raidWorker != null && raidWorker.FactionCanBeGroupSource(f, parms); } catch (Exception e) { why = "FactionCanBeGroupSource threw: " + e.Message; }
                        try { if (!f.def.pawnGroupMakers.NullOrEmpty()) minPts = f.def.MinPointsToGeneratePawnGroup(combat); } catch (Exception e) { why = (why ?? "") + " MinPoints threw: " + e.Message; }
                        if (can && probe == null) probe = f;
                        factions.Add(new
                        {
                            def = f.def.defName, name = f.Name, relation = f.PlayerRelationKind.ToString(), hostile = f.HostileTo(Faction.OfPlayer),
                            defeated = f.defeated, hidden = f.Hidden, canStageAttacks = f.def.canStageAttacks, canRaidNow = can,
                            minPoints = minPts, earliestRaidDays = f.def.earliestRaidDays, why,
                        });
                    }
                    var oldF = parms.faction; parms.faction = probe;
                    var strategies = new List<object>();
                    foreach (var s in DefDatabase<RaidStrategyDef>.AllDefsListForReading)
                    {
                        bool? use = null; float? minP = null; string why = null;
                        try { if (probe != null) use = s.Worker.CanUseWith(parms, combat); } catch (Exception e) { why = "CanUseWith threw: " + e.Message; }
                        try { if (probe != null) minP = s.Worker.MinimumPoints(probe, combat); } catch (Exception e) { why = (why ?? "") + " MinimumPoints threw: " + e.Message; }
                        strategies.Add(new
                        {
                            def = s.defName, canUseWith = use, minimumPoints = minP, minPawns = s.minPawns,
                            pointsFactor = s.pointsFactorCurve != null ? (float?)s.pointsFactorCurve.Evaluate(parms.points) : null,
                            arriveModes = s.arriveModes != null ? s.arriveModes.Select(a => a.defName).ToList() : new List<string>(), why,
                        });
                    }
                    var modes = new List<object>();
                    foreach (var a in DefDatabase<PawnsArrivalModeDef>.AllDefsListForReading)
                    {
                        bool? use = null, onMap = null; string why = null;
                        try { if (probe != null) use = a.Worker.CanUseWith(parms); } catch (Exception e) { why = "CanUseWith threw: " + e.Message; }
                        try { onMap = a.Worker.CanUseOnMap(map); } catch (Exception e) { why = (why ?? "") + " CanUseOnMap threw: " + e.Message; }
                        modes.Add(new
                        {
                            def = a.defName, canUseWith = use, canUseOnMap = onMap, walkIn = a.walkIn, minTechLevel = a.minTechLevel.ToString(),
                            pointsFactor = a.pointsFactorCurve != null ? (float?)a.pointsFactorCurve.Evaluate(parms.points) : null,
                            strategies = DefDatabase<RaidStrategyDef>.AllDefsListForReading.Where(s => s.arriveModes != null && s.arriveModes.Contains(a)).Select(s => s.defName).ToList(),
                            why,
                        });
                    }
                    parms.faction = oldF;
                    var kinds = RaidKinds.Select(k =>
                    {
                        var idef = DefDatabase<IncidentDef>.GetNamedSilentFail(k[1]);
                        var sdef = k[2] == "" ? null : DefDatabase<RaidStrategyDef>.GetNamedSilentFail(k[2]);
                        bool loaded = idef != null && (k[2] == "" || sdef != null);
                        return (object)new
                        {
                            kind = k[0], incident = k[1], strategy = k[2] == "" ? null : k[2], loaded,
                            traced = idef != null && idef.Worker is IncidentWorker_Raid,
                        };
                    }).ToList();
                    return (object)new
                    {
                        success = true, points = parms.points, probeFaction = probe != null ? probe.def.defName : null,
                        factions, strategies, arrivalModes = modes, kinds,
                        note = probe == null ? "No faction can raid this map now; canUseWith reads null (unmeasured), not false." : null,
                        ticksGame = TicksGameSafe(),
                    };
                }
                finally { Rand.PopState(); }
            }, cancellationToken);
        }

        [Tool(
            "jawa/raid_trace",
            Description =
                "Record every raid group the game generates: a Harmony prefix/postfix on IncidentWorker_Raid.TryGenerateRaidInfo " +
                "(storyteller raids, jawa/fire_raid, shambler and psychic-ritual sieges alike). action=arm installs the hooks once and starts " +
                "recording; action=read since=<seq> returns the rows after that sequence number; action=status the counts; action=off stops " +
                "recording (the hooks stay, inert). Each row: faction, strategy, arrival mode, points before and after AdjustedRaidPoints, " +
                "spawn cell, pawn count, the first job target cell any raider took, and ticks to arrive (the first raider spawned). " +
                "REFUSES nothing it sees, but does NOT see infestation or mech-cluster incidents: their workers never call TryGenerateRaidInfo. " +
                "Arm is refused in CAMPAIGN. Rows past 256 are cut, oldest first, and counted.",
            ResultDescription = "success, state (off|armed), installed, rows[] (read), lastSeq, cut, faults, orphans, skipped, hookError, ticksGame.")]
        public static async Task<object> RaidTraceTool(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "'arm', 'read' (default), 'status' or 'off'.")] string action = "read",
            [ToolParameter(Description = "read: return rows with seq greater than this.")] int since = 0)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string a = (action ?? "read").Trim().ToLowerInvariant();
                if (a == "arm")
                {
                    string why = JawaBenchRaidTrace.Install();
                    if (why != null) return Fail("COULD_NOT_LOOK: the raid hooks did not install: " + why);
                    JawaBenchRaidTrace.Armed = true;
                }
                else if (a == "off") JawaBenchRaidTrace.Armed = false;
                else if (a != "read" && a != "status") return Fail("BAD_ARGS: action is arm, read, status or off.");
                return (object)new
                {
                    success = true, state = JawaBenchRaidTrace.Armed ? "armed" : "off", installed = JawaBenchRaidTrace.Installed,
                    rows = a == "read" ? JawaBenchRaidTrace.Since(since) : null,
                    lastSeq = JawaBenchRaidTrace.NextSeq - 1, cut = JawaBenchRaidTrace.Cut,
                    faults = JawaBenchRaidTrace.Faults, orphans = JawaBenchRaidTrace.Orphans, skipped = JawaBenchRaidTrace.Skipped, hookError = JawaBenchRaidTrace.InstallError,
                    note = JawaBenchRaidTrace.Installed ? null : "Not armed yet: no raid has been recorded. Call action=arm before the raid.",
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        [Tool(
            "jawa/screen_cells",
            Description =
                "READ ONLY. The screen-pixel mapping of the current map view, for drawing labels on a screenshot (capture_overlay.py). " +
                "screen{w,h} is Screen.width/height in real pixels; cellPx is one cell's side in real pixels (UI.CurUICellSize * Prefs.UIScale); " +
                "origin{x,z,sx,sy} is the bottom-left corner of cell (view.minX, view.minZ) in top-left-origin real pixels; " +
                "view{minX,maxX,minZ,maxZ} is CameraDriver.CurrentViewRect. things[] lists up to `max` things in view (pawns first), " +
                "each with the pixel of its cell's centre. Refuses with no current map or while the world view is open.",
            ResultDescription = "success, screen{w,h}, uiScale, cellPx, origin{x,z,sx,sy}, view{minX,maxX,minZ,maxZ}, things[{id,def,label,x,z,sx,sy}], thingsCut, ticksGame.")]
        public static async Task<object> ScreenCells(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Most things listed. 0: none.")] int max = 200,
            [ToolParameter(Description = "true: pawns only.")] bool pawnsOnly = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string err; var map = MapOrNull(out err);
                if (map == null) return Fail(err);
                if (!WorldRendererUtility.DrawingMap) return Fail("The world view is open; the map is not being drawn.");
                float scale = Prefs.UIScale;
                var view = Find.CameraDriver.CurrentViewRect;
                float cellPx = UI.CurUICellSize() * scale;
                var o = new Vector3(view.minX, 0f, view.minZ).MapToUIPosition();
                float ox = o.x * scale, oy = o.y * scale;
                var things = new List<object>();
                int cut = 0;
                IEnumerable<Thing> pool = map.mapPawns.AllPawnsSpawned.Cast<Thing>();
                if (!pawnsOnly) pool = pool.Concat(map.listerThings.AllThings.Where(t => !(t is Pawn) && t.def.category != ThingCategory.Plant && t.def.category != ThingCategory.Filth && t.def.category != ThingCategory.Mote));
                foreach (var t in pool)
                {
                    if (t == null || !t.Spawned) continue;
                    var c = t.Position;
                    if (c.x < view.minX || c.x > view.maxX || c.z < view.minZ || c.z > view.maxZ) continue;
                    if (things.Count >= max) { cut++; continue; }
                    things.Add(new
                    {
                        id = t.ThingID, def = t.def.defName, label = t.LabelShortCap.ToString(), x = c.x, z = c.z,
                        sx = ox + (c.x - view.minX + 0.5f) * cellPx, sy = oy - (c.z - view.minZ + 0.5f) * cellPx,
                    });
                }
                return (object)new
                {
                    success = true, screen = new { w = Screen.width, h = Screen.height }, uiScale = scale, cellPx,
                    origin = new { x = view.minX, z = view.minZ, sx = ox, sy = oy },
                    view = new { minX = view.minX, maxX = view.maxX, minZ = view.minZ, maxZ = view.maxZ },
                    things, thingsCut = cut, ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }
    }
}
