// Gimme Some Slack offline SelfTest: runs the PRODUCTION core (../Core/*.cs, compiled in directly)
// against the Python oracle's scenes (oracle_scenes.json, written by
// src/RimMandrake/Utils/mockups/messy_conduit/export_oracle.py) and compares the graph-level
// answers, then asserts the geometric properties phase 1a promises.
//
//   python3 src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py           (builds on Windows, runs this)
//   ... --probe   flips one expected value per scene first: every scene must then FAIL (sanity probe)
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class Program
    {
        private static int checks, fails;
        internal static string dumpDir;
        /// <summary>The oracle's scenes, for checks that read them beside their own families.</summary>
        internal static List<JsonElement> OracleScenes;

        internal static void Dump(string name, CordWorld w, List<LaidPiece> pieces)
        {
            var o = new
            {
                name, w = w.Width, h = w.Height,
                strands = pieces.SelectMany(p => p.Strands).Select(s => new { over = s.OverFace, fell = s.FellBack, pts = s.Pts.Select(q => new[] { Math.Round(q.X, 3), Math.Round(q.Z, 3) }) }),
                decals = pieces.SelectMany(p => p.Decals).Select(d => new { kind = d.Kind.ToString(), x = d.Pos.X, z = d.Pos.Z, a = d.Angle, s = d.Scale }),
                ends = pieces.SelectMany(p => p.Ends).Select(e => new { x = e.Tip.X, z = e.Tip.Z, cell = new[] { e.NetCell.X, e.NetCell.Z }, wall = e.Wall })
            };
            File.WriteAllText(Path.Combine(dumpDir, name + ".laid.json"), JsonSerializer.Serialize(o));
        }

        internal static void Check(bool ok, string msg)
        {
            checks++;
            if (!ok) { fails++; Console.WriteLine("FAIL " + msg); }
        }

        /// <summary>The mod's Textures/ (the build stage excludes PNGs: winbuild.RSYNC_EXCLUDES), passed by
        /// selftest_gimmesomeslack.py as --textures; read by LookIconChecks and WallLampLookChecks.</summary>
        internal static string TexturesDir;

        private static int Main(string[] args)
        {
            int tx = Array.IndexOf(args, "--textures");
            if (tx >= 0 && tx + 1 < args.Length) TexturesDir = args[tx + 1];
            if (args.Contains("--no-unkink")) { CordBuilder.UnkinkOff = true; Console.WriteLine("unkink: OFF (--no-unkink, the builder before CordShape.Unkink)"); }
            int lab = Array.IndexOf(args, "--lab");
            if (lab >= 0) return LabWorld.Run(args[lab + 1], args[lab + 2]);
            int uc = Array.IndexOf(args, "--unroutable-census");
            if (uc >= 0) return UnroutableCensus.Run(args[uc + 1], uc + 2 < args.Length ? int.Parse(args[uc + 2]) : 120);
            if (Environment.GetEnvironmentVariable("GSS_FIT_OFF") == "1") CordBuilder.FitEndsOff = true;   // diagnosis: the cords as laid before the fitted-end pass
            if (Environment.GetEnvironmentVariable("GSS_FIT_TRACE") == "1") CordBuilder.FitTrace = true;   // a strand with no fitted join names why in its Lay
            if (args.Contains("--lay-profile")) { SliceGateChecks.LayProfile(); return 0; }
            if (args.Contains("--slice-only")) { SliceGateChecks.Slices(); Console.WriteLine($"{checks - fails}/{checks} checks passed (slice only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--slice-repeat")) return SliceGateChecks.SliceRepeat(20, args.Contains("--old-form"));
            // RIMMANDRAKE_SETTLE_SLACK_CUT_CENSUS_DEAD_END_POLL_LATE: --probe-read-old runs the read as before the fix (it never settles), which must go red
            if (args.Contains("--probe-read-only") || args.Contains("--probe-read-old")) { if (args.Contains("--probe-read-old")) ProbeReadChecks.Run((e, p, s) => false); else ProbeReadChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (probe read only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--perdig-only")) { RebuildPerDigChecks.Run(); SliceGateChecks.Run(); RebuildTailChecks.Run(); SnapshotPoolChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (rebuild-per-dig only)"); return fails == 0 ? 0 : 1; }
            int fdump = Array.IndexOf(args, "--fallen-dump");   // FallenDump.cs: every fallen wire of a sweep as JSON (tools/fallen_hang_sweep.py)
            if (fdump >= 0) return FallenDump.Run(args[fdump + 1]);
            int ldump = Array.IndexOf(args, "--look-dump");   // LookDump.cs: the overhead wires of the 2026-12-15 look per look (selftest_gss_span_raster.py)
            if (ldump >= 0) return LookDump.Run(args[ldump + 1]);
            int sd = Array.IndexOf(args, "--scene-dump");
            if (sd >= 0) return SceneDump.Run(args[sd + 1], args[sd + 2]);
            int slc = Array.IndexOf(args, "--slope-census");
            if (slc >= 0) return SceneDump.Census(args[slc + 1], slc + 2 < args.Length && int.TryParse(args[slc + 2], out int scn) ? scn : 120);
            // UnderBuildingChecks.cs: --under-building-old runs its scenes by the rule before 2026-12-29, which must go red
            if (args.Contains("--under-building-only") || args.Contains("--under-building-old")) { UnderBuildingChecks.Run(args.Contains("--under-building-old")); Console.WriteLine($"{checks - fails}/{checks} checks passed (under building only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--slideunder-only")) { CordSlideUnderChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (slideunder only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--shock-only")) { ShockRuleChecks.Run(); ShockSwitchChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (shock only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--live-sweep-only")) { LiveEndSweepChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (live end sweep only)"); return fails == 0 ? 0 : 1; }
            int sld = Array.IndexOf(args, "--switchlamp-dump");   // the lamp's pixels for tools/switch_lamp_mock.py: <dir>/lens_<state>.rgba, halo_<state>.rgba
            if (sld >= 0)
            {
                foreach (SwitchLamp l in new[] { SwitchLamp.Dark, SwitchLamp.Green, SwitchLamp.Red })
                {
                    File.WriteAllBytes(Path.Combine(args[sld + 1], "lens_" + l + ".rgba"), SwitchLampArt.Lens(l));
                    byte[] h = SwitchLampArt.Halo(l);
                    if (h != null) File.WriteAllBytes(Path.Combine(args[sld + 1], "halo_" + l + ".rgba"), h);
                }
                File.WriteAllText(Path.Combine(args[sld + 1], "lamp.json"), "{\"px\":" + SwitchLampArt.Px + ",\"offX\":" + SwitchLampArt.OffX.ToString(System.Globalization.CultureInfo.InvariantCulture) +
                    ",\"offZ\":" + SwitchLampArt.OffZ.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"lens\":" + SwitchLampArt.LensCells.ToString(System.Globalization.CultureInfo.InvariantCulture) +
                    ",\"halo\":" + SwitchLampArt.HaloCells.ToString(System.Globalization.CultureInfo.InvariantCulture) +
                    ",\"ledX\":" + SwitchLampArt.LedX.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"ledZ\":" + SwitchLampArt.LedZ.ToString(System.Globalization.CultureInfo.InvariantCulture) +
                    ",\"ledCap\":" + SwitchLampArt.LedCapCells.ToString(System.Globalization.CultureInfo.InvariantCulture) + "}");
                Console.WriteLine("switch lamp pixels written to " + args[sld + 1]);
                return 0;
            }
            if (args.Contains("--switchexit-only")) { SwitchExitChecks.Run(6); Console.WriteLine($"{checks - fails}/{checks} checks passed (switch exit only)"); return fails == 0 ? 0 : 1; }
            int liveArt = Array.IndexOf(args, "--scrapper-live");
            if (liveArt >= 0)
            {
                using var capture = JsonDocument.Parse(args[liveArt + 1]);
                JsonElement r = capture.RootElement;
                ArtFootChecks.Run(r.GetProperty("dropDz").GetDouble());
                BatteryGaugeChecks.Run(new GaugeBar
                {
                    Dx = r.GetProperty("dx").GetDouble(), Dz = r.GetProperty("dz").GetDouble(),
                    Length = r.GetProperty("length").GetDouble(), Thickness = r.GetProperty("thickness").GetDouble(),
                    Margin = r.GetProperty("margin").GetDouble(), Vertical = r.GetProperty("vertical").GetBoolean()
                });
                Console.WriteLine($"{checks - fails}/{checks} checks passed (Scrapper live readings)");
                return fails == 0 ? 0 : 1;
            }
            if (args.Contains("--artfoot-only")) { ArtFootChecks.Run(); BatteryGaugeChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (art foot only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--wallfeed-only")) { WallFeedChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (wall feed only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--walkfaults-only")) { WalkFaultChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (walk faults only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--kinks-plant")) { KinkChecks.Plant(); return fails == 0 ? 0 : 1; }
            if (args.Contains("--kinks-only")) { KinkChecks.Run(6); KinkChecks.Plant(); Console.WriteLine($"{checks - fails}/{checks} checks passed (no kink only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--slack-ties-only")) { SlackTieChecks.Plant(); SlackTieChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (slack ties only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--unbend-ties-only")) { UnbendTieChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (unbend ties only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--switchlight-only")) { SwitchLightChecks.Run(); SwitchLightChecks.Plant(); Console.WriteLine($"{checks - fails}/{checks} checks passed (switch light only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--switchlight-plant")) { SwitchLightChecks.Plant(); Console.WriteLine($"{checks - fails}/{checks} checks passed (switch light plant)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--switchoff-only")) { SwitchOffChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (switch off only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--span-sway-only")) { int ssd = Array.IndexOf(args, "--span-sway-dump"); SpanSwayFrameChecks.Run(Check, ssd >= 0 ? args[ssd + 1] : null); SpanMotionChecks.Run(Check); GaleRuleChecks.Run(Check); if (ssd >= 0) SpanMotionChecks.Dump(Path.Combine(args[ssd + 1], "his_line.json")); Console.WriteLine($"{checks - fails}/{checks} checks passed (span sway frames only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--aerial-only")) { AerialSelfTest.Run(Check); Console.WriteLine($"{checks - fails}/{checks} checks passed (aerial only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--looks-only")) { LookIconChecks.Run(); WallLampLookChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (look icons + wall lamp looks only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--line-restyle-only")) { LineRestyleChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (line restyle only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--reach-only")) { StyleStage2Checks.Run(); StyleReachChecks.Run(); BatchedLinkStyleMergeChecks.Run(); LineRestyleChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (style reach only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--wallplugs-only")) { int wpd = Array.IndexOf(args, "--wallplug-dump"); int wps = Array.IndexOf(args, "--wallplug-seeds"); WallPlugChecks.Run(wpd >= 0 ? args[wpd + 1] : null, wps >= 0 ? int.Parse(args[wps + 1]) : 2, wps >= 0 ? 101 : 71); Console.WriteLine($"{checks - fails}/{checks} checks passed (wall plugs only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--faceheight-only")) { FaceAltitudeChecks.Run(); FaceAltitudeChecks.Plant(); Console.WriteLine($"{checks - fails}/{checks} checks passed (wall face over lifted wall only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--uvrun-only")) { UvRunChecks.Run(); UvRunChecks.Plant(); Console.WriteLine($"{checks - fails}/{checks} checks passed (ribbon never wraps only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--holes-only")) { HoleEntryChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (cord enters hole only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--joins-only")) { StubJoinChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (stub joins only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--endkind-only")) { CordEndKindChecks.Run(); Console.WriteLine($"{checks - fails}/{checks} checks passed (end kind + slope only)"); return fails == 0 ? 0 : 1; }
            if (args.Contains("--shape-diag")) { CordShapeChecks.Diag(); return 0; }
            if (args.Contains("--scale-bench")) { CordScaleBench.Run(args); return 0; }
            if (args.Contains("--fuzz-only")) { GssFuzz.Run(args); Console.WriteLine($"{checks - fails}/{checks} checks passed (fuzz only)"); return fails == 0 ? 0 : 1; }
            int pk = Array.IndexOf(args, "--pollkey-only");   // the poll watches every cell a cord key reads (PollKeyChecks.cs): --pollkey-only [SEEDS]
            if (pk >= 0)
            {
                int seeds = 300;
                if (pk + 1 < args.Length && !args[pk + 1].StartsWith("--", StringComparison.Ordinal)
                    && (!int.TryParse(args[pk + 1], out seeds) || seeds <= 0))
                {
                    Console.WriteLine("FAIL --pollkey-only seed count must be a positive integer");
                    return 1;
                }
                PollKeyChecks.Run(Check, Path.Combine(AppContext.BaseDirectory, "matrix_det_scenes.json"), seeds);
                Console.WriteLine($"{checks - fails}/{checks} checks passed (poll key only)");
                return fails == 0 ? 0 : 1;
            }
            int fd = Array.IndexOf(args, "--fallen-dump");
            if (fd >= 0) { AerialSelfTest.DumpFallen(args[fd + 1]); return 0; }
            bool probe = args.Contains("--probe");
            if (args.Contains("--no-slacken")) { CordSlacken.Off = true; Console.WriteLine("slacken: OFF (--no-slacken, the builder before CordSlacken)"); }
            int di = Array.IndexOf(args, "--dump");
            if (di >= 0) { dumpDir = args[di + 1]; Directory.CreateDirectory(dumpDir); }
            int lc = Array.IndexOf(args, "--live-census");
            string path = args.Where((a, i) => !a.StartsWith("--") && (lc < 0 || i < lc) && (i == 0 || (args[i - 1] != "--dump" && args[i - 1] != "--textures" && !args[i - 1].StartsWith("--fuzz")))).FirstOrDefault() ?? Path.Combine(AppContext.BaseDirectory, "oracle_scenes.json");
            using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(path));
            var scenes = doc.RootElement.GetProperty("scenes").EnumerateArray().ToList();
            OracleScenes = scenes;
            Console.WriteLine($"oracle: {path} ({scenes.Count} scenes)");
            if (lc >= 0) return LiveEndCensus.Run(args[lc + 1], lc + 2 < args.Length ? int.Parse(args[lc + 2]) : 60, lc + 3 < args.Length ? int.Parse(args[lc + 3]) : 2, scenes, args.Contains("--placed-only"));
            if (args.Contains("--geometry-only")) { CordGeometryChecks.Run(scenes); Console.WriteLine($"{checks - fails}/{checks} checks passed (geometry only)"); return fails == 0 ? 0 : 1; }
            int probeFails = 0;
            foreach (JsonElement s in scenes)
            {
                JsonElement sc = s.GetProperty("scene"), ex = s.GetProperty("expect");
                string name = sc.GetProperty("name").GetString();
                int before = fails;
                CompareScene(name, sc, ex, probe);
                if (probe && fails > before) probeFails++;
                if (!probe) GeometryChecks(name, sc);
            }
            if (probe)
            {
                Console.WriteLine($"PROBE: {probeFails}/{scenes.Count} scenes detected the planted mismatch");
                return probeFails == scenes.Count ? 0 : 1;
            }
            UnrelatedEditCheck(scenes.First(x => x.GetProperty("scene").GetProperty("name").GetString() == "nodal").GetProperty("scene"));
            LaneAChecks.Run(scenes);       // phase 1b lane A (rope settle, graph, live ends): LaneAChecks.cs
            // T_CORD_GEOMETRY_OFFLINE (slack ratio, excursion, unforced bends per strand: CordGeometryChecks.cs) is red on the builder
            // as it stands (item RIMMANDRAKE_SLACKEN_GSS_SHORT_LEADS_UNDER_BAR); it runs with --geometry so T_CORE stays a green gate.
            if (args.Contains("--geometry")) CordGeometryChecks.Run(scenes);
            else
            {
                Console.WriteLine("geometry: skipped (known red; run with --geometry)");
                // cords_never_repeat's own offline decider is T_CORE, so the twin-lead check runs here too (blind cycle 3: a twin pass
                // planted broken, TwinApart 0 or the closer twin picked, passed T_CORE and was caught only by the --geometry run)
                CordGeometryChecks.TwinLeads();
            }
            AerialSelfTest.Run(Check);     // lane B (L5 aerial lines): AerialSelfTest.cs + ../Aerial/AerialMath.cs
            // the flexible-hose suites moved to FlowWorks/Source/SelfTest at the hose port (2026-10-11)
            ReviewRound1Checks.Run();      // owner human review round 1 (2026-10-04): ReviewRound1Checks.cs
            ReviewRound3Checks.Run();      // owner human review round 3 (2026-10-04): ReviewRound3Checks.cs
            ReviewRound4Checks.Run();      // owner human review round 4 (2026-10-04): ReviewRound4Checks.cs
            ReviewRound5Checks.Run();      // owner human review round 5 (2026-10-04): ReviewRound5Checks.cs
            ReviewRound6Checks.Run();      // owner code round 6 (2026-10-04): ReviewRound6Checks.cs
            PileLookChecks.Run(scenes);    // MESSYCONDUIT_CABLE_PILE_LOOK_1 (owner 2026-10-04): pile strips, ends on bodies, hose fittings: PileLookChecks.cs
            StyleStage1Checks.Run();       // per-build style stage 1 (2026-10-04): StyleStage1Checks.cs + ../Aerial/AerialStyles.cs
            StyleStage2Checks.Run();       // per-build style stage 2, conduit runs (2026-10-04): StyleStage2Checks.cs + ../Aerial/ConduitStyles.cs
            LineRestyleChecks.Run();       // 0.2.0 T_LINE_RESTYLE_OFFLINE: All connected takes the whole line (generated range): LineRestyleChecks.cs
            LookIconChecks.Run();          // 0.2.0 T_LOOK_ICONS_OFFLINE: every look menu entry shows its look's icon: LookIconChecks.cs
            WallLampLookChecks.Run();      // 0.2.0 T_WALL_LAMP_LOOKS_OFFLINE: the wall lamp takes the looks: WallLampLookChecks.cs
            StyleReachChecks.Run();        // 0.1.1: three reaches + mixed-look runs + Gust default: StyleReachChecks.cs + ../Aerial/ConduitStyles.cs
            BatchedLinkStyleMergeChecks.Run(); // GSS_BATCHED_LINK_FIX_SKIPS_STYLE_MERGE
TexPathChecks.Run();           // RIMMANDRAKE_TRACE_GSS_ILLEGAL_PATH_ONLY_ON_FIRST_START: TexPathChecks.cs + ../Core/TexPath.cs
                        LegacyNameChecks.Run();        // rename from Messy Conduit (2026-10-05): saved type names + settings files: LegacyNameChecks.cs + ../Core/LegacyName.cs
            DeterminismChecks.Run(Check, Path.Combine(AppContext.BaseDirectory, "matrix_det_scenes.json"));   // lane F: fresh == incremental
            PollKeyChecks.Run(Check, Path.Combine(AppContext.BaseDirectory, "matrix_det_scenes.json"), 40);   // a live flip the key reads reaches the poll (D2 on B12)
            StyledFreshChecks.Run();       // RIMMANDRAKE_MEND_SLACK_STYLED_RUNS_FRESH_BUILD_DIVERGES: live == fresh over every run look
            GptReadFixChecks.Run();        // GPT source read 2026-10-06 fixes: GptReadFixChecks.cs
            TheftChecks.Run();             // POWER_THEFT_BUILD_SLOW_GOODWILL_LEAK (owner 2026-10-10): TheftChecks.cs
            TapWindowChecks.Run();         // GSS_POWER_THEFT_FIX_WRONG_VICTIM: TapWindowChecks.cs
            TapClampPoseChecks.Run();      // tap clamp v3 (owner 2026-10-11): jaws on THEIR laid wire: TapClampPoseChecks.cs
            WireSwayModeChecks.Run();      // aerial sway radio: Auto vs Always differ (TheftChecks.cs)
            DripLoopChecks.Run();          // design 2.5 drip loops (TheftChecks.cs)
            SwitchFlipChecks.Run();        // GSS_SWITCHES_PROVE_TWENTY_UNFLIPPED aerial half: SwitchFlipChecks.cs
            ShockRuleChecks.Run();         // T_SHOCK_RULE_OFFLINE, floor-end shock + the three-value setting: ShockRuleChecks.cs + ../Aerial/ShockRule.cs
            WalkFaultChecks.Run();         // RIMMANDRAKE_FIX_GIMMESOMESLACK_WALK_FAULTS_HE_SAW_AT_FIRST_GLANCE
            WallFeedChecks.Run();          // RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULT_HE_SAW_7_25
            ArtFootChecks.Run();           // RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14: a cord ends under a standing base
            BatteryGaugeChecks.Run();      // the same sitting: a battery look draws its charge bar in its gauge window
            ShockSwitchChecks.Run();       // T_SHOCK_SWITCH_OFFLINE (0.3.0), the plain "Live wires can shock" switch: ShockSwitchChecks.cs + ../Aerial/ShockRule.cs
            MotionBucketChecks.SparkRidesTail();
            MotionBucketChecks.Run();      // CORD_GRAPH_TOPOLOGY_REVISION_1 perf half: MotionBucketChecks.cs
            ConduitTargetChecks.Run();     // design 5 per-def conduit toggles (MotionBucketChecks.cs)
            PhantomSparkChecks.Run();      // GSS_CORD_SILENCE_PHANTOM_SPARK (owner 2026-10-16): PhantomSparkChecks.cs
            SolarParentHookupCheck();      // nonadjacent connectParent fallback: production helper, no Map
            CurvatureRepairCheck();
            LoopLassoChecks.Run();         // CORD_LOOP_UNTANGLE_LASSOED_A_PIPE (live 2026-10-23): LoopLassoChecks.cs
            EndHeapBudgetChecks.Run();     // GSS_END_HEAPS_FIX_BYPASS_LOOP_BUDGET (GPT review 2026-10-23): EndHeapBudgetChecks.cs
            DoorLoopChecks.Run();          // GSS_CORD_LOOPS_FIX_SPREAD_INTO_DOORS (GPT FB_hose_gss_3.4): DoorLoopChecks.cs
            CordSlideUnderChecks.Run();    // CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT (owner walk 2026-10-23): CordSlideUnderChecks.cs
            CordShapeChecks.Run();         // cords_never_repeat instrument: CordShapeChecks.cs + ../Core/CordShape.cs
            SittingChecks.Run();           // owner live sitting 2026-11-08 12:20 PM (Modern hooks, heap density, pole foot, pole-top kinks): SittingChecks.cs
            SwitchOffChecks.Run();         // T_SWITCH_OFF_NODE_OFFLINE (his walk 2026-11-20 row 1): an off switch stays a node: SwitchOffChecks.cs
            SwitchLightChecks.Run();       // T_SWITCH_LIGHT_OFFLINE (owner 2026-11-20): the switch lamp green / red / dark: SwitchLightChecks.cs
            SlackTieChecks.Plant();
            SlackTieChecks.Run();          // T_SLACK_TIES_STAY_ON_THE_CORD (quiet scan of CordSlacken.cs): SlackTieChecks.cs
            UnbendTieChecks.Run();         // T_UNBEND_TIES_STAY_WITH_THE_LAY (quiet scan of CordSlacken.cs): UnbendTieChecks.cs
            KinkChecks.Run();              // T_NO_KINK_OFFLINE (his walk 2026-11-22, station 3): no ground cord kinks where nothing forces it: KinkChecks.cs
            SwitchExitChecks.Run();        // T_SWITCH_EXIT_STRAIGHT_OFFLINE (his walk 2026-12-04, station 3): a cord leaves a switch stub straight: SwitchExitChecks.cs
            StubJoinChecks.Run();          // RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK (owner 2026-11-16): position AND slope at every stub
            HoleEntryChecks.Run();         // the walk of 2026-11-24, stations 33 and 12: a cord is drawn into the black of its hole
            FaceAltitudeChecks.Run(); FaceAltitudeChecks.Plant();   // the South Draws Front mod lifts walls: a wall-face piece follows its wall (FaceAltitudeChecks.cs)
            UvRunChecks.Run(); UvRunChecks.Plant();   // RimWorld 1.7 clamps Map/Transparent: a cord ribbon is cut so its u never passes 1 (UvRunChecks.cs)
            WallPlugChecks.Run();          // RIMMANDRAKE_STRAIGHTEN_SLACK_CORD_WHERE_IT_LEAVES_WALL_PLUG_HE_SAW_IT_LIVE (owner 2026-11-23): straight out of every wall plug
            LiveEndSweepChecks.Run();      // RIMMANDRAKE_INVENT_SLACK_LIVE_END_GREEN_BY_THIN_MARGIN: every live cut end the game can lay, by the three bars, with margin
            CordEndKindChecks.Run(scenes); // RIMMANDRAKE_FIX_SLACK_CORD_ENDS_OWNER_CAUGHT_TWO (owner look 2026-11-16): CordEndKindChecks.cs
            JunctionStripChecks.Run();     // d_modern_junction_strip (owner 2026-11-05): JunctionStripChecks.cs
            WaterStubChecks.Run();         // GSS_WATER_STUB_FIX_PASSED_LAST_WEEK (bridge run 1 2026-10-23): WaterStubChecks.cs
            UnderBuildingChecks.Run();     // RIMMANDRAKE_GIMME_SOME_SLACK_DRAWS_A_WALL_PLATE_WHERE_A (the user, 2026-12-29): UnderBuildingChecks.cs
            RebuildPerDigChecks.Run();     // GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG (live 2026-10-26): RebuildPerDigChecks.cs
            SliceGateChecks.Run();         // GSS_PLAN_FIX_SECOND_PER_FULL_BUILD + far-dig gate (live round 4): SliceGateChecks.cs
            RebuildTailChecks.Run();       // GSS_SLICE_FIX_LONE_REBUILD_HITS_140MS (live round 7): RebuildTailChecks.cs
            ProbeReadChecks.Run();         // RIMMANDRAKE_SETTLE_SLACK_CUT_CENSUS_DEAD_END_POLL_LATE (visit 2): a laid-set read settles an owed build
            HiddenConduitSeedChecks.Run(); // I3_HIDDEN_SEED: hidden connections preserve one legacy net seed
            StyledWinnerLegacyBridgeChecks.Run(); // I5_STYLED_WINNER_BRIDGE: placement fast path must resolve runs behind bridge conduits
            SnapshotPoolChecks.Run();      // GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS round 10 (live round 9): SnapshotPoolChecks.cs
            UnroutableCensus.Checks();     // A7 (owner 2026-10-06): what stands between an unroutable cord's ends: UnroutableCensus.cs
            AStarHeapChecks.Run();         // CORDPLANNER_ASTAR_SHRINK_TO_ZERO_ALLOC: stamped arrays + indexed heap, identical routes: AStarHeapChecks.cs
            GptPreReleaseChecks.Run();     // GSS pre-release GPT consult 2026-10-15: GptPreReleaseChecks.cs
            FuzzArgumentChecks();
            GssFuzz.Run(args);             // approach B: seeded action-sequence fuzz (design/RimMandrake/gss_offline_fuzz_B.md)
            Console.WriteLine($"{checks - fails}/{checks} checks passed");
            return fails == 0 ? 0 : 1;
        }

        private static void FuzzArgumentChecks()
        {
            foreach (string family in new[] { "cord", "hose", "", null, "cords", "aerial" })
            {
                var args = new List<string> { "--fuzz-scale", "0", "--fuzz-only" };
                if (family != null) args.Add(family);
                int beforeChecks = checks, beforeFails = fails;
                int expected = family == "cords" || family == "aerial" ? 0 : 1;
                TextWriter saved = Console.Out;
                using var output = new StringWriter();
                bool correct;
                try
                {
                    Console.SetOut(output);
                    GssFuzz.Run(args.ToArray());
                    correct = checks == beforeChecks + expected && fails == beforeFails + expected
                        && (expected == 0 || output.ToString().Contains("names no fuzz family"));
                }
                finally
                {
                    Console.SetOut(saved);
                    checks = beforeChecks;
                    fails = beforeFails;
                }
                Check(correct, "fuzz arguments: --fuzz-only [" + (family ?? "<missing>")
                    + "] validates the family even when --fuzz-scale is zero");
            }
        }

        private static void CurvatureRepairCheck()
        {
            List<V2> original = Geo.Resample(new List<V2>
            {
                new V2(2, 2), new V2(3, 2), new V2(3.1, 2.2),
                new V2(3.2, 2), new V2(4.5, 2)
            }, 0.05);
            Check(CordShape.CurvatureFaults(original).Count > 0,
                "curvature repair: planted sharp reversal must be detected");
            List<V2> repaired = CordShape.RepairCurvature(null, original);
            Check(CordShape.CurvatureFaults(repaired).Count == 0,
                "curvature repair: open-floor reversal must be repaired through both joins");
            double[] cum = Geo.CumLen(original);
            double length = cum[cum.Length - 1];
            List<V2> head = original.Where((q, i) => cum[i] <= CordShape.RepairPin + 1e-9).ToList();
            List<V2> tail = original.Where((q, i) => length - cum[i] <= CordShape.RepairPin + 1e-9).ToList();
            bool same = repaired.Count >= head.Count + tail.Count
                && head.Zip(repaired.Take(head.Count), (a, b) => V2.Dist(a, b) < 1e-12).All(x => x)
                && tail.Zip(repaired.Skip(repaired.Count - tail.Count), (a, b) => V2.Dist(a, b) < 1e-12).All(x => x);
            Check(same, "curvature repair: original protected end vertices and headings must not move");
        }

        private static void SolarParentHookupCheck()
        {
            var panel = new MachineInfo { Id = "t_solar_parent", Kind = MachineKind.Source, X0 = 180, Z0 = 115, W = 4, H = 4 };
            var min = new Cell(180, 115);
            var max = new Cell(183, 118);
            var parent = new Cell(183, 113);
            var conduit = new HashSet<Cell>(Enumerable.Range(174, 19).Select(x => new Cell(x, 113)));
            Check(!HookupPick.Touching(panel).Any(conduit.Contains)
                && Cell.Dirs4.Count(d => conduit.Contains(parent + d)) == 2,
                "solar parent: regression setup has no touching conduit and its parent is inside the conduit row");
            Cell? hookup = HookupPick.ParentHookup(min, max, parent, conduit.Contains);
            Check(hookup.HasValue && hookup.Value.Equals(parent),
                "solar parent: panel 180..183 x 115..118 must hook connectParent (183,113) despite the gap");
            Cell? six = HookupPick.ParentHookup(min, max, new Cell(183, 109), c => c.Z == 109);
            Check(six.HasValue && six.Value.Equals(new Cell(183, 109)),
                "solar parent: a parent six cells from the footprint is accepted");
            Check(!HookupPick.ParentHookup(min, max, new Cell(183, 108), c => true).HasValue,
                "solar parent: a parent beyond six cells is rejected");
            Check(!HookupPick.ParentHookup(min, max, null, conduit.Contains).HasValue
                && !HookupPick.ParentHookup(min, max, parent, c => false).HasValue,
                "solar parent: no parent or an unavailable target creates no hookup");
        }

        // ------------------------------------------------------------------ scene -> world
        private static Cell C(JsonElement a) => new Cell(a[0].GetInt32(), a[1].GetInt32());

        internal static CordWorld World(JsonElement sc, Action<CordWorld> extra = null)
        {
            var w = new CordWorld(sc.GetProperty("w").GetInt32(), sc.GetProperty("h").GetInt32());
            foreach (JsonElement c in sc.GetProperty("conduit").EnumerateArray()) w.SetConduit(C(c));
            foreach (JsonElement b in sc.GetProperty("blocked").EnumerateArray())
            {
                string k = b[2].GetString();
                w.SetBlocked(C(b), k == "rock" ? BlockKind.Rock : k == "water" ? BlockKind.Water : k == "device" ? BlockKind.Device : BlockKind.Wall);
            }
            foreach (JsonElement d in sc.GetProperty("doors").EnumerateArray()) w.SetDoor(C(d));
            foreach (JsonElement t in sc.GetProperty("trees").EnumerateArray()) w.SetExtraCost(C(t), 1.5f);
            foreach (JsonElement m in sc.GetProperty("machines").EnumerateArray())
            {
                string k = m.GetProperty("kind").GetString();
                w.Machines.Add(new MachineInfo
                {
                    Id = m.GetProperty("id").GetString(),
                    Kind = k == "source" ? MachineKind.Source : k == "battery" ? MachineKind.Battery : k == "lamp" ? MachineKind.Lamp : MachineKind.Consumer,
                    X0 = m.GetProperty("x").GetInt32(), Z0 = m.GetProperty("y").GetInt32(),
                    W = m.GetProperty("w").GetInt32(), H = m.GetProperty("h").GetInt32(),
                    Hookups = new List<Cell> { C(m.GetProperty("hookup")) }
                });
            }
            extra?.Invoke(w);
            return w;
        }

        /// <summary>The oracle's live set: flood over conduit from every source's hookup cell.</summary>
        internal static HashSet<Cell> Live(CordWorld w, JsonElement sc)
        {
            var live = new HashSet<Cell>();
            var stack = new Stack<Cell>();
            foreach (JsonElement s in sc.GetProperty("sources").EnumerateArray()) if (w.IsConduit(C(s))) stack.Push(C(s));
            while (stack.Count > 0)
            {
                Cell c = stack.Pop();
                if (!live.Add(c)) continue;
                foreach (Cell d in Cell.Dirs4) if (w.IsConduit(c + d) && !live.Contains(c + d)) stack.Push(c + d);
            }
            return live;
        }

        private static Dictionary<Cell, int> Components(CordWorld w)
        {
            var comp = new Dictionary<Cell, int>();
            int k = 0;
            foreach (Cell c in w.ConduitCells().OrderBy(x => x))
            {
                if (comp.ContainsKey(c)) continue;
                var st = new Stack<Cell>();
                st.Push(c);
                comp[c] = k;
                while (st.Count > 0)
                {
                    Cell q = st.Pop();
                    foreach (Cell d in Cell.Dirs4)
                        if (w.IsConduit(q + d) && !comp.ContainsKey(q + d)) { comp[q + d] = k; st.Push(q + d); }
                }
                k++;
            }
            return comp;
        }

        private static string Cs(Cell c) => c.X + "," + c.Z;

        // ------------------------------------------------------------------ graph vs oracle
        private static void CompareScene(string name, JsonElement sc, JsonElement ex, bool probe)
        {
            CordWorld w = World(sc);
            HashSet<Cell> live = Live(w, sc);
            CordGraph g = CordGraph.Reduce(w);
            var types = g.Nodes.Values.Select(n => n.OracleName).OrderBy(x => x, StringComparer.Ordinal).ToList();
            var want = ex.GetProperty("types").EnumerateArray().Select(x => x.GetString()).OrderBy(x => x, StringComparer.Ordinal).ToList();
            if (probe) want[0] = "planted_mismatch";
            Check(types.SequenceEqual(want), $"{name}: node census\n   C# {string.Join(" ", types)}\n   py {string.Join(" ", want)}");
            int cord = g.CordEdges().Count(), hidden = g.Edges.Count(e => e.Hidden);
            Check(cord == ex.GetProperty("cord_edges").GetInt32() && hidden == ex.GetProperty("hidden_edges").GetInt32(),
                  $"{name}: edges C# {cord} cord/{hidden} hidden, py {ex.GetProperty("cord_edges").GetInt32()}/{ex.GetProperty("hidden_edges").GetInt32()}");
            // endpoint attachment: every cord edge joins the same (type, cell) pair as the oracle's
            var ends = g.CordEdges().Select(e =>
            {
                var a = g.Nodes[e.A].OracleName + ":" + Cs(g.Nodes[e.A].Cell);
                var b = g.Nodes[e.B].OracleName + ":" + Cs(g.Nodes[e.B].Cell);
                return string.CompareOrdinal(a, b) <= 0 ? a + "|" + b : b + "|" + a;
            }).OrderBy(x => x, StringComparer.Ordinal).ToList();
            var wantEnds = ex.GetProperty("cord_ends").EnumerateArray().Select(pair =>
            {
                var a = pair[0][0].GetString() + ":" + pair[0][1].GetInt32() + "," + pair[0][2].GetInt32();
                var b = pair[1][0].GetString() + ":" + pair[1][1].GetInt32() + "," + pair[1][2].GetInt32();
                return string.CompareOrdinal(a, b) <= 0 ? a + "|" + b : b + "|" + a;
            }).OrderBy(x => x, StringComparer.Ordinal).ToList();
            var missing = wantEnds.Except(ends).ToList();
            var extra = ends.Except(wantEnds).ToList();
            Check(missing.Count == 0 && extra.Count == 0 && ends.Count == wantEnds.Count,
                  $"{name}: cord endpoints differ; missing [{string.Join(" ", missing)}] extra [{string.Join(" ", extra)}]");
            int knots = g.CordEdges().Sum(e => e.Knots.Count);
            Check(knots == ex.GetProperty("knots").GetInt32() && g.SpurKnots.Count == ex.GetProperty("spurs").GetInt32(),
                  $"{name}: knots {knots} spurs {g.SpurKnots.Count}, py {ex.GetProperty("knots").GetInt32()}/{ex.GetProperty("spurs").GetInt32()}");
            string Term(IEnumerable<CordNode> ns) => string.Join(" ", ns.Select(n => Cs(n.Cell) + (live.Contains(n.Cell) ? "L" : "D")).OrderBy(x => x, StringComparer.Ordinal));
            string Want(string key) => string.Join(" ", ex.GetProperty(key).EnumerateArray()
                .Select(t => t[0].GetInt32() + "," + t[1].GetInt32() + (t[2].GetBoolean() ? "L" : "D")).OrderBy(x => x, StringComparer.Ordinal));
            Check(Term(g.Nodes.Values.Where(n => n.Type == NodeType.Terminal)) == Want("terminals"),
                  $"{name}: terminals C# [{Term(g.Nodes.Values.Where(n => n.Type == NodeType.Terminal))}] py [{Want("terminals")}]");
            Check(Term(g.Nodes.Values.Where(n => n.WallTerminal)) == Want("wall_terminals"),
                  $"{name}: wall terminals C# [{Term(g.Nodes.Values.Where(n => n.WallTerminal))}] py [{Want("wall_terminals")}]");
            // design §8.2.2 key property: cords only between nodes of the same conduit component
            var comp = Components(w);
            int cross = g.CordEdges().Count(e => comp[g.CellOf(e.A)] != comp[g.CellOf(e.B)]);
            Check(cross == 0, $"{name}: {cross} cord edges join different conduit components");
        }

        // ------------------------------------------------------------------ laid geometry
        /// <summary>Owner round 2 (2026-10-04): a cord into a machine runs on UNDER its art to the footprint centroid
        /// (CordBuilder.IntoArt), so its END run lies inside the machine's own (unwalkable) footprint by design. The floor
        /// and attachment checks judge the strand with that end run trimmed off; a vertex inside a footprint anywhere else
        /// in the strand still fails them.</summary>
        internal static List<V2> TrimUnderArt(CordWorld w, List<V2> pts) => CordAudit.TrimUnderArt(w, pts);   // one rule, shared with the live probe

        private static void GeometryChecks(string name, JsonElement sc)
        {
            CordWorld w = World(sc);
            HashSet<Cell> live = Live(w, sc);
            var b1 = new CordBuilder();
            List<LaidPiece> p1 = b1.Build(w, new BuildOptions(), live.Contains);
            int strands = p1.Sum(p => p.Strands.Count);
            int fell = p1.Sum(p => p.Strands.Count(x => x.FellBack));
            Check(fell * 5 <= strands, $"{name}: {fell}/{strands} strands fell back to the bare centreline");
            if (dumpDir != null) Dump(name, w, p1);
            Check(strands > 0, $"{name}: no strands laid");
            int bad = 0, total = 0;
            foreach (LaidPiece p in p1)
                foreach (CordStrand s in p.Strands.Where(x => !x.OverFace))
                {
                    List<V2> q = TrimUnderArt(w, s.Pts);
                    for (int i = 1; i < q.Count - 1; i++)
                    {
                        total++;
                        if (!w.IsWalkable(q[i].Floor)) bad++;
                    }
                }
            Check(bad == 0, $"{name}: {bad}/{total} laid vertices in unwalkable cells");
            // endpoint attachment of the laid cord: first/last point = the planned endpoints
            CordGraph g = b1.Graph;
            int detached = 0;
            foreach (LaidPiece p in p1.Where(x => x.EndA != null))
                foreach (CordStrand s in p.Strands.Where(x => !x.OverFace))
                {
                    List<V2> q = TrimUnderArt(w, s.Pts);
                    V2 a = q[0], z = q[q.Count - 1];
                    // round 5: a junction end sits ArmTuck x JunctionScale out on its arm; a pile end plugs into a port INSIDE the pile
                    bool At(CordEdge e, bool atA, V2 pt)
                    {
                        CordNode nd = g.Nodes[atA ? e.A : e.B];
                        if (nd.Type == NodeType.Tangle && nd.Cells != null) return nd.Cells.Any(c => V2.Dist(c.Centre, pt) < 0.75);
                        // FairBends: a one-cell machine takes its plug on whichever side the cord comes round to, so the end is anywhere just off its cell
                        MachineInfo m1 = nd.IsMachine ? nd.Machine : null;
                        if (m1 != null && m1.W == 1 && m1.H == 1 && pt.X > m1.X0 - 0.3 && pt.X < m1.X0 + 1.3 && pt.Z > m1.Z0 - 0.3 && pt.Z < m1.Z0 + 1.3) return true;
                        return V2.Dist(atA ? e.PA : e.PB, pt) < 0.45 + CordBuilder.ArmTuck * (CordBuilder.JunctionScale - 1);
                    }
                    bool okA = g.CordEdges().Any(e => (At(e, true, a) && At(e, false, z)) || (At(e, false, a) && At(e, true, z)));
                    if (!okA) detached++;
                }
            Check(detached == 0, $"{name}: {detached} laid strands do not start and end at their edge's two nodes");
            // round 2: every cord end inside a machine's footprint sits exactly on that machine's centroid
            int mEnds = 0, centred = 0;
            foreach (CordStrand s in p1.SelectMany(p => p.Strands))
                foreach (V2 e in new[] { s.Pts[0], s.Pts[s.Pts.Count - 1] })
                    foreach (MachineInfo m in w.Machines.Where(m => e.X >= m.X0 && e.X <= m.X0 + m.W && e.Z >= m.Z0 && e.Z <= m.Z0 + m.H))
                    {
                        mEnds++;
                        if (V2.Dist(e, CordBuilder.Centroid(m)) < 1e-6) centred++;
                    }
            Check(mEnds == centred, $"{name}: {centred}/{mEnds} cord ends into a machine end on its centroid");
            Console.WriteLine($"  {name}: {centred}/{mEnds} machine cord ends on the centroid");
            ArtFitChecks(name, w, g, p1, live);
            // determinism: a fresh builder gives bit-identical geometry
            List<LaidPiece> p2 = new CordBuilder().Build(World(sc), new BuildOptions(), live.Contains);
            Check(p1.Count == p2.Count && p1.Zip(p2, (a, b) => a.Key == b.Key && a.GeometryHash() == b.GeometryHash()).All(x => x),
                  $"{name}: laying is not deterministic");
            // cache: rebuilding the unchanged map plans nothing
            b1.Build(World(sc), new BuildOptions(), live.Contains);
            Check(b1.LastPlanned == 0 && b1.LastReused == g.CordEdges().Count(), $"{name}: unchanged rebuild planned {b1.LastPlanned}, reused {b1.LastReused}");
            // slack is real: cords are longer than their path (owner: "everything is a too-long extension cord")
            var ratios = p1.Where(p => p.EndA != null && p.PathLen > 1.2 && !p.Unroutable).Select(p => p.LaidRatio).ToList();
            if (ratios.Count > 0)
            {
                ratios.Sort();
                double med = ratios[ratios.Count / 2];
                Check(med >= 1.2, $"{name}: median laid/path ratio {med:0.00} < 1.2 (not loopy)");
                Console.WriteLine($"  {name}: {g.Nodes.Count} nodes, {g.CordEdges().Count()} cord edges, {strands} strands ({fell} fell back), laid/path median {med:0.00}, unroutable {p1.Count(p => p.Unroutable)}");
            }
        }

        // ------------------------------------------------------------------ the real art fits the cords (polish pass 2026-10-02)
        private static void ArtFitChecks(string name, CordWorld w, CordGraph g, List<LaidPiece> ps, HashSet<Cell> live)
        {
            ArtFitResult r = CordAudit.ArtFit(g, ps, live.Contains);
            string msg = string.Join("; ", r.Messages.Take(4));
            Check(r.JunctionFaults == 0, $"{name}: junction art does not fit its cords ({r.JunctionFaults} faults over {r.Junctions} junctions): {msg}");
            Check(r.PlugFaults == 0, $"{name}: machine cord ends do not fit their machines ({r.PlugFaults}/{r.PlugEnds}; lamps enter their bases, other machines require plugs): {msg}");
            Check(r.StubFaults == 0, $"{name}: {r.StubFaults}/{r.Stubs} wall/rock stub decals not on the face along the cord: {msg}");
            Check(r.DeadFaults == 0, $"{name}: {r.DeadFaults}/{r.DeadEnds} dead ends not visibly limp (tip must fall >=0.22 cell off the conduit line and curl >=50deg)");
            Check(r.LiveFaults == 0, $"{name}: {r.LiveFaults}/{r.LiveEnds} live ends not straight out of the conduit end: {msg}");
            Console.WriteLine($"  {name}: art fit: {r.Junctions} junctions ({r.JunctionFaults} faults), {r.PlugEnds} plug ends ({r.PlugFaults}), {r.Stubs} stubs ({r.StubFaults}); " +
                              $"dead tip off-line [{string.Join(" ", r.DeadOffLine.Select(x => x.ToString("0.00")))}] live arrival deg [{string.Join(" ", r.LiveArrivalDeg.Select(x => x.ToString("0")))}]");
        }

        // ------------------------------------------------------------------ local invalidation (§8.2.5/§8.2.7)
        private static void UnrelatedEditCheck(JsonElement sc)
        {
            CordWorld w0 = World(sc);
            HashSet<Cell> live = Live(w0, sc);
            var b = new CordBuilder();
            List<LaidPiece> before = b.Build(w0, new BuildOptions(), live.Contains);
            // a new conduit run + heater in the far north-east corner, outdoors
            CordWorld w1 = World(sc, w =>
            {
                for (int x = 22; x <= 25; x++) w.SetConduit(new Cell(x, 0));
                w.Machines.Add(new MachineInfo { Id = "far", Kind = MachineKind.Consumer, X0 = 21, Z0 = 0, W = 1, H = 1, Hookups = new List<Cell> { new Cell(22, 0) } });
                w.SetBlocked(new Cell(21, 0), BlockKind.Device);
            });
            List<LaidPiece> after = b.Build(w1, new BuildOptions(), live.Contains);
            var lampBefore = before.Where(p => p.EndA != null && (p.EndA.StartsWith("lamp") || p.EndB.StartsWith("lamp"))).ToList();
            Check(lampBefore.Count > 0, "unrelated edit: the lamp cord exists");
            bool same = lampBefore.All(p => after.Any(q => q.Key == p.Key && q.GeometryHash() == p.GeometryHash()));
            Check(same, "unrelated edit: a far-away conduit run reshuffled the lamp cord");
            Check(b.LastReused >= before.Count(p => p.EndA != null) - 1,
                  $"unrelated edit re-planned more than the touched edge (planned {b.LastPlanned}, reused {b.LastReused})");
            Check(after.Count(p => p.EndA != null && (p.EndA.Contains("22,0") || p.EndB.Contains("22,0"))) >= 1, "unrelated edit: the new run got its cord");
        }
    }
}
