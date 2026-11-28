// RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND (owner by card 2026-11-28: "connect a hose to the port the first time
// and just have additional hoses connect "behind" it as per the trick we've used before"): offline halves of the drawn-port
// rule (Hose/TankDrawnPort.cs) on the six v4 tank pictures. The port positions come from the generated table
// (Machinery/TankDrawnPortTable.cs, measured from the installed art by FlowWorks/selftest_tank_art_edges.py).
// NOT proven here: liquid moving through each line, and the coupling drawn on the spigot in game (live scene
// FLOWWORKS_TANK_PORT_FIRST_HOSE_THEN_BEHIND).
using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks.Hose;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.Shared.Slack;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class TankDrawnPortChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static readonly string[] Defs = { "RM_LiquidTankTall", "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall" };
        private static readonly string[] Looks = { "Industrial", "Futuristic" };
        private const int Bx = 20, Bz = 20, Bw = 2, Bh = 2;

        /// <summary>The drawn port of this picture, straight from the generated art table (the expectation), or false.</summary>
        private static bool TableRow(string def, string look, out double along, out double inset)
        {
            along = inset = 0;
            for (int i = 0; i < TankDrawnPortTable.Defs.Length; i++)
                if (TankDrawnPortTable.Defs[i] == def && TankDrawnPortTable.Looks[i] == look && TankDrawnPortTable.Side[i] == 0)
                {
                    along = TankDrawnPortTable.Along[i];
                    inset = TankDrawnPortTable.Inset[i];
                    return true;
                }
            return false;
        }

        /// <summary>A hose end on the tank's south (step +z into it) couples to the tank by the shipped connection rule.</summary>
        private static bool Couples(TankPortEnd e)
        {
            var cands = new List<HosePortCandidate> { new HosePortCandidate(Bx, Bz, Bw, Bh, HosePortKind.Tank) };
            return HosePortRule.Pick(new Cell(e.X, e.Z), cands, out Cell side) == 0 && side.X == e.Sx && side.Z == e.Sz;
        }

        private static string P(V2 v) => "(" + v.X.ToString("0.000") + "," + v.Z.ToString("0.000") + ")";

        public static void Run(Action<string, Action> Case)
        {
            Case("TankDrawnPort_first_hose_at_each_picture_port", () =>
            {
                int withPort = 0;
                foreach (string def in Defs)
                    foreach (string look in Looks)
                        foreach (int lane in new[] { 0, 1 })
                        {
                            var ends = new List<TankPortEnd> { new TankPortEnd(7, Bx + lane, Bz - 1, 0, 1) };
                            V2 at = TankDrawnPort.PortOf(def, look, Bx, Bz, Bw, Bh, ends, 0, out bool atDrawn);
                            if (TableRow(def, look, out double along, out double inset))
                            {
                                if (lane == 0) withPort++;
                                Assert(atDrawn, $"{def} {look}: the first hose (south lane {lane}) is not on the drawn port");
                                double iz = Math.Min(inset, TankDrawnPort.MaxInset);   // a bore set higher: its lower lip
                                Assert(Math.Abs(at.X - (Bx + along)) < 1e-9 && Math.Abs(at.Z - (Bz + iz)) < 1e-9,
                                    $"{def} {look}: the first hose couples at {P(at)}, the drawn port is ({Bx + along:0.000},{Bz + iz:0.000})");
                            }
                            else
                            {
                                // the two tall v4 pictures draw no hose port: every hose stays behind (under-coupler), as before
                                Assert(!atDrawn, $"{def} {look}: no port is drawn, yet a hose is put on one");
                                bool moved = TankPortGeometry.HosePort(def, look, Bx, Bz, Bw, Bh, Bx + lane, Bz - 1, 0, 1, out V2 old);
                                V2 mid = new V2(Bx + lane + 0.5, Bz);
                                Assert(Math.Abs(at.X - (moved ? old.X : mid.X)) < 1e-9 && Math.Abs(at.Z - (moved ? old.Z : mid.Z)) < 1e-9,
                                    $"{def} {look}: with no drawn port the hose must keep its lane port, got {P(at)}");
                            }
                        }
                Assert(withPort == 4, $"the four v4 cargo / extra-tall pictures each draw one port in the art table, found {withPort}");
            });

            // live run 2 on ArchSmall (2026-11-28): on the Industrial cargo tank (bore 0.573 cell inside the footprint) each hose
            // that took the spigot was reeled in the next tick: its lay ends half a cell short of the port point (HoseMath's
            // port - axis x 0.5), which fell inside the tank, a square no lay may end on, so the 250-tick recheck replanned it
            // away. Every drawn port must leave the lay's end outside the footprint.
            Case("TankDrawnPort_lay_end_stays_outside_the_tank", () =>
            {
                for (int k = 0; k < TankDrawnPortTable.Defs.Length; k++)
                {
                    string def = TankDrawnPortTable.Defs[k], look = TankDrawnPortTable.Looks[k];
                    Assert(TankDrawnPort.PortPoint(def, look, Bx, Bz, Bw, Bh, out double px, out double pz, out int ax, out int az),
                        $"{def} {look}: no port point");
                    double ex = px - ax * 0.5, ez = pz - az * 0.5;
                    bool inside = ex > Bx && ex < Bx + Bw && ez > Bz && ez < Bz + Bh;
                    Assert(!inside, $"{def} {look}: the lay would end at ({ex:0.000},{ez:0.000}), inside the tank's footprint");
                }
            });

            Case("TankDrawnPort_second_and_third_hose_behind_all_coupled", () =>
            {
                foreach (string def in new[] { "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall" })
                    foreach (string look in Looks)
                    {
                        Assert(TableRow(def, look, out double along, out double inset), $"{def} {look}: no drawn port in the table");
                        V2 drawn = new V2(Bx + along, Bz + Math.Min(inset, TankDrawnPort.MaxInset));
                        // laid in the order: lane 0 south (id 5), lane 1 south (id 9), west lane 0 (id 7)
                        var ends = new List<TankPortEnd>
                        {
                            new TankPortEnd(5, Bx, Bz - 1, 0, 1), new TankPortEnd(9, Bx + 1, Bz - 1, 0, 1), new TankPortEnd(7, Bx - 1, Bz, 1, 0),
                        };
                        Assert(TankDrawnPort.Holder(def, look, Bx, Bz, Bw, Bh, ends) == 0, $"{def} {look}: the first hose (id 5) must hold the port");
                        for (int i = 0; i < ends.Count; i++)
                        {
                            V2 at = TankDrawnPort.PortOf(def, look, Bx, Bz, Bw, Bh, ends, i, out bool atDrawn);
                            Assert(Couples(ends[i]), $"{def} {look}: hose id {ends[i].Id} is not coupled to the tank");
                            if (i == 0)
                            {
                                Assert(atDrawn && V2.Dist(at, drawn) < 1e-9, $"{def} {look}: the first hose is at {P(at)}, not the port {P(drawn)}");
                                continue;
                            }
                            Assert(!atDrawn, $"{def} {look}: hose id {ends[i].Id} is drawn on the port too (it must go behind the first)");
                            Assert(V2.Dist(at, drawn) > 0.2, $"{def} {look}: hose id {ends[i].Id} couples at {P(at)}, on top of the first hose's port");
                            // behind = its own lane port on the footprint edge, where the under-coupler runs on beneath the tank
                            bool moved = TankPortGeometry.HosePort(def, look, Bx, Bz, Bw, Bh, ends[i].X, ends[i].Z, ends[i].Sx, ends[i].Sz, out V2 lanePort);
                            V2 mid = new V2(ends[i].X + 0.5 + ends[i].Sx * 0.5, ends[i].Z + 0.5 + ends[i].Sz * 0.5);
                            Assert(V2.Dist(at, moved ? lanePort : mid) < 1e-9, $"{def} {look}: hose id {ends[i].Id} is not on its lane port behind, got {P(at)}");
                        }
                    }
            });

            Case("TankDrawnPort_pipe_and_hose_both_coupled", () =>
            {
                foreach (string def in new[] { "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall" })
                    foreach (string look in Looks)
                    {
                        Assert(TableRow(def, look, out double along, out double inset), $"{def} {look}: no drawn port in the table");
                        // the pipe was built first (lower id) in front of the port; a hose came later on the other lane
                        var ends = new List<TankPortEnd> { new TankPortEnd(1, Bx, Bz - 1, 0, 1, pipe: true), new TankPortEnd(8, Bx + 1, Bz - 1, 0, 1) };
                        Assert(TankDrawnPort.Holder(def, look, Bx, Bz, Bw, Bh, ends) == 1,
                            $"{def} {look}: the hose must take the spigot (a pipe runs on cell centres and joins the outline behind it)");
                        V2 h = TankDrawnPort.PortOf(def, look, Bx, Bz, Bw, Bh, ends, 1, out bool hAt);
                        Assert(hAt && V2.Dist(h, new V2(Bx + along, Bz + Math.Min(inset, TankDrawnPort.MaxInset))) < 1e-9, $"{def} {look}: the hose is at {P(h)}, not the port");
                        TankDrawnPort.PortOf(def, look, Bx, Bz, Bw, Bh, ends, 0, out bool pAt);
                        Assert(!pAt, $"{def} {look}: the pipe is put on the hose spigot");
                        Assert(Couples(ends[0]) && Couples(ends[1]), $"{def} {look}: the pipe or the hose is not coupled");
                        // the pipe's own joint is unchanged: its flange still sits on the drawn outline of its lane
                        Assert(TankArtEdges.TryInset(def, look, 0, 1, 0, out _), $"{def} {look}: the pipe lane lost its measured outline");
                    }
            });

            Case("TankDrawnPort_next_hose_takes_port_when_first_leaves", () =>
            {
                foreach (string def in new[] { "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall" })
                    foreach (string look in Looks)
                    {
                        var ends = new List<TankPortEnd>
                        {
                            new TankPortEnd(5, Bx, Bz - 1, 0, 1), new TankPortEnd(9, Bx + 1, Bz - 1, 0, 1), new TankPortEnd(7, Bx - 1, Bz, 1, 0),
                        };
                        Assert(TankDrawnPort.Holder(def, look, Bx, Bz, Bw, Bh, ends) == 0, $"{def} {look}: id 5 must hold the port first");
                        ends.RemoveAt(0);   // the first hose is wound in
                        int h = TankDrawnPort.Holder(def, look, Bx, Bz, Bw, Bh, ends);
                        Assert(h >= 0 && ends[h].Id == 9, $"{def} {look}: after id 5 leaves, the next hose in front of the port (id 9) must take it, got {(h < 0 ? "none" : ends[h].Id.ToString())}");
                        TankDrawnPort.PortOf(def, look, Bx, Bz, Bw, Bh, ends, h, out bool at9);
                        Assert(at9, $"{def} {look}: id 9 holds the port but is not drawn on it");
                        // a hose on another side never takes the spigot: it cannot reach it without crossing the tank
                        ends.RemoveAt(0);
                        Assert(TankDrawnPort.Holder(def, look, Bx, Bz, Bw, Bh, ends) == -1, $"{def} {look}: the west hose took the south spigot");
                    }
            });
        }
    }
}
