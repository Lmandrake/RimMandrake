#!/usr/bin/env python3
"""selftest_sitting_step.py - the sitting stepper against a fake game (design/specs/2026-12-14-sitting-stepper/boundary.md).

A fake driver proves the stepper's protocol: what it reads, the order of its steps, its pause acts, its verdicts and its
log. It never proves what RimWorld does during a step.
"""
import json
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sitting_step as S  # noqa: E402

MOD = "FakeMod"
PLAN = """# Live plan: FakeMod 0.1.0

version: 0.1.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| `yard_one` | sc_lamp_glow, sc_wire_sag | lamp_glows, wire_sags | the lamp glows and the wire sags | the lamp stays dark |
| `yard_two` | sc_far | far_bar | far reads | far fails |

## Matrix

| bar | decided by |
|---|---|
| lamp_glows | yard_one |
| wire_sags | yard_one |
| far_bar | yard_two |
"""
TABLE = {"tests": {
    "sc_lamp_glow": {"kind": "live_minimal", "stage": "6", "for_bar": "lamp_glows", "entry": "scene_lamp_glow",
                     "command": "python.exe src\\FakeMod\\validation.py --scene scene_lamp_glow   (minimal list)",
                     "observes": "the lamp glows green when powered"},
    "sc_wire_sag": {"kind": "live_minimal", "stage": "6", "for_bar": "wire_sags", "entry": "scene_wire_sag",
                    "command": "python3 src/FakeMod/validation.py (game up, bridge held)", "observes": "the wire sags"},
    "sc_far": {"kind": "live_minimal", "stage": "6", "command": "bridge: src/FakeMod/far.py read", "observes": "far"},
}}
SCRIPT = """import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--live", action="store_true")
ap.add_argument("--scene")
ONE_SCENES = ("scene_wire_sag", "scene_lamp_glow")
"""
SAVE = "SITTING_FakeMod_1_yard_one_lamp_glow"


def rws(mods=("ludeon.rimworld", "mandrake.rm.fakemod"), cam=(40, 60)):
    return ("<savegame><meta><modIds>%s</modIds></meta><game><maps><li><rememberedCameraPos>\n"
            "<rootPos>(%s.5, 26.8, %s.5)</rootPos>\n<rootSize>24</rootSize>\n</rememberedCameraPos></li></maps></game>"
            "</savegame>" % ("".join("<li>%s</li>" % m for m in mods), cam[0], cam[1]))


class Fake(object):
    """A game: a clock that runs while unpaused, a loaded save with an epoch, and scripted commands."""

    def __init__(self, saves_dir, loaded=None, running=("ludeon.rimworld", "mandrake.rm.fakemod"), cmd=None,
                 reload_in_cmd=False):
        self.game, self.dir = "ArchSmall", saves_dir
        self.tick, self.paused, self.save, self.epoch = 1000, False, loaded, 1
        self.running, self.cmd, self.reload_in_cmd = list(running), cmd or (lambda argv: (0, "%s: PASS" % argv[-1])), reload_in_cmd
        self.calls, self.commands, self.t = [], [], 0.0

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "rimworld/get_game_info":
            if not self.paused:
                self.tick += 7
            return {"ticksGame": self.tick, "isPaused": self.paused}
        if tool == "rimworld/pause_game":
            self.paused = bool(kw.get("pause"))
        elif tool == "rimworld/set_time_speed":
            self.paused = kw.get("speed") == 0
        elif tool == "jawa/companion_handshake":
            return {"game": {"save": self.save, "epoch": self.epoch, "programState": "Playing"}}
        elif tool == "jawa/running_mods":
            return {"packageIds": [{"packageId": m} for m in self.running]}
        elif tool == "rimworld/load_game_ready":
            self.save, self.epoch, self.paused = kw["saveName"], self.epoch + 1, False
            return {"success": True}
        elif tool == "jawa/list_pawns":
            return {"pawns": [{"label": "rat", "hostile": True}]}
        elif tool == "rimworld/get_camera_state":
            return {"viewRect": {"width": 31, "height": 17}}
        return {}

    def claim(self, purpose, with_owner=None):
        return True, "ArchSmall: held"

    def saves_dir(self):
        return self.dir

    def fetch(self, where, src, dst):
        shutil.copy2(src, dst)

    def answer_windows(self):
        return [], []

    def command(self, argv, purpose, with_owner=None, say=print):
        self.commands.append(list(argv))
        self.paused = False
        self.tick += 900
        if self.reload_in_cmd:
            self.epoch += 1
        return self.cmd(argv)

    def now(self):
        self.t += 0.5
        return self.t

    def sleep(self, s):
        if not self.paused:
            self.tick += 120

    def clock(self):
        return "3:00:00 PM PST"


