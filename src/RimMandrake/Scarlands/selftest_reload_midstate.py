#!/usr/bin/env python3
"""Offline selftest for Scarlands/validation.py's reload_midstate chain.

Danger guarded: three of the four RELOAD_STEPS used mid=(key, None), which disabled the mid-flight guard. On an
ordinary Warscar map with an idle RM_Chotrix, idle RM_ProjectorCore/ring, or idle RM_HospiceCradle, reload_midstate
saved, reloaded, compared idle==idle, and returned PASS instead of UNMEASURED — letting broken ExposeData persistence
that resets mid-flight timers/stage/parts to idle defaults pass unnoticed.

Proves offline (fake bridge session, no game):
  1. Every RELOAD_STEPS row rejects idle/unarranged state as UNMEASURED with zero save/load calls.
  2. Every RELOAD_STEPS row passes when mid-flight state survives reload unchanged (including ring parts carried by a
     hauler whether kept in hand or set down on reload).
  3. Planted reload faults (dropped sweepActive, reset ring cond, lost or duplicated carried ComponentIndustrial,
     cradle reset to empty, chotrix timers reset to defaults) each FAIL their component.
  4. reload_step_problems() passes on the real file and flags a planted mid=(key, None) regression.
"""
import copy
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
MODCHECK = os.path.join(UTILS, "modcheck")
for p in (UTILS, MODCHECK, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

from modcheck import suite as S  # noqa: E402
import validation as V  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else (" -- %r" % (detail,))))
    if not cond:
        FAILS.append("%s: %r" % (name, detail))


def _idle_state():
    return {
        "settling": {"sweepActive": "False", "sweepCellsPerStep": "0", "calmTicks": "0",
                     "windyTicks": "0", "downwind": "120.0", "buried": "[]"},
        "ring": {"cond": "2", "evaluated": "False"},
        "cradle_inspect": ["Empty. Haul an intact kneeling chassis here."],
        "chotrix": {"revealUntil": "-1", "fleeUntil": "-1", "lastStrike": "-99999"},
        "ground_components": [10],
        "pawns": [{"id": "Human1", "job": "Wait_Wander", "carried_def": "null", "carried_count": "null"}],
    }


def _midflight_state():
    return {
        "settling": {"sweepActive": "True", "sweepCellsPerStep": "500", "calmTicks": "0",
                     "windyTicks": "250", "downwind": "120.0", "buried": "[(10,0,10)]"},
        "ring": {"cond": "1", "evaluated": "True"},
        "cradle_inspect": ["Unit 4821: lights", "Time left in this stage: 12.0 hours"],
        "chotrix": {"revealUntil": "12240", "fleeUntil": "12900", "lastStrike": "12000"},
        "ground_components": [10],
        "pawns": [{"id": "Human1", "job": "RM_RepairRing", "carried_def": "ComponentIndustrial", "carried_count": "2"}],
    }


