// JawaBenchThingTickTiming.cs - one-off, per-ThingDef tick timing (RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD).
//
// The always-on TPS record times each TickList (Normal / Rare / Long) as ONE stage; per-thing timing is ruled out of the
// always-on path. When `tl:Normal` holds a 40-130 ms tick (live, ArchBig 2026-12-03, RM_TheRot quicktest, after the
// accelerated-rot sweep was fixed), this tool names the def: it patches Verse.Thing.DoTick (non-virtual, decompiled 1.6:
// every TickList calls it for every thing of its bucket, and it runs Tick, TickInterval, TickRare or TickLong and the
// held things' ticks) with a prefix + finalizer timer, lets the game run the requested REAL ticks at the speed the caller
// set, then unpatches. Per def: calls, total, max single call and the game tick of that max; plus the worst single calls
// (def, thing id, tick, ms) and the owning mod (the def's modContentPack). Only the outermost DoTick on the main thread is
// timed (a held thing's DoTick inside its holder's counts for the holder).
//
// Elapsed time inside a thing's tick: CPU, GC suspensions triggered by its allocations and blocking all count. A lead,
// not a verdict. Same Harmony discipline as JawaBenchMapCompTiming.cs: every HarmonyLib call inside a try/catch, and
// UnpatchAll(own id) in a finally, so a cancelled or failed call cannot leave timers installed.

