"""Visit 3 exploration beyond the bars (run under python.exe from the repo root, on the loaded season map).
E1: every switch off -> real save and load -> 1,000 ticks: new errors? does a trained digger still read its state?
E2: a commanded digger killed mid-command: new errors over 1,000 ticks? the sign/inspect path on a dead pawn.
E3: a commanded feller downed (not killed) mid-command: new errors? its command state after.
Prints one JSON object."""
import json
import os
import sys
import time

REPO = os.getcwd()
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "UtilityCreatures"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import validation as V  # noqa: E402
from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402

out = {}


def animals(b, defname):
    ps = V._call(b, "jawa/list_pawns", faction="player", limit=200).get("pawns") or []
    return [p for p in ps if p.get("def") == defname and not p.get("dead") and not p.get("downed")]


def nid(p):
    import re
    return int(re.search(r"(\d+)$", p["id"]).group(1))


def try_drag(b, n, x, z, w, kind):
    for dx, dz in ((3, 0), (-3, 0), (0, 3), (0, -3), (5, 5), (-5, -5), (6, -4), (-6, 4)):
        x0, z0 = x + dx, z + dz
        r = V._drag(b, n, x0, z0, x0 + w - 1, z0)
        if r.get("accepted") == "True":
            return r, (x0, z0)
    return r, None


host, port, token = resolve_endpoint()
with RimBridge(host, port, token) as b:
    mi = V._call(b, "jawa/map_info")
    out["map"] = {k: mi.get(k) for k in ("biome", "sizeX", "sizeZ")}
    # E1
    mark = V._log_mark(b)
    off = V._kv(V._static(b, "ProofSettings", "commandsEnabled=false,diggerNatureEnabled=false,fellerNatureEnabled=false"))
    V._reload(b, "RM_UtilityCreatures_v3_alloff")
    after_load = V._kv(V._static(b, "ProofSettings", ""))
    V._advance(b, 1000)
    digs = animals(b, "RM_UtilityDigger")
    st = V._state(b, nid(digs[0])) if digs else None
    out["E1_all_off_save_load"] = {"set": off, "after_load": after_load, "new_errors": V._log_new(b, mark),
                                   "digger_state": st, "noise": list(V.LOG_NOISE_SEEN)}
    V._static(b, "ProofSettings", "reset")
    # E2: kill a commanded digger mid-command
    mark = V._log_mark(b)
    digs = animals(b, "RM_UtilityDigger")
    trained = [p for p in digs if V._state(b, nid(p)).get("gizmo") == "True"] or digs
    e2 = {"candidates": len(digs)}
    if trained:
        d = trained[0]
        s0 = V._state(b, nid(d))
        x, z = [int(v) for v in s0.get("pos", "0,0").split(",")]
        V._ready(b, {"sid": d["id"]})
        r, at = try_drag(b, nid(d), x, z, 2, "dig")
        e2["drag"] = r
        e2["at"] = at
        if at:
            V._advance(b, 400)
            e2["mid"] = V._state(b, nid(d))
            V._call(b, "jawa/damage", thingId=d["id"], damageDef="Bomb", amount=9999, allowColonists=True)
            V._advance(b, 1000)
            alive = [p for p in animals(b, "RM_UtilityDigger") if p["id"] == d["id"]]
            e2["alive_after"] = bool(alive)
    e2["new_errors"] = V._log_new(b, mark)
    out["E2_digger_killed_mid_command"] = e2
    # E3: down a commanded feller mid-command (blunt damage, a few hits, stop when downed)
    mark = V._log_mark(b)
    fels = animals(b, "RM_UtilityFeller")
    e3 = {"candidates": len(fels)}
    e3["trees_seen"] = 0
    if fels:
        f = fels[0]
        s0 = V._state(b, nid(f))
        fx, fz = [int(v) for v in s0.get("pos", "0,0").split(",")]
        tx, tz = fx + 6, fz + 6
        V._trees(b, [("Plant_TreeOak", tx, tz), ("Plant_TreeOak", tx + 1, tz)])
        trees = V._things(b, V._rect(tx - 1, tz - 1, tx + 2, tz + 1), defname="Plant_TreeOak")
        e3["trees_seen"] = len(trees)
    if fels and e3["trees_seen"]:
        V._ready(b, {"sid": f["id"]})
        r = V._drag(b, nid(f), tx - 1, tz - 1, tx + 1, tz + 1)
        e3["drag"] = r
        if r.get("accepted") == "True":
            V._advance(b, 200)
            e3["mid"] = V._state(b, nid(f))
            for i in range(12):
                V._call(b, "jawa/damage", thingId=f["id"], damageDef="Blunt", amount=8, allowColonists=True)
                ps = [p for p in (V._call(b, "jawa/list_pawns", faction="player", limit=200).get("pawns") or [])
                      if p["id"] == f["id"]]
                if not ps or ps[0].get("downed") or ps[0].get("dead"):
                    e3["hits"] = i + 1
                    e3["pawn"] = ps[0] if ps else None
                    break
            V._advance(b, 1000)
            try:
                e3["after"] = V._state(b, nid(f))
            except V.CouldNotAsk as e:
                e3["after"] = "could not ask: %s" % e
    e3["new_errors"] = V._log_new(b, mark)
    out["E3_feller_downed_mid_command"] = e3
print(json.dumps(out, indent=1, default=str))
