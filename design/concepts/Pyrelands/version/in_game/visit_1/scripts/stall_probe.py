"""Visit 1: does the reloaded site fixture itself stall a safe_advance chunk near tick 816,000-828,000 (three venom wait-outs
stopped there on 'did not finish within 60000 ms')? Advance in 2,500-tick chunks to TO, timing each, reading maps and colonists.
python.exe stall_probe.py TO"""
import json, os, sys, time
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402
TO = int(sys.argv[1])
B = RM.LiveBridge(); c = B.call
rows = []
def now():
    v = c("jawa/read_paths", reads=json.dumps([{"of": "game", "path": "tickManager.ticksGameInt"}, {"of": "game", "path": "maps"}]))["values"]
    return int(v[0]["v"]), v[1]["v"]
t, maps = now()
while t < TO:
    t0 = time.time()
    try:
        r = c("jawa/safe_advance", ticks=2500, stopOn="default", timeoutMs=250000)
        msg = (r or {}).get("state"), (r or {}).get("message"), (r or {}).get("stopBy")
    except Exception as e:  # noqa: BLE001
        msg = ("error", str(e)[:200], None)
    dt = time.time() - t0
    t, maps = now()
    cols = c("rimworld/list_colonists", currentMapOnly=False).get("colonists") or []
    rows.append({"tick": t, "secs": round(dt, 1), "maps": maps, "colonists": len(cols), "state": msg[0], "msg": str(msg[1])[:160], "stop": str(msg[2])[:200]})
    print(json.dumps(rows[-1]), flush=True)
    if msg[0] not in ("done",):
        c("jawa/safe_advance", action="cancel") if msg[0] == "running" else None
        if msg[0] != "stopped":
            break
json.dump(rows, open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/stall_probe.json"), "w"), indent=1)
