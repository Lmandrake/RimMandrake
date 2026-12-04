"""proof_logs.py <map|drive> <tag>: run with python.exe from the logs17 clone, in the shell of one game.
map: start a quicktest map and wait until Playing, then 60 ticks. drive: handshake and 60 ticks on the running map.
Prints PROOF[<tag>] lines: the endpoint (port and where its token came from), the programState, the ticks reply."""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clone", "src", "RimMandrake", "Utils"))
import rimbridge_client as rc
mode, tag = sys.argv[1], sys.argv[2]

def C(rb, tool, **p):
    r = rb.call(tool, p, check=False)
    if isinstance(r, dict) and isinstance(r.get("content"), list) and r["content"]:
        try: r = json.loads(r["content"][0].get("text") or "")
        except Exception: pass
    return r if isinstance(r, dict) else {"raw": r}

def state(rb):
    h = C(rb, "jawa/companion_handshake")
    g = h.get("game") or {}
    return g.get("programState") or h.get("programState") or json.dumps(h)[:200]

h, p, tok = rc.resolve_endpoint(None, None, None, None)
print("PROOF[%s] endpoint port=%s token=%s log=%s" % (tag, p, "yes" if tok else "NO", rc.DEFAULT_PLAYER_LOG))
with rc.RimBridge(h, p, tok, timeout=900) as rb:
    st = state(rb)
    print("PROOF[%s] state before: %s" % (tag, st))
    if mode == "map" and st != "Playing":
        try:
            rb.call("rimworld/start_debug_game_ready", {"timeoutMs": 900000, "readiness": "mapData", "pauseIfNeeded": True}, check=False)
        except Exception as e:
            print("PROOF[%s] quicktest call ended: %s" % (tag, e))
with rc.RimBridge(h, p, tok, timeout=900) as rb:
    for _ in range(180):
        st = state(rb)
        if st == "Playing": break
        time.sleep(5)
    print("PROOF[%s] state: %s" % (tag, st))
    t = C(rb, "rimworld/step_game_ticks", ticks=60, pauseFirst=True, timeoutMs=600000)
    print("PROOF[%s] ticks: %s" % (tag, json.dumps(t)[:300]))
    print("PROOF[%s] RESULT %s" % (tag, "SERVED" if st == "Playing" and not t.get("error") and t.get("success", True) else "NOT SERVED"))