#if JAWA_GM_TOOLS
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

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchThingTickTimer
    {
        internal const string HarmonyId = "mandrake.jawabench.thingticktiming";
        internal const int SpikesKept = 25;
        internal static readonly Dictionary<ThingDef, long[]> Acc = new Dictionary<ThingDef, long[]>(); // calls, total, max, tick of max
        internal static readonly List<(long d, string def, string id, int tick)> Spikes = new List<(long, string, string, int)>();
        internal static volatile bool Armed;
        internal static int Busy;      // one session at a time: the timers and counters are shared statics
        internal static int MainThreadId = -1;
        internal static int Depth;
        internal static long Foreign, Orphans, Faults, OtherMap;
        internal static string LastFault;
        internal static Map Target;
        static void Fault(string where, Exception e) { Interlocked.Increment(ref Faults); try { LastFault = where + ": " + e.GetType().Name + ": " + e.Message; } catch { } }
        internal static string Coverage => Faults > 0 || Orphans > 0 || Foreign > 0 ? "degraded" : "ok";

        // __state: -1 not counted (disarmed / foreign thread / our fault), -2 nested (depth taken, not timed),
        // 0 the prefix never ran (orphan), > 0 start stamp (Stopwatch timestamps are positive).
        // -3: an outermost call of a thing on another map, read at ENTRY (a thing that despawns inside its own tick has no map
        // by the finalizer, and would count as mapless work of the sampled map).
        internal static void Pre(Thing __instance, out long __state)
        {
            __state = -1;
            if (!Armed) return;
            if (Thread.CurrentThread.ManagedThreadId != MainThreadId) { Interlocked.Increment(ref Foreign); return; }
            try
            {
                Depth++;
                if (Depth != 1) { __state = -2; return; }
                Map m = __instance?.MapHeld;
                __state = m != null && m != Target ? -3 : Stopwatch.GetTimestamp();
            }
            catch (Exception e) { Fault("pre", e); }
        }

        internal static void Fin(Thing __instance, long __state)
        {
            if (__state == -1) return;
            if (__state == 0) { Interlocked.Increment(ref Orphans); return; }
            try
            {
                if (Depth > 0) Depth--;
                if (__state == -3) { OtherMap++; return; }   // world pawns and caravans (no map at entry) count
                if (__state < 0 || __instance == null) return;
                long d = Stopwatch.GetTimestamp() - __state;
                ThingDef def = __instance.def;
                if (def == null) return;
                int tick = Find.TickManager?.TicksGame ?? -1;
                if (!Acc.TryGetValue(def, out var a)) { a = new long[4]; Acc[def] = a; }
                a[0]++; a[1] += d; if (d > a[2]) { a[2] = d; a[3] = tick; }
                if (Spikes.Count < SpikesKept || d > Spikes[Spikes.Count - 1].d)
                {
                    Spikes.Add((d, def.defName, __instance.ThingID, tick));
                    Spikes.Sort((x, y) => y.d.CompareTo(x.d));
                    if (Spikes.Count > SpikesKept) Spikes.RemoveAt(Spikes.Count - 1);
                }
            }
            catch (Exception e) { Fault("fin", e); }
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/thing_tick_timing",
            Description =
                "TEST/DIAGNOSTIC. Times every thing's tick (Verse.Thing.DoTick: Tick, TickInterval, TickRare or TickLong, and " +
                "the ticks of the things it holds) on the CURRENT map over the next N real ticks, per ThingDef: installs one " +
                "prefix+finalizer timer, waits while the game runs at the speed the CALLER set (unpause first; it never " +
                "changes speed), then unpatches. Use it when the TPS record's `tl:Normal` / `tl:Rare` / `tl:Long` stage holds " +
                "a slow tick: it names the def and the single thing. Elapsed time: CPU, GC pauses and blocking all count, so " +
                "it is a lead, not a verdict.",
            ResultDescription =
                "success, error (UNMEASURED: why, when no timer was installed or no tick ran), ticksElapsed, realSeconds, " +
                "waitEnded ('ticks', 'timeout', 'paused' or 'not armed'), sumMs, sumMsPerTick, foreignThreadCalls, otherMapCalls (things on other maps, not counted), " +
                "orphanExits, hookFaults, lastHookFault, coverage (ok|degraded), defsTimed, defs[] of {def, packageId, calls, " +
                "totalMs, msPerTick, maxMs, maxAtTick}, spikes[] (the worst single calls) of {def, thing, tick, ms}.")]
        public static async Task<object> ThingTickTiming(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Real game ticks to sample (default 300).")] int ticks = 300,
            [ToolParameter(Description = "Give up after this many real seconds (default 120).")] int maxSeconds = 120,
            [ToolParameter(Description = "How many defs to return, largest total first (default 30).")] int top = 30)
        {
            if (ticks < 1) ticks = 1;
            // The wait is the only bound on how long Thing.DoTick stays patched (a paused game never reaches `ticks`):
            // a typo'd maxSeconds must not leave a timer on every thing's tick for days.
            maxSeconds = Math.Max(1, Math.Min(3600, maxSeconds));
            bool patched = false;
            string patchFailure = null;
            int startTick = 0;
            var sw = Stopwatch.StartNew();
            if (Interlocked.CompareExchange(ref JawaBenchThingTickTimer.Busy, 1, 0) != 0)
                return Fail("A thing tick timing session is already running; one at a time (the timers are shared).");
            try
            {
                object setup = await ctx.OnMain(() =>
                {
                    if (Current.Game == null || Find.CurrentMap == null) return Fail("No current map.");
                    MethodInfo m = typeof(Thing).GetMethod("DoTick", BindingFlags.Public | BindingFlags.Instance, null, Type.EmptyTypes, null);
                    if (m == null) return Fail("Verse.Thing.DoTick() not found on this game build.");
                    JawaBenchThingTickTimer.Acc.Clear();
                    JawaBenchThingTickTimer.Spikes.Clear();
                    JawaBenchThingTickTimer.Depth = 0;
                    JawaBenchThingTickTimer.Foreign = 0;
                    JawaBenchThingTickTimer.Orphans = 0;
                    JawaBenchThingTickTimer.Faults = 0;
                    JawaBenchThingTickTimer.OtherMap = 0;
                    JawaBenchThingTickTimer.LastFault = null;
                    JawaBenchThingTickTimer.Target = Find.CurrentMap;
                    JawaBenchThingTickTimer.MainThreadId = Thread.CurrentThread.ManagedThreadId;
                    try
                    {
                        var h = new Harmony(JawaBenchThingTickTimer.HarmonyId);
                        var pre = new HarmonyMethod(typeof(JawaBenchThingTickTimer).GetMethod("Pre", BindingFlags.Static | BindingFlags.NonPublic));
                        var fin = new HarmonyMethod(typeof(JawaBenchThingTickTimer).GetMethod("Fin", BindingFlags.Static | BindingFlags.NonPublic));
                        h.Patch(m, prefix: pre, finalizer: fin);
                        patched = true;
                    }
                    catch (Exception ex) { patchFailure = ex.GetType().Name + " " + ex.Message; }
                    startTick = Find.TickManager.TicksGame;
                    JawaBenchThingTickTimer.Armed = patched;
                    return null;
                }, cancellationToken);
                if (setup != null) return setup;

                string waitEnded = "not armed";
                if (patched)
                {
                    var (_, _, ended, _, _) = await WaitForGameTicks(ctx, cancellationToken, startTick, ticks, maxSeconds, pollMs: 250, clock: sw).ConfigureAwait(false);
                    waitEnded = ended;
                }

                return await ctx.OnMain(() =>
                {
                    JawaBenchThingTickTimer.Armed = false;
                    if (Current.Game == null || Find.TickManager == null || JawaBenchThingTickTimer.Target == null || !Find.Maps.Contains(JawaBenchThingTickTimer.Target))
                        return Fail("The sampled map is gone (game left, reloaded, or the map was removed) - nothing to report; rerun.");
                    int ticksRan = Find.TickManager.TicksGame - startTick;
                    int elapsed = Math.Max(1, ticksRan);
                    double f = 1000.0 / Stopwatch.Frequency;
                    var rows = JawaBenchThingTickTimer.Acc.Select(kv => new
                    {
                        def = kv.Key.defName,
                        packageId = kv.Key.modContentPack?.PackageId ?? "?",
                        calls = kv.Value[0],
                        totalMs = Math.Round(kv.Value[1] * f, 2),
                        msPerTick = Math.Round(kv.Value[1] * f / elapsed, 3),
                        maxMs = Math.Round(kv.Value[2] * f, 2),
                        maxAtTick = kv.Value[3],
                    }).OrderByDescending(r => r.totalMs).ToList();
                    var spikes = JawaBenchThingTickTimer.Spikes.Select(s => new { def = s.def, thing = s.id, tick = s.tick, ms = Math.Round(s.d * f, 2) }).ToList();
                    double sum = rows.Sum(r => r.totalMs);
                    string unmeasured = !patched
                        ? "UNMEASURED: the Thing.DoTick timer was not installed (" + patchFailure + ")"
                        : ticksRan <= 0 ? "UNMEASURED: no game tick ran while the timer was armed (paused game?)" : null;
                    return (object)new
                    {
                        success = unmeasured == null,
                        error = unmeasured,
                        ticksElapsed = ticksRan,
                        realSeconds = Math.Round(sw.Elapsed.TotalSeconds, 1),
                        waitEnded,
                        sumMs = Math.Round(sum, 1),
                        sumMsPerTick = Math.Round(sum / elapsed, 2),
                        foreignThreadCalls = JawaBenchThingTickTimer.Foreign,
                        otherMapCalls = JawaBenchThingTickTimer.OtherMap,
                        orphanExits = JawaBenchThingTickTimer.Orphans,
                        hookFaults = JawaBenchThingTickTimer.Faults,
                        lastHookFault = JawaBenchThingTickTimer.LastFault,
                        coverage = JawaBenchThingTickTimer.Coverage,
                        defsTimed = rows.Count,
                        defs = rows.Take(Math.Max(1, top)).ToList(),
                        spikes,
                    };
                }, cancellationToken);
            }
            finally
            {
                JawaBenchThingTickTimer.Armed = false;
                JawaBenchThingTickTimer.Target = null;
                try { await ctx.OnMainEvenIfCancelled(() => { new Harmony(JawaBenchThingTickTimer.HarmonyId).UnpatchAll(JawaBenchThingTickTimer.HarmonyId); return 0; }); }
                catch (Exception e) { try { Log.Warning("[JawaBench] thing_tick_timing could not unpatch its timer: " + e.GetType().Name + ": " + e.Message); } catch { } }
                Interlocked.Exchange(ref JawaBenchThingTickTimer.Busy, 0);
            }
        }
    }
}
#endif
