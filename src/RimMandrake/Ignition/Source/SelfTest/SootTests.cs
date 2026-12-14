// Offline tests of blast soot on things and on pawns (Ignition 0.2.0, moved in from Explosive Knockback 0.2.0).
// Bar blast_show_soot_on_things: "A blast leaves black soot on what stands near it: walls, doors, furniture and built
// floors turn charred black, strongest at the centre. The soot stays until a colonist removes it or repaints, and the
// thing takes back the paint it had."
// Bar blast_show_soot_on_pawns: "A person or animal caught near a blast is visibly blackened with soot. The soot wears off
// in time and washes off sooner in rain or water. It harms nobody."
// The game side (Game/Soot.cs) asks RM_SootKernel which things and cells take soot and how dark, keeps the paint each
// sooted thing had in RM_SootBook, and asks RM_PawnSootKernel who is sooted, for how long and when it washes off. Each
// decision tested here is the shipped one; the paint contrast and zero-harm cases read the shipped Defs.
using System;
using System.Collections.Generic;
using System.IO;
using System.Xml;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class SootTests
    {
        private const int W = 30, H = 30;
        /// <summary>"The soot wears off in time": the test's own bound on how long pawn soot may last, two game days.</summary>
        private const int LongestPawnSootTicks = 2 * 60000;
        private const string Prev = "Paint_Blue", Smudged = RM_SootKernel.SmudgedColor, Charred = RM_SootKernel.CharredColor;

        /// <summary>The folder of the shipped Defs (Program's --defs), for the soot ColorDef and HediffDef checks.</summary>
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
            t.RunCase("soot/shipped_charred_paint_is_darker_than_smudged", () =>
            {
                string file = DefsDir == null ? null : Path.Combine(DefsDir, "ColorDefs", "RM_Ignition_Soot.xml");
                TestRunner.AssertTrue(file != null && File.Exists(file), $"the shipped soot ColorDefs are there ({file ?? "no --defs"})");
                var doc = new XmlDocument();
                doc.Load(file);

                int[] ReadRgb(string name)
                {
                    var color = doc.SelectSingleNode($"/Defs/ColorDef[defName='{name}']/color");
                    TestRunner.AssertTrue(color != null, $"ColorDef {name} has a shipped color");
                    var channels = color.InnerText.Trim().Trim('(', ')').Split(',');
                    TestRunner.AssertTrue(channels.Length == 3 || channels.Length == 4, $"ColorDef {name} has RGB channels");
                    return Array.ConvertAll(channels, int.Parse);
                }

                int[] charred = ReadRgb(Charred);
                int[] smudged = ReadRgb(Smudged);
                TestRunner.AssertTrue(smudged[0] > charred[0] && smudged[1] > charred[1] && smudged[2] > charred[2],
                    $"the smudge ({string.Join(", ", smudged)}) is lighter than char ({string.Join(", ", charred)})");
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
            // The live refusal of 2026-12-11 (look LOOK-Ignition-live_game-1-ea0004, scene wk_blast): a radius-6 hot blast
            // three cells from the shed's shut door left the door and the walls beside it only smudged, never charred black.
            // The ground is sc_blast's own (scenes/sc_blast.py: B, SHED, DOOR, ROOM, WALL_FAR). Works: the door and the walls
            // within about 3.8 cells of the blast read Charred, the shed's far corner reads only Smudged, the wall inside the
            // shut shed stays clean. Fails: the door reads Smudged (the judged build: the cell beside a wall lost the wall's
            // own share of its neighbours before the wall took its soot).
            t.RunCase("soot/walls_and_door_beside_the_blast_are_charred", () =>
            {
                var walls = new HashSet<(int, int)>();
                for (int x = 5; x < 10; x++)
                    for (int y = 11; y < 16; y++)
                        if (x == 5 || x == 9 || y == 11 || y == 15) walls.Add((x, y));   // the shed, its door (9,13) shut
                walls.Add((7, 12));                                                    // the shielded wall inside the shed
                for (int x = 10; x < 15; x++)
                    for (int y = 5; y < 10; y++)
                        if ((x == 10 || x == 14 || y == 5 || y == 9) && (x, y) != (12, 9)) walls.Add((x, y));   // the room, doorway (12,9)
                var m = Things(Reach(12, 13, 6, walls), walls);
                foreach (var (x, y, what) in new[] { (9, 13, "the shut door"), (9, 12, "the shed wall north of the door"),
                                                     (9, 14, "the shed wall south of the door"), (11, 9, "the room wall west of the doorway"),
                                                     (13, 9, "the room wall east of the doorway") })
                    TestRunner.AssertEqual(SootLevel.Charred, RM_SootKernel.Level(At(m, x, y)),
                        $"{what} at ({x},{y}), {Math.Sqrt((x - 12) * (x - 12) + (y - 13) * (y - 13)):F1} cells from the blast, is charred black (strength {At(m, x, y):G3})");
                TestRunner.AssertEqual(SootLevel.Smudged, RM_SootKernel.Level(At(m, 7, 15)),
                    $"the shed's far wall at (7,15), 5.4 cells off, takes only the lighter smudge (strength {At(m, 7, 15):G3})");
                TestRunner.AssertEqual(SootLevel.None, RM_SootKernel.Level(At(m, 7, 12)), "the wall inside the shut shed stays clean");
                TestRunner.AssertTrue(At(m, 9, 13) > At(m, 7, 15), "strongest at the centre: the door is darker than the far wall");
                Console.WriteLine($"  soot/walls_and_door_beside_the_blast_are_charred: door {At(m, 9, 13):G3}, far wall {At(m, 7, 15):G3} (charred from {RM_SootKernel.CharredFrom:G3})");
            });
            t.RunCase("soot/built_floors_only", () =>
            {
                TestRunner.AssertTrue(RM_SootKernel.FloorTakesSoot(true, false, false), "a built floor takes soot");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(false, false, false), "natural ground takes ground soot (ash), not floor soot");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(true, true, false), "a road takes none");
                TestRunner.AssertTrue(!RM_SootKernel.FloorTakesSoot(true, false, true), "water takes none");
            });
            // Bar: "The soot stays until a colonist removes it or repaints, and the thing takes back the paint it had."
            // Removing the soot is the vanilla remove-paint order (the thing then wears no paint); repainting puts a paint
            // of the colonist's choice on it. Neither time nor rain takes the soot off a thing.
            t.RunCase("soot/stays_until_a_colonist_acts_through_days_and_rain", () =>
            {
                var book = new RM_SootBook();
                string apply = book.Lay("thing:wall1", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                TestRunner.AssertEqual(Charred, apply, "the wall turns charred");
                string current = apply;
                // a second, weaker blast never lightens it and never forgets the paint it had
                TestRunner.AssertEqual(null, book.Lay("thing:wall1", false, current, SootLevel.Smudged, 10), "a weaker blast leaves it charred");
                book.Lay("floor:1,1", true, null, SootLevel.Smudged, RM_SootKernel.ThingSootTicks);
                // sixty days of passes with no colonist acting: under a roof, in the open dry, in the open in full rain
                int passes = 60 * RM_SootKernel.TicksPerDay / RM_SootKernel.WeatherPassTicks;
                foreach ((bool roofed, double rain) in new[] { (true, 0.0), (false, 0.0), (false, 1.0) })
                    for (int i = 0; i < passes; i++)
                    {
                        List<SootRestore> back = book.Weather(k => new SootLook(true, k == "thing:wall1" ? Charred : Smudged, roofed),
                            RM_SootKernel.WeatherPassTicks, rain);
                        TestRunner.AssertTrue(back.Count == 0, $"roofed={roofed} rain={rain} pass {i}: the soot does not wear off by itself ({back.Count} restored)");
                    }
                TestRunner.AssertEqual(2, book.Count, "after sixty days, both records still hold their soot");
            });
            t.RunCase("soot/a_colonist_who_removes_it_gets_back_the_paint_it_had", () =>
            {
                var book = new RM_SootBook();
                book.Lay("thing:door", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                book.Lay("floor:3,4", true, "Paint_Red", SootLevel.Smudged, RM_SootKernel.ThingSootTicks);
                book.Lay("thing:table", false, null, SootLevel.Smudged, RM_SootKernel.ThingSootTicks);
                // a colonist removed the paint (the soot) from all three: each takes back the paint it had
                List<SootRestore> back = book.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0);
                var got = new Dictionary<string, string>();
                foreach (SootRestore r in back) got[r.Key] = r.Paint;
                TestRunner.AssertTrue(got.TryGetValue("thing:door", out string door) && door == Prev, $"the cleaned door takes back {Prev} (got {door ?? "nothing"})");
                TestRunner.AssertTrue(got.TryGetValue("floor:3,4", out string floor) && floor == "Paint_Red", $"the cleaned floor takes back Paint_Red (got {floor ?? "nothing"})");
                TestRunner.AssertTrue(!got.TryGetValue("thing:table", out string table) || table == null, "an unpainted table stays unpainted");
                foreach (SootRestore r in back)
                    TestRunner.AssertEqual(r.Key.StartsWith("floor:"), r.Floor, $"{r.Key}: the restore says whether it is a floor");
                TestRunner.AssertEqual(0, book.Count, "the cleaned records are dropped");
                TestRunner.AssertEqual(0, book.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0).Count, "nothing is given back twice");
            });
            t.RunCase("soot/a_colonist_who_repaints_keeps_the_new_paint", () =>
            {
                var book = new RM_SootBook();
                book.Lay("thing:door", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                List<SootRestore> back = book.Weather(k => new SootLook(true, "Paint_Green", true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertEqual(0, back.Count, "a repainted door keeps the colonist's paint (nothing is painted over it)");
                TestRunner.AssertEqual(0, book.Count, "the soot record is dropped");
                // a thing that is gone drops its record and restores nothing
                book.Lay("thing:gone", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                TestRunner.AssertEqual(0, book.Weather(k => new SootLook(false, null, false), RM_SootKernel.WeatherPassTicks, 0.0).Count, "a destroyed thing restores nothing");
                TestRunner.AssertEqual(0, book.Count, "and its record is dropped");
                // soot laid after the repaint remembers the new paint: cleaning it gives back the green
                TestRunner.AssertEqual(Smudged, book.Lay("thing:door", false, "Paint_Green", SootLevel.Smudged, RM_SootKernel.ThingSootTicks), "a new blast soots the repainted door");
                List<SootRestore> r2 = book.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertTrue(r2.Count == 1 && r2[0].Paint == "Paint_Green", "cleaning the new soot gives back the new paint");
            });
            t.RunCase("soot/another_blast_before_the_cleaning_pass_preserves_paint", () =>
            {
                var book = new RM_SootBook();
                book.Lay("thing:door", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);

                // The colonist removes the soot just before a weaker blast, with no Weather pass in between.
                TestRunner.AssertEqual(Smudged, book.Lay("thing:door", false, null, SootLevel.Smudged, RM_SootKernel.ThingSootTicks),
                    "the second blast lays fresh smudged soot");
                var back = book.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertEqual(1, back.Count, "cleaning the new soot restores the door's paint");
                TestRunner.AssertEqual(Prev, back[0].Paint, "the door gets back its original blue paint");
            });
            t.RunCase("soot/another_blast_before_the_repaint_is_seen_preserves_new_paint", () =>
            {
                var book = new RM_SootBook();
                book.Lay("thing:door", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);

                // The colonist repaints just before a weaker blast, with no Weather pass in between.
                const string green = "Paint_Green";
                TestRunner.AssertEqual(Smudged, book.Lay("thing:door", false, green, SootLevel.Smudged, RM_SootKernel.ThingSootTicks),
                    "the second blast lays fresh smudged soot over the green paint");
                var back = book.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertEqual(1, back.Count, "cleaning the new soot restores the door's paint");
                TestRunner.AssertEqual(green, back[0].Paint, "the door gets back the green paint from the repaint");
            });
            t.RunCase("soot/book_survives_save_load", () =>
            {
                var a = new RM_SootBook();
                a.Lay("thing:wall1", false, Prev, SootLevel.Charred, RM_SootKernel.ThingSootTicks);
                a.Lay("floor:7,8", true, null, SootLevel.Smudged, RM_SootKernel.ThingSootTicks);
                var b = new RM_SootBook();
                b.LoadState(a.SaveState());
                TestRunner.AssertEqual(2, b.Count, "both records come back");
                TestRunner.AssertEqual(0, b.Weather(k => new SootLook(true, k == "thing:wall1" ? Charred : Smudged, false),
                    RM_SootKernel.ThingSootTicks, 1.0).Count, "after a load the soot still stays until a colonist acts");
                var r = b.Weather(k => new SootLook(true, null, true), RM_SootKernel.WeatherPassTicks, 0.0);
                TestRunner.AssertEqual(2, r.Count, "both give back their paint when cleaned after a load");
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
                double near = 0;
                foreach (BlastCell c in reach)
                {
                    if (c.X == 16 && c.Y == 15) near = c.Strength;
                }
                TestRunner.AssertTrue(RM_PawnSootKernel.Takes(near, true, false), "a colonist next to the blast is sooted");
                TestRunner.AssertTrue(RM_PawnSootKernel.Takes(RM_SootKernel.SootFrom, true, false), "an animal at the soot's edge is sooted");
                TestRunner.AssertTrue(!RM_PawnSootKernel.Takes(RM_SootKernel.SootFrom * 0.99, true, false), "positive blast strength just below the soot threshold leaves a pawn clean");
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
                TestRunner.AssertTrue(def.SelectSingleNode("comps/li[@Class='RimMandrake.Ignition.RM_HediffCompProperties_IgnitionSootWashes']") != null,
                    "the shipped soot washes off sooner in rain or water");
                // Game/Soot.cs only ever raises the comp's span to RM_PawnSootKernel.Span, so the shipped range is the longest the
                // soot stays (judge look LOOK-Ignition-blind_round-1: 6000000~9000000 passed; selftest_soot_pawn_span_pinned.py)
                string span = def.SelectSingleNode("comps/li[@Class='HediffCompProperties_Disappears']/disappearsAfterTicks")?.InnerText?.Trim() ?? "";
                string[] ends = span.Split('~');
                TestRunner.AssertTrue(ends.Length >= 1 && ends.Length <= 2 && int.TryParse(ends[0].Trim(), out int spanMin)
                    && int.TryParse(ends[ends.Length - 1].Trim(), out int spanMax) && spanMin > 0 && spanMin <= spanMax,
                    $"the soot's disappearsAfterTicks is a positive tick range ({span})");
                int.TryParse(ends[ends.Length - 1].Trim(), out int longest);
                TestRunner.AssertTrue(longest <= LongestPawnSootTicks,
                    $"the shipped soot wears off within two game days (disappearsAfterTicks up to {longest}, limit {LongestPawnSootTicks})");
                TestRunner.AssertTrue(longest <= RM_PawnSootKernel.MaxSpanTicks,
                    $"the shipped soot lasts no longer than the kernel's longest span (disappearsAfterTicks up to {longest}, kernel {RM_PawnSootKernel.MaxSpanTicks})");
                foreach (XmlNode comp in def.SelectNodes("comps/li"))
                {
                    string cls = comp.Attributes?["Class"]?.Value ?? "";
                    TestRunner.AssertTrue(cls == "HediffCompProperties_Disappears" || cls == "RimMandrake.Ignition.RM_HediffCompProperties_IgnitionSootWashes",
                        $"no comp that could harm ({cls})");
                }
            });
            t.RunCase("soot/pawn_soot_reads_as_soot_not_mud", () =>
            {
                // his words at the Ignition 0.2.0 walk, 2026-12-11: "The sooted effect on the muffalo and Grief person is
                // horrible. Brown spots, looks like mud not soot." The overlay was vanilla's firefoam bubbles tinted 58/52/49.
                // Soot is black to dark grey, a smear or a dusting, not round spots: a neutral near-black tint, and a texture
                // whose dark parts run in streaks (longer one way than the other), with soft edges, lying over most of the
                // pawn. Read over every texel of the tiled texture (it wraps: the seam is read as any neighbour).
                double[] c = RM_PawnSootKernel.Tint;
                double lum = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2], warm = Math.Max(Math.Abs(c[0] - c[1]), Math.Max(Math.Abs(c[1] - c[2]), Math.Abs(c[0] - c[2])));
                double[] a = RM_PawnSootKernel.SmudgeAlpha();
                int n = RM_PawnSootKernel.SmudgeTexSize;
                TestRunner.AssertEqual(n * n, a.Length, "one alpha a texel");
                double maxStep = 0, mean = 0; int dusted = 0, dark = 0;
                // a dark smear is darker than half way from the lightest dusting to full soot (a fixed 0.6 counted every texel
                // of a near-opaque dusting as a smear, and a flat coat would have passed as smears)
                double lightest = 1.0; foreach (double x in a) lightest = Math.Min(lightest, x);
                double smearFrom = lightest + 0.5 * (1.0 - lightest);
                for (int v = 0; v < n; v++)
                    for (int u = 0; u < n; u++)
                    {
                        double x = a[v * n + u];
                        mean += x;
                        if (x >= 0.1) dusted++;
                        if (x >= smearFrom) dark++;
                        maxStep = Math.Max(maxStep, Math.Max(Math.Abs(x - a[v * n + (u + 1) % n]), Math.Abs(x - a[((v + 1) % n) * n + u])));
                    }
                mean /= a.Length;
                double Corr(int du, int dv)
                {
                    double num = 0, den = 0;
                    for (int v = 0; v < n; v++)
                        for (int u = 0; u < n; u++)
                        {
                            double p = a[v * n + u] - mean, q = a[((v + dv) % n) * n + (u + du) % n] - mean;
                            num += p * q; den += p * p;
                        }
                    return den > 0 ? num / den : 1.0;
                }
                int Reach(int du, int dv) { for (int l = 1; l < n / 2; l++) if (Corr(du * l, dv * l) < 0.5) return l; return n / 2; }
                int along = Math.Max(Reach(1, 0), Reach(0, 1)), across = Math.Min(Reach(1, 0), Reach(0, 1));
                double dustShare = (double)dusted / a.Length, darkShare = (double)dark / a.Length;
                Console.WriteLine($"  pawn soot look: tint luminance {lum:F3} (at most 0.15), warmth {warm:F3} (at most 0.01); streaks {along} texels along, {across} across (along at least twice across); steepest step {maxStep:F3} (at most 0.2: an edge spread over five texels or more; a round spot steps 1.0); dusted {dustShare:P0} (at least 60%), dark smears {darkShare:P0} (15%..60%, darker than {smearFrom:F2}); {a.Length} texels");
                TestRunner.AssertTrue(lum <= 0.15 && warm <= 0.01, $"the soot tint {c[0]:F2} {c[1]:F2} {c[2]:F2} is not a neutral near-black: it reads as mud");
                TestRunner.AssertTrue(along >= 2 * across, $"the soot's dark parts are as long as they are wide ({along} vs {across}): round spots, not smears");
                TestRunner.AssertTrue(maxStep <= 0.2, $"the soot has a hard edge (a step of {maxStep:F3} between neighbours): spots, not a dusting");
                TestRunner.AssertTrue(dustShare >= 0.6, $"soot lies over {dustShare:P0} of the pawn: isolated spots, not a dusting");
                TestRunner.AssertTrue(darkShare >= 0.15 && darkShare <= 0.6, $"the dark smears cover {darkShare:P0}: a flat coat or nothing");
                // The judge beside the live game on Steve1 (look LOOK-Ignition-live_game-1-6a20dc, 2026-12-12): "dark smudge
                // streaks ... but the smudging is faint at play zoom". Reading then: the overlay darkened the pawn by 0.85 x
                // mean alpha = about 0.3 on average and 0.15 under the dusting. Then the judge beside the live game (look
                // LOOK-Ignition-live_game-1-ae9fbb, 2026-12-12) saw no soot at a planned 0.85 x 0.59 = 0.50 on average (0.33
                // at the lightest): the capture measured the sooted tunic at 0.68 of the clean one, a darkening of 0.32
                // (northstar/live_pawn_soot_darkening.py), so the game shows about two thirds of the planned opacity. Soot that
                // reads as blackened at play zoom is planned at least 0.75 on average and at least 0.6 at its lightest (the
                // live check then reads the tunic at most half as bright as clean).
                double floorAlpha = lightest;
                double meanDark = RM_PawnSootKernel.TintAlpha * mean, floorDark = RM_PawnSootKernel.TintAlpha * floorAlpha;
                Console.WriteLine($"  pawn soot strength: planned mean darkening {meanDark:F3} (at least 0.75), lightest dusting {floorDark:F3} (at least 0.6)");
                TestRunner.AssertTrue(meanDark >= 0.75 && floorDark >= 0.6, $"the soot darkens the pawn by {meanDark:F2} on average and {floorDark:F2} at its lightest: faint at play zoom, not blackened");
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
