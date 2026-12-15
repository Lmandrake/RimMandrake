// Gimme Some Slack core: Verse-free (see CordMath.cs header).
// His walk of 2026-12-15 7:26 AM (ArchBig, station wall_lamps_four_looks): "There is no reason to be drawing power lines running to the
// wall-installed lamps. They have their own in-wall conduit to draw from. So those wires are unneeded and unwanted."
// A wall-mounted powered device (MachineInfo.HasHome: building.isAttachment) whose own wall cell holds a conduit of its power net is fed
// inside that wall: no cord is drawn to it, and so no plate. A wall device with no conduit in its wall keeps its cord, into the device.
// A cord that leaves a wall never does so at another wall device's spot (CordGraph.FaceFor reads FaceTaken), so no plate lies under a lamp.
// Checked by SelfTest/WallFeedChecks.cs (--wallfeed-only); RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULT_HE_SAW_7_25.
using System;
using System.Collections.Generic;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Core
{
    public static class WallFeed
    {
        /// <summary>Does the wall cell machine <paramref name="m"/> hangs on hold a conduit, inside that wall (or rock)?</summary>
        internal static bool HomeHoldsConduit(CordWorld w, MachineInfo m)
        {
            if (w == null || m == null || !m.HasHome) return false;
            var home = new Cell(m.HomeX, m.HomeZ);
            if (!w.IsConduit(home) || !w.IsBuried(home)) return false;
            BlockKind k = w.BuriedKind(home);
            return k == BlockKind.Wall || k == BlockKind.Rock;
        }

        /// <summary>A connector machine (adapter id "c...": a powered consumer, never a transmitter building or a ruin).</summary>
        internal static bool IsConnector(MachineInfo m) => m?.Id != null && m.Id.StartsWith("c", StringComparison.Ordinal);

        /// <summary>Takes the cords off every wall-mounted connector fed inside its own wall. Its in-wall hookups and its links to other
        /// machines go (the wall's conduit is its feed); a hookup on an open-floor conduit END beside it stays, since that end would
        /// otherwise lie loose and spark beside a lit lamp (HookupPick, GSS_CORD_SILENCE_PHANTOM_SPARK). The machine stays in the list
        /// with what is left, so FaceFor still sees where it hangs. <paramref name="homeOnOwnNet"/>: is the conduit in its wall on its
        /// own power net (null: yes; the game adapter reads the power grid). Returns how many machines lost a cord.</summary>
        internal static int Apply(CordWorld w, Func<MachineInfo, bool> homeOnOwnNet)
        {
            if (w == null) return 0;
            int n = 0;
            foreach (MachineInfo m in w.Machines)
            {
                if (!IsConnector(m) || !HomeHoldsConduit(w, m)) continue;
                if (homeOnOwnNet != null && !homeOnOwnNet(m)) continue;
                int before = m.Hookups.Count + m.MachineLinks.Count;
                m.Hookups.RemoveAll(h => w.IsBuried(h) || HookupPick.Degree(w, h) > 1);
                m.MachineLinks.Clear();
                if (m.Hookups.Count + m.MachineLinks.Count < before) n++;
            }
            return n;
        }

        /// <summary>Is the face of buried cell <paramref name="hid"/> toward open cell <paramref name="open"/> where a wall-mounted
        /// machine other than <paramref name="self"/> hangs? A cord brought out there would put its plate on that device's spot.</summary>
        internal static bool FaceTaken(IEnumerable<MachineInfo> machines, MachineInfo self, Cell open, Cell hid)
        {
            foreach (MachineInfo o in machines)
                if (o != self && o.HasHome && o.HomeX == hid.X && o.HomeZ == hid.Z && o.Contains(open)) return true;
            return false;
        }

        /// <summary>The census (his "a lamp never has a power plate drawn on its own spot"): every wall-entry decal (a wall plate, a rock
        /// hole, a wall outlet) drawn in the wall cell a wall-mounted machine hangs on, on that machine's face. Each line names the
        /// machine and the decal. Empty = none.</summary>
        internal static List<string> PlatesOnDevices(IEnumerable<MachineInfo> machines, IEnumerable<LaidPiece> pieces)
        {
            var bad = new List<string>();
            var homes = new List<MachineInfo>();
            foreach (MachineInfo m in machines) if (m.HasHome) homes.Add(m);
            if (homes.Count == 0) return bad;
            foreach (LaidPiece p in pieces)
                foreach (CordDecal d in p.Decals)
                {
                    if (d.Kind != DecalKind.StubWall && d.Kind != DecalKind.StubRock && d.Kind != DecalKind.WallOutlet) continue;
                    foreach (MachineInfo m in homes)
                    {
                        if (d.Pos.X < m.HomeX || d.Pos.X > m.HomeX + 1 || d.Pos.Z < m.HomeZ || d.Pos.Z > m.HomeZ + 1) continue;
                        // on the device's face: the decal's centre lies on the half of the wall cell toward the device
                        double cx = m.X0 + m.W / 2.0, cz = m.Z0 + m.H / 2.0, hx = m.HomeX + 0.5, hz = m.HomeZ + 0.5;
                        if ((d.Pos.X - hx) * (cx - hx) + (d.Pos.Z - hz) * (cz - hz) <= 0) continue;
                        bad.Add($"{d.Kind} at ({d.Pos.X:0.00},{d.Pos.Z:0.00}) on the spot of {m.Id} ({m.DefName}) hung on ({m.HomeX},{m.HomeZ})");
                    }
                }
            return bad;
        }
    }
}
