// Units of JawaBenchStationButtonsCore.cs (the pure half of the buttons of a walk station).
// Prints "U <name> ok" or "U <name> FAIL <why>" per unit and "U-count <n>" last; driven by
// src/RimMandrake/bridgetools/selftest_station_buttons.py, which plants one fault per rule and sees its unit go red.
using System;
using System.Collections.Generic;
using System.Linq;
using C = JawaBench.BridgeTools.JawaBenchStationButtonsCore;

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

        static string Is(object got, object want) => Equals(got, want) ? null : "got '" + got + "', want '" + want + "'";

        static List<C.Button> Read(string field)
        {
            string why = C.Parse(field, out List<C.Button> b, out _);
            if (why != null) throw new Exception("refused: " + why);
            return b;
        }

        static string Refused(string field, string part)
        {
            string why = C.Parse(field, out _, out _);
            return why == null ? "'" + field + "' was taken" : why.Contains(part) ? null : "said '" + why + "'";
        }

        static int Main()
        {
            const string devil = "Start a dust devil~action:Windswept/Wind: dust devil on this place@65,137;Reset this station~action:Windswept/Wind: end the haboob~reset:50,126,80,148";
            U("a_station_of_two_buttons", () =>
            {
                var b = Read(devil);
                return Is(b.Count, 2) ?? Is(b[0].Label, "Start a dust devil") ?? Is(b[0].Steps.Count, 1) ?? Is(b[0].Steps[0].Name, "Windswept/Wind: dust devil on this place")
                    ?? Is(b[0].Steps[0].HasCell, true) ?? Is(b[0].Steps[0].X + "," + b[0].Steps[0].Z, "65,137") ?? Is(b[1].Steps.Count, 2);
            });
            U("a_reset_names_its_ground", () =>
            {
                var s = Read(devil)[1].Steps[1];
                return Is(s.Kind, C.Kind.Reset) ?? Is(s.X + "," + s.Z + "," + s.X2 + "," + s.Z2, "50,126,80,148");
            });
            U("only_the_reset_button_resets", () => Is(Read(devil)[0].Resets, false) ?? Is(Read(devil)[1].Resets, true));
            U("an_action_without_a_place", () =>
            {
                var s = Read("Go~action:Windswept/Wind: end the haboob")[0].Steps[0];
                return Is(s.HasCell, false) ?? Is(s.Name, "Windswept/Wind: end the haboob");
            });
            U("a_press_names_the_button_of_a_thing", () =>
            {
                var s = Read("Light the grass~press:Light this fire again@150,201")[0].Steps[0];
                return Is(s.Kind, C.Kind.Press) ?? Is(s.Name, "Light this fire again") ?? Is(s.X + "," + s.Z, "150,201");
            });
            U("a_press_without_its_thing_is_refused", () => Refused("Go~press:Light this fire again", "LABEL@x,z") ?? Refused("Go~press:@1,2", "LABEL@x,z"));
            U("marks_inside_a_name_come_back", () =>
            {
                var b = Read("50%25 more%3B now%7E~action:Cat/A%40B%7CC%3DD@1,2~setting:My.Mod.Type.field=a%3Bb");
                return Is(b[0].Label, "50% more; now~") ?? Is(b[0].Steps[0].Name, "Cat/A@B|C=D") ?? Is(b[0].Steps[1].Value, "a;b");
            });
            U("a_setting_names_type_field_and_value", () =>
            {
                var s = Read("On~setting:RimMandrake.MovingDunes.MovingDunesSettings.windTakesOffMap=True")[0].Steps[0];
                return Is(s.Kind, C.Kind.Setting) ?? Is(s.Name, "RimMandrake.MovingDunes.MovingDunesSettings.windTakesOffMap") ?? Is(s.Value, "True");
            });
            U("a_station_is_known_by_its_number", () => Is(C.Station(">> S1 (question 1): A dust devil", 65, 120), "S1") ?? Is(C.Station("S2, if you like: The streaks", 1, 2), "S2")
                ?? Is(C.Station("Some sign", 65, 120), "65,120"));
            U("no_field_is_no_button", () => Is(Read("").Count, 0) ?? Is(Read(null).Count, 0));
            U("the_named_object_shows_them_too", () =>
            {
                string why = C.Parse("@66,121;Go~reset:1,1,2,2", out var b, out int[] at);
                return why ?? Is(b.Count, 1) ?? Is(at[0] + "," + at[1], "66,121") ?? Refused("@66;Go~reset:1,1,2,2", "@x,z");
            });
            U("a_button_that_does_nothing_is_refused", () => Refused("Start", "no step"));
            U("a_button_without_a_label_is_refused", () => Refused("~reset:1,1,2,2", "no label"));
            U("two_buttons_of_one_label_are_refused", () => Refused("Go~reset:1,1,2,2;Go~reset:1,1,2,2", "two buttons"));
            U("an_action_without_its_category_is_refused", () => Refused("Go~action:Wind", "CATEGORY/NAME"));
            U("a_place_that_is_no_cell_is_refused", () => Refused("Go~action:A/B@here", "x,z"));
            U("a_reset_without_ground_is_refused", () => Refused("Go~reset:", "x1,z1,x2,z2") ?? Refused("Go~reset:9,9,1,1", "x1,z1,x2,z2"));
            U("a_setting_without_a_value_is_refused", () => Refused("Go~setting:A.b", "TYPE.FIELD=VALUE") ?? Refused("Go~setting:b=1", "TYPE.FIELD=VALUE"));
            U("an_unknown_step_is_refused", () => Refused("Go~dance:1", "no step (action"));

            var names = new List<string> { "Windswept/Wind: start a short haboob (an hour's rise)", "Windswept/Wind: start a haboob of its natural length",
                                           "Windswept/Wind: end the haboob", "General/Kill", "General/Kill all" };
            U("the_same_name_is_meant_first", () => Is(C.Match(names, "General/kill", out _), 3));
            U("the_start_of_one_name_is_enough", () => Is(C.Match(names, "Windswept/Wind: start a short haboob", out _), 0));
            U("the_start_of_two_names_is_refused", () => Is(C.Match(names, "Windswept/Wind: start a", out string why), -1) ?? (why.StartsWith("2 ") ? null : why));
            U("an_unknown_action_is_refused", () => Is(C.Match(names, "Windswept/Wind: sing", out string why), -1) ?? (why.Contains("no loaded mod") ? null : why));

            var presses = new List<C.Press> { new C.Press { Station = "S10", Tick = 100 }, new C.Press { Station = "S12", Tick = 200 }, new C.Press { Station = "S10", Tick = 300 } };
            U("what_came_after_its_press_is_its_doing", () => Is(C.Brought(presses, "S10", 150), true) ?? Is(C.Brought(presses, "S10", 300), true));
            U("what_came_after_anothers_press_is_not", () => Is(C.Brought(presses, "S10", 250), false) ?? Is(C.Brought(presses, "S12", 250), true));
            U("what_came_before_any_press_is_nobodys", () => Is(C.Brought(presses, "S10", 99), false) ?? Is(C.Brought(new List<C.Press>(), "S10", 5), false));

            var same = new List<C.Press> { new C.Press { Station = "S1", Tick = 100, Thing = 500, Condition = 7 }, new C.Press { Station = "S2", Tick = 100, Thing = 520, Condition = 9 } };
            U("two_presses_at_one_tick_keep_their_own", () => Is(C.Brought(same, "S1", 100, 510), true) ?? Is(C.Brought(same, "S2", 100, 510), false)
                ?? Is(C.Brought(same, "S2", 100, 520), true) ?? Is(C.Brought(same, "S1", 100, 520), false));
            U("a_condition_goes_by_its_own_count", () => Is(C.Brought(same, "S1", 100, 8, true), true) ?? Is(C.Brought(same, "S2", 100, 9, true), true)
                ?? Is(C.Brought(same, "S1", 100, 9, true), false));
            U("an_older_thing_of_a_later_tick_is_the_last_presss", () => Is(C.Brought(same, "S2", 101, 3), true) ?? Is(C.Brought(same, "S1", 100, 3), false));
            U("one_setting_of_two_stations_comes_back_to_the_first_value", () =>
            {
                string wrong = null;
                foreach (string first in new[] { null, "S1", "S2" })
                {
                    var c = new C.Changed();
                    int v = 0;
                    c.Keep("S1", "A.b", () => v = 0); v = 1;
                    c.Keep("S2", "A.b", () => v = 1); v = 2;
                    c.Back(first);
                    c.Back(null);
                    wrong = wrong ?? Is(v, 0);
                }
                return wrong;
            });
            U("a_station_puts_back_only_its_own_settings", () =>
            {
                var c = new C.Changed();
                int a = 1, b = 1;
                c.Keep("1:S1", "A.a", () => a = 0);
                c.Keep("1:S10", "A.b", () => b = 0);
                c.Back("1:S1");
                return Is(a + "," + b, "0,1");
            });
            U("a_tool_without_its_place_is_refused", () => Is(C.PlaceFault("General/Kill", false, true, false)?.Contains("needs a cell"), true)
                ?? Is(C.PlaceFault("General/Kill", false, true, true), null) ?? Is(C.PlaceFault("Cat/Go", false, false, false), null));
            U("a_world_tool_is_refused", () => Is(C.PlaceFault("Cat/World", true, false, true)?.Contains("world map"), true));
            Console.WriteLine("U-count " + n);
            return 0;
        }
    }
}
