#!/usr/bin/env python3
"""stage_keeper.py - run one of Gimme Some Slack's own live drivers UNCHANGED and keep the scene it stages.

Written for the 2026-12-14 scene sitting (page: design/RimMandrake/gss_scene_sitting_2026-12-14.md). It changes no mod file,
scene, test or pipeline file: it imports the driver, wraps one method of the bridge client around it, and calls the driver's
own main(). Run it with python.exe (the bridge binds Windows loopback), from the repo root:

    python.exe -u design/RimMandrake/gss_scene_sitting_2026-12-14/stage_keeper.py --name GSS_SITTING_3_x --rect 88,170,46,32 \
        -- src/RimMandrake/GimmeSomeSlack/validation_aerial.py --shock-floor --out <out>

What it adds around the driver (nothing else):
  START   at the driver's FIRST clock advance (validation_core _BridgeBase.ticks): the scene is built and no check has
          read it yet. It pauses the game, saves <name>, frames --rect, takes one screenshot, then lets the advance go on.
  AFTER   when the driver returns: pause, save <name>_AFTER, screenshot. The scene as the checks left it.
  --proof-blocks   proof_all.py only: no START (the driver stages ten sites in one run); instead one save and one
          screenshot after each block named in --block-rects ("core=x,z,w,h;aerial=x,z,w,h").
Each keeper prints one line  KEEPER {json}  with its wall seconds, so the split of the sitting can be summed.

The START keeper is the scene (keeper_check.py, page design/specs/2026-12-14-keeper-check/boundary.md):
  * it is saved only when the scene has placed its cast on the current map (one jawa/list_pawns read: the declared
    cast of the scene's keeper contract, or with none a player pawn). At a clock advance before that, nothing is saved
    and the next advance asks again (KEEPER_WAIT); a --start-before/--start-when moment that is not placed saves nothing.
  * the written save is checked (keeper_check.guard): EMPTY or DIRTY renames it REFUSED_<ANSWER>_<name>.rws, so no
    tool loads it as the scene; EMPTY tries again at the next advance, DIRTY does not (waiting clears no interferer).
"""
import argparse
import importlib.util
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
SHOTS = r"D:\ClaudeWork\rimmandrake\showings\gss_scene_sitting_20261214"
sys.path.insert(0, UTILS)
import validation_core as VC  # noqa: E402
import keeper_check as KC  # noqa: E402

STATE = {"bridge": None, "started": False, "name": None, "rect": None, "done": []}


