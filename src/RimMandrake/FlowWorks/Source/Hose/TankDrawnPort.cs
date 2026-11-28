// Verse-free (the SelfTest compiles this file). RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND.
using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.Shared.Slack;

namespace RimMandrake.FlowWorks.Hose
{
    /// <summary>One line coupled to a tank: its order key (the reel's thing id), its end cell and the unit step from that cell
    /// into the tank. A pipe is listed with <see cref="Pipe"/> true.</summary>
    public struct TankPortEnd
    {
        public int Id, X, Z, Sx, Sz;
        public bool Pipe;
        public TankPortEnd(int id, int x, int z, int sx, int sz, bool pipe = false) { Id = id; X = x; Z = z; Sx = sx; Sz = sz; Pipe = pipe; }
    }

    /// <summary>
    /// A tank picture that draws ONE hose port (the v4 cargo and extra-tall spigot, Machinery/TankDrawnPortTable.cs, measured
    /// from the art) while any number of hoses and pipes couple to the tank. Owner by card 2026-11-28: <i>"connect a hose to
    /// the port the first time and just have additional hoses connect "behind" it as per the trick we've used before."</i>
    /// The trick is the reel's (HoseJoints in HoseRelay.cs): a reel has one drawn fitting, its nozzle; the first hose in front
    /// of it couples ON it, drawn over it, and every other link runs in under the reel's body. Here:
    ///   * the HOLDER is the hose with the lowest reel id among the hoses whose end cell is in front of the port (on the port's
    ///     side, along that side). Lowest id = the pump's one-port-per-side order (RM_PumpPortMath.HoseMayTake). Its coupling
    ///     face sits on the spigot's bore and is drawn over the tank;
    ///   * every other hose couples where it did before (its lane port, TankPortGeometry.HosePort, or the shared edge's
    ///     midpoint), and its under-coupler runs on beneath the tank (RM_UnderCouplers, owner 2026-10-23): BEHIND;
    ///   * a pipe never takes the spigot: a pipe runs on cell centres, half a cell beside the spigot's axis, and joins the drawn
    ///     outline of its lane as before (TankArtEdges); it never blocks a hose from the spigot;
    ///   * a hose on another side never takes it: it cannot reach the spigot without crossing the tank;
    ///   * when the holder is wound in or moved, the next hose in front of the port takes it (the rule is re-read, no state).
    /// Coupling, and so the liquid network, is untouched: this decides only where each end is drawn.
    /// </summary>
    public static class TankDrawnPort
    {
        /// <summary>The picture's drawn port: side (0 south 1 north 2 west 3 east, the tank side that carries it), along (cells
        /// from the footprint minimum along that edge), inset (cells from the edge inward). False = this picture draws none.</summary>
        public static bool TryGet(string def, string look, out int side, out double along, out double inset)
        {
            side = -1; along = inset = 0;
            if (def == null || look == null) return false;
            for (int i = 0; i < TankDrawnPortTable.Defs.Length; i++)
            {
                if (TankDrawnPortTable.Defs[i] != def || TankDrawnPortTable.Looks[i] != look) continue;
                side = TankDrawnPortTable.Side[i];
                along = TankDrawnPortTable.Along[i];
                inset = TankDrawnPortTable.Inset[i];
                return true;
            }
            return false;
        }

        /// <summary>True when an end in cell (ex, ez), stepping (sx, sz) into the tank (footprint min (bx, bz), bw x bh), lies in
        /// front of the picture's drawn port: on the port's side, along that side.</summary>
        public static bool Faces(string def, string look, int bx, int bz, int bw, int bh, int ex, int ez, int sx, int sz)
        {
            if (!TryGet(def, look, out int side, out _, out _)) return false;
            switch (side)
            {
                case 0: return sx == 0 && sz == 1 && ez == bz - 1 && ex >= bx && ex < bx + bw;
                case 1: return sx == 0 && sz == -1 && ez == bz + bh && ex >= bx && ex < bx + bw;
                case 2: return sx == 1 && sz == 0 && ex == bx - 1 && ez >= bz && ez < bz + bh;
                case 3: return sx == -1 && sz == 0 && ex == bx + bw && ez >= bz && ez < bz + bh;
                default: return false;
            }
        }

        /// <summary>The index in <paramref name="ends"/> of the hose that holds the drawn port: the lowest id among the hoses (not
        /// pipes) in front of it. -1 = none (no drawn port, or no hose in front of it).</summary>
        public static int Holder(string def, string look, int bx, int bz, int bw, int bh, IList<TankPortEnd> ends)
        {
            int best = -1;
            if (ends == null) return best;
            for (int i = 0; i < ends.Count; i++)
            {
                TankPortEnd e = ends[i];
                if (e.Pipe || !Faces(def, look, bx, bz, bw, bh, e.X, e.Z, e.Sx, e.Sz)) continue;
                if (best < 0 || e.Id < ends[best].Id) best = i;
            }
            return best;
        }

        /// <summary>The deepest a coupling face may sit inside the footprint (cells). A hose's lay ends half a cell short of its
        /// port point (HoseMath: port - axis x 0.5) and must end outside the tank, a square no lay may end on; live run 2 on
        /// ArchSmall (2026-11-28): the Industrial cargo bore at 0.573 put the end 0.073 inside, the lay failed, and the
        /// 250-tick recheck reeled the hose in. 0.05 cell of clearance keeps the end off the edge itself.</summary>
        public const double MaxInset = 0.5 - 0.05;

        /// <summary>The drawn port's point (the bore's centre, map cells; no deeper than <see cref="MaxInset"/>, so on a bore set
        /// higher the coupling meets the spigot's lower lip) and the unit axis INTO the tank there.</summary>
        public static bool PortPoint(string def, string look, int bx, int bz, int bw, int bh, out double px, out double pz, out int ax, out int az)
        {
            px = pz = 0; ax = az = 0;
            if (!TryGet(def, look, out int side, out double along, out double inset)) return false;
            inset = Math.Min(inset, MaxInset);
            switch (side)
            {
                case 0: px = bx + along; pz = bz + inset; az = 1; return true;
                case 1: px = bx + along; pz = bz + bh - inset; az = -1; return true;
                case 2: px = bx + inset; pz = bz + along; ax = 1; return true;
                case 3: px = bx + bw - inset; pz = bz + along; ax = -1; return true;
                default: return false;
            }
        }

        /// <summary>Where end <paramref name="i"/>'s coupling face lies: the drawn port for its holder
        /// (<paramref name="atDrawn"/> true), else its lane port as before (TankPortGeometry.HosePort, or the shared edge's
        /// midpoint), behind.</summary>
        internal static V2 PortOf(string def, string look, int bx, int bz, int bw, int bh, IList<TankPortEnd> ends, int i, out bool atDrawn)
        {
            atDrawn = false;
            TankPortEnd e = ends[i];
            if (Holder(def, look, bx, bz, bw, bh, ends) == i && PortPoint(def, look, bx, bz, bw, bh, out double px, out double pz, out _, out _))
            {
                atDrawn = true;
                return new V2(px, pz);
            }
            if (TankPortGeometry.HosePort(def, look, bx, bz, bw, bh, e.X, e.Z, e.Sx, e.Sz, out V2 p)) return p;
            return new V2(e.X + 0.5 + e.Sx * 0.5, e.Z + 0.5 + e.Sz * 0.5);
        }
    }
}
