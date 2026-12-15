#!/usr/bin/env python3
"""Selftest: scene_modcheck.py, a modcheck chain split at its start mark on a quiet-range bay. No game, no bridge.

Boundary: design/specs/2026-12-10-quiet-range/boundary.md, "Modcheck chains on the range". Each test names its promise.
Run: python3 src/RimMandrake/Utils/selftest_scene_modcheck.py
"""
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "modcheck"))
import scene_modcheck as M  # noqa: E402
from modcheck import Suite, ExpectationFailed  # noqa: E402


class Run(object):
    def __init__(self, why, tick_from, tick):
        self.why, self.tick_from, self.tick = why, tick_from, tick


class FakeSession(object):
    """A scene-library session: _look sends a call; run plays the clock."""

    def __init__(self, stop_clock=False):
        self.id = "drv1"
        self.sent = []
        self.tick = 1000
        self.stop_clock = stop_clock
        self._insession = True
        self.contract = None
        self.loads = []
        self.area_back = None             # a set_player_settings read-back other than the area asked

    def _look(self, tool, **args):
        self.sent.append((tool, args))
        if tool == "jawa/build_batch":
            return {"success": True, "built": args["ops"]}
        if tool == "jawa/spawn_pawn":
            return {"success": True, "pawns": [{"id": "Human%d" % len(self.sent)}]}
        if tool == "jawa/list_things":
            return {"success": True, "things": [{"id": "Thing_1"}]}
        if tool == "jawa/range_environment":
            return {"timePinned": True, "temperaturePinned": True}
        if tool == "jawa/list_pawns":
            return {"pawns": [{"id": "Human1"}]}
        if tool == "jawa/calm_profile":
            return {"success": True}
        if tool == "jawa/paint_area":
            x, z, w, h = [int(n) for n in args["ops"].split(",")]
            return {"success": True, "failedVerify": 0, "trueCountNow": w * h}
        if tool == "jawa/set_player_settings":
            return {"success": True, "area": self.area_back if self.area_back is not None else args.get("area")}
        return {"success": True}

    def run(self, until, limit, speed):
        start = self.tick
        self.tick += until // 2 if self.stop_clock else until
        return Run("stopped" if self.stop_clock else "hit", start, self.tick)

    def _end_hand(self, how, driver):
        self._insession = False

    def _receipt(self, name):
        return {}

    def _load(self, p, save, rec):
        self.loads.append(save)

    def _settle(self, p, save):
        pass

    def _arm(self, p, contract, rec):
        self._insession = True


def fake_validation(build_args=None):
    """A validation module with one chain: stage (a build, a spawn, research) before the mark, then acts and reads."""
    v = types.ModuleType("fake_validation")
    v.Suite, v.ExpectationFailed = Suite, ExpectationFailed
    v.suite = Suite("Fake")
    v.START_MARK = lambda t, sid: None
    args = build_args or {}

    @v.suite.chain("scene_yard")
    def scene_yard(t):
        st = {}
        with t.component("start_yard"):
            t.bridge_call("jawa/research_bulk", mode="reset_all")
            t.bridge_call("jawa/build_batch", ops=args.get("ops", "Wall:%d,%d" % t.anchor))
            reply = t.bridge_call("jawa/list_things", rect="0,0,5,5")
            st["pid"] = None
            if reply.get("things"):
                st["pid"] = t.bridge_call("jawa/spawn_pawn", kindDef="Colonist", faction="player")["pawns"][0]["id"]
            v.START_MARK(t, "sc_yard")
        with t.component("acts"):
            t.bridge_call("jawa/designate_batch", action="add", designation="Haul", rect="1,1,1,1")
            t.wait_ticks(600)
            advanced = t.bridge_call("jawa/safe_advance", ticks=300)
            if not advanced["success"]:
                raise ExpectationFailed("UNMEASURED: safe_advance stopped after %d of 300 ticks" % advanced["executed"])
            if st["pid"] != v.expect_pid:
                raise ExpectationFailed("the cast pawn is %s" % st["pid"])
        with t.component("control_after"):
            t.bridge_call("jawa/list_things", rect="0,0,5,5")
    v.expect_pid = None
    return v


