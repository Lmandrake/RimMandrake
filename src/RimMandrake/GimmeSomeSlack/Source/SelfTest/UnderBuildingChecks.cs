// RIMMANDRAKE_GIMME_SOME_SLACK_DRAWS_A_WALL_PLATE_WHERE_A (the user, ArchBig, 2026-12-29: "What is that dark black thing coming out of a hole
// in the center of this image at S10? I think it might be a gimme some slack cable and a wall plate?"). A power conduit ran under a
// FlowWorks liquid tank (2x1, impassable, no power comp); the snapshot read every such building as a wall, so the cord wore a wall
// plate on the open floor below the tank. The promises, each a check below:
//   plate    a wall plate stands only on a real wall, and a rock hole only on rock
//   under    a cord that runs under any other impassable building goes out of sight under its edge and comes out on the other side: no
//            plate, no hole, no box, no loose or sparking end, the same when its run ENDS under the building
//   whole    the cord follows its conduits all the way under the building, straight, round a turn and at a branch: no cut end shows where
//            the building's art leaves its footprint bare
//   real     "real wall" and "rock" are read from what the building is; walls and embrasures of other mods stay walls
// Can fail: --under-building-old runs every scene with the rule as it was, and must go red.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class UnderBuildingChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "under-building: " + msg);

        /// <summary>The facts of a building's def that the adapter reads (CordWorldAdapter.KindAt).</summary>
        private struct Def
        {
            public string Name; public bool GameWall, Roof, Linked, RockLink, WallLink, Natural, Smoothed, Power; public float Fill;
            public BlockKind? Kind(bool oldRule)
            {
                if (oldRule) return Natural ? BlockKind.Rock : Power ? BlockKind.Device : BlockKind.Wall;
                return SnapshotBlock.Of(false, true, SnapshotBlock.RealRock(Natural, Roof, RockLink, WallLink, Smoothed), Power, false, false, false,
                                        SnapshotBlock.RealWall(GameWall, Roof, Fill, Linked));
            }
        }

        private static readonly Def Tank = new Def { Name = "RM_LiquidTank", Fill = 1f };
        private static readonly Def Wall = new Def { Name = "Wall", GameWall = true, Roof = true, Fill = 1f, Linked = true, RockLink = true, WallLink = true };

        /// <summary>Facts read from the def capture of the full mod list (605 impassable buildings, 2026-12-27).</summary>
        private static readonly (Def d, BlockKind want)[] Defs =
        {
            (Tank, BlockKind.Cover), (Wall, BlockKind.Wall),
            (new Def { Name = "GravshipHull", Roof = true, Fill = 1f, Linked = true, RockLink = true, WallLink = true }, BlockKind.Wall),
            (new Def { Name = "RH_HESCO_Wall_Embrasure", Roof = true, Fill = 0.8f, Linked = true, RockLink = true, WallLink = true }, BlockKind.Wall),
            (new Def { Name = "RH_Bunker_Wall_Embrasure", Roof = true, Fill = 0.85f, Linked = true, RockLink = true, WallLink = true }, BlockKind.Wall),
            (new Def { Name = "RH_Blast_T_Wall (links with its own kind)", Roof = true, Fill = 1f, Linked = true }, BlockKind.Wall),
            (new Def { Name = "MUS_SpaceBase_Module (the game calls it a wall)", GameWall = true, Roof = true, Fill = 1f }, BlockKind.Wall),
            (new Def { Name = "SmoothedGranite", Roof = true, Fill = 1f, Linked = true, RockLink = true, Smoothed = true }, BlockKind.Wall),
            (new Def { Name = "Granite", Natural = true, Roof = true, Fill = 1f, Linked = true, RockLink = true }, BlockKind.Rock),
            (new Def { Name = "CollapsedRocks", Roof = true, Fill = 1f, RockLink = true }, BlockKind.Rock),
            (new Def { Name = "RM_BrineDeposit_Tekk", Roof = true, Fill = 1f, Linked = true, RockLink = true }, BlockKind.Rock),
            (new Def { Name = "guy762_PoweredWall_ImpBaseA", Roof = true, Fill = 1f, Linked = true, RockLink = true, WallLink = true, Power = true }, BlockKind.Device),
            (new Def { Name = "GeothermalGenerator", Fill = 1f, Power = true }, BlockKind.Device),
            (new Def { Name = "Vent", Fill = 1f }, BlockKind.Cover),
            (new Def { Name = "AncientLargeContainer", Fill = 1f }, BlockKind.Cover),
            (new Def { Name = "LargeThruster (holds a roof, links to nothing)", Roof = true, Fill = 1f }, BlockKind.Cover),
            (new Def { Name = "PitGate", Roof = true, Fill = 0f }, BlockKind.Cover),
            (new Def { Name = "RH2_ChainLink_Fence (links, holds no roof)", Fill = 0.2f, Linked = true }, BlockKind.Cover),
        };

        private static Cell Add(Cell a, Cell d, int k = 1) => new Cell(a.X + d.X * k, a.Z + d.Z * k);

        /// <summary>A battery, a straight run along <paramref name="d"/> that meets a building at (15,15), and with
        /// <paramref name="through"/> goes on under all of it and 4 cells beyond to a lamp; else it ends in the building's first cell.
        /// <paramref name="along"/>: the 2x1 building's long side lies along the run (two cells under it), else across it.</summary>
        private static CordWorld Scene(Cell d, bool through, bool along, BlockKind kind, out List<Cell> body, bool beside = false)
        {
            var w = new CordWorld(32, 32);
            Cell c = new Cell(15, 15), side = new Cell(-d.Z, d.X);
            body = new List<Cell> { c, along ? Add(c, d) : Add(c, side) };
            foreach (Cell b in body) w.SetBlocked(b, kind);
            for (int k = -6; k <= 0; k++) w.SetConduit(Add(c, d, k));
            Cell bat = Add(c, d, -7);
            w.SetBlocked(bat, BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = bat.X, Z0 = bat.Z, Hookups = new List<Cell> { Add(c, d, -6) } });
            if (through)
            {
                int deep = along ? 2 : 1;
                for (int k = 1; k < deep + 4; k++) w.SetConduit(Add(c, d, k));
                Cell lamp = Add(c, d, deep + 4);
                w.SetBlocked(lamp, BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "lamp", Kind = MachineKind.Consumer, X0 = lamp.X, Z0 = lamp.Z, Hookups = new List<Cell> { Add(c, d, deep + 3) } });
            }
            if (beside)
            {
                // a heater two cells off the building's flank, hooked to the conduit UNDER it
                Cell h = Add(c, new Cell(-side.X, -side.Z), 3);
                w.SetBlocked(h, BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = "heater", Kind = MachineKind.Consumer, X0 = h.X, Z0 = h.Z, Hookups = new List<Cell> { c } });
            }
            return w;
        }

        private static double Outside(List<Cell> body, V2 p) =>
            body.Min(c => Math.Max(0, Math.Max(Math.Max(c.X - p.X, p.X - (c.X + 1)), Math.Max(c.Z - p.Z, p.Z - (c.Z + 1)))));

        /// <summary>What is wrong at the building: a fitting or fray on it or beside it, a loose or sparking end there, and too few cords that go under it.</summary>
        private static List<string> Faults(CordWorld w, List<LaidPiece> ps, List<Cell> body, int want)
        {
            var bad = new List<string>();
            foreach (LaidPiece p in ps)
            {
                foreach (CordDecal x in p.Decals)
                    if (Outside(body, x.Pos) < 0.6) bad.Add($"{x.Kind} at {x.Pos}");
                foreach (CordEnd x in p.Ends)
                    if (Outside(body, x.Tip) < 0.6) bad.Add($"a sparking or loose end at {x.Tip}");
            }
            var faces = new HashSet<string>();
            foreach (CordStrand s in ps.SelectMany(p => p.Strands))
                foreach (bool start in new[] { true, false })
                {
                    if (s.Pts == null || s.Pts.Count < 3) continue;
                    var q = new List<V2>(s.Pts);
                    if (start) q.Reverse();
                    V2 tip = q[q.Count - 1];
                    double o = Outside(body, tip);
                    if (o > 0.6) continue;
                    if (o > 0) { bad.Add($"a cord stops {o:0.00} short of the building at {tip}"); continue; }
                    int i = q.Count - 1;
                    while (i > 0 && Outside(body, q[i]) <= 0) i--;
                    if (i == 0) continue;
                    // the face line it crosses, how deep it goes and how square it goes in
                    V2 last = q[i], run = tip - last;
                    bool x = Math.Abs(run.X) > Math.Abs(run.Z);
                    double deep = x ? Math.Abs(tip.X - Math.Round(last.X)) : Math.Abs(tip.Z - Math.Round(last.Z));
                    double off = Math.Atan2(x ? Math.Abs(run.Z) : Math.Abs(run.X), x ? Math.Abs(run.X) : Math.Abs(run.Z)) * 180 / Math.PI;
                    if (deep < 0.4) bad.Add($"a cord goes only {deep:0.00} under the edge at {tip}");
                    if (off > 20) bad.Add($"a cord goes in {off:0} degrees off square at {last}");
                    faces.Add(Math.Round(last.X) + "," + Math.Round(last.Z) + (x ? "x" : "z"));
                }
            if (faces.Count != want) bad.Add($"cords go under it at {faces.Count} faces, want {want}");
            return bad;
        }

        /// <summary>Covered conduit centres and steps need cord all the way across, even where the art leaves the footprint bare.</summary>
        private static List<string> Bare(CordWorld w, List<LaidPiece> ps, List<Cell> body)
        {
            var strands = ps.SelectMany(p => p.Strands).Where(s => s.Pts != null).Select(s => s.Pts).ToList();
            var bad = new List<string>();
            foreach (Cell c in body.Where(w.IsConduit))
            {
                if (!strands.Any(pts => pts.Any(p => V2.Dist(p, c.Centre) <= 0.08)))
                    bad.Add($"no cord at {c.Centre} under it");
                foreach (Cell d in new[] { new Cell(1, 0), new Cell(0, 1) })
                {
                    Cell next = Add(c, d);
                    if (body.Contains(next) && w.IsConduit(next) && !CoversStep(strands, c.Centre, d.X != 0))
                        bad.Add($"a gap in the cord from {c.Centre} to {next.Centre} under it");
                }
            }
            return bad;
        }

        private static bool CoversStep(List<List<V2>> strands, V2 centre, bool east)
        {
            // Project segments along the conduit. The two edge tucks can meet at the shared face.
            var spans = new List<(double start, double end)>();
            foreach (List<V2> pts in strands)
                for (int i = 1; i < pts.Count; i++)
                {
                    V2 a = pts[i - 1] - centre, b = pts[i] - centre;
                    if (Math.Abs(east ? a.Z : a.X) > 0.08 || Math.Abs(east ? b.Z : b.X) > 0.08) continue;
                    double u = east ? a.X : a.Z, v = east ? b.X : b.Z;
                    spans.Add((Math.Min(u, v), Math.Max(u, v)));
                }
            const double epsilon = 0.001;
            double covered = 0;
            foreach (var span in spans.OrderBy(s => s.start))
            {
                if (span.start > covered + epsilon) break;
                covered = Math.Max(covered, span.end);
                if (covered >= 1 - epsilon) return true;
            }
            return false;
        }

        /// <summary>A 2x2 building with a run that turns under it (a branch too with <paramref name="tee"/>), a battery at one end and a lamp at each other.</summary>
        private static CordWorld Bend(Cell d, bool tee, BlockKind kind, out List<Cell> body)
        {
            var w = new CordWorld(32, 32);
            Cell c = new Cell(15, 15), s = new Cell(-d.Z, d.X), e = Add(c, d);
            body = new List<Cell> { c, e, Add(c, s), Add(e, s) };
            foreach (Cell b in body) w.SetBlocked(b, kind);
            void Machine(string id, MachineKind k, Cell at, Cell hook)
            {
                w.SetBlocked(at, BlockKind.Device);
                w.Machines.Add(new MachineInfo { Id = id, Kind = k, X0 = at.X, Z0 = at.Z, Hookups = new List<Cell> { hook } });
            }
            for (int k = -6; k <= 1; k++) w.SetConduit(Add(c, d, k));
            for (int k = 1; k <= 6; k++) w.SetConduit(Add(e, s, k));
            Machine("bat", MachineKind.Battery, Add(c, d, -7), Add(c, d, -6));
            Machine("lamp", MachineKind.Consumer, Add(e, s, 7), Add(e, s, 6));
            if (tee)
            {
                for (int k = 1; k <= 5; k++) w.SetConduit(Add(e, d, k));
                Machine("lamp2", MachineKind.Consumer, Add(e, d, 6), Add(e, d, 5));
            }
            return w;
        }

        private static bool WallFaces(List<CordDecal> plates, Cell cell, Cell dir, bool through)
        {
            int entry = 0, exit = 0;
            V2 into = new V2(dir.X, dir.Z);
            foreach (CordDecal plate in plates)
            {
                V2 offset = plate.Pos - cell.Centre;
                double along = offset.X * into.X + offset.Z * into.Z;
                double across = offset.X * into.Z - offset.Z * into.X;
                if (Math.Abs(across) >= 0.5) continue;
                if (along < 0 && along >= -0.6) entry++;
                if (along > 0 && along <= 0.6) exit++;
            }
            return plates.Count == (through ? 2 : 1) && entry == 1 && exit == (through ? 1 : 0);
        }

        private static void BrokenCoverRun()
        {
            var w = new CordWorld(32, 32);
            var body = new List<Cell> { new Cell(15, 15), new Cell(16, 15) };
            foreach (Cell c in body)
            {
                w.SetBlocked(c, BlockKind.Cover);
                w.SetConduit(c);
            }
            CordStrand Strand(params double[] xs) =>
                new CordStrand { Pts = xs.Select(x => new V2(x, 15.5)).ToList() };
            var piece = new LaidPiece();
            piece.Strands.Add(Strand(14.3, 14.9, 15.5));
            piece.Strands.Add(Strand(16.5, 17.1, 17.7));
            piece.Strands.Add(Strand(15.95, 16.0));
            var pieces = new List<LaidPiece> { piece };
            Check(Faults(w, pieces, body, 2).Count == 0, "whole fixture keeps both edge tucks");
            Check(Bare(w, pieces, body).Count > 0, "whole: can fail on a gap between covered cell centres");
            piece.Strands[2] = Strand(15.5, 16.0, 16.5);
            Check(Bare(w, pieces, body).Count == 0, "whole: a continuous covered step passes");
        }

        private static void CoverTrim()
        {
            var w = new CordWorld(20, 20);
            w.SetBlocked(new Cell(10, 15), BlockKind.Cover);
            w.SetBlocked(new Cell(11, 15), BlockKind.Cover);
            var pts = new List<V2> { new V2(9.5, 15.5), new V2(9.9, 15.5), new V2(10.5, 15.5) };
            Check(CordAudit.TrimUnderArt(w, pts).Count == 2, "floor audit trims a half-cell tuck under cover");
            pts.Add(new V2(11.5, 15.5));
            foreach (bool reverse in new[] { false, true })
            {
                if (reverse) pts.Reverse();
                List<V2> trimmed = CordAudit.TrimUnderArt(w, pts);
                Check(trimmed.Skip(1).Take(trimmed.Count - 2).Any(p => !w.IsWalkable(p.Floor)),
                    "floor audit exposes an end run that goes too deep into cover");
            }
        }

        public static void Run(bool oldRule = false)
        {
            CoverTrim();
            BrokenCoverRun();
            var entryPlate = new CordDecal(DecalKind.StubWall, new V2(15.05, 15.5), 0, 1);
            Check(!WallFaces(new List<CordDecal> { entryPlate, entryPlate }, new Cell(15, 15), new Cell(1, 0), true),
                "can fail: two entry plates leave the exit bare");
            foreach ((Def d, BlockKind want) in Defs)
            {
                BlockKind? got = d.Kind(oldRule);
                Check(got == want, $"real: {d.Name} reads {got}, want {want}");
            }
            BlockKind tank = Tank.Kind(oldRule).Value, wall = Wall.Kind(oldRule).Value;
            int scenes = 0, red = 0, sampled = 0, badWallFaces = 0, plates = 0, plateWant = 0;
            var msg = new List<string>();
            foreach (Cell d in Cell.Dirs4)
                foreach (PileArt pile in new[] { PileArt.Junctions, PileArt.Strips })
                    foreach (bool live in new[] { true, false })
                        for (ulong seed = 1; seed <= 4; seed++)
                        {
                            List<LaidPiece> Lay(CordWorld w) => new CordBuilder().Build(w, new BuildOptions { Pile = pile, Seed = seed }, c => live);
                            void Read(string name, CordWorld w, List<Cell> body, int want)
                            {
                                scenes++;
                                List<LaidPiece> ps = Lay(w);
                                List<string> f = Faults(w, ps, body, want);
                                f.AddRange(Bare(w, ps, body));
                                if (f.Count == 0) return;
                                red++;
                                if (msg.Count < 8) msg.Add($"{name} dir {d} {pile} live {live} seed {seed}: {string.Join("; ", f.Take(3))}");
                            }
                            foreach (bool along in new[] { false, true })
                            {
                                CordWorld t = Scene(d, true, along, tank, out List<Cell> body);
                                Read("through" + (along ? " lengthwise" : ""), t, body, 2);
                                CordWorld e = Scene(d, false, along, tank, out body);
                                Read("ends under" + (along ? " lengthwise" : ""), e, body, 1);
                            }
                            foreach (bool tee in new[] { false, true })
                            {
                                CordWorld b = Bend(d, tee, tank, out List<Cell> body);
                                Read(tee ? "branches under" : "turns under", b, body, tee ? 3 : 2);
                            }
                            CordWorld h = Scene(d, false, false, tank, out List<Cell> hb, true);
                            Read("a machine fed from under it", h, hb, 2);
                            // the control: a real wall keeps its plate or outlet on both faces, and where a run ends in it
                            foreach (bool through in new[] { true, false })
                            {
                                sampled++;
                                CordWorld v = Scene(d, through, false, wall, out List<Cell> wallBody);
                                plateWant += through ? 2 : 1;
                                var fittings = Lay(v).SelectMany(p => p.Decals).Where(x => x.Kind == DecalKind.StubWall || x.Kind == DecalKind.WallOutlet).ToList();
                                plates += fittings.Count;
                                if (!WallFaces(fittings, wallBody[0], d, through)) badWallFaces++;
                            }
                        }
            Check(red == 0, $"under: {red}/{scenes} scenes show something at the building's edge: " + string.Join(" | ", msg));
            Check(badWallFaces == 0, $"plate: {badWallFaces}/{sampled} real wall scenes have fittings on the wrong faces");
            Check(plates == plateWant, $"plate: a real wall wears {plates} plates and outlets over {sampled} scenes, want {plateWant}");
            Console.WriteLine($"  under-building{(oldRule ? " (old rule)" : "")}: {scenes} scenes, {red} with a fault; {plates}/{plateWant} wall plates kept on real walls");
        }
    }
}
