// Units of JawaBenchStationPostsCore.cs (the pure half of the next-station posts on a walk map).
// Prints "U <name> ok" or "U <name> FAIL <why>" per unit and "U-count <n>" last; driven by
// src/RimMandrake/bridgetools/selftest_station_posts.py, which plants one fault per rule and sees its unit go red.
using System;
using System.Collections.Generic;
using System.Linq;
using C = JawaBench.BridgeTools.JawaBenchStationPostsCore;

namespace JawaBench.BridgeTools
{
    internal static class Program
    {
        static int n;

        static void U(string name, Func<string> body)
        {
            n++;
            string why;
            try { why = body(); }
            catch (Exception e) { why = e.GetType().Name + ": " + e.Message; }
            Console.WriteLine("U " + name + (why == null ? " ok" : " FAIL " + why));
        }

        static C.Sign S(string title, int x = 0, int z = 0, string tag = "solowalk") => new C.Sign { Title = title, X = x, Z = z, Tag = tag };

        static string Reads(string title, int number, string name)
        {
            bool got = C.ParseStation(title, out int k, out string nm);
            return got && k == number && nm == name ? null : "'" + title + "' read " + got + " S" + k + " '" + nm + "'";
        }

        static string Order(List<C.Stop> s) => string.Join(" ", s.Select(x => x.IsBoard ? "B@" + x.Index : "S" + x.Number + "@" + x.Index));

        static string Is(string got, string want) => got == want ? null : "got '" + got + "', want '" + want + "'";