class WindowSession(FakeSession):
    """A game where the run left a pausing dialog open beside debug windows (pausing and non-pausing) and a non-pausing normal window."""

    def __init__(self):
        FakeSession.__init__(self)
        self.windows = [{"index": 0, "type": "LudeonTK.Dialog_DevPalette", "forcePause": False, "isDebug": True},
                        {"index": 1, "type": "LudeonTK.Dialog_Debug", "forcePause": True, "isDebug": True},
                        {"index": 2, "type": "RimWorld.MainTabWindow_Inspect", "forcePause": False, "isDebug": False},
                        {"index": 3, "type": "Verse.Dialog_NodeTree", "forcePause": True, "isDebug": False,
                         "optionalTitle": None, "text": None}]

    def _look(self, tool, **args):
        if tool == "jawa/window_list_close" and args.get("action") == "list":
            self.sent.append((tool, args))
            return {"success": True, "windows": list(self.windows)}
        if tool == "jawa/window_list_close" and args.get("action") == "close":
            self.sent.append((tool, args))
            self.windows = [w for w in self.windows if w["index"] != args.get("index")]
            return {"success": True, "closedCount": 1}
        return FakeSession._look(self, tool, **args)


def test_read_closes_a_pausing_window_it_left_open():
    """A read that leaves a game-pausing non-debug window open has it closed and named; debug and non-pausing windows stay."""
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    s = WindowSession()
    out = M.read_chain(v, s, staged)
    assert [w["type"] for w in s.windows] == [
        "LudeonTK.Dialog_DevPalette", "LudeonTK.Dialog_Debug", "RimWorld.MainTabWindow_Inspect"
    ], s.windows
    assert len(out["windows_closed"]) == 1 and "Dialog_NodeTree" in out["windows_closed"][0], out["windows_closed"]
    blind = FakeSession()
    blind._look = lambda tool, **a: {"success": False} if tool == "jawa/window_list_close" else FakeSession._look(blind, tool, **a)
    assert M.read_chain(v, blind, staged)["windows_closed"][0].startswith("COULD NOT LOOK"), "an unread list is said"


def test_stage_records_bay_writes_and_stops_at_the_mark():
    v = fake_validation()
    s = FakeSession()
    staged = M.stage_chain(v, s, "scene_yard", (10, 20))
    tools = [c[0] for c in s.sent]
    assert staged["marked"] is True, staged
    assert [r["tool"] for r in staged["record"]] == ["jawa/build_batch", "jawa/spawn_pawn"], staged["record"]
    assert "jawa/designate_batch" not in tools, "the stage half ran past the mark: %s" % tools
    assert staged["record"][0]["args"]["ops"] == "Wall:10,20", "the anchor is the chain's anchor"


def test_read_replays_bay_writes_and_sends_the_rest_live():
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    s = FakeSession()
    out = M.read_chain(v, s, staged)
    tools = [c[0] for c in s.sent]
    assert "jawa/build_batch" not in tools and "jawa/spawn_pawn" not in tools, "read sent a staged bay write: %s" % tools
    assert tools[0] == "jawa/research_bulk", "research is not the bay's: it is sent live (%s)" % tools
    assert "jawa/designate_batch" in tools, "after the mark the acts are live"
    verdicts = {c["name"]: c["verdict"] for c in out["components"]}
    assert verdicts == {"start_yard": "PASS", "acts": "PASS", "control_after": "PASS"}, verdicts
    assert s.tick == 1000 + 600 + 300, "wait_ticks and safe_advance play the session clock: %s" % s.tick


def test_diverged_replay_is_unmeasured_never_fail():
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    staged["record"][0]["args"]["ops"] = "Wall:99,99"           # the read would build elsewhere
    out = M.read_chain(v, FakeSession(), staged)
    start = out["components"][0]
    assert start["verdict"] == "UNMEASURED" and "diverged" in start["detail"], start
    assert M.run_reading(out["components"])[0] == "UNMEASURED"


