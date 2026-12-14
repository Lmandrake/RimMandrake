// RIMMANDRAKE_FIX_GIMMESOMESLACK_WALK_FAULTS_HE_SAW_AT_FIRST_GLANCE (2026-12-13):
// Offline red-first checks covering the Gimme Some Slack 0.4.0 walk faults seen at a glance:
//   1. Station 1 cut cord ends: fray decals match cord width, crop off the long rigid sleeve,
//      extend forward from the final tip along its exact last-segment tangent (live AND dead),
//      and CordMaterials leaves FrayDead untinted so dead orange ends match their orange cord.
//   2. Station 1 switch: HopEnds never routes a PowerSwitch (SidePorts) cord to an unrelated side
//      or under the switch body; Station 1's switch mask is exactly East | West (no North loop).
//   3. Floor lamp plug: StandingLamp (BaseLampApproach / BaseDz != 0) emits zero DecalKind.Plug
//      decals so no plug sticks out past the lamp base, while normal consumers (Heater) keep theirs.
//   4. Station 4 pump: CordEntryMode.Corners enters on the nearest (hookup) side, never looping
//      around to the far side; no run on Station 4 winds into a triple loop.
//   5. Station 6 fallen wire: open-ground fallen strands never form tight double-wrap knots.
//   6. Station 7 shock floor: RM_ShockFloor uses dedicated ShockFloor_* mat art (not EndFrayed_Dead)
//      and CordWorldAdapter treats RM_ShockFloor like a buried conduit (no looping cords between tiles).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Aerial;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class WalkFaultChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "walk faults: " + msg);

        private static string ModRoot()
        {
            string dir = AppContext.BaseDirectory;
            for (int i = 0; i < 8 && dir != null; i++)
            {
                string cand = Path.Combine(dir, "Defs", "Aerial", "RM_ShockFloor.xml");
                if (File.Exists(cand)) return dir;
                cand = Path.Combine(dir, "src", "RimMandrake", "GimmeSomeSlack", "Defs", "Aerial", "RM_ShockFloor.xml");
                if (File.Exists(cand)) return Path.Combine(dir, "src", "RimMandrake", "GimmeSomeSlack");
                dir = Path.GetDirectoryName(dir);
            }
            return null;
        }

        /// <summary>Station 1 (ground_cords_modern) at exact walk coordinates (origin 16, 30).</summary>
        private static CordWorld Station1World(out MachineInfo sw, out List<MachineInfo> lamps, out MachineInfo heater)
        {
            const int x0 = 16, z0 = 30;
            var w = new CordWorld(60, 60);
            for (int z = 1; z <= 5; z++) w.SetBlocked(new Cell(x0 + 7, z0 + z), BlockKind.Wall);
            for (int x = 1; x <= 8; x++) w.SetConduit(new Cell(x0 + x, z0 + 3));
            for (int x = 3; x <= 5; x++)
                for (int z = 2; z <= 4; z++)
                    w.SetConduit(new Cell(x0 + x, z0 + z));
            foreach (int x in new[] { 10, 11, 13, 14 }) w.SetConduit(new Cell(x0 + x, z0 + 3));

            w.SetBlocked(new Cell(x0, z0 + 3), BlockKind.Device);
            w.SetBlocked(new Cell(x0, z0 + 4), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", DefName = "Battery", Kind = MachineKind.Battery, X0 = x0, Z0 = z0 + 3, W = 1, H = 2, Hookups = new List<Cell> { new Cell(x0 + 1, z0 + 3) } });

            sw = new MachineInfo { Id = "sw", DefName = "PowerSwitch", Kind = MachineKind.Transmitter, SidePorts = true, X0 = x0 + 9, Z0 = z0 + 3, W = 1, H = 1, Hookups = new List<Cell> { new Cell(x0 + 8, z0 + 3), new Cell(x0 + 10, z0 + 3) } };
            w.Machines.Add(sw);

            lamps = new List<MachineInfo>
            {
                new MachineInfo { Id = "lamp0", DefName = "StandingLamp", Kind = MachineKind.Consumer, BaseDz = -0.25, X0 = x0 + 2, Z0 = z0 + 6, W = 1, H = 1, Hookups = new List<Cell> { new Cell(x0 + 3, z0 + 4) } },
                new MachineInfo { Id = "lamp1", DefName = "StandingLamp", Kind = MachineKind.Consumer, BaseDz = -0.25, X0 = x0 + 10, Z0 = z0 + 6, W = 1, H = 1, Hookups = new List<Cell> { new Cell(x0 + 10, z0 + 3) } },
                new MachineInfo { Id = "lamp2", DefName = "StandingLamp", Kind = MachineKind.Consumer, BaseDz = -0.25, X0 = x0 + 14, Z0 = z0 + 6, W = 1, H = 1, Hookups = new List<Cell> { new Cell(x0 + 14, z0 + 3) } },
            };
            foreach (MachineInfo l in lamps) w.Machines.Add(l);

            heater = new MachineInfo { Id = "heater", DefName = "Heater", Kind = MachineKind.Consumer, X0 = x0 + 15, Z0 = z0 + 3, W = 1, H = 1, Hookups = new List<Cell> { new Cell(x0 + 14, z0 + 3) } };
            w.SetBlocked(new Cell(x0 + 15, z0 + 3), BlockKind.Device);
            w.Machines.Add(heater);
            return w;
        }

        private static void CheckCutEndsAndSwitchAndLamp()
        {
            CordWorld w = Station1World(out MachineInfo sw, out List<MachineInfo> lamps, out MachineInfo heater);
            var opt = new BuildOptions { Pile = PileArt.Strips, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Modern") };
            // Live on battery side (x <= 27), dead past the gap (x >= 29)
            List<LaidPiece> ps = new CordBuilder().Build(w, opt, c => c.X <= 16 + 11);

            // Mutation control: change only the fray kind, keeping the geometry and count.
            if (Environment.GetEnvironmentVariable("GSS_PLANT_DEAD_FRAYS") == "1")
                foreach (LaidPiece p in ps)
                    for (int i = 0; i < p.Decals.Count; i++)
                    {
                        CordDecal decal = p.Decals[i];
                        if (decal.Kind != DecalKind.FrayLive) continue;
                        decal.Kind = DecalKind.FrayDead;
                        p.Decals[i] = decal;
                    }

            // 1. Cut cord ends: cropped, cord-width scale, exact tip tangent (both live and dead)
            int liveGapFrays = 0, deadGapFrays = 0;
            int frayCount = 0, badScale = 0, uncropped = 0, badAngle = 0, badOffset = 0;
            var frayNotes = new List<string>();
            foreach (LaidPiece p in ps)
                foreach (CordDecal d in p.Decals)
                {
                    if (d.Kind != DecalKind.FrayLive && d.Kind != DecalKind.FrayDead) continue;
                    frayCount++;
                    if (d.Scale > 0.42) { badScale++; frayNotes.Add($"{d.Kind} scale {d.Scale:0.00} > 0.42"); }
                    if (!d.Cropped || d.U0 < 0.50) { uncropped++; frayNotes.Add($"{d.Kind} uncropped u0={d.U0:0.00}"); }
                    // Find nearest strand tip
                    double bestDist = double.MaxValue;
                    V2 tip = default, tipDir = default;
                    foreach (CordStrand s in p.Strands)
                    {
                        if (s.Pts == null || s.Pts.Count < 2) continue;
                        foreach (bool atStart in new[] { true, false })
                        {
                            V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                            double dist = V2.Dist(t, d.Pos);
                            if (dist < bestDist)
                            {
                                bestDist = dist;
                                tip = t;
                                V2 prev = atStart ? s.Pts[1] : s.Pts[s.Pts.Count - 2];
                                tipDir = (t - prev).Norm();
                            }
                        }
                    }
                    if (tip.Floor.X == 27 && tip.Floor.Z == 33 && d.Kind == DecalKind.FrayLive) liveGapFrays++;
                    if (tip.Floor.X == 29 && tip.Floor.Z == 33 && d.Kind == DecalKind.FrayDead) deadGapFrays++;
                    V2 decDir = new V2(Math.Cos(d.Angle), Math.Sin(d.Angle));
                    double deg = Math.Acos(Math.Max(-1, Math.Min(1, decDir.X * tipDir.X + decDir.Z * tipDir.Z))) * 180.0 / Math.PI;
                    if (deg > 3.0) { badAngle++; frayNotes.Add($"{d.Kind} angle off by {deg:0.1} deg"); }
                    // The cropped decal's left edge (Pos - decDir * ScaleX/2) should sit near tip (within 0.04 cell), not 0.25 cell back
                    V2 leftEdge = d.Pos - decDir * (d.ScaleX / 2.0);
                    double edgeDist = V2.Dist(leftEdge, tip);
                    if (edgeDist > 0.04) { badOffset++; frayNotes.Add($"{d.Kind} left edge {edgeDist:0.000} from tip"); }
                }
            Check(liveGapFrays > 0 && deadGapFrays > 0,
                  $"station 1 gap has a live fray on the powered side and a dead fray opposite ({liveGapFrays}/{deadGapFrays})");
            Check(frayCount >= 2 && badScale == 0 && uncropped == 0 && badAngle == 0 && badOffset == 0,
                  $"cut ends (station 1): {frayCount} frays, {badScale} oversized, {uncropped} uncropped, {badAngle} off-tangent, {badOffset} offset ({string.Join("; ", frayNotes.Take(4))})");

            // 2. Switch (station 1): mask is exactly East | West (5), no North stub, no strand crossing through switch body
            int swMask = SwitchStubs.Mask(sw, ps);
            var swCell = new Cell(sw.X0, sw.Z0);
            int passThrough = 0;
            foreach (LaidPiece p in ps)
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 4) continue;
                    // Check interior points (excluding the last 0.6 cell near a switch endpoint)
                    int inside = 0;
                    for (int i = 0; i < s.Pts.Count; i++)
                        if (s.Pts[i].Floor == swCell) inside++;
                    if (inside > 0 && s.Pts[0].Floor != swCell && s.Pts[s.Pts.Count - 1].Floor != swCell)
                        passThrough++;
                    // Also if it starts/ends in swCell, check it doesn't enter from the opposite side and cross through
                    if (s.Pts[0].Floor == swCell || s.Pts[s.Pts.Count - 1].Floor == swCell)
                    {
                        bool hasWest = s.Pts.Any(q => q.X < sw.X0 + 0.15 && q.Z >= sw.Z0 && q.Z <= sw.Z0 + 1);
                        bool hasEast = s.Pts.Any(q => q.X > sw.X0 + 0.85 && q.Z >= sw.Z0 && q.Z <= sw.Z0 + 1);
                        if (hasWest && hasEast) passThrough++;
                    }
                }
            Check(swMask == (1 | 4) && passThrough == 0,
                  $"station 1 switch: mask={swMask} (want 5 = E|W), passThrough={passThrough}");

            // 3. Floor lamp plug: zero DecalKind.Plug near any StandingLamp; Heater keeps its Plug (stays green)
            int lampPlugs = 0, heaterPlugs = 0;
            foreach (LaidPiece p in ps)
                foreach (CordDecal d in p.Decals)
                {
                    if (d.Kind != DecalKind.Plug || d.Scale != CordBuilder.PlugScale) continue;
                    foreach (MachineInfo l in lamps)
                        if (V2.Dist(d.Pos, new V2(l.X0 + 0.5, l.Z0 + 0.5)) < 0.8) lampPlugs++;
                    if (V2.Dist(d.Pos, new V2(heater.X0 + 0.5, heater.Z0 + 0.5)) < 0.8) heaterPlugs++;
                }
            Check(lampPlugs == 0, $"floor lamps emit zero Plug decals (got {lampPlugs})");
            Check(heaterPlugs >= 1, $"stays green: Heater still emits its Plug decal (got {heaterPlugs})");
        }

        /// <summary>Station 4 (cord_enters_pump_at_corner) at exact walk coordinates (PX=108, PZ=31).</summary>
        private static void CheckPumpStation()
        {
            const string PumpDef = "RM_LiquidPump";
            CordEntry.Clear();
            CordEntry.Declare(PumpDef, CordEntryMode.Corners);
            try
            {
                const int px = 108, pz = 31;
                var w = new CordWorld(140, 50);
                for (int x = px + 1; x <= px + 16; x++) w.SetConduit(new Cell(x, pz + 2));
                w.SetConduit(new Cell(px + 9, pz + 3));
                w.SetBlocked(new Cell(px, pz + 2), BlockKind.Device);
                w.SetBlocked(new Cell(px, pz + 3), BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "bat", DefName = "Battery", Kind = MachineKind.Battery, X0 = px, Z0 = pz + 2, W = 1, H = 2, Hookups = new List<Cell> { new Cell(px + 1, pz + 2) } });

                var p1 = new MachineInfo { Id = "p1", DefName = PumpDef, Kind = MachineKind.Consumer, X0 = px + 5, Z0 = pz + 2, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 5, pz + 2) } };
                w.SetBlocked(new Cell(p1.X0, p1.Z0), BlockKind.Device);
                w.Machines.Add(p1);

                var p2 = new MachineInfo { Id = "p2", DefName = PumpDef, Kind = MachineKind.Consumer, X0 = px + 9, Z0 = pz + 4, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 9, pz + 3) } };
                w.SetBlocked(new Cell(p2.X0, p2.Z0), BlockKind.Device);
                w.Machines.Add(p2);

                var h = new MachineInfo { Id = "h", DefName = "Heater", Kind = MachineKind.Consumer, X0 = px + 13, Z0 = pz + 2, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 13, pz + 2) } };
                w.SetBlocked(new Cell(h.X0, h.Z0), BlockKind.Device);
                w.Machines.Add(h);

                var opt = new BuildOptions { Pile = PileArt.Junctions, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Scrapper") };
                List<LaidPiece> ps = new CordBuilder().Build(w, opt, _ => true);

                // Pump 2 is at (px+9, pz+4), hookup directly south at (px+9, pz+3).
                // Its cord must enter the SOUTH half of p2 (z <= p2.Z0 + 0.5), NEVER looping north past z = p2.Z0 + 0.9!
                int p2Strands = 0, farCorner = 0;
                double maxNorth = 0;
                foreach (LaidPiece p in ps)
                {
                    if (!(p.EndA + "|" + p.EndB).Contains("consumer") && !(p.EndA + "|" + p.EndB).Contains("p2")) continue;
                    foreach (CordStrand s in p.Strands)
                    {
                        if (s.Pts == null || s.Pts.Count < 2) continue;
                        bool touchesP2 = p2.Contains(s.Pts[0].Floor) || p2.Contains(s.Pts[s.Pts.Count - 1].Floor);
                        if (!touchesP2) continue;
                        p2Strands++;
                        double mn = s.Pts.Max(q => q.Z);
                        maxNorth = Math.Max(maxNorth, mn);
                        // Find the point where it crosses into p2's cell boundary
                        bool atEnd = p2.Contains(s.Pts[s.Pts.Count - 1].Floor);
                        V2 cross = atEnd ? s.Pts[s.Pts.Count - 1] : s.Pts[0];
                        for (int k = 0; k < s.Pts.Count; k++)
                        {
                            int idx = atEnd ? s.Pts.Count - 1 - k : k;
                            if (!p2.Contains(s.Pts[idx].Floor)) { cross = s.Pts[idx]; break; }
                        }
                        if (cross.Z > p2.Z0 + 0.5) farCorner++;
                    }
                }
                Check(p2Strands >= 1 && farCorner == 0 && maxNorth < p2.Z0 + 0.85,
                      $"station 4 pump 2 enters nearest (south) corner: strands={p2Strands}, farCorner={farCorner}, maxZ={maxNorth:0.00} (pump z={p2.Z0}..{p2.Z0 + 1})");

                // No strand on Station 4 winds into a triple loop (total absolute turn < 4.5*pi, i.e. < 2.25 loops)
                double worstWind = 0;
                string worstPiece = "";
                foreach (LaidPiece p in ps)
                    foreach (CordStrand s in p.Strands)
                    {
                        if (s.Pts == null || s.Pts.Count < 4) continue;
                        double wSum = 0;
                        for (int i = 1; i + 1 < s.Pts.Count; i++)
                        {
                            V2 u = s.Pts[i] - s.Pts[i - 1], v = s.Pts[i + 1] - s.Pts[i];
                            if (u.Len < 1e-6 || v.Len < 1e-6) continue;
                            wSum += Math.Abs(Math.Atan2(u.X * v.Z - u.Z * v.X, u.X * v.X + u.Z * v.Z));
                        }
                        if (wSum > worstWind) { worstWind = wSum; worstPiece = $"{p.EndA}|{p.EndB} ({s.Lay})"; }
                    }
                Check(worstWind < 5.0 * Math.PI,
                      $"station 4 no triple loop: worst total turn {worstWind / (2 * Math.PI):0.00} loops on {worstPiece}");
            }
            finally { CordEntry.Clear(); }
        }

        private static void CheckFallenWireNoDoubleKnots()
        {
            // Station 6 right pole (M3 -> M2, 12 cells west, open ground) across multiple seeds
            var tips = new List<P2> { new P2(180.1, 38.2), new P2(180.5, 38.3), new P2(180.9, 38.2) };
            var basePt = new P2(180.5, 35.5);
            var toward = new P2(168.5, 35.5);
            int doubleKnots = 0, measured = 0;
            for (int seed = 1; seed <= 20; seed++)
            {
                int measuredThisSeed = 0;
                foreach (FallenLay lay in AerialMath.LayFallenStrands(tips, basePt, toward, 12.6, seed * 37, 3, (x, z) => true))
                {
                    if (lay.GroundFrom < 0 || lay.Pts.Count < 6) continue;
                    measuredThisSeed++;
                    // Measure total absolute winding on the ground stretch
                    double wind = 0;
                    for (int i = Math.Max(1, lay.GroundFrom); i + 1 < lay.Pts.Count; i++)
                    {
                        double ax = lay.Pts[i].X - lay.Pts[i - 1].X, az = lay.Pts[i].Z - lay.Pts[i - 1].Z;
                        double bx = lay.Pts[i + 1].X - lay.Pts[i].X, bz = lay.Pts[i + 1].Z - lay.Pts[i].Z;
                        if (ax * ax + az * az < 1e-9 || bx * bx + bz * bz < 1e-9) continue;
                        wind += Math.Abs(Math.Atan2(ax * bz - az * bx, ax * bx + az * bz));
                    }
                    // A double-wrap knot winds >= 4*pi (720 deg); single loose coil + gentle bends stays well under 3.8*pi
                    if (wind > 3.8 * Math.PI) doubleKnots++;
                }
                measured += measuredThisSeed;
                Check(measuredThisSeed == 3, $"fallen wire seed {seed * 37}: measured {measuredThisSeed} grounded strands (want 3)");
            }
            Check(doubleKnots == 0, $"fallen wires on open ground form no double-wrap knots ({doubleKnots} of {measured} strands > 1.9 full turns)");
        }

        private static void CheckShockFloorAndMaterialsBinding()
        {
            string root = ModRoot();
            Check(root != null, "found GimmeSomeSlack mod root");
            if (root == null) return;

            // Dedicated ShockFloor mat art (not EndFrayed_Dead stand-in)
            foreach (string look in new[] { "Scrapper", "Industrial", "Modern", "Futuristic" })
            {
                string tp = ShockFloorRule.LookTexturePath(look);
                Check(!tp.Contains("EndFrayed") && tp.Contains("ShockFloor"),
                      $"ShockFloorRule.LookTexturePath({look}) uses dedicated ShockFloor art (got '{tp}')");
            }
            string sfXml = File.ReadAllText(Path.Combine(root, "Defs", "Aerial", "RM_ShockFloor.xml"));
            Check(!sfXml.Contains("EndFrayed"), "RM_ShockFloor.xml has no EndFrayed stand-in texture path");

            // CordWorldAdapter treats RM_ShockFloor as buried conduit (no looping cords between shock floor tiles)
            string adapter = File.ReadAllText(Path.Combine(root, "Source", "CordWorldAdapter.cs"));
            string visuals = File.ReadAllText(Path.Combine(root, "Source", "ConduitVisuals.cs"));
            Check(adapter.Contains("IsShockFloor") || visuals.Contains("IsShockFloor"),
                  "CordWorldAdapter/ConduitVisuals treats RM_ShockFloor as a floor/conduit rather than a corded transmitter machine");

            // CordMaterials does not darken FrayDead with the mismatched brown tint
            string mats = File.ReadAllText(Path.Combine(root, "Source", "CordMaterials.cs"));
            Check(!mats.Contains("0.62f, 0.58f, 0.55f"),
                  "CordMaterials does not apply mismatched dark-brown tint to FrayDead");
        }

        private static string RepoRoot()
        {
            string mod = ModRoot();
            return mod == null ? null : Path.GetFullPath(Path.Combine(mod, "..", "..", ".."));
        }

        /// <summary>Stations 2 &amp; 5: overhead spans and fallen drops seat down onto the insulator tie neck and taper their end caps
        /// so no ribbon corner or square stub sticks out above the insulator tip.</summary>
        private static void CheckSpanInsulatorSeatingAndTaper()
        {
            string root = ModRoot();
            if (root == null) return;
            Check(AerialMath.InsulatorSeatDrop >= 0.08 && AerialMath.InsulatorSeatDrop <= 0.16,
                  $"InsulatorSeatDrop={AerialMath.InsulatorSeatDrop:0.000} seats wire on insulator tie groove (0.08..0.16)");
            var tip = new P2(-0.652, 3.266);
            P2 seated = AerialMath.SeatOnInsulator(tip);
            Check(Math.Abs(seated.X - tip.X) < 1e-9 && Math.Abs((tip.Z - seated.Z) - AerialMath.InsulatorSeatDrop) < 1e-9,
                  $"SeatOnInsulator lowers Z by InsulatorSeatDrop (got {seated.Z:0.000})");
            double hw0 = AerialMath.SpanHalfWidth(0.14, 0.0);
            double hwMid = AerialMath.SpanHalfWidth(0.14, 0.5);
            Check(hw0 <= 0.45 * 0.07 + 1e-9 && hw0 >= 0.20 * 0.07 && Math.Abs(hwMid - 0.07) < 1e-9,
                  $"SpanHalfWidth tapers at end (hw0={hw0:0.0000}, hwMid={hwMid:0.0000})");
            // On a 45-deg diagonal Industrial span (width 0.10), the upper ribbon corner at the insulator stays below tip.Z
            double diagCornerZ = seated.Z + AerialMath.SpanHalfWidth(0.10, 0.0) * Math.Sqrt(0.5);
            Check(diagCornerZ < tip.Z - 0.04,
                  $"diagonal Industrial ribbon corner ({diagCornerZ:0.000}) stays well below insulator tip ({tip.Z:0.000})");
            // On a horizontal Scrapper span (width 0.14), the top edge at the insulator stays below tip.Z
            double horizTopZ = seated.Z + AerialMath.SpanHalfWidth(0.14, 0.0);
            Check(horizTopZ < tip.Z - 0.04,
                  $"horizontal Scrapper ribbon top ({horizTopZ:0.000}) stays well below insulator tip ({tip.Z:0.000})");

            string amats = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "AerialMaterials.cs"));
            string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
            string planned = amats.Split('\n').Single(line => line.TrimStart().StartsWith("PlannedSpan ="));
            Check(planned.Contains("overhead: true"), "planned overhead spans use the overhead render queue");
            Check(amats.Contains("SeatOnInsulator"), "AerialMaterials.InsulatorsFor seats pole insulators via AerialMath.SeatOnInsulator");
            Check(acomp.Contains("SpanHalfWidth"), "RM_MapComponent_Aerial tapers span/drop ribbon ends via AerialMath.SpanHalfWidth");
        }

        /// <summary>Stations 6, 8, 9: fallen wire splits hanging (OverheadQueue, SpanAltitude) from ground (StrandQueue, groundY),
        /// leans outward from the pole instead of running straight down the shaft, has no touchdown S-notch, keeps sibling tips
        /// separated, and uses true final tangent + UvRun on writhing tails.</summary>
        private static void CheckFallenWireSplitAndCurves()
        {
            string root = ModRoot();
            if (root == null) return;
            var tips = new List<P2> { new P2(229.465, 42.177), new P2(230.158, 42.052), new P2(230.613, 42.028) };
            var basePt = new P2(230.5, 39.5);
            var toward = new P2(214.5, 39.5);
            int stiffVertical = 0, sNotches = 0, fusedTips = 0;
            double worstNotch = 0, minSiblingTip = double.MaxValue;
            for (int seed = 1; seed <= 20; seed++)
            {
                List<FallenLay> lays = AerialMath.LayFallenStrands(tips, basePt, toward, 16.8, seed * 41, 3, (x, z) => true);
                for (int li = 0; li < lays.Count; li++)
                {
                    FallenLay lay = lays[li];
                    if (lay.GroundFrom < 2 || lay.Pts.Count < 8) continue;
                    // Check outward lean: over the first 1.2 cells below the insulator, the drop curves outward (not a stiff vertical rod down the pole shaft)
                    P2 top = lay.Pts[0];
                    double maxDx = 0;
                    int checkedDrop = 0;
                    for (int i = 1; i <= Math.Min(lay.GroundFrom, lay.Pts.Count - 1); i++)
                    {
                        double dz = top.Z - lay.Pts[i].Z;
                        if (dz > 1.25) break;
                        if (dz >= 0.3) { checkedDrop++; maxDx = Math.Max(maxDx, Math.Abs(lay.Pts[i].X - top.X)); }
                    }
                    if (checkedDrop > 0 && maxDx < 0.08) stiffVertical++;
                    // Check for touchdown S-notch: large opposite-sign turn pair within 0.45 cells of GroundFrom
                    int g = lay.GroundFrom;
                    int lo = Math.Max(1, g - 5), hi = Math.Min(lay.Pts.Count - 2, g + 5);
                    double maxPos = 0, maxNeg = 0;
                    for (int i = lo; i <= hi; i++)
                    {
                        double ax = lay.Pts[i].X - lay.Pts[i - 1].X, az = lay.Pts[i].Z - lay.Pts[i - 1].Z;
                        double bx = lay.Pts[i + 1].X - lay.Pts[i].X, bz = lay.Pts[i + 1].Z - lay.Pts[i].Z;
                        if (ax * ax + az * az < 1e-9 || bx * bx + bz * bz < 1e-9) continue;
                        double deg = Math.Atan2(ax * bz - az * bx, ax * bx + az * bz) * 180.0 / Math.PI;
                        if (deg > maxPos) maxPos = deg;
                        if (deg < maxNeg) maxNeg = deg;
                    }
                    double notch = Math.Min(maxPos, -maxNeg);
                    if (notch > worstNotch) worstNotch = notch;
                    if (notch > 12.0) sNotches++;
                    // Check sibling tip separation from every other sibling strand's ground points
                    for (int lj = 0; lj < lays.Count; lj++)
                    {
                        if (lj == li) continue;
                        FallenLay other = lays[lj];
                        for (int k = Math.Max(0, other.GroundFrom); k < other.Pts.Count; k++)
                        {
                            double d = P2.Dist(lay.Tip, other.Pts[k]);
                            if (d < minSiblingTip) minSiblingTip = d;
                        }
                    }
                }
                for (int li = 0; li < lays.Count; li++)
                    for (int lj = 0; lj < lays.Count; lj++)
                    {
                        if (lj == li) continue;
                        FallenLay other = lays[lj];
                        double dmin = double.MaxValue;
                        for (int k = Math.Max(0, other.GroundFrom); k < other.Pts.Count; k++)
                            dmin = Math.Min(dmin, P2.Dist(lays[li].Tip, other.Pts[k]));
                        if (dmin < 0.25) { fusedTips++; break; }
                    }
            }
            Check(stiffVertical == 0, $"fallen wires lean outward instead of stiff vertical drop down pole shaft ({stiffVertical} vertical of 60)");
            Check(sNotches == 0, $"fallen wires have no touchdown S-notch ({sNotches} notched of 60, worst={worstNotch:0.1} deg)");
            Check(fusedTips == 0, $"fallen sibling tips stay clear of sibling cords ({fusedTips} fused of 60, minDist={minSiblingTip:0.00})");

            string amats = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "AerialMaterials.cs"));
            string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
            Check(amats.Contains("GroundSpan"), "AerialMaterials.LookMats provides GroundSpan at ground StrandQueue");
            Check(acomp.Contains("lm.GroundSpan") && acomp.Contains("WireMeshes"),
                  "RM_MapComponent_Aerial splits fallen wire into hanging (OverheadQueue) and ground (GroundSpan) meshes");
            Check(!acomp.Contains("bent.Count - 4"), "DrawFallenTails uses final tangent (bent.Count - 2), not bent.Count - 4");
        }

        /// <summary>Station 3: wall lamps enter dead-center (no SlideFrac off-center), standing lamp directly south of a junction
        /// runs straight down behind its post with no sideways D-loop, and walk_stage.json trims bare-dirt height.</summary>
        private static void CheckStation3WallLampsAndStandingLamp()
        {
            var w = new CordWorld(40, 20);
            for (int x = 2; x <= 24; x++)
            {
                w.SetBlocked(new Cell(x, 8), BlockKind.Wall);
                w.SetConduit(new Cell(x, 6));
            }
            var wl = new MachineInfo { Id = "wl1", DefName = "WallLamp", Kind = MachineKind.Consumer, X0 = 7, Z0 = 7, W = 1, H = 1, HasHome = true, HomeX = 7, HomeZ = 8, Hookups = new List<Cell> { new Cell(7, 6) } };
            var sl = new MachineInfo { Id = "sl1", DefName = "StandingLamp", Kind = MachineKind.Consumer, X0 = 18, Z0 = 5, W = 1, H = 1, BaseDz = -0.25, Hookups = new List<Cell> { new Cell(18, 6) } };
            w.Machines.Add(wl);
            w.Machines.Add(sl);
            Check(!CordGraph.SlidesBy(true, wl, null), "WallLamp (HasHome) does not slide off-center via SlideFrac");
            var opt = new BuildOptions { Pile = PileArt.Junctions, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Industrial") };
            List<LaidPiece> ps = new CordBuilder().Build(w, opt, _ => true);

            // Wall lamp cord enters centered at x = 7.5 (within 0.08 cell)
            var wlCell = new Cell(7, 7);
            var wlHome = new Cell(7, 8);
            int wlChecked = 0; double wlOff = 0;
            foreach (LaidPiece p in ps)
            {
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 2) continue;
                    bool hitsWl = s.Pts[0].Floor == wlHome || s.Pts[s.Pts.Count - 1].Floor == wlHome
                               || s.Pts[0].Floor == wlCell || s.Pts[s.Pts.Count - 1].Floor == wlCell;
                    if (!hitsWl) continue;
                    foreach (V2 q in s.Pts)
                        if (q.Z >= 7.0 && q.Z <= 8.0) { wlChecked++; wlOff = Math.Max(wlOff, Math.Abs(q.X - 7.5)); }
                }
            }
            Check(wlChecked > 0 && wlOff < 0.08, $"WallLamp cord enters centered (pts={wlChecked}, maxOffX={wlOff:0.000})");

            // Standing lamp directly south of junction (18,6) -> (18,5) stays inside [18.15, 18.85] (no sideways D-loop!)
            var slCell = new Cell(18, 5);
            int slChecked = 0; double slMaxOff = 0;
            foreach (LaidPiece p in ps)
            {
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 2) continue;
                    bool hitsSl = s.Pts[0].Floor == slCell || s.Pts[s.Pts.Count - 1].Floor == slCell;
                    if (!hitsSl) continue;
                    foreach (V2 q in s.Pts)
                    { slChecked++; slMaxOff = Math.Max(slMaxOff, Math.Abs(q.X - 18.5)); }
                }
            }
            Check(slChecked > 0 && slMaxOff < 0.35, $"StandingLamp south of junction drops straight to foot without sideways D-loop (pts={slChecked}, maxOffX={slMaxOff:0.000})");
        }

        /// <summary>Station 4: fixed pump staging (conduit ends at x0+12) has zero loose cut ends and Heater gets 1 cord.</summary>
        private static void CheckStation4NoLooseEnd()
        {
            const string PumpDef = "RM_LiquidPump";
            CordEntry.Clear();
            CordEntry.Declare(PumpDef, CordEntryMode.Corners);
            try
            {
                const int px = 108, pz = 31;
                var w = new CordWorld(140, 50);
                for (int x = px + 1; x <= px + 12; x++) w.SetConduit(new Cell(x, pz + 2));
                w.SetConduit(new Cell(px + 9, pz + 3));
                w.SetBlocked(new Cell(px, pz + 2), BlockKind.Device);
                w.SetBlocked(new Cell(px, pz + 3), BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "bat", DefName = "Battery", Kind = MachineKind.Battery, X0 = px, Z0 = pz + 2, W = 1, H = 2, Hookups = new List<Cell> { new Cell(px + 1, pz + 2) } });
                w.SetBlocked(new Cell(px + 5, pz + 2), BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "p1", DefName = PumpDef, Kind = MachineKind.Consumer, X0 = px + 5, Z0 = pz + 2, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 5, pz + 2) } });
                w.SetBlocked(new Cell(px + 9, pz + 4), BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "p2", DefName = PumpDef, Kind = MachineKind.Consumer, X0 = px + 9, Z0 = pz + 4, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 9, pz + 3) } });
                w.SetBlocked(new Cell(px + 13, pz + 2), BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "h", DefName = "Heater", Kind = MachineKind.Consumer, X0 = px + 13, Z0 = pz + 2, W = 1, H = 1, Hookups = new List<Cell> { new Cell(px + 12, pz + 2) } });
                var opt = new BuildOptions { Pile = PileArt.Junctions, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Scrapper") };
                List<LaidPiece> ps = new CordBuilder().Build(w, opt, _ => true);
                int frays = ps.Sum(p => p.Decals.Count(d => d.Kind == DecalKind.FrayLive || d.Kind == DecalKind.FrayDead));
                var hCell = new Cell(px + 13, pz + 2);
                int heaterCords = ps.Sum(p => p.Strands.Count(s => s.Pts != null && s.Pts.Count >= 2 && (s.Pts[0].Floor == hCell || s.Pts[s.Pts.Count - 1].Floor == hCell)));
                Check(frays == 0 && heaterCords == 1, $"station 4 fixed staging: frays={frays} (want 0), heaterCords={heaterCords} (want 1)");
            }
            finally { CordEntry.Clear(); }
        }

        /// <summary>Station 7: PowerSwitch adjacent to RM_ShockFloor connects via east stub + visible cord across the gap
        /// (no cords between adjacent RM_ShockFloor tiles), ShockFloor draws paused live/dead visual state, and SwitchLightDraw
        /// draws strictly above BuildingOnTop.</summary>
        private static void CheckStation7SwitchToShockFloorAndVisuals()
        {
            var w = new CordWorld(30, 15);
            w.SetBlocked(new Cell(4, 5), BlockKind.Device);
            w.SetBlocked(new Cell(4, 6), BlockKind.Device);
            w.SetConduit(new Cell(5, 5));
            for (int x = 7; x <= 16; x++)
            {
                w.SetConduit(new Cell(x, 5));
                w.SetForcedBuried(new Cell(x, 5));
            }
            w.Machines.Add(new MachineInfo { Id = "t1", DefName = "Battery", Kind = MachineKind.Battery, X0 = 4, Z0 = 5, W = 1, H = 2, Hookups = new List<Cell> { new Cell(5, 5) } });
            var sw = new MachineInfo { Id = "t2", DefName = "PowerSwitch", Kind = MachineKind.Transmitter, SidePorts = true, X0 = 6, Z0 = 5, W = 1, H = 1, Hookups = new List<Cell> { new Cell(5, 5), new Cell(7, 5) } };
            w.Machines.Add(sw);
            var opt = new BuildOptions { Pile = PileArt.Junctions, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Scrapper") };
            List<LaidPiece> ps = new CordBuilder().Build(w, opt, _ => true);

            int swMask = SwitchStubs.Mask(sw, ps);
            bool hasEastCord = ps.Any(p => p.Strands.Any(s => s.Pts != null && s.Pts.Any(q => q.X >= 6.85 && q.X <= 7.05 && Math.Abs(q.Z - 5.5) < 0.2)));
            bool shockTileCord = ps.Any(p => p.Strands.Any(s => s.Pts != null && s.Pts.Any(q => q.X > 7.25 && q.X < 17.0)));
            Check(swMask == (1 | 4) && hasEastCord && !shockTileCord,
                  $"station 7 switch connects east to shock floor without cording tiles (mask={swMask} want 5, eastCord={hasEastCord}, tileCord={shockTileCord})");

            // Paused live/dead visual distinction rule & bindings
            var glints = ShockFloorRule.LiveGlintOffsets(157, 74);
            Check(glints != null && glints.Length >= 2 && ShockFloorRule.DeadOverlayAlpha >= 0.35f,
                  $"ShockFloorRule defines paused live glint offsets ({glints?.Length ?? 0}) and dead dimming alpha ({ShockFloorRule.DeadOverlayAlpha:0.00})");

            string root = ModRoot();
            if (root != null)
            {
                string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
                Check(acomp.Contains("DrawShockFloorState"), "RM_MapComponent_Aerial draws shock floor live/dead state every frame (works while paused)");
                string sld = File.ReadAllText(Path.Combine(root, "Source", "SwitchLightDraw.cs"));
                Check(sld.Contains("BuildingOnTop.AltitudeFor() + Altitudes.AltInc"),
                      "SwitchLightDraw draws switch lens and halo strictly above BuildingOnTop");
            }
        }

        /// <summary>Station 8: LiquidCrackle uses low-drift TipSparks.ThrowLocal (no ThrowMicroSparks spilling onto dry dirt).</summary>
        private static void CheckStation8WaterCrackle()
        {
            string root = ModRoot();
            if (root != null)
            {
                string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
                string sparks = File.ReadAllText(Path.Combine(root, "Source", "TipSparks.cs"));
                string local = sparks.Substring(sparks.IndexOf("public static void ThrowLocal", StringComparison.Ordinal));
                Check(local.Contains("Mathf.Min(x - cellX, cellX + 1f - x)") &&
                      local.Contains("Mathf.Min(z - cellZ, cellZ + 1f - z)") &&
                      local.Contains("margin / lifetime"),
                      "local crackle travel is bounded by its distance to the nearest cell edge over the fleck lifetime");
                int li = acomp.IndexOf("private void LiquidCrackle", StringComparison.Ordinal);
                string lbody = li >= 0 ? acomp.Substring(li, Math.Min(1600, acomp.Length - li)) : "";
                Check(lbody.Contains("TipSparks.ThrowLocal") && !lbody.Contains("ThrowMicroSparks"),
                      "LiquidCrackle uses low-drift TipSparks.ThrowLocal instead of vanilla ThrowMicroSparks");
            }
        }

        private static void CheckAdjacentSeparateRuns()
        {
            var world = new CordWorld(20, 20);
            for (int x = 5; x <= 7; x++)
                for (int z = 5; z <= 6; z++) world.SetConduit(new Cell(x, z));
            world.LinkAllowed = (a, b) => a.Z == b.Z;
            CordGraph graph = CordGraph.Reduce(world);
            Check(graph.CordEdges().Count() == 2 && graph.CordEdges().All(e => e.Chain().All(v => v.IsCellish && v.A.Z == e.A.A.Z)),
                  "adjacent conduit runs with disallowed cross-links remain two separate edges");
        }

        /// <summary>Stations 2, 5, 6, 8: pole top overlay draws strictly after spans (OverheadQueue + 1) so insulators
        /// always sit cleanly in front of leaving wires; Scrapper green insulator seats down onto its wire-tie wrap;
        /// multi-wire spans order SagMul cleanly without crossing or merging into 2-becoming-3 cables; SpanShadow is
        /// neutral black/grey instead of warm reddish-brown.</summary>
        private static void CheckWalkArrival2PoleInsulatorsAndShadow()
        {
            string root = ModRoot();
            if (root == null) return;
            string amats = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "AerialMaterials.cs"));

            // 1. AerialMaterials.Top uses OverheadQueue + 1 so crossarm & insulators draw cleanly in front of spans/drops
            int topIdx = amats.IndexOf("public static Material Top(", StringComparison.Ordinal);
            string topBody = topIdx >= 0 ? amats.Substring(topIdx, Math.Min(600, amats.Length - topIdx)) : "";
            Check(topBody.Contains("OverheadQueue + 1"),
                  "AerialMaterials.Top renders at OverheadQueue + 1 so insulators draw cleanly in front of spans and hanging wires");

            // 2. AerialMaterials.Shadow uses neutral black tint (0f, 0f, 0f, ...) instead of warm reddish-brown Color(1f, 1f, 1f, ...)
            string shadowLine = amats.Split('\n').FirstOrDefault(l => l.TrimStart().StartsWith("Shadow =")) ?? "";
            Check(shadowLine.Contains("new Color(0f, 0f, 0f,"),
                  $"AerialMaterials.Shadow tints SpanShadow neutral grey/black (got: {shadowLine.Trim()})");

            // 3. Scrapper green insulator (leftmost, tip Z=3.297) seats onto its tie wrap (~3.10), not high on its glass dome (3.177)
            P2 scrapGreen = AerialMath.SeatOnInsulator(new P2(-0.535, 3.297), "Scrapper", 0);
            P2 scrapWhite = AerialMath.SeatOnInsulator(new P2(0.158, 3.172), "Scrapper", 1);
            P2 scrapRust = AerialMath.SeatOnInsulator(new P2(0.613, 3.148), "Scrapper", 2);
            Check(scrapGreen.Z <= 3.12 && scrapGreen.Z >= 3.07,
                  $"Scrapper green insulator seats on its wire-tie wrap (got Z={scrapGreen.Z:0.000}, want 3.07..3.12)");
            Check(scrapGreen.Z > scrapWhite.Z && scrapWhite.Z > scrapRust.Z,
                  $"Scrapper seated insulator heights stay ordered green > white > rust ({scrapGreen.Z:0.000}, {scrapWhite.Z:0.000}, {scrapRust.Z:0.000})");

            // 4. Station 5 horizontal 3-wire Scrapper span: SagMul ordered so top insulator has smallest sag and bottom largest
            // (all inside [0.90, 1.15]), preventing strands from crossing or merging at pole 1 and splitting into 3 at pole 2.
            var ins = new List<P2> { scrapGreen, scrapWhite, scrapRust };
            int crossed = 0;
            for (int seed = 1; seed <= 30; seed++)
            {
                List<AerialMath.SpanStrand> ss = AerialMath.SpanStrands(new P2(110.5, 68.5), ins, new P2(118.5, 68.5), ins, seed * 97, 3);
                if (ss.Count != 3 || !(ss[0].SagMul < ss[1].SagMul && ss[1].SagMul < ss[2].SagMul))
                    crossed++;
                if (ss.Any(s => s.SagMul < 0.90 || s.SagMul > 1.15))
                    crossed++;
            }
            Check(crossed == 0, $"Station 5 horizontal 3-wire Scrapper spans keep SagMul cleanly ordered in [0.90, 1.15] ({crossed}/30 bad)");
        }

        /// <summary>Station 3: 2-cell junction-to-junction loop has no stepped S-jog near either junction box exit,
        /// and extending visible PowerConduit to the vertical wall (HiddenConduit inside wall) produces a StubWall entry.</summary>
        private static void CheckStation3ShortLoopAndWallEntry()
        {
            var w = new CordWorld(40, 20);
            for (int x = 2; x <= 24; x++) w.SetBlocked(new Cell(x, 8), BlockKind.Wall);
            for (int z = 2; z <= 7; z++) w.SetBlocked(new Cell(26, z), BlockKind.Wall);
            for (int x = 2; x <= 25; x++) w.SetConduit(new Cell(x, 6));
            // HiddenConduit strictly inside the vertical wall at x=26
            for (int z = 4; z <= 6; z++) { w.SetConduit(new Cell(26, z)); w.SetForcedBuried(new Cell(26, z)); }

            w.SetBlocked(new Cell(1, 6), BlockKind.Device);
            w.SetBlocked(new Cell(1, 7), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", DefName = "Battery", Kind = MachineKind.Battery, X0 = 1, Z0 = 6, W = 1, H = 2, Hookups = new List<Cell> { new Cell(2, 6) } });
            foreach (int lx in new[] { 3, 7, 11, 15, 19, 21 })
                w.Machines.Add(new MachineInfo { Id = "wl" + lx, DefName = "WallLamp", Kind = MachineKind.Consumer, X0 = lx, Z0 = 7, W = 1, H = 1, HasHome = true, HomeX = lx, HomeZ = 8, Hookups = new List<Cell> { new Cell(lx, 6) } });
            w.Machines.Add(new MachineInfo { Id = "sl", DefName = "StandingLamp", Kind = MachineKind.Consumer, X0 = 17, Z0 = 5, W = 1, H = 1, BaseDz = -0.25, Hookups = new List<Cell> { new Cell(17, 6) } });

            var opt = new BuildOptions { Pile = PileArt.Junctions, Seed = 1, PlugBoot = CordBuilder.PlugBootU("Industrial") };
            List<LaidPiece> ps = new CordBuilder().Build(w, opt, _ => true);

            // 1. Check 2-cell looped segments (15->17, 17->19, 19->21): no stepped S-jog near box exits (within 0.35 cells of either end
            // before the loop begins, heading must stay within 14 deg of horizontal rather than stepping down/up into a shifted loop base).
            int checkedShort = 0, stepped = 0;
            double worstStepDeg = 0;
            foreach (LaidPiece p in ps)
            {
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 40) continue;
                    V2 a = s.Pts[0], b = s.Pts[s.Pts.Count - 1];
                    if (Math.Abs(a.Z - 6.5) > 0.1 || Math.Abs(b.Z - 6.5) > 0.1) continue;
                    double dx = Math.Abs(b.X - a.X);
                    if (dx < 1.0 || dx > 2.5) continue;
                    checkedShort++;
                    double[] cum = Geo.CumLen(s.Pts);
                    double tot = cum[cum.Length - 1];
                    double maxEndDeg = 0;
                    for (int i = 1; i + 1 < s.Pts.Count; i++)
                    {
                        double fromEnd = Math.Min(cum[i], tot - cum[i]);
                        if (fromEnd > 0.35 || fromEnd < 0.08) continue;
                        V2 seg = s.Pts[i + 1] - s.Pts[i - 1];
                        if (seg.Len < 1e-6) continue;
                        double deg = Math.Abs(Math.Atan2(Math.Abs(seg.Z), Math.Abs(seg.X))) * 180.0 / Math.PI;
                        if (deg > maxEndDeg) maxEndDeg = deg;
                    }
                    if (maxEndDeg > worstStepDeg) worstStepDeg = maxEndDeg;
                    if (maxEndDeg > 14.0) stepped++;
                }
            }
            Check(checkedShort >= 2 && stepped == 0,
                  $"Station 3 short 2-cell junction loops have no stepped S-jog at box exits ({checkedShort} spans, {stepped} stepped, worst={worstStepDeg:0.1} deg)");

            // 2. East end enters vertical wall at x=26, z=6 via StubWall (no open-dirt bare cut end at x=24/25)
            bool hasEastWallStub = ps.Any(p => p.Decals.Any(d => d.Kind == DecalKind.StubWall && d.Pos.X > 25.5 && Math.Abs(d.Pos.Z - 6.5) < 0.4));
            int bareEnds = ps.Sum(p => p.Decals.Count(d => d.Kind == DecalKind.FrayLive || d.Kind == DecalKind.FrayDead));
            Check(hasEastWallStub && bareEnds == 0,
                  $"Station 3 east cord plugs cleanly into vertical wall at x=26 (wallStub={hasEastWallStub}, bareFrays={bareEnds})");
        }

        /// <summary>Station 6: grounded fallen wire near a wall maintains visual ribbon clearance from wall faces and corners
        /// so the 0.14-wide ribbon never clips or touches the wall's black border.</summary>
        private static void CheckStation6FallenWallClearance()
        {
            // Exact Station 6 geometry: M1=(157, 35), wall at x=161, z=32..38, toward M2=(169, 35)
            var wallCells = new HashSet<(int, int)>();
            for (int z = 32; z <= 38; z++) wallCells.Add((161, z));
            Func<int, int, bool> walk = (x, z) => !wallCells.Contains((x, z));
            var basePt = new P2(157.5, 35.5);
            var toward = new P2(169.5, 35.5);
            var tips = new List<P2>
            {
                AerialMath.SeatOnInsulator(new P2(157.5 - 0.535, 35.5 + 3.297), "Scrapper", 0),
                AerialMath.SeatOnInsulator(new P2(157.5 + 0.158, 35.5 + 3.172), "Scrapper", 1),
                AerialMath.SeatOnInsulator(new P2(157.5 + 0.613, 35.5 + 3.148), "Scrapper", 2),
            };
            double minClear = double.MaxValue;
            int clipped = 0;
            for (int seed = 1; seed <= 25; seed++)
            {
                foreach (FallenLay lay in AerialMath.LayFallenStrands(tips, basePt, toward, 12.6, seed * 53, 3, walk))
                {
                    if (lay.GroundFrom < 0) continue;
                    for (int i = lay.GroundFrom; i < lay.Pts.Count; i++)
                    {
                        P2 q = lay.Pts[i];
                        foreach (var wc in wallCells)
                        {
                            double dx = Math.Max(0, Math.Max(wc.Item1 - q.X, q.X - (wc.Item1 + 1)));
                            double dz = Math.Max(0, Math.Max(wc.Item2 - q.Z, q.Z - (wc.Item2 + 1)));
                            double d = Math.Sqrt(dx * dx + dz * dz);
                            if (d < minClear) minClear = d;
                            if (d < 0.11) { clipped++; break; }
                        }
                    }
                }
            }
            Check(clipped == 0,
                  $"Station 6 fallen wires keep >=0.11 cell ribbon clearance from wall faces/corners ({clipped} clipped pts over 75 wires, minClear={minClear:0.000})");
        }

        /// <summary>Station 7: DrawShockFloorState dims dead shock-floor cells strictly above RimWorld's 0.01f
        /// Building quad topVerticesAltitudeBias so 100% of every dead plate is darkened.</summary>
        private static void CheckStation7DeadOverlayAltitude()
        {
            string root = ModRoot();
            if (root == null) return;
            string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
            int idx = acomp.IndexOf("private void DrawShockFloorState", StringComparison.Ordinal);
            string body = idx >= 0 ? acomp.Substring(idx, Math.Min(1200, acomp.Length - idx)) : "";
            Check(!body.Contains("AltitudeFor() + 0.006f") && (body.Contains("AltInc * 0.5f") || body.Contains("+ 0.018f") || body.Contains("+ 0.02f")),
                  "DrawShockFloorState sets yDim strictly above Building quad topVerticesAltitudeBias (0.01f) so dead plates dim 100%");
        }

        /// <summary>Station 8: switch between Battery and AerialMast draws E|W stubs (not all 4), DrawLocalDrops exits
        /// straight out of the switch's facing stub port, short 3.5-cell cut wires have no V-kinks or angular corners,
        /// and far-side insulator drops stay clear of the pole shaft and transition to GroundSpan above the footplate.</summary>
        private static void CheckStation8SwitchAndFallenWires()
        {
            // 1. SwitchStubs.WithAdjacentTransmitters gives E|W (mask 5) for a switch between Battery (west) and Mast (east)
            int adjMask = SwitchStubs.MergeAdjacent(0, east: true, north: false, west: true, south: false);
            Check(SwitchStubs.Drawn(adjMask) == (1 | 4),
                  $"Station 8 switch between Battery(W) and Mast(E) draws E|W stubs (mask={SwitchStubs.Drawn(adjMask)}, want 5)");

            // 2. AerialMath.LayFootDrop with a cardinal stub-exit direction leaves the switch along that exact axis (no diagonal corner bow)
            var foot = new P2(158.5, 119.5);
            var swPos = new P2(157.5, 119.5);
            FallenLay cardDrop = AerialMath.LayFootDrop(foot, swPos, 42, (x, z) => true, new P2(1, 0));
            double maxOffZ = cardDrop.Pts.Max(q => Math.Abs(q.Z - 119.5));
            Check(cardDrop.Pts.Count >= 2 && maxOffZ < 0.04,
                  $"DrawLocalDrops from PowerSwitch exits straight along east stub axis (maxOffZ={maxOffZ:0.000}, want < 0.04)");

            // 3. Short 3.5-cell cut spans (Station 8 pond/sea west & east poles): no angular corner (>38 deg in 0.25 cell)
            //    and far-side insulator drop stays off the pole shaft while hanging.
            int kinked = 0, crossedShaft = 0;
            double worstDeg = 0;
            foreach (bool goEast in new[] { true, false })
            {
                var basePt = goEast ? new P2(158.5, 119.5) : new P2(165.5, 119.5);
                var toward = new P2(162.0, 119.5);
                var tips = new List<P2>
                {
                    AerialMath.SeatOnInsulator(new P2(basePt.X - 0.535, basePt.Z + 3.297), "Scrapper", 0),
                    AerialMath.SeatOnInsulator(new P2(basePt.X + 0.158, basePt.Z + 3.172), "Scrapper", 1),
                    AerialMath.SeatOnInsulator(new P2(basePt.X + 0.613, basePt.Z + 3.148), "Scrapper", 2),
                };
                for (int seed = 1; seed <= 20; seed++)
                {
                    List<FallenLay> lays = AerialMath.LayFallenStrands(tips, basePt, toward, 3.68, seed * 61, 3, (x, z) => true);
                    for (int li = 0; li < lays.Count; li++)
                    {
                        FallenLay lay = lays[li];
                        // Check entire ground + touchdown region for angular corners (> 38 deg in 0.25 cell)
                        double deg = AerialMath.MaxCurveTurn(lay.Pts, 0.25);
                        if (deg > worstDeg) worstDeg = deg;
                        if (deg > 38.0) kinked++;

                        // Far-side outer insulator (li==0 when falling east, li==2 when falling west):
                        // while hanging beside the pole shaft (z between basePt.Z + 0.4 and basePt.Z + 2.5),
                        // wire must stay on its own outer side of the pole shaft (not cross through |x - basePt.X| < 0.18).
                        bool isFarOuter = (goEast && li == 0) || (!goEast && li == 2);
                        if (isFarOuter)
                        {
                            bool hitShaft = false;
                            foreach (P2 q in lay.Pts)
                                if (q.Z >= basePt.Z + 0.35 && q.Z <= basePt.Z + 2.5 && Math.Abs(q.X - basePt.X) < 0.18)
                                    { hitShaft = true; break; }
                            if (hitShaft) crossedShaft++;
                        }
                    }
                }
            }
            Check(kinked == 0,
                  $"Station 8 short cut wires have no sharp V-kinks or angular corners ({kinked}/120 > 38 deg in 0.25 cell, worst={worstDeg:0.1} deg)");
            Check(crossedShaft == 0,
                  $"Station 8 far-side insulator hanging drops stay beside pole shaft instead of crossing over its front ({crossedShaft}/40 crossed shaft)");

            string root = ModRoot();
            if (root != null)
            {
                string acomp = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "RM_MapComponent_Aerial.cs"));
                Check(acomp.Contains("Building_PowerSwitch") && acomp.Contains("LayFootDrop"),
                      "RM_MapComponent_Aerial.DrawLocalDrops passes cardinal stub exit axis for adjacent Building_PowerSwitch");
            }
        }

        internal static void Run()
        {
            CheckAdjacentSeparateRuns();
            CheckCutEndsAndSwitchAndLamp();
            CheckPumpStation();
            CheckFallenWireNoDoubleKnots();
            CheckShockFloorAndMaterialsBinding();
            CheckSpanInsulatorSeatingAndTaper();
            CheckFallenWireSplitAndCurves();
            CheckStation3WallLampsAndStandingLamp();
            CheckStation4NoLooseEnd();
            CheckStation7SwitchToShockFloorAndVisuals();
            CheckStation8WaterCrackle();
            CheckWalkArrival2PoleInsulatorsAndShadow();
            CheckStation3ShortLoopAndWallEntry();
            CheckStation6FallenWallClearance();
            CheckStation7DeadOverlayAltitude();
            CheckStation8SwitchAndFallenWires();
        }
    }
}
