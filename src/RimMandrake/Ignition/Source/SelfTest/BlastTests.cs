// Offline tests of the hot-blast aftermath (bar blast: "A player can see a hot blast leave downwind smoke, soot where it
// reaches and new fire on exposed fuel"). The game side (Game/Blast.cs) takes each blast notice (a vanilla hot explosion
// or a declared one) through RM_BlastAftermathKernel.Accept, lays soot and lights fuel on the cells Reach returns, and
// lofts Blast smoke at the centre. Each decision tested here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class BlastTests
    {
        private const int W = 30, H = 30;

        private static Dictionary<(int, int), double> Reach(int cx, int cy, double r, HashSet<(int, int)> walls,
                                                           Dictionary<(int, int), double> doors = null)
        {
            var got = new Dictionary<(int, int), double>();
            foreach (BlastCell c in RM_BlastAftermathKernel.Reach(cx, cy, r, W, H, (x, y) => walls.Contains((x, y)),
                         (x, y) => doors != null && doors.TryGetValue((x, y), out double tr) ? tr : 1.0))
                got[(c.X, c.Y)] = c.Strength;
            return got;
        }

        private static double At(Dictionary<(int, int), double> m, int x, int y) => m.TryGetValue((x, y), out double s) ? s : 0.0;

        /// <summary>A 5 x 5 walled room (x0..x0+4, y0..y0+4) with a one-cell gap at `gap` (null: closed).</summary>
        private static HashSet<(int, int)> Room(int x0, int y0, (int, int)? gap)
        {
            var w = new HashSet<(int, int)>();
            for (int x = x0; x < x0 + 5; x++)
                for (int y = y0; y < y0 + 5; y++)
                    if ((x == x0 || x == x0 + 4 || y == y0 || y == y0 + 4) && (!gap.HasValue || gap.Value != (x, y))) w.Add((x, y));
            return w;
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("blast/typed_identity_and_replay", () =>
            {
                var d = new RM_BlastDeduplicator();
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Accept(d, "flash:pool", true, null), "blast accepted");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.AcceptFlash(d, "pool", FlashKind.CombustibleGas, 1, null), "flash accepted independently");
                var loaded = new RM_BlastDeduplicator();
                loaded.LoadState(d.SaveState());
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(loaded, "flash:pool", true, null), "blast replay refused");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(loaded, "pool", FlashKind.CombustibleGas, 1, null), "flash replay refused");

                loaded.LoadState(RM_BlastAftermathKernel.UpgradeLegacySeen(new[] { "explosion:1", "flash:pool" }));
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(loaded, "explosion:1", true, null), "legacy blast replay refused");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(loaded, "pool", FlashKind.CombustibleGas, 1, null), "legacy flash replay refused");
            });
            t.RunCase("blast/reach_falls_with_distance", () =>
            {
                var m = Reach(15, 15, 6, new HashSet<(int, int)>());
                TestRunner.AssertNear(1.0, At(m, 15, 15), 1e-9, "the centre takes the full blast");
                TestRunner.AssertTrue(At(m, 17, 15) > At(m, 19, 15) && At(m, 19, 15) > At(m, 20, 15) && At(m, 20, 15) > 0,
                    "strength falls with distance inside the radius");
                TestRunner.AssertTrue(!m.ContainsKey((22, 15)) && !m.ContainsKey((15, 22)), "nothing past the radius");
                TestRunner.AssertNear(At(m, 18, 15), At(m, 15, 18), 1e-9, "open ground is even in every direction");
            });
            t.RunCase("blast/blocked_centre_keeps_its_own_cell_only", () =>
            {
                // A blast inside a cell that blocks air (a wall, a closed door) hits that cell; its air does not pass on.
                var m = Reach(15, 15, 3, new HashSet<(int, int)> { (15, 15) });
                TestRunner.AssertNear(1.0, At(m, 15, 15), 1e-9, "the blocked centre still takes its own blast");
                TestRunner.AssertEqual(1, m.Count, $"no air spreads from a blocked centre (cells reached: {m.Count})");
            });
            // every smouldering blast keeps its own centre and radius across a save (fresh read of a0e68455: only the
            // last hot blast's source came back)
            t.RunCase("blast/every_linger_survives_save_load", () =>
            {
                var a = new RM_BlastLingerBook();
                a.Add("blast:one", 10, 12, 3.0, 5000);
                a.Add("blast:two", 30, 4, 5.9, 5600);
                var b = new RM_BlastLingerBook();
                b.LoadState(a.SaveState());
                TestRunner.AssertEqual(2, b.Count, "both lingers come back");
                TestRunner.AssertTrue(b.TryGet("blast:one", out BlastLinger one) && one.X == 10 && one.Z == 12, "the first blast keeps its centre");
                TestRunner.AssertTrue(b.TryGet("blast:two", out BlastLinger two) && two.X == 30 && two.Z == 4, "the second blast keeps its centre");
                TestRunner.AssertNear(5.9, two.Radius, 1e-9, "radius kept");
                TestRunner.AssertEqual(5600, two.Until, "end tick kept");
                List<string> done = b.Expire(5300, true);
                TestRunner.AssertTrue(done.Count == 1 && done[0] == "blast:one" && b.Count == 1, "the first ends at its own tick");
                TestRunner.AssertEqual(1, b.Expire(5300, false).Count, "aftermath off ends every linger");
                var c = new RM_BlastLingerBook();
                c.LoadState(null);
                TestRunner.AssertEqual(0, c.Count, "an old save without the book loads empty");
            });
            t.RunCase("blast/wall_and_closed_door_shelter", () =>
            {
                var shed = Room(5, 12, null);                       // closed: a shut door is a blocking cell
                var m = Reach(12, 14, 6, shed);
                for (int x = 6; x <= 8; x++)
                    for (int y = 13; y <= 15; y++)
                        TestRunner.AssertTrue(!m.ContainsKey((x, y)), $"nothing reaches inside the shut shed at ({x},{y})");
                TestRunner.AssertTrue(!m.ContainsKey((9, 14)), "the wall cell itself takes no soot");
                TestRunner.AssertTrue(At(m, 10, 14) > 0, "the open side of the wall is reached");
            });
            t.RunCase("blast/open_doorway_attenuates", () =>
            {
                // B at (12,13); a room south (x 10..14, y 5..9) open through a gap at (12,9); open ground north at the same distance
                var room = Room(10, 5, (12, 9));
                var m = Reach(12, 13, 6, room);
                double inside = At(m, 12, 8), north = At(m, 12, 18);
                TestRunner.AssertTrue(inside > 0, $"the blast reaches in through the doorway: {inside:G4}");
                TestRunner.AssertTrue(inside < north, $"less inside the doorway than in the open at the same distance: {inside:G4} vs {north:G4}");
                var shut = Reach(12, 13, 6, Room(10, 5, null));
                TestRunner.AssertTrue(!shut.ContainsKey((12, 8)), "with the gap shut nothing reaches in");
                var door = Reach(12, 13, 6, room, new Dictionary<(int, int), double> { { (12, 9), RM_BlastAftermathKernel.OpenDoorTransmission } });
                TestRunner.AssertTrue(At(door, 12, 8) < inside && At(door, 12, 8) > 0, "an open door attenuates more than a bare gap");
            });
            t.RunCase("blast/lights_exposed_fuel_only", () =>
            {
                var m = Reach(12, 13, 6, new HashSet<(int, int)>());
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Ignites(At(m, 15, 13), true), "hay three cells off in the open catches");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Ignites(At(m, 15, 13), false), "inert matter never catches");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Ignites(At(m, 17, 16), true), "fuel at the fading edge does not catch");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Ignites(0, true), "unreached fuel does not catch");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Soot(At(m, 15, 11)) > 0, "soot on reached non-fuel");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Soot(At(m, 13, 13)) > RM_BlastAftermathKernel.Soot(At(m, 17, 13)), "more soot nearer");
                TestRunner.AssertNear(0, RM_BlastAftermathKernel.Soot(0), 0, "no soot unreached");
            });
            t.RunCase("blast/one_notice_per_identity_and_hot_only", () =>
            {
                var d = new RM_BlastDeduplicator();
                var on = new RM_IgnitionSettingsData();
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Accept(d, "b1", true, on), "the first hot notice is handled");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(d, "b1", true, on), "the same notice sent again is not");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(d, "h1", false, on), "a harmless blast leaves no aftermath");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Accept(d, "h1", true, on), "a harmless notice does not use up its identity");
                var reloaded = new RM_BlastDeduplicator();
                reloaded.LoadState(d.SaveState());
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(reloaded, "b1", true, on), "a replay after reload is ignored");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.Accept(reloaded, "b2", true, on), "a fresh blast after reload is handled");
                var off = new RM_IgnitionSettingsData { BlastAftermathEnabled = false };
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.Accept(new RM_BlastDeduplicator(), "b3", true, off), "off: no aftermath");
            });
            // bar blast (sc_blast b6 flash_once: two placed flashes made 0 flash events): a declared flammable liquid group or
            // combustible gas cloud flashes once per event identity; gas of an undeclared kind has no inferred flammability
            t.RunCase("blast/one_flash_per_declared_group", () =>
            {
                var d = new RM_BlastDeduplicator();
                var on = new RM_IgnitionSettingsData();
                TestRunner.AssertTrue(RM_BlastAftermathKernel.AcceptFlash(d, "liquid1", FlashKind.FlammableLiquid, 1, on), "a declared liquid pool flashes");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(d, "liquid1", FlashKind.FlammableLiquid, 1, on), "the same flash sent again is not handled");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.AcceptFlash(d, "gas1", FlashKind.CombustibleGas, 13, on), "a declared gas cloud flashes");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(d, "inert1", FlashKind.Undeclared, 13, on), "undeclared gas never flashes");
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(d, "empty", FlashKind.CombustibleGas, 0, on), "a group with no cells is nothing");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.AcceptFlash(d, "b1", FlashKind.CombustibleGas, 1, on) && RM_BlastAftermathKernel.Accept(d, "b1", true, on),
                    "a flash and a blast never share an identity");
                var off = new RM_IgnitionSettingsData { BlastAftermathEnabled = false };
                TestRunner.AssertTrue(!RM_BlastAftermathKernel.AcceptFlash(new RM_BlastDeduplicator(), "g2", FlashKind.CombustibleGas, 1, off), "off: no flash handled");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.FlashStrength > RM_BlastAftermathKernel.IgniteStrength, "a flash lights the fuel it covers");
            });
            t.RunCase("blast/smoke_scales_with_the_blast", () =>
            {
                TestRunner.AssertTrue(RM_BlastAftermathKernel.SmokeMass(6) > RM_BlastAftermathKernel.SmokeMass(2), "a bigger blast lofts more smoke");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.LingerSteps >= 5, "the smoke keeps rising for several air steps (it lingers)");
                TestRunner.AssertNear(0, RM_BlastAftermathKernel.SmokeMass(0), 0, "no radius, no smoke");
            });
        }
    }
}
