// JawaBenchFireJournal.cs - jawa/fire_journal: who made each Fire. An instrument, not a test: any mod's scene can arm it.
//
// Why (Pyrelands 0.2.0 in-game visit 1, 2026-11-29): a control that held every Pyrelands fire switch off read 26, 49 and 21
// free-standing fires on a map nothing should have lit, and no read could name the igniter: a Fire carries no record of
// the call that made it. Armed, this journal records every Fire that spawns (not on load): tick, map, cell, size, the
// parent it is attached to, the instigator, and the managed call chain that spawned it, so the igniter names itself.
//
// RimSage-verified (decompiled 1.6): RimWorld/Fire.cs SpawnSetup(Map, bool respawningAfterLoad) is public override; every
// Fire comes into being through it, whatever made it (FireUtility.TryStartFireIn, TryAttachFire, GenSpawn of a
// ThingMaker Fire). Fire.fireSize public float; AttachableThing.parent public Thing.
//
// Cost: nothing until armed (the patch is installed on the first arm and its postfix returns at once while disarmed);
// armed, one StackTrace per Fire spawn, which a large burn makes thousands of: arm it for a window, not a session.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchFireJournal
    {
        internal sealed class Row
        {
            internal long Seq; internal int Tick; internal int Map; internal int X, Z; internal float Size;
            internal string Parent, Instigator; internal string[] Chain;
        }

        internal const int Capacity = 4000;
        private static readonly object Lock = new object();
        private static readonly LinkedList<Row> Rows = new LinkedList<Row>();
        private static long _seq;
        internal static long Overwritten;
        internal static bool Armed;
        internal static string Install = "not installed";

        internal static string EnsureInstalled()
        {
            if (Install == "installed") return null;
            try
            {
                MethodInfo m = AccessTools.Method(typeof(Fire), nameof(Fire.SpawnSetup), new[] { typeof(Map), typeof(bool) });
                if (m == null) return Install = "Fire.SpawnSetup(Map, bool) not found";
                new Harmony("mandrake.jawabench.firejournal").Patch(m,
                    postfix: new HarmonyMethod(typeof(JawaBenchFireJournal).GetMethod(nameof(Post), BindingFlags.Static | BindingFlags.NonPublic)));
                Install = "installed";
                return null;
            }
            catch (Exception e)
            {
                return Install = "failed: " + e.Message;
            }
        }

        private static void Post(Fire __instance, Map map, bool respawningAfterLoad, bool __runOriginal)
        {
            // a skipped original spawned no Fire: nothing to record
            if (!Armed || !__runOriginal || respawningAfterLoad || __instance == null) return;
            try
            {
                var frames = new StackTrace(1, false).GetFrames() ?? new StackFrame[0];
                var chain = new List<string>();
                foreach (StackFrame f in frames)
                {
                    MethodBase mb = f.GetMethod();
                    if (mb == null) continue;
                    string t = mb.DeclaringType != null ? mb.DeclaringType.FullName : "?";
                    string n = t + "." + mb.Name;
                    if (n.Contains("Harmony") || n.StartsWith("JawaBench") || n.Contains("DMD<")) continue;
                    chain.Add(n);
                    if (chain.Count >= 10) break;
                }
                Thing parent = (__instance as AttachableThing)?.parent;
                var r = new Row
                {
                    Tick = Find.TickManager != null ? Find.TickManager.TicksGame : -1, Map = map != null ? map.uniqueID : -1,
                    X = __instance.Position.x, Z = __instance.Position.z, Size = __instance.fireSize,
                    Parent = parent != null ? parent.def.defName + "#" + parent.thingIDNumber : null,
                    Instigator = __instance.instigator != null ? __instance.instigator.def.defName + "#" + __instance.instigator.thingIDNumber : null,
                    Chain = chain.ToArray()
                };
                lock (Lock)
                {
                    r.Seq = ++_seq;
                    Rows.AddLast(r);
                    while (Rows.Count > Capacity) { Rows.RemoveFirst(); Overwritten++; }
                }
            }
            catch (Exception)
            {
                // an instrument never breaks the game it watches: a row that could not be read is simply not written
            }
        }

        internal static List<Row> Snapshot(long sinceSeq)
        {
            lock (Lock) return Rows.Where(r => r.Seq > sinceSeq).ToList();
        }

        internal static void Clear()
        {
            lock (Lock) { Rows.Clear(); Overwritten = 0; }
        }

        internal static long LastSeq { get { lock (Lock) return _seq; } }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        // ================================================================ jawa/fire_journal
        [Tool(
            "jawa/fire_journal",
            Description =
                "Who made each Fire. action=arm installs (once) a postfix on Fire.SpawnSetup and records every Fire that " +
                "spawns from then on (never one restored by a load): tick, map, cell, size, the parent it is attached to, " +
                "the instigator and the managed call chain that spawned it (Harmony and JawaBench frames left out). " +
                "action=disarm stops recording; action=read returns rows with seq > sinceSeq (newest `limit` kept); " +
                "action=clear empties the journal. A ring of 4000 rows; overwritten counts the rows lost.",
            ResultDescription = "success, action, armed, install, lastSeq, overwritten, rows[] (seq, tick, map, x, z, size, parent, instigator, chain[]), byCaller{}.")]
        public static async Task<object> FireJournal(
            IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "arm | disarm | read | clear.", DefaultValue = "read")] string action = "read",
            [ToolParameter(Description = "read: only rows with seq > this.", DefaultValue = -1)] long sinceSeq = -1,
            [ToolParameter(Description = "read: max rows returned (newest kept); byCaller counts all.", DefaultValue = 200)] int limit = 200)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                string a = (action ?? "read").Trim().ToLowerInvariant();
                if (a == "arm")
                {
                    string why = JawaBenchFireJournal.EnsureInstalled();
                    if (why != null) return (object)new { success = false, action = a, armed = false, install = JawaBenchFireJournal.Install, message = why };
                    JawaBenchFireJournal.Armed = true;
                }
                else if (a == "disarm") JawaBenchFireJournal.Armed = false;
                else if (a == "clear") JawaBenchFireJournal.Clear();
                else if (a != "read")
                    return new { success = false, action = a, armed = JawaBenchFireJournal.Armed, install = JawaBenchFireJournal.Install,
                                 message = "action must be arm, disarm, read or clear" };
                var rows = a == "read" ? JawaBenchFireJournal.Snapshot(sinceSeq) : new List<JawaBenchFireJournal.Row>();
                var byCaller = rows.GroupBy(r => r.Chain.FirstOrDefault(n => !n.StartsWith("RimWorld.Fire.") && !n.StartsWith("Verse.GenSpawn")
                                                                              && !n.StartsWith("Verse.Thing.") && !n.StartsWith("RimWorld.FireUtility")) ?? "?")
                                   .ToDictionary(g => g.Key, g => g.Count());
                int cut = Math.Max(0, rows.Count - Math.Max(1, limit));
                return new
                {
                    success = true, action = a, armed = JawaBenchFireJournal.Armed, install = JawaBenchFireJournal.Install,
                    lastSeq = JawaBenchFireJournal.LastSeq, overwritten = JawaBenchFireJournal.Overwritten, count = rows.Count,
                    truncatedByLimit = cut, byCaller,
                    rows = rows.Skip(cut).Select(r => new
                    {
                        seq = r.Seq, tick = r.Tick, map = r.Map, x = r.X, z = r.Z, size = r.Size, parent = r.Parent,
                        instigator = r.Instigator, chain = r.Chain
                    }).ToList()
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
