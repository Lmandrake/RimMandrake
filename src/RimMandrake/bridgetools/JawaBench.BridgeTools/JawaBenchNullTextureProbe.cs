// JawaBenchNullTextureProbe.cs - who passes a null texture to GUI.DrawTexture?
// (WORLD_NULLTEX_FLOOD_HUNT_STACKLESS_SO_FAR)
//
// THE SYMPTOM. On the full list, Player.log fills with "null texture passed to GUI.DrawTexture"
// (19,519 lines in the worldlook3 load, which hit Verse's message cap twice; 77 in the next load).
// Unity writes that line through Debug.LogWarning with no managed stack, so the log cannot name
// the caller.
//
// WHERE THE LINE COMES FROM (decompiled UnityEngine.IMGUIModule, RimWorld 1.6). Every public
// GUI.DrawTexture overload funnels into ONE internal 12-argument overload:
//   (Rect, Texture, ScaleMode, bool, float, Color, Color, Color, Color, Vector4, Vector4, bool)
// which does: CheckOnGUI; return unless Event.current.type == Repaint; if (image == null)
// { Debug.LogWarning("null texture passed to GUI.DrawTexture"); return; }.
// The Harmony prefix counts TEST calls under the same condition and samples their managed stacks.
// Normal draws always proceed to Unity.
//
// THE OFFLINE SUSPECT (to be confirmed or refuted by this probe, not assumed): RimThemes'
// aRandomKiwi.RimThemes.UI_BackgroundMain_Patch.Prefix and LoaderGM draw VideoPlayer.texture
// with no null check, and VideoPlayer.texture is null until the video has a frame. Findings and
// the offline/live proof: src/RimMandrake/bridgetools/nulltex_probe.py.
//
// INSTALL. Lazily on the first jawa/ call (JawaBenchInit), like the arg guard: RimBridge reads
// companion tools from metadata, so nothing here runs earlier. It records only in TEST and walks
// at most 16 stacks per second. The prefix on a non-null call is one Unity null check.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchNullTextureProbe
    {
        internal static readonly Type[] TargetArgs =
        {
            typeof(Rect), typeof(Texture), typeof(ScaleMode), typeof(bool), typeof(float),
            typeof(Color), typeof(Color), typeof(Color), typeof(Color),
            typeof(Vector4), typeof(Vector4), typeof(bool)
        };
        internal const string Target = "UnityEngine.GUI.DrawTexture(Rect, Texture, ScaleMode, bool, float, Color x4, Vector4, Vector4, bool)";
        internal const int MaxStacks = 64;     // distinct stacks kept; later new ones only counted
        internal const int MaxFrames = 14;     // frames kept per stack, after the GUI/Harmony frames
        private const double StackIntervalS = 1.0 / 16;

        internal static bool Installed;
        internal static string InstallError;
        internal static volatile bool Armed = true;
        internal static bool Active => Armed && !JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies;
        internal static long NullCalls;        // every null call while active, with or without a sample
        internal static long DroppedStacks;    // null calls whose (new) stack did not fit MaxStacks
        private static long _unsampledCalls;
        private static double _nextStackAt;
        internal static long RecordErrors;
        internal static string LastRecordError;
        internal static float InstalledAt = -1f;
        internal static long WorldLoadsSeen;   // finalized TEST games observed while armed, since reset
        private static System.WeakReference<Game> _pendingLoad;
        // Seconds since this class loaded. Not Time.realtimeSinceStartup: Install and Snapshot run on the
        // bridge's worker thread, where a Unity API may refuse to answer.
        private static readonly Stopwatch Clock = Stopwatch.StartNew();
        internal static float Now => (float)Clock.Elapsed.TotalSeconds;

        internal sealed class Entry
        {
            public string Caller;
            public List<string> Frames;
            public long Count;
            public float FirstAt, LastAt;
            public readonly Dictionary<string, long> ByProgramState = new Dictionary<string, long>();
            public long DuringLongEvent;
            public long WorldLoad;     // a non-Entry state or a long event: a load begun from the menu still reads Entry
        }

        internal static readonly Dictionary<string, Entry> ByStack = new Dictionary<string, Entry>();
        internal static readonly object Gate = new object();
        private static bool _attempted;

        internal static void Install()
        {
            lock (Gate)
            {
                if (_attempted) return;
                _attempted = true;
                try
                {
                    var m = AccessTools.Method(typeof(GUI), "DrawTexture", TargetArgs);
                    if (m == null)
                    {
                        InstallError = "overload " + Target + " not found - Unity may have changed the funnel";
                        Log.Warning("[JawaBench] null-texture probe NOT installed: " + InstallError);
                        return;
                    }
                    new Harmony("mandrake.jawabench.nulltextureprobe").Patch(m, prefix: new HarmonyMethod(
                        typeof(JawaBenchNullTextureProbe).GetMethod(nameof(Prefix), BindingFlags.Static | BindingFlags.NonPublic)));
                    var finalize = AccessTools.Method(typeof(Game), nameof(Game.FinalizeInit));
                    if (finalize != null)
                        new Harmony("mandrake.jawabench.nulltextureprobe").Patch(finalize, postfix: new HarmonyMethod(
                            typeof(JawaBenchNullTextureProbe).GetMethod(nameof(WorldLoaded), BindingFlags.Static | BindingFlags.NonPublic)));
                    Installed = true;
                    InstalledAt = Now;
                    Log.Message("[JawaBench] null-texture probe installed on " + Target + ", armed=" + Active +
                                ". Read it with jawa/nulltex_probe.");
                }
                catch (Exception e)
                {
                    InstallError = e.GetType().Name + ": " + e.Message;
                    Log.Warning("[JawaBench] null-texture probe NOT installed: " + InstallError);
                }
            }
        }

        private static void WorldLoaded(Game __instance)
        {
            try
            {
                if (!Armed) return;
                lock (Gate)
                {
                    if (ReferenceEquals(__instance, Current.Game) && Active) Interlocked.Increment(ref WorldLoadsSeen);
                    else _pendingLoad = new System.WeakReference<Game>(__instance);
                }
            }
            catch (Exception e)
            {
                Interlocked.Increment(ref RecordErrors);
                LastRecordError = e.GetType().Name + ": " + e.Message;
            }
        }

        internal static void OnPlaying(Game game)
        {
            lock (Gate)
            {
                if (_pendingLoad == null) return;
                bool finalized = _pendingLoad.TryGetTarget(out var pending) && ReferenceEquals(game, pending);
                _pendingLoad = null;
                if (finalized && Active) Interlocked.Increment(ref WorldLoadsSeen);
            }
        }

        // Harmony binds 'image' by parameter name; the engine's own test is Unity's == null,
        // which also counts a destroyed texture, so this uses the same operator.
        // Returns true (run the engine's method) on every path but the selftest's own call.
        private static bool Prefix(Texture image)
        {
            if (image != null) return true;
            if (_selftestActive)
            {
                try { _selftestFrames = WalkStack(out _); }
                catch (Exception e) { _selftestFrames = new List<string> { "WalkStack threw " + e.GetType().Name + ": " + e.Message }; }
                return false;   // not a draw: Unity's body would read Event.current off the main thread
            }
            if (!Active) return true;
            try
            {
                var ev = Event.current;
                if (ev != null && ev.type == EventType.Repaint) Record();
            }
            catch (Exception e)
            {
                Interlocked.Increment(ref RecordErrors);
                LastRecordError = e.GetType().Name + ": " + e.Message;
            }
            return true;
        }

        // Thread-static: only the bridge thread running the selftest sees it set, so the game's own
        // draws on the main thread can never be skipped by it.
        [ThreadStatic] private static bool _selftestActive;
        [ThreadStatic] private static List<string> _selftestFrames;

        // One deliberate null call through the patched overload itself, so a 0 from 'get' can be told
        // from blindness. It reaches the prefix and has its stack walked, but is not a game draw: it
        // never counts in nullCalls or byCaller.
        internal static object Selftest()
        {
            string error = null;
            List<string> frames = null;
            var m = AccessTools.Method(typeof(GUI), "DrawTexture", TargetArgs);
            if (m == null) error = "overload " + Target + " not found";
            else
            {
                _selftestActive = true;
                _selftestFrames = null;
                try { JawaBenchNullTexSelftestCaller.Fire(m); }
                catch (Exception e) { error = e.GetType().Name + ": " + (e.InnerException ?? e).Message; }
                finally
                {
                    frames = _selftestFrames;
                    _selftestActive = false;
                    _selftestFrames = null;
                }
            }
            string own = typeof(JawaBenchNullTexSelftestCaller).FullName + ".";
            return new
            {
                installed = Installed,
                armed = Active,
                target = Target,
                captured = frames != null && frames.Any(f => f.StartsWith(own, StringComparison.Ordinal)),
                frames,
                error,
                nullCalls = Interlocked.Read(ref NullCalls)
            };
        }

        // True for frames that are the draw call itself: GUI, the Harmony replacement (its
        // DeclaringType is null or a DMD wrapper), HarmonyLib, and this probe.
        internal static bool IsPlumbing(MethodBase m)
        {
            if (m == null) return true;
            var t = m.DeclaringType;
            if (t == null) return true;
            string n = t.FullName ?? t.Name ?? "";
            return n == "UnityEngine.GUI" || n.StartsWith("HarmonyLib.", StringComparison.Ordinal)
                   || n.StartsWith("MonoMod.", StringComparison.Ordinal)
                   || t == typeof(JawaBenchNullTextureProbe)
                   || (m.Name ?? "").StartsWith("DMD<", StringComparison.Ordinal);
        }

        internal static string Describe(MethodBase m)
        {
            if (m == null) return "<unknown>";
            var t = m.DeclaringType;
            string asm = "";
            try { asm = t?.Assembly.GetName().Name ?? ""; } catch { }
            return (t != null ? t.FullName : "<dynamic>") + "." + m.Name + (asm.Length > 0 ? " [" + asm + "]" : "");
        }

        // The frames above the draw call's own plumbing; caller is the first of them.
        private static List<string> WalkStack(out string caller)
        {
            var frames = new StackTrace(1, false).GetFrames() ?? new StackFrame[0];
            var kept = new List<string>(MaxFrames);
            caller = null;
            foreach (var f in frames)
            {
                var m = f.GetMethod();
                if (caller == null && IsPlumbing(m)) continue;
                string d = Describe(m);
                if (caller == null) caller = d;
                kept.Add(d);
                if (kept.Count >= MaxFrames) break;
            }
            if (caller == null) caller = "<no managed caller above GUI.DrawTexture>";
            return kept;
        }

        private static void Record()
        {
            lock (Gate)     // the count and the table move together, so a Reset can never split them
            {
                Interlocked.Increment(ref NullCalls);
                double now = Clock.Elapsed.TotalSeconds;
                if (now < _nextStackAt) { _unsampledCalls++; return; }
                _nextStackAt = now + StackIntervalS;
                var kept = WalkStack(out var caller);
                string key = string.Join(" <- ", kept);
                if (!ByStack.TryGetValue(key, out var e))
                {
                    if (ByStack.Count >= MaxStacks) { DroppedStacks++; return; }
                    e = new Entry { Caller = caller, Frames = kept, FirstAt = (float)now };
                    ByStack[key] = e;
                }
                string state = Current.ProgramState.ToString();
                bool longEvent = LongEventHandler.AnyEventNowOrWaiting;
                e.Count++;
                e.LastAt = (float)now;
                e.ByProgramState.TryGetValue(state, out var c);
                e.ByProgramState[state] = c + 1;
                if (longEvent) e.DuringLongEvent++;
                if (longEvent || state != "Entry") e.WorldLoad++;
            }
        }

        internal static object Snapshot(int top)
        {
            lock (Gate)
            {
                var rows = ByStack.Values.OrderByDescending(e => e.Count).Take(Math.Max(1, top)).Select(e => (object)new
                {
                    count = e.Count,
                    caller = e.Caller,
                    frames = e.Frames,
                    firstAt = e.FirstAt,
                    lastAt = e.LastAt,
                    byProgramState = e.ByProgramState.ToDictionary(kv => kv.Key, kv => kv.Value),
                    duringLongEvent = e.DuringLongEvent,
                    worldLoad = e.WorldLoad
                }).ToList();
                var callers = ByStack.Values.GroupBy(e => e.Caller)
                    .Select(g => new { caller = g.Key, count = g.Sum(e => e.Count) })
                    .OrderByDescending(x => x.count).ToList();
                return new
                {
                    installed = Installed,
                    installError = InstallError,
                    target = Target,
                    armed = Active,
                    installedAt = InstalledAt,
                    now = Now,
                    nullCalls = Interlocked.Read(ref NullCalls),
                    worldLoadsSeen = Interlocked.Read(ref WorldLoadsSeen),
                    distinctStacks = ByStack.Count,
                    droppedStacks = DroppedStacks,
                    unsampledCalls = _unsampledCalls,
                    recordErrors = Interlocked.Read(ref RecordErrors),
                    lastRecordError = LastRecordError,
                    byCaller = callers,
                    stacks = rows
                };
            }
        }

        internal static void Reset()
        {
            lock (Gate)
            {
                ByStack.Clear();
                Interlocked.Exchange(ref NullCalls, 0);
                Interlocked.Exchange(ref WorldLoadsSeen, 0);
                _pendingLoad = null;
                DroppedStacks = 0;
                _unsampledCalls = 0;
                _nextStackAt = 0;
                Interlocked.Exchange(ref RecordErrors, 0);
                LastRecordError = null;
            }
        }
    }

    // A class of its own so its name in a captured stack proves the walk reached this call.
    internal static class JawaBenchNullTexSelftestCaller
    {
        [MethodImpl(MethodImplOptions.NoInlining)]
        internal static void Fire(MethodInfo leaf)
        {
            leaf.Invoke(null, new object[]
            {
                new Rect(0f, 0f, 1f, 1f), null, ScaleMode.StretchToFill, true, 0f,
                Color.white, Color.white, Color.white, Color.white, Vector4.zero, Vector4.zero, false
            });
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/nulltex_probe",
            Description =
                "Sample the managed callers behind 'null texture passed to GUI.DrawTexture' warnings " +
                "(Player.log carries no stack for it). A Harmony prefix on Unity's internal 12-argument " +
                "GUI.DrawTexture - the overload every public one funnels into and the only place the warning " +
                "is written - counts null calls under the engine's own condition (Repaint, Unity-null image) " +
                "and samples at most 16 stacks per second. Recording is off under CAMPAIGN. 'get' (default) reads; " +
                "'arm' / 'disarm' toggle recording in TEST; 'reset' clears " +
                "the counts; 'selftest' makes one deliberate null call through the patched overload and reports " +
                "whether its stack was captured (it is never counted as a game draw). READ 'installed' FIRST: " +
                "installed=false means nullCalls=0 is blindness, not health.",
            ResultDescription =
                "installed, installError, armed, nullCalls, worldLoadsSeen (finalized TEST games observed while armed, since reset), distinctStacks, droppedStacks, unsampledCalls, byCaller (caller -> " +
                "count, the first frame above GUI/Harmony), stacks (top N: count, caller, frames, " +
                "byProgramState, duringLongEvent, worldLoad (calls in a non-Entry state or a long event), firstAt/lastAt/installedAt/now in seconds on the probe's own clock). " +
                "'selftest' instead returns installed, armed, target, captured, frames, error, nullCalls.")]
        public static Task<object> NullTexProbe(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "'get' (default), 'arm', 'disarm', 'reset' or 'selftest'.")]
            string action = "get",
            [ToolParameter(Description = "How many of the most frequent stacks to return (default 10).")]
            int top = 10)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var act = (action ?? "get").Trim().ToLowerInvariant();
            if (act != "get" && act != "arm" && act != "disarm" && act != "reset" && act != "selftest")
                return Task.FromResult(Fail("Unknown action '" + action + "'. Use 'get', 'arm', 'disarm', 'reset' or 'selftest'."));
            JawaBenchNullTextureProbe.Install();
            if (!JawaBenchNullTextureProbe.Installed && act != "get")
                return Task.FromResult(Fail("The probe is not installed, so '" + act + "' would do nothing.",
                    new { installError = JawaBenchNullTextureProbe.InstallError }));
            if (act == "selftest") return Task.FromResult(JawaBenchNullTextureProbe.Selftest());
            if (act == "arm" && JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies)
                return Task.FromResult(Fail("The null texture probe records only in TEST."));
            if (act == "arm") JawaBenchNullTextureProbe.Armed = true;
            else if (act == "disarm") JawaBenchNullTextureProbe.Armed = false;
            else if (act == "reset") JawaBenchNullTextureProbe.Reset();
            return Task.FromResult(JawaBenchNullTextureProbe.Snapshot(top));
        }
    }
}
