"""probe17.py: on a 1.7 game with the 1.7 companion, read the companion on a LOADED map (quicktest, then a saved-and-loaded
save): handshake (save, effective profile), no sampler exception in Player.log after 600 ticks, and one test-only tool
call (jawa/mod_settings_fields setField on GimmeSomeSlackProbe). Item RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES.
Run from a runner clone: python.exe <this> <savename>"""
import json, os, re, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), "src", "RimMandrake", "Utils"))
import rimbridge_client as rc
import game_paths

SAVE = sys.argv[1] if len(sys.argv) > 1 else "JBT17_probe"
PROBE = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackProbe"
verdicts = {}

def logpath():
    cands = [game_paths.PLAYER_LOG, os.path.join(os.path.dirname(game_paths.PLAYER_LOG), "Logs", "Player.log")]
    for k in ("RM_GAME_LOGDIR", "RM_GAME_A_LOGDIR"):
        if os.environ.get(k): cands += [os.path.join(os.environ[k], "Player.log"), os.path.join(os.environ[k], "Logs", "Player.log")]
    ex = [c for c in cands if os.path.exists(c)]
    return max(ex, key=os.path.getmtime) if ex else None

def conn(t=120):
    h, p, tok = rc.resolve_endpoint(None, None, None, None)
    return rc.RimBridge(h, p, tok, timeout=t)

def C(rb, tool, **p):
    r = rb.call(tool, p, check=False)
    if isinstance(r, dict) and isinstance(r.get("content"), list) and r["content"]:
        try: r = json.loads(r["content"][0].get("text") or "")
        except Exception: pass
    return r if isinstance(r, dict) else {"raw": r}

def hs(rb, tag):
    h = C(rb, "jawa/companion_handshake")
    g = h.get("game") or {}
    out = {k: h.get(k) for k in ("companionSha", "compileProfile", "runtimeProfile", "effectiveProfile", "profileWhy")}
    out.update({"programState": g.get("programState"), "save": g.get("save"), "hasCurrentGame": g.get("hasCurrentGame"),
                "ticksGame": g.get("ticksGame")})
    print("HANDSHAKE[%s] %s" % (tag, json.dumps(out)))
    return out

def log_scan(tag, off):
    lp = logpath()
    data = open(lp, "rb").read()
    new = data[off:].decode("utf-8", "replace") if off <= len(data) else data.decode("utf-8", "replace")
    exc = [l for l in new.splitlines() if re.search(r"Exception", l) and not l.lstrip().startswith("at ")]
    sampler = [l for l in exc if re.search(r"MissingMethod|Profiler|Tps|TPS|Sampler|JawaBench", l)]
    print("LOG[%s] %s bytes %d new; exception lines %d; sampler/companion lines %d" % (tag, lp, len(new), len(exc), len(sampler)))
    for l in exc[:15]: print("   EXC: " + l[:300])
    return len(sampler), len(exc), len(data)

def setfield(rb, tag):
    s = C(rb, "jawa/mod_settings_fields", typeName=PROBE, fields="serial", setField="request", setValue="colonists")
    print("SETFIELD[%s] reply %s" % (tag, json.dumps(s)[:900]))
    ok = bool(s.get("success")) and bool(s.get("set"))
    before = (s.get("values") or {}).get("serial")
    served = None
    if ok:
        for i in range(60):
            r = C(rb, "jawa/mod_settings_fields", typeName=PROBE, fields="serial,result")
            v = r.get("values") or {}
            if v.get("serial") is not None and v.get("serial") != before:
                served = v.get("result"); break
            if i in (10, 30): C(rb, "rimworld/step_game_ticks", ticks=1, timeoutMs=60000)
            time.sleep(0.5)
    print("SERVED[%s] set=%s answered=%s result=%s" % (tag, ok, served is not None, (served or "")[:300]))
    return ok and served is not None

lp0 = logpath(); off0 = os.path.getsize(lp0) if lp0 else 0
with conn() as rb:
    h0 = hs(rb, "before")
    if h0.get("programState") != "Playing":
        try: rb.call("rimworld/start_debug_game_ready", {"timeoutMs": 900000, "readiness": "mapData", "pauseIfNeeded": True}, check=False)
        except Exception as e: print("quicktest call ended: %s" % e)
with conn() as rb:
    for _ in range(120):
        if (C(rb, "jawa/companion_handshake").get("game") or {}).get("programState") == "Playing": break
        time.sleep(5)
    h1 = hs(rb, "quicktest")
    t = C(rb, "rimworld/step_game_ticks", ticks=600, pauseFirst=True, timeoutMs=600000)
    print("TICKS[quicktest] %s" % json.dumps(t)[:300])
    h1b = hs(rb, "quicktest+600")
    s1, e1, off1 = log_scan("quicktest+600", off0)
    ok1 = setfield(rb, "quicktest")
    sv = C(rb, "rimworld/save_game", saveName=SAVE)
    print("SAVE %s" % json.dumps(sv)[:300])
    lr = C(rb, "rimworld/load_game_ready", saveName=SAVE)
    print("LOAD %s" % json.dumps(lr)[:300])
with conn() as rb:
    for _ in range(120):
        if (C(rb, "jawa/companion_handshake").get("game") or {}).get("programState") == "Playing": break
        time.sleep(5)
    h2 = hs(rb, "loaded-save")
    t = C(rb, "rimworld/step_game_ticks", ticks=600, pauseFirst=True, timeoutMs=600000)
    print("TICKS[loaded] %s" % json.dumps(t)[:300])
    h2b = hs(rb, "loaded+600")
    s2, e2, _ = log_scan("loaded+600", off1)
    ok2 = setfield(rb, "loaded-save")
ok = (ok1 and ok2 and s1 == 0 and s2 == 0 and h2b.get("effectiveProfile") == "test" and h2b.get("save") == SAVE)
print("VERDICT %s: quicktest served=%s, loaded-save served=%s, sampler lines %d/%d, loaded effectiveProfile=%s save=%r" % (
    "PASS" if ok else "FAIL", ok1, ok2, s1, s2, h2b.get("effectiveProfile"), h2b.get("save")))
sys.exit(0 if ok else 1)
