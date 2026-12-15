"""Deciding scene of RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK: does the off-screen capture
(jawa/artboard_capture target 'texture', what s.shot takes and the judges read) show a calm campfire under its smoke as the
game's own frame (target 'frame') does, and no flat dark block over it?

On 2026-12-15 (ArchBig, evidence_artboard_campfire_2026-12-15) the texture capture drew one flat colour, (24, 21, 16), over the
campfire and its smoke, while the screen showed the campfire under a translucent haze. Cause (measured on ArchBig the same day):
the campfire's heat-distortion flecks (MoteHeatDistortion) use a shader that samples a scene grab ('Distortion'); the game's frame
records that grab, the off-screen texture renderer records none, so each such draw painted a patch of the main screen's last grab.
JawaFrameOrderRender now leaves these draws out of the texture capture and names them in the capture's grabSkipped.
This scene stages the calm campfire as exp_artboard_campfire.py did (a campfire on soil, Ignition's calm wind script, 1800
ticks), then takes target 'texture' and target 'frame' of the same rect on the same paused tick, and reads the pair with
campfire_block_reading.read (its two readings are written there; its selftest runs them on made pictures).
Verdict: PASS, FAIL or UNDECIDED (a look at the two PNGs decides); exit 0, 1 and 2. Kind A: one valid run decides.
The capture's own lines (draws, grabSkipped) are kept beside the reading, with jawa/artboard_variants
'framesort' (the capture's path) and 'withgrab' (the same render with the scene-grab draws kept: the block's look) as an
instrument that decides nothing. A run whose rect queued no scene-grab draw did not expose the fault, so its PASS reads UNDECIDED.
Run:
    python3 src/RimMandrake/Utils/scene.py accept src/RimMandrake/Ignition/proof/scene_artboard_campfire.py --game <free game>
It writes reading.json into the run folder.
"""
import json
import os
import re
import sys

import scene
from scene import cond as c

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import campfire_block_reading as R  # noqa: E402

GAME = "Steve3"                    # accept --game names the free game over this
STAGE = "fresh:quicktest"
STATION = (20, 20, 24, 16)         # cleared on the quicktest map (a rect: that map is not a made stage)
FIRE = (8, 8)                      # station cells
TICKS = 1800                       # the 2026-12-15 run: the block stood at tick 1802
PPC = 64

contract = scene.contract(
    claim="the off-screen texture capture shows a calm campfire under its smoke as the game's frame does, with no flat block",
    kind="A",
    exposure=[c.state("fire", "positionInt") == "ok"], success=[c.played(TICKS)],
    forbidden=[c.state("fire", "positionInt") == "gone"], end=TICKS, limit=TICKS + 120)


def cell(v):
    if isinstance(v, dict):
        return int(v.get("x")), int(v.get("z"))
    n = [int(x) for x in re.findall(r"-?\d+", str(v))]
    return (n[0], n[2]) if len(n) >= 3 else (n[0], n[1])


def main():
    with scene.open(GAME, contract=contract, needs={"mods": ["Ignition"], "map": STAGE, "calm": "standard"}) as s:
        s.stage(station=STATION, terrain={"ground": dict(rect=(0, 0, 24, 16), terrain="Soil")},
                things={"fire": dict(thing="Campfire", at=FIRE),
                        "script": dict(thing="RM_IgnitionFixture_WindScript_Ramp", at=(1, 14))})
        s.run(until=contract.end, limit=contract.limit)
        fx, fz = cell(s.read("fire", "positionInt").v)
        rect = (fx - 6, fz - 4, 12, 8)
        out = {"note": __doc__.splitlines()[0], "rect": rect, "fire": [fx, fz], "ppc": PPC, "captures": {}}
        for target in ("texture", "frame"):
            name = "campfire_%s" % target
            r = dict(s.raw("jawa/artboard_capture", x=rect[0], z=rect[1], w=rect[2], h=rect[3], ppc=PPC,
                           path=s.W.picture_path(s.run_dir, name), target=target, frames=4))   # the game's own spelling
            out["captures"][target] = {k: r.get(k) for k in ("success", "draws", "grabSkipped", "ticksGame", "message")}
            out["captures"][target]["path"] = os.path.join(s.run_dir, name + ".png")          # where this script reads it
        try:     # the instrument, no verdict: the capture's path (framesort) beside the same render with scene-grab draws kept
            p = s.W.picture_path(s.run_dir, "v")           # the game's spelling: a Windows path, which posix dirname leaves whole
            v = dict(s.raw("jawa/artboard_variants", x=rect[0], z=rect[1], w=rect[2], h=rect[3], ppc=PPC,
                           dir=p[:max(p.rfind("/"), p.rfind("\\"))], prefix="variant", variants="framesort,withgrab", frames=4))
            out["variants"] = [{k: r.get(k) for k in ("variant", "ok", "draws", "grabSkipped", "error")} for r in v.get("renders", [])]
            if not v.get("renders"):
                out["variants"] = {"could_not_look": str(v)[:300]}
        except scene.Refused as e:          # a companion without the withgrab variant: the deciding rows still read
            out["variants"] = {"could_not_look": str(e)[:300]}
        tex, frm = out["captures"]["texture"], out["captures"]["frame"]
        if not (tex.get("success") and frm.get("success")):
            reading = {"verdict": "UNDECIDED", "why": "a capture failed: texture %s, frame %s" % (tex.get("message"), frm.get("message"))}
        else:
            reading = R.read(rect, (fx, fz), tex["path"], frm["path"])
            if reading["verdict"] == "PASS" and not tex.get("grabSkipped"):
                reading.update(verdict="UNDECIDED", why="the rect queued no scene-grab draw: the fault was not exposed")
        out.update(reading=reading, verdict=reading["verdict"])
        with open(os.path.join(s.run_dir, "reading.json"), "w") as f:
            json.dump(out, f, indent=1, default=str)
        print("READING", os.path.join(s.run_dir, "reading.json"))
        print("texture: draws %s, scene-grab draws left out %s" % (tex.get("draws"), tex.get("grabSkipped")))
        print("VERDICT texture capture of the campfire: %s (%s)" % (reading["verdict"], reading["why"]))
    return {"PASS": 0, "FAIL": 1}.get(reading["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
