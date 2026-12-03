"""GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS A1 (L2): no sliced GSS rebuild (a frame's Rebuild(false): snapshot, Build, publish
tail) takes 20 ms or more on the main thread, collections excluded, while lattices of cords pile up on the map.
The live round 6-9 recipe: at each of four sites a 37x37 PowerConduit lattice (step 6, 469 conduits), then its 84
StandingLamps, each spawn preceded by the probe's `slicereset`; after each spawn the probe's `motion` is read until the
build settles (pending 0). Per window: winMaxSliceNoGcMs (the slowest frame rebuild no gen-0 collection landed in), the
sliceWindow record of that slice, winSlices, winSliceGcHits. Round 9 left one window at 44.6 ms (C lamps, first slice:
snapshot clone 20.5 + tail 14.8 ms, no collection counted); the round 10 fix pools the snapshot world.
python.exe (Windows Python: WSL python3 cannot reach the bridge on Windows loopback) with the bridge held; GSS deployed; a quicktest map >= 160x160 (sites are cleared to soil,
unroofed and unfogged first). argv: optional out JSON path (its folder is made). Exit 0 = every window measured and under 20 ms; 1 = a window
at or over 20 ms, a window that measured nothing (no slice, or the build never settled), or a window whose laidOnCaller
is not 0 (GSS_SLICE_FIX_EDGE_OVERSHOOTS_BUDGET: no cord edge is laid on the main thread; edges go to the lay worker);
2 = GSS not loaded (UNMEASURED).
--fresh (GSS_PLAN_FIX_SECOND_PER_FULL_BUILD): after each window settles, the probe's `fresh` (one unbudgeted Build of the
same world) must match the sliced result piece for piece: different, missing and extra all 0, else exit 1."""
import argparse
import sys, os, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Utils"))
import rimbridge_client as rb

PROBE = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackProbe"
BAR_MS, SIZE, STEP, LAMP = 20.0, 37, 6, 3
SITES = [(20, 20), (80, 20), (20, 80), (80, 80)]


def cells(x0, z0, lamps):
    out = set()
    for z in range(z0, z0 + SIZE):
        for x in range(x0, x0 + SIZE):
            if not lamps and ((z - z0) % STEP == 0 or (x - x0) % STEP == 0): out.add((x, z))
            if lamps and (((z - z0) % STEP == 0 and (x - x0) % STEP == LAMP) or ((x - x0) % STEP == 0 and (z - z0) % STEP == LAMP)): out.add((x, z))
    return sorted(out)


def _decode(r):
    if isinstance(r, dict) and r.get("content"):
        try:
            return json.loads(r["content"][0]["text"])
        except Exception:
            return {"success": False, "raw": r["content"][0].get("text") if isinstance(r["content"][0], dict) else r}
    return r if isinstance(r, dict) else {"success": False, "raw": r}