def test_incomplete_replay_stops_before_post_mark_actions():
    class EmptyBay(FakeSession):
        def _look(self, tool, **args):
            reply = super()._look(tool, **args)
            return dict(reply, things=[]) if tool == "jawa/list_things" else reply

    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    reader = EmptyBay()
    out = M.read_chain(v, reader, staged)
    assert M.run_reading(out["components"])[0] == "UNMEASURED", out
    assert not out["marked"], out
    assert reader.tick == 1000 and all(tool != "jawa/designate_batch" for tool, _ in reader.sent), reader.sent


def test_recorded_advance_is_one_run_with_its_tracks():
    import json
    import tempfile

    class Recording(FakeSession):
        def __init__(self, stop_clock=False):
            FakeSession.__init__(self, stop_clock)
            self.runs = []

        def run(self, until, limit, speed, record=None):
            self.runs.append([(t.name, t.probe) for t in record or []])
            r = FakeSession.run(self, until, limit, speed)
            rows = [{"rec": "open", "tick": r.tick_from},
                    {"rec": "track", "name": "world.weather", "tick": r.tick_from, "st": "ok", "v": "Clear"}]
            for t in (r.tick_from, r.tick_from + 7, r.tick):
                rows.append({"rec": "track", "name": "P1/job", "tick": t, "st": "ok", "v": "Wander" if t != r.tick_from + 7 else "RM_ShadeDash"})
            rows.append({"rec": "end", "tick": r.tick})
            with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
                f.write("".join(json.dumps(x) + "\n" for x in rows))
            r.trace, r.detail = f.name, None
            return r

    probe = {"p": "pawn.job", "pawn": "P1", "f": "def"}
    s = Recording()
    out = M.RangeBridge(s, "live").advance_recorded(5000, {"P1/job": probe})
    assert s.runs == [[("P1/job", probe)]], "one run, recording the probe: %s" % s.runs
    assert out["success"] and out["executed"] == 5000, out
    assert [(r["tick"], r["v"]) for r in out["track"]] == [(1000, "Wander"), (1007, "RM_ShadeDash"), (6000, "Wander")], out
    short = M.RangeBridge(Recording(stop_clock=True), "live").advance_recorded(5000, {"P1/job": probe})
    assert not short["success"] and short["executed"] == 2500, short


def test_stopped_clock_is_unmeasured():
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    out = M.read_chain(v, FakeSession(stop_clock=True), staged)
    acts = [c for c in out["components"] if c["name"] == "acts"][0]
    assert acts["verdict"] == "UNMEASURED" and "range clock stopped" in acts["detail"], acts


def test_short_safe_advance_is_unmeasured():
    class ShortAdvance(FakeSession):
        def run(self, until, limit, speed):
            self.stop_clock = until == 300
            return super().run(until, limit, speed)

    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    reader = ShortAdvance()
    out = M.read_chain(v, reader, staged)
    acts = next(c for c in out["components"] if c["name"] == "acts")
    assert reader.tick == 1000 + 600 + 150, reader.tick
    assert acts["verdict"] == "UNMEASURED" and "150 of 300" in acts["detail"], acts


def test_refused_call_is_unmeasured_never_fail():
    class Refusing(FakeSession):
        def _look(self, tool, **args):
            if tool == "jawa/designate_batch":
                raise RuntimeError("SESSION_REFUSED: not in this session's contract")
            return FakeSession._look(self, tool, **args)
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20))
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    out = M.read_chain(v, Refusing(), staged)
    acts = [c for c in out["components"] if c["name"] == "acts"][0]
    assert acts["verdict"] == "UNMEASURED" and "SESSION_REFUSED" in acts["detail"], acts


def test_spoiled_is_not_failed():
    comps = [dict(name="start", verdict="PASS", detail=""), dict(name="act", verdict="FAIL", detail="no wreck"),
             dict(name="control", verdict="UNMEASURED", detail="upstream failed")]
    value, by = M.run_reading(comps)
    assert (value, by) == ("FAIL", "act"), (value, by)
    reading = M.bar_reading({"sc_a": comps, "sc_b": [dict(name="start", verdict="PASS", detail="")]})
    assert reading["value"] == "FAIL" and reading["evidence"]["sc_a"]["spoiled_by"] == "act", reading
    assert M.bar_reading({})["value"] == "UNMEASURED"
    assert M.bar_reading({"sc_b": [dict(name="start", verdict="PASS", detail="")]})["value"] == "PASS"