class FakeReloadSession(object):
    def __init__(self, state, on_load=None):
        self.state = copy.deepcopy(state)
        self.on_load = on_load
        self.saves = []
        self.loads = []
        self.drag_state = {"victimDragged": "True", "lastVictim": "Victim1"}

    def call(self, tool, **kw):
        if tool == "jawa/map_comp_read":
            return {"success": True, "values": dict(self.state["settling"]), "missing": []}
        if tool == "jawa/comp_read":
            if kw.get("comp") == "WarscarRing":
                return {"success": True, "values": dict(self.state["ring"]), "missing": []}
            if kw.get("comp") == "Chotrix":
                source = self.drag_state if kw.get("members") == "victimDragged,lastVictim" else self.state["chotrix"]
                return {"success": True, "values": dict(source), "missing": []}
        if tool == "jawa/list_things":
            dn = kw.get("defName")
            if dn == "RM_Chotrix":
                return {"success": True, "things": [{"id": "Chotrix1", "def": dn}]}
            if dn == "RM_HospiceCradle":
                return {"success": True, "things": [{"id": "Cradle1", "def": dn}]}
            if dn == "ComponentIndustrial":
                return {"success": True, "things": [
                    {"id": "Comp%d" % i, "def": dn, "stackCount": n}
                    for i, n in enumerate(self.state["ground_components"])
                ]}
            return {"success": True, "things": []}
        if tool == "jawa/inspect_string":
            return {"success": True, "things": [{"id": "Cradle1", "inspect": list(self.state["cradle_inspect"])}]}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": [{"id": p["id"]} for p in self.state["pawns"]]}
        if tool == "jawa/thing_read":
            want = set(str(kw.get("thingIds") or "").split(","))
            rows = []
            if "Chotrix1" in want:
                dragging = self.state.get("chotrix_dragging", True)
                rows.append({"id": "Chotrix1", "values": {
                    "jobs.curJob.def.defName": "RM_ChotrixDragKill" if dragging else "Wait_Wander",
                    "carryTracker.CarriedThing.InnerPawn": "Victim1" if dragging else "null",
                }, "missing": []})
            for p in self.state["pawns"]:
                if p["id"] in want:
                    rows.append({
                        "id": p["id"],
                        "values": {
                            "jobs.curJob.def.defName": p["job"],
                            "carryTracker.CarriedThing.def.defName": p["carried_def"],
                            "carryTracker.CarriedThing.stackCount": p["carried_count"],
                        },
                        "missing": [],
                    })
            return {"success": True, "rows": rows}
        if tool == "rimworld/save_game":
            self.saves.append(kw.get("saveName"))
            return {"success": True}
        if tool == "rimworld/load_game_ready":
            name = kw.get("saveName")
            self.loads.append(name)
            if name == "rmReload_chotrix_mid_drag" and not self.state.get("keep_drag_state"):
                self.drag_state = {"victimDragged": "False", "lastVictim": "null"}
            if self.on_load:
                self.on_load(name, self.state)
            return {"success": True}
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": 250, "sizeZ": 250}
        return {"success": True}


def run_reload(state, on_load=None):
    sess = FakeReloadSession(state, on_load=on_load)
    ctx = S.TestContext(sess)
    chain = dict(V.suite.chains)["reload_midstate"]
    real_sleep = time.sleep
    time.sleep = lambda _s: None
    try:
        chain(ctx)
    finally:
        time.sleep = real_sleep
    verdicts = {c.name: (c.verdict, c.detail) for c in ctx.components}
    return verdicts, sess


