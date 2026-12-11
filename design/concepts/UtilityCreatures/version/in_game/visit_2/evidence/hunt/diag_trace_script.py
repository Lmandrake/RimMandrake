"""Diagnostic (visit 2, not a check): rerun sc_command_yard and trace the digger's job every 25 ticks from the moment the
FlowWorks maxDigDepth is set to 6 until the command ends. Read-only on the mod. Run under python.exe from the repo root."""
import json, os, sys
sys.path.insert(0, os.path.join("src", "RimMandrake", "UtilityCreatures"))
sys.path.insert(0, os.path.join("src", "RimMandrake", "Utils"))
import validation as V
from rimbridge_client import RimBridge, resolve_endpoint

TRACE = {"on": False, "rows": [], "dig": None}
_orig_call = V._call
_orig_adv = V._advance


def call(bridge, tool, **kw):
    r = _orig_call(bridge, tool, **kw)
    return r


STEP = int(os.environ.get("DIAG_STEP", "25"))


def adv(bridge, ticks):
    if not TRACE["on"] or STEP >= int(ticks):
        return _orig_adv(bridge, ticks)
    left = int(ticks)
    while left > 0:
        last = _orig_adv(bridge, min(STEP, left))
        left -= min(STEP, left)
        nid = TRACE["dig"]
        if nid:
            st = V._state(bridge, nid)
            row = {k: st.get(k) for k in ("job", "activeCmd", "remCells", "giveUp", "pos", "inspect")}
            if not TRACE["rows"] or {k: v for k, v in TRACE["rows"][-1].items() if k != "n"} != row:
                row["n"] = len(TRACE["rows"])
                TRACE["rows"].append(row)
                if st.get("activeCmd") == "False":
                    TRACE["on"] = False
                    try:
                        TRACE.setdefault("ends", []).append(_orig_call(bridge, "jawa/pawn_get", pawn=next((a["sid"] for a in V.READY if str(a.get("nid")) == str(nid)), "RM_UtilityDigger%s" % nid)))
                    except Exception as e:  # noqa
                        TRACE.setdefault("ends", []).append(str(e))
                    if left > 0:
                        last = _orig_adv(bridge, left)
                    return last
    return last


V._call = call
V._advance = adv
_orig_drag = V._drag


def drag(bridge, nid, *a):
    r = _orig_drag(bridge, nid, *a)
    if "Digger" in str(V._state(bridge, nid).get("def")) and r.get("accepted") == "True":
        if TRACE.get("logged") != nid:
            TRACE["logged"] = nid
            sid = next((a["sid"] for a in V.READY if str(a.get("nid")) == str(nid)), "RM_UtilityDigger%s" % nid)
            TRACE["joblog"] = bridge.call("rimworld/execute_debug_action", {"path": "Actions\\T: Toggle Job Logging", "pawnId": "Thing_" + sid}).get("success")
        TRACE["dig"] = nid
        TRACE["on"] = True
        TRACE["rows"].append({"drag": list(a), "tick": None})
    return r


V._drag = drag

host, port, token = resolve_endpoint()
with RimBridge(host, port, token) as b:
    for attempt in range(3):
        S = V.Scene("sc_command_yard", b, shots=None)
        V.CAST_NIDS.clear()
        TRACE["rows"].clear(); TRACE["on"] = False; TRACE["logged"] = None
        aborted = None
        try:
            S.notes["fresh_map"] = V._fresh_map(b)
            V.CHAINS["sc_command_yard"](S, plant=None)
        except V.CouldNotAsk as e:
            aborted = str(e)
        finally:
            V._static(b, "ProofSettings", "reset")
        if aborted and "did not read back clear" in aborted:
            continue
        break
    res = S.result(aborted)
out = {"verdict": res["verdict"], "changed": res["claims"].get("dig_pit.changed_setting_depth"),
       "trace": TRACE["rows"], "ends": TRACE.get("ends"), "joblog": TRACE.get("joblog"), "dig_nid": TRACE.get("dig"), "aborted": aborted,
       "notes": {k: S.notes.get(k) for k in ("hungry_digger", "changed_depth_end", "fresh_map", "map")}, "nonpass": {k: v for k, v in res["claims"].items() if v.get("verdict") != "PASS"}}
open(os.path.join("Transient", "uc_v2", "diag_depth.json"), "w").write(json.dumps(out, indent=1, default=str))
print(json.dumps(out, default=str)[:3000])