class World(object):
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="sitting_step_")
        v = os.path.join(self.root, "design", "concepts", MOD, "version")
        os.makedirs(v)
        open(os.path.join(v, "live_plan.md"), "w").write(PLAN)
        json.dump(TABLE, open(os.path.join(v, "test_table.json"), "w"))
        os.makedirs(os.path.join(self.root, "src", "FakeMod"))
        open(os.path.join(self.root, "src", "FakeMod", "validation.py"), "w").write(SCRIPT)
        self.other = os.path.join(self.root, "other_saves")
        self.mine = os.path.join(self.root, "my_saves")
        os.makedirs(self.other)
        os.makedirs(self.mine)
        for n in (SAVE, SAVE + "_AFTER", "SITTING_FakeMod_1_yard_one"):
            open(os.path.join(self.other, n + ".rws"), "w").write(rws())
        self.out = []

    def main(self, *argv, **kw):
        self.out = []
        return S.main(list(argv), driver=kw.get("driver"), root=self.root, say=self.out.append, remote=False,
                      dirs=[("ArchBig", self.other)])

    def text(self):
        return "\n".join(self.out)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def check(cond, what):
    if not cond:
        raise AssertionError(what)


def t_test_list_names_save_place_bars_and_last_result(w):
    rc = w.main("list", MOD)
    t = w.text()
    check(rc == 0, "list exits 0")
    check(SAVE in t and "(+ _AFTER twin)" in t, "the save and its AFTER twin are listed: %s" % t)
    check("bars: lamp_glows" in t, "the bars of the picked check are listed")
    check("last result: no result recorded" in t, "an unrun save says no result recorded")
    check("scenario yard_two: no keeper save found" in t, "a scenario with no save says so")
    check("place:" in t, "each row names its place")
    check("SITTING_FakeMod_1_yard_one_AFTER" not in [l.strip("- ").split()[0] for l in w.out if l.startswith("- ")],
          "an AFTER twin is never a row of its own")
    # an unreadable machine is named with its cause, never read as "no save"
    out = []
    class _FailRun(object):
        returncode, stdout, stderr = 255, "", "Connection timed out"
    lines, why = S.remote_listing(run=lambda *a, **kw: _FailRun())
    check(lines == [] and why and "Connection timed out" in why, "failed remote listing returns its cause: %r" % (why,))
    S.print_list(MOD, [], ["the other machine: " + why], say=out.append, root=w.root)
    joined = "\n".join(out)
    check("COULD NOT LOOK:" in joined and "Connection timed out" in joined,
          "list names an unreadable machine with its cause: %s" % joined)


def t_test_scene_part_picks_its_checks(w):
    runs = ["sc_lamp_glow", "sc_wire_sag", "sc_rejoin_clears_cut_wire"]
    check(S.pick_checks("lamp_glow", runs, {})[0] == ["sc_lamp_glow"], "an exact scene part picks its check")
    check(S.pick_checks("wire", runs, {})[0] == ["sc_wire_sag"], "a prefix picks the check that starts with it")
    stem_tests = {"sc_lamp_glow": {"command": "python3 src/FakeMod/glow_probe.py --live"}}
    check(S.pick_checks("glow_probe_bay", runs, stem_tests)[0] == ["sc_lamp_glow"],
          "the stem of the command's script picks its check")
    check(S.pick_checks("rejoin_cut_wire", runs, {})[0] == ["sc_rejoin_clears_cut_wire"], "the words of a part pick")
    got, how = S.pick_checks("proof_all_core", runs, {})
    check(got == runs and "names no check" in how, "a part that names none gives every check and says so")
    check(S.pick_checks("", runs, {})[0] == runs, "the scenario's own save runs every check")


