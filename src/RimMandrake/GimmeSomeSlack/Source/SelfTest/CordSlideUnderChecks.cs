// CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT (owner walk 2026-10-23, screenshot 20261023070639_1: a cord from a junction ran straight
// up into a pump's SOUTH pipe flange): "the electrical plug is shown going into a pipe slot. Weird. It should favor diagonal
// approaches sliding underneath, to avoid confusion."
//   flange   a cord into a 4-flange pump (ports at every edge midpoint) never meets the footprint at a cell-edge midpoint
//   diagonal the cord's last run outside the footprint comes in at a diagonal (30-60 degrees off the side's normal)
//   under    the cord ends at the footprint centroid, drawn at Conduits altitude, below the Building layer
//   can fail SlideUnder off brings back the straight, edge-midpoint plug (the screenshot)
// RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE (owner walk of FlowWorks 2026-11-29, pasted_image_10: a cord
// straight up into a pump's south flange again): "The electric cables need to go into pipe devices like pumps that take pipe
// connections in all directions from diagonals". A device that declares CordEntryMode.Corners (the cord-entry contract):
//   corner   a lead from a conduit beside it meets the footprint at a cell corner, clear of every port midpoint, on a diagonal
//   under    a conduit run that goes on UNDER it (the walk's case) draws no device stub on a face midpoint: it enters at a
//            corner like a lead, at a diagonal
//   default  a device with no declaration keeps the slide point (the checks above, and SideKept below)
//   inside   (owner, walk of 0.3.0 station 47, 2026-12-01: "the cable is NOT handled right. The one thing that was requested
//            shows NO change at all") past the corner the cord goes on along the DIAGONAL to the device's middle, between two
//            pipe arms. The first fix stopped reading at the footprint's edge: the cord crossed at the corner, then ran along
//            the cell's edge to the port midpoint and in along that port's arm, so on screen it still ended at a pipe flange.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class CordSlideUnderChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "slideunder: " + msg);

        /// <summary>Vanilla AltitudeLayer.Building (RimSage, Verse/AltitudeLayer.cs, 1.6).</summary>
        private const int LayerBuilding = 15;

        private static double RectD(MachineInfo m, V2 v) =>
            Math.Max(Math.Max(m.X0 - v.X, v.X - (m.X0 + m.W)), Math.Max(m.Z0 - v.Z, v.Z - (m.Z0 + m.H)));

        /// <summary>Every cell-edge midpoint on a footprint's perimeter: where a pipe or hose port's flange sits.</summary>
        private static List<V2> PortMidpoints(MachineInfo m)
        {
            var o = new List<V2>();
            for (int i = 0; i < m.W; i++) { o.Add(new V2(m.X0 + i + 0.5, m.Z0)); o.Add(new V2(m.X0 + i + 0.5, m.Z0 + m.H)); }
            for (int j = 0; j < m.H; j++) { o.Add(new V2(m.X0, m.Z0 + j + 0.5)); o.Add(new V2(m.X0 + m.W, m.Z0 + j + 0.5)); }
            return o;
        }

        /// <summary>A battery feeding a pump through a straight conduit run that meets the pump from side d (0 S, 1 N, 2 W, 3 E).</summary>
        private static CordWorld Scene(int side, int w, int h, out MachineInfo pump)
        {
            var wd = new CordWorld(24, 24);
            pump = new MachineInfo { Id = "pump", Kind = MachineKind.Consumer, X0 = 10, Z0 = 10, W = w, H = h };
            for (int x = 10; x < 10 + w; x++) for (int z = 10; z < 10 + h; z++) wd.SetBlocked(new Cell(x, z), BlockKind.Device);
            Cell step = side == 0 ? new Cell(0, -1) : side == 1 ? new Cell(0, 1) : side == 2 ? new Cell(-1, 0) : new Cell(1, 0);
            Cell hook = side == 0 ? new Cell(10, 9) : side == 1 ? new Cell(10, 10 + h) : side == 2 ? new Cell(9, 10) : new Cell(10 + w, 10);
            Cell c = hook;
            for (int k = 0; k < 6; k++) { wd.SetConduit(c); c = c + step; }
            Cell batCell = c;
            wd.SetBlocked(batCell, BlockKind.Device);
            wd.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = batCell.X, Z0 = batCell.Z, Hookups = new List<Cell> { new Cell(c.X - step.X, c.Z - step.Z) } });
            pump.Hookups.Add(hook);
            wd.Machines.Add(pump);
            return wd;
        }

        /// <summary>For each strand end inside the pump: the last vertex outside the footprint, the run before it, the end.</summary>
        private static void Ends(List<LaidPiece> ps, MachineInfo m, Action<V2, V2, V2, string> each)
        {
            foreach (CordStrand s in ps.SelectMany(p => p.Strands).Where(s => !s.OverFace))
            {
                List<V2> q = new List<V2>(s.Pts);
                if (RectD(m, q[q.Count - 1]) > 0) q.Reverse();
                if (RectD(m, q[q.Count - 1]) > 0) continue;
                int i = q.Count - 1;
                while (i > 0 && RectD(m, q[i]) <= 0) i--;
                // the run outside: back along the strand ~0.12 cell from the last outside vertex
                int j = i;
                double run = 0;
                while (j > 0 && run < 0.12) { run += V2.Dist(q[j], q[j - 1]); j--; }
                each(q[i], q[i] - q[j], q[q.Count - 1], s.Lay);
            }
        }

        public static void Run()
        {
            int ends = 0, onFlange = 0, square = 0, offCentre = 0, onFlangeOld = 0;
            var msg = new List<string>();
            foreach (var size in new[] { (1, 1), (2, 2), (3, 1), (1, 2) })
                for (int side = 0; side < 4; side++)
                {
                    CordWorld w = Scene(side, size.Item1, size.Item2, out MachineInfo pump);
                    var ports = PortMidpoints(pump);
                    V2 nrm = side == 0 ? new V2(0, 1) : side == 1 ? new V2(0, -1) : side == 2 ? new V2(1, 0) : new V2(-1, 0);
                    Ends(new CordBuilder().Build(w, new BuildOptions(), c => true), pump, (last, run, end, lay) =>
                    {
                        ends++;
                        double gap = ports.Min(p => V2.Dist(p, last));
                        if (gap < 0.2) { onFlange++; msg.Add($"{size} side {side}: crosses at {last}, {gap:0.00} from a port midpoint"); }
                        double cos = (run.X * nrm.X + run.Z * nrm.Z) / Math.Max(1e-9, run.Len);
                        double ang = Math.Acos(Math.Max(-1, Math.Min(1, cos))) * 180 / Math.PI;
                        if (ang < 30 || ang > 60) { square++; msg.Add($"{size} side {side}: approach {ang:0} deg off the normal (lay {lay})"); }
                        if (V2.Dist(end, CordBuilder.Centroid(pump)) > 1e-6) offCentre++;
                    });
                    Ends(new CordBuilder().Build(Scene(side, size.Item1, size.Item2, out MachineInfo p2), new BuildOptions { SlideUnder = false }, c => true), p2,
                         (last, run, end, lay) => { if (PortMidpoints(p2).Min(p => V2.Dist(p, last)) < 0.2) onFlangeOld++; });
                }
            Check(ends >= 16 && onFlange == 0, $"flange: {onFlange}/{ends} cords meet the footprint on a port midpoint" + (msg.Count > 0 ? ": " + string.Join("; ", msg.Take(6)) : ""));
            Check(ends >= 16 && square == 0, $"diagonal: {square}/{ends} cords come in square, not diagonal" + (square > 0 ? ": " + string.Join("; ", msg.Where(x => x.Contains("approach")).Take(6)) : ""));
            Check(offCentre == 0 && DrawOrder.LayerConduits < LayerBuilding, $"under: {offCentre}/{ends} cords end off the centroid; cord layer {DrawOrder.LayerConduits} vs Building {LayerBuilding}");
            Check(onFlangeOld >= 8, $"can fail: SlideUnder off plugs {onFlangeOld} cords into a port midpoint (screenshot 20261023070639_1)");
            Console.WriteLine($"  slideunder: {ends} pump ends, {onFlange} on a flange, {square} square; old rule {onFlangeOld} on a flange");
            RunCorners();
        }

        /// <summary>Distance from v to the nearest lattice corner on the footprint's perimeter.</summary>
        private static double CornerGap(MachineInfo m, V2 v)
        {
            double best = double.MaxValue;
            for (int i = 0; i <= m.W; i++)
                for (int j = 0; j <= m.H; j++)
                    if (i == 0 || j == 0 || i == m.W || j == m.H) best = Math.Min(best, V2.Dist(v, new V2(m.X0 + i, m.Z0 + j)));
            return best;
        }

        /// <summary>How deep a pipe port's arm reaches in from its cell-edge midpoint, and how near a cord may come to it, cells.</summary>
        private const double ArmDepth = 0.3, ArmGap = 0.1;

        private static bool Clip(V2 a, V2 b, V2 lower, V2 upper, out double enter, out double exit)
        {
            double start = 0, end = 1;
            bool Axis(double origin, double delta, double min, double max)
            {
                if (delta == 0) return origin >= min && origin <= max;
                double lo = (min - origin) / delta, hi = (max - origin) / delta;
                start = Math.Max(start, Math.Min(lo, hi));
                end = Math.Min(end, Math.Max(lo, hi));
                return start <= end;
            }
            bool hit = Axis(a.X, b.X - a.X, lower.X, upper.X) && Axis(a.Z, b.Z - a.Z, lower.Z, upper.Z);
            enter = start;
            exit = end;
            return hit;
        }

        private static double PointSegment(V2 p, V2 a, V2 b)
        {
            V2 delta = b - a;
            double lengthSquared = delta.X * delta.X + delta.Z * delta.Z;
            if (lengthSquared == 0) return V2.Dist(p, a);
            V2 offset = p - a;
            double t = Math.Clamp((offset.X * delta.X + offset.Z * delta.Z) / lengthSquared, 0, 1);
            return V2.Dist(p, a + delta * t);
        }

        private static double SegmentArmGap(V2 a, V2 b, V2 port, V2 armEnd)
        {
            V2 lower = new V2(Math.Min(port.X, armEnd.X), Math.Min(port.Z, armEnd.Z));
            V2 upper = new V2(Math.Max(port.X, armEnd.X), Math.Max(port.Z, armEnd.Z));
            if (Clip(a, b, lower, upper, out _, out _)) return 0;
            return Math.Min(Math.Min(PointSegment(a, port, armEnd), PointSegment(b, port, armEnd)),
                            Math.Min(PointSegment(port, a, b), PointSegment(armEnd, a, b)));
        }

        /// <summary>The least distance from the part of a cord INSIDE the footprint to a pipe arm (the ArmDepth cell in from each
        /// port midpoint), over every strand that ends inside m; the count of such strands; the worst strand's inside points.</summary>
        private static double ArmClearance(List<LaidPiece> ps, MachineInfo m, out int strands, out string worst)
        {
            double best = double.MaxValue;
            strands = 0; worst = "";
            foreach (CordStrand s in ps.SelectMany(p => p.Strands).Where(s => !s.OverFace))
            {
                List<V2> q = new List<V2>(s.Pts);
                if (RectD(m, q[q.Count - 1]) > 0) q.Reverse();
                if (RectD(m, q[q.Count - 1]) > 0) continue;
                strands++;
                int i = q.Count - 1;
                while (i > 0 && RectD(m, q[i]) <= 0) i--;
                double mine = double.MaxValue;
                var lower = new V2(m.X0, m.Z0);
                var upper = new V2(m.X0 + m.W, m.Z0 + m.H);
                var ports = PortMidpoints(m);
                for (int k = 1; k < q.Count; k++)
                {
                    V2 start = q[k - 1], end = q[k], delta = end - start;
                    if (!Clip(start, end, lower, upper, out double enter, out double exit)) continue;
                    V2 a = start + delta * enter, b = start + delta * exit;
                    foreach (V2 port in ports)
                    {
                        V2 inward = port.X == m.X0 ? new V2(1, 0) : port.X == m.X0 + m.W ? new V2(-1, 0) :
                                    port.Z == m.Z0 ? new V2(0, 1) : new V2(0, -1);
                        mine = Math.Min(mine, SegmentArmGap(a, b, port, port + inward * ArmDepth));
                    }
                }
                if (mine < best)
                {
                    best = mine;
                    worst = string.Join(" ", q.GetRange(i, q.Count - i).Where((v, n) => n % 3 == 0).Select(v => $"({v.X:0.00},{v.Z:0.00})"));
                }
            }
            return best;
        }

        /// <summary>Station 47 of the walk of 0.3.0: a battery's conduit run along z 10 from x 4 to x 16 that goes on THROUGH under a
        /// 1x1 pump at (10,10) and out the other side (vanilla hooks the pump to the conduit under it).</summary>
        private static CordWorld ThroughScene(out MachineInfo pump)
        {
            var wd = new CordWorld(24, 24);
            for (int x = 4; x <= 16; x++) wd.SetConduit(new Cell(x, 10));
            wd.SetBlocked(new Cell(3, 10), BlockKind.Device);
            wd.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = 3, Z0 = 10, Hookups = new List<Cell> { new Cell(4, 10) } });
            pump = new MachineInfo { Id = "pump", Kind = MachineKind.Consumer, X0 = 10, Z0 = 10, W = 1, H = 1 };
            wd.SetBlocked(new Cell(10, 10), BlockKind.Device);
            pump.Hookups.Add(new Cell(10, 10));
            wd.Machines.Add(pump);
            return wd;
        }

        /// <summary>A battery's run along z 4 from x 2 to x 20 (it goes on past the junction), a branch of `len` cells north from
        /// x 11, a 1x1 pump on the branch's end (the live scene of cord_entry_pump_live.py).</summary>
        private static CordWorld TBranchScene(int len, out MachineInfo pump)
        {
            var wd = new CordWorld(24, 24);
            for (int x = 2; x <= 20; x++) wd.SetConduit(new Cell(x, 4));
            for (int k = 1; k <= len; k++) wd.SetConduit(new Cell(11, 4 + k));
            wd.SetBlocked(new Cell(1, 4), BlockKind.Device);
            wd.Machines.Add(new MachineInfo { Id = "bat", Kind = MachineKind.Battery, X0 = 1, Z0 = 4, Hookups = new List<Cell> { new Cell(2, 4) } });
            pump = new MachineInfo { Id = "pump", Kind = MachineKind.Consumer, X0 = 11, Z0 = 5 + len, W = 1, H = 1 };
            wd.SetBlocked(new Cell(11, 5 + len), BlockKind.Device);
            pump.Hookups.Add(new Cell(11, 4 + len));
            wd.Machines.Add(pump);
            return wd;
        }

        /// <summary>The walk's case: a battery's conduit runs up to the pump from side d and on under it (the pump's own cell is
        /// conduit too, hidden under the device, and is the pump's hookup, as vanilla connects a machine over a conduit).</summary>
        private static CordWorld UnderScene(int side, int w, int h, out MachineInfo pump)
        {
            CordWorld wd = Scene(side, w, h, out pump);
            Cell under = side == 0 ? new Cell(10, 10) : side == 1 ? new Cell(10, 10 + h - 1) : side == 2 ? new Cell(10, 10) : new Cell(10 + w - 1, 10);
            wd.SetConduit(under);
            pump.Hookups.Clear();
            pump.Hookups.Add(under);
            return wd;
        }

        private static void RunCorners()
        {
            const string Def = "Test_FourPortPump";
            Check(SegmentArmGap(new V2(10.35, 10.05), new V2(10.65, 10.05), new V2(10.5, 10), new V2(10.5, 10.3)) < ArmGap,
                "can fail: a cord segment crosses the south arm between two clear vertices");
            // live run 1 on Steve1, 2026-11-29: FlowWorks' pump is PassThroughOnly, so its cell read as open ground and the
            // conduit under it was drawn as a plain cord along the cell's centre line, through the west and east flanges, to a
            // junction under the pump. A cell under a corner-entry device is a Device block, walkable or not.
            Check(SnapshotBlock.Of(true, true, false, true, false, false, true, false) == BlockKind.Device,
                "corners: a walkable cell under a corner-entry device reads as a Device block (the conduit under it is hidden)");
            Check(SnapshotBlock.Of(true, true, false, true, false, false, false, false) == null,
                "corners: a walkable cell under an undeclared device stays open ground (as before the contract)");
            CordEntry.Clear();
            CordEntry.Declare(Def, CordEntryMode.Corners);
            try
            {
                foreach (bool under in new[] { false, true })
                {
                    int ends = 0, offCorner = 0, onPort = 0, square = 0, stubs = 0;
                    var msg = new List<string>();
                    foreach (var size in new[] { (1, 1), (2, 2), (3, 2) })
                        for (int side = 0; side < 4; side++)
                        {
                            MachineInfo pump;
                            CordWorld w = under ? UnderScene(side, size.Item1, size.Item2, out pump) : Scene(side, size.Item1, size.Item2, out pump);
                            pump.DefName = Def;
                            var ports = PortMidpoints(pump);
                            V2 nrm = side == 0 ? new V2(0, 1) : side == 1 ? new V2(0, -1) : side == 2 ? new V2(1, 0) : new V2(-1, 0);
                            CordGraph g = CordGraph.Reduce(w, 1, CordGraph.TangleMin, CordGraph.SpurMax, true, null);
                            stubs += g.Nodes.Values.Count(n => n.Type == NodeType.StubDevice && pump.Contains(n.Buried));
                            Ends(new CordBuilder().Build(w, new BuildOptions(), c => true), pump, (last, run, end, lay) =>
                            {
                                ends++;
                                double cg = CornerGap(pump, last), pg = ports.Min(p => V2.Dist(p, last));
                                if (cg > 0.2) { offCorner++; msg.Add($"{size} side {side}: crosses at {last}, {cg:0.00} from a corner"); }
                                if (pg < 0.35) { onPort++; msg.Add($"{size} side {side}: crosses {pg:0.00} from a port midpoint"); }
                                double cos = (run.X * nrm.X + run.Z * nrm.Z) / Math.Max(1e-9, run.Len);
                                double ang = Math.Acos(Math.Max(-1, Math.Min(1, cos))) * 180 / Math.PI;
                                if (ang < 30 || ang > 60) { square++; msg.Add($"{size} side {side}: approach {ang:0} deg off the normal (lay {lay})"); }
                            });
                        }
                    string tag = under ? "corners, run under" : "corners, lead beside";
                    Check(ends >= 12 && offCorner == 0 && onPort == 0, $"{tag}: {offCorner}/{ends} cords cross off a corner, {onPort} near a port" + (msg.Count > 0 ? ": " + string.Join("; ", msg.Take(6)) : ""));
                    Check(ends >= 12 && square == 0, $"{tag}: {square}/{ends} cords come in square, not diagonal");
                    Check(stubs == 0, $"{tag}: {stubs} device stubs on a face of a corner-entry device");
                    Console.WriteLine($"  slideunder {tag}: {ends} ends, {offCorner} off a corner, {onPort} near a port, {square} square, {stubs} stubs");
                }
                // the walk of 0.3.0 (station 47, cord_entry_pump_live.py on ArchBig, 2026-12-01): a pump fed by a ONE-cell branch off a
                // conduit run that goes on past the junction (a T) met the pump at its south port midpoint, 0.04 from the port
                {
                    int tEnds = 0, tBad = 0;
                    var tMsg = new List<string>();
                    foreach (int len in new[] { 1, 2, 3 })
                    {
                        CordWorld w = TBranchScene(len, out MachineInfo pump);
                        pump.DefName = Def;
                        var ports = PortMidpoints(pump);
                        Ends(new CordBuilder().Build(w, new BuildOptions(), c => true), pump, (last, run, end, lay) =>
                        {
                            tEnds++;
                            double cg = CornerGap(pump, last), pg = ports.Min(p => V2.Dist(p, last));
                            if (cg > 0.2 || pg < 0.35) { tBad++; tMsg.Add($"branch {len}: crosses at {last}, {cg:0.00} from a corner, {pg:0.00} from a port (lay {lay})"); }
                        });
                    }
                    Check(tEnds >= 3 && tBad == 0, $"corners, T branch: {tBad}/{tEnds} cords from a branch off a through run cross off a corner or near a port" + (tMsg.Count > 0 ? ": " + string.Join("; ", tMsg.Take(6)) : ""));
                    Console.WriteLine($"  slideunder corners, T branch: {tEnds} ends, {tBad} off a corner or near a port");
                }
                // inside (station 47 of the walk of 0.3.0, 2026-12-01, the owner's own look after the first fix): past the corner the
                // cord ran along the cell's edge to the port midpoint and in along the port's arm
                {
                    int n = 0, bad = 0;
                    var iMsg = new List<string>();
                    void Read(string tag, CordWorld w, MachineInfo pump)
                    {
                        pump.DefName = Def;
                        double gap = ArmClearance(new CordBuilder().Build(w, new BuildOptions(), c => true), pump, out int strands, out string worst);
                        n += strands;
                        if (strands == 0 || gap < ArmGap) { bad++; iMsg.Add($"{tag}: {strands} strands, {gap:0.00} from a pipe arm: {worst}"); }
                    }
                    { CordWorld w = ThroughScene(out MachineInfo pump); Read("through 1x1", w, pump); }
                    foreach (int len in new[] { 1, 2, 3 }) { CordWorld w = TBranchScene(len, out MachineInfo pump); Read("branch " + len, w, pump); }
                    foreach (bool under in new[] { false, true })
                        for (int side = 0; side < 4; side++)
                        {
                            MachineInfo pump;
                            CordWorld w = under ? UnderScene(side, 1, 1, out pump) : Scene(side, 1, 1, out pump);
                            Read((under ? "under" : "beside") + " 1x1 side " + side, w, pump);
                        }
                    Check(n >= 12 && bad == 0, $"corners, inside: {bad} of 12 scenes run a cord along a pipe arm inside the footprint (nearer than {ArmGap} cell)" + (iMsg.Count > 0 ? ": " + string.Join("; ", iMsg.Take(4)) : ""));
                    Console.WriteLine($"  slideunder corners, inside: {n} strands, {bad} scenes with a cord on a pipe arm");
                }
                // default: the same pump with no declaration keeps the slide point (0.18 into the cell), as before the contract
                int kept = 0, all = 0;
                foreach (int side in new[] { 0, 1, 2, 3 })
                {
                    CordWorld w = Scene(side, 1, 1, out MachineInfo p);
                    p.DefName = "Test_Undeclared";
                    Ends(new CordBuilder().Build(w, new BuildOptions(), c => true), p, (last, run, end, lay) => { all++; if (CornerGap(p, last) > 0.12) kept++; });
                }
                Check(all >= 4 && kept == all, $"default: {kept}/{all} cords into an undeclared pump keep the slide point off the corner");
            }
            finally { CordEntry.Clear(); }
        }
    }
}
