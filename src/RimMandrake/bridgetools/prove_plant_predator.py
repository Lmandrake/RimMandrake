"""MIASMA_SCUTTLER_PREDATION_1 -- minimal+Miasma quicktest proof that
RM_CompPlantPredator actually kills a scuttler pawn within range."""
_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]  # repo root, derived (not hardcoded)
import sys, json, time
sys.path.insert(0, str(_RM_ROOT / 'src' / 'RimMandrake' / 'Utils'))
import rimbridge_client as rb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proof_exit


host, port, token = rb.resolve_endpoint()
S = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
S.connect()


def call(t, **p):
    r = S.call(t, p) or {}
    if isinstance(r, dict) and r.get("content"):
        try:
            r = json.loads(r["content"][0]["text"])
        except Exception:
            pass
    return r


print("== defs sanity ==")
d = call("jawa/get_defs", defs="ThingDef/RM_Ullavess")
print(json.dumps(d, indent=2)[:800])

print("== start_debug_game_ready ==")
r = call("rimworld/start_debug_game_ready", timeoutMs=120000, readiness="mapData", pauseIfNeeded=True)
print(json.dumps(r, indent=2)[:500])
if r.get("success") is not True:
    proof_exit.could_not_look("quicktest start was refused: " + json.dumps(r)[:300])

import os as _os
sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'Utils'))
from await_lifecycle import await_lifecycle  # noqa: E402
lc = await_lifecycle(call, "map_ready", 60)
st = lc.last or {}
if not lc.ok:  # a failed start leaves the old map: stop before touching it
    proof_exit.could_not_look(lc.reason)
print("programState:", st.get("programState"))

info = call("rimworld/get_game_info")
print("map info:", json.dumps(info, indent=2)[:400])

# PLANTPREDATORPROOF_FIX_NO_SPAWN_NO_VERDICT: 'ops' is jawa/spawn_batch's format; rimworld/spawn_thing takes
# defName/x/z, so the plant was never placed. list_pawns has no animalsOnly filter and hides the dead unless
# includeCorpses, and the script printed rows with no verdict -- it now judges the one prey it spawned, by id.
plant_r = call("jawa/spawn_batch", ops="RM_Ullavess:20,20")
print("spawn plant:", json.dumps(plant_r, indent=2)[:400])
plants = call("jawa/list_things", defName="RM_Ullavess", rect="20,20,1,1", limit=5)
if not plants.get("countMatched"):
    print("UNMEASURED: no RM_Ullavess at (20,20) after spawning:", json.dumps(plants)[:300])
    sys.exit(2)

prey_r = call("jawa/spawn_pawn", kindDef="RM_Karravel", x=21, z=20, faction="none")
print("spawn prey:", json.dumps(prey_r, indent=2)[:600])
prey_ids = [p.get("id") for p in (prey_r.get("pawns") or []) if p.get("spawned")]
if not prey_r.get("success") or len(prey_ids) != 1:
    print("UNMEASURED: wild RM_Karravel did not spawn")
    sys.exit(2)
prey_id = prey_ids[0]


def prey_row():
    r = call("jawa/list_pawns", includeCorpses=True, includeHealth=True, limit=5000)
    if not isinstance(r.get("pawns"), list):
        print("UNMEASURED: jawa/list_pawns failed:", json.dumps(r)[:300])
        sys.exit(2)
    return next((p for p in (r.get("pawns") or []) if p.get("id") == prey_id), None)


before = prey_row()
print("prey before:", json.dumps(before)[:400])

print("== stepping ticks (aiming past one TickLong interval) ==")
for _ in range(3):
    call("rimworld/step_game_ticks", ticks=2500)

after = prey_row()
print("prey after:", json.dumps(after)[:400])

logs = call("jawa/drain_log", errorsOnly=True)
print("== error logs ==")
print(json.dumps(logs, indent=2)[:3000])

def hediffs(row):
    return sorted(str(h.get("def")) for h in (((row or {}).get("health") or {}).get("hediffs") or []) if isinstance(h, dict))


# the plant kills by Pawn.Kill(null), which adds NO hediff; a death by anything else on the quicktest map
# (a hunter, cold, heat, toxic air) leaves one - so an unchanged hediff set is what ties the death to the plant
attributed = hediffs(after) == hediffs(before)
if after and after.get("dead") and not attributed:
    print("prey died WITH new hediffs %s (before %s): not the plant's Kill(null)" % (hediffs(after), hediffs(before)))
ok = bool(before and not before.get("dead") and after and after.get("dead") and attributed)
print("VERDICT: prey %s alive before, %s after 7500 ticks beside the plant => %s"
      % (prey_id, "dead" if after and after.get("dead") else "NOT dead/unseen", "PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
