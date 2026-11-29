"""Share run probe: a flamefang bites a drafted colonist (as _bite_until stages it); kill the biter (jawa/kill_hostiles),
remove every new wound with jawa/pawn_health remove (as clear_wounds does), then read the victim's hediffs and position
at +0, +600, +2500, +10000 ticks. usage: clear_probe.py X Z"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
from rimbridge_client import RimBridge, resolve_endpoint
X, Z = int(sys.argv[1]), int(sys.argv[2])
h, p, tok = resolve_endpoint()
def fid(r): return ((r.get("pawns") or [{}])[0]).get("id")
def row(rb, pid):
    for q in rb.call("jawa/list_pawns", {"limit": 500, "includeHealth": True, "includeCorpses": True}).get("pawns") or []:
        if q.get("id") == pid: return q
def hs(q): return [(x.get("def"), round(x.get("severity") or 0, 3), x.get("part")) for x in (((q or {}).get("health") or {}).get("hediffs") or [])]
with RimBridge(h, p, tok) as rb:
    v = fid(rb.call("jawa/spawn_pawn", {"kindDef": "Colonist", "x": X, "z": Z, "faction": "player", "count": 1}))
    rb.call("jawa/set_draft", {"pawnId": v, "drafted": True, "fireAtWill": False})
    before = [d for d, _, _ in hs(row(rb, v))]
    b = fid(rb.call("jawa/spawn_pawn", {"kindDef": "RM_Flamefang", "x": X + 1, "z": Z, "faction": "none", "count": 1}))
    rb.call("jawa/pawn_mental", {"pawn": b, "action": "start", "state": "ManhunterPermanent"})
    for i in range(40):
        rb.call("rimworld/step_game_ticks", {"ticks": 90, "pauseFirst": True})
        if "RM_FlamefangVenom" in [d for d, _, _ in hs(row(rb, v))]: break
    print("landed after polls", i + 1, hs(row(rb, v)))
    print("kill", json.dumps(rb.call("jawa/kill_hostiles", {"pawnDef": "RM_Flamefang", "destroyCorpses": True}))[:200])
    new = [d for d, _, _ in hs(row(rb, v))]
    for d in before:
        if d in new: new.remove(d)
    for d in new:
        if d != "RM_FlamefangVenom":
            print("remove", d, json.dumps(rb.call("jawa/pawn_health", {"pawn": v, "action": "remove", "hediff": d}))[:300])
    q = row(rb, v); print("+0", q.get("x"), q.get("z"), q.get("downed"), hs(q), (q.get("health") or {}).get("bleedRate"))
    for n in (600, 1900, 7500):
        rb.call("rimworld/step_game_ticks", {"ticks": n, "pauseFirst": True})
        q = row(rb, v); print("+%d" % n, q.get("x"), q.get("z"), q.get("downed"), q.get("dead"), hs(q), (q.get("health") or {}).get("bleedRate"))