        static int Main()
        {
            // every title here stands in a sign sidecar of a real walk save
            U("title_every_form_of_the_walk_signs", () =>
                Reads(">> S5 LOOK: A haboob", 5, "A haboob")
                ?? Reads("S7 PASS: Steel, medicine and a rifle on deep mud", 7, "Steel, medicine and a rifle on deep mud")
                ?? Reads("S4 Bring the machine back one grade", 4, "Bring the machine back one grade")
                ?? Reads(">> S4 (question 1): A steam geyser and an ember bed", 4, "A steam geyser and an ember bed")
                ?? Reads("S2, if you like: The streaks cross every ground", 2, "The streaks cross every ground")
                ?? Reads(">> S14, please look: Red slime under half a roof", 14, "Red slime under half a roof")
                ?? Reads("STATION 6: A raid's loot goes under, yours stays on top", 6, "A raid's loot goes under, yours stays on top")
                ?? Reads("S9", 9, ""));
            U("title_that_is_no_station", () =>
            {
                foreach (string t in new[] { "MAP PART: EDGE CASES", "REGION BUILDS", "WALKRUN 0.7.0: THIS WALK", "SIGN 14 storeroom_bomb_pit AFTER",
                                             "S", "S0 nothing", "STEEL 5", "S4b half", "S12x", "", null })
                    if (C.ParseStation(t, out _, out _)) return "'" + t + "' read as a station";
                return null;
            });
            U("title_name_is_cut_to_the_limit", () =>
            {
                C.ParseStation("STATION 3: " + new string('a', 90), out _, out string nm);
                return nm.Length == C.NameMax && nm.EndsWith("...") ? null : nm.Length + " " + nm;
            });
            U("stops_board_first_then_by_number", () =>
                Is(Order(C.Stops(new[] { S("MOVING DUNES 0.7.0: THIS WALK"), S("WHAT THE MOD DOES"), S("MAP PART: BUILDS"), S("S10, if you like: ten"),
                                         S(">> S2 LOOK: two"), S("S1 one") })), "B@0 S1@5 S2@4 S10@3"));
            U("stops_board_is_the_sign_that_says_this_walk", () =>
                Is(Order(C.Stops(new[] { S("WHAT THE MOD DOES"), S("S1 one"), S("X: THIS WALK"), S("S2 two") })), "B@2 S1@1 S2@3"));
            U("stops_old_board_is_the_first_walk_sign", () =>
                Is(Order(C.Stops(new[] { S("REGION BUILDS"), S("IGNITION: CAPABILITIES"), S("STATION 1: one"), S("STATION 2: two") })), "B@1 S1@2 S2@3"));
            U("stops_without_a_board", () =>
                Is(Order(C.Stops(new[] { S("owner row", tag: "walk_station"), S("STATION 2: b", tag: "walk_station"), S("STATION 1: a", tag: "walk_station") })),
                   "S1@2 S2@1"));
            U("stops_one_number_once", () =>
                Is(Order(C.Stops(new[] { S("STATION 1: x START", tag: "w"), S("STATION 1: x AFTER", tag: "w"), S("STATION 2: y", tag: "w") })), "S1@0 S2@2"));
            U("stops_the_walks_own_tag_wins", () =>
                Is(Order(C.Stops(new[] { S("STATION 1: old", tag: "old"), S("STATION 2: old", tag: "old"), S("STATION 3: old", tag: "old"),
                                         S("A: THIS WALK"), S("S1 new") })), "B@3 S1@4"));
            U("stops_none_on_a_map_with_other_signs", () => C.Stops(new[] { S("orange"), S("4  GROUND CORDS") }).Count == 0 ? null : "stops found");
            U("next_goes_round_to_the_board", () =>
                Is(C.Next(4, 0) + " " + C.Next(4, 2) + " " + C.Next(4, 3) + " " + C.Next(1, 0), "1 3 0 -1"));
            U("back_ends_at_the_board", () => Is(C.Back(4, 3) + " " + C.Back(4, 1) + " " + C.Back(4, 0), "2 0 -1"));
            U("words_on_the_posts", () =>
                Is(C.NextText(new C.Stop { Number = 5, Name = "A haboob" }) + "|" + C.NextText(new C.Stop { Number = 0, Name = "the board" }) + "|"
                   + C.NextText(new C.Stop { Number = 9, Name = "" }) + "|" + C.BackText(new C.Stop { Number = 3, Name = "x" }),
                   "Next: S5  A haboob|Next: the board|Next: S9|Back: S3"));
            // a tour: three walks on three maps of one game, the numbers run on; map 7 holds other signs
            C.Leg Leg(int id, string board, params int[] numbers) => new C.Leg { MapId = id, Mod = C.ModOf(board),
                Stops = C.Stops(new[] { S(board) }.Concat(numbers.Select(k => S("S" + k + " n" + k))).ToList()) };
            var tour = C.Tour(new[] { Leg(7, "orange"), Leg(1, "GRAFFITI 0.3.9: THIS WALK, answer", 4, 5), Leg(0, "JAWA PEOPLE 1.3.8: THIS WALK", 1, 2, 3), Leg(3, "KEPT: THIS WALK", 6) });
            string Way(C.Way w) => w == null ? "none" : w.Leg.MapId + ":" + w.Stop.Short + " '" + w.Text + "'";
            U("tour_maps_go_by_their_lowest_station", () =>
                // the second tour: the map ids run against the station numbers, so the order of the ids is not the answer
                Is(string.Join(" ", tour.Select(l => l.MapId + "=" + l.Mod)), "0=JAWA PEOPLE 1=GRAFFITI 3=KEPT")
                ?? Is(string.Join(" ", C.Tour(new[] { Leg(2, "B: THIS WALK", 4), Leg(9, "A: THIS WALK", 1) }).Select(l => l.MapId)), "9 2"));
            U("tour_last_station_leads_to_the_next_mods_board", () =>
                Is(Way(C.NextWay(tour, 0, 2)) + " " + Way(C.NextWay(tour, 0, 3)) + " " + Way(C.NextWay(tour, 2, 1)),
                   "0:S3 'Next: S3  n3' 1:the board 'Next mod: GRAFFITI' 0:the board 'To the first mod: JAWA PEOPLE'"));
            U("tour_back_from_a_board_is_the_mod_before", () =>
                Is(Way(C.BackWay(tour, 1, 0)) + " " + Way(C.BackWay(tour, 1, 1)) + " " + Way(C.BackWay(tour, 0, 0)), "0:S3 'Back: S3' 1:the board 'Back: the board' none"));
            U("tour_a_board_passes_its_mod", () =>
                Is(Way(C.PassWay(tour, 0, 0)) + " " + Way(C.PassWay(tour, 0, 1)) + " " + Way(C.PassWay(tour, 2, 0)),
                   "1:the board 'Pass this mod, go to: GRAFFITI' none none"));
            U("one_walk_goes_as_it_always_did", () =>
            {
                var one = C.Tour(new[] { Leg(4, "X 1.0: THIS WALK", 1, 2) });
                return Is(Way(C.NextWay(one, 0, 2)) + " " + Way(C.BackWay(one, 0, 0)) + " " + Way(C.PassWay(one, 0, 0)), "4:the board 'Next: the board' none none");
            });
            U("sign_file_of_several_maps_comes_back", () =>
            {
                var file = C.SignFile(new[] { new KeyValuePair<int, List<string>>(2, new List<string> { "1|1|a", "2|2|b" }), new KeyValuePair<int, List<string>>(5, new List<string>()),
                                              new KeyValuePair<int, List<string>>(3, new List<string> { "3|3|c" }) });
                return Is(string.Join(";", C.ReadSignFile(file).Select(m => m.Key + ">" + string.Join(",", m.Value))), "2>1|1|a,2|2|b;3>3|3|c");
            });
            U("sign_file_of_old_still_reads", () =>
                Is(string.Join(";", C.ReadSignFile(new[] { "# map 1", "1|1|a\r", "", "# a note", "2|2|b" }).Select(m => m.Key + ">" + string.Join(",", m.Value)))
                   + " " + string.Join(";", C.ReadSignFile(new[] { "1|1|a" }).Select(m => (m.Key == null ? "here" : "?") + ">" + string.Join(",", m.Value))), "1>1|1|a,2|2|b here>1|1|a"));
            var row = C.Stops(new[] { S("A: THIS WALK", 10, 10), S("S1 a", 50, 10), S("S2 b", 60, 10), S("S3 c", 120, 10) });
            int At(float x, float z, int jumped, int nearestAtJump) => C.At(row, x, z, jumped, ref nearestAtJump);      // one look
            U("at_the_nearest_sign", () => At(118, 12, -1, -1) == 3 && At(9, 9, -1, -1) == 0 ? null : "at " + At(118, 12, -1, -1));
            // the camera of the jump to S1 stands over its scene at x 58: S2's sign is nearer there, and the next key still means S2
            U("at_the_station_jumped_to", () =>
                C.Nearest(row, 58, 10) == 2 && At(58, 10, 1, 2) == 1 && At(62, 10, 1, 2) == 1 ? null : "at " + At(58, 10, 1, 2));
            U("at_another_station_after_he_moved_there", () => At(119, 10, 1, 2) == 3 ? null : "at " + At(119, 10, 1, 2));
            // he jumped to S1, panned to S3 and then to S2, whose sign was the nearest at the jump: he is at S2
            U("at_the_jump_is_forgotten_once_he_left", () =>
            {
                int nearestAtJump = 2;
                int far = C.At(row, 119, 10, 1, ref nearestAtJump), back = C.At(row, 60, 10, 1, ref nearestAtJump);
                return far == 3 && back == 2 ? null : "at " + far + " then " + back;
            });
            U("keys_first_free_pair", () =>
            {
                var pairs = new[] { new[] { "Equals", "Minus" }, new[] { "F8", "F7" }, new[] { "F6", "F5" } };
                return Is(C.FreePair(pairs, k => false) + " " + C.FreePair(pairs, k => k == "Minus") + " " + C.FreePair(pairs, k => k == "Equals" || k == "F7")
                          + " " + C.FreePair(pairs, k => true), "0 1 2 -1");
            });
            U("scene_grows_through_near_things_only", () =>
            {
                var s = C.Scene(100, 100, new[] { new C.Box(104, 98, 3, 3), new C.Box(110, 98, 4, 3), new C.Box(140, 98, 5, 5) });
                return s.xMax == 114 && s.x == 100 - C.MinHalfW ? null : s.x + ".." + s.xMax;
            });
            // a sign is drawn some 13 cells wide: its scene often starts beyond its edge
            U("scene_starts_at_the_edge_of_the_drawn_sign", () =>
            {
                var s = C.Scene(100, 100, new[] { new C.Box(112, 98, 6, 3) });
                return s.xMax == 118 ? null : s.x + ".." + s.xMax;
            });
            // FlowWorks walk, S27: the fountains stand nearer to the board's sign than to the sign of their own station
            // the first tour: pits that stand 20 cells above their sign, and a blue floor that is ground only
            U("scene_that_the_plan_names_is_taken_as_it_stands", () =>
            {
                Func<string, string> named = t => { var b = C.NamedScene(t); return b == null ? "none" : b.Value.x + "," + b.Value.y + "," + b.Value.w + "," + b.Value.h; };
                return Is(named("35,138,80,147") + " " + named(" 4, 5 ,4,5") + " " + named("35,138,80") + " " + named("80,138,35,147") + " " + named("35,147,80,138")
                          + " " + named("a,1,2,3") + " " + named(null), "35,138,46,10 4,5,1,1 none none none none none");
            });
            U("scene_things_never_belong_to_the_board", () =>
                C.Nearest(row, 20, 10) == 0 && C.Nearest(row, 20, 10, true) == 1 ? null : C.Nearest(row, 20, 10) + " " + C.Nearest(row, 20, 10, true));
            string Patches(Func<int, int, int> kind, int max) => string.Join(" ", C.Patches(10, 20, 30, 10, kind, max).Select(b => b.x + "," + b.y + "," + b.w));
            U("patch_of_made_ground_counts_by_rows", () =>
                Is(Patches((x, z) => x >= 12 && x < 15 && z >= 21 && z < 23 || x == 30 && z == 25 ? 7 : 0, 100), "12,21,3 12,22,3 30,25,1"));
            U("patch_as_big_as_a_lake_is_landscape", () =>
                Is(Patches((x, z) => x < 20 ? 7 : x == 20 && z == 24 ? 8 : 0, 99), "20,24,1"));
            // things that touch are one scene: the last column of S27's fountains stood nearer to S25
            string Owned(int stop, params C.Box[] things) => string.Join(" ", C.Owned(row, stop, things).Select(b => b.x + "+" + b.w));
            U("scene_keeps_things_that_touch_together", () =>
                Is(Owned(2, new C.Box(62, 8, 26, 2), new C.Box(88, 8, 8, 2), new C.Box(97, 8, 2, 2)) + "|"
                   + Owned(3, new C.Box(62, 8, 26, 2), new C.Box(88, 8, 8, 2), new C.Box(97, 8, 2, 2)), "62+26 88+8|97+2"));
            U("scene_shared_by_two_stations_shows_at_both", () =>
                Is(Owned(2, new C.Box(70, 8, 18, 2), new C.Box(88, 8, 3, 2), new C.Box(91, 8, 15, 2)) + "|"
                   + Owned(3, new C.Box(70, 8, 18, 2), new C.Box(88, 8, 3, 2), new C.Box(91, 8, 15, 2)), "70+18 88+3 91+15|70+18 88+3 91+15"));
            // S27 of FlowWorks 0.5.6: a ruin to the left of the sign, the dial, and four fountains to the right, 82 cells in all
            U("scene_as_wide_as_the_seven_fountains_is_whole", () =>
            {
                var s = C.Scene(39.5f, 41.5f, new[] { new C.Box(21, 36, 29, 6), new C.Box(54, 44, 1, 1), new C.Box(59, 40, 44, 9) });
                return s.x == 21 && s.xMax == 103 ? null : "x " + s.x + " to " + s.xMax;
            });
            U("scene_of_a_cable_over_the_map_stays_with_the_nearest", () =>
                Is(Owned(1, new C.Box(20, 8, 70, 1), new C.Box(90, 8, 40, 1)), "20+70"));
            U("scene_of_bare_ground_has_a_least_size", () =>
            {
                var s = C.Scene(50, 50, new C.Box[0]);
                return s.w == 2 * C.MinHalfW && s.h == 2 * C.MinHalfH ? null : s.w + "x" + s.h;
            });
            U("scene_is_never_a_whole_colony", () =>
            {
                var s = C.Scene(100, 100, Enumerable.Range(0, 200).Select(i => new C.Box(i, 99, 1, 1)));
                return s.w <= C.SceneMaxW && s.w > 50 ? null : "w " + s.w;
            });
            var sign = new C.Box(-250, -120, 500, 280);
            // the sign and the whole scene inside the part of the screen that the game's bars leave free
            string Inside(C.Box scene, float sx, float sz, C.View v, float W, float H, float l, float r, float t, float b)
            {
                Func<float, float> px = x => W / 2f + (x - v.X) * v.CellPx, py = z => H / 2f - (z - v.Z) * v.CellPx;
                float x0 = Math.Min(px(scene.x), px(sx) + sign.x), x1 = Math.Max(px(scene.xMax), px(sx) + sign.xMax);
                float y0 = Math.Min(py(scene.yMax), py(sz) + sign.y), y1 = Math.Max(py(scene.y), py(sz) + sign.yMax);
                return x0 >= l - 0.1f && x1 <= W - r + 0.1f && y0 >= t - 0.1f && y1 <= H - b + 0.1f ? null
                    : "px " + v.CellPx + ": " + x0 + ".." + x1 + " x " + y0 + ".." + y1;
            }
            U("fit_shows_sign_and_scene", () =>
            {
                var scene = new C.Box(90, 70, 40, 24);
                var v = C.Fit(scene, 100, 100, sign, 1920, 1080, 20, 170, 70, 60, 5, 90);
                return v.Whole ? Inside(scene, 100, 100, v, 1920, 1080, 20, 170, 70, 60) : "not whole at " + v.CellPx;
            });
            U("fit_is_as_close_as_it_can", () =>
            {
                var small = C.Fit(new C.Box(91, 94, 18, 12), 100, 100, sign, 1920, 1080, 20, 170, 70, 60, 5, 90);
                var big = C.Fit(new C.Box(70, 80, 60, 30), 100, 100, sign, 1920, 1080, 20, 170, 70, 60, 5, 90);
                return small.CellPx == C.NearPx && big.CellPx < 32 && big.CellPx > 24 ? null : small.CellPx + " " + big.CellPx;
            });
            U("fit_keeps_to_the_games_zoom_range", () =>
            {
                var v = C.Fit(new C.Box(40, 40, 120, 120), 100, 100, sign, 1920, 1080, 20, 170, 70, 60, 18, 90);
                var near = C.Fit(new C.Box(91, 94, 18, 12), 100, 100, sign, 1920, 1080, 20, 170, 70, 60, 5, 30);
                return v.CellPx == 18 && near.CellPx == 30 ? null : v.CellPx + " " + near.CellPx;
            });
            U("fit_too_big_a_scene_keeps_the_sign", () =>
            {
                var v = C.Fit(new C.Box(0, 0, 250, 250), 20, 240, sign, 1920, 1080, 20, 170, 70, 60, 5, 90);
                float x0 = 960 + (20 - v.X) * v.CellPx + sign.x, y0 = 540 - (240 - v.Z) * v.CellPx + sign.y;
                return !v.Whole && x0 >= 19.9f && x0 + sign.w <= 1750.1f && y0 >= 69.9f && y0 + sign.h <= 1020.1f ? null : "sign at " + x0 + "," + y0;
            });
            var at = new C.Box(400, 300, 300, 200);
            U("place_beside_never_on_the_sign", () =>
            {
                for (int side = 0; side < C.Sides; side++)
                    for (int step = 0; step < C.Steps; step++)
                        if (C.Beside(at, 260, 28, side, step).Overlaps(at)) return "side " + side + " step " + step + " covers the sign";
                return null;
            });
            U("place_open_ground_is_right_below", () =>
            {
                var p = C.Put(at, 260, 28, b => 0);
                return p.Side == 0 && p.Step == 0 && p.Box.y == at.yMax + C.Gap ? null : "side " + p.Side + " step " + p.Step;
            });
            U("place_goes_round_a_creature", () =>
            {
                var beast = new C.Box(380, 480, 340, 120);
                var p = C.Put(at, 260, 28, b => b.Overlaps(beast) ? C.Never : 0);
                return p.Clear && !p.Box.Overlaps(beast) ? null : "side " + p.Side + " step " + p.Step;
            });
            U("place_prefers_ground_to_a_building", () =>
            {
                var wall = new C.Box(300, 500, 600, 40);
                var p = C.Put(at, 260, 28, b => b.Overlaps(wall) ? 9 : 0);
                return !p.Box.Overlaps(wall) ? null : "on the wall";
            });
            U("place_none_is_said", () => !C.Put(at, 260, 28, b => C.Never).Clear ? null : "a covered place read clear");
            U("place_stays_while_it_is_clear", () =>
            {
                var kept = C.Put(at, 260, 28, b => 0, 3, 1);
                var moved = C.Put(at, 260, 28, b => b.y < at.y ? C.Never : 0, 3, 1);
                return kept.Side == 3 && kept.Step == 1 && moved.Side == 0 ? null : kept.Side + " " + moved.Side;
            });
            Console.WriteLine("U-count " + n);
            return 0;
        }
    }
}