def test_save_then_load_in_a_scene_rearms_the_range():
    s = FakeSession()
    b = M.RangeBridge(s, "live")
    b.call("rimworld/save_game", saveName="mid")
    b.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    tools = [c[0] for c in s.sent]
    assert s.loads == ["mid"] and b.reloads == 1, s.loads
    assert "rimworld/load_game_ready" not in tools, "a raw load would drop the session's pins"
    assert tools.index("jawa/calm_profile") < tools.index("rimworld/save_game"), "the quiet profile leaves before the save"
    assert ("jawa/range_environment", {"action": "arm", "driver": "drv1", "time": True, "temperature": True}) in s.sent


def test_a_scene_save_marks_the_quiet_profile_down_until_its_reload_arms_it():
    """The adapter takes the quiet profile down for the scene's own save and its reload arms it again. The session
    carries the save's name for that whole stretch (range_quiet_down), so the range driver reads the gap as the
    adapter's act, not as an expiry (DirectSun rehearsal 7, ArchSmall, 2026-12-13: 'quiet profile expired during the
    scene' between the camp's save and its reload)."""
    seen = []

    class Watch(FakeSession):
        def _look(self, tool, **args):
            seen.append((tool, args.get("action"), getattr(self, "range_quiet_down", None)))
            return FakeSession._look(self, tool, **args)

        def _load(self, p, save, rec):
            seen.append(("load", None, getattr(self, "range_quiet_down", None)))
            FakeSession._load(self, p, save, rec)
    s = Watch()
    b = M.RangeBridge(s, "live")
    b.call("jawa/build_batch", ops="")
    assert seen[-1][2] is None, seen[-1]
    b.call("rimworld/save_game", saveName="mid")
    assert s.range_quiet_down == "mid", "the mark stays up after the save: the profile is still down"
    b.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    assert s.range_quiet_down is None, "the reload's re-arm takes the mark down"
    down = [row for row in seen if row[0] in ("rimworld/save_game", "load", "jawa/static_call", "jawa/list_pawns")]
    assert down and all(row[2] == "mid" for row in down), down
    assert ("jawa/range_environment", "arm", "mid") in seen, seen
    assert ("jawa/calm_profile", "arm", "mid") in seen, seen
    leave = seen.index(("jawa/calm_profile", "leave", "mid"))
    assert seen[leave + 1][0] == "rimworld/save_game", "the mark is up before the profile leaves"
    # a load with no save before it (an older save) is marked too
    s2 = Watch()
    del seen[:]
    M.RangeBridge(s2, "live").call("rimworld/load_game_ready", saveName="old", timeoutMs=240000)
    assert ("load", None, "old") in seen and s2.range_quiet_down is None, seen
    # a reload whose calm re-arm fails must leave the mark up so the driver flags SITE
    class FailingArm(Watch):
        def _look(self, tool, **args):
            if tool == "jawa/calm_profile" and args.get("action") == "arm":
                return {"success": False}
            return Watch._look(self, tool, **args)
    s3 = FailingArm()
    b3 = M.RangeBridge(s3, "live")
    b3.call("rimworld/save_game", saveName="mid")
    try:
        b3.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
        raise AssertionError("expected failed calm re-arm to raise")
    except M.Diverged:
        pass
    assert s3.range_quiet_down == "mid", "failed reload must leave range_quiet_down set"
    # multi-map range_restore_scene branch keeps the mark up during restore and clears it after
    s4 = Watch()
    restore_seen = []
    s4.range_restore_scene = lambda: restore_seen.append(getattr(s4, "range_quiet_down", None))
    b4 = M.RangeBridge(s4, "live")
    b4.call("rimworld/save_game", saveName="mid")
    b4.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    assert restore_seen == ["mid"] and s4.range_quiet_down is None, (restore_seen, s4.range_quiet_down)


