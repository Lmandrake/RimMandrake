// RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULT_HE_SAW_7_25: his walk of 2026-12-15 7:26 AM, station wall_lamps_four_looks: "There is no reason to be
// drawing power lines running to the wall-installed lamps. They have their own in-wall conduit to draw from. So those wires are unneeded and
// unwanted." The rule (Core/WallFeed.cs): a wall-mounted device whose own wall cell holds a conduit draws no cord and no plate; one with no
// conduit in its wall keeps a cord that enters it; no wall-entry plate is ever drawn on a wall device's spot.
// Each scene runs what the game runs: the adapter's last step (WallFeed.Apply) on the machines as vanilla wired them, then CordBuilder.Build.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class WallFeedChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "wall feed: " + msg);

        private static readonly string[] Looks = { "Modern", "Industrial", "Futuristic", "Scrapper" };

        private static BuildOptions Opt(string look, ulong seed) =>
            new BuildOptions { Pile = look == "Modern" ? PileArt.Strips : PileArt.Junctions, Seed = seed, PlugBoot = CordBuilder.PlugBootU(look) };

        private static MachineInfo Lamp(int x, string def = "WallLamp", params Cell[] hooks) =>
            new MachineInfo { Id = "c" + x, DefName = def, Kind = MachineKind.Consumer, X0 = x, Z0 = 7, W = 1, H = 1, HasHome = true, HomeX = x, HomeZ = 8,
                              Hookups = hooks.ToList() };

        /// <summary>His station's north wall (walk_save.py): a steel wall at z 8 from x 2 to 24, a battery at x 1 feeding a floor cord at z 6,
        /// the floor cord joined at (24,7) to a conduit run inside the wall when <paramref name="inWall"/>. Wall lamps hang on its south face
        /// at z 7, one more device on it is a wall-mounted consumer of another def.</summary>
        private static CordWorld NorthWall(bool inWall)
        {
            var w = new CordWorld(40, 20);
            for (int x = 2; x <= 24; x++) { w.SetBlocked(new Cell(x, 8), BlockKind.Wall); if (inWall) w.SetConduit(new Cell(x, 8)); }
            for (int x = 2; x <= 25; x++) w.SetConduit(new Cell(x, 6));
            if (inWall) w.SetConduit(new Cell(24, 7));
            w.SetBlocked(new Cell(1, 6), BlockKind.Device);
            w.SetBlocked(new Cell(1, 7), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "tbat", DefName = "Battery", Kind = MachineKind.Battery, X0 = 1, Z0 = 6, W = 1, H = 2, Hookups = new List<Cell> { new Cell(2, 6) } });
            return w;
        }

        private static List<LaidPiece> Lay(CordWorld w, string look, ulong seed, out CordGraph g)
        {
            WallFeed.Apply(w, null);
            var b = new CordBuilder();
            List<LaidPiece> ps = b.Build(w, Opt(look, seed), _ => true);
            g = b.Graph;
            return ps;
        }

        private static int Cords(CordGraph g, MachineInfo m) =>
            g.CordEdges().Count(e => e.A.Equals(VId.Mach(m.Id)) || e.B.Equals(VId.Mach(m.Id)));

        /// <summary>Does a strand END in the device: in its cell or in the wall cell it hangs on (the round-4 rule: a wall device's cord ends
        /// under its wall)?</summary>
        private static bool CordEnters(List<LaidPiece> ps, MachineInfo m)
        {
            bool In(V2 q) => q.X >= m.X0 && q.X <= m.X0 + m.W && q.Z >= Math.Min(m.Z0, m.HomeZ) && q.Z <= Math.Max(m.Z0 + m.H, m.HomeZ + 1);
            return ps.Any(p => p.Strands.Any(s => s.Pts.Count > 1 && (In(s.Pts[0]) || In(s.Pts[s.Pts.Count - 1]))));
        }

        /// <summary>His north wall with a conduit inside it, the lamps wired as the walk's staging left them (vanilla wires a lamp that lost its
        /// parent to whichever new conduit cell spawned near it): lamps on their own wall cell, on a neighbour's wall cell, on the floor cord in
        /// front, and one straight to the battery. Every one hangs on a wall that holds a conduit: no cord, no plate, no loose end.</summary>
        private static void InWallFedDrawNoCord()
        {
            foreach (string look in Looks)
                for (ulong seed = 1; seed <= 3; seed++)
                {
                    CordWorld w = NorthWall(true);
                    var lamps = new List<MachineInfo>
                    {
                        Lamp(3, "WallLamp", new Cell(2, 8)),          // a neighbour's wall cell (the first cell the staging laid)
                        Lamp(7, "WallLamp", new Cell(7, 8)),          // its own wall cell
                        Lamp(11, "WallLamp", new Cell(11, 6)),        // the floor cord in front of it
                        Lamp(15, "WallLamp", new Cell(15, 8)),
                        Lamp(19, "WallLamp", new Cell(21, 8)),        // the wall cell behind the next lamp: his plate on one lamp
                        Lamp(21, "WallLamp", new Cell(21, 8)),
                        Lamp(13, "RM_TestWallHeater", new Cell(13, 8)),   // another wall-mounted powered device: the same path
                    };
                    lamps[1].MachineLinks.Add("tbat");
                    w.Machines.AddRange(lamps);
                    List<LaidPiece> ps = Lay(w, look, seed, out CordGraph g);
                    string tag = $"{look} seed {seed}";
                    foreach (MachineInfo m in lamps)
                    {
                        int cords = Cords(g, m), pts = WallFeed.PointsAt(ps, m);
                        Check(cords == 0 && pts == 0, $"{tag}: {m.Id} ({m.DefName}) hangs on a wall holding a conduit and draws no cord (cords {cords}, strand points at it {pts})");
                    }
                    List<string> plates = WallFeed.PlatesOnDevices(w.Machines, ps);
                    Check(plates.Count == 0, $"{tag}: no plate on any wall device's spot ({plates.Count}: {string.Join("; ", plates.Take(3))})");
                    int frays = ps.Sum(p => p.Decals.Count(d => d.Kind == DecalKind.FrayLive || d.Kind == DecalKind.FrayDead));
                    Check(frays == 0, $"{tag}: the cords gone leave no loose end (frays {frays})");
                    bool feed = ps.Any(p => p.Decals.Any(d => (d.Kind == DecalKind.StubWall || d.Kind == DecalKind.WallOutlet) && Math.Abs(d.Pos.X - 24.5) < 0.45 && d.Pos.Z > 7.5));
                    Check(feed, $"{tag}: the floor cord still goes into the wall at (24,7), the wall run's one feed");
                }
        }

        /// <summary>The same wall with no conduit inside it: every lamp keeps its cord from the floor cord, the cord ends in the lamp (in its
        /// cell or under its wall), and no plate is drawn on a lamp's spot.</summary>
        private static void NoConduitKeepsCord()
        {
            foreach (string look in Looks)
                for (ulong seed = 1; seed <= 3; seed++)
                {
                    CordWorld w = NorthWall(false);
                    var lamps = new[] { 3, 7, 11, 15, 19, 21 }.Select(x => Lamp(x, "WallLamp", new Cell(x, 6))).ToList();
                    w.Machines.AddRange(lamps);
                    List<LaidPiece> ps = Lay(w, look, seed, out CordGraph g);
                    string tag = $"{look} seed {seed}";
                    foreach (MachineInfo m in lamps)
                        Check(Cords(g, m) >= 1 && CordEnters(ps, m), $"{tag}: {m.Id} hangs on a wall with no conduit and keeps a cord that enters it (cords {Cords(g, m)})");
                    List<string> plates = WallFeed.PlatesOnDevices(w.Machines, ps);
                    Check(plates.Count == 0, $"{tag}: no plate on any lamp's spot ({plates.Count}: {string.Join("; ", plates.Take(3))})");
                }
        }

        /// <summary>A conduit inside the wall from x 18 on only: the lamp at 16 hangs where the wall holds none and vanilla wired it to the
        /// wall cell behind the lamp at 19. Its cord must leave the wall somewhere free, never at the lamp at 19's spot (his one lamp with a
        /// rusty plate on it), and must reach it.</summary>
        private static void NeighbourSpotStaysClear()
        {
            foreach (string look in Looks)
                for (ulong seed = 1; seed <= 3; seed++)
                {
                    CordWorld w = NorthWall(false);
                    for (int x = 18; x <= 24; x++) w.SetConduit(new Cell(x, 8));
                    w.SetConduit(new Cell(24, 7));
                    MachineInfo l16 = Lamp(16, "WallLamp", new Cell(19, 8)), l19 = Lamp(19, "WallLamp", new Cell(19, 8)), l20 = Lamp(20, "WallLamp", new Cell(20, 8));
                    w.Machines.AddRange(new[] { l16, l19, l20 });
                    List<LaidPiece> ps = Lay(w, look, seed, out CordGraph g);
                    string tag = $"{look} seed {seed}";
                    List<string> plates = WallFeed.PlatesOnDevices(w.Machines, ps);
                    Check(plates.Count == 0, $"{tag}: the cord to the lamp at 16 leaves the wall off every lamp's spot ({plates.Count}: {string.Join("; ", plates.Take(3))})");
                    Check(Cords(g, l16) >= 1 && CordEnters(ps, l16), $"{tag}: the lamp at 16 (no conduit in its wall cell) keeps its cord, into it");
                    Check(Cords(g, l19) == 0 && Cords(g, l20) == 0, $"{tag}: the lamps at 19 and 20 (conduit in their wall cells) draw no cord");
                }
        }

        /// <summary>The census can fail: a wall plate planted on a lamp's spot reads red, one planted on the bare wall beside it reads green.</summary>
        private static void CensusCatchesPlantedPlate()
        {
            CordWorld w = NorthWall(false);
            MachineInfo l7 = Lamp(7, "WallLamp", new Cell(7, 6));
            w.Machines.Add(l7);
            var onLamp = new LaidPiece();
            onLamp.Decals.Add(WallMount.EntryDecal(DecalKind.StubWall, new V2(7.5, 8.0), new V2(0, 1)));
            var beside = new LaidPiece();
            beside.Decals.Add(WallMount.EntryDecal(DecalKind.StubWall, new V2(9.5, 8.0), new V2(0, 1)));
            var behind = new LaidPiece();
            behind.Decals.Add(WallMount.EntryDecal(DecalKind.StubWall, new V2(7.5, 9.0), new V2(0, -1)));
            Check(WallFeed.PlatesOnDevices(w.Machines, new[] { onLamp }).Count == 1, "census: a plate planted on the lamp's spot reads red");
            Check(WallFeed.PlatesOnDevices(w.Machines, new[] { beside }).Count == 0, "census: a plate on the bare wall beside the lamp reads green");
            Check(WallFeed.PlatesOnDevices(w.Machines, new[] { behind }).Count == 0, "census: a plate on the wall's far face behind the lamp reads green");
        }

        private static void MountingFaces()
        {
            MachineInfo north = Lamp(10);
            north.Z0 = 11;
            north.HomeZ = 10;
            var piece = new LaidPiece();
            piece.Decals.Add(new CordDecal(DecalKind.StubWall, new V2(10.95, 10.70), Math.PI, WallMount.PlateAcross));
            Check(WallFeed.PlatesOnDevices(new[] { north }, new[] { piece }).Count == 0, "offset east plate leaves north lamp clear");
            piece.Decals.Add(WallMount.EntryDecal(DecalKind.StubWall, new V2(10.5, 11), new V2(0, -1)));
            Check(WallFeed.PlatesOnDevices(new[] { north }, new[] { piece }).Count == 1, "only the north plate overlaps the north lamp");

            MachineInfo east = Lamp(11);
            east.Z0 = east.HomeX = east.HomeZ = 10;
            piece.Strands.Add(new CordStrand { Pts = new List<V2> { new V2(10.75, 10.50), new V2(9.5, 10.5) } });
            Check(WallFeed.PointsAt(new[] { piece }, east) == 1, "east lamp counts the point inside its mounting wall");
        }

        internal static void Run()
        {
            MountingFaces();
            CensusCatchesPlantedPlate();
            InWallFedDrawNoCord();
            NoConduitKeepsCord();
            NeighbourSpotStaysClear();
        }
    }
}
