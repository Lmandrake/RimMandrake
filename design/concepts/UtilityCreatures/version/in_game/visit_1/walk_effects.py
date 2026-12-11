#!/usr/bin/env python3
"""walk_effects.py -- run the effects of the UtilityCreatures walk's command stations on the staged walk save.

Run under Windows python through the bridge holder, on a game that walk_stage.py has staged with
UtilityCreatures_0.1.0_walk_v6 (the game paused, the animals at their stations):

    python3 src/RimMandrake/rimflow/game_lock.py run a --for "<why>" -- python.exe <this file>

It does what the walk asks the user to do, through the mod's own proof helpers (validation.py: ProofTriggerDrag is
the designator's drag): station 3, a feller dragged over bare ground and a digger dragged over soil and a stone tile
(each refused at once, nothing stored); station 1, the trained feller dragged over its stand of oaks; station 2, the
trained digger dragged over a 2 x 3 plot. It then advances the game in 250-tick steps, only until both commands have
finished (or STEP_LIMIT steps), tops up the animals' needs as validation.py does, and prints one JSON object: each drag's
answer and the animals' state after each step. The game ends paused. It changes the live game only: the keeper save
on disk is untouched, so walk_stage.py stages the walk again afterwards.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 6))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "UtilityCreatures"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import validation as V  # noqa: E402
import rimbridge_client as rbc  # noqa: E402

STEP, STEP_LIMIT = 250, 40          # at most 10,000 ticks: the visit measured one animal's cut at about 2,900 ticks
FELLER_ROCK = (95, 124, 96, 125)    # station 3: bare ground
DIGGER_MIXED = (96, 126, 98, 126)   # station 3: soil and the stone-tile strip
STAND = (74, 130, 79, 133)          # station 1: the oaks with the bush, grass, chunk and wall mixed in
PLOT = (88, 124, 89, 126)           # station 2: two by three squares of soil


def main():
    host, port, token = rbc.resolve_endpoint()
    b = rbc.RimBridge(host=host, port=port, token=token, timeout=120).connect()
    pawns = V._call(b, "jawa/list_pawns").get("pawns") or []
    by = {p["id"]: p for p in pawns}
    pick = lambda kind: sorted((p for p in pawns if p.get("kindDef") == kind), key=lambda p: p["id"])  # noqa: E731
    out = {"kind_rows": {}, "drags": {}, "steps": []}
    # the trained ones are the pair whose command button shows: the gizmo state says which
    animals = {}
    for kind in V.SPECIES:
        for p in pick(kind):
            nid = int(p["id"][len(kind):])
            st = V._state(b, nid)
            out["kind_rows"][p["id"]] = {"x": p["x"], "z": p["z"], "gizmo": st.get("gizmo")}
            if st.get("gizmo") == "True" and kind not in animals:
                animals[kind] = {"sid": p["id"], "nid": nid}
    dig, fel = animals.get("RM_UtilityDigger"), animals.get("RM_UtilityFeller")
    if not dig or not fel:
        print(json.dumps(dict(out, error="no trained digger or feller found by the gizmo state")))
        return 2
    out["drags"]["station3_feller_bare_ground"] = V._drag(b, fel["nid"], *FELLER_ROCK)
    out["drags"]["station3_digger_soil_and_tile"] = V._drag(b, dig["nid"], *DIGGER_MIXED)
    out["after_refusals"] = {}
    for key, animal in (("fel", fel), ("dig", dig)):
        state = V._state(b, animal["nid"])
        out["after_refusals"][key] = {k: state.get(k) for k in ("activeCmd", "remCells")}
    if (any(drag.get("accepted") != "False" for drag in out["drags"].values())
            or any(state["activeCmd"] != "False" or state["remCells"] != "0"
                   for state in out["after_refusals"].values())):
        print(json.dumps(dict(out, error="station 3 did not refuse both drags without storing a command")))
        return 4
    V.READY[:] = [fel, dig]
    V._ready(b, fel, dig)
    out["drags"]["station1_feller_stand"] = V._drag(b, fel["nid"], *STAND)
    out["drags"]["station2_digger_plot"] = V._drag(b, dig["nid"], *PLOT)
    if out["drags"]["station1_feller_stand"].get("accepted") != "True" or \
            out["drags"]["station2_digger_plot"].get("accepted") != "True":
        print(json.dumps(dict(out, error="a station's valid drag was refused: no effect to run")))
        return 3
    for i in range(STEP_LIMIT):
        tick = V._advance(b, STEP)
        sf, sd = V._state(b, fel["nid"]), V._state(b, dig["nid"])
        out["steps"].append({"tick": tick, "fel": {k: sf.get(k) for k in ("activeCmd", "remCells", "pen", "inspect")},
                             "dig": {k: sd.get(k) for k in ("activeCmd", "remCells", "inspect")}})
        if sf.get("activeCmd") == "False" and sd.get("activeCmd") == "False":
            break
    out["animals"] = {"fel": fel, "dig": dig}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