def test_failed_multi_map_restore_keeps_the_quiet_profile_down_marker():
    """The driver needs the save name to report SITE when restoration fails before re-arm."""
    def fail_restore():
        raise RuntimeError("multi-map restore failed")

    session = FakeSession()
    session.range_restore_scene = fail_restore
    bridge = M.RangeBridge(session, "live")
    bridge.call("rimworld/save_game", saveName="mid")
    try:
        bridge.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    except M.Diverged as exc:
        assert "multi-map restore failed" in str(exc), exc
    else:
        raise AssertionError("reload swallowed the multi-map restore failure")
    assert session.range_quiet_down == "mid", session.range_quiet_down


def test_reload_rearms_the_scene_own_pins_not_all():
    """A scene that disturbs time and temperature (range.json `disturbs`) runs with those pins off; its reload re-arms the
    same pins and the same quiet profile, not every pin: re-armed time and temperature pins read (True, True) against the
    driver's (False, False), and the rehearsal threw the scene's readings away as 'range environment pins expired during
    the scene' (DirectSun's camp reload on Steve1, 2026-12-12)."""
    class Echo(FakeSession):
        def _look(self, tool, **args):
            if tool == "jawa/range_environment" and args.get("action") == "arm":
                self.sent.append((tool, args))
                return {"timePinned": bool(args.get("time")), "temperaturePinned": bool(args.get("temperature"))}
            return FakeSession._look(self, tool, **args)
    s = Echo()
    s.range_quiet = {"time": False, "temperature": False, "except": "weather"}
    b = M.RangeBridge(s, "live")
    b.call("rimworld/save_game", saveName="mid")
    b.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    arms = [a for t, a in s.sent if t == "jawa/range_environment" and a.get("action") == "arm"]
    assert arms == [{"action": "arm", "driver": "drv1", "time": False, "temperature": False}], arms
    calm = [a for t, a in s.sent if t == "jawa/calm_profile" and a.get("action") == "arm"]
    assert calm and '"except": "weather"' in calm[-1]["spec"], calm


def test_reload_waits_for_the_game_to_be_entered_before_it_rearms():
    """Right after a load the bridge refuses every quiet-world and debug call until its lifecycle has entered the loaded
    game ('the TPS lifecycle has not entered this game'); three DirectSun camp reloads on Steve1 (2026-12-12) lost the
    scene to a refused or dropped re-arm. The reload asks a harmless gated read until the game is entered, then re-arms."""
    refusal = {"success": False, "refused": True, "error": "REFUSED in the CAMPAIGN profile: jawa/static_call is debug-invoke; "
               "profile: loaded save unknown (the TPS lifecycle has not entered this game (still loading, or the sampler faulted))"}

    class Late(FakeSession):
        probes = 0
        def _look(self, tool, **args):
            if tool == "jawa/static_call":
                self.sent.append((tool, args))
                self.probes += 1
                return dict(refusal) if self.probes <= 3 else {"success": True, "result": "1"}
            if tool == "jawa/range_environment" and args.get("action") == "arm":
                self.sent.append((tool, args))
                return {"timePinned": bool(args.get("time")), "temperaturePinned": bool(args.get("temperature"))}
            return FakeSession._look(self, tool, **args)
    s = Late()
    b = M.RangeBridge(s, "live")
    b.ENTER_POLL_S = 0.0
    b.call("rimworld/load_game_ready", saveName="mid", timeoutMs=240000)
    tools = [t for t, a in s.sent if t in ("jawa/static_call", "jawa/range_environment", "jawa/calm_profile")]
    assert tools[:4] == ["jawa/static_call"] * 4 and "jawa/range_environment" in tools[4:], tools


