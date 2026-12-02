"""Prove the Middenshell on the HOME map (a generated side map with no colonists gets culled):
regenerate the current debug map as RM_Wastes, fire RM_MiddenshellArrives, run, and read its
footprint + position over time. Exit 0 = spawned, 20x20 footprint, alive at end, and moved;
1 = failed; 2 = UNMEASURED. Windows python.exe, repo root:
    python.exe src/RimMandrake/bridgetools/prove_middenshell_home.py"""
import json
import os
import re
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import rimbridge_client as rb  # noqa: E402
from await_lifecycle import await_lifecycle  # noqa: E402
from game_paths import PLAYER_LOG as LOG  # noqa: E402

h, p, t = rb.resolve_endpoint()
S = rb.RimBridge(host=h, port=p, token=t, timeout=300.0)
S.connect()


def call(n, **a):
    r = S.call(n, a) or {}
    if isinstance(r, dict) and r.get("content"):
        try:
            r = json.loads(r["content"][0]["text"])
        except Exception:
            pass
    if isinstance(r, dict):
        r.pop("operation", None)
    return r


before_info = call("jawa/map_info")
tile = before_info.get("tile")
old_map_id = before_info.get("mapId")
if tile is None:
    print("UNMEASURED: jawa/map_info returned no tile: %s" % json.dumps(before_info)[:200])
    sys.exit(2)
call("jawa/world_tile_set", tiles=str(tile), biome="RM_Wastes")
call("jawa/world_commit")
call("rimworld/execute_debug_action", path=r"Actions\Regenerate Current Map")
time.sleep(5)
lc = await_lifecycle(call, "map_ready", 300, settle=True, new_map_of=old_map_id)
if not lc.ok:
    print("UNMEASURED: the map was not ready after Regenerate Current Map: %s" % lc.reason)
    sys.exit(2)
biome = call("jawa/map_info").get("mapBiome")
print("biome:", biome)
if biome != "RM_Wastes":
    print("UNMEASURED: expected RM_Wastes after regen, got %r" % (biome,))
    sys.exit(2)

since = os.path.getsize(LOG) if os.path.exists(LOG) else None
f = call("jawa/fire_incident", incidentDef="RM_MiddenshellArrives")
print("fire:", str(f)[:200])


def read(tid=None):
    r = call("jawa/list_things", defName="RM_Middenshell")
    if r.get("success") is False or not isinstance(r.get("things"), list):
        print("UNMEASURED: jawa/list_things failed: %s" % json.dumps(r)[:200])
        sys.exit(2)
    things = r["things"]
    if tid is not None:
        th = next((x for x in things if x.get("id") == tid), None)
    else:
        th = things[0] if things else None
    if not th:
        return None
    row = {k: th.get(k) for k in ("id", "x", "z", "rot", "hitPoints", "def")}
    ins = call("jawa/inspect_string", thingIds=row["id"]) if row.get("id") else {}
    m = re.search(r"Footprint: (\d+)x(\d+)", json.dumps(ins))
    row["footprint"] = (int(m.group(1)), int(m.group(2))) if m else None
    return row


first = read()
print("read 1:", first)
shell_id = first.get("id") if first else None
positions = [first]
if first is not None:
    call("rimworld/set_time_speed", speed="Superfast")
    call("rimworld/pause_game", pause=False)
    try:
        for i in range(6):
            time.sleep(20)
            r = read(shell_id)
            positions.append(r)
            print("read", i + 2, r)
    finally:
        call("rimworld/pause_game", pause=True)

errs, mid = [], []
if since is not None and os.path.exists(LOG):
    with open(LOG, "rb") as fh:
        fh.seek(since)
        txt = fh.read().decode("utf-8", "replace")
    errs = list(dict.fromkeys(
        l[:260] for l in txt.split("\n")
        if not l.startswith(("  at ", "  - ")) and re.search(r"Exception|rror", l)
    ))[:15]
    mid = [l[:260] for l in txt.split("\n") if "iddenshell" in l][-10:]

moved = len({(p["x"], p["z"]) for p in positions if p and p["x"] is not None and p["z"] is not None}) > 1
alive = positions[-1] is not None
fp_start = first.get("footprint") if first else None
fp_end = positions[-1].get("footprint") if positions[-1] else None
ok = bool(first is not None and alive and moved and fp_start == (20, 20) and fp_end == (20, 20))
print("log:", mid)
print("errors:", errs)
print("VERDICT biome=%s spawned=%s alive_at_end=%s moved=%s footprint=%s->%s => %s"
      % (biome, first is not None, alive, moved, fp_start, fp_end, "PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