def _shot(B, name, rect):
    """frame the rect, one screenshot, copied to SHOTS. -> the copied path or an error text."""
    try:
        B.call("jawa/clear_ui", all=True)
        if rect:
            B.call("rimworld/frame_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=1)
        time.sleep(2.0)
        r = B.call("jawa/take_screenshot", fileName=name)
        src = r.get("filePath")
        if r.get("success") is not True or not src:
            return "no screenshot: %s" % str(r)[:200]
        t0 = time.time()
        while time.time() - t0 < 6 and not os.path.exists(src):
            time.sleep(0.2)
        time.sleep(0.5)
        os.makedirs(SHOTS, exist_ok=True)
        dst = os.path.join(SHOTS, name + ".png")
        shutil.copyfile(src, dst)
        return dst
    except Exception as ex:  # noqa: BLE001
        return "screenshot failed: %r" % ex


def keep(B, tag, name, rect):
    """pause, save `name`, one capture. Prints one KEEPER line. -> False when a START keeper is not (yet) the scene:
    not placed, or the written save read EMPTY (the caller asks again at the next advance)."""
    t0 = time.time()
    rec = {"tag": tag, "name": name, "rect": rect}
    if tag == "START":
        missing = KC.not_placed(lambda tool, **kw: B.call(tool, **kw), KC.contract_for(name, ROOT)[1])
        if missing:
            print("KEEPER_WAIT " + json.dumps({"name": name, "not_placed": missing}), flush=True)
            return False
    try:
        B.call("rimworld/set_time_speed", speed=0)
        # the save keeps the camera of the moment it is written, so the scene's rect (--rect, else its keeper contract's)
        # is framed first: a frame after the save left the saved camera where the driver had it, and the contract's rect
        # read the keeper EMPTY (Steve1, 2026-12-15). One second lets a frame pass, in which CameraDriver.Update writes
        # the current map's rememberedCameraPos.
        frame = rect or (KC.contract_for(name, ROOT)[1] or {}).get("rect")
        if isinstance(frame, list) and len(frame) == 4:
            B.call("rimworld/frame_cell_rect", x=frame[0], z=frame[1], width=frame[2], height=frame[3], paddingCells=1)
            time.sleep(1.0)
            rec["framed"] = frame
        # no forced weather in the bytes (keeper_check.save_keeper); the drivers arm no calm profile, so one that
        # another tool armed stays armed
        k = KC.save_keeper(lambda tool, **kw: B.call(tool, **kw), name, os.path.join(VC.SAVES, name + ".rws"),
                           check=tag == "START", root=ROOT)
        rec.update(save_call=isinstance(k["reply"], dict) and k["reply"].get("success") is True, calm=k["calm"],
                   weather_aside=k["aside"], weather_put_back=k["put_back"])
        if tag == "START":
            v = k.get("verdict") or {"answer": KC.COULD_NOT_LOOK, "line": "the save call did not answer success",
                                     "path": None}
            rec.update(check=v["answer"], check_line=v["line"], save_path=v["path"])
            rec["save_written"] = v["answer"] != KC.COULD_NOT_LOOK
        else:
            rec["save_written"] = bool(k.get("written"))
        if rec.get("check") not in (KC.EMPTY, KC.DIRTY):
            rec["shot"] = _shot(B, name, rect)
    except Exception as ex:  # noqa: BLE001
        rec["error"] = repr(ex)
    rec["keeper_wall_s"] = round(time.time() - t0, 1)
    STATE["done"].append(rec)
    print("KEEPER " + json.dumps(rec, default=str), flush=True)
    return False if rec.get("check") == KC.EMPTY else None


def _hook_ticks(*, start_on_tick):
    orig = VC._BridgeBase.ticks

    def ticks(self, n):
        STATE["bridge"] = self
        if start_on_tick and not STATE["started"]:
            STATE["started"] = keep(self, "START", STATE["name"], STATE["rect"]) is not False
        return orig(self, n)
    VC._BridgeBase.ticks = ticks
    if "ticks" in VC.SuiteBridge.__dict__:
        VC.SuiteBridge.ticks = ticks


def _load(path):
    path = os.path.abspath(path)
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    if "--" not in sys.argv:
        print(__doc__)
        return 2
    cut = sys.argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--rect", default=None, help="x,z,w,h of the scene")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--no-after", action="store_true")
    ap.add_argument("--proof-blocks", action="store_true")
    ap.add_argument("--start-before", default=None, help="TOOL:N - START is taken before the Nth call of that bridge tool "
                    "(for a driver that never advances the clock before its checks)")
    ap.add_argument("--start-when", default=None, help="TOOL|TEXT|N - START is taken before the Nth call of that bridge tool "
                    "whose arguments hold TEXT (for a driver that makes the call that its check judges through one tool, "
                    "e.g. the probe commands of jawa/mod_settings_fields: `link:`)")
    ap.add_argument("--trace", default=None, help="TOOL - print one TRACE line per call of that tool (its number and arguments) "
                    "and keep nothing: how to find N for --start-when")
    ap.add_argument("--block-rects", default="")
    a = ap.parse_args(sys.argv[1:cut])
    script, rest = sys.argv[cut + 1], sys.argv[cut + 2:]
    STATE["name"] = a.name
    STATE["rect"] = [int(v) for v in a.rect.split(",")] if a.rect else None
    STATE["started"] = a.no_start or a.proof_blocks or bool(a.trace)
    _hook_ticks(start_on_tick=not (a.start_before or a.start_when or a.trace))
    if a.start_before:
        tool, n = a.start_before.rsplit(":", 1)
        STATE["started"] = False
        seen = {"n": 0}
        import rimbridge_client as rb
        orig_call = rb.RimBridge.call

        def call(self, t, *args, **kw):
            if t == tool and not STATE["started"]:
                seen["n"] += 1
                if seen["n"] == int(n):
                    STATE["started"] = True
                    keep(VC.Bridge(), "START", STATE["name"], STATE["rect"])
            return orig_call(self, t, *args, **kw)
        rb.RimBridge.call = call
    if a.start_when or a.trace:
        import rimbridge_client as rb
        want = a.start_when.split("|") if a.start_when else None
        if want and (len(want) != 3 or not want[2].isdigit()):
            raise SystemExit("--start-when wants TOOL|TEXT|N, got %r" % a.start_when)
        counts = {"seen": 0, "traced": 0}
        orig_when = rb.RimBridge.call

        def call_when(self, t, *args, **kw):
            blob = repr(args) + repr(kw)
            if a.trace and t == a.trace:
                counts["traced"] += 1
                print("TRACE %d %s" % (counts["traced"], blob[:240]), flush=True)
            if want and t == want[0] and want[1] in blob and not STATE["started"]:
                counts["seen"] += 1
                if counts["seen"] == int(want[2]):
                    STATE["started"] = True
                    keep(VC.Bridge(), "START", STATE["name"], STATE["rect"])
            return orig_when(self, t, *args, **kw)
        rb.RimBridge.call = call_when
        if want:
            STATE["started"] = False
    rc = 1
    mod = _load(script)
    if a.proof_blocks:
        rects = {}
        for part in filter(None, a.block_rects.split(";")):
            k, v = part.split("=")
            rects[k] = [int(x) for x in v.split(",")]
        orig_block = mod.Proof.block

        def block(self, bname, fn):
            out = orig_block(self, bname, fn)
            if bname in rects and self.want(bname):
                keep(self.B, "AFTER_BLOCK_" + bname, "%s_%s" % (a.name, bname), rects[bname])
            return out
        mod.Proof.block = block
    try:
        if hasattr(mod, "main"):
            import inspect
            rc = mod.main(rest) if inspect.signature(mod.main).parameters else (setattr(sys, "argv", [script] + rest) or mod.main())
        else:
            raise SystemExit("driver %s has no main()" % script)
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code in (None, 0) else 1)
    finally:
        if not a.no_after and not a.proof_blocks and not a.trace:
            B = STATE["bridge"] or VC.Bridge()
            keep(B, "AFTER", a.name + "_AFTER", STATE["rect"])
    print("STAGE_KEEPER_RC %s" % rc, flush=True)
    return rc if isinstance(rc, int) else 1


if __name__ == "__main__":
    sys.exit(main())
