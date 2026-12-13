using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using RimMandrake.FlowWorks;

namespace RimMandrake.FlowWorks.SelfTest
{
    /// <summary>
    /// FlowWorks 0.2.0 bar drawbridge_clean_shores_and_looks (T_DRAWBRIDGE_LOOK_OFFLINE): "A drawbridge stands on the player's
    /// own shore floor: no bare footing, pad, gate leaves or loose planks show, and its shore pegs and winch read as fixed to that
    /// floor. A steel drawbridge shows the look the player chose, and a timber one has its own look with no chooser. Lowering keeps
    /// its motion, and a raised span still blocks passage." (README L292, L319, L373, L385 of next_version.)
    ///
    /// RANGE (what the game can vary for this bar):
    ///  - material: a drawbridge is Timber or Steel (RM_DrawbridgeMath.IsDrawbridgeTier, owner answer 8); the look chooser question
    ///    also reaches every suspension bridge material (Rope, Timber, Steel, Heavy), since the timber bridge's chooser is the same.
    ///  - look: the bridge record's look, null (no looks loaded: the material pictures) or one of the 4 looks (Scrapper,
    ///    Industrial, Modern, Futuristic); a legacy record reads the default look (RM_DrawbridgeArt.LookOf).
    ///  - part and state: raised leaf (Face, Underside, Edge), planks, winch house, gate shut and open, the frame (face-on posts
    ///    for a north/south bridge, edge-on for east/west) and the far bank's pegs.
    ///  - facing: the bridge runs N, E, S or W; width 1..4 lanes (DrawbridgeMaxWidth); hinge at either bank.
    ///  - surroundings: the shore floor the player laid (any floor or none); a second drawbridge beside it (parallel bridges,
    ///    staggered along their run), so a gate square can be beside another bridge's hinge anchor.
    ///  - settings: cleanShores on (default) or off; drawbridgesEnabled (off: no leaf ever raises; nothing here draws).
    /// REGIMES: Timber (one look, no chooser) / Steel with no look loaded / Steel with each look; clean shores on / off; a gate
    ///  alone / a gate between two bridges, either list order.
    /// LEFT OUT, and why: whether pegs and the winch "read as fixed to the floor" and the posts' exact look are taste, judged on
    ///  the live captures of scene_drawbridge_shores (no offline instrument sees a picture). Whether each candidate picture is
    ///  installed on disk: this staging has no Textures/; selftest_flowworks_drawbridge_art.py checks every candidate on disk.
    ///  The lowering motion: unchanged code (DrawbridgeLeafPose), held by the Drawbridge_* pose cases. Rope and Heavy are never
    ///  drawbridges (no drawbridge art question for them).
    /// </summary>
    internal static class DrawbridgeLookChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private static readonly SuspensionTier[] DrawbridgeTiers = { SuspensionTier.Timber, SuspensionTier.Steel };

        /// <summary>Every picture request of a drawbridge part, with what it must lead with.</summary>
        private static IEnumerable<(string part, string[] cands)> Requests(SuspensionTier t, string look)
        {
            foreach (string v in DrawbridgeArtPaths.LeafViews)
            {
                yield return ("LeafUp_" + v, DrawbridgeArtPaths.LeafUp(t, look, v));
            }
            yield return ("Planks", DrawbridgeArtPaths.Planks(t, look));
            yield return ("Winch", DrawbridgeArtPaths.Winch(t, look));
            yield return ("GateClosed", DrawbridgeArtPaths.Gate(t, look, false));
            yield return ("GateOpen", DrawbridgeArtPaths.Gate(t, look, true));
            DrawbridgeArtPaths.FrameArt f = DrawbridgeArtPaths.Frame(t, look);
            yield return ("FramePost", new[] { f.PostLeft.Path });
            yield return ("FrameEdge", new[] { f.PostEdge.Path });
            yield return ("Pegs", new[] { f.Moor.Path });
        }

