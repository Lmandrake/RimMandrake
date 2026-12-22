using System.Linq;
// A dev-only timer (owner request 2026-12-18, "large fires cost the engine: measure"). Off unless a probe turns it on.
// Start("Type:Method,...") puts a stopwatch prefix/postfix on each named method; Report() returns ms and calls per
// method plus Ignition's own per-subsystem split and the frame count since Start; Stop() removes every timer patch.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Reflection;
using System.Text;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public static class RM_IgnitionProf
    {
        public static bool On;
        /// <summary>Dev A/B: true runs the three paths as they were before the fire-cost fixes (wall walk for every puff
        /// and cell, a spent front flame destroyed and stood again, every ember's pieces built each frame).</summary>
        public static bool NoFix;
        /// <summary>Dev check: writes the smoke fields the old way and the new way from the same puffs and reports the
        /// largest difference in head smoke over the map (0 = the shortcut changes nothing a pawn breathes or a player sees).</summary>
        public static string AirAB()
        {
            var comp = RM_IgnitionMapComponent.Of(Find.CurrentMap);
            return comp == null ? "no map" : comp.ProfAirAB();
        }

        public static bool ShowWorst;
        /// <summary>"1": Report also lists every timed method's longest single call (ms@tick), longest first.</summary>
        public static string SetWorst(string on) { ShowWorst = on == "1" || on == "true"; return "ShowWorst=" + ShowWorst; }
        public static string SetNoFix(string on) { NoFix = on == "1" || on == "true"; return "NoFix=" + NoFix; }
        private static Harmony harmony;
        private static readonly Dictionary<MethodBase, long[]> acc = new Dictionary<MethodBase, long[]>();
        private static readonly Dictionary<MethodBase, string> names = new Dictionary<MethodBase, string>();
        public static readonly string[] SubNames = { "Wind", "Fire", "FoamPath", "StartMarks", "Air", "Heat", "Black", "Blast", "Soot", "Ash", "Sky", "Update" };
        public static readonly long[] Sub = new long[12];
        private static int startTick, startFrame;
        private static float startReal;
        private static long startStamp;

        // Frame gaps (bar 26, "no hitch"): the time between one frame's Ignition update and the next, while On.
        private static long lastFrameStamp;
        private static int lastFrameNo = -1;
        private static double worstFrameMs;
        private static int worstFrameTick;
        private static int framesOver50, framesOver100;
        public static void NoteFrame()
        {
            int f = Time.frameCount;
            if (f == lastFrameNo) return;   // several maps: once a frame
            long now = Stopwatch.GetTimestamp();
            if (lastFrameNo >= 0 && f == lastFrameNo + 1)
            {
                double ms = (now - lastFrameStamp) * 1000.0 / Stopwatch.Frequency;
                if (ms > worstFrameMs) { worstFrameMs = ms; worstFrameTick = Find.TickManager?.TicksGame ?? 0; }
                if (ms > 50.0) framesOver50++;
                if (ms > 100.0) framesOver100++;
                if (ms > 300.0)
                    Log.Message("[Ignition prof] long frame " + ms.ToString("F0") + " ms at tick " + (Find.TickManager?.TicksGame ?? 0)
                        + " gcCount=" + System.GC.CollectionCount(0) + " heapMB=" + (System.GC.GetTotalMemory(false) >> 20)
                        + " fires=" + (Find.CurrentMap?.listerThings.ThingsOfDef(RimWorld.ThingDefOf.Fire).Count ?? -1));
            }
            lastFrameNo = f; lastFrameStamp = now;
        }

        public static long Stamp() => Stopwatch.GetTimestamp();
        /// <summary>Managed bytes this thread has allocated so far: the runtime's exact counter when it has one (found by
        /// name: the net472 reference set does not list it), else the heap's size (coarse, and a collection shrinks it).</summary>
        private static readonly Func<long> exactBytes = FindExact();
        private static Func<long> FindExact()
        {
            try
            {
                MethodInfo m = typeof(System.GC).GetMethod("GetAllocatedBytesForCurrentThread", BindingFlags.Public | BindingFlags.Static);
                if (m != null) { var f = (Func<long>)Delegate.CreateDelegate(typeof(Func<long>), m); f(); return f; }
            }
            catch (Exception) { }
            return null;
        }
        public static bool Exact => exactBytes != null;
        public static long Mem() => exactBytes != null ? exactBytes() : System.GC.GetTotalMemory(false);
        /// <summary>Dev: marks every section of the current map for a redraw of the ash cover, the smoke and the things
        /// (for an old-path / new-path picture comparison under SetNoFix).</summary>
        public static string RedrawAll()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            map.mapDrawer.WholeMapChanged(SectionLayer_RMAshCover.Flag);
            map.mapDrawer.WholeMapChanged(RimWorld.MapMeshFlagDefOf.Gas);
            return "marked";
        }

        /// <summary>Dev: live flecks on the current map, counted by def (review 021, N2: whose flecks does a burn in view draw).</summary>
        public static string FleckCensus()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            var counts = new Dictionary<string, int>();
            int total = 0;
            var systems = HarmonyLib.Traverse.Create(map.flecks).Field("systems").GetValue() as System.Collections.IDictionary;
            if (systems == null) return "no systems field";
            foreach (object v in systems.Values)
            {
                if (!(v is FleckSystem sys)) continue;
                foreach (IFleck f in sys.EnumerateFlecks())
                {
                    string name = f is FleckStatic fs ? fs.def?.defName : f is FleckThrown ft ? ft.baseData.def?.defName : f.GetType().Name;
                    name = name ?? "null";
                    counts.TryGetValue(name, out int n); counts[name] = n + 1; total++;
                }
            }
            var sb = new System.Text.StringBuilder("flecks=" + total);
            sb.Append(" emberPieces=").Append(RM_IgnitionDraw.LastPieces).Append(" embersInView=").Append((Find.CurrentMap.GetComponent<RM_IgnitionMapComponent>()?.emberShow?.InViewLast ?? -1)).Append(" emberDrawn=").Append(RM_IgnitionDraw.LastDrawn).Append(" quickRemovals=").Append(Patch_ListerThings_RemoveSwap_FastFind.fast).Append(" sectionSkips=").Append(Patch_Section_TryUpdate_PacedInBurn.skipped).Append(" |");
            foreach (var kv in counts.OrderByDescending(k => k.Value)) sb.Append(" ").Append(kv.Key).Append("=").Append(kv.Value);
            return sb.ToString();
        }

        /// <summary>Dev: managed bytes each way of filling a mesh allocates in this game build (20,000 vertices).</summary>
        public static string MeshApiProbe()
        {
            const int n = 20000;
            var sb = new StringBuilder();
            var mesh = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            var lv = new List<Vector3>(n); var lc = new List<Color32>(n); var lt = new List<int>(n);
            for (int i = 0; i < n; i++) { lv.Add(new Vector3(i, 0, i)); lc.Add(new Color32(1, 2, 3, 4)); lt.Add(i); }
            Vector3[] av = lv.ToArray(); Color32[] ac = lc.ToArray(); int[] at = lt.ToArray();
            var nv = new Unity.Collections.NativeArray<Vector3>(n, Unity.Collections.Allocator.Persistent);
            var nc = new Unity.Collections.NativeArray<Color32>(n, Unity.Collections.Allocator.Persistent);
            var nt = new Unity.Collections.NativeArray<int>(n, Unity.Collections.Allocator.Persistent);
            for (int i = 0; i < n; i++) { nv[i] = av[i]; nc[i] = ac[i]; nt[i] = i; }
            Action<string, Action> run = (name, f) =>
            {
                try { f(); long m = Mem(); f(); sb.Append(name).Append('=').Append(Mem() - m).Append(" B; "); }
                catch (Exception e) { sb.Append(name).Append(" FAILED ").Append(e.GetType().Name).Append("; "); }
            };
            run("Clear", () => mesh.Clear());
            run("SetVertices(List)", () => { mesh.Clear(); mesh.SetVertices(lv); });
            run("SetVertices(arr,0,n)", () => { mesh.Clear(); mesh.SetVertices(av, 0, n); });
            run("vertices=arr", () => { mesh.Clear(); mesh.vertices = av; });
            run("SetVertices(native)", () => { mesh.Clear(); mesh.SetVertices(nv); });
            run("SetVertices(native,0,n)", () => { mesh.Clear(); mesh.SetVertices(nv, 0, n); });
            run("SetColors(List)", () => { mesh.SetColors(lc); });
            run("SetColors(native,0,n)", () => { mesh.SetColors(nc, 0, n); });
            run("SetUVs(0,List)", () => { mesh.SetUVs(0, lv); });
            run("SetUVs(0,native,0,n)", () => { mesh.SetUVs(0, nv, 0, n); });
            run("SetTriangles(List)", () => { mesh.SetTriangles(lt, 0); });
            run("SetTriangles(arr,0,n,0)", () => { mesh.SetTriangles(at, 0, n - n % 3, 0); });
            run("SetIndices(native,0,n)", () => { mesh.SetIndices(nt, 0, n - n % 3, MeshTopology.Triangles, 0); });
            nv.Dispose(); nc.Dispose(); nt.Dispose();
            UnityEngine.Object.Destroy(mesh);
            return sb.ToString();
        }

        /// <summary>Ad hoc counter in the named rows (value shown divided by 2^20 like the rest).</summary>
        public static void AddCount(string name, long n) { named.TryGetValue(name, out long v); named[name] = v + n * 1048576L / 1000; }
        private static readonly Dictionary<string, long> named = new Dictionary<string, long>();
        /// <summary>Ad hoc: bytes allocated since `since` (a Mem() reading) go to the named row of the report.</summary>
        public static long AddNamed(string name, long since)
        {
            long now = Mem();
            if (now > since) { named.TryGetValue(name, out long v); named[name] = v + now - since; }
            return Mem();
        }
        /// <summary>Ad hoc time spans: Stopwatch ticks since `since` (a Stamp() reading) are summed into the named span of
        /// the report's "spans" row (milliseconds over the profiled window). Returns a fresh Stamp() for the next span.</summary>
        public static long AddTime(string name, long since)
        {
            long now = Stopwatch.GetTimestamp();
            namedTime.TryGetValue(name, out long v);
            namedTime[name] = v + now - since;
            return now;
        }
        private static readonly Dictionary<string, long> namedTime = new Dictionary<string, long>();
        public static readonly long[] SubMax = new long[12];
        public static readonly int[] SubMaxTick = new int[12];
        public static readonly bool[] SubMaxGc = new bool[12];
        public static readonly long[] SubAlloc = new long[12];
        private static long lastMem, frameMem, allocAll;
        /// <summary>Called once a frame and before Ignition's tick: closes the "everything else" allocation sample.</summary>
        public static void NoteMem()
        {
            long mem = Mem();
            if (frameMem > 0 && mem > frameMem) allocAll += mem - frameMem;
            frameMem = mem; lastMem = mem; lastGcCount = System.GC.CollectionCount(0);
        }
        private static int lastGcCount, gcAtReset;
        public static void Add(int k, long since)
        {
            long d = Stopwatch.GetTimestamp() - since;
            Sub[k] += d;
            // Did a garbage collection run since the part before this one was closed? (Parts are closed back to back,
            // so a change in the count means a collection landed inside this part, or just before it.)
            int gc = System.GC.CollectionCount(0);
            bool gcHere = gc != lastGcCount;
            lastGcCount = gc;
            // Managed bytes this part allocated: the heap's growth since the part before it closed (a collection in
            // between makes the growth negative; that sample is dropped).
            long mem = Mem();
            if (mem > lastMem && (Exact || !gcHere)) SubAlloc[k] += mem - lastMem;
            lastMem = mem;
            if (d > SubMax[k]) { SubMax[k] = d; SubMaxTick[k] = Find.TickManager?.TicksGame ?? 0; SubMaxGc[k] = gcHere; }
            if (d * 1000.0 / Stopwatch.Frequency > 200.0)
            {
                Log.Message("[Ignition prof] long part " + SubNames[k] + " " + (d * 1000.0 / Stopwatch.Frequency).ToString("F0") + " ms at tick "
                    + (Find.TickManager?.TicksGame ?? 0) + " gcDuring=" + gcHere + " gcCount=" + gc + " heapMB=" + (System.GC.GetTotalMemory(false) >> 20)
                    + " fires=" + (Find.CurrentMap?.listerThings.ThingsOfDef(RimWorld.ThingDefOf.Fire).Count ?? -1));
            }
        }

        public static string Start(string methods)
        {
            Stop();
            harmony = new Harmony("mandrake.rm.ignition.prof");
            var sb = new StringBuilder();
            var pre = new HarmonyMethod(typeof(RM_IgnitionProf), nameof(Pre)) { priority = Priority.First };
            var post = new HarmonyMethod(typeof(RM_IgnitionProf), nameof(Post)) { priority = Priority.Last };
            foreach (string raw in (methods ?? "").Split(','))
            {
                string m = raw.Trim();
                if (m.Length == 0) continue;
                try
                {
                    int colon = m.IndexOf(':');
                    string name = m.Substring(colon + 1);
                    int n = 0;
                    if (m.StartsWith("sub!"))   // sub!Base:Method = that method on every subclass that declares it
                    {
                        Type bt = AccessTools.TypeByName(m.Substring(4, colon - 4));
                        if (bt != null)
                            foreach (Type st in bt.AllSubclassesNonAbstract())
                            {
                                MethodInfo mb = AccessTools.DeclaredMethod(st, name, Type.EmptyTypes);
                                if (mb == null || mb.IsAbstract || acc.ContainsKey(mb)) continue;
                                acc[mb] = new long[5]; names[mb] = st.Name + ":" + name;
                                harmony.Patch(mb, pre, null, null, post); n++;
                            }
                        if (n == 0) sb.Append("MISSING ").Append(m).Append("; ");
                        continue;
                    }
                    Type type = AccessTools.TypeByName(m.Substring(0, colon));
                    if (type != null)
                        foreach (MethodInfo mb in AccessTools.GetDeclaredMethods(type))
                        {
                            if (mb.Name != name || mb.IsAbstract || mb.IsGenericMethodDefinition) continue;
                            acc[mb] = new long[5];
                            names[mb] = n == 0 ? m : m + "#" + n;
                            harmony.Patch(mb, pre, null, null, post);
                            n++;
                        }
                    if (n == 0) sb.Append("MISSING ").Append(m).Append("; ");
                }
                catch (Exception e) { sb.Append("FAILED ").Append(m).Append(": ").Append(e.Message).Append("; "); }
            }
            Reset();
            On = true;
            return "timing " + acc.Count + " methods. " + sb;
        }

        public static string Reset()
        {
            foreach (var kv in acc) { kv.Value[0] = 0; kv.Value[1] = 0; kv.Value[2] = 0; kv.Value[3] = 0; kv.Value[4] = 0; }
            for (int i = 0; i < Sub.Length; i++) { Sub[i] = 0; SubMax[i] = 0; SubMaxTick[i] = 0; }
            startTick = Find.TickManager?.TicksGame ?? 0;
            startFrame = Time.frameCount;
            startReal = Time.realtimeSinceStartup;
            startStamp = Stopwatch.GetTimestamp();
            gcAtReset = System.GC.CollectionCount(0);
            named.Clear(); namedTime.Clear(); allocAll = 0; frameMem = 0; for (int i = 0; i < SubAlloc.Length; i++) SubAlloc[i] = 0;
            worstFrameMs = 0; framesOver50 = 0; framesOver100 = 0; lastFrameNo = -1;
            return "reset";
        }

        public static string Stop()
        {
            On = false;
            if (harmony != null) harmony.UnpatchAll("mandrake.rm.ignition.prof");
            harmony = null;
            acc.Clear();
            names.Clear();
            return "stopped";
        }

        public struct PreState { public long stamp, mem; public int gc; }
        public static void Pre(out PreState __state) { __state = new PreState { stamp = Stopwatch.GetTimestamp(), mem = Mem(), gc = System.GC.CollectionCount(0) }; }

        public static void Post(MethodBase __originalMethod, PreState __state)
        {
            if (__originalMethod != null && acc.TryGetValue(__originalMethod, out long[] a))
            {
                long d = Stopwatch.GetTimestamp() - __state.stamp;
                // managed bytes allocated inside this call, callees included (a collection inside drops the sample)
                long grew = Mem() - __state.mem;
                if (grew > 0 && (Exact || System.GC.CollectionCount(0) == __state.gc)) a[4] += grew;
                a[0] += d;
                a[1]++;
                if (d > a[2]) { a[2] = d; a[3] = Find.TickManager?.TicksGame ?? 0; }   // the longest single call and its tick
            }
        }

        public static string Report()
        {
            double toMs = 1000.0 / Stopwatch.Frequency;
            int ticks = (Find.TickManager?.TicksGame ?? 0) - startTick;
            int frames = Time.frameCount - startFrame;
            double wall = (Stopwatch.GetTimestamp() - startStamp) * toMs;
            var sb = new StringBuilder();
            sb.Append("ticks=").Append(ticks).Append(" frames=").Append(frames).Append(" wallMs=").Append(wall.ToString("F0"));
            sb.Append(" tps=").Append((ticks / (wall / 1000.0)).ToString("F1"));
            sb.Append(" fps=").Append((frames / (wall / 1000.0)).ToString("F1"));
            sb.Append(" worstFrameMs=").Append(worstFrameMs.ToString("F0")).Append(" worstAtTick=").Append(worstFrameTick).Append(" over50ms=").Append(framesOver50).Append(" over100ms=").Append(framesOver100);
            Map map = Find.CurrentMap;
            if (map != null)
            {
                sb.Append(" fires=").Append(map.listerThings.ThingsOfDef(RimWorld.ThingDefOf.Fire).Count);
                sb.Append(" things=").Append(map.listerThings.AllThings.Count);
                var comp = RM_IgnitionMapComponent.Of(map);
                if (comp != null) sb.Append(" front=").Append(comp.ProfFrontCells);
            }
            sb.Append(" | ");
            var rows = new List<KeyValuePair<string, long[]>>();
            foreach (var kv in acc) rows.Add(new KeyValuePair<string, long[]>(names[kv.Key], kv.Value));
            rows.Sort((x, y) => y.Value[0].CompareTo(x.Value[0]));
            foreach (var r in rows)
                sb.Append(r.Key).Append('=').Append((r.Value[0] * toMs).ToString("F1")).Append("ms/").Append(r.Value[1]).Append("; ");
            sb.Append("| ignition: ");
            for (int i = 0; i < Sub.Length; i++)
                sb.Append(SubNames[i]).Append('=').Append((Sub[i] * toMs).ToString("F1")).Append("ms; ");
            if (namedTime.Count > 0)
            {
                sb.Append("| spans: ");
                foreach (var kv in namedTime) sb.Append(kv.Key).Append('=').Append((kv.Value * toMs).ToString("F1")).Append("ms; ");
            }
            if (ShowWorst)
            {
                rows.Sort((x, y) => y.Value[2].CompareTo(x.Value[2]));
                sb.Append("| longest part: ");
                for (int i = 0; i < Sub.Length; i++)
                    sb.Append(SubNames[i]).Append(' ').Append((SubMax[i] * toMs).ToString("F0")).Append("@").Append(SubMaxTick[i]).Append(SubMaxGc[i] ? "gc" : "").Append(", ");
                sb.Append("allocMB: all ").Append(allocAll >> 20);
                for (int i = 0; i < Sub.Length; i++) if (SubAlloc[i] >> 20 > 0) sb.Append(' ').Append(SubNames[i]).Append(' ').Append(SubAlloc[i] >> 20);
                sb.Append("; ");
                sb.Append("gcs=").Append(System.GC.CollectionCount(0) - gcAtReset).Append(" heapMB=").Append(System.GC.GetTotalMemory(false) >> 20).Append(' ');
                sb.Append("| callAllocMB: ");
                rows.Sort((x, y) => y.Value[4].CompareTo(x.Value[4]));
                foreach (var r in rows) sb.Append(r.Key).Append(' ').Append((r.Value[4] / 1048576.0).ToString("F1")).Append(", ");
                rows.Sort((x, y) => y.Value[2].CompareTo(x.Value[2]));
                sb.Append(Exact ? "(exact) " : "(heap growth) ");
                foreach (var kv in named) sb.Append(kv.Key).Append(' ').Append((kv.Value / 1048576.0).ToString("F1")).Append(", ");
                sb.Append("| longest call: ");
                foreach (var r in rows)
                    sb.Append(r.Key).Append(' ').Append((r.Value[2] * toMs).ToString("F0")).Append("@").Append(r.Value[3]).Append(", ");
            }
            return sb.ToString();
        }
    }
}
