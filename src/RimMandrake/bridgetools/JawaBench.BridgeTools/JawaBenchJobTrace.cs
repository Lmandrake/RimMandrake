// JawaBenchJobTrace.cs - jawa/job_trace: the moment a job driver reads a toil it does not have, with the call chain.
//
// Why (Pyrelands 0.2.0 in-game visit 1, 2026-11-29): a wild flyer logged "with job GotoWander ... tried to get CurToil with
// curToilIndex=1 but only has 0 toils" in long play, 3 runs of 5, and the log line names neither the driver nor the call
// that read it. The four candidate mechanisms (a read during teardown after the list was cleared, a flight callback that
// advances a driver before SetupToils, a rebuild that leaves the list empty, a patch that clears it) each show in the
// stack at that moment. Armed, this records every out-of-range CurToil read: tick, pawn, job, driver type, index and
// count, whether the driver is the pawn's current driver, the pawn's flight state, and the managed call chain.
//
// RimSage-verified (decompiled 1.6, Verse/AI/JobDriver.cs): private List<Toil> toils (line 16); protected Toil CurToil
// (line 52) logs that error when curToilIndex is out of range; public int CurToilIndex => curToilIndex (line 94).
// Cost: one bounds compare per CurToil read while armed (the prefix returns at once when disarmed); a StackTrace only on
// an out-of-range read, which is the event itself.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using Verse;
using Verse.AI;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchJobTrace
    {
        internal sealed class Row
        {
            internal long Seq; internal int Tick; internal string Pawn, Job, Driver, Flight; internal int Index, Count;
            internal bool IsCurDriver; internal string[] Chain;
        }

        internal const int Capacity = 200;
        private static readonly object Lock = new object();
        private static readonly LinkedList<Row> Rows = new LinkedList<Row>();
        private static long _seq;
        internal static bool Armed;
        internal static string Install = "not installed";
        private static AccessTools.FieldRef<JobDriver, List<Toil>> _toils;

        internal static string EnsureInstalled()
        {
            if (Install == "installed") return null;
            try
            {
                _toils = AccessTools.FieldRefAccess<JobDriver, List<Toil>>("toils");
                MethodInfo m = AccessTools.PropertyGetter(typeof(JobDriver), "CurToil");
                if (m == null) return Install = "JobDriver.CurToil getter not found";
                new Harmony("mandrake.jawabench.jobtrace").Patch(m,
                    prefix: new HarmonyMethod(typeof(JawaBenchJobTrace).GetMethod(nameof(Pre), BindingFlags.Static | BindingFlags.NonPublic)));
                Install = "installed";
                return null;
            }
            catch (Exception e)
            {
                return Install = "failed: " + e.Message;
            }
        }

        private static void Pre(JobDriver __instance)
        {
            if (!Armed || __instance == null) return;
            try
            {
                List<Toil> toils = _toils(__instance);
                int idx = __instance.CurToilIndex, n = toils != null ? toils.Count : -1;
                if (idx >= 0 && idx < n) return;
                if (idx < 0) return;   // -1 before the first toil: vanilla reads that as null without an error
                var chain = new List<string>();
                foreach (StackFrame f in new StackTrace(1, false).GetFrames() ?? new StackFrame[0])
                {
                    MethodBase mb = f.GetMethod();
                    if (mb == null) continue;
                    string name = (mb.DeclaringType != null ? mb.DeclaringType.FullName : "?") + "." + mb.Name;
                    if (name.Contains("Harmony") || name.StartsWith("JawaBench")) continue;
                    chain.Add(name);
                    if (chain.Count >= 16) break;
                }
                Pawn p = __instance.pawn;
                var r = new Row
                {
                    Tick = Find.TickManager != null ? Find.TickManager.TicksGame : -1, Pawn = p != null ? p.ThingID : null,
                    Job = __instance.job != null ? __instance.job.def.defName + "#" + __instance.job.loadID : null,
                    Driver = __instance.GetType().FullName, Index = idx, Count = n,
                    IsCurDriver = p != null && p.jobs != null && ReferenceEquals(p.jobs.curDriver, __instance),
                    Flight = p != null && p.flight != null ? (p.flight.Flying ? "flying" : "grounded") : "none", Chain = chain.ToArray()
                };
                lock (Lock)
                {
                    r.Seq = ++_seq;
                    Rows.AddLast(r);
                    while (Rows.Count > Capacity) Rows.RemoveFirst();
                }
            }
            catch (Exception)
            {
                // an instrument never breaks the game it watches: an event that could not be read is not written
            }
        }

        internal static List<Row> Snapshot(long sinceSeq) { lock (Lock) return Rows.Where(r => r.Seq > sinceSeq).ToList(); }
        internal static void Clear() { lock (Lock) Rows.Clear(); }
        internal static long LastSeq { get { lock (Lock) return _seq; } }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        // ================================================================ jawa/job_trace
        [Tool(
            "jawa/job_trace",
            Description =
                "The moment any job driver reads a toil it does not have (the vanilla 'tried to get CurToil with " +
                "curToilIndex=N but only has M toils' error). action=arm installs (once) a prefix on JobDriver.CurToil and " +
                "records each out-of-range read from then on: tick, pawn, job, driver type, index, count, whether it is the " +
                "pawn's current driver, flight state and the managed call chain. disarm | read | clear. A ring of 200 rows.",
            ResultDescription = "success, action, armed, install, lastSeq, count, rows[] (seq, tick, pawn, job, driver, index, count, isCurDriver, flight, chain[]).")]
        public static async Task<object> JobTrace(
            IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "arm | disarm | read | clear.", DefaultValue = "read")] string action = "read",
            [ToolParameter(Description = "read: only rows with seq > this.", DefaultValue = -1)] long sinceSeq = -1)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                string a = (action ?? "read").Trim().ToLowerInvariant();
                if (a == "arm")
                {
                    string why = JawaBenchJobTrace.EnsureInstalled();
                    if (why != null) return (object)new { success = false, action = a, armed = false, install = JawaBenchJobTrace.Install, message = why };
                    JawaBenchJobTrace.Armed = true;
                }
                else if (a == "disarm") JawaBenchJobTrace.Armed = false;
                else if (a == "clear") JawaBenchJobTrace.Clear();
                else if (a != "read")
                    return new { success = false, action = a, armed = JawaBenchJobTrace.Armed, install = JawaBenchJobTrace.Install,
                                 message = "action must be arm, disarm, read or clear" };
                var rows = a == "read" ? JawaBenchJobTrace.Snapshot(sinceSeq) : new List<JawaBenchJobTrace.Row>();
                return new
                {
                    success = true, action = a, armed = JawaBenchJobTrace.Armed, install = JawaBenchJobTrace.Install,
                    lastSeq = JawaBenchJobTrace.LastSeq, count = rows.Count,
                    rows = rows.Select(r => new
                    {
                        seq = r.Seq, tick = r.Tick, pawn = r.Pawn, job = r.Job, driver = r.Driver, index = r.Index, count = r.Count,
                        isCurDriver = r.IsCurDriver, flight = r.Flight, chain = r.Chain
                    }).ToList()
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
