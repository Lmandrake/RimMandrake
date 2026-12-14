"""Deciding scene of RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS: does the off-screen capture
(jawa/artboard_capture target 'texture', what s.shot takes and the visit judges read) draw Ignition's blast smoke in every map
section where the game's own frame (target 'frame') draws it?

The 2026-12-14 probe runs (scene_smoke_section_seam_probe.py; design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/
ignition_smoke_seam_probe.md) saw the texture capture draw the smoke of the rect's first section only. This scene stages the
same two blasts on a paused tick, and for each blast and tick reads, against clean plates taken before the blast:
  frame     jawa/artboard_capture target 'frame' (where the smoke is);
  texture   jawa/artboard_capture target 'texture' (the deciding row);
  variants  jawa/artboard_variants, one PNG for each way of rendering the same rect (the instrument: which change draws it whole).
A vanilla control: BlindSmoke gas (jawa/set_gas) over a section corner, read the same way.
The reading of each pair is smoke_sections_reading.read (its two readings are written there, and its selftest runs them on made
pictures). Verdict: PASS when every texture row of both blasts reads PASS with frame smoke in at least two sections per row;
FAIL when any reads FAIL; else UNDECIDED (a look at the PNGs decides). Exit 0, 1 and 2. Kind A for the texture rows; the variant and control rows count for no bar.
Run:
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\proof\\scene_artboard_smoke_sections.py --game <free game>
It writes reading.json (every row) into the run folder.
"""
import json
import os
import sys

import scene
from scene import cond as c

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke_sections_reading as R  # noqa: E402

GAME = "Steve3"                            # accept --game names the free game over this
STAGE = "fresh:quicktest"
STATION = (0, 30, 60, 30)                  # cleared: x 0..59, z 30..59 (the probe's station)
AWAY = (64, 26)                            # the player's camera far from the rects, as the visit's sweep left it
PPC = 32
BLASTS = {"a": ((14, 50), (8, 44, 16, 13)),    # lines x = 17, z = 51
          "b": ((32, 48), (26, 42, 16, 13))}   # lines x = 34, z = 51
TICKS = (15, 36)                           # after the blast: the probe saw the cut on both
GAS = ((48, 48, 6, 6), (40, 44, 16, 13))   # BlindSmoke cells over the corner x = 51, z = 51; its capture rect

contract = scene.contract(
    claim="the off-screen texture capture draws blast smoke in every map section where the game's frame draws it",
    kind="A",
    exposure=c.played(1),
    success=[c.played(max(TICKS))],
    forbidden=[],
    end=max(TICKS), limit=2 * max(TICKS) + 600)


def grab(s, rect, tag):
    """-> {"frame": path, "texture": path, "variants": {name: path} or {"could_not_look": why}} of rect now."""
    x, z, w, h = rect
    out = {}
    for target in ("frame", "texture"):
        path = os.path.join(s.run_dir, "%s_%s.png" % (tag, target))
        r = dict(s.raw("jawa/artboard_capture", x=x, z=z, w=w, h=h, ppc=PPC, path=path, target=target, frames=4))
        out[target] = path if r.get("success") else None
        if not r.get("success"):
            out[target + "_error"] = str(r)[:400]
    try:
        v = dict(s.raw("jawa/artboard_variants", x=x, z=z, w=w, h=h, ppc=PPC, dir=s.run_dir, prefix=tag + "_variant", frames=4))
        out["variants"] = {r["variant"]: (r["path"] if r.get("ok") else None) for r in v.get("renders", [])}
        out["camera"] = v.get("camera")
    except scene.Refused as e:          # a companion without the instrument: the deciding rows still read
        out["variants"] = {"could_not_look": str(e)[:300]}
    return out


def pair(rect, clean, smoky, kind):
    """-> the reading of one capture kind against the frame, or why it could not look."""
    if not clean.get("frame") or not smoky.get("frame"):
        return {"verdict": "UNDECIDED", "why": "no frame picture", "sections": []}
    if kind in ("frame", "texture"):
        a, b = clean.get(kind), smoky.get(kind)
    else:
        a, b = (clean.get("variants") or {}).get(kind), (smoky.get("variants") or {}).get(kind)
    if not a or not b:
        return {"verdict": "UNDECIDED", "why": "no %s picture" % kind, "sections": []}
    return R.read(rect, PPC, clean["frame"], smoky["frame"], a, b)


def rows_of(rect, clean, smoky):
    kinds = ["texture"] + sorted(k for k in (smoky.get("variants") or {}) if k != "could_not_look")
    return {k: pair(rect, clean, smoky, k) for k in kinds}


def blast_rows(rect, clean, smoky):
    rows = rows_of(rect, clean, smoky)
    texture = rows["texture"]
    if texture["verdict"] == "PASS" and sum(row["call"] == "drawn" for row in texture["sections"]) < 2:
        texture.update(verdict="UNDECIDED", why="frame smoke does not span two sections")
    return rows


def main():
    with scene.open(GAME, contract=contract, needs={"mods": ["Ignition"], "map": STAGE, "calm": "standard"}) as s:
        s.stage(station=STATION, terrain={"ground": dict(rect=(0, 0, STATION[2], STATION[3]), terrain="Soil")})
        s.run(until=60, limit=120)
        out = {"note": __doc__.splitlines()[0], "ppc": PPC, "blasts": {}, "control": None}
        deciding = []
        for key, (at, rect) in BLASTS.items():
            s.focus(AWAY)
            clean = grab(s, rect, "%s_clean" % key)
            s.act.explode(at, radius=2.9, kind="Bomb", amount=1)
            played, ticks = 0, {}
            for t in TICKS:
                s.run(until=t - played, limit=t - played + 60)
                played = t
                s.focus(AWAY)
                smoky = grab(s, rect, "%s_t%d" % (key, t))
                rows = blast_rows(rect, clean, smoky)
                ticks[t] = {"pictures": smoky, "rows": rows}
                deciding.append(rows["texture"]["verdict"])
                print("blast %s t%d: %s" % (key, t, ", ".join("%s %s" % (k, r["verdict"]) for k, r in rows.items())), flush=True)
            out["blasts"][key] = {"at": at, "rect": rect, "clean": clean, "ticks": ticks}
        gas_cells, gas_rect = GAS
        s.focus(AWAY)
        clean = grab(s, gas_rect, "gas_clean")
        try:
            s.raw("jawa/set_gas", action="add", rect="%d,%d,%d,%d" % gas_cells, gasType="BlindSmoke", density=255)
            smoky = grab(s, gas_rect, "gas_t0")
            out["control"] = {"rect": gas_rect, "cells": gas_cells, "clean": clean, "pictures": smoky, "rows": rows_of(gas_rect, clean, smoky)}
            print("vanilla gas: %s" % ", ".join("%s %s" % (k, r["verdict"]) for k, r in out["control"]["rows"].items()), flush=True)
        except scene.Refused as e:
            out["control"] = {"could_not_look": str(e)[:300]}
        verdict = "FAIL" if "FAIL" in deciding else ("PASS" if deciding and all(v == "PASS" for v in deciding) else "UNDECIDED")
        out["verdict"] = verdict
        with open(os.path.join(s.run_dir, "reading.json"), "w") as f:
            json.dump(out, f, indent=1, default=str)
        print("READING", os.path.join(s.run_dir, "reading.json"))
        print("VERDICT texture capture: %s (%s)" % (verdict, ", ".join(deciding)))
    return {"PASS": 0, "FAIL": 1}.get(verdict, 2)


if __name__ == "__main__":
    sys.exit(main())