def main():
    # 1. Idle/unarranged map: all four steps MUST read UNMEASURED and trigger zero reloads.
    verdicts, sess = run_reload(_idle_state())
    for step in V.RELOAD_STEPS:
        cname = step["key"] + "_survives_save_load"
        v, detail = verdicts.get(cname, (None, "missing"))
        check("idle map: %s reads UNMEASURED" % step["key"], v == S.UNMEASURED, (v, detail))
    check("idle map: zero save/load calls made", not sess.saves and not sess.loads, (sess.saves, sess.loads))

    # 1b. Partially arranged states that are still NOT mid-flight MUST read UNMEASURED.
    st = _midflight_state()
    st["ring"] = {"cond": "1", "evaluated": "True"}
    st["pawns"] = [{"id": "Human1", "job": "Wait_Wander", "carried_def": "null", "carried_count": "null"}]
    st["cradle_inspect"] = ["Unit 4821: lights", "Needs: component"]
    st["chotrix"] = {"revealUntil": "0", "fleeUntil": "-1", "lastStrike": "0"}
    verdicts, sess = run_reload(st)
    for key in ("ring_repair_parts_in_hauler", "cradle_mid_wake", "chotrix_mid_drag"):
        v, detail = verdicts[key + "_survives_save_load"]
        check("not-yet-midflight: %s reads UNMEASURED" % key, v == S.UNMEASURED, (v, detail))

    stale = _midflight_state()
    stale["chotrix_dragging"] = False
    verdicts, sess = run_reload(stale)
    check("historical Chotrix timers without an active drag read UNMEASURED",
          verdicts["chotrix_mid_drag_survives_save_load"][0] == S.UNMEASURED
          and "rmReload_chotrix_mid_drag" not in sess.saves,
          verdicts["chotrix_mid_drag_survives_save_load"])

    st2 = _midflight_state()
    st2["cradle_inspect"] = ["Unit 4821: diagnosis", "Time left in this stage: 1.0 days"]
    verdicts, _ = run_reload(st2)
    check("cradle stage 1 (diagnosis) reads UNMEASURED",
          verdicts["cradle_mid_wake_survives_save_load"][0] == S.UNMEASURED,
          verdicts["cradle_mid_wake_survives_save_load"])

    st3 = _midflight_state()
    st3["cradle_inspect"] = ["Unit 4821: waking", "Time left in this stage: 6.0 hours"]
    verdicts, _ = run_reload(st3)
    check("cradle stage 5 (waking) reads UNMEASURED",
          verdicts["cradle_mid_wake_survives_save_load"][0] == S.UNMEASURED,
          verdicts["cradle_mid_wake_survives_save_load"])

    # 2. Properly arranged mid-flight state that survives reload unchanged -> all 4 PASS.
    verdicts, sess = run_reload(_midflight_state())
    for step in V.RELOAD_STEPS:
        cname = step["key"] + "_survives_save_load"
        v, detail = verdicts.get(cname, (None, "missing"))
        check("arranged mid-flight: %s PASS" % step["key"], v == S.PASS, (v, detail))
    check("arranged mid-flight: four reloads ran", len(sess.loads) == 4, sess.loads)

    # 2b. Ring hauler sets the 2 carried components onto the ground on reload (total 10+2 == 12+0): still PASS.
    def drop_to_ground(name, state):
        if name == "rmReload_ring_repair_parts_in_hauler":
            state["ground_components"] = [10, 2]
            state["pawns"][0]["carried_def"] = "null"
            state["pawns"][0]["carried_count"] = "null"

    verdicts, _ = run_reload(_midflight_state(), on_load=drop_to_ground)
    check("ring hauler drops components cleanly to ground on load: PASS",
          verdicts["ring_repair_parts_in_hauler_survives_save_load"][0] == S.PASS,
          verdicts["ring_repair_parts_in_hauler_survives_save_load"])

    # 3. Planted faults: broken save/load persistence MUST FAIL each step.
    faults = [
        ("settling_sweep_midway", "sweep resets to False on load",
         lambda s: s["settling"].update(sweepActive="False")),
        ("ring_repair_parts_in_hauler", "ring cond resets to -1 on load",
         lambda s: s["ring"].update(cond="-1")),
        ("ring_repair_parts_in_hauler", "carried 2 components vanish on load",
         lambda s: s["pawns"][0].update(carried_def="null", carried_count="null")),
        ("ring_repair_parts_in_hauler", "carried 2 components duplicated on load",
         lambda s: s["ground_components"].append(2)),
        ("cradle_mid_wake", "cradle resets to empty on load",
         lambda s: s.__setitem__("cradle_inspect", ["Empty. Haul an intact kneeling chassis here."])),
        ("chotrix_mid_drag", "chotrix timers reset to defaults on load",
         lambda s: s["chotrix"].update(revealUntil="-1", fleeUntil="-1", lastStrike="-99999")),
    ]
    for key, label, mutate in faults:
        def _on_load(name, state, _key=key, _mutate=mutate):
            if name == "rmReload_" + _key:
                _mutate(state)
        verdicts, _ = run_reload(_midflight_state(), on_load=_on_load)
        v, detail = verdicts[key + "_survives_save_load"]
        check("planted fault (%s): %s -> FAIL" % (key, label), v == S.FAIL, (v, detail))

    stuck = _midflight_state()
    stuck["keep_drag_state"] = True
    verdicts, _ = run_reload(stuck)
    check("transient drag state survives load -> FAIL",
          verdicts["chotrix_mid_drag_survives_save_load"][0] == S.FAIL,
          verdicts["chotrix_mid_drag_survives_save_load"])

    # 4. Static guard catches a planted mid=(key, None) regression.
    check("reload_step_problems() clean on real RELOAD_STEPS", V.reload_step_problems() == [], V.reload_step_problems())
    saved = copy.deepcopy(V.RELOAD_STEPS)
    try:
        V.RELOAD_STEPS[3]["mid"] = ("lastStrike", None)
        bad = V.reload_step_problems()
        check("reload_step_problems() catches planted mid=(key, None)", bool(bad), bad)
    finally:
        V.RELOAD_STEPS[:] = saved

    print("RESULT: %s (%d failure(s))" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
