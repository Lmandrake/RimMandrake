"""Regenerate the current debug map as BIOME, then run it at Ultrafast and sample weather, conditions, terrain census and
Forge-related log lines until a full grand cycle (~6 days) has elapsed. Windows python.exe, repo root.
usage: python.exe src/RimMandrake/bridgetools/prove_biome_timelapse.py OUT.json BIOME maxSeconds maxTicks"""
import sys, json, time, collections, os, re
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import rimbridge_client as rb
from game_paths import PLAYER_LOG as LOG  # this game's own log, 1.7 Logs\ folder included
h, p, t = rb.resolve_endpoint(); S = rb.RimBridge(host=h, port=p, token=t, timeout=300.0); S.connect()
def call(n, **a):
    r = S.call(n, a) or {}
    if isinstance(r, dict) and r.get("content"):
        try: r = json.loads(r["content"][0]["text"])
        except Exception: pass
    if isinstance(r, dict): r.pop("operation", None)
    return r
def terrain():
    # the WHOLE map, in z-bands under get_terrain_batch's 70,000-cell cap (a fixed 250x250 rect read part of a
    # 275/300 map and failed outright on a smaller one); a band with no ops is a failed read, never an empty map
    mi = call("jawa/map_info"); sx, sz = mi.get("sizeX"), mi.get("sizeZ")
    if PIN[0] is not None and mi.get("mapId") != PIN[0]:   # every sample must read the regenerated map, not whatever took focus
        raise SystemExit("the current map is now %r, not the timelapse map %s - refusing to sample another map" % (mi.get("mapId"), PIN[0]))
    if not sx or not sz: raise SystemExit("jawa/map_info gave no map size (%s)" % str(mi)[:200])
    band = max(1, 70000 // sx); c = collections.Counter(); g = {}
    for z0 in range(0, sz, band):
        g = call("jawa/get_terrain_batch", rects="0,%d,%d,%d" % (z0, sx, min(band, sz - z0)))
        if not g.get("ops"): raise SystemExit("terrain read failed at z=%d: %s" % (z0, str(g)[:200]))
        for op in g["ops"].split(";"):
            if ":" not in op: continue
            d, rect = op.split(":", 1); parts = rect.split(",")
            c[d] += int(parts[2]) * int(parts[3]) if len(parts) == 4 else 1
    if sum(c.values()) != sx * sz:   # a band with SOME ops can still miss cells (null terrain, short rows)
        raise SystemExit("terrain census read %d of %d cells (%s) - instrument blind, refusing to report deltas"
                         % (sum(c.values()), sx * sz, str(g)[:200]))
    return dict(c.most_common()), g.get("ticksGame")
def log_blind(since):
    # an empty log read is only clean if the log could be seen: a Player.log that shrank (the game restarted)
    # or a silenced Verse.Log (cap reached, logger off) writes nothing (BRIDGE_PROOFS_W50_BLIND_LOG_AND_WRONG_MAP)
    if os.path.getsize(LOG) < since: return "Player.log shrank since the start (game restarted): log unread"
    hl = call("jawa/health", action="status"); lg = hl.get("log") if isinstance(hl, dict) else None
    if not isinstance(lg, dict) or lg.get("state") != "emitting":
        return "game log not proven to be writing (%s): log unread" % ((lg.get("text") or lg.get("state")) if isinstance(lg, dict) else str(hl)[:200])
    return None
PIN = [None]
BIOME = sys.argv[2]
mi0 = call("jawa/map_info"); tile, id0 = mi0.get("tile"), mi0.get("mapId")
if tile is None or tile == -1 or mi0.get("tileValid") is False or id0 is None:
    sys.exit("no current planet-tile map in jawa/map_info (%s) - nothing regenerated" % str(mi0)[:200])
call("jawa/world_tile_set", tiles=str(tile), biome=BIOME); call("jawa/world_commit")
call("rimworld/execute_debug_action", path=r"Actions\Regenerate Current Map")
# programState stays Playing through a regen: only a NEW mapId proves the map was rebuilt (BIOMEPROOFS_FIX_OLD_MAP_AND_CAPS)
import os as _os
sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'Utils'))
from await_lifecycle import await_lifecycle  # noqa: E402
_lc = await_lifecycle(call, "map_ready", 300, new_map_of=id0, poll_s=3)
if not _lc.ok:
    sys.exit("UNMEASURED: the map was not regenerated (mapId still %s, %s) - a timelapse now would run the OLD map" % (id0, _lc.reason))
