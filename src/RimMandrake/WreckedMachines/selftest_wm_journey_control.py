#!/usr/bin/env python3
"""selftest_wm_journey_control: the journeys' control (validation._state_calls over the _CallRecorder record) flags every
state-changing call that play could not make, and passes the acts the journey is allowed: orders, clock, saves and loads,
the player acts of PLAYER_ACT_FORMS, reads, and a capture.

Guards (the danger): a control that passes a forbidden call reads PASS on a journey done by command (bar whole_journey: "nothing
done by a command"); a control that flags the journey's own captures reads FAIL on every run that takes the captures its row
asks for (journey run 13, 2026-12-13: three jawa/clear_ui calls, each the UI clear that suite.screenshot makes before a shot,
failed control_orders_only on a journey that reached its end by colonists' work).

Offline: a fake session; no game. Exit 0 PASS, 1 FAIL.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck"))

import validation as V  # noqa: E402


class _Session(object):
    def call(self, tool, *a, **kw):
        return {"success": True}


class _T(object):
    def __init__(self):
        self.session = _Session()

    def _guard(self):
        return True


# Calls that play could not make: each must be flagged.
PLANTED = [
    ("jawa/static_call", {"method": "SetLevel", "args": "x"}),
    ("jawa/static_call", {"method": "CompleteRepair", "args": "x"}),
    ("jawa/static_call", {"method": "FinishStudy", "args": "x"}),
    ("jawa/research_progress", {"action": "finish"}),
    ("jawa/build_batch", {"ops": "RM_WM_AutomatedSmelter_Refurbished:10,10"}),
    ("jawa/spawn_batch", {"ops": "ComponentIndustrial:10,10,5"}),
    ("jawa/set_forbidden", {"rect": "1,1,1,1", "forbidden": True}),
    ("jawa/study_record", {"action": "reset_all"}),
    ("jawa/pawn_need", {"action": "need", "need": "Joy"}),
]
# The journey's allowed acts: none may be flagged.
ALLOWED = [
    ("jawa/designate_batch", {"designation": "Uninstall"}),
    ("jawa/install_blueprint", {"thing": "m"}),
    ("rimworld/execute_gizmo", {"gizmoId": "g"}),
    ("jawa/safe_advance", {"ticks": 2000}),
    ("rimworld/save_game", {"saveName": "s"}),
    ("jawa/research_progress", {"action": "set_current", "defName": "p"}),
    ("jawa/window_list_close", {"typeName": "Dialog_NodeTree"}),
    ("jawa/set_forbidden", {"rect": "1,1,1,1", "forbidden": False}),
    ("jawa/static_call", {"method": "Level", "args": "x"}),
    ("jawa/study_record", {}),
    ("jawa/pawn_need", {"action": "need", "need": "Food"}),
    ("jawa/list_things", {"defName": "Steel"}),
    # a capture: suite.screenshot clears the UI, then shoots
    ("jawa/clear_ui", {}),
    ("rimworld/screenshot_cell_rect", {"x": 1, "z": 1, "width": 5, "height": 5}),
]


def _flagged(calls):
    t = _T()
    t.session = V._CallRecorder(t.session)
    for tool, args in calls:
        t.session.call(tool, **args)
    return V._state_calls(t)


def main():
    fails = []
    for tool, args in PLANTED:
        if not _flagged([(tool, args)]):
            fails.append("planted call passed the control: %s %s" % (tool, args))
    for tool, args in ALLOWED:
        bad = _flagged([(tool, args)])
        if bad:
            fails.append("allowed act flagged by the control: %s" % (bad,))
    if fails:
        print("selftest_wm_journey_control: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("selftest_wm_journey_control: PASS (%d planted calls flagged, %d allowed acts passed)" % (len(PLANTED), len(ALLOWED)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