def t_test_load_ends_paused_on_the_place_and_prints_the_claims(w):
    f = Fake(w.mine)
    rc = w.main("load", MOD, "lamp_glow", "--game", "ArchSmall", driver=f)
    t = w.text()
    check(rc == 0, "load exits 0: %s" % t)
    check(os.path.exists(os.path.join(w.mine, SAVE + ".rws")), "the save is copied to the game that lacked it")
    check(f.save == SAVE and f.paused, "the save is loaded and the game is paused")
    tools = [c[0] for c in f.calls]
    check(tools.index("rimworld/load_game_ready") < tools.index("rimworld/pause_game")
          < tools.index("rimworld/jump_camera_to_cell"), "load, then pause, then the camera")
    jump = [c[1] for c in f.calls if c[0] == "rimworld/jump_camera_to_cell"][0]
    check((jump["x"], jump["z"]) == (40, 60), "the camera goes to the place the save remembers: %s" % jump)
    check(any(c == ("rimworld/set_camera_zoom", {"rootSize": S.PLAY_ZOOM}) for c in f.calls), "play zoom is set")
    check("PASS reading: the lamp glows and the wire sags" in t and "FAIL reading: the lamp stays dark" in t,
          "the claims are printed with their PASS and FAIL readings")
    check("what the player should see: the lamp glows green when powered" in t, "each check says what to see")
    check("SECONDS:" in t and "load " in t and "total" in t, "the seconds of each part and the total are printed")
    check("HOSTILES on the map: 1" in t, "the hostiles on the map are counted")


def t_test_load_refuses_a_missing_mod_before_any_load(w):
    f = Fake(w.mine, running=("ludeon.rimworld",))
    rc = w.main("load", MOD, "lamp_glow", "--game", "ArchSmall", driver=f)
    check(rc == S.EXIT["REFUSED"] and "mandrake.rm.fakemod" in w.text(), "a missing mod refuses and is named")
    check("rimworld/load_game_ready" not in [c[0] for c in f.calls], "no load is made")


def t_test_every_time_act_is_named_with_tick_and_clock(w):
    f = Fake(w.mine, loaded=SAVE)
    lines = []
    r = S.time_act(f, "pause", lines.append)
    check(r["held"] and lines[0].startswith("TIME pause at tick ") and "3:00:00 PM PST" in lines[0] and "held" in lines[0],
          "a pause is one line with its tick, clock and readback: %s" % lines)
    lines = []
    r = S.time_act(f, "2", lines.append)
    check(r["held"] and lines[0].startswith("TIME speed 2 at tick ") and "running" in lines[0], "a speed act likewise")
    rc = w.main("time", MOD, SAVE, "pause", "--game", "ArchSmall", driver=f)
    check(rc == 0 and f.paused, "the time verb pauses")
    check("time pause" in open(S.log_path(w.root, MOD, SAVE)).read(), "the time act is in the step log")


def t_test_run_prints_each_step_before_and_after(w):
    f = Fake(w.mine, loaded=SAVE)
    rc = w.main("run", MOD, SAVE, "--game", "ArchSmall", driver=f)
    t = w.text()
    check(rc == 0, "a scene whose steps all read PASS exits 0: %s" % t)
    for want in ("STEP the scene stands", "STEP sc_lamp_glow", "does: python.exe src/FakeMod/validation.py --scene "
                 "scene_lamp_glow", "expects: each of sc_lamp_glow reads PASS", "time: the command runs the clock itself",
                 "reading: scene_lamp_glow: PASS", "ticks: ", "RESULT sc_lamp_glow: PASS in "):
        check(want in t, "the run prints %r" % want)
    check(f.commands == [["python.exe", "src/FakeMod/validation.py", "--scene", "scene_lamp_glow"]],
          "the check runs by the table's command, made runnable: %s" % f.commands)


def t_test_step_mode_stops_after_each_step_and_next_goes_on(w):
    f = Fake(w.mine, loaded=SAVE)
    rc = w.main("run", MOD, SAVE, "--game", "ArchSmall", "--step", driver=f)
    check(rc == 0 and "STOPPED PAUSED after step 1 of 2" in w.text() and not f.commands, "--step runs one step")
    check(f.paused, "the step ends paused")
    rc = w.main("next", MOD, SAVE, "--game", "ArchSmall", driver=f)
    check(rc == 0 and len(f.commands) == 1 and "ALL STEPS DONE, PAUSED IN PLACE" in w.text(), "next runs the next step")
    rc = w.main("next", MOD, SAVE, "--game", "ArchSmall", driver=f)
    check(rc == 0 and "Every step of" in w.text() and len(f.commands) == 1, "next after the last step says so")