def test_every_settings_write_carries_the_session_driver():
    """A settings write without the session's driver is a standalone write: the game keeps it as the deviation record of
    "standalone settings" and then refuses every write and restore of the session (NOT_THE_DRIVER), so a range scene
    that sets a row after it reads UNMEASURED (DirectSun rehearsal on ArchBig 2026-12-12: the Forge's air heat set through
    jawa/mod_settings_fields locked out shadeTakesLightEnabled and mountainShadeEnabled)."""
    s = FakeSession()
    b = M.RangeBridge(s, "live")
    b.call("jawa/mod_settings_field", action="set", typeName="T", field="f", value="false")
    b.call("jawa/mod_settings_field", action="revert")
    b.call("jawa/mod_settings_fields", typeName="T", setField="f", setValue="true")
    b.call("jawa/mod_settings_fields", typeName="T", fields="f")
    b.call("jawa/mod_settings_field", action="get", typeName="T", field="f")
    sent = [(tool, args.get("driver")) for tool, args in s.sent if tool.startswith("jawa/mod_settings_field")]
    assert sent == [("jawa/mod_settings_field", "drv1"), ("jawa/mod_settings_field", "drv1"),
                    ("jawa/mod_settings_fields", "drv1"), ("jawa/mod_settings_fields", None),
                    ("jawa/mod_settings_field", None)], sent


def test_staged_cast_is_confined_to_its_run():
    """A colonist of one run works only in its own sub-bay: on the shared range a free colonist took other bays' work and
    never delivered to its own repair (sc_uninstall_during_repair waited 30000 ticks in staging, rehearsal 2026-12-11)."""
    v = fake_validation()
    s = FakeSession()
    staged = M.stage_chain(v, s, "scene_yard", (10, 20), confine_to=[0, 0, 30, 30])
    tools = [c[0] for c in s.sent]
    paint = [a for t, a in s.sent if t == "jawa/paint_area"]
    assert paint and paint[0]["area"] == M.RUN_AREA and paint[0]["ops"] == "0,0,30,30" and paint[0]["clearAreaFirst"], paint
    assert tools.index("jawa/paint_area") < tools.index("jawa/spawn_pawn"), "the area stands before the cast: %s" % tools
    pid = staged["record"][1]["result"]["pawns"][0]["id"]
    settings = [a for t, a in s.sent if t == "jawa/set_player_settings"]
    assert settings == [{"pawnId": pid, "area": M.RUN_AREA}], settings
    assert [r["tool"] for r in staged["record"]] == ["jawa/build_batch", "jawa/spawn_pawn"], "confinement is not a bay write"
    s2 = FakeSession()
    s2.area_back = "Home"
    staged2 = M.stage_chain(v, s2, "scene_yard", (10, 20), confine_to=[0, 0, 30, 30])
    assert staged2["marked"] is False and staged2["stage_components"][0]["verdict"] == "UNMEASURED", staged2


def test_read_confines_its_run_and_sends_no_staged_confinement():
    v = fake_validation()
    staged = M.stage_chain(v, FakeSession(), "scene_yard", (10, 20), confine_to=[0, 0, 30, 30])
    v.expect_pid = staged["record"][1]["result"]["pawns"][0]["id"]
    s = FakeSession()
    out = M.read_chain(v, s, staged, confine_to=[0, 0, 30, 30])
    tools = [c[0] for c in s.sent]
    assert tools[0] == "jawa/paint_area", "the run's area is painted before its read: %s" % tools
    assert "jawa/set_player_settings" not in tools, "the staged cast holds its area in the save: %s" % tools
    assert {c["name"]: c["verdict"] for c in out["components"]} == {"start_yard": "PASS", "acts": "PASS",
                                                                      "control_after": "PASS"}, out


def test_packed_sub_bays_do_not_overlap():
    sizes = [92, 68, 68, 68, 104, 5, 68]
    cells, (w, h) = M.pack(sizes)
    assert len(cells) == len(sizes), cells
    for i, (x, z, s) in enumerate(cells):
        assert s == sizes[i] and x + s <= w and z + s <= h
        for x2, z2, s2 in cells[i + 1:]:
            assert x + s <= x2 or x2 + s2 <= x or z + s <= z2 or z2 + s2 <= z, (cells[i], (x2, z2, s2))


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL", name, "%s: %s" % (type(exc).__name__, exc))
    print("%d of %d green" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
