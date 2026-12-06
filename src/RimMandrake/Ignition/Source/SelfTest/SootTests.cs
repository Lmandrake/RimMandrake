// Offline tests of blast soot on things and on pawns (Ignition 0.2.0, moved in from Explosive Knockback 0.2.0).
// Bar blast_show_soot_on_things: "A blast leaves black soot on what stands near it: walls, doors, furniture and built
// floors turn charred black, strongest at the centre. The soot stays until a colonist removes it or repaints, and the
// thing takes back the paint it had."
// Bar blast_show_soot_on_pawns: "A person or animal caught near a blast is visibly blackened with soot. The soot wears off
// in time and washes off sooner in rain or water. It harms nobody."
// The game side (Game/Soot.cs) asks RM_SootKernel which things and cells take soot and how dark, keeps the paint each
// sooted thing had in RM_SootBook, and asks RM_PawnSootKernel who is sooted, for how long and when it washes off. Each
// decision tested here is the shipped one; the zero-harm case reads the shipped HediffDef.
using System;
using System.Collections.Generic;
using System.IO;
using System.Xml;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class SootTests
    {
        private const int W = 30, H = 30;
        private const string Prev = "Paint_Blue", Smudged = RM_SootKernel.SmudgedColor, Charred = RM_SootKernel.CharredColor;

        /// <summary>The folder of the shipped Defs (Program's --defs), for the zero-harm read of the soot HediffDef.</summary>
        public static string DefsDir;

        private static List<BlastCell> Reach(int cx, int cy, double r, HashSet<(int, int)> walls) =>
            RM_BlastAftermathKernel.Reach(cx, cy, r, W, H, (x, y) => walls.Contains((x, y)), (x, y) => 1.0);

        private static Dictionary<(int, int), double> Things(List<BlastCell> reach, HashSet<(int, int)> walls)
        {
            var got = new Dictionary<(int, int), double>();
            foreach (BlastCell c in RM_SootKernel.ThingCells(reach, W, H, (x, y) => walls.Contains((x, y))))
                got[(c.X, c.Y)] = c.Strength;
            return got;
        }

        private static double At(Dictionary<(int, int), double> m, int x, int y) => m.TryGetValue((x, y), out double s) ? s : 0.0;

        /// <summary>A 5 x 5 walled room (x0..x0+4, y0..y0+4), closed.</summary>
        private static HashSet<(int, int)> Room(int x0, int y0)
        {
            var w = new HashSet<(int, int)>();
            for (int x = x0; x < x0 + 5; x++)
                for (int y = y0; y < y0 + 5; y++)
                    if (x == x0 || x == x0 + 4 || y == y0 || y == y0 + 4) w.Add((x, y));
            return w;
        }

        public static void Run(TestRunner t)
        {
            // ---- soot on things ----
            t.RunCase("soot/strongest_at_the_centre", () =>
            {
                var m = Things(Reach(15, 15, 6, new HashSet<(int, int)>()), new HashSet<(int, int)>());
                TestRunner.AssertEqual(SootLevel.Charred, RM_SootKernel.Level(At(m, 15, 15)), "the blast's own cell is charred black");
                TestRunner.AssertEqual(SootLevel.Charred, RM_SootKernel.Level(At(m, 17, 15)), "two cells off is charred");
                TestRunner.AssertEqual(SootLevel.Smudged, RM_SootKernel.Level(At(m, 19, 15)), "four cells off is a lighter smudge");
                TestRunner.AssertEqual(SootLevel.None, RM_SootKernel.Level(At(m, 22, 15)), "past the blast's reach: no soot");
                int charred = 0, smudged = 0;
                foreach (var kv in m)
                {
                    SootLevel l = RM_SootKernel.Level(kv.Value);
                    if (l == SootLevel.Charred) charred++;
                    if (l == SootLevel.Smudged) smudged++;
                    double d = Math.Sqrt((kv.Key.Item1 - 15) * (kv.Key.Item1 - 15) + (kv.Key.Item2 - 15) * (kv.Key.Item2 - 15));
                    if (l == SootLevel.Charred)
                        TestRunner.AssertTrue(d < 4.5, $"charred only near the centre, not at ({kv.Key.Item1},{kv.Key.Item2}) d={d:F2}");
                }
                TestRunner.AssertTrue(charred > 0 && smudged > 0, $"both darknesses show on open ground (charred {charred}, smudged {smudged})");
                Console.WriteLine($"  soot/strongest_at_the_centre: radius 6 open ground: {charred} charred cells, {smudged} smudged cells");
            });
            t.RunCase("soot/walls_and_doors_take_soot_on_the_blast_side", () =>
            {
                // a closed shed (x 8..12, y 13..17) east of a blast at (5,15): its west wall faces the blast
                var walls = Room(8, 13);
                var reach = Reach(5, 15, 6, walls);
                var m = Things(reach, walls);
                TestRunner.AssertTrue(RM_SootKernel.Level(At(m, 8, 15)) != SootLevel.None, $"the wall facing the blast is sooted ({At(m, 8, 15):G3})");
                TestRunner.AssertTrue(At(m, 8, 15) > At(m, 12, 15), "the wall facing the blast is darker than the far wall");
                TestRunner.AssertEqual(SootLevel.None, RM_SootKernel.Level(At(m, 12, 15)), "the far wall, out of the blast's air, is clean");
                for (int x = 9; x <= 11; x++)
                    for (int y = 14; y <= 16; y++)
                        TestRunner.AssertEqual(SootLevel.None, RM_SootKernel.Level(At(m, x, y)), $"furniture inside the shut shed at ({x},{y}) is clean");
                // a closed door is a blocking cell the same way: the shed's wall cell with a door is sooted as the wall is
                TestRunner.AssertTrue(RM_SootKernel.ThingTakesSoot(true, false), "a paintable wall, door, table or floor takes soot");
                TestRunner.AssertTrue(!RM_SootKernel.ThingTakesSoot(false, false), "a thing with no paint slot takes none");
                TestRunner.AssertTrue(!RM_SootKernel.ThingTakesSoot(true, true), "a destroyed thing takes none");
            });
            t.RunCase("soot/built_floors_only", () =>
            {
                TestRunner.AssertTrue(RM_SootKernel.FloorTakesSoot(true, false, false), "a built floor takes soot");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(false, false, false), "natural ground takes ground soot (ash), not floor soot");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(true, true, false), "a road takes none");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(true, false, true), "water takes none");
            });
            t.RunCase("soot/stays_until_worn_and_gives_back_the_paint", () =>
            {
                var book = new RM_SootBook();
                string apply = book.Lay("thing:wall1", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                TestRunner.AssertEqual(Charred, apply, "the wall turns charred");
                string current = apply;
                // a second, weaker blast never lightens it and never forgets the paint it had
                TestRunner.AssertEqual(null, book.Lay("thing:wall1", false, current, SootLevel.Smudged, 10), "a weaker blast leaves it charred");
                int passes = 0;
                List<SootRestore> back = null;
                while (passes < 10000)
                {
                    passes++;
                    back = book.Weather(k => new SootLook(true, current, true), RM_SootKernel.WeatherPassTicks, 0.0);
                    if (back.Count > 0) break;
                }
                int days = passes * RM_SootKernel.WeatherPassTicks / RM_SootKernel.TicksPerDay;
                TestRunner.AssertTrue(days >= 2, $"under a roof the soot stays for days ({days} days)");
                TestRunner.AssertTrue(back.Count == 1 && back[0].Key == "thing:wall1" && back[0].Paint == Prev, "the wall takes back its own paint when the soot wears off");
                TestRunner.AssertEqual(0, book.Count, "and the record is gone");
                // an unpainted thing goes back to no paint
                var b2 = new RM_SootBook();
                b2.Lay("thing:table", false, null, SootLevel.Smudged, 1);
                var r2 = b2.Weather(k => new SootLook(true, Smudged, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertTrue(r2.Count == 1 && r2[0].Paint == null, "an unpainted table goes back to no paint");
            });
            t.RunCase("soot/a_colonist_who_removes_or_repaints_clears_it", () =>
            {
                var book = new RM_SootBook();
                book.Lay("thing:door", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                book.Lay("floor:3,4", true, null, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                // the player removed the door's paint, and painted the floor green
                var back = book.Weather(k => k == "thing:door" ? new SootLook(true, null, true) : new SootLook(true, "Paint_Green", true),
                    RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertEqual(0, back.Count, "a cleaned or repainted thing keeps what the colonist chose (nothing is painted back)");
                TestRunner.AssertEqual(0, book.Count, "the soot record is dropped");
                // a thing that is gone drops its record too
                book.Lay("thing:gone", false, Prev, SootLevel.Charred, 100);
                TestRunner.AssertEqual(0, book.Weather(k => new SootLook(false, null, false), RM_SootKernel.WeatherPassTicks, 0.0).Count, "a destroyed thing restores nothing");
                TestRunner.AssertEqual(0, book.Count, "and its record is dropped");
                // soot laid after a repaint remembers the new paint
                book.Lay("thing:door", false, "Paint_Green", SootLevel.Smudged, 1);
                var r = book.Weather(k => new SootLook(true, Smudged, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertTrue(r.Count == 1 && r[0].Paint == "Paint_Green", "a new blast after a repaint gives back the new paint");
            });
            t.RunCase("soot/rain_weathers_outdoor_soot_faster", () =>
            {
                int Passes(double rain, bool roofed)
                {
                    var book = new RM_SootBook();
                    book.Lay("floor:1,1", true, null, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                    for (int i = 1; i < 100000; i++)
                        if (book.Weather(k => new SootLook(true, Charred, roofed), RM_SootKernel.WeatherPassTicks, rain).Count > 0) return i;
                    return -1;
                }
                int dry = Passes(0, false), wet = Passes(1, false), roofedWet = Passes(1, true);
                TestRunner.AssertTrue(wet < dry, $"rain wears outdoor soot off sooner ({wet} vs {dry} passes)");
                TestRunner.AssertEqual(dry, roofedWet, "rain does not reach roofed soot");
            });
            t.RunCase("soot/book_survives_save_load", () =>
            {
                var a = new RM_SootBook();
                a.Lay("thing:wall1", false, Prev, SootLevel.Charred, 5000);
                a.Lay("floor:7,8", true, null, SootLevel.Smudged, 4000);
                var b = new RM_SootBook();
                b.LoadState(a.SaveState());
                TestRunner.AssertEqual(2, b.Count, "both records come back");
                var r = b.Weather(k => new SootLook(true, k == "thing:wall1" ? Charred : Smudged, true), 5000, 0.0);
                TestRunner.AssertEqual(2, r.Count, "both wear off on their own clock after a load");
                foreach (SootRestore x in r)
                    TestRunner.AssertTrue(x.Key == "thing:wall1" ? x.Paint == Prev : x.Paint == null, $"{x.Key} restores the paint it had");
                var c = new RM_SootBook();
                c.LoadState(null);
                TestRunner.AssertEqual(0, c.Count, "a save without the book loads empty");
            });

            // ---- soot on pawns ----
            t.RunCase("soot/pawns_in_reach_are_blackened", () =>
            {
                var reach = Reach(15, 15, 6, new HashSet<(int, int)>());
                double near = 0, edge = 0;
                foreach (BlastCell c in reach)
                {
                    if (c.X == 16 && c.Y == 15) near = c.Strength;
                    if (c.X == 20 && c.Y == 15) edge = c.Strength;
                }
                TestRunner.AssertTrue(RM_PawnSootKernel.Takes(near, true, false), "a colonist next to the blast is sooted");
                TestRunner.AssertTrue(RM_PawnSootKernel.Takes(RM_SootKernel.SootFrom, true, false), "an animal at the soot's edge is sooted");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Takes(edge, true, false) || edge >= RM_SootKernel.SootFrom, "no soot past the soot's edge");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Takes(0, true, false), "a pawn out of reach is clean");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Takes(near, false, false), "a mechanoid takes no soot");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Takes(near, true, true), "a corpse takes no soot");
                TestRunner.AssertTrue(RM_PawnSootKernel.Span(near) >= RM_PawnSootKernel.Span(RM_SootKernel.SootFrom), "nearer the blast the soot lasts at least as long");
            });
            t.RunCase("soot/pawn_soot_wears_off_and_washes", () =>
            {
                int span = RM_PawnSootKernel.Span(1.0);
                TestRunner.AssertTrue(span > 0 && span <= 2 * RM_SootKernel.TicksPerDay, $"pawn soot wears off in time ({span} ticks)");
                TestRunner.AssertTrue(RM_PawnSootKernel.Washes(true, 0.0, true), "standing in water washes it off");
                TestRunner.AssertTrue(RM_PawnSootKernel.Washes(false, 1.0, false), "rain outdoors washes it off");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Washes(false, 1.0, true), "rain does not reach under a roof");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Washes(false, 0.0, false), "dry and out of water it stays");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Washes(false, 0.05, false), "a trace of drizzle does not wash it off");
            });
            t.RunCase("soot/pawn_soot_harms_nobody", () =>
            {
                string file = DefsDir == null ? null : Path.Combine(DefsDir, "HediffDefs", "RM_Ignition_Soot.xml");
                TestRunner.AssertTrue(file != null && File.Exists(file), $"the shipped soot HediffDef is there ({file ?? "no --defs"})");
                var doc = new XmlDocument();
                doc.Load(file);
                XmlNode def = doc.SelectSingleNode($"/Defs/HediffDef[defName='{RM_PawnSootKernel.HediffDefName}']");
                TestRunner.AssertTrue(def != null, $"HediffDef {RM_PawnSootKernel.HediffDefName} is shipped");
                foreach (string harm in new[] { "stages", "lethalSeverity", "maxSeverity", "injuryProps", "addedPartProps", "causesNeed", "chanceToCauseNoPain", "disablesNeeds" })
                    TestRunner.AssertTrue(def.SelectSingleNode(harm) == null, $"the soot carries no {harm}");
                TestRunner.AssertEqual("false", def.SelectSingleNode("isBad")?.InnerText, "it is not a bad condition");
                TestRunner.AssertEqual("false", def.SelectSingleNode("makesSickThought")?.InnerText, "it makes no sick thought");
                TestRunner.AssertTrue(def.SelectSingleNode("comps/li[@Class='HediffCompProperties_Disappears']") != null, "it wears off by itself");
                foreach (XmlNode comp in def.SelectNodes("comps/li"))
                {
                    string cls = comp.Attributes?["Class"]?.Value ?? "";
                    TestRunner.AssertTrue(cls == "HediffCompProperties_Disappears" || cls == "RimMandrake.Ignition.RM_HediffCompProperties_IgnitionSootWashes",
                        $"no comp that could harm ({cls})");
                }
            });
            t.RunCase("soot/off_lays_none", () =>
            {
                var off = new RM_IgnitionSettingsData { SootEnabled = false };
                TestRunner.AssertTrue(!RM_SootKernel.Enabled(off), "Soot off: no soot on things or pawns");
                TestRunner.AssertTrue(RM_SootKernel.Enabled(new RM_IgnitionSettingsData()), "Soot on by default");
                TestRunner.AssertTrue(!RM_SootKernel.Enabled(new RM_IgnitionSettingsData { BlastAftermathEnabled = false }), "no blast aftermath: no soot");
            });
        }
    }
}