since = os.path.getsize(LOG)
mi1 = call("jawa/map_info"); PIN[0] = mi1.get("mapId")
out = {"biome": mi1.get("mapBiome"), "mapId": PIN[0], "samples": []}
if mi1.get("tile") != tile:   # a new mapId on another tile is a map that took focus, not the regen
    sys.exit("the new current map %s is on tile %r, not the regenerated tile %s - refusing to run" % (PIN[0], mi1.get("tile"), tile))
if out["biome"] != BIOME:   # a failed world_tile_set regenerates the OLD biome, and its timelapse would be filed as BIOME
    sys.exit("the regenerated map is %r, not %s - refusing to run the timelapse" % (out["biome"], BIOME))
t0c, _ = terrain(); out["terrain0"] = t0c
start_ticks = call("jawa/weather_get").get("ticksGame")
call("rimworld/set_time_speed", speed="Ultrafast", ultraSpeedBoost=True)
call("rimworld/pause_game", pause=False)
limit = float(sys.argv[3]); maxticks = int(sys.argv[4])
t0 = time.time()
try:
    while time.time() - t0 < limit:
        time.sleep(20)
        w = call("jawa/weather_get"); tc, tk = terrain()
        cond = [(c.get("def"), c.get("label")) for c in w.get("conditions", [])]
        pr = call("jawa/list_pawns", includeHealth=True, limit=5000); pw = pr.get("pawns")
        if not isinstance(pw, list): raise SystemExit("jawa/list_pawns failed (%s) - a hediff census of 0 pawns would read as none" % str(pr)[:200])
        # the hediff list is NESTED at row['health']['hediffs'] (list_pawns docs): row['hediffs'] was always empty
        hd = collections.Counter(h.get("def") for x in pw for h in (((x.get("health") or {}).get("hediffs")) or []) if isinstance(h, dict))
        s0 = {"hediffs": {k: v for k, v in hd.items() if k and k.startswith("RM_")}, "pawns": len(pw), "pawnsTruncated": pr.get("truncated")}
        s = {"t": int(time.time() - t0), "ticks": tk, "weather": (w.get("weather") or {}).get("current"), "conditions": cond,
             "extra": s0, "terrainDelta": {k: tc.get(k, 0) - t0c.get(k, 0) for k in sorted(tc.keys() | t0c.keys())
                              if tc.get(k, 0) != t0c.get(k, 0)}}
        out["samples"].append(s); print(s["t"], s["ticks"], s["weather"], cond, list(s["terrainDelta"].items())[:5], flush=True)
        json.dump(out, open(sys.argv[1], "w"), indent=1)
        if tk and start_ticks and tk - start_ticks > maxticks: out["reachedMaxTicks"] = True; break
finally:
    call("rimworld/pause_game", pause=True)
    with open(LOG, "rb") as f: f.seek(since); txt = f.read().decode("utf-8", "replace")
    out["forgeLog"] = [l[:300] for l in txt.split("\n") if re.search(r"\[RM|RimMandrake", l)][-60:]
    out["errors"] = list(dict.fromkeys(l[:300] for l in txt.split("\n") if not l.startswith(("  at ", "  - ")) and re.search(r"Exception|rror", l)))[:40]
    out["logBlind"] = log_blind(since)
    json.dump(out, open(sys.argv[1], "w"), indent=1)
if out["logBlind"]:
    sys.exit(out["logBlind"] + " - an empty forgeLog/errors list would read as a clean run")
# running out of wall-clock before maxTicks is a PARTIAL timelapse: say so, never exit 0 on it
if not out.get("reachedMaxTicks"):
    sys.exit("only %s of %d ticks elapsed in %.0f s - partial timelapse (raise maxSeconds)"
             % ((out["samples"][-1]["ticks"] - start_ticks) if out["samples"] and out["samples"][-1]["ticks"] and start_ticks
                else "?", maxticks, limit))
