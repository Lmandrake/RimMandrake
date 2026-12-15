#!/usr/bin/env python3
"""selftest_explosiveknockback_restage_keepers.py - proof/restage_keepers.py keeps a keeper only on a quiet reading.

Promises (RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING):
  R1 a stage map whose census before staging holds the sleeping three-mech lord refuses the keeper (REFUSED_MAP)
  R2 a hostile the Stage call made (a new id, the clock paused) is the scene's own and the keeper is KEPT
  R3 the same hostile when the clock moved SAMPLE_TICKS or more is foreign: REFUSED_SITE
  R4 a finding that was there before staging is foreign, never the scene's own
  R5 a storyteller that is on after staging is foreign (it has no id)
  R6 a declaration of the scene's own enemy names its id: a second enemy on the map still breaches after the verdict
  R7 every keeper of the round has one scene row, and the suffixes are the 35 pending keepers' names
  R8 a fire the Stage call lit inside the scene's rect on its map (none before, paused, every cell read) is the scene's own;
     a fire with one cell outside the rect, a cell unread, a fire there before, or the clock moved, is foreign
  R9 the colony keeper is staged on a loaded map its rect fits; with none, no map is picked (the live run of 2026-12-15
     staged on the stage save's 100x100 current map and 190 of the rect's 342 cells were off-map)
  R10 the frame scenes run unpaused for real seconds before their verdict (the self-check read "paused: 13 of 13 rows"
     at 0 s and the two barrage scenes were refused for it); every other scene runs 0 real seconds
  R11 the calm the runner arms takes its weather control off: a saved WeatherController read as an interferer in all 22
     keepers of 2026-12-15, and the armed calm hides it from the census
Offline: fake census readings in site_watch's own shape; no game.
"""
import os
import sys
from unittest.mock import Mock, call, patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "proof"), os.path.join(HERE, "..", "Utils")]
import restage_keepers as RK  # noqa: E402
import site_watch as SW  # noqa: E402

FAILS = []


def check(tag, ok, why):
    print("%s %s: %s" % ("PASS" if ok else "FAIL", tag, why))
    if not ok:
        FAILS.append(tag)


def reading(tick, hostiles=(), lords=(), storyteller=False, fires=(), fire_count=None):
    return {"tick": tick, "storyteller": storyteller, "queued": 0, "unread": [],
            "maps": [{"id": 0, "hostiles": list(hostiles), "hostilesTotal": len(hostiles), "lords": list(lords),
                      "threats": [], "fires": len(fires) if fire_count is None else fire_count,
                      "fireCells": list(fires), "colonists": [], "conditions": []}]}


MECHS = [{"id": "Mech_Cyclops2803", "def": "Mech_Cyclops", "faction": "Mechanoid", "dormant": True, "fogged": True,
          "x": 162, "z": 187, "lord": "LordJob_SleepThenAssaultColony"}]
MECH_LORD = [{"faction": "Mechanoid", "job": "LordJob_SleepThenAssaultColony", "pawns": 3}]
ENEMY = {"id": "Human16500", "def": "Human", "faction": "Pirate", "x": 14, "z": 14}
ENEMY_LORD = {"faction": "Pirate", "job": "LordJob_AssaultColony", "pawns": 1}


def run_probe(after):
    import knockback_runner as KR

    before = reading(4504)
    before["maps"].append(dict(reading(4504)["maps"][0], id=1))
    game = Mock()
    game.b = Mock()
    game.census.side_effect = [before, after, reading(4800)]
    game.call.return_value = {"mapId": 0}
    game.proof.side_effect = lambda method, arg: {
        "Origins": "12,12", "Stage": "STAGED", "Verdict": "PASS frame_probe_selfcheck ok"
    }.get(method, "")
    game.save.return_value = (True, "fake.rws", {})
    with patch.object(KR, "snapshot_settings", return_value={}), patch.object(KR, "restore_settings"), \
            patch.object(RK.time, "sleep", game.sleep_for_probe):
        result = RK.run_one(game, "7_frame_budget_and_probe__frame_probe_check", "frame_probe_selfcheck", 0)
    return result, game


