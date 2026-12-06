// buried_pipe_shows_and_exposes (FlowWorks 0.2.0, offline decider T_PIPE_PIT_ROUTE_OFFLINE, prefix PipeAtPit): "A player can bury
// a pipe for extra work, and the pipe view still shows the buried pipe. When the player digs a cut deeper than a buried pipe, the
// pipe shows in the cut and keeps carrying liquid; it does not break." Design: pipes_at_pits_offline_study_2026-11-30.md Part 2
// (p = max(d, B); hidden while d < B; work 60 + 0.25 x B x WorkPerNotch; placed where a canal may be dug, never on a deck or cover).
//
// THE RANGE (what the game can vary for this bar), written before the code:
//   - The dug depth d of the buried pipe's square: 0 (flat ground) to RM_DigDepthMath.MaxDigCeiling (40 notches = 20 m), reached
//     one notch at a time by DeepenWithin, or in one jump by a pond bed's first cut (FirstCutDepth), and lowered one notch at a
//     time by FillIn (or in one jump back to a pond bed). Every (before, after) pair over 0..40 is read, not only +-1 steps.
//   - The bury depth B: one per def (study: 2 notches = 1 m, a Conductor choice). The law is read for B = 0..4 so a retune of B
//     stays inside the checked range; B = 0 is the surface pipe (always seen).
//   - What the square is when the player places it (RM_LineCrossingMath.LineSurface: solid ground, dug square, pit cover, timber
//     or steel deck, rope deck, drawbridge leaf), whether it is undug water, and the dig's own ground verdict
//     (RM_DigSpoil.DigRefusal: soil, rock, rubble, ice allowed by their switches; sand and mud that slide back; constructed floor).
//   - What it connects to: surface pipe on either side, tanks and a pump on the run, more buried pipe; the cut lands on the
//     buried square while the surface pipe beside it stands on solid ground. The line-crossing switch on and off.
//   - The player's settings: buriedPipeEnabled on (shipped) and off; lineCrossingRulesEnabled on and off.
//   - Seeds and time: none; the decision reads the depth grid only, so a save and load (the grid is loaded and repaired before
//     the first mesh is built) gives the same picture. Rotation: the pipe is not rotatable; size 1x1.
// THE REGIMES: buried_hidden (d = 0 < B), buried_under_canal (0 < d < B: still hidden), buried_exposed (d >= B: drawn on the cut's
//   floor, height d); the flips between them (a cut or fill that crosses B redraws the square, any other leaves the mesh alone);
//   placement allowed (diggable solid ground, an already dug square) and refused (deck, rope deck, cover, leaf, undug water,
//   ground the dig refuses); the switch off (no new burial, built ones draw plainly and still carry).
// LEFT OUT, and why: the picture itself at play zoom (a live capture: scene_pipe_down_pit_wall); the climb of a pipe down the wall
//   and along the floor, and the collar where a pipe dives (the sibling bar pipe_follows_pit_floor_and_wall); pressure from height
//   (owner: "Agreed, no hydraulics pressure"); liquid colour over an exposed pipe (the water law, shipped, not this bar).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PipeAtPitBuriedChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private static string Body(string src, string signature)
        {
            int a = src.IndexOf(signature, StringComparison.Ordinal);
            Assert(a >= 0, "missing: " + signature);
            int open = src.IndexOf('{', a);
            int depth = 0;
            for (int i = open; i < src.Length; i++)
            {
                if (src[i] == '{') depth++;
                else if (src[i] == '}' && --depth == 0) return src.Substring(a, i - a + 1);
            }
            throw new Exception("unbalanced: " + signature);
        }

        private static string Defs => Path.GetDirectoryName(ContainerMatFixture.Root());

        /// <summary>A shipped ThingDef by name, from every Defs file (null when no file ships it).</summary>
        private static XElement Def(string defName)
        {
            foreach (string f in Directory.GetFiles(Defs, "*.xml", SearchOption.AllDirectories))
            {
                XElement e = XDocument.Load(f).Descendants("ThingDef").FirstOrDefault(t => (string)t.Element("defName") == defName);
                if (e != null) return e;
            }
            return null;
        }

        private static bool HasExt(XElement def, string cls) =>
            def?.Element("modExtensions")?.Elements("li").Any(li => (string)li.Attribute("Class") == cls) == true;

        private static bool HasPlaceWorker(XElement def, string cls) =>
            def?.Element("placeWorkers")?.Elements("li").Any(li => li.Value.Trim() == cls) == true;

        private const string PipeExt = "RimMandrake.FlowWorks.Machinery.RM_UniversalPipeExtension";
        private const string KindExt = "RimMandrake.FlowWorks.Machinery.RM_LineKindExtension";
        private const string ViewWorker = "RimMandrake.FlowWorks.Machinery.PlaceWorker_BuriedPipeView";
        private const string GroundWorker = "RimMandrake.FlowWorks.Machinery.PlaceWorker_BuriedPipeGround";

        /// <summary>The line kind the dig break reads for a shipped def (RM_LineCrossing.KindOf reads the def's RM_LineKindExtension;
        /// no tag = not a line, never broken).</summary>
        private static LineKind? KindOfDef(XElement def)
        {
            XElement tag = def?.Element("modExtensions")?.Elements("li").FirstOrDefault(li => (string)li.Attribute("Class") == KindExt);
            return tag == null ? (LineKind?)null : (LineKind)Enum.Parse(typeof(LineKind), tag.Element("kind").Value);
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("PipeAtPit_Buried_hidden_until_a_cut_reaches_it", () =>
            {
                // the height law over every dug depth and bury depth 0..4: drawn height max(d, B), seen exactly when d >= B
                int bad = 0, n = 0;
                string first = null;
                for (int b = 0; b <= 4; b++)
                {
                    for (int d = 0; d <= RM_DigDepthMath.MaxDigCeiling; d++)
                    {
                        n++;
                        int h = RM_BuriedPipeMath.Height(d, b);
                        bool seen = RM_BuriedPipeMath.Seen(d, b, true);
                        if (h != Math.Max(d, b) || seen != (d >= b))
                        {
                            bad++;
                            first = first ?? ("d " + d + ", B " + b + ": height " + h + " seen " + seen + ", want " + Math.Max(d, b) + " " + (d >= b));
                        }
                    }
                }
                Report("(d, B) where the buried pipe's height or visibility breaks p = max(d, B)", bad, 0, n, first);
                // the shipped bury depth: the study's 2 notches; hidden on flat ground and under a 0.5 m canal, shown from 1 m down
                Assert(RM_BuriedPipeMath.BuryNotches == 2, "bury depth " + RM_BuriedPipeMath.BuryNotches + " notches; the study's choice is 2 (1 m)");
                int B = RM_BuriedPipeMath.BuryNotches;
                Assert(!RM_BuriedPipeMath.Seen(0, B, true) && !RM_BuriedPipeMath.Seen(1, B, true), "a buried pipe shows on flat ground or under a 0.5 m canal");
                Assert(RM_BuriedPipeMath.Seen(2, B, true) && RM_BuriedPipeMath.Seen(RM_DigDepthMath.MaxDigCeiling, B, true), "a cut to or past the buried pipe does not show it");
                // production: the buried pipe draws only when seen at its square's dug depth (the grid, never a stored copy)
                string b2 = Src("Machinery", "RM_BuriedPipe.cs");
                string print = Body(b2, "public override void Print(SectionLayer layer)");
                Assert(print.Contains("RM_BuriedPipe.SeenAt(Map, Position)") && print.Contains("base.Print(layer)"),
                    "Building_RM_BuriedPipe.Print does not draw by the seen rule at its square");
                string seenAt = Body(b2, "public static bool SeenAt(Map map, IntVec3 c)");
                Assert(seenAt.Contains("ExcavatedDepthAt(c)") && seenAt.Contains("RM_BuriedPipeMath.Seen(") && seenAt.Contains("RM_MachinerySettings.buriedPipeEnabled"),
                    "SeenAt does not read the square's dug depth and the switch");
            });

            Case("PipeAtPit_Buried_redraws_when_a_cut_or_fill_crosses_it", () =>
            {
                // every (before, after) pair 0..40, both switch states, B 0..4: a redraw exactly when the seen state flips
                int bad = 0, n = 0, flips = 0;
                string first = null;
                foreach (bool on in new[] { true, false })
                    for (int b = 0; b <= 4; b++)
                        for (int d0 = 0; d0 <= RM_DigDepthMath.MaxDigCeiling; d0++)
                            for (int d1 = 0; d1 <= RM_DigDepthMath.MaxDigCeiling; d1++)
                            {
                                n++;
                                bool want = RM_BuriedPipeMath.Seen(d0, b, on) != RM_BuriedPipeMath.Seen(d1, b, on);
                                bool got = RM_BuriedPipeMath.Redraw(d0, d1, b, on);
                                if (want) flips++;
                                if (got != want || (on && b > 0 && (d0 < b) != (d1 < b) && !got))
                                {
                                    bad++;
                                    first = first ?? ("on " + on + ", B " + b + ", " + d0 + "->" + d1 + ": redraw " + got);
                                }
                            }
                Report("depth changes whose redraw does not follow the seen flip", bad, 0, n, first);
                Assert(flips > 0, "sanity: no depth change flips a buried pipe, so the zeros above prove nothing (" + flips + ")");
                // production: both runtime writers of the depth grid call the redraw after the write
                string ex = Src("RM_MapComponent_Excavation.cs");
                string deepen = Body(ex, "public byte DeepenWithin(IntVec3 c, int cap)");
                int w = deepen.IndexOf("depthGrid[i] = d;", StringComparison.Ordinal);
                int call = deepen.IndexOf("Machinery.RM_BuriedPipe.OnDepthChanged(map, c, before, d)", StringComparison.Ordinal);
                Assert(w > 0 && call > w && deepen.IndexOf("return", w, StringComparison.Ordinal) > call, "DeepenWithin does not redraw a buried pipe after its grid write");
                string fill = Body(ex, "public byte FillIn(IntVec3 c)");
                int fw = fill.IndexOf("depthGrid[i] = newD;", StringComparison.Ordinal);
                int fc = fill.IndexOf("Machinery.RM_BuriedPipe.OnDepthChanged(map, c, d, newD)", StringComparison.Ordinal);
                Assert(fw > 0 && fc > fw && fill.IndexOf("return", fw, StringComparison.Ordinal) > fc, "FillIn does not redraw a buried pipe after its grid write");
                int writers = System.Text.RegularExpressions.Regex.Matches(ex, @"depthGrid\[[^\]]+\]\s*=[^=]").Count;
                Assert(writers == 3, "the depth grid has " + writers + " writers (3: the load rehydrate, Deepen, FillIn); a new one must redraw a buried pipe too");
                string b2 = Src("Machinery", "RM_BuriedPipe.cs");
                string on2 = Body(b2, "public static void OnDepthChanged(Map map, IntVec3 c, int before, int after)");
                Assert(on2.Contains("RM_BuriedPipeMath.Redraw(before, after, RM_BuriedPipeMath.BuryNotches, RM_MachinerySettings.buriedPipeEnabled)")
                       && on2.Contains("MapMeshDirty(c, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings)"),
                    "OnDepthChanged does not re-mesh the square when the buried pipe's seen state flips");
            });

            Case("PipeAtPit_Buried_cut_past_it_keeps_one_net", () =>
            {
                // the run c1-c2-c3: surface pipe on c1 (pump P1, tank T1) and c3 (tank T3), the buried pipe on c2; the player digs c2
                // one notch at a time to the floor of the deepest dig, then fills it back; after each commit the dig break runs
                // (RM_LineDigBreakMath.ToBreak, shipped) on the def's own tag, and the net (RM_NetComponents, shipped) is read
                XElement buried = Def(RM_BuriedPipeMath.DefName), surface = Def("RM_UniversalPipe");
                Assert(surface != null && HasExt(surface, PipeExt) && KindOfDef(surface) == LineKind.RigidPipe, "precondition: the surface pipe is a rigid net pipe");
                bool conducts = HasExt(buried, PipeExt);
                LineKind? kind = KindOfDef(buried);
                int bad = 0, n = 0;
                string first = null;
                foreach (bool rulesOn in new[] { true, false })
                {
                    bool gone = buried == null;   // no buried pipe def: nothing on c2 at all
                    var seq = new List<int>();
                    for (int d = 0; d <= RM_DigDepthMath.MaxDigCeiling; d++) seq.Add(d);
                    for (int d = RM_DigDepthMath.MaxDigCeiling - 1; d >= 0; d--) seq.Add(d);
                    for (int k = 1; k < seq.Count; k++)
                    {
                        n++;
                        var sq = new List<LineKind?> { kind };
                        if (!gone && RM_LineDigBreakMath.ToBreak(rulesOn, seq[k - 1], seq[k], sq, t => t, t => false).Count > 0) gone = true;
                        bool linked = !gone && conducts;
                        List<string> store = Store(linked);
                        bool shows = !gone && RM_BuriedPipeMath.Seen(seq[k], RM_BuriedPipeMath.BuryNotches, true);
                        bool wantShows = seq[k] >= RM_BuriedPipeMath.BuryNotches;
                        if (!store.SequenceEqual(new[] { "T1", "T3" }) || shows != wantShows)
                        {
                            bad++;
                            first = first ?? ("rules " + rulesOn + ", cut " + seq[k - 1] + "->" + seq[k] + ": net [" + string.Join(",", store) + "], shows " + shows);
                        }
                    }
                }
                Report("cuts and fills over a buried pipe after which the net is split or the pipe hides in the open cut", bad, 0, n, first);
                // can-fail: a surface pipe on c2 breaks at the first commit with the rules on, and the net splits
                var s2 = new List<LineKind?> { KindOfDef(surface) };
                Assert(RM_LineDigBreakMath.ToBreak(true, 0, 1, s2, t => t, t => false).Count == 1 && Store(false).SequenceEqual(new[] { "T1" }),
                    "sanity: a surface pipe on the cut square must break and split the net, or the zero above proves nothing");
            });

            Case("PipeAtPit_Buried_def_is_a_net_pipe_built_for_extra_work", () =>
            {
                XElement buried = Def(RM_BuriedPipeMath.DefName), surface = Def("RM_UniversalPipe");
                Assert(buried != null, RM_BuriedPipeMath.DefName + " is not shipped");
                int bad = 0, n = 0;
                string first = null;
                void Want(bool ok, string what) { n++; if (!ok) { bad++; first = first ?? what; } }
                Want(HasExt(buried, PipeExt), "joins the liquid net (RM_UniversalPipeExtension)");
                Want(!HasExt(buried, KindExt), "carries no line tag, so a dig never breaks it and the crossing table is untouched");
                Want((string)buried.Element("thingClass") == "RimMandrake.FlowWorks.Machinery.Building_RM_BuriedPipe", "draws through Building_RM_BuriedPipe");
                Want(buried.Element("graphicData")?.Element("linkFlags")?.Elements("li").Any(e => e.Value == "Custom3") == true, "links with the surface pipe (Custom3)");
                Want((string)buried.Element("designationCategory") == (string)surface.Element("designationCategory"), "in the surface pipe's build tab");
                Want(HasPlaceWorker(buried, GroundWorker), "placed by the dig's ground rule (PlaceWorker_BuriedPipeGround)");
                Want(HasPlaceWorker(buried, ViewWorker) && HasPlaceWorker(surface, ViewWorker), "the pipe view on both pipe defs");
                Want((string)buried.Element("drawPlaceWorkersWhileSelected") == "true" && (string)surface.Element("drawPlaceWorkersWhileSelected") == "true",
                    "the pipe view shows while either pipe is selected");
                Want((string)buried.Element("building")?.Element("isEdifice") == "false", "not an edifice (things stand over it, as over the surface pipe)");
                Want((string)buried.Element("building")?.Element("isTargetable") == "false", "not targetable while in the earth (vanilla hidden conduit)");
                int work = (int?)buried.Element("statBases")?.Element("WorkToBuild") ?? -1;
                int surfaceWork = (int?)surface.Element("statBases")?.Element("WorkToBuild") ?? -1;
                Want(surfaceWork == RM_BuriedPipeMath.SurfacePipeWork, "the formula's surface work is the shipped pipe's (" + surfaceWork + ")");
                Want(work == RM_BuriedPipeMath.WorkToBuild && work == 60 + (int)Math.Round(0.25 * RM_BuriedPipeMath.BuryNotches * RM_DigDepthMath.WorkPerNotch),
                    "work to build " + work + " = the surface pipe's 60 + a quarter-cell trench B notches deep (" + RM_BuriedPipeMath.WorkToBuild + ")");
                Want(work > surfaceWork, "a buried pipe costs extra work (" + work + " against " + surfaceWork + ")");
                Report("buried pipe def promises broken", bad, 0, n, first);
            });

            Case("PipeAtPit_Buried_placed_where_a_canal_may_be_dug", () =>
            {
                // every surface x undug water x the dig's ground verdict: refused on any deck or cover, on undug water and on ground the
                // dig refuses; allowed on diggable solid ground and on a square already dug
                int bad = 0, n = 0;
                string first = null;
                foreach (LineSurface s in Enum.GetValues(typeof(LineSurface)))
                    foreach (bool water in new[] { false, true })
                        foreach (string ground in new[] { null, "Must designate diggable soil, rubble, ice or bare rock ground." })
                        {
                            n++;
                            bool want = s == LineSurface.Excavated || (s == LineSurface.SolidGround && !water && ground == null);
                            string why = RM_BuriedPipeMath.PlacementRefusal(s, water, ground);
                            if ((why == null) != want)
                            {
                                bad++;
                                first = first ?? (s + ", water " + water + ", ground " + (ground ?? "ok") + ": " + (why ?? "allowed"));
                            }
                        }
                Report("squares where burial disagrees with the dig's ground rule", bad, 0, n, first);
                // production: the ground worker reads the same rule as the canal designator (RM_DigSpoil.DigRefusal, undug water)
                string pw = Src("Machinery", "RM_BuriedPipe.cs");
                string allows = Body(pw, "public override AcceptanceReport AllowsPlacing(");
                Assert(allows.Contains("RM_LineCrossing.SurfaceAt(map, loc)") && allows.Contains("RM_DigSpoil.DigRefusal(map, loc, terrain, true)")
                       && allows.Contains("terrain.IsWater") && allows.Contains("RM_BuriedPipeMath.PlacementRefusal("),
                    "PlaceWorker_BuriedPipeGround does not read the square, the water and the dig's ground verdict");
                string dig = Src("Designator_DigCanal.cs");
                Assert(dig.Contains("RM_DigSpoil.DigRefusal(Map, c, terrain, true)") && dig.Contains("terrain.IsWater && !(eng != null && eng.IsExcavated(c))"),
                    "the canal designator's ground rule moved; the burial rule must follow it");
                Assert(pw.Contains("public override bool IsBuildDesignatorVisible(BuildableDef def) => RM_MachinerySettings.buriedPipeEnabled;"),
                    "the switch off does not take the buried pipe out of the build menu");
            });

            Case("PipeAtPit_Buried_pipe_view_shows_every_hidden_cell", () =>
            {
                // runs of buried pipe over every depth pattern of four squares (0..5 notches each, 1296 runs) and every bury depth 1..4:
                // the view outlines exactly the squares where the pipe is hidden (the exposed ones draw themselves); switch off, none
                int bad = 0, n = 0;
                string first = null;
                for (int B = 1; B <= 4; B++)
                for (int code = 0; code < 6 * 6 * 6 * 6; code++)
                {
                    var run = new List<KeyValuePair<int, int>>();
                    for (int k = 0, c = code; k < 4; k++, c /= 6) run.Add(new KeyValuePair<int, int>(k, c % 6));
                    foreach (bool on in new[] { true, false })
                    {
                        n++;
                        List<int> got = RM_BuriedPipeMath.ViewCells(run, B, on).OrderBy(x => x).ToList();
                        List<int> want = on ? run.Where(kv => kv.Value < B).Select(kv => kv.Key).ToList() : new List<int>();
                        if (!got.SequenceEqual(want))
                        {
                            bad++;
                            first = first ?? ("B " + B + ", depths [" + string.Join(",", run.Select(kv => kv.Value)) + "] on " + on + ": view [" + string.Join(",", got) + "]");
                        }
                    }
                }
                Report("runs whose pipe view misses a hidden square or outlines a shown one", bad, 0, n, first);
                // production: the view draws the buried pipes on the map through the same rule
                string pw = Src("Machinery", "RM_BuriedPipe.cs");
                string ghost = Body(pw, "public override void DrawGhost(ThingDef def, IntVec3 center, Rot4 rot, Color ghostCol, Thing thing = null)");
                Assert(ghost.Contains("RM_BuriedPipeMath.ViewCells(") && ghost.Contains("GenDraw.DrawFieldEdges("),
                    "PlaceWorker_BuriedPipeView does not outline the hidden buried squares");
            });

            Case("PipeAtPit_Buried_switch_default_on_off_still_carries", () =>
            {
                string set = Src("Machinery", "RM_MachinerySettings.cs");
                Assert(set.Contains("public static bool buriedPipeEnabled = true;") && set.Contains("Scribe_Values.Look(ref buriedPipeEnabled, \"buriedPipeEnabled\", true);")
                       && set.Contains("ref buriedPipeEnabled,"), "switch buriedPipeEnabled: default on, scribed, drawn");
                // off: a built buried pipe draws plainly at every depth (the player can find and remove it); the net never reads the switch
                int bad = 0, n = 0;
                for (int d = 0; d <= RM_DigDepthMath.MaxDigCeiling; d++)
                {
                    n++;
                    if (!RM_BuriedPipeMath.Seen(d, RM_BuriedPipeMath.BuryNotches, false)) bad++;
                }
                Report("depths where a buried pipe stays hidden with the switch off", bad, 0, n, null);
                string net = Src("Machinery", "RM_LiquidNet.cs");
                Assert(!net.Contains("buriedPipeEnabled"), "the liquid net reads the burial switch: switching it off would cut built runs");
            });
        }

        /// <summary>The fake graph of the run c1-c2-c3: P1 and T1 on c1, T3 on c3; c2 joins its neighbours only while it conducts.</summary>
        private static List<string> Store(bool c2Conducts)
        {
            var g = new HoseNetChecks.G();
            if (c2Conducts) g.Run("c1", "c2", "c3");
            HoseNetChecks.G.Add(g.PipeOf, "P1", "c1");
            HoseNetChecks.G.Add(g.PT, "c1", "T1");
            HoseNetChecks.G.Add(g.PT, "c3", "T3");
            return new RM_NetComponents(g).StoreOf("P1").Tanks.Cast<string>().OrderBy(s => s).ToList();
        }
    }
}
