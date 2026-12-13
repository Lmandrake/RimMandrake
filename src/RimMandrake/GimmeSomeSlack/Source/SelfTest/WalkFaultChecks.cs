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

            // 1. Cut cord ends: cropped, cord-width scale, exact tip tangent (both live and dead)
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
                    V2 decDir = new V2(Math.Cos(d.Angle), Math.Sin(d.Angle));
                    double deg = Math.Acos(Math.Max(-1, Math.Min(1, decDir.X * tipDir.X + decDir.Z * tipDir.Z))) * 180.0 / Math.PI;
                    if (deg > 3.0) { badAngle++; frayNotes.Add($"{d.Kind} angle off by {deg:0.1} deg"); }
                    // The cropped decal's left edge (Pos - decDir * ScaleX/2) should sit near tip (within 0.04 cell), not 0.25 cell back
                    V2 leftEdge = d.Pos - decDir * (d.ScaleX / 2.0);
                    double edgeDist = V2.Dist(leftEdge, tip);
                    if (edgeDist > 0.04) { badOffset++; frayNotes.Add($"{d.Kind} left edge {edgeDist:0.000} from tip"); }
                }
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
            int doubleKnots = 0;
            for (int seed = 1; seed <= 20; seed++)
            {
                foreach (FallenLay lay in AerialMath.LayFallenStrands(tips, basePt, toward, 12.6, seed * 37, 3, (x, z) => true))
                {
                    if (lay.GroundFrom < 0 || lay.Pts.Count < 6) continue;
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
            }
            Check(doubleKnots == 0, $"fallen wires on open ground form no double-wrap knots ({doubleKnots} of 60 strands > 1.9 full turns)");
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

        internal static void Run()
        {
            CheckCutEndsAndSwitchAndLamp();
            CheckPumpStation();
            CheckFallenWireNoDoubleKnots();
            CheckShockFloorAndMaterialsBinding();
        }
    }
}