def main():
    # R1
    before = reading(301, MECHS, MECH_LORD)
    state = SW.judge([before])["state"]
    check("R1", RK.keeper_verdict(state, [], [], True) == "REFUSED_MAP" and state == "BREACH",
          "the dormant lord before staging reads %s -> %s" % (state, RK.keeper_verdict(state, [], [], True)))
    # R2
    clean = reading(4504)
    after = reading(4505, [ENEMY], [ENEMY_LORD])
    own, foreign = RK.scene_own(clean, after, 4504, 4505, SW.SAMPLE_TICKS)
    check("R2", not foreign and len(own) == 2 and RK.keeper_verdict("QUIET", own, foreign, True) == "KEPT",
          "a staged enemy and its lord: own %d, foreign %d" % (len(own), len(foreign)))
    # R3
    own, foreign = RK.scene_own(clean, reading(4504 + SW.SAMPLE_TICKS, [ENEMY]), 4504, 4504 + SW.SAMPLE_TICKS,
                                SW.SAMPLE_TICKS)
    check("R3", foreign and not own and RK.keeper_verdict("QUIET", own, foreign, True) == "REFUSED_SITE",
          "the clock moved %d ticks: own %d, foreign %d" % (SW.SAMPLE_TICKS, len(own), len(foreign)))
    own, foreign = RK.scene_own(clean, after, None, 4505, SW.SAMPLE_TICKS)
    check("R3b", foreign and not own, "an unread tick before staging excuses nothing: own %d" % len(own))
    # R4
    own, foreign = RK.scene_own(before, reading(302, MECHS + [ENEMY], MECH_LORD), 301, 302, SW.SAMPLE_TICKS)
    ids = {r.get("id") for r in own}
    check("R4", "Mech_Cyclops2803" not in ids and any(r.get("kind") == "lord" for r in foreign)
          and any(r.get("id") == "Mech_Cyclops2803" for r in foreign),
          "the pre-existing mech and its lord stay foreign: own %s" % sorted(i for i in ids if i))
    # R5
    own, foreign = RK.scene_own(clean, reading(4505, storyteller=True), 4504, 4505, SW.SAMPLE_TICKS)
    check("R5", [r["kind"] for r in foreign] == ["storyteller"] and not own, "storyteller on: %s" % SW.lines(foreign))
    # R6
    own, _ = RK.scene_own(clean, after, 4504, 4505, SW.SAMPLE_TICKS)
    decl = RK.declared_of(own)
    j = SW.judge([reading(4800, [ENEMY, dict(ENEMY, id="Human99999", x=200, z=200)], [ENEMY_LORD])], declared=decl)
    check("R6", all(d.get("id") for d in decl if d["kind"] != "lord") and j["state"] == "BREACH"
          and [b.get("id") for b in j["breaches"]] == ["Human99999"],
          "declared %s; a second enemy still breaches: %s" % (decl, SW.lines(j["breaches"])))
    # R7
    suffixes = [s[0] for s in RK.SCENES]
    check("R7", len(suffixes) == 35 == len(set(suffixes)) and all("__" in s for s in suffixes)
          and sum(1 for s in RK.SCENES if s[1] is None) == 1,
          "%d keepers, %d distinct, one colony row" % (len(suffixes), len(set(suffixes))))
    # R8 (the live run of 2026-12-15: 10 keepers refused for fires of their own blasts, all within 7 cells of 12,12)
    rect = RK.scene_rect(12, 12)
    lit = ["13,12", "18,7", "7,7"]
    own, foreign = RK.scene_own(clean, reading(4504, fires=lit), 4504, 4504, SW.SAMPLE_TICKS, rect, stage_map_id=0)
    check("R8", [r["kind"] for r in own] == ["fire"] and not foreign and RK.keeper_verdict("QUIET", own, foreign, True)
          == "KEPT", "fires at %s inside %s: own %s, foreign %s" % (lit, rect, SW.lines(own), SW.lines(foreign)))
    for tag, b4, aft, t1, why in (
            ("R8b", clean, reading(4504, fires=lit + ["20,12"]), 4504, "one cell outside the rect"),
            ("R8c", clean, reading(4504, fires=lit, fire_count=25), 4504, "25 fires, 3 cells read"),
            ("R8d", reading(4504, fires=["13,12"]), reading(4504, fires=lit), 4504, "a fire there before staging"),
            ("R8e", clean, reading(4504 + SW.SAMPLE_TICKS, fires=lit), 4504 + SW.SAMPLE_TICKS, "the clock moved")):
        own, foreign = RK.scene_own(b4, aft, 4504, t1, SW.SAMPLE_TICKS, rect, stage_map_id=0)
        check(tag, not own and [r["kind"] for r in foreign] == ["fire"], "%s: own %s" % (why, SW.lines(own)))
    own, foreign = RK.scene_own(clean, reading(4504, fires=lit), 4504, 4504, SW.SAMPLE_TICKS, stage_map_id=0)
    check("R8f", not own and foreign, "no scene rect given: the fire stays foreign")
    for fire_map, expected in ((0, "KEPT"), (1, "REFUSED_SITE")):
        after = reading(4505, fires=["13,12"] if fire_map == 0 else [])
        other = reading(4505, fires=["13,12"] if fire_map == 1 else [])
        after["maps"].append(dict(other["maps"][0], id=1))
        result, game = run_probe(after)
        check("R8g-%d" % fire_map, result["result"] == expected and game.save.called == (fire_map == 0),
              "scene on map 0, fire on map %d: %s" % (fire_map, result["result"]))
    # R9
    maps = [{"mapId": 1, "sizeX": 100, "sizeZ": 100}, {"mapId": 0, "sizeX": 250, "sizeZ": 250}]
    got, none = RK.map_that_fits(maps, (92, 31, 18, 19)), RK.map_that_fits(maps[:1], (92, 31, 18, 19))
    edge = RK.map_that_fits([{"mapId": 4, "sizeX": 110, "sizeZ": 60}], (92, 31, 18, 19))
    check("R9", got == 0 and none is None and edge == 4, "fits: %s; only 100x100: %s; 110x60 edge: %s" % (got, none, edge))
    # R10
    frame = {s[1]: RK.real_seconds(s[1]) for s in RK.SCENES if s[1]}
    check("R10", frame["frame_probe_selfcheck"] > 0 and frame["barrage_perf_off"] > 0 and frame["barrage_perf"] > 0
          and all(v == 0 for k, v in frame.items() if k not in RK.REAL_SECONDS) and set(RK.REAL_SECONDS) <= set(frame),
          "real seconds %s" % {k: v for k, v in frame.items() if v})
    result, game = run_probe(reading(4505))
    events = [event for event in game.mock_calls if event[0] == "sleep_for_probe"
              or (event[0] == "call" and event.args[0] == "rimworld/pause_game")
              or (event[0] == "proof" and event.args[0] == "Verdict")]
    check("R10b", events[-4:] == [call.call("rimworld/pause_game", pause=False), call.sleep_for_probe(8.0),
                                  call.call("rimworld/pause_game", pause=True),
                                  call.proof("Verdict", "frame_probe_selfcheck")],
          "frame probe sequence %s" % events)
    # R11
    exc = {w.strip() for w in str(RK.CALM_SPEC.get("except", "")).split(",")}
    check("R11", "weather" in exc and "weather" not in RK.CALM_SPEC, "calm spec %s" % RK.CALM_SPEC)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
