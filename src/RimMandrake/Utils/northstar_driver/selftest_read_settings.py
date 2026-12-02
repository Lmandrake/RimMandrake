"""selftest: site.read_settings, site.setting_equals, and site.setting_restored handle game-printed floats ("1" vs 1.0),
case-insensitive bools ("true" vs True), and dropped/null empty string replies (None vs "")."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from northstar_driver import site  # noqa: E402


class FakeSession:
    def __init__(self, values, fail_first_get=False, ignore_set=False, omit_empty=False):
        self.values = dict(values)
        self.fail_first_get = fail_first_get
        self.ignore_set = ignore_set
        self.omit_empty = omit_empty
        self.gets = 0

    def call(self, tool, **kw):
        f = kw["field"]
        if kw.get("action") == "set":
            if not self.ignore_set:
                v = str(kw["value"])
                # mirror RimWorld C# formatting: 1.0 -> "1", True -> "true", "" -> None/omitted
                if v == "1.0":
                    v = "1"
                elif v == "True":
                    v = "true"
                elif v == "":
                    v = None
                self.values[f] = v
            return {"success": True}
        self.gets += 1
        if self.fail_first_get and self.gets == 1:
            return {"success": False, "message": "simulated unreadable prior"}
        v = self.values.get(f)
        if v is None and self.omit_empty:
            return {"success": True}
        return {"success": True, "value": v}


def main():
    checks = []

    def ok(name, cond, detail=""):
        checks.append(bool(cond))
        print("%-5s %s%s" % ("PASS" if cond else "FAIL", name, (" -- %s" % detail) if detail and not cond else ""))

    eq = site.setting_equals
    cases = [("1", 1.0, True), ("3", 3.0, True), ("60", 60.0, True), ("0.25", 0.25, True), ("1.5", 1.0, False),
             ("True", True, True), ("False", True, False), ("true", True, True), ("7", 7, True), ("x", 1.0, False),
             (None, 1.0, False), ("abc", "abc", True), (None, "", True), ("", "", True), (None, "abc", False)]
    fails = [(g, w) for g, w, want in cases if eq(g, w) != want]
    ok("setting_equals handles float, bool, string, and null empty string", not fails, str(fails))

    expect = {"stormDoseMultiplier": 1.0, "gripperTheftMtbHours": 3.0, "enableStorms": True,
              "middenshellLureRange": 60.0, "crossBiomeBiomeList": ""}
    game = FakeSession({"stormDoseMultiplier": "1", "gripperTheftMtbHours": "3", "enableStorms": "True",
                        "middenshellLureRange": "60", "crossBiomeBiomeList": None})
    got = site.read_settings(game, "T", expect)
    ok("read_settings accepts null empty string default", got == {}, str(got))

    game_omit = FakeSession(game.values, omit_empty=True)
    got_omit = site.read_settings(game_omit, "T", expect)
    ok("read_settings accepts omitted empty string default", got_omit == {}, str(got_omit))

    off = FakeSession(dict(game.values, gripperTheftMtbHours="4", crossBiomeBiomeList="Desert"))
    got_off = site.read_settings(off, "T", expect)
    ok("read_settings reports mismatches", got_off == {"gripperTheftMtbHours": "4", "crossBiomeBiomeList": "Desert"},
       str(got_off))

    # setting_restored: float default (1.0 -> reads back "1")
    s_float = FakeSession({"mult": "1"}, fail_first_get=True)
    try:
        with site.setting_restored(s_float, "T", "mult", 1.0):
            s_float.call("jawa/mod_settings_field", typeName="T", action="set", field="mult", value="2.5")
        ok("setting_restored accepts float read-back '1' for 1.0", s_float.values["mult"] == "1", str(s_float.values))
    except Exception as ex:
        ok("setting_restored accepts float read-back '1' for 1.0", False, str(ex))

    # setting_restored: bool default (True -> reads back "true")
    s_bool = FakeSession({"flag": "true"}, fail_first_get=True)
    try:
        with site.setting_restored(s_bool, "T", "flag", True):
            s_bool.call("jawa/mod_settings_field", typeName="T", action="set", field="flag", value="false")
        ok("setting_restored accepts bool read-back 'true' for True", s_bool.values["flag"] == "true", str(s_bool.values))
    except Exception as ex:
        ok("setting_restored accepts bool read-back 'true' for True", False, str(ex))

    # setting_restored: empty-string prior (None on bridge) restores to "", even if default is non-empty
    s_empty = FakeSession({"biomeList": None})
    try:
        with site.setting_restored(s_empty, "T", "biomeList", "Fallback"):
            s_empty.call("jawa/mod_settings_field", typeName="T", action="set", field="biomeList", value="Desert")
        ok("setting_restored restores empty-string prior (None) to ''", s_empty.values["biomeList"] is None,
           str(s_empty.values))
    except Exception as ex:
        ok("setting_restored restores empty-string prior (None) to ''", False, str(ex))

    # negative control: a restore write that does not take still raises AssertionError
    s_stuck = FakeSession({"mult": "2"}, ignore_set=True)
    threw = False
    try:
        with site.setting_restored(s_stuck, "T", "mult", 1.0):
            s_stuck.values["mult"] = "9"
    except AssertionError:
        threw = True
    ok("setting_restored fails when restore does not take", threw)

    print("selftest_read_settings: %d/%d passed" % (sum(checks), len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
