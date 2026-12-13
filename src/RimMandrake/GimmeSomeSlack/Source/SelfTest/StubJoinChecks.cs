// RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK (owner 2026-11-16): the position-and-slope rule as an acceptance check, swept over every
// stubbed piece x look x rotation x arriving cord direction, the whipping live end over its frames, and a conduit dead-ending inside a wall
// or rock (his station 12). One instrument (Core/StubJoinAudit.cs) judges these scenes and the live game (probe "joins:").
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class StubJoinChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "stub joins: " + msg);

        private static readonly Cell[] Dirs = { new Cell(0, 1), new Cell(1, 0), new Cell(0, -1), new Cell(-1, 0) };
        internal static readonly string[] Looks = { "Modern", "Industrial", "Futuristic", "Scrapper" };

        private static BuildOptions Opt(string look, ulong seed) =>
            new BuildOptions { Pile = look == "Modern" ? PileArt.Strips : PileArt.Junctions, Seed = seed, PlugBoot = CordBuilder.PlugBootU(look) };

        private static List<LaidPiece> Build(CordWorld w, BuildOptions opt, Func<Cell, bool> live, out CordGraph g)
        {
            var b = new CordBuilder();
            List<LaidPiece> ps = b.Build(w, opt, c => live(c));
            g = b.Graph;
            return ps;
        }

        /// <summary>His station 12: a junction box whose north branch turns east and ENDS inside the wall cell, its south branch running on
        /// through the wall to a lamp; a battery feeds it from the west.</summary>
        internal static CordWorld Station12(BlockKind kind)
        {
            var w = new CordWorld(30, 30);
            for (int z = 10; z <= 22; z++) w.SetBlocked(new Cell(17, z), kind);
            foreach (Cell c in new[] { new Cell(12, 16), new Cell(13, 16), new Cell(14, 16), new Cell(14, 17), new Cell(14, 18), new Cell(15, 18), new Cell(16, 18),
                                       new Cell(17, 18), new Cell(14, 15), new Cell(14, 14), new Cell(15, 14), new Cell(16, 14), new Cell(17, 14), new Cell(18, 14), new Cell(19, 14) })
                w.SetConduit(c);
            w.SetBlocked(new Cell(11, 16), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = 11, Z0 = 16, Hookups = new List<Cell> { new Cell(12, 16) } });
            w.SetBlocked(new Cell(20, 14), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "lamp", Kind = MachineKind.Consumer, X0 = 20, Z0 = 14, Hookups = new List<Cell> { new Cell(19, 14) } });
            return w;
        }

        /// <summary>His station 25 and its kin: a box fed from the west, a lamp east, and a short stub run of <paramref name="len"/> cells off
        /// its <paramref name="d"/> side that ends on open floor (a live end below the box); <paramref name="bend"/> turns that run once.</summary>
        internal static CordWorld LiveStubScene(Cell d, int len, bool bend)
        {
            var w = new CordWorld(32, 32);
            Cell c = new Cell(16, 16);
            for (int x = 11; x <= 21; x++) w.SetConduit(new Cell(x, 16));
            w.SetBlocked(new Cell(10, 16), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = 10, Z0 = 16, Hookups = new List<Cell> { new Cell(11, 16) } });
            w.SetBlocked(new Cell(22, 16), BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "lamp", Kind = MachineKind.Consumer, X0 = 22, Z0 = 16, Hookups = new List<Cell> { new Cell(21, 16) } });
            Cell cur = c;
            for (int k = 1; k <= len; k++) { cur = new Cell(c.X + d.X * k, c.Z + d.Z * k); w.SetConduit(cur); }
            if (bend) { cur = new Cell(cur.X + 1, cur.Z); w.SetConduit(cur); cur = new Cell(cur.X + 1, cur.Z); w.SetConduit(cur); }
            return w;
        }

        /// <summary>A wall lamp on the far side of a wall, <paramref name="dx"/> cells along from where its cord goes through (in-game visit 1 of
        /// 0.2.0, the wall lamp stand): its base is in the wall cell, half a cell outside its own footprint.</summary>
        internal static CordWorld FarWallLampScene(int dx, Cell into)
        {
            var w = new CordWorld(40, 40);
            Cell P(int along, int deep) => new Cell(20 + into.Z * along + into.X * deep, 20 + into.X * along + into.Z * deep);   // deep: from the cord line toward and past the wall
            for (int k = -8; k <= 8; k++) { w.SetConduit(P(k, 0)); w.SetBlocked(P(k, 2), BlockKind.Wall); }
            Cell bat = P(-9, 0), lamp = P(0, 3), home = P(0, 2), from = P(dx, 0);
            w.SetBlocked(bat, BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = bat.X, Z0 = bat.Z, Hookups = new List<Cell> { P(-8, 0) } });
            w.Machines.Add(new MachineInfo { Id = "lamp", DefName = "WallLamp", Kind = MachineKind.Consumer, X0 = lamp.X, Z0 = lamp.Z, Hookups = new List<Cell> { from }, HasHome = true, HomeX = home.X, HomeZ = home.Z });
            return w;
        }

        /// <summary>A wall lamp on the near face of a wall, its cord one cell off along <paramref name="dx"/> (in-game visit 2 of 0.2.0, the wall lamp
        /// scene): its base is in the wall cell, half a cell outside its own footprint, and a strip socket can stand nearer that footprint.</summary>
        internal static CordWorld NearWallLampScene(int dx, Cell into)
        {
            var w = new CordWorld(40, 40);
            Cell P(int along, int deep) => new Cell(20 + into.Z * along + into.X * deep, 20 + into.X * along + into.Z * deep);
            for (int k = -8; k <= 8; k++) { w.SetConduit(P(k, 0)); w.SetBlocked(P(k, 2), BlockKind.Wall); }
            Cell bat = P(-9, 0), lamp = P(0, 1), home = P(0, 2), from = P(dx, 0);
            w.SetBlocked(bat, BlockKind.Device);
            w.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = bat.X, Z0 = bat.Z, Hookups = new List<Cell> { P(-8, 0) } });
            w.Machines.Add(new MachineInfo { Id = "lamp", DefName = "WallLamp", Kind = MachineKind.Consumer, X0 = lamp.X, Z0 = lamp.Z, Hookups = new List<Cell> { from }, HasHome = true, HomeX = home.X, HomeZ = home.Z });
            return w;
        }

        /// <summary>A near wall lamp's device plug is drawn at its lamp, never on the strip its cord comes from.</summary>
        private static void NearWallLamps()
        {
            int plugs = 0, away = 0, scenes = 0;
            foreach (string look in Looks)
                foreach (Cell into in Dirs)
                    foreach (int dx in new[] { -2, -1, 0, 1, 2 })
                        for (int seed = 0; seed < 6; seed++)
                        {
                            CordWorld w = NearWallLampScene(dx, into);
                            MachineInfo lamp = w.Machines.First(m => m.Id == "lamp");
                            List<LaidPiece> ps = Build(w, Opt(look, (ulong)(71 + seed)), _ => true, out CordGraph g);
                            scenes++;
                            var home = new V2(lamp.HomeX + 0.5, lamp.HomeZ + 0.5);
                            foreach (LaidPiece p in ps.Where(x => (x.EndA + "|" + x.EndB).Contains("consumer")))
                                foreach (CordDecal d in p.Decals.Where(x => x.Kind == DecalKind.Plug && x.Scale == CordBuilder.PlugScale))
                                { plugs++; if (V2.Dist(d.Pos, home) > 0.35) away++; }
                        }
            Console.WriteLine($"  stub joins, near wall lamps: {scenes} scenes, {plugs} device plugs, {away} not at their lamp");
            Check(scenes == 480 && plugs >= 400 && away == 0, $"near wall lamps: {away} of {plugs} device plugs drawn away from their lamp ({scenes} scenes)");
        }

        /// <summary>Every device plug is drawn at its machine: none on the wall plate its cord comes through by.</summary>
        private static void FarWallLamps()
        {
            int plugs = 0, atPlate = 0, scenes = 0;
            var read = new StubJoins.JoinRead();
            foreach (string look in Looks)
                foreach (Cell into in Dirs)
                    foreach (int dx in new[] { -2, -1, 0, 1, 2 })
                        for (int seed = 0; seed < 3; seed++)
                        {
                            CordWorld w = FarWallLampScene(dx, into);
                            MachineInfo lamp = w.Machines.First(m => m.Id == "lamp");
                            BuildOptions opt = Opt(look, (ulong)(71 + seed));
                            List<LaidPiece> ps = Build(w, opt, _ => true, out CordGraph g);
                            scenes++;
                            var home = new V2(lamp.HomeX + 0.5, lamp.HomeZ + 0.5);
                            foreach (LaidPiece p in ps.Where(x => x.EndA == "consumer:" + lamp.X0 + "," + lamp.Z0 || (x.EndA + "|" + x.EndB).Contains("consumer")))
                                foreach (CordDecal d in p.Decals.Where(x => x.Kind == DecalKind.Plug && x.Scale == CordBuilder.PlugScale))
                                { plugs++; if (V2.Dist(d.Pos, home) > 0.35) atPlate++; }
                            read.Add(StubJoins.Joins(w, ps, opt, $"{look} far wall lamp {into} dx{dx} s{seed}"));
                        }
            foreach (string x in read.Bad.Take(6)) Console.WriteLine("  stub joins refused: " + x);
            Console.WriteLine($"  stub joins, far wall lamps: {scenes} scenes, {plugs} device plugs, {atPlate} not at their lamp; {read.Taken} cords at stubs, {read.OffLine} off line, {read.OffSlope} off slope, {read.Empty} bare");
            Check(scenes == 240 && plugs >= 200 && atPlate == 0, $"far wall lamps: {atPlate} of {plugs} device plugs drawn away from their lamp ({scenes} scenes)");
            Check(read.Taken >= 400 && read.OffLine == 0 && read.OffSlope == 0 && read.Empty == 0, $"far wall lamps: {read.OffLine} off line, {read.OffSlope} off slope, {read.Empty} bare of {read.Taken} cords at stubs");
        }

        /// <summary>The owner's review map (save GSS_OWNER_LOOK_20261116, the cord world the live probe dumped on 2026-11-17: worlddump), built here
        /// with the production builder and read with the live check's own two readings. In-game visit 1 read 19 joins off slope, 1 off line and
        /// 4 bare stubs of 399 there while every check of this file passed on its tidy rooms.</summary>
        private static void OwnerMap()
        {
            using System.Text.Json.JsonDocument doc = System.Text.Json.JsonDocument.Parse(System.IO.File.ReadAllText(System.IO.Path.Combine(AppContext.BaseDirectory, "owner_look_20261116.json")));
            // the map as dumped (default look Modern, the nets live), and the same map under every default look and with every net dead: the
            // runs he styled keep their look, the unstyled ones (most of the map) take the default; an end's look differs live and dead.
            // (The live check passed on this map under the dumped settings and failed under another default look an hour later:
            // 2 leads off slope, 2 heap boxes with a bare arm, 2026-11-17.)
            int stubs = 0, taken = 0, offSlope = 0, offLine = 0, bare = 0, arms = 0, builds = 0;
            double worstDeg = 0, worstPos = 0;
            var sw = System.Diagnostics.Stopwatch.StartNew();
            foreach (string look in new[] { "", "Scrapper", "Industrial", "Futuristic", "Modern" })
                foreach (bool dead in new[] { false, true })
                {
                    if (look == "" && dead) continue;
                    CordWorld w = LabWorld.Read(doc.RootElement, out BuildOptions opt, out HashSet<Cell> live);
                    if (look != "") { opt.Pile = look == "Modern" ? PileArt.Strips : PileArt.Junctions; opt.PlugBoot = CordBuilder.PlugBootU(look); }
                    var b = new CordBuilder();
                    List<LaidPiece> ps = b.Build(w, opt, c => !dead && live.Contains(c));
                    string name = "owner's map" + (look == "" ? "" : ", default look " + look) + (dead ? ", nets dead" : "");
                    StubJoins.JoinRead j = StubJoins.Joins(w, ps, opt, name);
                    CordEndAudit.SlopeRead sl = CordEndAudit.Slopes(w, b.Graph, ps, name);
                    foreach (string x in j.Bad.Concat(sl.Bad).Take(8)) Console.WriteLine("  stub joins refused: " + x);
                    builds++; stubs += j.Stubs; taken += j.Taken; offSlope += j.OffSlope; offLine += j.OffLine; bare += j.Empty;
                    arms += sl.OffLine + sl.OffSlope + sl.Short + sl.Empty;
                    worstDeg = Math.Max(worstDeg, j.WorstDeg); worstPos = Math.Max(worstPos, j.WorstPos);
                }
            Console.WriteLine($"  stub joins, owner's review map: {builds} builds (as dumped; four default looks, nets live and dead) in {sw.Elapsed.TotalSeconds:0.0} s, {stubs} stubs, {taken} cords");
            Check(builds == 9 && stubs >= 2700 && taken >= 2700, $"the owner's review map is read under every default look, live and dead: {builds} builds, {stubs} stubs, {taken} cords on them");
            Check(offLine == 0 && offSlope == 0 && bare == 0 && arms == 0,
                  $"the owner's review map: every cord on its stub's line and slope, no stub bare: {offSlope} off slope, {offLine} off line, {bare} bare of {stubs} stubs (worst {worstDeg:0.0} deg, {worstPos:0.000} cell); "
                  + $"box arms {arms} refused");
        }

        /// <summary>Lamps standing on the conduit line they are hooked to (RebuildPerDigChecks.LiveScene, the lattice measured live: 84 lamps):
        /// the box under each lamp is hidden by it and its lead leaves from under the lamp; the rule reads every other join there.</summary>
        private static void LampsOnTheLine()
        {
            CordWorld w = RebuildPerDigChecks.LiveScene();
            var b = new CordBuilder();
            var opt = new BuildOptions();
            List<LaidPiece> ps = b.Build(w, opt, c => false);
            StubJoins.JoinRead j = StubJoins.Joins(w, ps, opt, "lamps on the line");
            CordEndAudit.SlopeRead sl = CordEndAudit.Slopes(w, b.Graph, ps, "lamps on the line");
            foreach (string x in j.Bad.Concat(sl.Bad).Take(6)) Console.WriteLine("  stub joins refused: " + x);
            Check(j.Taken >= 300 && j.OffLine == 0 && j.OffSlope == 0 && j.Empty == 0 && sl.OffLine + sl.OffSlope + sl.Short + sl.Empty == 0,
                  $"a lattice with a lamp standing on every run: {j.OffSlope} off slope, {j.OffLine} off line, {j.Empty} bare of {j.Stubs} stubs ({j.Taken} cords); "
                  + $"box arms {sl.OffSlope} off slope, {sl.OffLine} off line, {sl.Short} short, {sl.Empty} bare");
        }

        public static void Run()
        {
            var box = new LaidPiece();
            box.Decals.Add(new CordDecal(DecalKind.JunctionTin, new V2(10 - StubArt.BoxArm, 10), 0, 1) { Ports = 1 });
            var lead = new CordStrand { Pts = new List<V2> { new V2(10, 8), new V2(10, 10), new V2(10, 12) } };
            box.Strands.Add(lead);
            var world = new CordWorld(20, 20);
            var pieces = new List<LaidPiece> { box };
            var optBox = new BuildOptions();
            var crossing = StubJoins.Joins(world, pieces, optBox, "perpendicular crossing");
            Check(crossing.Empty + crossing.OffSlope == 1, "a perpendicular crossing does not seat a cord on the stub");
            lead.Pts = new List<V2> { new V2(8, 10), new V2(10, 10), new V2(12, 10) };
            var straight = StubJoins.Joins(world, pieces, optBox, "shared straight cord");
            Check(straight.Empty + straight.OffSlope + straight.OffLine == 0, "an aligned shared cord seats on the stub");

            OwnerMap();
            LampsOnTheLine();
            FarWallLamps();
            NearWallLamps();
            var all = new StubJoins.JoinRead();
            var ends = new CordEndAudit.EndRead();
            var live = new StubJoins.LiveRead();
            int scenes = 0, wallDeadEnds = 0;
            List<LaidPiece> plantPs = null; CordWorld plantW = null; BuildOptions plantOpt = null;
            void Take(CordWorld w, BuildOptions opt, string name, Func<Cell, bool> lv)
            {
                List<LaidPiece> ps = Build(w, opt, lv, out CordGraph g);
                scenes++;
                StubJoins.JoinRead r = StubJoins.Joins(w, ps, opt, name);
                all.Add(r);
                CordEndAudit.EndRead e = CordEndAudit.Ends(g, ps, name);
                ends.Both += e.Both; ends.FitSparks += e.FitSparks; ends.None += e.None; ends.WallTerminalsLoose += e.WallTerminalsLoose; ends.Bad.AddRange(e.Bad);
                wallDeadEnds += g.Nodes.Values.Count(n => n.WallTerminal);
                live.Add(StubJoins.LiveEnds(ps, name));
                if (plantPs == null && name.StartsWith("Industrial box4", StringComparison.Ordinal)) { plantPs = ps; plantW = w; plantOpt = opt; }
                string dump = Environment.GetEnvironmentVariable("GSS_JOINS_DUMP");
                if (!string.IsNullOrEmpty(dump) && name.Contains(dump))
                    foreach (LaidPiece p in ps)
                    {
                        Console.WriteLine($"  DUMP {name} piece {p.EndA}|{p.EndB} decals " + string.Join(" ", p.Decals.Select(d => $"{d.Kind}@({d.Pos.X:0.000},{d.Pos.Z:0.000})a{d.Angle * 180 / Math.PI:0}s{d.Scale:0.00}{(d.OverFace ? " over" : "")}")));
                        foreach (CordStrand st in p.Strands.Where(x => x.WhipA > 0 || x.WhipB > 0))
                        {
                            StubJoins.LiveRead one = StubJoins.LiveEnds(new List<LaidPiece> { new LaidPiece { EndA = p.EndA, EndB = p.EndB, Strands = new List<CordStrand> { st } } }, name);
                            Console.WriteLine($"  DUMP   live minR {one.MinR:0.000} pinched {one.Pinched} static minR {StubJoins.MinRadius(st.Pts):0.000}");
                        }
                        foreach (CordStrand st in p.Strands)
                            Console.WriteLine($"  DUMP   strand whip={st.WhipA}/{st.WhipB} lay={st.Lay} ties={(st.Ties == null ? 0 : st.Ties.Count)} over={st.OverFace} lifted={st.Lifted} diveA={st.DiveA} diveB={st.DiveB}: " + string.Join(" ", st.Pts.Select(q => $"({q.X:0.000},{q.Z:0.000})")));
                    }
            }
            foreach (string look in Looks)
            {
                // boxes and switches: every arm set (4-way, each 3-way rotation; switches 1-4 cords), cords coming back from varied bends
                var sets = new List<Cell[]> { Dirs };
                for (int k = 0; k < 4; k++) sets.Add(Dirs.Where((_, i) => i != k).ToArray());
                var switchSets = new List<Cell[]>(sets);
                for (int k = 0; k < 4; k++) { switchSets.Add(new[] { Dirs[k] }); switchSets.Add(new[] { Dirs[k], Dirs[(k + 1) % 4] }); switchSets.Add(new[] { Dirs[k], Dirs[(k + 2) % 4] }); }
                for (int seed = 0; seed < 3; seed++)
                {
                    foreach (Cell[] arms in sets)
                        Take(CordEndKindChecks.BoxScene(arms, 100 + seed * 7 + arms.Length, false), Opt(look, (ulong)(11 + seed)), $"{look} box{arms.Length} s{seed} [{string.Join(" ", arms)}]", _ => true);
                    foreach (Cell[] arms in switchSets)
                        Take(CordEndKindChecks.BoxScene(arms, 200 + seed * 7 + arms.Length, true), Opt(look, (ulong)(21 + seed)), $"{look} switch{arms.Length} s{seed} [{string.Join(" ", arms)}]", _ => true);
                }
                // wall plates, rock holes, outlets and wall plugs: each face, through and dead-ending, corners, two arrival sides
                foreach (Cell d in Dirs)
                    foreach (bool terminal in new[] { false, true })
                        foreach (bool corner in new[] { false, true })
                            foreach (int lateral in new[] { -2, 1 })
                                foreach (BlockKind kind in new[] { BlockKind.Wall, BlockKind.Rock })
                                {
                                    if (kind == BlockKind.Rock && corner) continue;
                                    Take(CordEndKindChecks.WallScene(d, terminal, corner, lateral, kind), Opt(look, (ulong)(31 + scenes)),
                                         $"{look} wall[{d} {(terminal ? "ends-in" : "through")}{(corner ? " corner" : "")} lat{lateral} {kind}]", _ => true);
                                }
                Take(CordEndKindChecks.DeviceStubScene(), Opt(look, 41), $"{look} device stub", _ => true);
                foreach (BlockKind kind in new[] { BlockKind.Wall, BlockKind.Rock })
                    foreach (bool lv in new[] { true, false })
                        Take(Station12(kind), Opt(look, 51), $"{look} station12 {kind} {(lv ? "live" : "dead")}", _ => lv);
                foreach (Cell d in new[] { new Cell(0, -1), new Cell(0, 1) })
                    foreach (int len in new[] { 1, 2, 3 })
                        foreach (bool bend in new[] { false, true })
                            Take(LiveStubScene(d, len, bend), Opt(look, (ulong)(61 + len)), $"{look} live stub {d} len{len}{(bend ? " bend" : "")}", _ => true);
            }

            string[] kinds = { "box X", "box T", "switch", "plug", "strip plug", "strip lead", "wall plate", "rock hole", "wall plug" };
            string[] missing = kinds.Where(k => !all.ByKind.TryGetValue(k, out int[] a) || a[1] == 0).ToArray();
            Console.WriteLine($"  stub joins: {scenes} scenes; {all.Summary()}");
            Console.WriteLine($"  stub joins: live ends {live.Tails} tails x frames {live.Frames}: {live.OffSlope} turn at the join, {live.Pinched} pinched, {live.Jumped} jump; worst {live.WorstDeg:0} deg, min radius {(live.Tails > 0 ? live.MinR : 0):0.000}");
            foreach (var grp in all.Bad.GroupBy(x => kinds.Concat(new[] { "wall outlet" }).OrderByDescending(k => k.Length).FirstOrDefault(k => x.Contains(" " + k + "@")) ?? "?"))
                foreach (string x in grp.Take(3)) Console.WriteLine("  stub joins refused: " + x);
            if (Environment.GetEnvironmentVariable("GSS_JOINS_DEBUG") == "1")
                foreach (string look in new[] { "Modern", "Industrial" })
                {
                    CordWorld cw = LiveStubScene(new Cell(0, -1), 3, false);
                    List<LaidPiece> cps = Build(cw, Opt(look, 64), _ => true, out _);
                    foreach (LaidPiece p in cps)
                        foreach (CordStrand s in p.Strands.Where(x => x.WhipA > 0 || x.WhipB > 0))
                        {
                            var pts = (s.WhipA > 0 ? s.Pts : Enumerable.Reverse(s.Pts)).Select(q => $"({q.X:0.00},{q.Z:0.00})");
                            Console.WriteLine($"  DEBUG {look} {p.EndA}|{p.EndB} whip {s.WhipA}/{s.WhipB} of {s.Pts.Count} lay {s.Lay}: " + string.Join(" ", pts));
                        }
                }
            {
                CordWorld dw = CordEndKindChecks.DeviceStubScene();
                List<LaidPiece> dps = Build(dw, Opt("Industrial", 41), _ => true, out CordGraph dg);
                Console.WriteLine("  stub joins: device stub scene nodes " + string.Join(" ", dg.Nodes.Values.Select(n => $"{n.Type}@{n.Cell}")) + " | decals " + string.Join(" ", dps.SelectMany(p => p.Decals).Select(d => $"{d.Kind}/{d.Scale:0.00}")));
            }
            foreach (string b in live.Bad.Take(6)) Console.WriteLine("  live end refused: " + b);
            foreach (string b in ends.Bad.Where(x => x.Contains("inside the wall or rock")).Take(4)) Console.WriteLine("  dead end refused: " + b);

            Check(missing.Length == 0, $"coverage: every stubbed piece is met by a cord in the sweep (missing: {string.Join(", ", missing)})");
            Check(all.Taken >= 500 && all.OffLine == 0 && all.OffSlope == 0,
                  $"position AND slope: {all.Taken} cords at stubs over {scenes} scenes, {all.OffLine} off the stub's line, {all.OffSlope} off its slope (worst {all.WorstPos:0.00} cell, {all.WorstDeg:0} deg)");
            Check(all.Empty == 0, $"no bare stub: {all.Empty} stubs drawn with no cord while their piece has one");
            Check(live.Tails >= 20 && live.OffSlope == 0 && live.Pinched == 0 && live.Jumped == 0,
                  $"live end continues its cord: {live.Tails} tails, {live.OffSlope} turning at the join, {live.Pinched} pinched under radius {StubJoins.MinBendR}, {live.Jumped} leaving the cord");
            Check(wallDeadEnds >= 40 && ends.WallTerminalsLoose == 0 && ends.None == 0,
                  $"wall and rock dead ends: {wallDeadEnds} runs ending inside a wall or rock, {ends.WallTerminalsLoose} drawn with a loose or sparking end, {ends.None} drawn as nothing");

            // ---- the guard can fail: a cord kinked 40 deg at a plug's boot, a box arm stripped of its cord, a pinched live tail
            if (plantPs != null)
            {
                List<LaidPiece> Copy() => plantPs.Select(p => new LaidPiece { Key = p.Key, EndA = p.EndA, EndB = p.EndB, Owner = p.Owner, Decals = new List<CordDecal>(p.Decals), Ends = new List<CordEnd>(p.Ends),
                    Strands = p.Strands.Select(s => new CordStrand { Pts = new List<V2>(s.Pts), WhipA = s.WhipA, WhipB = s.WhipB, OverFace = s.OverFace, Lifted = s.Lifted }).ToList() }).ToList();
                StubJoins.JoinRead clean = StubJoins.Joins(plantW, plantPs, plantOpt, "plant control");
                // kink: rotate the far side of every strand about the point nearest a plug's boot by 40 deg
                List<LaidPiece> kinked = Copy();
                List<StubArt.Stub> plugs = StubArt.Of(plantW, kinked, plantOpt).Where(s => s.Kind == "plug").ToList();
                int bent = 0;
                foreach (LaidPiece p in kinked)
                    foreach (CordStrand s in p.Strands)
                        foreach (StubArt.Stub st in plugs)
                        {
                            int i = Enumerable.Range(0, s.Pts.Count).OrderBy(k => V2.Dist(s.Pts[k], st.T)).First();
                            if (V2.Dist(s.Pts[i], st.T) > 0.05) continue;
                            bool tailIsStart = i > s.Pts.Count / 2;
                            V2 pv = s.Pts[i];
                            for (int k = 0; k < s.Pts.Count; k++)
                                if (tailIsStart ? k < i : k > i) s.Pts[k] = pv + CordEndAudit.Rot(s.Pts[k] - pv, 40 * Math.PI / 180);
                            bent++;
                        }
                StubJoins.JoinRead kr = StubJoins.Joins(plantW, kinked, plantOpt, "planted kink");
                // bare arm: drop every strand that ends at a box's centre
                List<LaidPiece> stripped = Copy();
                List<StubArt.Stub> arms = StubArt.Of(plantW, stripped, plantOpt).Where(s => s.Kind == "box X").ToList();
                StubArt.Stub arm0 = arms.FirstOrDefault();
                CordStrand cut = arm0 == null ? null : stripped.SelectMany(p => p.Strands).FirstOrDefault(s => s.Pts.Any(q => V2.Dist(q, arm0.T) < CordEndAudit.PosMax));
                LaidPiece host = cut == null ? null : stripped.First(p => p.Strands.Contains(cut));
                host?.Strands.Remove(cut);
                StubJoins.JoinRead er = StubJoins.Joins(plantW, stripped, plantOpt, "planted bare arm");
                // pinch: a live tail grafted on at a right angle
                var hair = new List<LaidPiece> { new LaidPiece { Key = "pinch", Decals = new List<CordDecal>(), Ends = new List<CordEnd>(), Strands = new List<CordStrand> {
                    new CordStrand { Pts = Enumerable.Range(0, 30).Select(k => new V2(k * 0.04, 0)).Concat(Enumerable.Range(1, 24).Select(k => new V2(1.16, k * 0.04))).ToList(), WhipB = 24 } } } };
                StubJoins.LiveRead pr = StubJoins.LiveEnds(hair, "planted pinch");
                Check(bent >= 1 && kr.OffSlope + kr.OffLine > clean.OffSlope + clean.OffLine && host != null && er.Empty > clean.Empty && pr.Pinched >= 1,
                      $"can fail: {bent} cords kinked 40 deg at a plug boot are caught ({clean.OffSlope + clean.OffLine} -> {kr.OffSlope + kr.OffLine}), a box arm stripped of its cord is caught ({clean.Empty} -> {er.Empty}), a tail grafted at a right angle is caught (pinch {pr.Pinched})");
            }
            else Check(false, "can fail: no scene with a plug and a + box to plant on");
        }
    }
}