def t_next_refuses_a_new_owner_before_touching_the_game(w):
    f = Fake(w.mine, loaded=SAVE)
    args = (MOD, SAVE, "--game", f.game)
    check(w.main("run", *args, "--step", driver=f) == 0, "open the step run")
    f.claim = lambda purpose, with_owner=None: (False, "held by another owner")
    f.calls.clear()
    rc = w.main("next", *args, driver=f)
    with open(S.state_path(w.root, MOD, SAVE)) as saved:
        state = json.load(saved)
    check(rc == S.EXIT["REFUSED"] and not f.calls and not f.commands and state["next"] == 1,
          "a refused next leaves the game and cursor alone: %s" % w.text())


def t_run_stops_when_the_command_pause_does_not_hold(w):
    class MovingGame(Fake):
        def call(self, tool, **kw):
            if tool == "rimworld/pause_game" and self.commands:
                return {}
            return super().call(tool, **kw)

    save = "SITTING_FakeMod_1_yard_one"
    f = MovingGame(w.mine, loaded=save)
    rc = w.main("run", MOD, save, "--game", f.game, driver=f)
    check(rc == S.EXIT[S.UNMEASURED] and len(f.commands) == 1 and "PAUSED" not in w.text(),
          "stop before the second command when ticks keep advancing: %s" % w.text())
    result = S.last_result(w.root, MOD, save)
    check("NOT HELD" in result and S.UNMEASURED in result, "record the failed pause: %s" % result)


def t_load_reports_camera_failure(w):
    class FailedCamera(Fake):
        def call(self, tool, **kw):
            if tool == "rimworld/jump_camera_to_cell":
                raise S.CallError("jump failed")
            return super().call(tool, **kw)

    f = FailedCamera(w.mine)
    rc = w.main("load", MOD, SAVE, "--game", f.game, driver=f)
    check(rc == S.EXIT[S.CANNOT] and f.paused and "jump failed" in w.text(),
          "a failed jump prevents a successful load: %s" % w.text())
    result = S.last_result(w.root, MOD, SAVE)
    check(S.CANNOT in result and "jump failed" in result, "record the camera failure: %s" % result)


def t_test_every_end_is_paused_with_no_reload(w):
    f = Fake(w.mine, loaded=SAVE, cmd=lambda argv: (1, "scene_lamp_glow: FAIL"))
    rc = w.main("run", MOD, SAVE, "--game", "ArchSmall", driver=f)
    check(rc == S.EXIT[S.FAIL] and f.paused, "a failed run ends paused")
    check("rimworld/load_game_ready" not in [c[0] for c in f.calls], "run never loads")
    check(f.calls[-1][0] in ("rimworld/get_game_info", "jawa/companion_handshake"), "the last acts are the pause readback")
    f = Fake(w.mine, loaded=SAVE, reload_in_cmd=True)
    w.main("run", MOD, SAVE, "--game", "ArchSmall", driver=f)
    check("the command LOADED a map" in w.text(), "a command that loads a save is seen and said")


def t_test_scene_not_loaded_cannot_look(w):
    f = Fake(w.mine, loaded="SomeOtherSave")
    rc = w.main("run", MOD, SAVE, "--game", "ArchSmall", driver=f)
    t = w.text()
    check(rc == S.EXIT[S.CANNOT] and "RESULT the scene stands: CANNOT LOOK" in t, "a scene not loaded cannot look")
    check("sitting_step.py load %s %s --game ArchSmall" % (MOD, SAVE) in t, "the load command is named")
    check(not f.commands, "no check runs on a scene that does not stand")


