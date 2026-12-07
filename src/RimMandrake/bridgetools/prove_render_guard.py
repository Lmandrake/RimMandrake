#!/usr/bin/env python3
"""Proof that RimWorld 1.7 (Waylith) keeps drawing frames, writing screenshots, and processing
map clicks when Windows powers off the display (DisplayOff=true), and that jawa/take_screenshot
refuses instead of lying when Window.ShouldPresent is false.

Item RIMMANDRAKE_TRACE_ARCHBIG_STOPS_DRAWING_FRAMES_BRIDGE_STILL_ANSWERS.
Hook: JawaBenchRenderGuard (src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderGuard.cs).

    python.exe prove_render_guard.py                     live, a scratch quicktest map; no save read/written
    python3 prove_render_guard.py --selfcheck            pure judge cases + source check; no game
    python3 prove_render_guard.py --judge-evidence FILE  judge a recorded live reading (item outcome check)

Cause (proven from 2026-12-07 04:34-04:53 PST archived Player.log, TPS trace, Windows Kernel-Power
Event 566, and decompiled Waylith):
  - Windows VIDEOIDLE (3600 s) turned the display off at 04:34:00 PST (Kernel-Power Event 566,
    NextSessionType=1).
  - Waylith's Win32Platform.OnPowerSetting set DisplayOff=true and Win32Window.UpdateOcclusion()
    marked the window occluded (Window.ShouldPresent=false).
  - Waylith.EngineApplication.RunFrame() kept calling BeginFrame(), MainThreadSyncContext.Pump()
    and OnUpdate() at 60 FPS (so every bridge call answered and TPS logged 60 FPS), then returned
    early before FrameRenderer.CaptureFrame() (ImGui/OnGUI, ScreenCaptureFeature) and FrameEnqueued
    (ScreenCapture.WritePendingScreenshots()).
  - Result: jawa/take_screenshot queued into PendingFiles, returned success=true, and wrote zero
    PNG files; rimworld/click_cell (injected in OnGUI) selected []; JawaBenchHudLease never expired.

Two live arms on one quicktest map:
  - `off` (guard off -> simulate_display_off): RED control. Must show shouldPresent=False,
    isOccluded=True, displayOff=True, take_screenshot refused (success=False, no file written),
    and click_cell selecting 0 objects.
  - `on` (guard on -> simulate_display_off): GREEN proof. Must show recovery from display-off,
    suppressedDelta >= 1, shouldPresent=True, isOccluded=False, displayOff=False,
    take_screenshot succeeding and writing a PNG > MIN_PNG_BYTES, and click_cell selecting >= 1.

Exit 0 = PASS / MET, 1 = FAIL / NOT MET, 2 = UNMEASURED (live run only).
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
sys.path.insert(0, HERE)

MIN_PNG_BYTES = 50000
CS_GUARD = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchRenderGuard.cs")
CS_MISC2 = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchMiscTools2.cs")
CS_SAMPLER = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchTpsSampler.cs")
CS_INIT = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchInit.cs")


def _strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def hook_in_source():
    """None when the render guard hook, startup wiring, and take_screenshot check are in source; else what is missing."""
    for path, label in ((CS_GUARD, "JawaBenchRenderGuard.cs"), (CS_MISC2, "JawaBenchMiscTools2.cs"),
                        (CS_SAMPLER, "JawaBenchTpsSampler.cs"), (CS_INIT, "JawaBenchInit.cs")):
        if not os.path.isfile(path):
            return "missing source file %s" % label
    guard = _strip_comments(open(CS_GUARD, encoding="utf-8").read())
    misc2 = _strip_comments(open(CS_MISC2, encoding="utf-8").read())
    sampler = _strip_comments(open(CS_SAMPLER, encoding="utf-8").read())
    init = _strip_comments(open(CS_INIT, encoding="utf-8").read())
    checks = (
        ("Waylith.Windowing.Backends.Win32.Win32Window", guard, "Win32Window target in JawaBenchRenderGuard.cs"),
        ("UpdateOcclusion", guard, "UpdateOcclusion patch target in JawaBenchRenderGuard.cs"),
        ("internal static bool On = true;", guard, "default-on flag in JawaBenchRenderGuard.cs"),
        ("OcclusionPrefix", guard, "OcclusionPrefix hook in JawaBenchRenderGuard.cs"),
        ('"jawa/render_state"', guard, "jawa/render_state tool in JawaBenchRenderGuard.cs"),
        ("JawaBenchRenderGuard.Install();", sampler, "startup install in JawaBenchTpsSampler.cs"),
        ("JawaBenchRenderGuard.Install();", init, "backstop install in JawaBenchInit.cs"),
        ("JawaBenchRenderGuard.ReadState()", misc2, "ShouldPresent guard in JawaBenchMiscTools2.cs"),
    )
    for needle, text, label in checks:
        if needle not in text:
            return "the companion source lacks %s (`%s`)" % (label, needle)
    return None


def judge_off_arm(arm):
    """RED control arm (guard off, DisplayOff simulated). -> (True if red control worked, False if fault, None if unmeasured, why)."""
    if not isinstance(arm, dict):
        return None, "no off-arm reading"
    for k in ("waylith", "guardInstalled", "guardOn", "shouldPresent", "isOccluded", "displayOff",
              "takeScreenshotSuccess", "screenshotExists", "clickSelectedCount"):
        if arm.get(k) is None:
            return None, "%s was not read" % k
    if arm["waylith"] is not True:
        return None, "game is not Waylith (1.7)"
    if arm["guardInstalled"] is not True:
        return False, "render guard failed to install"
    if arm["guardOn"] is not False:
        return None, "off arm ran with guardOn=%s" % arm["guardOn"]
    if arm["shouldPresent"] is not False or arm["isOccluded"] is not True or arm["displayOff"] is not True:
        return None, "red control did not occlude window (shouldPresent=%s isOccluded=%s displayOff=%s)" % (
            arm["shouldPresent"], arm["isOccluded"], arm["displayOff"])
    if arm["takeScreenshotSuccess"] is not False:
        return False, "jawa/take_screenshot returned success=True while ShouldPresent=False (silent lie)"
    if arm["screenshotExists"] is not False:
        return None, "red control unexpectedly wrote a screenshot file while ShouldPresent=False"
    if arm["clickSelectedCount"] != 0:
        return None, "red control click_cell still selected %s object(s) while ShouldPresent=False" % arm["clickSelectedCount"]
    return True, "occluded as expected (shouldPresent=False, take_screenshot refused, click_cell selected 0)"


def judge_on_arm(arm):
    """GREEN fix arm (guard on, DisplayOff simulated). -> (True PASS, False FAIL, None UNMEASURED, why)."""
    if not isinstance(arm, dict):
        return None, "no on-arm reading"
    for k in ("waylith", "guardInstalled", "guardOn", "recoveredFromOccluded", "suppressedDelta",
              "shouldPresent", "isOccluded", "displayOff", "takeScreenshotSuccess",
              "screenshotExists", "screenshotBytes", "clickSelectedCount"):
        if arm.get(k) is None:
            return None, "%s was not read" % k
    if arm["waylith"] is not True:
        return None, "game is not Waylith (1.7)"
    if arm["guardInstalled"] is not True:
        return False, "render guard is not installed"
    if arm["guardOn"] is not True:
        return None, "on arm ran with guardOn=%s" % arm["guardOn"]
    if arm["recoveredFromOccluded"] is not True:
        return False, "turning guard on did not clear pre-existing DisplayOff occlusion"
    if arm["suppressedDelta"] < 1:
        return False, "suppressedDelta=%s (expected >= 1 after DisplayOff)" % arm["suppressedDelta"]
    if arm["shouldPresent"] is not True or arm["isOccluded"] is not False or arm["displayOff"] is not False:
        return False, "window stayed occluded with guard on (shouldPresent=%s isOccluded=%s displayOff=%s)" % (
            arm["shouldPresent"], arm["isOccluded"], arm["displayOff"])
    if arm["takeScreenshotSuccess"] is not True:
        return False, "jawa/take_screenshot failed with guard on"
    if arm["screenshotExists"] is not True or arm["screenshotBytes"] < MIN_PNG_BYTES:
        return False, "screenshot missing or tiny (exists=%s bytes=%s, need >= %d)" % (
            arm["screenshotExists"], arm["screenshotBytes"], MIN_PNG_BYTES)
    if arm["clickSelectedCount"] < 1:
        return False, "rimworld/click_cell selected 0 objects with guard on"
    return True, "guard kept presenting (suppressed+%d, shot=%d B, click=%d)" % (
        arm["suppressedDelta"], arm["screenshotBytes"], arm["clickSelectedCount"])


def judge(reading):
    """Judge both arms together. Returns (True PASS / False FAIL / None UNMEASURED, detail)."""
    r = reading if isinstance(reading, dict) else {}
    off_v, off_why = judge_off_arm(r.get("off"))
    on_v, on_why = judge_on_arm(r.get("on"))
    detail = "guard off: %s | guard on: %s" % (off_why, on_why)
    if on_v is False or off_v is False:
        return False, detail
    if on_v is None or off_v is None:
        return None, detail
    if not r.get("companionSrc"):
        return None, "reading names no companionSrc hash. " + detail
    return True, detail


def selfcheck():
    def made(**kw):
        r = {
            "companionSrc": "deadbeef1234",
            "off": {
                "waylith": True, "guardInstalled": True, "guardOn": False,
                "shouldPresent": False, "isOccluded": True, "displayOff": True,
                "takeScreenshotSuccess": False, "screenshotExists": False, "clickSelectedCount": 0,
            },
            "on": {
                "waylith": True, "guardInstalled": True, "guardOn": True,
                "recoveredFromOccluded": True, "suppressedDelta": 1,
                "shouldPresent": True, "isOccluded": False, "displayOff": False,
                "takeScreenshotSuccess": True, "screenshotExists": True,
                "screenshotBytes": 240000, "clickSelectedCount": 1,
            },
        }
        for k, v in kw.items():
            if k == "offArm":
                r["off"].update(v)
            elif k == "onArm":
                r["on"].update(v)
            else:
                r[k] = v
        return r

    cases = [
        ("good reading", made(), True),
        ("fault: still occluded with guard on", made(onArm={"shouldPresent": False, "isOccluded": True}), False),
        ("fault: displayOff not cleared with guard on", made(onArm={"displayOff": True}), False),
        ("fault: suppressedDelta zero", made(onArm={"suppressedDelta": 0}), False),
        ("fault: recovery from pre-existing occlusion failed", made(onArm={"recoveredFromOccluded": False}), False),
        ("fault: screenshot missing with guard on", made(onArm={"screenshotExists": False, "screenshotBytes": 0}), False),
        ("fault: screenshot blank/tiny with guard on", made(onArm={"screenshotBytes": 4096}), False),
        ("fault: click_cell selected 0 with guard on", made(onArm={"clickSelectedCount": 0}), False),
        ("fault: take_screenshot lied success=True while ShouldPresent=False", made(offArm={"takeScreenshotSuccess": True}), False),
        ("unmeasured: red control did not occlude", made(offArm={"shouldPresent": True, "isOccluded": False}), None),
        ("unmeasured: red control click still worked", made(offArm={"clickSelectedCount": 1}), None),
        ("unmeasured: not Waylith", made(onArm={"waylith": False}), None),
        ("unmeasured: missing companionSrc", made(companionSrc=None), None),
        ("unmeasured: empty reading", {}, None),
    ]
    bad = 0
    for name, reading, want in cases:
        got = judge(reading)[0]
        if got is not want:
            bad += 1
        print("%s %s -> %s" % ("ok  " if got is want else "FAIL", name, got))
    miss = hook_in_source()
    print("%s source check%s" % ("FAIL" if miss else "ok  ", ": " + miss if miss else ""))
    print("prove_render_guard selfcheck: %d of %d judge cases" % (len(cases) - bad, len(cases)))
    return 1 if bad or miss else 0


def judge_evidence(path):
    """Exit 0 when source check passes AND the live reading at `path` passes; 1 otherwise."""
    miss = hook_in_source()
    if miss:
        print("NOT MET: " + miss)
        return 1
    try:
        with open(path, encoding="utf-8") as f:
            reading = json.load(f)
    except (OSError, ValueError) as e:
        print("NOT MET: no readable live reading at %s (%s)" % (path, type(e).__name__))
        return 1
    v, detail = judge(reading)
    print("%s: %s" % ("MET" if v is True else "NOT MET (FAIL)" if v is False else "NOT MET (UNMEASURED)", detail))
    return 0 if v is True else 1


def _wait_for_file(path, timeout_s=4.0):
    if not path:
        return False, 0
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if os.path.isfile(path):
            sz = os.path.getsize(path)
            if sz > 0:
                return True, sz
        time.sleep(0.25)
    if os.path.isfile(path):
        return True, os.path.getsize(path)
    return False, 0


def _probe_click(W, x, z):
    W.call("rimworld/clear_selection")
    ck = W.call("rimworld/click_cell", x=x, z=z) or {}
    sel = ((ck.get("selectionAfter") or {}).get("selectedObjects")) or []
    return len(sel), [o.get("label") for o in sel[:5]]


def _run_live():
    import companion_identity as CI
    import prove_scene_tick_wiring as W
    try:
        W.connect()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("UNMEASURED: no bridge: %s" % str(e)[:200])
        return 2
    W.call("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    from await_lifecycle import await_lifecycle
    if not await_lifecycle(W.call, "map_ready", deadline_s=240):
        print("UNMEASURED: no quicktest map reached Playing")
        return 2
    time.sleep(2.0)
    W.call("jawa/clear_ui", all=True, hideHud=False)
    W.call("jawa/screenshot_mode", enabled=False)

    pl = [p for p in (W.call("jawa/pawn_get", limit=200) or {}).get("pawns") or []
          if p.get("faction") == "PlayerColony" and p.get("kindDef") == "Colonist"]
    if not pl:
        print("UNMEASURED: no colonist on the quicktest map")
        return 2
    p0 = pl[0]
    cx, cz = int(p0["x"]), int(p0["z"])
    W.call("rimworld/jump_camera_to_cell", x=cx, z=cz)
    W.call("rimworld/set_camera_zoom", rootSize=14)
    time.sleep(1.0)
    base_sel, base_labels = _probe_click(W, cx, cz)
    if base_sel < 1:
        print("UNMEASURED: baseline click_cell on colonist at (%d,%d) selected 0 objects" % (cx, cz))
        return 2

    reading = {
        "companionSrc": CI.srchash_worktree(os.path.abspath(os.path.join(HERE, "..", "..", ".."))),
        "host": os.environ.get("COMPUTERNAME") or (os.uname().nodename if hasattr(os, "uname") else "unknown"),
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cell": [cx, cz],
        "baselineClickLabels": base_labels,
    }
    stamp = int(time.time())
    try:
        # ---- Arm 1: RED control (guard OFF, simulate DisplayOff=true) ----
        W.call("jawa/render_state", action="off")
        st_off = W.call("jawa/render_state", action="simulate_display_off") or {}
        time.sleep(0.5)
        shot_off_name = "prove_render_guard_off_%d" % stamp
        shot_off = W.call("jawa/take_screenshot", fileName=shot_off_name) or {}
        off_exists, off_bytes = _wait_for_file(shot_off.get("filePath"), timeout_s=2.5)
        off_sel, off_labels = _probe_click(W, cx, cz)
        g_off = st_off.get("guard") or {}
        reading["off"] = {
            "waylith": st_off.get("waylith"),
            "guardInstalled": g_off.get("installed"),
            "guardOn": g_off.get("on"),
            "shouldPresent": st_off.get("shouldPresent"),
            "isOccluded": st_off.get("isOccluded"),
            "displayOff": st_off.get("displayOff"),
            "takeScreenshotSuccess": shot_off.get("success"),
            "takeScreenshotMessage": shot_off.get("message"),
            "screenshotExists": off_exists,
            "screenshotBytes": off_bytes,
            "clickSelectedCount": off_sel,
            "clickLabels": off_labels,
        }

        # ---- Arm 2: GREEN fix (turn guard ON while occluded -> verify recovery, then simulate DisplayOff again) ----
        st_rec = W.call("jawa/render_state", action="on") or {}
        recovered = (st_rec.get("shouldPresent") is True and st_rec.get("isOccluded") is False
                     and st_rec.get("displayOff") is False)
        sup_before = int((st_rec.get("guard") or {}).get("suppressed") or 0)
        st_on = W.call("jawa/render_state", action="simulate_display_off") or {}
        time.sleep(0.5)
        shot_on_name = "prove_render_guard_on_%d" % stamp
        shot_on = W.call("jawa/take_screenshot", fileName=shot_on_name) or {}
        on_exists, on_bytes = _wait_for_file(shot_on.get("filePath"), timeout_s=6.0)
        on_sel, on_labels = _probe_click(W, cx, cz)
        g_on = st_on.get("guard") or {}
        sup_after = int(g_on.get("suppressed") or 0)
        reading["on"] = {
            "waylith": st_on.get("waylith"),
            "guardInstalled": g_on.get("installed"),
            "guardOn": g_on.get("on"),
            "recoveredFromOccluded": recovered,
            "suppressedDelta": sup_after - sup_before,
            "shouldPresent": st_on.get("shouldPresent"),
            "isOccluded": st_on.get("isOccluded"),
            "displayOff": st_on.get("displayOff"),
            "takeScreenshotSuccess": shot_on.get("success"),
            "takeScreenshotPath": shot_on.get("filePath"),
            "screenshotExists": on_exists,
            "screenshotBytes": on_bytes,
            "clickSelectedCount": on_sel,
            "clickLabels": on_labels,
        }
    finally:
        W.call("jawa/render_state", action="on")
        W.call("jawa/render_state", action="clear_display_off")
        W.call("rimworld/clear_selection")

    v, detail = judge(reading)
    print("READING " + json.dumps(reading, sort_keys=True))
    print("%s: %s" % ("PASS" if v is True else "FAIL" if v is False else "UNMEASURED", detail))
    return 0 if v is True else 1 if v is False else 2


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--judge-evidence", metavar="FILE")
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    if a.judge_evidence:
        return judge_evidence(a.judge_evidence)
    return _run_live()


if __name__ == "__main__":
    sys.exit(main())
