// JawaBenchMapCompTiming.cs - one-off, per-MapComponent tick timing (FULL_LIST_TPS_DIAGNOSE_EIGHT_NOT_SIXTY,
// ROT_MAPCOMP_HUNT_FORTY_SEVEN_MS).
//
// The always-on TPS record times MapComponentUtility.MapComponentTick as ONE stage (per-component timing is
// ruled out of the always-on path). When that stage dominates, this tool names the component: it patches every
// distinct MapComponentTick override on the current map with a prefix + finalizer timer, lets the game run the
// requested number of REAL ticks at whatever speed the caller set, then unpatches everything and returns
// per-type totals with the owning mod. It never changes speed and never ticks anything itself.
//
// Harmony contact point #3: same discipline as JawaBenchArgGuard.cs - no Harmony type in a static initializer,
// every HarmonyLib call inside a try/catch, and UnpatchAll(own id) in a finally so a cancelled or failed call
// cannot leave timers installed. Only the outermost timed call on the main thread is counted (an override that
// calls base.MapComponentTick of another patched override is not double counted).
//
// Elapsed time inside a component's tick: CPU, GC suspensions triggered by its allocations and blocking all
// count. A lead, not a verdict.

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
    internal static class JawaBenchMapCompTimer
    {
        internal const string HarmonyId = "mandrake.jawabench.mapcomptiming";
        internal static readonly Dictionary<Type, long[]> Acc = new Dictionary<Type, long[]>(); // calls, total, max (Stopwatch ticks)
        internal static volatile bool Armed;
        internal static int Busy;      // one session at a time: the timers and counters are shared statics (GPT c02.F2)
        internal static int MainThreadId = -1;
        internal static int Depth;
        internal static long Foreign;
        // MAPCOMPTIMING_SCOPE_CORRECT_OTHER_MAPS: the patched overrides run for every map's instances; only the
        // current map's are counted, the rest are tallied here so a multi-map save does not inflate the rows.
        internal static Map Target;
        internal static long OtherMap;
        // allMaps (LeaningScrub visit 1, 2026-12-13: one 99.2 s mapComp tick on a 24-map range save, current map's components
        // 0.5 ms/tick, otherMapCalls 314341): Target null counts every map's instances; MaxMap names the map of each type's
        // slowest call so a one-off stall on another map is named, not tallied away.
        internal static bool AllMaps;
        internal static readonly Dictionary<Type, int> MaxMap = new Dictionary<Type, int>();
        // BRIDGE_HOOKS_HARDEN_REENTRANT_AND_FAULTY: a finalizer whose prefix never ran (late install mid-call, an earlier
        // prefix threw) sees default __state 0 - counted here, never read as a start stamp (it used to decrement Depth
        // and add a duration measured from timestamp 0). Our own fault is counted and named, never thrown.
        internal static long Orphans, Faults;
        internal static string LastFault;
        static void Fault(string where, Exception e) { Interlocked.Increment(ref Faults); try { LastFault = where + ": " + e.GetType().Name + ": " + e.Message; } catch { } }
        internal static string Coverage => Faults > 0 || Orphans > 0 || Foreign > 0 ? "degraded" : "ok";

        // __state: -1 not counted (disarmed / foreign thread / our fault), -2 nested (depth taken, not timed),
        // 0 the prefix never ran (orphan), > 0 start stamp (Stopwatch timestamps are positive).
        internal static void Pre(out long __state)
        {
            __state = -1;
            if (!Armed) return;
            if (Thread.CurrentThread.ManagedThreadId != MainThreadId) { Interlocked.Increment(ref Foreign); return; }
            try
            {
                Depth++;
                __state = Depth == 1 ? Stopwatch.GetTimestamp() : -2;
            }
            catch (Exception e) { Fault("pre", e); }
        }

        internal static void Fin(MapComponent __instance, long __state)
        {
            if (__state == -1) return;
            if (__state == 0) { Interlocked.Increment(ref Orphans); return; }
            try
            {
                if (Depth > 0) Depth--;
                if (__state < 0 || __instance == null) return;
                if (!AllMaps && __instance.map != Target) { OtherMap++; return; }
                long d = Stopwatch.GetTimestamp() - __state;
                Type t = __instance.GetType();
                if (!Acc.TryGetValue(t, out var a)) { a = new long[3]; Acc[t] = a; }
                a[0]++; a[1] += d; if (d > a[2]) { a[2] = d; MaxMap[t] = __instance.map != null ? __instance.map.uniqueID : -1; }
            }
            catch (Exception e) { Fault("fin", e); }
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/map_comp_timing",
            Description =
                "TEST/DIAGNOSTIC. Times every MapComponent's MapComponentTick on the CURRENT map over the next N real " +
                "ticks: installs a prefix+finalizer timer on each distinct override, waits while the game runs at the " +
                "speed the CALLER set (unpause first; it never changes speed), then unpatches everything. Returns the " +
                "top components by total ms with ms per elapsed tick, max single call and the owning mod (packageId of " +
                "the mod whose loaded assemblies contain the type). Elapsed time: CPU, GC pauses and blocking all count, " +
                "so it is a lead, not a verdict.",
            ResultDescription =
                "success, ticksElapsed, realSeconds, waitEnded ('ticks', 'timeout' or 'paused'), " +
                "patchedMethods, patchFailures[], sumMs, sumMsPerTick, " +
                "foreignThreadCalls, otherMapCalls (instances on other maps, not counted unless allMaps), allMaps, orphanExits, hookFaults, lastHookFault, coverage (ok|degraded), components[] of {type, assembly, packageId, calls, totalMs, msPerTick, maxMs, maxMapId}.")]
        public static async Task<object> MapCompTiming(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Real game ticks to sample (default 300).")] int ticks = 300,
            [ToolParameter(Description = "Give up after this many real seconds (default 120).")] int maxSeconds = 120,
            [ToolParameter(Description = "How many components to return, largest first (default 30).")] int top = 30,
            [ToolParameter(Description = "Time every map's instances, not only the current map's; each row then names the map of its slowest call (maxMapId). Default false.")] bool allMaps = false,
            [ToolParameter(Description = "RimBridge SDK operation window in milliseconds. Declare the SDK key so the companion argument guard accepts it; a sample that spans a stall longer than 60 s (99.2 s measured on a 24-map range save) needs more than the default.")] int _rimBridgeTimeoutMs = 60000)
        {
            if (ticks < 1) ticks = 1;
            // The wait is the only bound on how long every MapComponentTick override stays patched (a paused game never
            // reaches `ticks`): a typo'd maxSeconds must not leave timers installed for days.
            maxSeconds = Math.Max(1, Math.Min(3600, maxSeconds));
            var failures = new List<string>();
            int patched = 0, startTick = 0, candidates = 0;
            var sw = Stopwatch.StartNew();
            // RIMMANDRAKE_BOUND_BRIDGE_MAIN_THREAD_WORK (GPT c02.F2): a second session would reset the first one's
            // counters and unpatch its timers by the shared Harmony id
            if (Interlocked.CompareExchange(ref JawaBenchMapCompTimer.Busy, 1, 0) != 0)
                return Fail("A map component timing session is already running; one at a time (the timers are shared).");
            try
            {
                object setup = await ctx.MainThread.InvokeAsync(() =>
                {
                    if (Current.Game == null || Find.CurrentMap == null) return Fail("No current map.");
                    var methods = new HashSet<MethodInfo>();
                    foreach (MapComponent c in (allMaps ? Find.Maps.SelectMany(mp => mp.components) : Find.CurrentMap.components))
                    {
                        if (c == null) continue;
                        MethodInfo m = c.GetType().GetMethod("MapComponentTick",
                            BindingFlags.Public | BindingFlags.Instance, null, Type.EmptyTypes, null);
                        if (m != null && m.DeclaringType != typeof(MapComponent) && !m.IsAbstract) methods.Add(m);
                    }
                    candidates = methods.Count;
                    JawaBenchMapCompTimer.Acc.Clear();
                    JawaBenchMapCompTimer.Depth = 0;
                    JawaBenchMapCompTimer.Foreign = 0;
                    JawaBenchMapCompTimer.Orphans = 0;
                    JawaBenchMapCompTimer.Faults = 0;
                    JawaBenchMapCompTimer.LastFault = null;
                    JawaBenchMapCompTimer.OtherMap = 0;
                    JawaBenchMapCompTimer.Target = Find.CurrentMap;
                    JawaBenchMapCompTimer.AllMaps = allMaps;
                    JawaBenchMapCompTimer.MaxMap.Clear();
                    JawaBenchMapCompTimer.MainThreadId = Thread.CurrentThread.ManagedThreadId;
                    try
                    {
                        var h = new Harmony(JawaBenchMapCompTimer.HarmonyId);
                        var pre = new HarmonyMethod(typeof(JawaBenchMapCompTimer).GetMethod("Pre", BindingFlags.Static | BindingFlags.NonPublic));
                        var fin = new HarmonyMethod(typeof(JawaBenchMapCompTimer).GetMethod("Fin", BindingFlags.Static | BindingFlags.NonPublic));
                        foreach (var m in methods)
                        {
                            try { h.Patch(m, prefix: pre, finalizer: fin); patched++; }
                            catch (Exception ex) { failures.Add(m.DeclaringType?.FullName + ": " + ex.GetType().Name + " " + ex.Message); }
                        }
                    }
                    catch (Exception ex) { return Fail("Harmony unavailable: " + ex.Message); }
                    startTick = Find.TickManager.TicksGame;
                    JawaBenchMapCompTimer.Armed = true;
                    return null;
                });
                if (setup != null) return setup;

                var (_, _, waitEnded, _, _) = await WaitForGameTicks(
                    ctx, cancellationToken, startTick, ticks, maxSeconds, pollMs: 250, clock: sw).ConfigureAwait(false);

                return await ctx.MainThread.InvokeAsync(() =>
                {
                    JawaBenchMapCompTimer.Armed = false;
                    // The game may have gone to the menu or loaded another save while we waited: no TickManager, or a
                    // tick count from a different game, would make every per-tick figure a lie (or throw).
                    if (Current.Game == null || Find.TickManager == null || JawaBenchMapCompTimer.Target == null || !Find.Maps.Contains(JawaBenchMapCompTimer.Target))
                        return Fail("The sampled map is gone (game left, reloaded, or the map was removed) - nothing to report; rerun.");
                    // ticksElapsed reports the real count (0 on a paused game); only the divisor is floored at 1.
                    int ticksRan = Find.TickManager.TicksGame - startTick;
                    int elapsed = Math.Max(1, ticksRan);
                    double f = 1000.0 / Stopwatch.Frequency;
                    var asmToPkg = new Dictionary<Assembly, string>();
                    foreach (var mod in LoadedModManager.RunningModsListForReading)
                    {
                        if (mod.assemblies?.loadedAssemblies == null) continue;
                        foreach (var a in mod.assemblies.loadedAssemblies) if (!asmToPkg.ContainsKey(a)) asmToPkg[a] = mod.PackageId;
                    }
                    var rows = JawaBenchMapCompTimer.Acc.Select(kv => new
                    {
                        type = kv.Key.FullName,
                        assembly = kv.Key.Assembly.GetName().Name,
                        packageId = asmToPkg.TryGetValue(kv.Key.Assembly, out var p) ? p
                            : (kv.Key.Assembly == typeof(MapComponent).Assembly ? "ludeon (Assembly-CSharp)" : "?"),
                        calls = kv.Value[0],
                        totalMs = Math.Round(kv.Value[1] * f, 2),
                        msPerTick = Math.Round(kv.Value[1] * f / elapsed, 3),
                        maxMs = Math.Round(kv.Value[2] * f, 2),
                        maxMapId = JawaBenchMapCompTimer.MaxMap.TryGetValue(kv.Key, out var mm) ? mm : -1,
                    }).OrderByDescending(r => r.totalMs).ToList();
                    double sum = rows.Sum(r => r.totalMs);
                    // telemetry design 3.6: the reply is also persisted as `mapcomp` rows (one per returned component, one
                    // `run` id per call) so the number stops living in prose. Best effort: a stopped writer writes nothing.
                    int persisted = 0;
                    if (JawaBenchTpsWriter.Running)
                    {
                        long run = JawaBenchTpsWriter.Clock.ElapsedMilliseconds;
                        foreach (var r in rows.Take(Math.Max(1, top)))
                            if (JawaBenchTpsWriter.Enqueue("mapcomp", "\"run\":" + run + ",\"type\":" + JawaBenchTpsWriter.Json(r.type) +
                                    ",\"mod\":" + JawaBenchTpsWriter.Json(r.packageId) + ",\"assembly\":" + JawaBenchTpsWriter.Json(r.assembly) +
                                    ",\"msPerTick\":" + JawaBenchTpsMath.F(r.msPerTick, 3) + ",\"calls\":" + r.calls +
                                    ",\"maxMs\":" + JawaBenchTpsMath.F(r.maxMs, 2) + ",\"totalMs\":" + JawaBenchTpsMath.F(r.totalMs, 2) +
                                    ",\"ticks\":" + elapsed + ",\"tickFrom\":" + startTick + ",\"realS\":" + JawaBenchTpsMath.F(sw.Elapsed.TotalSeconds, 1)) >= 0)
                                persisted++;
                    }
                    // c02.F5 (bridge GPT review 2026-11-15): no timer installed or no tick run is no measurement, so it
                    // is not a success. The figures stay in the reply; `error` says which half is missing.
                    string unmeasured = patched == 0
                        ? "UNMEASURED: no MapComponentTick timer was installed (" + candidates + " candidate(s), " + failures.Count + " patch failure(s))"
                        : ticksRan <= 0 ? "UNMEASURED: no game tick ran while the timers were armed (paused game?)" : null;
                    return (object)new
                    {
                        success = unmeasured == null,
                        error = unmeasured,
                        ticksElapsed = ticksRan,
                        realSeconds = Math.Round(sw.Elapsed.TotalSeconds, 1),
                        waitEnded,
                        patchedMethods = patched,
                        patchFailures = failures,
                        sumMs = Math.Round(sum, 1),
                        sumMsPerTick = Math.Round(sum / elapsed, 2),
                        foreignThreadCalls = JawaBenchMapCompTimer.Foreign,
                        otherMapCalls = JawaBenchMapCompTimer.OtherMap,
                        allMaps = JawaBenchMapCompTimer.AllMaps,
                        orphanExits = JawaBenchMapCompTimer.Orphans,
                        hookFaults = JawaBenchMapCompTimer.Faults,
                        lastHookFault = JawaBenchMapCompTimer.LastFault,
                        coverage = JawaBenchMapCompTimer.Coverage,
                        componentsTimed = rows.Count,
                        recordRows = persisted,
                        components = rows.Take(Math.Max(1, top)).ToList(),
                    };
                });
            }
            finally
            {
                JawaBenchMapCompTimer.Armed = false;
                JawaBenchMapCompTimer.Target = null;
                JawaBenchMapCompTimer.AllMaps = false;
                try { await ctx.MainThread.InvokeAsync(() => { new Harmony(JawaBenchMapCompTimer.HarmonyId).UnpatchAll(JawaBenchMapCompTimer.HarmonyId); return 0; }); }
                catch (Exception e) { try { Log.Warning("[JawaBench] map_comp_timing could not unpatch its timers: " + e.GetType().Name + ": " + e.Message); } catch { } }
                Interlocked.Exchange(ref JawaBenchMapCompTimer.Busy, 0);
            }
        }
    }
}
#endif
