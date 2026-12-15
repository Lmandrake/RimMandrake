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
Offline: fake census readings in site_watch's own shape; no game.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "proof"), os.path.join(HERE, "..", "Utils")]
import restage_keepers as RK  # noqa: E402
import site_watch as SW  # noqa: E402

FAILS = []


def check(tag, ok, why):
    print("%s %s: %s" % ("PASS" if ok else "FAIL", tag, why))
    if not ok:
        FAILS.append(tag)


def reading(tick, hostiles=(), lords=(), storyteller=False):
    return {"tick": tick, "storyteller": storyteller, "queued": 0, "unread": [],
            "maps": [{"id": 0, "hostiles": list(hostiles), "hostilesTotal": len(hostiles), "lords": list(lords),
                      "threats": [], "fires": 0, "colonists": [], "conditions": []}]}


MECHS = [{"id": "Mech_Cyclops2803", "def": "Mech_Cyclops", "faction": "Mechanoid", "dormant": True, "fogged": True,
          "x": 162, "z": 187, "lord": "LordJob_SleepThenAssaultColony"}]
MECH_LORD = [{"faction": "Mechanoid", "job": "LordJob_SleepThenAssaultColony", "pawns": 3}]
ENEMY = {"id": "Human16500", "def": "Human", "faction": "Pirate", "x": 14, "z": 14}
ENEMY_LORD = {"faction": "Pirate", "job": "LordJob_AssaultColony", "pawns": 1}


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
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
