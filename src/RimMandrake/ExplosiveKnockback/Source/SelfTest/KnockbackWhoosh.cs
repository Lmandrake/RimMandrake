using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.ExplosiveKnockback;

// Offline tests of the air wave kernel (RM_KnockbackWhoosh.cs as shipped). Run by Program.Main.
internal static class KnockbackWhooshTests
{
    private sealed class Grid2 : IKbAir
    {
        public readonly HashSet<(int, int)> walls = new HashSet<(int, int)>();
        public readonly HashSet<(int, int)> doors = new HashSet<(int, int)>();
        public KbAirCell Air(int x, int z) => walls.Contains((x, z)) ? KbAirCell.Blocked : doors.Contains((x, z)) ? KbAirCell.Half : KbAirCell.Open;
    }

    private static KbWhooshCell Cell(int x, int z, float r = 0f) => new KbWhooshCell { x = x, z = z, charge = 1f, radius = r, kind = r > 0f ? KbWhooshKind.Blast : KbWhooshKind.Liquid };

    public static void Run(Action<string, bool, string> check)
    {
        // W-01 one cell makes no wave; two do not; three that touch do
        {
            var c = new KbWhoosh.Collector();
            c.Add(10, 10, 1f, 0f, KbWhooshKind.Liquid, 0);
            var b = c.Close(10, 1f, 24f);
            check("W-01a one lit cell: no wave", b == null, "");
            c.Add(20, 10, 1f, 0f, KbWhooshKind.Liquid, 20); c.Add(21, 10, 1f, 0f, KbWhooshKind.Liquid, 20);
            check("W-01b two lit cells: no wave", c.Close(30, 1f, 24f) == null, "");
            c.Add(30, 10, 1f, 0f, KbWhooshKind.Liquid, 40); c.Add(31, 10, 1f, 0f, KbWhooshKind.Liquid, 41); c.Add(32, 11, 1f, 0f, KbWhooshKind.Liquid, 42);
            check("W-01c three touching cells still catching: not yet", c.Close(44, 1f, 24f) == null, "");
            b = c.Close(48, 1f, 24f);
            check("W-01d three touching cells gone quiet: one wave", b != null && b.Count == 1 && b[0].fresh.Count == 3, b == null ? "none" : b.Count + " batches");
        }
        // W-02 cells that do not touch are separate; three scattered singles make no wave
        {
            var c = new KbWhoosh.Collector();
            c.Add(0, 0, 1f, 0f, KbWhooshKind.Liquid, 0); c.Add(5, 0, 1f, 0f, KbWhooshKind.Liquid, 0); c.Add(10, 0, 1f, 0f, KbWhooshKind.Liquid, 0);
            check("W-02 three cells apart: no wave", c.Close(10, 1f, 24f) == null, "");
        }
        // W-03 a long moat catching 1 cell every 2 ticks waves in runs, each run its own size (its own cells' charge)
        {
            var c = new KbWhoosh.Collector();
            var waves = new List<KbWhooshBatch>();
            for (int t = 0; t <= 200; t++)
            {
                if (t % 2 == 0 && t / 2 < 60) c.Add(t / 2, 5, 1f, 0f, KbWhooshKind.Liquid, t);
                var b = c.Close(t, 1f, 0f);
                if (b != null) waves.AddRange(b);
            }
            bool rising = waves.All(w => Math.Abs(w.charge - w.fresh.Count) < 0.01f);
            int cells = waves.Sum(w => w.fresh.Count);
            check("W-03 a 60-cell moat: several waves, every cell in exactly one, each wave as big as its own run", waves.Count >= 3 && cells == 60 && rising, waves.Count + " waves, " + cells + " cells, last Q " + (waves.Count > 0 ? waves[waves.Count - 1].charge : 0));
            check("W-03b the same cell lit again inside the memory is not a new cell", !c.Add(3, 5, 1f, 0f, KbWhooshKind.Liquid, 210), "");
        }
        // W-04 a slow front (one cell every 30 ticks) never waves
        {
            var c = new KbWhoosh.Collector();
            int n = 0;
            for (int t = 0; t <= 900; t++)
            {
                if (t % 30 == 0) c.Add(t / 30, 0, 1f, 0f, KbWhooshKind.Liquid, t);
                var b = c.Close(t, 1f, 24f);
                if (b != null) n += b.Count;
            }
            check("W-04 a slow front (a cell every 30 ticks): no wave", n == 0, n + " waves");
        }
        // W-05 blasts: one is a plain blast; three side by side 40 ticks apart are one event at the third; far ones never
        {
            var c = new KbWhoosh.Collector();
            int n = 0; KbWhooshBatch last = null;
            for (int t = 0; t <= 200; t++)
            {
                if (t == 0) c.Add(10, 10, KbWhoosh.BlastCharge(1.9f, 1f), 1.9f, KbWhooshKind.Blast, t);
                if (t == 40) c.Add(12, 10, KbWhoosh.BlastCharge(1.9f, 1f), 1.9f, KbWhooshKind.Blast, t);
                if (t == 80) c.Add(14, 10, KbWhoosh.BlastCharge(1.9f, 1f), 1.9f, KbWhooshKind.Blast, t);
                if (t == 60) c.Add(60, 60, KbWhoosh.BlastCharge(1.9f, 1f), 1.9f, KbWhooshKind.Blast, t);
                var b = c.Close(t, 1f, 24f);
                if (b != null) { n += b.Count; last = b[b.Count - 1]; if (t < 80) n += 100; }
            }
            check("W-05 three touching blasts in a chain: one wave, at the third; a lone and a far blast: none", n == 1 && last != null && last.fresh.Count == 3, n + " waves");
            var c2 = new KbWhoosh.Collector();
            int n2 = 0;
            for (int t = 0; t <= 400; t++)
            {
                if (t == 0 || t == 150 || t == 300) c2.Add(10, 10, 3f, 1.9f, KbWhooshKind.Blast, t);
                var b = c2.Close(t, 1f, 24f);
                if (b != null) n2 += b.Count;
            }
            check("W-05b three blasts on one spot 150 ticks apart: no wave", n2 == 0, n2 + " waves");
        }
        // W-06 reach grows with the root of the charge, is capped by the limit, never under the minimum; force too
        {
            check("W-06a reach", Math.Abs(KbWhoosh.Reach(16f, 0f) - 12f) < 1e-4 && KbWhoosh.Reach(1f, 0f) == KbWhoosh.MinReach && KbWhoosh.Reach(400f, 24f) == 24f
                && KbWhoosh.Reach(1e9f, 0f) == 60f, KbWhoosh.Reach(16f, 0f) + " " + KbWhoosh.Reach(1e9f, 0f));
            check("W-06b force", KbWhoosh.Force(0f, 1f) == 0.45f && KbWhoosh.Force(1e9f, 1f) == 1.5f && KbWhoosh.Force(25f, 2f) > 1.89f && KbWhoosh.Force(25f, 0f) == 0f, "");
        }
        // W-07 the flood: open ground reaches a ring; nearest source wins; distance is the air's path
        {
            var air = new Grid2();
            var hits = KbWhoosh.Flood(air, new List<KbWhooshCell> { Cell(0, 0), Cell(10, 0) }, 4f);
            var at = hits.ToDictionary(h => (h.x, h.z));
            bool ok = at[(0, 0)].dist == 0f && Math.Abs(at[(3, 0)].dist - 3f) < 1e-4 && at[(3, 0)].sx == 0 && at[(7, 0)].sx == 10 && !at.ContainsKey((5, 0))
                && Math.Abs(at[(2, 2)].dist - 2.828f) < 0.01f && !at.ContainsKey((0, 5));
            check("W-07 flood on open ground: path distances, nearest source, stops at the reach", ok, hits.Count + " cells");
        }
        // W-08 a wall shelters: the cell behind a long wall is unreached; round a short wall the path is longer; no corner cutting
        {
            var air = new Grid2();
            for (int z = -20; z <= 20; z++) air.walls.Add((2, z));
            var hits = KbWhoosh.Flood(air, new List<KbWhooshCell> { Cell(0, 0) }, 6f);
            check("W-08a behind a long wall: unreached; the wall cell itself: unreached", !hits.Any(h => h.x >= 2), "");
            var air2 = new Grid2();
            for (int z = -1; z <= 1; z++) air2.walls.Add((2, z));
            var at = KbWhoosh.Flood(air2, new List<KbWhooshCell> { Cell(0, 0) }, 8f).ToDictionary(h => (h.x, h.z));
            check("W-08b round a short wall: reached by a longer path", at.ContainsKey((3, 0)) && at[(3, 0)].dist > 5f, at.ContainsKey((3, 0)) ? at[(3, 0)].dist.ToString() : "unreached");
            var air3 = new Grid2();
            air3.walls.Add((1, 0)); air3.walls.Add((0, 1));
            var at3 = KbWhoosh.Flood(air3, new List<KbWhooshCell> { Cell(0, 0) }, 3f).ToDictionary(h => (h.x, h.z));
            check("W-08c no diagonal step past a wall corner", !at3.ContainsKey((1, 1)) || at3[(1, 1)].dist > 2f, "");
        }
        // W-13 the push runs along the air's path: round a wall's end it comes from the gap side, not through the wall
        {
            var air = new Grid2();
            for (int z = -20; z <= 3; z++) air.walls.Add((2, z));
            var at = KbWhoosh.Flood(air, new List<KbWhooshCell> { Cell(0, 0) }, 14f).ToDictionary(h => (h.x, h.z));
            bool ok = at.ContainsKey((4, 0)) && at[(4, 0)].az > 0 && at[(4, 0)].ax >= 3;
            var open = KbWhoosh.Flood(new Grid2(), new List<KbWhooshCell> { Cell(0, 0) }, 8f).ToDictionary(h => (h.x, h.z));
            ok &= open[(5, 0)].ax == 2 && open[(5, 0)].az == 0 && open[(1, 0)].ax == 0 && open[(0, 0)].ax == 0;
            check("W-13 push origin: a few steps back along the path (behind a wall: from the gap side, never through the wall)", ok,
                at.ContainsKey((4, 0)) ? at[(4, 0)].ax + "," + at[(4, 0)].az : "unreached");
        }
        // W-14 a square burned long ago catches again, and adds nothing to a later wave
        {
            var c = new KbWhoosh.Collector();
            for (int x = 0; x < 3; x++) c.Add(x, 0, 1f, 0f, KbWhooshKind.Liquid, 0);
            var b1 = c.Close(10, 1f, 24f);
            c.Close(10 + KbWhoosh.MemoryTicks + 5, 1f, 24f);
            bool again = true;
            for (int x = 0; x < 3; x++) again &= c.Add(x, 0, 1f, 0f, KbWhooshKind.Liquid, 2000);
            var b2 = c.Close(2010, 1f, 24f);
            check("W-14 a moat burned out and relit after the memory: a wave again, the same size", b1 != null && again && b2 != null && b2.Count == 1
                && Math.Abs(b2[0].charge - b1[0].charge) < 0.01f && c.MemoryCount == 3, "");
        }
        // W-09 an open door passes air at double cost; a blast source starts at its own edge
        {
            var air = new Grid2();
            for (int z = -20; z <= 20; z++) if (z != 0) air.walls.Add((2, z));
            air.doors.Add((2, 0));
            var at = KbWhoosh.Flood(air, new List<KbWhooshCell> { Cell(0, 0) }, 8f).ToDictionary(h => (h.x, h.z));
            check("W-09a through an open door: reached, one cell dearer", at.ContainsKey((4, 0)) && Math.Abs(at[(4, 0)].dist - 5f) < 1e-4, "");
            var atb = KbWhoosh.Flood(new Grid2(), new List<KbWhooshCell> { Cell(0, 0, 3f) }, 4f).ToDictionary(h => (h.x, h.z));
            check("W-09b a blast source: 0 inside its disc, counted from its edge outside, reach 4 past the edge",
                atb[(2, 0)].dist == 0f && Math.Abs(atb[(5, 0)].dist - 2f) < 1e-4 && atb.ContainsKey((7, 0)) && !atb.ContainsKey((8, 0)), "");
        }
        // W-10 the kernel radius makes the throw kernel's straight falloff equal the path falloff; the front's delay
        {
            float reach = 10f, path = 6f, straight = 4f;
            float r = KbWhoosh.KernelRadius(straight, path, reach);
            float fall = RM_KnockbackMath.Falloff(straight, r);
            check("W-10a kernel falloff equals 1 - path/reach", Math.Abs(fall - (1f - path / reach)) < 1e-4, fall.ToString());
            check("W-10b on a source cell the falloff is 1", RM_KnockbackMath.Falloff(0f, KbWhoosh.KernelRadius(0f, 0f, reach)) == 1f, "");
            check("W-10c the front runs 0.8 cells a tick", KbWhoosh.DelayTicks(8f) == 10 && KbWhoosh.DelayTicks(0f) == 0, "");
        }
        // W-12 a flash of 3,000 cells at once groups and closes in well under a frame's worth of work, as one wave
        {
            // the best of five: one cold reading times the JIT and the machine's other work too (89 ms on Guardian with five games up)
            var sw = new System.Diagnostics.Stopwatch();
            List<KbWhooshBatch> got = null;
            long groupMs = long.MaxValue, floodMs = long.MaxValue;
            for (int run = 0; run < 5; run++)
            {
                var c = new KbWhoosh.Collector();
                for (int x = 0; x < 60; x++) for (int z = 0; z < 50; z++) c.Add(x, z, 1f, 0f, KbWhooshKind.Flash, 0);
                got = null;
                sw.Restart();
                for (int t = 1; t <= 8; t++) { var b = c.Close(t, 1f, 24f); if (b != null) got = b; }
                sw.Stop();
                groupMs = Math.Min(groupMs, sw.ElapsedMilliseconds);
            }
            check("W-12 3,000 cells at once: one wave, charge capped, grouped in under 50 ms over 8 ticks", got != null && got.Count == 1 && got[0].fresh.Count == 3000
                && got[0].charge == KbWhoosh.MaxCharge && groupMs < 50, (got == null ? "none" : got.Count + " waves") + " in " + groupMs + " ms");
            var grid = new Grid2();
            List<KbWhooshHit> hits = null;
            for (int run = 0; run < 5; run++)
            {
                sw.Restart();
                hits = KbWhoosh.Flood(grid, got[0].body, got[0].reach);
                sw.Stop();
                floodMs = Math.Min(floodMs, sw.ElapsedMilliseconds);
            }
            check("W-12b its flood (reach 24 round a 60x50 field) runs in under 60 ms", hits.Count > 3000 && floodMs < 60, hits.Count + " cells in " + floodMs + " ms");
        }
        // W-11 a wave pushes a 70 kg person about as a mortar does near the source and one cell near the rim; nothing past it
        {
            var s = new KbSettings();
            float q = 40f, reach = KbWhoosh.Reach(q, 24f), f = KbWhoosh.Force(q, 1f);
            int near = RM_KnockbackMath.ThrowCells(1f, KbWhoosh.KernelRadius(1f, 1f, reach), f, 70f, s);
            int rim = RM_KnockbackMath.ThrowCells(reach * 0.75f, KbWhoosh.KernelRadius(reach * 0.75f, reach * 0.75f, reach), f, 70f, s);
            int past = RM_KnockbackMath.ThrowCells(reach, KbWhoosh.KernelRadius(reach, reach, reach), f, 70f, s);
            check("W-11 a 40-cell moat: person thrown 3-5 near, 1 at three quarters of the reach, 0 at the rim", near >= 3 && near <= 5 && rim == 1 && past == 0,
                "reach " + reach + " force " + f + ": " + near + "/" + rim + "/" + past);
        }
        // W-15 (0.4.5) the wave's own harm: light burn and bruise and a short knock-down, most at the fire, none at the rim,
        // and its worst well under one wall impact of a short throw (2 cells left x impactDamagePerCell 4 = 8)
        {
            float q = 40f, reach = KbWhoosh.Reach(q, 24f), f = KbWhoosh.Force(q, 1f);
            KbWhoosh.Harm(0f, reach, f, 3f, 2f, 90, out float b0, out float r0, out int k0);
            KbWhoosh.Harm(reach * 0.5f, reach, f, 3f, 2f, 90, out float b1, out float r1, out int k1);
            KbWhoosh.Harm(reach * 0.95f, reach, f, 3f, 2f, 90, out float b2, out float r2, out int k2);
            KbWhoosh.Harm(reach, reach, f, 3f, 2f, 90, out float b3, out float r3, out int k3);
            check("W-15a at the fire: burn 3, bruise 2, 90 ticks down", Math.Abs(b0 - 3f) < 1e-4 && Math.Abs(r0 - 2f) < 1e-4 && k0 == 90, b0 + "/" + r0 + "/" + k0);
            check("W-15b half way: half the harm, a shorter knock-down", Math.Abs(b1 - 1.5f) < 1e-3 && Math.Abs(r1 - 1f) < 1e-3 && k1 > 45 && k1 < 90, b1 + "/" + r1 + "/" + k1);
            check("W-15c near the rim: no wound under 0.5, no knock-down under scale 0.1", b2 == 0f && r2 == 0f && k2 == 0, b2 + "/" + r2 + "/" + k2);
            check("W-15d at and past the rim: nothing", b3 == 0f && r3 == 0f && k3 == 0, "");
            check("W-15e the worst wave harm (5) is under one short wall impact (8)", b0 + r0 < 2 * 4f, (b0 + r0).ToString());
            float small = KbWhoosh.Force(12f, 1f);
            KbWhoosh.Harm(0f, KbWhoosh.Reach(12f, 24f), small, 3f, 2f, 90, out float bs, out float rs, out int ks);
            check("W-15f a 12-cell ditch harms less than a 40-cell moat", bs < b0 && rs < r0 && ks < k0 && bs > 0f, bs + "/" + rs + "/" + ks);
            KbWhoosh.Harm(0f, reach, KbWhoosh.Force(q, 0f), 3f, 2f, 90, out float bz, out float rz, out int kz);
            KbWhoosh.Harm(0f, reach, f, 0f, 0f, 0, out float bo, out float ro, out int ko);
            check("W-15g strength 0 or harm set to 0: nothing", bz == 0f && rz == 0f && kz == 0 && bo == 0f && ro == 0f && ko == 0, "");
        }
    }
}
