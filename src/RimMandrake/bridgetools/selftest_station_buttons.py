#!/usr/bin/env python3
"""Selftest: the buttons of a walk station (JawaBenchStationButtonsCore.cs and its game half, JawaBenchStationButtons.cs and
JawaBenchStationReset.cs).

Line RIMMANDRAKE_WALK_STATIONS_CARRY_BUTTONS_TO_START_AND_TO_RESET. The user, 2027-01-01: "please include the objects I can click on to
"start dust devil / reset this station" like you did with ignition, rather than debug actions alone. Search the menu sucks."

Checks: (1) every unit of StationButtonsSelfTest passes on the production core; (2) each planted fault turns its named unit red; (3) the
game half keeps the promises that only its source shows. No game, no bridge. Without dotnet.exe it FAILS as UNMEASURED. The live half:
prove_station_buttons.py.
Run: python3 src/RimMandrake/bridgetools/selftest_station_buttons.py [--no-plants]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_station_posts as P  # noqa: E402  the build of a harness, and the source checks

CORE = "JawaBenchStationButtonsCore.cs"
PROJ = os.path.join(HERE, "StationButtonsSelfTest", "StationButtonsSelfTest.csproj")
N_UNITS = 33
BUTTONS, RESET, LABELS = "JawaBenchStationButtons.cs", "JawaBenchStationReset.cs", "JawaBenchReviewLabels.cs"

PLANTS = [
    ("s.Z = c[1];", "s.Z = c[0];", "a_station_of_two_buttons"),
    ("kind == \"press\" ? Kind.Press : Kind.Action", "Kind.Action", "a_press_names_the_button_of_a_thing"),
    ("if (s.Name.Length == 0 || !s.HasCell) return", "if (false) return", "a_press_without_its_thing_is_refused"),
    ("Z2 = n[3]", "Z2 = n[1]", "a_reset_names_its_ground"),
    ("Steps.Any(s => s.Kind == Kind.Reset)", "Steps.Count > 0", "only_the_reset_button_resets"),
    ("s.HasCell = true;", "", "a_station_of_two_buttons"),
    ("b.Append((char)c);", "b.Append(text[i]);", "marks_inside_a_name_come_back"),
    ("Value = Plain(rest.Substring(eq + 1))", "Value = Plain(rest.Substring(eq))", "a_setting_names_type_field_and_value"),
    ("if (raw.Trim().Length == 0) continue;", "", "no_field_is_no_button"),
    ("at = Numbers(raw.Trim().Substring(1), 2);", "at = new int[2];", "the_named_object_shows_them_too"),
    ("? \"S\" + number", "? \"S1\"", "a_station_is_known_by_its_number"),
    ("if (parts.Length < 2) return", "if (false) return", "a_button_that_does_nothing_is_refused"),
    ("if (b.Label.Length == 0) return", "if (false) return", "a_button_without_a_label_is_refused"),
    ("if (buttons.Any(o => o.Label == b.Label)) return", "if (false) return", "two_buttons_of_one_label_are_refused"),
    ("if (slash <= 0 || slash == s.Name.Length - 1) return", "if (false) return", "an_action_without_its_category_is_refused"),
    ("if (n == null || n[2] < n[0] || n[3] < n[1]) return", "if (n == null) return", "a_reset_without_ground_is_refused"),
    ("if (eq < 0 || name.LastIndexOf('.') <= 0 || name.EndsWith(\".\")) return", "if (eq < 0) return", "a_setting_without_a_value_is_refused"),
    ("{ same = i; break; }", "{ }", "the_same_name_is_meant_first"),
    ("if (count == 1) return begins;", "", "the_start_of_one_name_is_enough"),
    ("if (count == 1) return begins;", "if (count > 0) return begins;", "the_start_of_two_names_is_refused"),
    ("if (p.Tick < tick || p.Tick == tick && id >= (condition ? p.Condition : p.Thing)) last = p.Station;", "last = p.Station;", "what_came_before_any_press_is_nobodys"),
    ("id >= (condition ? p.Condition : p.Thing)", "true", "two_presses_at_one_tick_keep_their_own"),
    ("(condition ? p.Condition : p.Thing)", "p.Thing", "a_condition_goes_by_its_own_count"),
    ("p.Tick < tick ||", "", "an_older_thing_of_a_later_tick_is_the_last_presss"),
    ("one.By.Add(station);", "one.By.Add(station); one.Back = putBack;", "one_setting_of_two_stations_comes_back_to_the_first_value"),
    ("|| _settings[k].By.Contains(station)", "|| true", "a_station_puts_back_only_its_own_settings"),
    ("if (onCell && !hasCell) return", "if (false) return", "a_tool_without_its_place_is_refused"),
    ("if (onWorld) return", "if (false) return", "a_world_tool_is_refused"),
    ("return last != null && last == station;", "return last != null;", "what_came_after_anothers_press_is_not"),
]

WIRING = [
    (LABELS, "the sign line keeps the buttons", r"f\.Length > 8", True),
    (LABELS, "a click on a sign is read before the game's own", r"ClickPrefix\(\)[\s\S]{0,400}JawaBenchStationButtons\.OnInput\(\)", True),
    (LABELS, "another save or game forgets what this one remembered", r"LoadPrefix[\s\S]{0,400}JawaBenchStationReset\.Forget\(\)", True),
    (BUTTONS, "every name is looked up when the sign is placed", r"string Bind\([\s\S]*FindAct\(s\.Name[\s\S]*FindSetting\(s\.Name[\s\S]*label\.Buttons = buttons;", True),
    (BUTTONS, "the button of a thing is looked up when the sign is placed", r"string Bind\([\s\S]*FindCommand\(map, s[\s\S]*label\.Buttons = buttons;", True),
    (BUTTONS, "a button that is off says so and is not pressed", r"if \(c\.Disabled\) return[\s\S]{0,200}c\.ProcessInput\(", True),
    (BUTTONS, "a sign under a window does not answer", r"GetWindowAt\(", True),
    (BUTTONS, "a chosen order or a debug tool keeps its click", r"SelectedDesignator != null[\s\S]{0,160}IsTargeting[\s\S]{0,160}curTool != null", True),
    (BUTTONS, "a reset made of steps shows the picture and the words of a reset", r"bool putsBack = b\.Resets \|\| b\.Label\.StartsWith\(\"Reset\"[\s\S]*defaultDesc = \(putsBack \?[\s\S]*Get\(putsBack \?", True),
    (BUTTONS, "the buttons are the game's own commands", r"GizmoGridDrawer\.DrawGizmoGrid\(", True),
    (BUTTONS, "the place of an action is given back after the press", r"finally\s*\{\s*_cell = null;", True),
    (BUTTONS, "no setting is written to his settings file", r"\.Write\(\)|WriteSettings", False),
    (RESET, "a reset writes no settings file either", r"\.Write\(\)|WriteSettings", False),
    (LABELS, "the sign line is written with the buttons", r"string OpLine\([\s\S]*?\+ \(l\.ButtonsRaw == null \? \"\" : \"\|\" \+ l\.ButtonsRaw\);", True),
    (LABELS, "a sign that is read or placed is bound to its buttons", r"string AddOp\([\s\S]*?JawaBenchStationButtons\.Bind\(map, label,", True),
    (BUTTONS, "binding a sign asks for the picture of its ground", r"string Bind\([\s\S]*?label\.Buttons = buttons;[\s\S]*?Kind == Core\.Kind\.Reset\)\)\s*JawaBenchStationReset\.Remember\(map, StationOf\(label\), AreaOf\(s\)\);", True),
    (RESET, "the picture that is asked for is taken", r"void Remember\([^)]*\)\s*\{[^}]*Pictures\[Key\(station, area\)\] = Look\(map, station, area\);", True),
    (RESET, "a thing that is gone comes back as itself", r"ForceSetStateToUnspawned\(\)", True),
    (RESET, "what the reset took up itself is not taken for a mod's", r"Limbo\(Thing t\) => !Loose\.Contains\(t\)[\s\S]*Loose\.Add\(t\);[\s\S]*Loose\.Add\(p\);", True),
    (RESET, "what comes while the reset runs goes too", r"Place\(k, map, pic, gaps\)[\s\S]*Clear\(map, pic\)[\s\S]*Sky\(map, pic\)", True),
    (RESET, "what a mod keeps to itself is copied, never torn from it", r"Limbo\(", True),
    (BUTTONS, "a tool without its place is refused when the sign is placed", r"string Bind\([\s\S]*?bad = PlaceFault\(act\.Name, TypeOf\(act\), s\);[\s\S]*?label\.Buttons = buttons;[\s\S]*Core\.PlaceFault\(", True),
    (BUTTONS, "an action that cannot run from a button is refused when the sign is placed", r"string Bind\([\s\S]*?Runnable\(act, TypeOf\(act\),[\s\S]*?label\.Buttons = buttons;[\s\S]*string Runnable\([\s\S]*goPawn == null : go == null", True),
    (BUTTONS, "a place outside the map is refused when the sign is placed", r"string Bind\([\s\S]*?at\[0\], 0, at\[1\]\)\.InBounds\(map\)[\s\S]*?s\.X, 0, s\.Z\)\.InBounds\(map\)[\s\S]*?s\.X2, 0, s\.Z2\)\.InBounds\(map\)[\s\S]*?label\.Buttons = buttons;", True),
    (BUTTONS, "the place of an action is set before it runs", r"if \(s\.HasCell\) _cell = cell;\s*if \(!onPawns\) go\(\);[\s\S]{0,400}goPawn\(p\)", True),
    (BUTTONS, "a reset puts its station's settings back", r"else\s*\{\s*SettingsBack\(station\);\s*why = JawaBenchStationReset\.Restore", True),
    (BUTTONS, "a changed setting is remembered by its own name", r"Before\.Keep\(station, field\.DeclaringType\.FullName \+ \"\.\" \+ field\.Name,", True),
    (RESET, "a press is marked in the count of things and of conditions", r"new Core\.Press \{[^}]*Thing = Find\.UniqueIDsManager\.GetNextThingID\(\), Condition = Find\.UniqueIDsManager\.GetNextGameConditionID\(\)", True),
    (RESET, "what came is asked by its own number", r"t\.spawnedTick, t\.thingIDNumber\)[\s\S]*c\.startTick, c\.uniqueID, true\)", True),
    (RESET, "the corpse of an older one is not new", r"foreach \(Thing t in On\(map, pic\.Area\)\)\s*if \([^\n]*!\(t is Corpse \w+ && \w+\.InnerPawn != null && Ours\(\w+\.InnerPawn\)\)", True),
]

# the promises of design/specs/2027-01-01-station-buttons/boundary.md, each by its name: the units and the source checks that hold it
RESULTS = {}


def held(*names):
    return ["%s: %s" % (n, RESULTS.get(n, "no check of this name")) for n in names if RESULTS.get(n) != "ok"]


def t_a_wrong_button_is_refused_when_the_sign_is_placed():
    return held("an_unknown_action_is_refused",
                "a_button_that_does_nothing_is_refused",
                "the_start_of_two_names_is_refused",
                "a_tool_without_its_place_is_refused",
                "a_world_tool_is_refused",
                "a tool without its place is refused when the sign is placed",
                "an action that cannot run from a button is refused when the sign is placed",
                "a place outside the map is refused when the sign is placed",
                "every name is looked up when the sign is placed",
                "the button of a thing is looked up when the sign is placed")


def t_a_station_is_known_by_the_number_on_its_sign():
    return held("a_station_is_known_by_its_number")


def t_a_click_on_the_sign_shows_the_commands():
    return held("a click on a sign is read before the game's own",
                "the buttons are the game's own commands",
                "a sign under a window does not answer",
                "a chosen order or a debug tool keeps its click")


def t_an_action_gets_the_place_of_its_button():
    return held("a_station_of_two_buttons", "the place of an action is set before it runs", "the place of an action is given back after the press")


def t_a_press_does_what_the_button_of_the_thing_does():
    return held("a_press_names_the_button_of_a_thing", "a_press_without_its_thing_is_refused", "a button that is off says so and is not pressed")


def t_reset_brings_back_the_thing_itself():
    return held("a_reset_names_its_ground", "a thing that is gone comes back as itself", "what the reset took up itself is not taken for a mod's",
                "a reset puts its station's settings back", "a changed setting is remembered by its own name",
                "a sign that is read or placed is bound to its buttons", "binding a sign asks for the picture of its ground",
                "the picture that is asked for is taken",
                "one_setting_of_two_stations_comes_back_to_the_first_value", "a_station_puts_back_only_its_own_settings")


def t_reset_takes_away_only_what_came_since():
    return held("what_came_after_its_press_is_its_doing",
                "what_came_after_anothers_press_is_not",
                "what_came_before_any_press_is_nobodys",
                "two_presses_at_one_tick_keep_their_own",
                "a_condition_goes_by_its_own_count",
                "an_older_thing_of_a_later_tick_is_the_last_presss",
                "a press is marked in the count of things and of conditions",
                "what came is asked by its own number",
                "the corpse of an older one is not new",
                "what comes while the reset runs goes too")


def t_no_setting_is_written_to_his_settings_file():
    return held("no setting is written to his settings file", "a reset writes no settings file either")


def t_the_buttons_come_back_with_the_save():
    return held("the sign line keeps the buttons", "the sign line is written with the buttons",
                "a sign that is read or placed is bound to its buttons", "marks_inside_a_name_come_back")


def main(argv):
    fails, plants = [], "--no-plants" not in argv
    try:
        core = P.read(os.path.join(P.CS, CORE))
        clean = P.units(core, CORE, PROJ, N_UNITS)
    except (OSError, P.Unmeasured) as e:
        print("selftest_station_buttons: UNMEASURED: %s" % e)
        return 1
    fails += ["unit %s on the production core: %s" % (n, r) for n, r in sorted(clean.items()) if r != "ok"]
    RESULTS.update(clean)
    RESULTS.update({row[1]: "; ".join(P.wiring([row])) or "ok" for row in WIRING})
    fails += ["source: %s" % RESULTS[row[1]] for row in WIRING if RESULTS[row[1]] != "ok"]
    tests = (t_a_wrong_button_is_refused_when_the_sign_is_placed,
             t_a_station_is_known_by_the_number_on_its_sign,
             t_a_click_on_the_sign_shows_the_commands,
             t_an_action_gets_the_place_of_its_button,
             t_a_press_does_what_the_button_of_the_thing_does,
             t_reset_brings_back_the_thing_itself,
             t_reset_takes_away_only_what_came_since,
             t_no_setting_is_written_to_his_settings_file,
             t_the_buttons_come_back_with_the_save)
    fails += ["promise %s: %s" % (t.__name__, "; ".join(t())) for t in tests if t()]
    fails += P.plant_faults(core, PLANTS, CORE, PROJ, N_UNITS) if plants else []
    for f in fails:
        print("  FAIL " + f)
    print("selftest_station_buttons: %s (%d units, %d plants, %d source checks, %d promises)" % (
        "FAIL" if fails else "PASS", len(clean), len(PLANTS) if plants else 0, len(WIRING), len(tests)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
