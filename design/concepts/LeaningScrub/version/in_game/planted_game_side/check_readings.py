#!/usr/bin/env python3
"""Outcome check of RIMMANDRAKE_PLANT_LEANINGSCRUB_GAME_SIDE_FAULTS_AT_STAGE_SIX, one plant at a time.

    python3 design/concepts/LeaningScrub/version/in_game/planted_game_side/check_readings.py <PLANT_ID>

Danger guarded: a Stage 6 scene that stays green when its game-side code is broken (blind cycle 1 found five plants
that every offline suite let through). The need is met only when the plant's live scene was seen FAIL on the plant
build AND PASS on the real build, on a named live game, each reading with an evidence path that exists in the repo.
readings.jsonl beside this file holds one JSON object per live reading:
    {"plant": ID, "build": "plant"|"real", "reading": "PASS"|"FAIL"|"UNMEASURED", "scene": ..., "game": ...,
     "sha": ..., "evidence": "<repo path>"}
Exit 0: both readings stand (prints MET). Exit 1: a reading is missing or wrong (prints UNMET and which).
Exit 2: the record cannot be read (prints COULD NOT LOOK and why); never read as met or unmet.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 6))
PLANTS = ("PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT", "PF_GS_WITNESS_SEES_THROUGH_WALLS", "PF_GS_ROUTE_ALLOWS_AFTER_END",
          "PF_GS_FUEL_CANE_HEAT_ALWAYS", "PF_GS_ECONCAPTURE_DROPS_SPLIT_CONSUME")


def verdict(plant, rows, exists):
    """(met, why). Takes the newest row of each build for the plant."""
    newest = {}
    for r in rows:
        if isinstance(r, dict) and r.get("plant") == plant and r.get("build") in ("plant", "real"):
            newest[r["build"]] = r
    want = {"plant": "FAIL", "real": "PASS"}
    missing = []
    for build, reading in want.items():
        r = newest.get(build)
        if r is None:
            missing.append("no %s-build reading" % build)
        elif r.get("reading") != reading:
            missing.append("%s build read %s, needs %s" % (build, r.get("reading"), reading))
        elif not (r.get("game") and r.get("scene") and r.get("evidence") and exists(r["evidence"])):
            missing.append("%s build reading lacks game, scene or an existing evidence path" % build)
    return (not missing), "; ".join(missing) or "plant FAIL and real PASS both stand"


def main(argv):
    if len(argv) != 2 or argv[1] not in PLANTS:
        print("COULD NOT LOOK: give one plant id of %s" % ", ".join(PLANTS))
        return 2
    path = os.path.join(HERE, "readings.jsonl")
    rows = []
    if os.path.exists(path):
        try:
            with open(path) as f:
                rows = [json.loads(l) for l in f if l.strip()]
        except (OSError, ValueError) as e:
            print("COULD NOT LOOK: %s unreadable: %s" % (path, e))
            return 2
    met, why = verdict(argv[1], rows, lambda p: os.path.exists(os.path.join(ROOT, p)))
    print("%s %s: %s" % ("MET" if met else "UNMET", argv[1], why))
    return 0 if met else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
