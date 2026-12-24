// JawaBenchNullTextureProbe.cs - who passes a null texture to GUI.DrawTexture?
// (WORLD_NULLTEX_FLOOD_HUNT_STACKLESS_SO_FAR)
//
// THE SYMPTOM. On the full list, Player.log filled with "null texture passed to GUI.DrawTexture"
// (19,519 lines in the worldlook3 load on RimWorld 1.6, which hit Verse's message cap twice). The probe counts
// those warnings and names the managed callers, sorted by count.
//
// WHERE THE LINE COMES FROM (decompiled UnityStubs.dll, RimWorld 1.7.5041). Every public GUI.DrawTexture overload
// goes to the private GUI.DrawTextureImpl(Rect, Texture, ScaleMode, Color), and every DrawTextureWithTexCoords
// overload to DrawTextureWithTexCoordsImpl(Rect, Texture, Rect). Each of the two calls Debug.LogWarning with
// "null texture passed to GUI.<its public name>" on a Repaint event with a Unity-null texture.
//
// WHY THE PROBE LISTENS TO THE LOG AND PATCHES NEITHER METHOD. The runtime puts a hot DrawTextureImpl inside its
// callers, and a Harmony patch that comes later never runs for them: on the game's own runtime a warm caller gave
// 0 of 1000 null draws (2026-12-23). The caller of a flood is hot, and this probe installs late. The warning itself
// goes through Application.logMessageReceivedThreaded, on the thread and under the stack of the draw call, so one
// listener sees each warning from each method. Install reads the bodies of UnityEngine.GUI for the warning text and
// refuses by name when no method holds it: then a count of 0 would mean nothing.
// Test on the real engine files: src/RimMandrake/bridgetools/selftest_null_texture_probe_engine.py.
//
// BLIND WHEN MUTED. At 10,000 messages Verse sets Debug.unityLogger.logEnabled = false. The engine then writes no
// warning and the probe counts none; `muted` says so.
//
// INSTALL. Lazily on the first jawa/ call (JawaBenchInit), like the arg guard: RimBridge reads
// companion tools from metadata, so nothing here runs earlier. It records only in TEST and walks
// at most 16 stacks per second. A draw that writes no warning costs nothing.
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
        // Also the start of "... GUI.DrawTextureWithTexCoords".
        internal const string Warning = "null texture passed to GUI.DrawTexture";
        internal const string Target = "Application.logMessageReceivedThreaded, messages that start with '" + Warning + "'";
        internal const int MaxStacks = 64;     // distinct stacks kept; later new ones only counted
        internal const int MaxFrames = 14;     // frames kept per stack, after the GUI/Harmony frames
        private const double StackIntervalS = 1.0 / 16;

        internal static bool Installed;
        internal static string InstallError;
        internal static List<string> Writers = new List<string>();   // the UnityEngine.GUI methods that hold the warning
        internal static volatile bool Armed = true;
        internal static bool Active => Armed && !JawaBenchCompanionSafety.CurrentPolicy.DenyCampaignFamilies;
        internal static long NullCalls;        // every warning while active, with or without a sample
        internal static long DroppedStacks;    // null calls whose (new) stack did not fit MaxStacks
        private static long _unsampledCalls;
        private static double _nextStackAt;
        internal static long RecordErrors;
        internal static string LastRecordError;
        internal static bool Muted => !UnityEngine.Debug.unityLogger.logEnabled;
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
                    Writers = WarningWriters();
                    var finalize = AccessTools.Method(typeof(Game), nameof(Game.FinalizeInit));
                    if (Writers.Count == 0 || finalize == null)
                    {
                        InstallError = Writers.Count == 0
                            ? "no method of UnityEngine.GUI writes \"" + Warning + "\" - the engine changed the warning"
                            : "Verse.Game.FinalizeInit not found";
                        Log.Warning("[JawaBench] null-texture probe NOT installed: " + InstallError);
                        return;
                    }
                    new Harmony("mandrake.jawabench.nulltextureprobe").Patch(finalize, postfix: new HarmonyMethod(
                        typeof(JawaBenchNullTextureProbe).GetMethod(nameof(WorldLoaded), BindingFlags.Static | BindingFlags.NonPublic)));
                    Application.logMessageReceivedThreaded += OnLog;
                    Installed = true;
                    InstalledAt = Now;
                    Log.Message("[JawaBench] null-texture probe installed on " + Target + " (written by " +
                                string.Join(", ", Writers) + "), armed=" + Active + ". Read it with jawa/nulltex_probe.");
                }
                catch (Exception e)
                {
                    InstallError = e.GetType().Name + ": " + e.Message;
                    Log.Warning("[JawaBench] null-texture probe NOT installed: " + InstallError);
                }
            }
        }

        private static List<string> WarningWriters() =>
            typeof(GUI).GetMethods(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly)
                .Where(m => m.GetMethodBody() != null && PatchProcessor.ReadMethodBody(m)
                    .Any(op => op.Value is string text && text.StartsWith(Warning, StringComparison.Ordinal)))
                .Select(m => "GUI." + m.Name).ToList();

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

        // Any thread, inside the engine's own log dispatch: it must not log.
        private static void OnLog(string text, string stackTrace, LogType type)
        {
            if (text == null || !text.StartsWith(Warning, StringComparison.Ordinal)) return;
            try
            {
                if (_selftestActive) _selftestFrames = WalkStack(out _);
                else if (Active) Record();
            }
            catch (Exception e)
            {
                Interlocked.Increment(ref RecordErrors);
                LastRecordError = e.GetType().Name + ": " + e.Message;
            }
        }

        // Thread-static: only the bridge thread running the selftest sees it set, so the game's own
        // draws on the main thread always count.
        [ThreadStatic] private static bool _selftestActive;
        [ThreadStatic] private static List<string> _selftestFrames;

        // One deliberate null draw through the public GUI.DrawTexture, so a 0 from 'get' can be told from blindness.
        // It writes one real warning to Player.log, has its stack walked, and never counts in nullCalls or byCaller.
        internal static object Selftest()
        {
            string error = null;
            List<string> frames = null;
            var before = Event.current;     // thread-static in the engine: the game's own event is not touched
            _selftestActive = true;
            _selftestFrames = null;
            try
            {
                Event.current = new Event { type = EventType.Repaint };
                JawaBenchNullTexSelftestCaller.Fire();
            }
            catch (Exception e) { error = e.GetType().Name + ": " + e.Message; }
            finally
            {
                Event.current = before;
                frames = _selftestFrames;
                _selftestActive = false;
                _selftestFrames = null;
            }
            if (frames == null && error == null)
                error = Muted ? "Verse's message cap has turned Unity's logger off: no warning is written"
                              : "the null draw wrote no warning that reached the probe";
            string own = typeof(JawaBenchNullTexSelftestCaller).FullName + ".";
            return new
            {
                installed = Installed,
                armed = Active,
                muted = Muted,
                target = Target,
                writers = Writers,
                captured = frames != null && frames.Any(f => f.StartsWith(own, StringComparison.Ordinal)),
                frames,
                error,
                nullCalls = Interlocked.Read(ref NullCalls)
            };
        }

        // True for frames that are the draw call and its warning: the GUI and log classes of the engine, a Harmony
        // replacement (its DeclaringType is null or a DMD wrapper), HarmonyLib, and this probe.
        private static readonly string[] PlumbingSpaces =
            { "HarmonyLib.", "MonoMod.", "Waylith.Logging.", "Brutal.Logging.", "Microsoft.Extensions.Logging." };

        internal static bool IsPlumbing(MethodBase m)
        {
            var t = m?.DeclaringType;
            if (t == null) return true;
            string n = t.FullName ?? t.Name ?? "";
            return t == typeof(GUI) || t == typeof(UnityEngine.Debug) || t == typeof(Application)
                   || t == typeof(JawaBenchNullTextureProbe)
                   || PlumbingSpaces.Any(s => n.StartsWith(s, StringComparison.Ordinal))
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
                    writers = Writers,
                    armed = Active,
                    muted = Muted,
                    installedAt = InstalledAt,
                    now = Now,
                    nullCalls = Installed ? Interlocked.Read(ref NullCalls) : (long?)null,   // not installed is no count, never 0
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
        [MethodImpl(MethodImplOptions.NoInlining | MethodImplOptions.NoOptimization)]
        internal static void Fire() => GUI.DrawTexture(new Rect(0f, 0f, 1f, 1f), null);
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/nulltex_probe",
            Description =
                "Sample the managed callers behind 'null texture passed to GUI.DrawTexture' warnings (also " +
                "GUI.DrawTextureWithTexCoords). A listener on Unity's log event counts each warning the engine writes, whatever " +
                "draw overload it came from, and samples at most 16 stacks per second. Recording is off under CAMPAIGN. " +
                "'get' (default) reads; 'arm' / 'disarm' toggle recording in TEST; 'reset' clears the counts; 'selftest' " +
                "makes one deliberate null GUI.DrawTexture call (it writes one warning to Player.log) and reports whether its " +
                "stack was captured (it is never counted as a game draw). READ 'installed' FIRST: installed=false means the " +
                "engine has no such warning to listen for (installError names what is missing) and nullCalls is null, not 0. " +
                "muted=true means Verse's 10,000-message cap has turned Unity's logger off: null draws since then are not counted.",
            ResultDescription =
                "installed, installError, target, writers (the GUI methods that hold the warning), armed, muted, nullCalls, worldLoadsSeen (finalized TEST games observed while armed, since reset), distinctStacks, droppedStacks, unsampledCalls, byCaller (caller -> " +
                "count, the first frame above the engine's GUI and log frames), stacks (top N: count, caller, frames, " +
                "byProgramState, duringLongEvent, worldLoad (calls in a non-Entry state or a long event), firstAt/lastAt/installedAt/now in seconds on the probe's own clock). " +
                "'selftest' instead returns installed, armed, muted, target, writers, captured, frames, error, nullCalls.")]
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