        private static bool NamesLook(string path, string look) => path != null && path.Contains(look);

        private static bool NamesAnyLook(string path) => DrawbridgeArtPaths.Looks.Any(l => NamesLook(path, l));

        public static void Run(Action<string, Action> Case)
        {
            Case("DrawbridgeLook_steel_look_beats_material", () =>
            {
                int n = 0, bad = 0;
                string at = null;
                foreach (SuspensionTier t in DrawbridgeTiers)
                {
                    foreach (string look in new string[] { null }.Concat(DrawbridgeArtPaths.Looks))
                    {
                        foreach ((string part, string[] cands) in Requests(t, look))
                        {
                            n++;
                            string why = null;
                            if (t == SuspensionTier.Steel && look != null)
                            {
                                // the chosen look's own picture is asked first (README L385); the material's stays last, the stand-in
                                if (!NamesLook(cands[0], look)) why = "steel " + look + " " + part + " asks " + cands[0] + " first";
                                else if (cands.Length > 1 && NamesAnyLook(cands[cands.Length - 1]) && part != "Pegs")
                                    why = "steel " + look + " " + part + " has no material stand-in last";
                            }
                            else if (cands.Any(NamesAnyLook) && part != "Pegs")
                            {
                                // timber has its own look (README L319); no look loaded: the material pictures
                                why = t + " " + (look ?? "none") + " " + part + " asks a look picture " + string.Join(",", cands);
                            }
                            if (why != null) { bad++; at = at ?? why; }
                        }
                    }
                }
                // the Scrapper steel winch has no steel picture of its own: it hauls with rope, the Scrapper timber winch (README L385)
                string[] scr = DrawbridgeArtPaths.Winch(SuspensionTier.Steel, "Scrapper");
                n++;
                if (!scr.Contains(DrawbridgeArtPaths.Dir + "RM_DrawbridgeWinch_Timber_Scrapper")
                    || Array.IndexOf(scr, DrawbridgeArtPaths.Dir + "RM_DrawbridgeWinch_Timber_Scrapper") > Array.IndexOf(scr, DrawbridgeArtPaths.Dir + "RM_DrawbridgeWinch_Steel"))
                {
                    bad++; at = at ?? "steel Scrapper winch does not reach the rope winch before the plain steel one: " + string.Join(",", scr);
                }
                // a look's posts are drawn whole: the post cut starts at or above the picture's measured top
                foreach (string look in DrawbridgeArtPaths.Looks)
                {
                    DrawbridgeArtPaths.FrameArt f = DrawbridgeArtPaths.Frame(SuspensionTier.Steel, look);
                    foreach (var (side, cut) in new[] { ("left", f.PostLeft), ("right", f.PostRight) })
                    {
                        n++;
                        float topPx = 384f * (1f - cut.V1), bottomPx = 384f * (1f - cut.V0);
                        double wantScale = (bottomPx - topPx) / 300.0;
                        if (topPx > DrawbridgeArtPaths.PostTopPx(look) + 0.01f || Math.Abs(f.PostScale - wantScale) > 1e-4)
                        {
                            bad++; at = at ?? "steel " + look + " " + side + " post cut from " + topPx
                                + " px (picture top " + DrawbridgeArtPaths.PostTopPx(look) + "), scale " + f.PostScale;
                        }
                    }
                }
                Console.WriteLine("        part requests resolving to the wrong owner (look vs material): worst " + bad + ", limit 0, cases " + n
                    + (at == null ? "" : "; first: " + at));
                Assert(bad == 0, "can-fail: " + at);
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                Assert(Body(a, "public static bool PrintDrawbridgeEnd(").Contains("DrawbridgeArtPaths.Frame(r.tier, LookOf(r))")
                    && Body(a, "private static void PrintMooring(").Contains("DrawbridgeArtPaths.Frame(r.tier, LookOf(r))"),
                    "can-fail: the frame and the pegs are cut from the bridge's look");
                Assert(Body(a, "private static void PrintFrame(").Contains("DrawbridgeFrameMath.PostH * art.PostScale"), "can-fail: a look's taller post is drawn whole");
            });

            Case("DrawbridgeLook_timber_no_chooser", () =>
            {
                int n = 0, bad = 0;
                string at = null;
                foreach (SuspensionTier t in Enum.GetValues(typeof(SuspensionTier)))
                {
                    n++;
                    bool want = t == SuspensionTier.Steel || t == SuspensionTier.Heavy;   // "You don't need styles for wooden bridges" (L319)
                    if (RM_SuspensionMath.OffersLookChoice(t) != want) { bad++; at = at ?? t + " offers a chooser: " + !want; }
                }
                Console.WriteLine("        materials whose look chooser is wrong: worst " + bad + ", limit 0, cases " + n + (at == null ? "" : "; first: " + at));
                Assert(bad == 0, "can-fail: " + at);
                string looks = Src("Pits", "Suspension", "RM_SuspensionPatches.cs");
                Assert(Body(looks, "public override IEnumerable<Gizmo> CompGetGizmosExtra()").Contains("!RM_SuspensionMath.OffersLookChoice(r.tier)"),
                    "can-fail: a built timber bridge shows no Choose style");
                string pipe = Src("Machinery", "PipeLook.cs");
                Assert(Body(pipe, "internal static class Patch_Pipe_DesignatorBuild_ProcessInput").Contains("RM_SuspensionMath.OffersLookChoice(b.Tier)"),
                    "can-fail: the timber bridge's build button opens no look menu");
            });

            Case("DrawbridgeLook_clean_shore_layers", () =>
            {
                int n = 0, bad = 0;
                string at = null;
                foreach (bool clean in new[] { true, false })
                {
                    DrawbridgeArtPaths.ShoreLayers s = DrawbridgeArtPaths.ShoreLayersFor(clean);
                    foreach ((string layer, bool on) in new[] { ("pad", s.Pad), ("footing", s.Footing), ("footing outline", s.Ink), ("gate leaves", s.GatePanel) })
                    {
                        n++;
                        if (on == clean) { bad++; at = at ?? layer + (clean ? " printed on a clean shore" : " gone with the switch off"); }
                    }
                }
                // a raised span still blocks passage, whatever the gate draws: the gate's passage never reads the art switch
                foreach (bool locked in new[] { false, true })
                {
                    foreach (bool hold in new[] { false, true })
                    {
                        n++;
                        if (RM_DrawbridgeMath.GateOpensFor(locked, true, hold)) { bad++; at = at ?? "a gate opens with its leaf up"; }
                    }
                }
                Console.WriteLine("        shore layers wrong for the switch, or a raised leaf passable: worst " + bad + ", limit 0, cases " + n + (at == null ? "" : "; first: " + at));
                Assert(bad == 0, "can-fail: " + at);
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                string end = Body(a, "public static bool PrintDrawbridgeEnd(");
                Assert(Regex.IsMatch(end, @"if \(shore\.Pad\)\s*\{\s*PrintRect\(layer, art\.Pad"), "can-fail: the pad prints only with clean shores off");
                string moor = Body(a, "private static void PrintMooring(");
                Assert(Regex.IsMatch(moor, @"if \(shore\.Ink\)\s*\{\s*Printer_Plane\.PrintPlane") && Regex.IsMatch(moor, @"if \(shore\.Footing\)\s*\{[^}]*DrawbridgeArtPaths\.Footing"),
                    "can-fail: the footing and its outline print only with clean shores off");
                Assert(Regex.IsMatch(Body(a, "public static bool DrawGate("), @"if \(!DrawbridgeArtPaths\.ShoreLayersFor\(RM_DrawbridgeSettings\.cleanShores\)\.GatePanel\)\s*\{\s*return true;"),
                    "can-fail: a clean shore draws no gate leaves (and not the vanilla door either)");
                Assert(!a.Contains("DrawPlanks("), "no loose plank stack is drawn");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(!Body(c, "public class Building_DrawbridgeGate : Building_Door").Contains("cleanShores"), "the gate's passage never reads the art switch");
                string set = Src("Pits", "Drawbridge", "RM_DrawbridgeSettings.cs");
                Assert(set.Contains("public static bool cleanShores = true;") && set.Contains("Scribe_Values.Look(ref cleanShores, \"rmDrawbridgeCleanShores\", true);")
                    && set.Contains("ref cleanShores,"), "can-fail: the Mod Setting exists, defaults on, is saved and drawn");
            });

            Case("DrawbridgeLook_gate_reads_its_own_leaf", () =>
            {
                // Two drawbridges side by side (B's lane 0 beside A's last lane), B shifted along the run by -2..2; every lane of A
                // has its gate on its gate square. Every facing, width 1..4, either hinge bank, either list order.
                int n = 0, bad = 0;
                string at = null;
                (int x, int z)[] facing = { (0, 1), (1, 0), (0, -1), (-1, 0) };
                foreach ((int fx, int fz) in facing)
                {
                    int sx = fz, sz = -fx;   // Side = dir rotated clockwise (SuspensionBridgeRecord.Side)
                    for (int w = 1; w <= RM_SuspensionMath.DrawbridgeMaxWidth; w++)
                    {
                        foreach (bool hingeAtFirst in new[] { true, false })
                        {
                            for (int shift = -2; shift <= 2; shift++)
                            {
                                const int len = 6;
                                LeafSpan leaf = new LeafSpan(1, len - 2, hingeAtFirst);
                                (int x, int z) oA = (0, 0), oB = (sx * w + fx * shift, sz * w + fz * shift);
                                for (int lane = 0; lane < w; lane++)
                                {
                                    int gi = RM_DrawbridgePackageMath.GateIndex(leaf);
                                    (int x, int z) gate = (oA.x + sx * lane + fx * gi, oA.z + sz * lane + fz * gi);
                                    foreach (bool aFirst in new[] { true, false })
                                    {
                                        var cands = new List<RM_DrawbridgePackageMath.GateCandidate>();
                                        var names = new List<string>();
                                        foreach ((string name, (int x, int z) o) in aFirst ? new[] { ("A", oA), ("B", oB) } : new[] { ("B", oB), ("A", oA) })
                                        {
                                            int dx = gate.x - o.x, dz = gate.z - o.z;
                                            cands.Add(RM_DrawbridgePackageMath.GateCandidateAt(leaf, w, dx * sx + dz * sz, dx * fx + dz * fz));
                                            names.Add(name);
                                        }
                                        n++;
                                        int pick = RM_DrawbridgePackageMath.PickGateLeaf(cands);
                                        if (pick < 0 || names[pick] != "A")
                                        {
                                            bad++;
                                            at = at ?? "dir (" + fx + "," + fz + ") width " + w + " shift " + shift + " lane " + lane + (aFirst ? " A first" : " B first")
                                                + " -> " + (pick < 0 ? "none" : names[pick]);
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                Console.WriteLine("        gates reading another bridge's leaf: worst " + bad + ", limit 0, cases " + n + (at == null ? "" : "; first: " + at));
                Assert(bad == 0, "can-fail: " + at);
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string body = Body(db, "public static bool LeafOfGate(");
                Assert(body.Contains("RM_DrawbridgePackageMath.GateCandidateAt(l.Span, r.width,") && body.Contains("RM_DrawbridgePackageMath.PickGateLeaf("),
                    "can-fail: the gate's leaf is the shipped picker's");
            });
        }

        private static string Body(string src, string signature) => DrawbridgeChecks.Body(src, signature);
    }
}
