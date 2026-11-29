"""Share run probe (venom_wait_out never envenomed, ArchBig 2026-11-29): stage the wait-out's bite as _bite_until does
(drafted colonist, fire-at-will off; a wild RM_Flamefang beside it, ManhunterPermanent) and read, every 90 ticks, the
biter's job, position and mental state and the victim's hediffs. usage: bite_probe.py X Z [polls]"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
from rimbridge_client import RimBridge, resolve_endpoint
X, Z = int(sys.argv[1]), int(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 30
h, p, tok = resolve_endpoint()
def first_id(r):
    return ((r.get("pawns") or [{}])[0]).get("id")
with RimBridge(h, p, tok) as rb:
    v = first_id(rb.call("jawa/spawn_pawn", {"kindDef": "Colonist", "x": X, "z": Z, "faction": "player", "count": 1}))
    print("victim", v, rb.call("jawa/set_draft", {"pawnId": v, "drafted": True, "fireAtWill": False}).get("success"))
    b = first_id(rb.call("jawa/spawn_pawn", {"kindDef": "RM_Flamefang", "x": X + 1, "z": Z, "faction": "none", "count": 1}))
    m = rb.call("jawa/pawn_mental", {"pawn": b, "action": "start", "state": "ManhunterPermanent"})
    print("biter", b, "mental:", json.dumps(m)[:300])
    for i in range(N):
        rb.call("rimworld/step_game_ticks", {"ticks": 90, "pauseFirst": True}); a = rb.call("rimworld/get_game_info", {})
        ss = rb.call("jawa/site_state", {})
        st = dict((q.get("id"), q) for q in (ss.get("pawns") or []))
        lp = dict((q.get("id"), q) for q in (rb.call("jawa/list_pawns", {"limit": 500, "includeHealth": True}).get("pawns") or []))
        bv, vv = lp.get(b) or {}, lp.get(v) or {}
        hs = [x.get("def") for x in ((vv.get("health") or {}).get("hediffs") or []) if isinstance(x, dict)]
        print(i, "adv", a.get("ticksGame") or (a.get("state") or {}).get("tick"), "", "| biter", bv.get("x"), bv.get("z"),
              "dead" if bv.get("dead") else "", "downed" if bv.get("downed") else "", "hostile=%s" % bv.get("hostile"),
              "job=%s" % (st.get(b) or {}).get("job"), json.dumps({k: (st.get(b) or {}).get(k) for k in ("mental", "mentalState", "state") if (st.get(b) or {}).get(k)}),
              "| victim", vv.get("x"), vv.get("z"), "job=%s" % (st.get(v) or {}).get("job"), hs)
        if "RM_FlamefangVenom" in hs:
            print("VENOM LANDED at poll", i); break
    if "--keys" in sys.argv:
        print(sorted((st.get(b) or {}).keys()))