def run(call, fresh=False, out=None, settle_min_s=3.0, poll_sleep=0.2, probe_sleep=0.05):
    def probe(cmd, wait_s=20.0):
        r = call("jawa/mod_settings_fields", typeName=PROBE, fields="serial", setField="request", setValue=cmd)   # _field refuses a probe type
        before = (r.get("values") or {}).get("serial")
        if before is None or not r.get("success") or r.get("set") is False:
            return {"success": False, "error": "probe not posted", "raw": r}
        t0 = time.time()
        while time.time() - t0 < wait_s:
            v = call("jawa/mod_settings_fields", typeName=PROBE, fields="serial,result").get("values") or {}
            if v.get("serial") not in (None, before):
                try: return json.loads(v.get("result"))
                except Exception: return {"success": False, "raw": v.get("result")}
            time.sleep(probe_sleep)
        return {"success": False, "error": "probe timed out"}

    _pf = call("jawa/mod_settings_field", typeName=PROBE, action="get", field="serial")
    if not (isinstance(_pf, dict) and _pf.get("success") is True and _pf.get("value") is not None):
        # a game without GSS measures nothing about GSS: UNMEASURED (exit 2), never a FAIL (2026-11-03: two false A1 FAILs)
        print("UNMEASURED GimmeSomeSlack is not loaded in the running game (probe type unreadable): %s" % str((_pf or {}).get("message"))[:200])
        return 2
    res, fails = {"windows": []}, []
    call("rimworld/set_time_speed", speed=1)
    for i, (x0, z0) in enumerate(SITES):
        rect = "%d,%d,%d,%d" % (x0 - 1, z0 - 1, SIZE + 2, SIZE + 2)
        call("jawa/clear_area", rect=rect, dryRun=False)
        call("jawa/set_terrain_batch", ops="Soil:" + rect)
        call("jawa/set_roof_batch", ops="None:" + rect)
        call("jawa/set_fog", action="unfog", rect=rect)
    for i, (x0, z0) in enumerate(SITES):
        for kind, lamps in (("PowerConduit", False), ("StandingLamp", True)):
            tag = "%s %s" % ("ABCD"[i], kind)
            cs = cells(x0, z0, lamps)
            sr = probe("slicereset")
            sp = call("jawa/spawn_batch", ops=";".join("%s:%d,%d" % (kind, a, b) for a, b in cs)) or {}
            t0, m = time.time(), {}
            while time.time() - t0 < 30:
                m = probe("motion")
                if m.get("pending") == 0 and time.time() - t0 > settle_min_s: break
                time.sleep(poll_sleep)
            sw = m.get("sliceWindow")
            if isinstance(sw, str):
                try: sw = json.loads(sw)
                except Exception: sw = None
            w = {"tag": tag, "want": len(cs), "spawned": sp.get("spawned"), "pending": m.get("pending"),
                 "sliceresetOk": sr.get("success") is True,
                 "winMaxSliceNoGcMs": m.get("winMaxSliceNoGcMs"), "winMaxSliceMs": m.get("winMaxSliceMs"),
                 "winSlices": m.get("winSlices"), "winSliceGcHits": m.get("winSliceGcHits"), "laidOnCaller": m.get("laidOnCaller"),
                 "snapPoolReused": m.get("snapPoolReused"), "snapPoolAllocated": m.get("snapPoolAllocated"),
                 "maxNoGc": (sw or {}).get("maxNoGc"), "first": (sw or {}).get("first")}
            res["windows"].append(w)
            mx = w["winMaxSliceNoGcMs"]
            print("%-16s spawned %s/%s slices %s gcHits %s pending %s maxNoGc %s max %s" % (tag, w["spawned"], w["want"], w["winSlices"],
                  w["winSliceGcHits"], w["pending"], mx, w["winMaxSliceMs"]), flush=True)
            if not w["sliceresetOk"]: fails.append("%s: UNMEASURED (slicereset failed: %s)" % (tag, sr.get("error")))
            elif w["spawned"] != len(cs): fails.append("%s: spawned %s of %d" % (tag, w["spawned"], len(cs)))
            elif not w["winSlices"] or mx is None: fails.append("%s: UNMEASURED (no slice in the window)" % tag)
            elif w["pending"] != 0: fails.append("%s: never settled (pending %s)" % (tag, w["pending"]))
            elif mx >= BAR_MS: fails.append("%s: slice %.1f ms >= %.0f (record %s)" % (tag, mx, BAR_MS, json.dumps(w["maxNoGc"])[:400]))
            if fresh:
                fr = probe("fresh", wait_s=60.0)
                w["fresh"] = {k: fr.get(k) for k in ("edges", "same", "different", "missing", "extra", "pending", "error")}
                print("%-16s fresh %s" % (tag, json.dumps(w["fresh"])), flush=True)
                if not fr.get("success") or not fr.get("edges"): fails.append("%s: fresh UNMEASURED (%s)" % (tag, json.dumps(w["fresh"])))
                elif fr.get("different") != 0 or fr.get("missing") != 0 or fr.get("extra") != 0:
                    fails.append("%s: sliced build differs from a fresh unbudgeted build %s" % (tag, json.dumps(w["fresh"])))
            if isinstance(w["laidOnCaller"], bool) or w["laidOnCaller"] != 0:
                fails.append("%s: laidOnCaller %s (a cord edge laid on the main thread, or unmeasured)" % (tag, w["laidOnCaller"]))
    res["fails"] = fails
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f: json.dump(res, f, indent=1)
    print("FAIL" if fails else "PASS", "; ".join(fails))
    return 1 if fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?", default=None, help="optional output JSON path")
    ap.add_argument("--fresh", action="store_true", help="compare each settled sliced build against a fresh unbudgeted build")
    a = ap.parse_args(argv)
    h, p, t = rb.resolve_endpoint()
    S = rb.RimBridge(host=h, port=p, token=t, timeout=180.0)
    S.connect()
    try:
        return run(lambda tool, **kw: _decode(S.call(tool, kw) or {}), fresh=a.fresh, out=a.out)
    finally:
        try:
            S.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