def t_test_command_verdict_reads_rows_then_exit_code(w):
    v = S.verdict_of
    check(v(0, "sc_lamp_glow: FAIL, 3 rows", ["sc_lamp_glow"], [])[0] == S.FAIL, "a row line beats exit 0")
    check(v(1, "x\nscene_lamp_glow: PASS", ["sc_lamp_glow"], ["--scene", "scene_lamp_glow"])[0] == S.PASS, "PASS rows")
    check(v(0, "lamp_glow UNMEASURED: no frame", ["sc_lamp_glow"], [])[0] == S.UNMEASURED, "an UNMEASURED row")
    check(v(0, "done", ["sc_x"], []) == (S.PASS, "exit 0"), "exit 0 with no row line")
    check(v(1, "done", ["sc_x"], [])[0] == S.FAIL and v(2, "", ["sc_x"], [])[0] == S.UNMEASURED, "exit 1 and 2")
    check(v(3, "", ["sc_x"], [])[0] == S.CANNOT, "exit 3 cannot look")
    r = v(1, "Traceback (most recent call last):\n  x\nKeyError: 'a'", ["sc_x"], [])
    check(r[0] == S.UNMEASURED and "KeyError" in r[1], "a traceback is UNMEASURED with its last line")
    argv, note = S.normalize_command("bridge: src/x.py read", "ArchSmall")
    check(argv is None and "bridge function" in note, "a bridge function is no command")
    argv, note = S.normalize_command("python3 src/FakeMod/validation.py (game up)", "ArchSmall", None, w.root)
    check(argv is None and "offline tier" in note, "a bare script that takes --live is not run as the live check")
    argv, note = S.normalize_command("python3 src/FakeMod/validation.py (game up)", "ArchSmall", "scene_wire_sag", w.root)
    check(argv[-2:] == ["--scene", "scene_wire_sag"], "a bare script gets --scene <entry> when it takes it")
    argv, _ = S.normalize_command("python.exe src\\Utils\\scene.py accept x.py --game <free game>", "ArchSmall")
    check(argv == ["python.exe", "src/Utils/scene.py", "accept", "x.py", "--game", "ArchSmall"], "placeholders filled")
    argv, _ = S.normalize_command("python.exe a\\b.py --out <json>  (bridge held)", "ArchSmall", None, w.root, "T/s/M/save_sc")
    check(argv == ["python.exe", "a/b.py", "--out", "T/s/M/save_sc.json"], "an output placeholder gets a stepper path: %s" % argv)
    g = S.command_groups(["sc_far"], TABLE["tests"], "ArchSmall", w.root, None, (MOD, "yard_two"))
    check(g[0]["argv"][1:4] == ["src/RimMandrake/Utils/range_live.py", "visit", MOD] and "range visit" in g[0]["note"],
          "a check with no command of a ranged scenario runs by its range visit: %s" % g)
    f = Fake(w.mine, loaded="SITTING_FakeMod_2_yard_two")
    open(os.path.join(w.other, "SITTING_FakeMod_2_yard_two.rws"), "w").write(rws())
    rc = w.main("run", MOD, "SITTING_FakeMod_2_yard_two", "--game", "ArchSmall", driver=f)
    check(rc == S.EXIT[S.CANNOT] and "bridge function" in w.text() and not f.commands, "no command: CANNOT LOOK")


def t_test_step_log_has_one_line_per_step(w):
    p = S.log_path(w.root, MOD, SAVE)
    before = open(p).read().count("\n| 20") if os.path.exists(p) else 0
    f = Fake(w.mine, loaded=SAVE)
    w.main("run", MOD, SAVE, "--game", "ArchSmall", driver=f)
    after = open(p).read().count("\n| 20")
    check(after - before == 2, "two steps, two log lines (%d)" % (after - before))
    w.main("list", MOD)
    check("last result: 20" in w.text(), "list shows the last logged result")




def main():
    TESTS = [t_test_list_names_save_place_bars_and_last_result, t_test_scene_part_picks_its_checks,
             t_test_load_ends_paused_on_the_place_and_prints_the_claims, t_test_load_refuses_a_missing_mod_before_any_load,
             t_test_every_time_act_is_named_with_tick_and_clock, t_test_run_prints_each_step_before_and_after,
             t_test_step_mode_stops_after_each_step_and_next_goes_on, t_test_every_end_is_paused_with_no_reload,
             t_next_refuses_a_new_owner_before_touching_the_game, t_run_stops_when_the_command_pause_does_not_hold,
             t_load_reports_camera_failure,
             t_test_scene_not_loaded_cannot_look, t_test_command_verdict_reads_rows_then_exit_code,
             t_test_step_log_has_one_line_per_step]
    bad = 0
    for t in TESTS:
        w = World()
        try:
            t(w)
            print("PASS %s" % t.__name__)
        except Exception:  # noqa: BLE001 - every failure printed, the rest still run
            bad += 1
            print("FAIL %s\n%s" % (t.__name__, traceback.format_exc()))
        finally:
            w.close()
    print("%s: %d/%d" % ("GREEN" if not bad else "RED", len(TESTS) - bad, len(TESTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
