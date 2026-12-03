#!/usr/bin/env python3
"""Selftest: verify wild pawn selection and the volley readback search.

Step 1 passes only when the one selected row has both the ID that jawa/spawn_pawn returned and the kind
RSW_Vozzik. Each half has a case where only that half is wrong. The fake answers with the real tools' keys:
spawn rows carry `id`, selected rows carry {id, name, kind, faction}. Runs offline with a fake RimBridge;
exit 0 = all cases pass.
"""
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prove_noncolonist_ability as pna  # noqa: E402


class _FakeBridge:
    def __init__(self, select_reply, volley_window):
        self._select_reply = select_reply
        self._volley_window = volley_window
        self._fuel_reads = 0

    def connect(self):
        return None

    def call(self, tool, params=None):
        p = params or {}
        if tool == "rimworld/start_debug_game_ready":
            return {"success": True}
        if tool == "rimworld/get_ui_state":
            return {"programState": "Playing"}
        if tool == "rimworld/get_game_info":
            return {"mapCount": 1}
        if tool == "jawa/spawn_pawn":
            kind = p.get("kindDef")
            if kind == "RSW_Vozzik":
                return {"pawns": [{"id": "RSW_Vozzik100"}]}
            if kind == "RSW_Zhakka":
                return {"pawns": [{"id": "RSW_Zhakka101"}]}
            return {"pawns": [{"id": "Human102"}]}
        if tool == "jawa/select_things":
            return self._select_reply
        if tool == "jawa/grant_ability":
            return {"success": True, "trackerCreated": True, "alreadyHad": False, "abilityCountAfter": 1}
        if tool == "rimworld/step_game_ticks":
            return {"success": True}
        if tool == "jawa/pawn_use_ability":
            if p.get("action") == "list":
                return {
                    "success": True,
                    "action": "list",
                    "result": {
                        "pawn": {"position": {"x": 100, "z": 100}},
                        "abilities": [{"def": "RSW_VoltmawPlasmaVolley"}],
                    },
                }
            if p.get("mode") == "verb" and p.get("waitTicks") == 0:
                return {"accepted": False, "refusedBy": "Verb.CanHitTarget is false for cell (100,180)"}
            fired = on_cooldown = True
            if self._volley_window and p.get("ability") == "RSW_VoltmawPlasmaVolley":
                first_tick, expiry_tick = self._volley_window
                wait = p["waitTicks"]
                fired = wait >= first_tick
                on_cooldown = fired and wait < expiry_tick
            return {
                "accepted": True,
                "ticksElapsed": p.get("waitTicks", 0),
                "readBack": {
                    "lastCastTickAdvanced": fired,
                    "onCooldown": on_cooldown,
                    "cooldownTicksRemaining": 120 if on_cooldown else 0,
                    "currentJob": "Wait",
                },
            }
        if tool == "jawa/list_things":
            self._fuel_reads += 1
            return {"countMatched": 0 if self._fuel_reads == 1 else 6}
        return {"success": True}


def run_case(select_reply, volley_window=None):
    pna.RESULTS.clear()
    fake = _FakeBridge(select_reply, volley_window)
    with patch.object(pna.rb, "resolve_endpoint", return_value=("127.0.0.1", 0, "tok")), \
         patch.object(pna.rb, "RimBridge", return_value=fake), \
         patch.object(sys, "argv", ["prove_noncolonist_ability.py"]):
        rc = pna.main()
    step1 = next((ok for name, ok, _ in pna.RESULTS if name.startswith("1. ")), None)
    return rc, step1


def main():
    vozzik = {"id": "RSW_Vozzik100", "name": "Vozzik", "kind": "RSW_Vozzik", "faction": None}
    selected_vozzik = {"success": True, "selectedCount": 1, "selected": [vozzik]}
    cases = [
        (
            "real RSW_Vozzik row passes step 1 and whole proof",
            selected_vozzik,
            (0, True),
        ),
        (
            "wrong pawn kind fails step 1",
            {"success": True, "selectedCount": 1,
             "selected": [{"id": "Human102", "name": "Alice", "kind": "Colonist", "faction": "PlayerColony"}]},
            (1, False),
        ),
        (
            "a colonist named Vozzik is not the selected wild pawn",
            {"success": True, "selectedCount": 1,
             "selected": [{"id": "Human102", "name": "Vozzik", "kind": "Colonist", "faction": "PlayerColony"}]},
            (1, False),
        ),
        (
            "another wild vozzik (right kind, wrong ID) fails step 1",
            {"success": True, "selectedCount": 1,
             "selected": [{"id": "RSW_Vozzik999", "name": "Vozzik", "kind": "RSW_Vozzik", "faction": None}]},
            (1, False),
        ),
        (
            "the spawned ID with a substituted kind fails step 1",
            {"success": True, "selectedCount": 1,
             "selected": [{"id": "RSW_Vozzik100", "name": "Vozzik", "kind": "Colonist", "faction": None}]},
            (1, False),
        ),
        (
            "wrong selectedCount fails step 1 even with the correct row",
            {**selected_vozzik, "selectedCount": 2},
            (1, False),
        ),
        (
            "empty selection fails step 1",
            {"success": True, "selectedCount": 0, "selected": []},
            (1, False),
        ),
    ]
    bad = 0
    for label, reply, want in cases:
        got = run_case(reply)
        ok = got == want
        print("%s %s: got=%r want=%r" % ("ok  " if ok else "FAIL", label, got, want))
        bad += not ok
    got = run_case(selected_vozzik, volley_window=(291, 300))
    want = (0, True)
    ok = got == want
    print("%s narrow volley window: got=%r want=%r" % ("ok  " if ok else "FAIL", got, want))
    bad += not ok
    print("PASS" if not bad else "FAIL: %d case(s)" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
