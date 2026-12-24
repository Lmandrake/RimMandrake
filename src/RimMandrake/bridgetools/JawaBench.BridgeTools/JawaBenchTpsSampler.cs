// JawaBenchTpsSampler.cs - TPS is measured all the time, not investigated
// (BRIDGE_TPS_REGULAR_REPORT_1, rebuilt by BRIDGE_TPS_CAPTURE_FIXES_1).
//
// Owner, 2026-10-10: he regularly sees very slow (and fast) TPS that agents later "cannot reproduce".
// So the companion keeps a standing record that answers "was it slow at 3 pm, and why".
//
// HOW IT STARTS (item 1) - at game load, with NO bridge call
//   RimBridgeServer, once play data has loaded (Root_Update_Patch -> RimBridgeStartup.OnRuntimeReady ->
//   RimBridgeCapabilities.Initialize -> RimBridgeExtensionDiscovery.BuildProviders, decompiled from the
//   installed RimBridgeServer.dll 2026-10-10), calls Activator.CreateInstance on every companion type that
//   declares an INSTANCE [Tool] method. JawaBenchTpsTools is such a type; its constructor calls Install().
//   So the sampler starts at the main menu of every launch that has brrainz.rimbridgeserver active,
//   before anyone connects. (That first executed code also fires the module initializer, so the
//   JawaBenchInit lines and the other lazily-installed patches now install at load too.)
//
// WHAT IT RECORDS - all through JawaBenchTpsWriter (ordered, bounded, session-named segments)
//   session   once per process: pid, build, engine, mod count/digest; full manifest in session_<id>.json
//   game/menu each time a game is entered (with the save name) or left
//   sample    one WINDOW per ~5 real s of play (JawaBenchTpsMath.FrameAccumulator): ratio against
//             expected ticks integrated frame by frame, raw wall TPS, paused/explained/stall/ambiguous
//             seconds, fps, worst frame gap, tick-work share, coarse attribution (JawaBenchTpsProfiler),
//             writer health
//   incident  every frame gap > GapSeconds: stall (unexplained) or longevent (save / long event), with
//             the context below. Recovered stalls are KEPT - nothing is discarded for being long.
//   context   every 60 s of play: maps (id, size, biome, pawns, things), heap, process memory (private, working
//             set, Unity native/gfx), process uptime and Verse.Log counts (JawaBenchSessionHealth.cs)
//   silence / resumed   from the watchdog thread (JawaBenchTpsWatchdog) when the main thread stops
//   shutdown  on Application.quitting, after which the writer is drained and Player.log archived
//   error     the sampler disabled itself after an exception (it never retries every frame)
//   log       a Player.log was archived to tps/logs (Player-prev.log at start = the PREVIOUS session,
//             which is how a crashed session's log survives the next launch)
//
// SETTINGS - the companion is not a mod and has no settings screen, so the Mod Settings rule is met by
//   JawaBench/tps/tps_settings.json, written with the shipped defaults on first start: sampler,
//   attribution, watchdog, archivePlayerLog on/off, retentionDays, retentionMB, logRetentionMB.
//   All-off degrades to "no record", never to an error.
//
// ⛔ Main-thread patches never throw into the game loop: any exception disables the sampler, writes an
//    `error` line, and is reported by jawa/tps_report.
// HOOK DISCIPLINE (TPS_HOOKS_HARDEN_REENTRY_AND_LATE_GUARDS): every hook enters through a JawaBenchHookGuard -
//    thread check FIRST (UnityData.IsInMainThread, decompiled 1.6), then nesting, then the body inside try/catch;
//    per-invocation values ride in the guard's Scope (__state), never in statics; every scope closes in a void
//    FINALIZER (runs on the original's exception too, and leaves that exception to propagate unchanged); a
//    postfix only COUNTS a skipped original (__runOriginal). Coverage per hook is in jawa/tps_report `hooks`.
//
// Doc: design/RimMandrake/tps_record.md

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using Verse;
using M = JawaBench.BridgeTools.JawaBenchTpsMath;
using W = JawaBench.BridgeTools.JawaBenchTpsWriter;
using WD = JawaBench.BridgeTools.JawaBenchTpsWatchdog;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchTpsSampler
    {
        private static readonly object Gate = new object();
        private static readonly M.WindowRing Ring = new M.WindowRing();
        private static readonly List<M.StreakWindow> Streak = new List<M.StreakWindow>();   // unbroken run windows

        internal static bool Installed;
        /// <summary>The LoadGame hook is in place. It is an optional target: without it the sampler runs "partial" and
        /// every loaded game carries no save name, so the campaign gate must read the save as unknown.</summary>
        internal static bool LoadHooked;
        internal static string InstallError, RuntimeError, StartedUtc, StartedBy, RecordDir, SettingsNote;
        /// <summary>complete | partial | failed | disabled (MUST 16), with the per-target detail.</summary>
        internal static string InstallStatus = "not-attempted", InstallDetail;
        internal static JawaBenchTpsSettings Settings = new JawaBenchTpsSettings();
        internal static int Windows, Incidents;
        private static bool _attempted;
        internal static readonly string Session = Guid.NewGuid().ToString("N");

        // ---- main-thread state ------------------------------------------------------------------
        private static readonly M.FrameAccumulator Acc = new M.FrameAccumulator();
        private static bool _gameEntered;
        internal static readonly JawaBenchTpsLifecycle Life = new JawaBenchTpsLifecycle(JawaBenchTpsProfiler.Stages);
        internal static readonly JawaBenchTpsExplained Explained = new JawaBenchTpsExplained();
        private static double _lastSim, _lastContext = -1, _lastMarker;
        // Per-hook guards. Root/TMU reject nesting (a nested frame or tick-update would overwrite the window); long
        // events and saves nest legitimately (a save inside a long event), so their guards allow it.
        internal static readonly JawaBenchHookGuard GRoot = new JawaBenchHookGuard("Root.Update", false);
        internal static readonly JawaBenchHookGuard GTmu = new JawaBenchHookGuard("TickManagerUpdate", false);
        internal static readonly JawaBenchHookGuard GLe = new JawaBenchHookGuard("LongEventsUpdate", true);
        internal static readonly JawaBenchHookGuard GSave = new JawaBenchHookGuard("SaveGame", true);
        internal static readonly JawaBenchHookGuard GLoad = new JawaBenchHookGuard("LoadGame", true);
        internal static JawaBenchHookGuard[] Guards => new[] { GRoot, GTmu, GLe, GSave, GLoad };
        private static bool OnMain() { try { return UnityData.IsInMainThread; } catch { return false; } }
        private static string _logPath;     // cached on the main thread at install: ProcessExit may run elsewhere

        internal static void Install(string startedBy)
        {
            lock (Gate)
            {
                if (_attempted) return;
                _attempted = true;
                try
                {
                    RecordDir = Path.Combine(Path.Combine(GenFilePaths.SaveDataFolderPath, "JawaBench"), "tps");
                    Directory.CreateDirectory(RecordDir);
                    Settings = JawaBenchTpsSettings.Load(RecordDir, out SettingsNote);
                    if (!Settings.Sampler || !JawaBenchCompanionSafety.PolicyNow().TpsSampler)
                    {
                        InstallError = !Settings.Sampler ? "disabled by tps_settings.json (sampler: false)" : "disabled by the profile policy";
                        InstallStatus = "disabled";
                        Log.Message("[JawaBench] TPS sampler OFF by " + Path.Combine(RecordDir, "tps_settings.json"));
                        return;
                    }
                    W.RetentionDays = Settings.RetentionDays;
                    W.RetentionCapBytes = (long)(Settings.RetentionMB * 1048576.0);
                    W.LogRetentionCapBytes = (long)(Settings.LogRetentionMB * 1048576.0);
                    int pid = System.Diagnostics.Process.GetCurrentProcess().Id;
                    try { _logPath = UnityEngine.Application.consoleLogPath; } catch { }
                    W.Start(RecordDir, Session, pid, deferThread: true);   // thread starts in the finally below (W.Go)
                    StartedBy = startedBy;
                    StartedUtc = W.Utc();

                    // MUST 16: resolve every target, then patch; any failure rolls back THIS recorder's patches
                    // (UnpatchAll of our own Harmony id only) - a half-installed sampler never runs.
                    const string hid = "mandrake.jawabench.tps";
                    var h = new Harmony(hid);
                    var self = typeof(JawaBenchTpsSampler);
                    Func<string, HarmonyMethod> hm = n => new HarmonyMethod(self.GetMethod(n, BindingFlags.Static | BindingFlags.NonPublic));
                    var targets = new List<JawaBenchTpsInstall.Target>
                    {
                        new JawaBenchTpsInstall.Target("TickManagerUpdate", true, () => AccessTools.Method(typeof(TickManager), nameof(TickManager.TickManagerUpdate))),
                        new JawaBenchTpsInstall.Target("Root.Update", true, () => AccessTools.Method(typeof(Root), nameof(Root.Update))),
                        new JawaBenchTpsInstall.Target("LongEventsUpdate", false, () => AccessTools.Method(typeof(LongEventHandler), nameof(LongEventHandler.LongEventsUpdate))),
                        new JawaBenchTpsInstall.Target("SaveGame", false, () => AccessTools.Method(typeof(GameDataSaveLoader), nameof(GameDataSaveLoader.SaveGame), new[] { typeof(string) })),
                        new JawaBenchTpsInstall.Target("LoadGame", false, () => AccessTools.Method(typeof(GameDataSaveLoader), nameof(GameDataSaveLoader.LoadGame), new[] { typeof(string) })),
                    };
                    InstallStatus = JawaBenchTpsInstall.Run(targets, (name, m) =>
                    {
                        var mi = (MethodInfo)m;
                        switch (name)
                        {
                            case "TickManagerUpdate": h.Patch(mi, prefix: hm(nameof(TmuPrefix)), postfix: hm(nameof(TmuPostfix)), finalizer: hm(nameof(TmuFinalizer))); break;
                            case "Root.Update": h.Patch(mi, prefix: hm(nameof(RootPrefix)), finalizer: hm(nameof(RootFinalizer))); break;
                            case "LongEventsUpdate": h.Patch(mi, prefix: hm(nameof(LePrefix)), finalizer: hm(nameof(LeFinalizer))); break;
                            case "SaveGame": h.Patch(mi, prefix: hm(nameof(SavePrefix)), finalizer: hm(nameof(SaveFinalizer))); break;
                            case "LoadGame": h.Patch(mi, prefix: hm(nameof(LoadPrefix)), finalizer: hm(nameof(LoadFinalizer))); LoadHooked = true; break;
                        }
                    }, () => h.UnpatchAll(hid), out InstallDetail);
                    if (InstallStatus == "failed")
                    {
                        InstallError = "install failed, rolled back: " + InstallDetail;
                        W.Enqueue("error", "\"where\":\"install\",\"status\":\"failed\",\"error\":" + W.Json(InstallDetail));
                        Log.Warning("[JawaBench] TPS sampler NOT installed: " + InstallDetail);
                        return;
                    }
                    // per-profile POLICY (JawaBenchSafetyCore): attribution stays on in campaign because it explains a slowdown
                    if (Settings.Attribution && JawaBenchCompanionSafety.PolicyNow().TpsAttribution) JawaBenchTpsProfiler.Install();
                    if (Settings.Watchdog) { JawaBenchStallProbe.Install(); WD.Start(RecordDir); }
                    try { UnityEngine.Application.quitting += OnQuit; } catch { }
                    try { AppDomain.CurrentDomain.ProcessExit += (s, e) => OnQuit(); } catch { }
                    Installed = true;

                    WriteSessionStart(pid);
                    if (Settings.ArchivePlayerLog) ArchivePrevLog();
                    Log.Message("[JawaBench] TPS sampler installed (" + startedBy + "): session " + Session + " pid " + pid +
                                " -> " + W.CurrentPath + (Settings.Attribution ? "; attribution " + JawaBenchTpsProfiler.PatchedStages +
                                " stages" : "; attribution off") + (JawaBenchTpsProfiler.InstallError != null ? " (" + JawaBenchTpsProfiler.InstallError + ")" : ""));
                }
                catch (Exception e)
                {
                    InstallError = e.GetType().Name + ": " + e.Message;
                    InstallStatus = "failed";
                    try { new Harmony("mandrake.jawabench.tps").UnpatchAll("mandrake.jawabench.tps"); } catch { }
                    try { JawaBenchTpsProfiler.Rollback(); } catch { }
                    try { W.Enqueue("error", "\"where\":\"install\",\"status\":\"failed\",\"error\":" + W.Json(InstallError)); } catch { }
                    Log.Warning("[JawaBench] TPS sampler NOT installed: " + InstallError);
                }
                finally
                {
                    // JAWABENCH_TPSSTARTUP_HARDEN_REMAINING_BG_JIT: every row so far (session, start marker, or the install
                    // error) is written HERE, on the installing thread, which also compiles the writer's code; only then
                    // does the writer thread start. No-op if the record was never opened (sampler disabled).
                    try { W.Go(); } catch { }
                }
            }
        }

        // ---- session metadata (item 6) -----------------------------------------------------------
        private static void WriteSessionStart(int pid)
        {
            string build = "unknown", engine = "unknown", modDigest = "unmeasured";
            int modCount = -1;
            var mods = new List<string>();
            try
            {
                var attr = typeof(JawaBenchTpsSampler).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>();
                if (attr != null) { string v = attr.InformationalVersion; int p = v.IndexOf('+'); build = p >= 0 ? v.Substring(p + 1) : v; if (build.Length > 12) build = build.Substring(0, 12); }
            }
            catch { }
            try { engine = RimWorld.VersionControl.CurrentVersionStringWithRev; } catch { }
            string modOrderDigest = "unmeasured";
            var modVersions = new List<string>();
            try
            {
                var running = LoadedModManager.RunningModsListForReading;
                mods = running.Select(m => m.PackageId ?? "").ToList();
                modCount = mods.Count;
                foreach (var m in running)
                {
                    string ver = "";
                    try { ver = m.ModMetaData?.ModVersion ?? ""; } catch { }
                    modVersions.Add(ver);
                }
                modDigest = Fnv(string.Join(",", mods.OrderBy(x => x, StringComparer.Ordinal)));
                // SHOULD 3: the LOAD ORDER is part of the identity (the sorted digest erased it), and so are versions
                modOrderDigest = Fnv(string.Join(",", mods.Select((id, i) => id + "@" + modVersions[i])));
            }
            catch { }
            // SHOULD 3: the actual patch chains on the targets the record measures (owner, kind, priority, patch
            // method) - candidate evidence for a hot stage, never a culprit by itself.
            string chains = "{}";
            try
            {
                var tg = new Dictionary<string, MethodBase>
                {
                    { "TickManagerUpdate", AccessTools.Method(typeof(TickManager), nameof(TickManager.TickManagerUpdate)) },
                    { "DoSingleTick", AccessTools.Method(typeof(TickManager), nameof(TickManager.DoSingleTick)) },
                    { "TickList.Tick", AccessTools.Method(typeof(TickList), nameof(TickList.Tick)) },
                    { "Map.MapPreTick", AccessTools.Method(typeof(Map), nameof(Map.MapPreTick)) },
                    { "Map.MapPostTick", AccessTools.Method(typeof(Map), nameof(Map.MapPostTick)) },
                    { "MapComponentTick", AccessTools.Method(typeof(MapComponentUtility), nameof(MapComponentUtility.MapComponentTick)) },
                    { "GameComponentTick", AccessTools.Method(typeof(GameComponentUtility), nameof(GameComponentUtility.GameComponentTick)) },
                    { "Root.Update", AccessTools.Method(typeof(Root), nameof(Root.Update)) },
                };
                var parts = new List<string>();
                foreach (var kv in tg)
                {
                    if (kv.Value == null) continue;
                    var info = Harmony.GetPatchInfo(kv.Value);
                    if (info == null) { parts.Add(W.Json(kv.Key) + ":[]"); continue; }
                    var rows = new List<string>();
                    Action<string, IEnumerable<Patch>> add = (k, ps) =>
                    {
                        foreach (var pt in ps.OrderByDescending(x => x.priority).ThenBy(x => x.index))
                            rows.Add("[" + W.Json(k) + "," + W.Json(pt.owner) + "," + pt.priority + "," +
                                     W.Json((pt.PatchMethod?.DeclaringType?.FullName ?? "?") + "." + (pt.PatchMethod?.Name ?? "?")) + "]");
                    };
                    add("prefix", info.Prefixes); add("postfix", info.Postfixes);
                    add("transpiler", info.Transpilers); add("finalizer", info.Finalizers);
                    parts.Add(W.Json(kv.Key) + ":[" + string.Join(",", rows) + "]");
                }
                chains = "{" + string.Join(",", parts) + "}";
            }
            catch (Exception e) { chains = "{\"error\":" + W.Json(e.GetType().Name + ": " + e.Message) + "}"; }
            string owners = "{}";
            try
            {
                var counts = new Dictionary<string, int>();
                foreach (var m in Harmony.GetAllPatchedMethods())
                {
                    var info = Harmony.GetPatchInfo(m);
                    if (info == null) continue;
                    foreach (var o in info.Owners) counts[o] = counts.TryGetValue(o, out var n) ? n + 1 : 1;
                }
                owners = "{" + string.Join(",", counts.OrderByDescending(kv => kv.Value).Select(kv => W.Json(kv.Key) + ":" + kv.Value)) + "}";
            }
            catch { }
            string logPath = _logPath ?? "";
            W.Enqueue("session", "\"pid\":" + pid + ",\"startedBy\":" + W.Json(StartedBy) + ",\"build\":" + W.Json(build) +
                                 ",\"engine\":" + W.Json(engine) + ",\"mods\":" + modCount + ",\"modDigest\":\"" + modDigest + "\"" +
                                 ",\"modOrderDigest\":\"" + modOrderDigest + "\"" +
                                 ",\"playerLog\":" + W.Json(logPath) + ",\"settings\":" + Settings.ToJson() + ",\"settingsNote\":" + W.Json(SettingsNote) +
                                 ",\"install\":{\"sampler\":" + W.Json(InstallStatus) + ",\"samplerDetail\":" + W.Json(InstallDetail) +
                                 ",\"attribution\":" + W.Json(Settings.Attribution ? JawaBenchTpsProfiler.InstallStatus : "disabled") +
                                 ",\"attributionDetail\":" + W.Json(JawaBenchTpsProfiler.InstallDetail) +
                                 ",\"watchdog\":" + (Settings.Watchdog ? "\"started\"" : "\"disabled\"") + "}" +
                                 ",\"segment\":" + W.Json(Path.GetFileName(W.CurrentPath)));
            // JAWABENCH_TPSSTARTUP_HARDEN_REMAINING_BG_JIT: the manifest file is written once startup is idle (the same
            // pump as the Player-prev archive), never on a threadpool thread while the main thread is still patching.
            // If the game quits before that, OnQuit writes it inline.
            Interlocked.Exchange(ref _pendingManifest, () =>
            {
                try
                {
                    File.WriteAllText(Path.Combine(RecordDir, "session_" + Session + ".json"),
                        "{\"session\":\"" + Session + "\",\"pid\":" + pid + ",\"build\":" + W.Json(build) + ",\"engine\":" + W.Json(engine) +
                        ",\"modDigest\":\"" + modDigest + "\",\"modOrderDigest\":\"" + modOrderDigest + "\"" +
                        ",\"mods\":[" + string.Join(",", mods.Select(W.Json)) + "]" +
                        ",\"modVersions\":[" + string.Join(",", modVersions.Select(W.Json)) + "]" +
                        ",\"settings\":" + Settings.ToJson() +
                        ",\"patchChains\":" + chains +
                        ",\"harmonyOwners\":" + owners + "}\n");
                }
                catch (Exception e) { W.Enqueue("error", "\"where\":\"manifest\",\"error\":" + W.Json(e.Message)); }
            });
            Marker("start");
        }

        private static string Fnv(string text)
        {
            unchecked
            {
                uint hsh = 2166136261;
                foreach (char c in text) { hsh ^= c; hsh *= 16777619; }
                return hsh.ToString("x8");
            }
        }

        /// <summary>A Player.log line that joins the log to the record: session, pid, seq, utc.</summary>
        private static void Marker(string why)
        {
            try
            {
                long seq = W.Enqueue("marker", "\"why\":" + W.Json(why));
                Log.Message("[JawaBench] TPS marker " + why + ": session " + Session + " seq " + (seq < 0 ? "DROPPED (writer full)" : seq.ToString(CultureInfo.InvariantCulture)) + " utc " + W.Utc());
            }
            catch { }
        }

        private static void ArchivePrevLog()
        {
            try
            {
                string cur = _logPath;
                if (string.IsNullOrEmpty(cur)) return;
                string prev = Path.Combine(Path.GetDirectoryName(cur), "Player-prev.log");
                if (!File.Exists(prev)) return;
                DateTime mt = File.GetLastWriteTimeUtc(prev);
                string stamp = mt.ToString("yyyyMMdd'T'HHmmss'Z'", CultureInfo.InvariantCulture);
                string name = "Player-prev_" + stamp + ".log", from = PreviousSession(mt);
                // JAWABENCH_TPS_ARCHIVE_DIAGNOSE_STARTUP_CRASH: this runs at bridge-registration, while the main thread is
                // still installing Harmony patches (awareness, safety, arg guard right after this, other mods' startup).
                // A background hash started now JIT-compiled SHA256Managed.HashFinal concurrently and crashed mono
                // natively. Compile the hash path HERE on the main thread, and start the copy only once startup is idle.
                W.WarmHash();
                Interlocked.Exchange(ref _pendingArchive, () => W.ArchiveLog(prev, name, from));
            }
            catch { }
        }

        /// <summary>Seconds of continuous no-long-event frames before a deferred archive may start.</summary>
        internal const double ArchiveIdleSeconds = 10;
        private static Action _pendingArchive;   // set by Install (any thread), taken by the main-thread pump; Interlocked both ways
        private static Action _pendingManifest;  // same contract; the pump runs it on the threadpool, OnQuit inline
        private static double _idleSince = -1;            // main thread only

        /// <summary>Main thread, once per frame (RootFinalizer, after every early return): start the deferred startup work
        /// (session manifest file, Player-prev archive) after <see cref="ArchiveIdleSeconds"/> of frames with no long event (startup's static constructors and
        /// patching run inside long events). Runs whether or not the sampler body is healthy - a fault must not cost the
        /// previous session's log. If the game quits first the archive is skipped - best effort, as before. Never throws.</summary>
        private static void PumpIdleSafe()
        {
            if (Volatile.Read(ref _pendingArchive) == null && Volatile.Read(ref _pendingManifest) == null) return;
            try
            {
                if (!OnMain()) return;
                bool busy = LongEventHandler.ShouldWaitForEvent || LongEventHandler.AnyEventNowOrWaiting;
                PumpArchive(WD.Now, busy);
            }
            catch (Exception e)
            {
                // drop the work rather than throw every frame; say so on the record
                Interlocked.Exchange(ref _pendingArchive, null);
                Interlocked.Exchange(ref _pendingManifest, null);
                try { W.Enqueue("error", "\"where\":\"idle-pump\",\"error\":" + W.Json(e.GetType().Name + ": " + e.Message)); } catch { }
            }
        }

        private static void PumpArchive(double now, bool busy)
        {
            if (busy) { _idleSince = -1; return; }
            if (_idleSince < 0) { _idleSince = now; return; }
            if (now - _idleSince < ArchiveIdleSeconds) return;
            var m = Interlocked.Exchange(ref _pendingManifest, null);
            if (m != null) ThreadPool.QueueUserWorkItem(_ => m());
            var a = Interlocked.Exchange(ref _pendingArchive, null);
            if (a != null) a();
        }

        /// <summary>The session whose heartbeat last changed closest before the previous log's last write (within
        /// 10 min): the session that log belongs to, recorded on the `log` row (MUST 12).</summary>
        private static string PreviousSession(DateTime logMtimeUtc)
        {
            try
            {
                string best = null;
                double bestGap = 600;
                foreach (var f in new DirectoryInfo(RecordDir).GetFiles("hb_*.json"))
                {
                    string sid = Path.GetFileNameWithoutExtension(f.Name).Substring(3);
                    if (sid == Session) continue;
                    double gap = Math.Abs((logMtimeUtc - f.LastWriteTimeUtc).TotalSeconds);
                    if (gap < bestGap) { bestGap = gap; best = sid; }
                }
                return best;
            }
            catch { return null; }
        }

        private static int _quit;

        private static void OnQuit()
        {
            if (Interlocked.Exchange(ref _quit, 1) == 1) return;
            try
            {
                // MUST 16: intent, bounded drain, bounded log copy, then a completion row that says what finished.
                // No Unity API here: ProcessExit can call this off the main thread (the log path was cached).
                var m = Interlocked.Exchange(ref _pendingManifest, null);   // quit before startup went idle: write it now
                if (m != null) m();
                string cur = _logPath;
                W.Shutdown("\"windows\":" + Windows + ",\"incidents\":" + Incidents,
                           Settings.ArchivePlayerLog && !string.IsNullOrEmpty(cur)
                               ? (Func<string>)(() => W.ArchiveLogNow(cur, "Player_" + W.Utc().Replace(":", "").Replace("-", "").Substring(0, 15) + "Z_" + Session.Substring(0, 8) + ".log", Session))
                               : null,
                           2000, 3000);
            }
            catch { }
        }

        private static void Fail(string where, Exception e)
        {
            RuntimeError = where + ": " + e.GetType().Name + ": " + e.Message;
            try { W.Enqueue("error", "\"where\":" + W.Json(where) + ",\"error\":" + W.Json(e.GetType().Name + ": " + e.Message)); } catch { }
            try { Log.Warning("[JawaBench] TPS sampler disabled after an exception: " + RuntimeError); } catch { }
        }

        // ---- Root.Update: heartbeat, menu/game transitions, long-event time (every frame) --------
        // The heartbeat is INSIDE the boundary now (GPT metrics review 2.3): WD.Beat is the first statement of the try,
        // and a Beat that threw would disable the sampler visibly instead of escaping into Root.Update.
        private static void RootPrefix(out JawaBenchHookGuard.Scope __state)
        {
            __state = default(JawaBenchHookGuard.Scope);
            bool main = OnMain();
            if (main) { try { JawaBenchHeadless.FrameStart(); } catch (Exception e) { try { GRoot.Fault("headless", e); } catch { } } }
            // The heartbeat runs even when the sampler body is disabled (a disabled sampler must not read as a silent
            // main thread), in its OWN boundary: a throwing Beat is a visible fault, never an exception in Root.Update.
            if (main) { try { WD.Beat(); } catch (Exception e) { try { GRoot.Fault("heartbeat", e); } catch { } } }
            // Keep the watcher's scene live even after RuntimeError (same reason as WD.Beat and WD.FrameEnded): a
            // frozen scene="loading" with live beats/frames triggers a false stuck_load kill after 600 s, and a frozen
            // scene="map" + paused=true masks unpauses and loads. A scene-read fault clears to "" (could_not_look).
            Game game = null;
            ProgramState programState = default(ProgramState);
            bool playing = false, sceneOk = false;
            if (main)
            {
                try
                {
                    game = Current.Game;
                    // A game is "entered" only once it is Playing WITH a world. Loading a save from inside a game creates a
                    // bare `new Game()` in the load's PreLoadAct (decompiled 1.6) while ProgramState still reads Playing;
                    // C3 live run 2026-10-10 saw that transient object take the load's save label (game 3, no windows)
                    // and the real loaded game arrive as an unlabelled game 4.
                    programState = Current.ProgramState;
                    playing = game != null && programState == ProgramState.Playing && game.World != null;
                    WD.SetScene(programState == ProgramState.MapInitializing ? "loading" :
                                programState == ProgramState.Entry ? "menu" :
                                playing ? (game.CurrentMap == null ? "no_map" : "map") : "");
                    sceneOk = true;
                }
                catch (Exception e) { try { WD.SetScene(""); GRoot.Note("scene", e); } catch { } }
            }
            try
            {
                if (!GRoot.TryEnter(main, out __state)) return;
                if (RuntimeError != null || !sceneOk) return;
                double now = WD.Now;
                Explained.RootPre(now);
                var ev = Life.OnFrame(game, playing, now);
                if (ev != JawaBenchTpsLifecycle.Event.None)
                {
                    WD.LastSave = "";     // game-scoped (MUST 6)
                    JawaBenchCompanionSafety.PolicyNow();
                    if (ev == JawaBenchTpsLifecycle.Event.Game) JawaBenchNullTextureProbe.OnPlaying(game);
                }
                if (!playing || ev == JawaBenchTpsLifecycle.Event.Game) JawaBenchCalmProfile.Frame();
                if (programState == ProgramState.Entry) JawaBenchCalm.OnMenuFrame();
                if (ev == JawaBenchTpsLifecycle.Event.Menu)
                {
                    _gameEntered = false;
                    Acc.Reset();
                    Explained.Reset();
                    BreakStreak();
                    W.Enqueue("menu", "\"programState\":\"" + Current.ProgramState + "\"");
                }
                if (!playing)
                {
                    if (game == null) WD.Set(WD.PMenu);
                    return;
                }
                if (ev == JawaBenchTpsLifecycle.Event.Game)
                {
                    _gameEntered = true;
                    Acc.Reset();
                    Explained.Reset();
                    BreakStreak();
                    _lastContext = -1;
                    var tm = game.tickManager;
                    W.Enqueue("game", "\"game\":" + Life.GameSeq + ",\"save\":" + W.Json(Life.SaveName) +
                                      ",\"ticksGame\":" + (tm != null ? tm.TicksGame : -1) +
                                      ",\"maps\":" + (game.Maps != null ? game.Maps.Count : 0));
                    Marker("game");
                }
            }
            catch (Exception e) { GRoot.Fault("root-prefix", e); Fail("root-prefix", e); }
        }

        /// <summary>Was the postfix; now a void finalizer so the Root scope closes even when Root.Update throws (the
        /// game's exception propagates unchanged). The frame-end bookkeeping runs only for a normal return.</summary>
        private static void RootFinalizer(JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            // JAWABENCH_TPSARCHIVE_FIX_SKIPPED_AFTER_FAULT: the deferred startup work is pumped on EVERY main-thread frame,
            // after the scope closed - including a frame whose Root.Update threw, a sampler that faulted (RuntimeError) and
            // a Root guard that disabled itself (__state not Valid). The early returns live in RootFinalizerCore, so they
            // leave only that method; a return inside a try here would have left this one and skipped the pump, losing
            // the crashed session's Player-prev.log to the next launch's overwrite.
            RootFinalizerCore(__state, __exception);
            PumpIdleSafe();
            TierFrameSafe();
        }

        // RIMMANDRAKE_MAKE_BRIDGE_PROBES_SAY_BLIND (c02.F9): the test tier's TTL and campaign-profile disarm run on EVERY
        // main-thread frame, like the pump. Inside RootFinalizerCore they sat after its early returns, so a sampler that had
        // faulted (RuntimeError) or a frame whose Root.Update threw left an armed test tier armed past its TTL and on a
        // campaign. A Frame that throws is recorded once and not called again.
        private static bool _tierFrameFaulted;
        private static void TierFrameSafe()
        {
            if (_tierFrameFaulted || !OnMain()) return;
            try { JawaBenchTpsTier.Frame(WD.Now); }
            catch (Exception e) { _tierFrameFaulted = true; Fail("tier-frame", e); }
        }

        private static void RootFinalizerCore(JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            try
            {
                if (!__state.Valid) { GRoot.Exit(__state); return; }
                GRoot.Exit(__state);
                WD.FrameEnded(__exception != null);
                if (__exception != null) { GRoot.NoteThrew(); return; }
                if (RuntimeError != null) return;
                bool waiting = LongEventHandler.ShouldWaitForEvent;
                WD.LastLongEvent = waiting || LongEventHandler.AnyEventNowOrWaiting;
                Explained.RootPost(waiting);
                WD.Set(WD.PGuiRender);
                try { WD.LastFocused = UnityEngine.Application.isFocused; } catch { }
                double now = WD.Now;
                if (now - _lastMarker >= 3600) { _lastMarker = now; if (now > 60) Marker("hourly"); }
            }
            catch (Exception e) { GRoot.Fault("root-finalizer", e); Fail("root-finalizer", e); }
        }

        // MUST 15: long-event and save scopes open in a prefix and close in a void FINALIZER, which runs whether
        // the original returned or threw and rethrows the original exception unchanged (Harmony 2.4.x; UNVERIFIED in
        // this build beyond the earlier decompile of 2.4.2's MethodCreator.AddFinalizers). The open/closed flag is
        // the guard Scope each invocation hands its own finalizer, so a nested long event can never close the outer.
        private static void LePrefix(out JawaBenchHookGuard.Scope __state)
        {
            __state = default(JawaBenchHookGuard.Scope);
            try
            {
                if (RuntimeError != null) { __state.Rejected = true; return; }
                if (!GLe.TryEnter(OnMain(), out __state)) return;
                if (!LongEventHandler.AnyEventNowOrWaiting) { GLe.Exit(__state); __state = default(JawaBenchHookGuard.Scope); __state.Rejected = true; return; }
                Explained.LongEventBegin(WD.Now);
                WD.Enter(WD.PLongEvent);
                __state.I0 = 1;     // phase entered
            }
            catch (Exception e) { GLe.Fault("le-prefix", e); Fail("le-prefix", e); }
        }

        private static void LeFinalizer(JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            try
            {
                if (!GLe.Exit(__state)) return;
                if (__exception != null) GLe.NoteThrew();
                if (__state.I0 == 1) { Explained.LongEventEnd(WD.Now); WD.Exit(); }
            }
            catch (Exception e) { GLe.Fault("le-finalizer", e); Fail("le-finalizer", e); }
        }

        private static void SavePrefix(string fileName, out JawaBenchHookGuard.Scope __state)
        {
            __state = default(JawaBenchHookGuard.Scope);
            try
            {
                if (!GSave.TryEnter(OnMain(), out __state)) return;
                double now = WD.Now;
                __state.T0 = BitConverter.DoubleToInt64Bits(now);
                Explained.SaveBegin(now);
                WD.LastSave = fileName ?? "";
                WD.Enter(WD.PSave);
                __state.I0 = 1;
            }
            catch (Exception e) { GSave.Fault("save-prefix", e); Fail("save-prefix", e); }
        }

        private static void SaveFinalizer(string fileName, JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            try
            {
                if (!GSave.Exit(__state) || __state.I0 != 1) return;
                if (__exception != null) GSave.NoteThrew();
                double now = WD.Now, d = now - BitConverter.Int64BitsToDouble(__state.T0);
                Explained.SaveEnd(now);
                Life.OnSave(d);
                WD.Exit();
                if (RuntimeError == null)
                    W.Enqueue("save", "\"file\":" + W.Json(fileName) + ",\"saveS\":" + M.F(d, 3) +
                                      (__exception != null ? ",\"threw\":" + W.Json(__exception.GetType().Name) : ""));
            }
            catch (Exception e) { GSave.Fault("save-finalizer", e); Fail("save-finalizer", e); }
        }

        private static void LoadPrefix(string saveFileName, out JawaBenchHookGuard.Scope __state)
        {
            __state = default(JawaBenchHookGuard.Scope);
            // The save name is recorded even when the guard rejects the hook (foreign thread, disabled): a load the
            // campaign gate never saw would read as a new game and run a campaign save under TEST.
            try { Life.OnLoadRequested(saveFileName, WD.Now); } catch (Exception e) { GLoad.Fault("load-name", e); }
            try
            {
                if (!GLoad.TryEnter(OnMain(), out __state)) return;
                WD.Set(WD.PLoad);
            }
            catch (Exception e) { GLoad.Fault("load-prefix", e); Fail("load-prefix", e); }
        }

        private static void LoadFinalizer(JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            try { if (GLoad.Exit(__state) && __exception != null) GLoad.NoteThrew(); }
            catch (Exception e) { GLoad.Fault("load-finalizer", e); }
        }

        // ---- TickManager.TickManagerUpdate: the window (once per played frame) -------------------
        // Per-invocation values (start time, ticks before, GC count) live in __state; the window closes in the
        // prefix, the frame's sim time is credited in the FINALIZER (also when the update threw: the frame still
        // happened), and the postfix only counts a skipped original.
        private static void TmuPrefix(TickManager __instance, out JawaBenchHookGuard.Scope __state)
        {
            __state = default(JawaBenchHookGuard.Scope);
            try
            {
                bool main = OnMain();
                if (RuntimeError != null)
                {
                    if (main && __instance != null)
                        try { WD.SetFrameState(__instance.Paused, __instance.TickRateMultiplier, (int)__instance.CurTimeSpeed, __instance.TicksGame); }
                        catch (Exception e) { try { GTmu.Note("tick-watcher", e); } catch { } }
                    __state.Rejected = true;
                    return;
                }
                if (__instance == null || !_gameEntered) { __state.Rejected = true; return; }
                if (!GTmu.TryEnter(main, out __state)) return;
                double now = WD.Now;
                bool paused = __instance.Paused;
                double mult = __instance.TickRateMultiplier;
                int ticksPre = __instance.TicksGame;
                double ex = Explained.Take(now);
                var g = Acc.Pre(now, paused, mult, ticksPre, ex);
                if (g.HasValue) Incident(g.Value, __instance, paused, mult);
                // MUST 3: the window closes HERE, before this frame's tick work, so its attribution totals hold
                // exactly the invocations that started inside it.
                var closed = Acc.TakeClosed();
                if (closed != null) Emit(closed, __instance);
                __state.I0 = ticksPre;
                __state.I1 = GC.CollectionCount(0);
                WD.SetFrameState(paused, mult, (int)__instance.CurTimeSpeed, ticksPre);
                WD.Enter(WD.PTickUpdate);
                __state.T1 = 1;    // phase entered
                __state.T0 = BitConverter.DoubleToInt64Bits(WD.Now);
            }
            catch (Exception e) { GTmu.Fault("tick-prefix", e); Fail("tick-prefix", e); }
        }

        private static void TmuPostfix(bool __runOriginal)
        {
            try { GTmu.NoteOriginal(__runOriginal); } catch { }
        }

        private static void TmuFinalizer(TickManager __instance, JawaBenchHookGuard.Scope __state, Exception __exception)
        {
            try
            {
                if (RuntimeError != null)
                {
                    if (OnMain() && __instance != null)
                        try { WD.NoteTicks(__instance.TicksGame); }
                        catch (Exception e) { try { GTmu.Note("tick-watcher-fin", e); } catch { } }
                }
                if (!GTmu.Exit(__state)) return;
                if (__exception != null) GTmu.NoteThrew();
                if (__state.T1 == 1) WD.Exit();
                if (RuntimeError != null || __instance == null || !Acc.Open || __state.T1 != 1) return;
                double sim = WD.Now - BitConverter.Int64BitsToDouble(__state.T0);
                _lastSim = sim;
                _gcAtPreLast = __state.I1;
                int ticks = __instance.TicksGame;
                WD.NoteTicks(ticks);
                Acc.Post(__instance.TickRateMultiplier, ticks, sim);
            }
            catch (Exception e) { GTmu.Fault("tick-finalizer", e); Fail("tick-finalizer", e); }
        }

        private static int _gcAtPreLast;     // GC count at the start of the LAST completed tick update (incident context only)

        private static void Incident(M.Gap g, TickManager tm, bool paused, double mult)
        {
            Incidents++;
            JawaBenchTpsTier.RequestDump(JawaBenchTpsTierCore.TrigIncident);
            string quiet = M.QuietPhaseFor(g, Interlocked.Exchange(ref WD.Quiet, null));
            W.Enqueue("incident", "\"game\":" + Life.GameSeq + "," + M.IncidentFields(g, quiet, _lastSim, GC.CollectionCount(0) - _gcAtPreLast, Life.SaveTotal,
                                                   WD.LastSave, WD.ContextFields()));
        }

        private static double _streakMono = -1;

        private static void BreakStreak() { lock (Gate) Streak.Clear(); }

        /// <summary>Window length: 5 s (T2), 1 s while the test tier is armed (T1). Main thread.</summary>
        internal static void SetCadence(double seconds) { Acc.Cadence = seconds; }

        private static void Emit(M.Window w, TickManager tm)
        {
            Windows++;
            var sb = new StringBuilder(900);
            sb.Append(M.WindowFields(w))
              .Append(",\"game\":").Append(Life.GameSeq)
              .Append(",\"speed\":\"").Append(tm.CurTimeSpeed.ToString()).Append('"')
              .Append(",\"tg\":").Append(tm.TicksGame)
              .Append(",\"tickMs\":").Append(M.F(tm.MeanTickTime, 3))
              .Append(",\"focused\":").Append(WD.LastFocused ? "true" : "false")
              .Append(",\"gc\":").Append(GC.CollectionCount(0))
              .Append(",\"heapMB\":").Append(M.F(GC.GetTotalMemory(false) / 1048576.0, 1));
            if (JawaBenchTpsProfiler.Installed) sb.Append(',').Append(JawaBenchTpsProfiler.TakeWindowFields());
            sb.Append(',').Append(JawaBenchTpsTier.WindowFields());
            sb.Append(',').Append(W.HealthFields());
            string fields = sb.ToString();
            W.Enqueue("sample", fields);
            string state = w.State;
            lock (Gate)
            {
                Ring.Add(WD.Now, "{\"utc\":\"" + W.Utc() + "\"," + fields + "}");
                if (state == M.StateRun && !double.IsNaN(w.Ratio))
                {
                    Streak.Add(new M.StreakWindow(M.StreakValue(w.Ratio), M.StreakValue(w.DReal)));
                    if (Streak.Count > M.RingMaxWindows) Streak.RemoveAt(0);
                }
                else Streak.Clear();
                _streakMono = WD.Now;
            }
            double now = WD.Now;
            if (_lastContext < 0 || now - _lastContext >= 60) { _lastContext = now; Context(); }
        }

        /// <summary>Periodic colony context (item 6): cheap counts only, no full-map enumeration.</summary>
        private static void Context()
        {
            var sb = new StringBuilder(400);
            sb.Append("\"maps\":[");
            int i = 0;
            foreach (var map in Find.Maps)
            {
                if (i >= 8) break;
                if (i++ > 0) sb.Append(',');
                sb.Append("{\"id\":").Append(map.uniqueID)
                  .Append(",\"size\":\"").Append(map.Size.x).Append('x').Append(map.Size.z).Append('"')
                  .Append(",\"biome\":").Append(W.Json(map.Biome?.defName))
                  .Append(",\"pawns\":").Append(map.mapPawns?.AllPawnsSpawnedCount ?? -1)
                  .Append(",\"things\":").Append(map.listerThings?.AllThings?.Count ?? -1)
                  .Append(",\"current\":").Append(ReferenceEquals(map, Find.CurrentMap) ? "true" : "false")
                  .Append('}');
            }
            sb.Append("],\"mapCount\":").Append(Find.Maps.Count);
            // GPT metrics review 2.3: AllPawnsAlive still COPIES the living (decompiled 1.6, VERIFIED via RimSage
            // 2026-10-10: it Clear()s a list and AddRange()s pawnsAlive + pawnsMothballed). Read the three private
            // HashSet counts instead - O(1), no allocation. A failed accessor reports -1, never a copy.
            sb.Append(",\"worldPawns\":").Append(WorldPawnCount());
            sb.Append(",\"heapMB\":").Append(M.F(GC.GetTotalMemory(false) / 1048576.0, 1));
            // workingSetMB, privateMB, Unity native/gfx memory, upS and log counts: the standing health check's
            // fields (JawaBenchSessionHealth.cs; Mono's Process.WorkingSet64 read 0, so psapi replaces it)
            sb.Append(JawaBenchSessionHealth.Fields());
            sb.Append(",\"save\":").Append(W.Json(Life.SaveName));
            W.Enqueue("context", sb.ToString());
        }

        private static AccessTools.FieldRef<RimWorld.Planet.WorldPawns, HashSet<Pawn>> _wpAlive, _wpMoth;
        private static bool _wpTried;

        private static int WorldPawnCount()
        {
            try
            {
                var wp = Find.WorldPawns;
                if (wp == null) return -1;
                if (!_wpTried)
                {
                    _wpTried = true;
                    try { _wpAlive = AccessTools.FieldRefAccess<RimWorld.Planet.WorldPawns, HashSet<Pawn>>("pawnsAlive"); } catch { }
                    try { _wpMoth = AccessTools.FieldRefAccess<RimWorld.Planet.WorldPawns, HashSet<Pawn>>("pawnsMothballed"); } catch { }
                }
                if (_wpAlive == null || _wpMoth == null) return -1;
                return (_wpAlive(wp)?.Count ?? 0) + (_wpMoth(wp)?.Count ?? 0) + (wp.AllPawnsDead?.Count ?? 0);
            }
            catch { return -1; }
        }

        /// <summary>Per-hook coverage (ok | degraded | disabled, with counters) for the report and the handshake.</summary>
        internal static Dictionary<string, object> HookCoverage(IEnumerable<JawaBenchHookGuard> guards)
        {
            var d = new Dictionary<string, object>();
            foreach (var g in guards)
                d[g.Name] = new
                {
                    coverage = g.Coverage, entered = g.Entered, foreignRejected = Interlocked.Read(ref g.ForeignRejected),
                    nestedRejected = g.NestedRejected, orphanExits = g.OrphanExits, unbalanced = g.Unbalanced,
                    originalSkipped = Interlocked.Read(ref g.OriginalSkipped), originalThrew = Interlocked.Read(ref g.OriginalThrew),
                    faults = Interlocked.Read(ref g.Faults), lastFault = g.LastFault
                };
            return d;
        }

        // ---- the [Tool] -----------------------------------------------------------------------------
        internal static object Report(int last)
        {
            List<string> lines;
            List<M.StreakWindow> streak;
            double streakMono;
            lock (Gate) { lines = Ring.Lines(); streak = Streak.ToList(); streakMono = _streakMono; }
            if (last <= 0) last = 60;
            var tail = lines.Skip(Math.Max(0, lines.Count - last)).ToList();
            var rat = new List<double>();
            foreach (var l in tail)
            {
                if (l.IndexOf("\"state\":\"run\"", StringComparison.Ordinal) < 0) continue;
                double r;
                if (TryField(l, "ratio", out r)) rat.Add(r);
            }
            return new
            {
                success = Installed && RuntimeError == null,
                installed = Installed,
                installStatus = InstallStatus,
                installDetail = InstallDetail,
                installError = InstallError,
                runtimeError = RuntimeError,
                writeError = W.LastError,
                startedBy = StartedBy,
                samplerStartedUtc = StartedUtc,
                session = Session,
                note = "Starts at game load (RimBridgeServer companion registration), no bridge call needed. Judge ratio " +
                       "(ticks / expected ticks integrated frame by frame over unpaused time); only state=run windows are judged. " +
                       "Stalls are kept as incidents. Read history with src/RimMandrake/Utils/tps_record.py --at/--since.",
                cadenceSeconds = Acc.Cadence,
                recordDir = RecordDir,
                segment = W.CurrentPath,
                writer = new { enqueued = W.Enqueued, written = W.Written, dropped = W.Dropped, writeErrors = W.WriteErrors, queue = W.QueueDepth, lastError = W.LastError },
                watchdog = new { phase = WD.PhaseName, silenceLines = WD.SilenceLines, heartbeat = WD.HeartbeatPath },
                hooks = HookCoverage(Guards),
                attributionHooks = HookCoverage(JawaBenchTpsProfiler.Guards),
                attribution = new
                {
                    installed = JawaBenchTpsProfiler.Installed,
                    stages = JawaBenchTpsProfiler.PatchedStages,
                    status = JawaBenchTpsProfiler.InstallStatus,
                    detail = JawaBenchTpsProfiler.InstallDetail,
                    error = JawaBenchTpsProfiler.InstallError,
                    runtimeError = JawaBenchTpsProfiler.RuntimeError,
                    costPerTimerPairUs = Math.Round(JawaBenchTpsProfiler.CostPerPairSeconds * 1e6, 4),
                },
                settings = Settings.ToJson(),
                windows = Windows,
                incidents = Incidents,
                samplesInMemory = lines.Count,
                returned = tail.Count,
                runWindows = rat.Count,
                ratioMin = rat.Count > 0 ? (double?)rat.Min() : null,
                ratioMedian = rat.Count > 0 ? (double?)M.Median(rat) : null,
                ratioMax = rat.Count > 0 ? (double?)rat.Max() : null,
                sustained = M.SustainedFresh(streak, streakMono < 0 ? double.MaxValue : WD.Now - streakMono),
                tier = JawaBenchTpsTier.Status(true),
                samplesJsonl = tail,
            };
        }

        private static bool TryField(string line, string key, out double v)
        {
            v = 0;
            string k = "\"" + key + "\":";
            int i = line.IndexOf(k, StringComparison.Ordinal);
            if (i < 0) return false;
            i += k.Length;
            int j = i;
            while (j < line.Length && line[j] != ',' && line[j] != '}') j++;
            return double.TryParse(line.Substring(i, j - i), NumberStyles.Float, CultureInfo.InvariantCulture, out v);
        }
    }

    /// <summary>
    /// The TPS tool, deliberately an INSTANCE [Tool] on a type with a public parameterless constructor:
    /// RimBridgeServer constructs such types when it registers companions at game load
    /// (RimBridgeExtensionDiscovery.TryCreateInstance), and the constructor starts the sampler. This is
    /// what makes the record independent of any bridge call (BRIDGE_TPS_CAPTURE_FIXES_1, item 1).
    /// ⛔ Keep the constructor public, parameterless and non-throwing; make the tool static and the
    /// sampler goes back to starting only on the first jawa/ call.
    /// </summary>
    public sealed partial class JawaBenchTpsTools
    {
        public JawaBenchTpsTools()
        {
            try { JawaBenchTpsSampler.Install("bridge-registration"); }
            catch { }
            // map awareness (PAWN_ORIGIN_BUILD_SAY_ORIGIN_UNKNOWN): same startup path, so the first map's generation is
            // recorded without a bridge call. Never throws (this constructor must not).
            try { JawaBenchAwareness.Install("bridge-registration"); }
            catch { }
            // COMPANION_PROFILE_ENFORCE_SAFE_BY_DEFAULT: the profile gate goes on every tool BEFORE any call can arrive, and
            // the binder hook (stale-target refusals) with it. Both never throw.
            try { JawaBenchCompanionSafety.Install("bridge-registration"); }
            catch { }
            try { JawaBenchDeviations.InstallSaveHook(); }
            catch (Exception e) { Log.Error("[JawaBench] deviation save hook: " + e.Message); }
            try { JawaBenchArgGuard.Install(); }
            catch { }
            // LOG_AUTOOPEN_FIX_WAITS_FOR_FIRST_HELLO: the error-log auto-open suppressor (owner 2026-09-02, "Autoopen of
            // the error log ... False by default") must hold in plain play with no bridge call, so it installs here at
            // registration, explicitly, rather than only as a side effect of this constructor firing the module
            // initializer. Install() is idempotent (_attempted gate), so JawaBenchInit's call is then a no-op.
            try { JawaBenchLogAutoOpenSuppress.Install(); }
            catch { }
            // RIMMANDRAKE_FIX_BRIDGE_STEPPED_PAWNS_DRAWN_ON_OLD_SQUARE: a pawn stepped under pause is drawn on its own square.
            try { JawaBenchDrawSettle.Install(); }
            catch { }
            // RIMMANDRAKE_TRACE_ARCHBIG_STOPS_DRAWING_FRAMES_BRIDGE_STILL_ANSWERS: keep Waylith 1.7 presenting when Windows powers off the display.
            try { JawaBenchRenderGuard.Install(); }
            catch { }
            // RIMMANDRAKE_EVERY_HANSOLO_TEST_AND_WALK_MAP_GETS_ASH_KARR: a test map has the fixed sun of its place on Ash'karr
            // before any save is loaded and with no bridge call. Never throws.
            try { JawaBenchFixedSun.Install(); }
            catch { }
            // the first-exception tap (jawa/first_exception): armed before any call can arrive. Never throws.
            try { JawaBenchFirstException.Install("bridge-registration"); }
            catch { }
        }

#if JAWA_GM_TOOLS
        /// <summary>
        /// TEST ONLY (BRIDGE_TPS_REVIEW2_FIXES_1, C3 controlled-interruption matrix): block the game's MAIN thread
        /// for N seconds inside one frame, so the record's stall incident, silence rows and heartbeat split can be
        /// checked against a known interruption. GM-gated: it freezes the game.
        /// </summary>
        [Tool(
            "jawa/tps_test_block",
            Description =
                "TEST ONLY, GM build: freezes the game's main thread for `seconds` (0.5-120) inside one frame by " +
                "sleeping on it, to exercise the TPS record's stall/silence/heartbeat path. Changes no game state. " +
                "Returns the measured block.",
            ResultDescription = "success, requestedS, blockedS, utcStart, utcEnd.")]
        public async Task<object> TpsTestBlock(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Seconds to block the main thread (0.5-120).")] double seconds = 5)
        {
            double s = Math.Max(0.5, Math.Min(120, seconds));
            return await ctx.OnMain<object>(() =>
            {
                string u0 = W.Utc();
                var sw = System.Diagnostics.Stopwatch.StartNew();
                Thread.Sleep((int)(s * 1000));
                return new { success = true, requestedS = s, blockedS = Math.Round(sw.Elapsed.TotalSeconds, 3), utcStart = u0, utcEnd = W.Utc() };
            }, cancellationToken);
        }

        /// <summary>
        /// TEST ONLY (MUST 17 overhead A/B): pause / resume the attribution stage timers in a running game, so
        /// "timers on" and "timers off" can be alternated on the same map without a restart. Off = the hooks stay
        /// patched (Harmony dispatch still paid) but return at their first check, so the difference measures the
        /// timer bodies, not the patching. Refuses when attribution already disabled itself after an error.
        /// </summary>
        [Tool(
            "jawa/tps_test_attribution",
            Description =
                "TEST ONLY, GM build: on=false pauses the TPS attribution stage timers (hooks stay patched and return " +
                "immediately), on=true resumes them. For overhead A/B within one session. Changes no game state.",
            ResultDescription = "success, attribution (true = timing), installed, runtimeError.")]
        public object TpsTestAttribution(
            [ToolParameter(Description = "true = timers on, false = paused.")] bool on = true)
        {
            if (!JawaBenchTpsProfiler.Installed || JawaBenchTpsProfiler.RuntimeError != null)
                return new { success = false, attribution = !JawaBenchTpsProfiler.Disabled, installed = JawaBenchTpsProfiler.Installed, runtimeError = JawaBenchTpsProfiler.RuntimeError };
            JawaBenchTpsProfiler.Disabled = !on;
            return new { success = true, attribution = !JawaBenchTpsProfiler.Disabled, installed = true, runtimeError = (string)null };
        }
#endif

        [Tool(
            "jawa/tps_report",
            Description =
                "The standing TPS record (BRIDGE_TPS_CAPTURE_FIXES_1): starts at game load with no bridge call. One window " +
                "per ~5 real seconds of play: ratio = ticks / expected ticks (60 x the effective multiplier, integrated frame " +
                "by frame over UNPAUSED time), raw wall tps, paused/explained/stall seconds, fps, tick-work share, coarse " +
                "attribution (tick lists, world, maps, components). Frame gaps > 2 s are kept as incidents (stall or " +
                "longevent). Read-only. The on-disk record (recordDir, session-named segments, 7+ days) survives restarts; " +
                "read history with src/RimMandrake/Utils/tps_record.py --at/--since --tz.",
            ResultDescription =
                "success, startedBy, samplerStartedUtc, session, recordDir, segment, writer health, watchdog phase, " +
                "attribution status, samplesJsonl (last N windows), ratioMin/Median/Max over run windows, sustained " +
                "(low|high|ok|unknown over 30 s of an unbroken run streak), errors if any.")]
        public Task<object> TpsReport(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "How many of the most recent windows to return (default 60; one window is 5 s, or 1 s while the test tier is armed; the ring holds the last hour, max 3600).")] int last = 60)
        {
            JawaBenchTpsSampler.Install("tool-call");
            return Task.FromResult(JawaBenchTpsSampler.Report(Math.Min(last, M.RingMaxWindows)));
        }
    }
}
