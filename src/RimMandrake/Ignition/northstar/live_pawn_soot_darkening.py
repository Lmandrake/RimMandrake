"""live_pawn_soot_darkening.py -- does the soot on a pawn read as blackened at play zoom? (bar blast_show_soot_on_pawns)

Read-only live check on the Blast station (wk_blast) of the Ignition walk save, on the game this run holds. It pauses the
game, captures the colonist that the walk held two cells from the hot blast (sooted) and the colonist it held far away
(clean), each at 96 px per cell (the play zoom of the wk_blast look, version/judge_look_scenes.json), and compares the
mean luminance of the lower body (the tunic bulb, the largest part of the pawn the soot overlay covers) of the two.
On the same save the two pawns, their apparel and the light stay the same from build to build; only the soot drawing
changes.

Why: the live judge (look LOOK-Ignition-live_game-1-ae9fbb, 2026-12-12, commit 6a837d15718b) saw Kaleun, one cell from
the blast and carrying RM_IgnitionSoot, drawn about like the far colonist. The offline case soot/pawn_soot_reads_as_soot_not_mud
predicted a mean darkening of 0.45 and was green, while the capture measured the sooted lower body at 0.70 of the clean one
(a darkening of about 0.30): the offline model of the overlay over-reads what the game draws.

Readings (two readings, src/RimMandrake/Utils/two_readings.py):
  works: the sooted lower body at most 0.50 of the clean one (the soot takes at least half the light off the pawn)
  fails: 0.62 or more (the judged build read 0.70 at load and 0.69 at t60 in the sealed look's captures)
  between: UNDECIDED, and a look decides.
Exit: 0 PASS, 1 FAIL, 2 UNDECIDED, 3 could not look.

    python3 src/RimMandrake/Ignition/northstar/live_pawn_soot_darkening.py --game Steve1 [--out DIR]
"""
import argparse
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
for sub in ("src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck", "src/RimMandrake/rimflow"):
    sys.path.insert(0, os.path.join(REPO, sub))

WORKS_AT_MOST = 0.50
FAILS_FROM = 0.62
PPC = 96
FIXTURE = "RM_IgnitionFixture_HotBlastRadiusSix"
SCENES = os.path.join(REPO, "design/concepts/Ignition/version/judge_look_scenes.json")
# the tunic bulb of a south-facing humanlike, in the pawn's own cell, as fractions of the cell (measured on the sealed
# look's captures at 96 px per cell: x 36..61, y 64..84 of the cell)
BODY = (36 / 96.0, 64 / 96.0, 61 / 96.0, 84 / 96.0)


class CouldNotLook(Exception):
    pass


def verdict(ratio):
    if ratio is None:
        return "COULD_NOT_LOOK"
    if ratio <= WORKS_AT_MOST:
        return "PASS"
    if ratio >= FAILS_FROM:
        return "FAIL"
    return "UNDECIDED"


class Session(object):
    def __init__(self, bridge):
        self.bridge = bridge

    def call(self, tool, **args):
        answer = self.bridge.call(tool, args)
        if not isinstance(answer, dict) or answer.get("success") is False:
            raise CouldNotLook("%s: %r" % (tool, answer if not isinstance(answer, dict) else answer.get("error") or answer))
        return answer


def here(p):
    import re
    if os.name != "nt" and re.match(r"^[A-Za-z]:[\\/]", p or ""):
        return "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    return p


def body_luminance(path, out_crop=None):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    cell_w, cell_h = im.width / 3.0, im.height / 3.0       # the pawn's cell is the middle one of the 3 x 3 shot
    box = (int(cell_w * (1 + BODY[0])), int(cell_h * (1 + BODY[1])), int(cell_w * (1 + BODY[2])), int(cell_h * (1 + BODY[3])))
    crop = im.crop(box)
    if out_crop:
        im.save(out_crop)
    px = list(crop.getdata()) if not hasattr(crop, "get_flattened_data") else list(crop.get_flattened_data())
    return sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px) / float(len(px))


def find_pawns(s):
    rect = json.load(open(SCENES))["scenes"]["wk_blast"]["captures"]["blast_station"]
    got = s.call("jawa/list_things", rect=",".join(map(str, rect)), includePawns=True, limit=1000000)
    things = got.get("things") or []
    fx = [t for t in things if t.get("def") == FIXTURE]
    if len(fx) != 1:
        raise CouldNotLook("the Blast station holds %d %s (one wanted): is wk_blast staged?" % (len(fx), FIXTURE))
    bx, bz = fx[0]["x"], fx[0]["z"]
    people = [(math.hypot(t["x"] - bx, t["z"] - bz), t) for t in things if t.get("def") == "Human"]
    near = sorted([p for p in people if p[0] <= 3.0], key=lambda p: p[0])
    far = sorted([p for p in people if p[0] >= 15.0], key=lambda p: -p[0])
    if not near or not far:
        raise CouldNotLook("no colonist within 3 cells of the blast or none 15 cells away: %r" % [(round(d, 1), t.get("id")) for d, t in people])
    return near[0][1], far[0][1], (bx, bz)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    import game_lock as GL
    import play_zoom
    import scene_world
    out = a.out or tempfile.mkdtemp(prefix="pawn_soot_")
    os.makedirs(out, exist_ok=True)
    bridge = scene_world.bridge(GL.check_game(a.game))
    try:
        s = Session(bridge)
        s.call("rimworld/pause_game", pause=True)
        sooted, clean, blast = find_pawns(s)
        cal = play_zoom.Calibration()
        lum = {}
        for name, t in (("sooted", sooted), ("clean", clean)):
            path = here(play_zoom.shoot(s, cal, (t["x"] - 1, t["z"] - 1, 3, 3), 0, PPC, "pawn_soot_" + name, CouldNotLook))
            lum[name] = body_luminance(path, os.path.join(out, name + ".png"))
        ratio = lum["sooted"] / lum["clean"] if lum["clean"] > 0 else None
        v = verdict(ratio)
        print(json.dumps({"verdict": v, "ratio": None if ratio is None else round(ratio, 3),
                          "sooted": {"id": sooted.get("id"), "cell": [sooted["x"], sooted["z"]], "body_luminance": round(lum["sooted"], 1)},
                          "clean": {"id": clean.get("id"), "cell": [clean["x"], clean["z"]], "body_luminance": round(lum["clean"], 1)},
                          "blast": list(blast), "works_at_most": WORKS_AT_MOST, "fails_from": FAILS_FROM, "captures": out}, indent=1))
        return {"PASS": 0, "FAIL": 1, "UNDECIDED": 2}.get(v, 3)
    except CouldNotLook as exc:
        print(json.dumps({"verdict": "COULD_NOT_LOOK", "why": str(exc)[:500]}))
        return 3
    finally:
        try:
            bridge.close()
        except Exception:  # noqa: BLE001 - closing a dead relay changes nothing
            pass


if __name__ == "__main__":
    sys.exit(main())
