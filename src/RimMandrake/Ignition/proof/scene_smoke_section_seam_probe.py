"""Probe: does Ignition's painted smoke stop on a map-section line in the GAME, or only in the off-screen capture?

Item RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES (Explosive Knockback 0.3.0 visit 6, Steve3): the off-screen
captures (jawa/artboard_capture, target 'texture') showed blast smoke ending on straight edges at x = 17, z = 51 and x = 34
(17-cell section lines). This probe stages the same moment the visit staged (a 1-damage Bomb blast of radius 2.9 on a paused
tick, the player's camera far away, as the sweep left it) on two cells next to section corners, and on each of the same ticks
takes the three readings that separate the classes:
  data     Ignition's smoke field (RM_IgnitionMapComponent.smokeHead) on the cells either side of the section lines;
  texture  the off-screen capture (s.shot, jawa/artboard_capture target 'texture'): what the visit's judges saw;
  frame    the game's own render of one frame with the camera on the rect (jawa/artboard_capture target 'frame').
Readings (written before the run):
  capture artefact  data has smoke on both sides of a line, frame shows it on both sides, texture stops at the line;
  Ignition paint    data has smoke on both sides, frame stops at the line too;
  data edge         data itself stops at the line (smokeHead 0 beyond it): the field, not the paint.
Each tick also takes the texture again after the frame (whole: the meshes were stale; cut: the texture render drops them), a
texture of the rect moved 8 cells east, and jawa/section_layers before and after the texture (each section's smoke mesh).
Read on 2026-12-14 (Steve3 and Steve2): a capture artefact; the texture draws the smoke of the rect's first section only, the
left-out section's mesh is built and finalized (evidence: design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/
ignition_smoke_seam_probe.md; repair item RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS, whose red test this is).
The probe changes no mod and counts for no bar (kind C: a hunt). It needs Ignition loaded and a companion with
jawa/section_layers (c93f4ff747 or later). Run:
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\proof\\scene_smoke_section_seam_probe.py --game <free game>
It writes probe.json (the per-cell smoke rows, the section readings and each capture's path and tick) into the run folder.
"""
import json
import os
import re

import scene
from scene import cond as c

GAME = "Steve3"                            # accept --game names the free game over this
STAGE = "fresh:quicktest"                  # the visit's stage save (RM_Stage_ExplosiveKnockback) needs 8 mods of its list;
                                           # a fresh map with the station cleaned (roof off) stages the same open soil
STATION = (0, 30, 60, 30)                  # cleared: x 0..59, z 30..59
AWAY = (64, 26)                            # where the visit's sweep left the player's camera
# blast cell -> the capture rect round it (x, z, w, h); each rect straddles a vertical and a horizontal section line
BLASTS = {"a": ((14, 50), (8, 44, 16, 13)),    # the visit's off shell: lines x = 17, z = 51
          "b": ((32, 48), (26, 42, 16, 13))}   # next to x = 34, z = 51
TICKS = (0, 15, 36, 300)                   # after each blast: the blast tick, the verify ticks of the item, a settle
COMP = "RM_IgnitionMapComponent"

probe = scene.contract(
    claim="Ignition's blast smoke runs across a map-section line where the smoke field runs across it",
    kind="C",
    exposure=c.played(1),
    success=[c.played(max(TICKS))],
    forbidden=[],
    end=max(TICKS), limit=2 * max(TICKS) + 600)


def smoke_rows(s, rect):
    """-> {"x,z": smokeHead} over rect, read from the map component (READ-ONLY map_comp_read)."""
    r = dict(s.raw("jawa/map_comp_read", comp=COMP, members="smokeHead,Width", limit=250 * 250, depth=1))
    text = json.dumps(r, default=str)
    mw = re.search(r'"Width"\s*:\s*"?(\d+)', text)
    W = int(mw.group(1)) if mw else 0
    if not W:
        return {"could_not_look": "no Width: " + text[:600]}
    m = re.search(r'"smokeHead"\s*:\s*"([^"]*)"', text)
    if not m:
        return {"could_not_look": text[:600]}
    nums = [float(t) for t in re.findall(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?", m.group(1))]
    x0, z0, w, h = rect
    out = {}
    for z in range(z0, z0 + h):
        for x in range(x0, x0 + w):
            i = z * W + x
            out["%d,%d" % (x, z)] = nums[i] if i < len(nums) else None
    return out


def section_layers(s, rect):
    """-> each drawing section over rect with Ignition's smoke layer: dirty state and sub-meshes (READ-ONLY jawa/section_layers,
    third run: is a neighbour section's smoke mesh built and finalized when the texture capture leaves it out?)."""
    x, z, w, h = rect
    try:
        return json.loads(json.dumps(dict(s.raw("jawa/section_layers", x=x, z=z, w=w, h=h, layer="RMSmoke")), default=str))
    except scene.Refused as e:          # a companion without the tool: the run goes on, the reading says why
        return {"could_not_look": str(e)[:300]}


def frame_capture(s, rect, path):
    x, z, w, h = rect
    r = dict(s.raw("jawa/artboard_capture", x=x, z=z, w=w, h=h, ppc=32, path=path, target="frame", frames=4))
    return json.loads(json.dumps(r, default=str))


with scene.open(GAME, contract=probe, needs={"mods": ["Ignition"], "map": STAGE, "calm": "standard"}) as s:
    s.stage(station=STATION, terrain={"ground": dict(rect=(0, 0, STATION[2], STATION[3]), terrain="Soil")})
    s.run(until=60, limit=120)                # one air step on the cleaned station before the first blast
    out = {"blasts": {}, "note": __doc__.splitlines()[0]}
    for key, (at, rect) in BLASTS.items():
        s.focus(AWAY)
        rows = {}
        s.act.explode(at, radius=2.9, kind="Bomb", amount=1)
        played = 0
        for t in TICKS:
            if t > played:
                s.run(until=t - played, limit=t - played + 60)
                played = t
            before = section_layers(s, rect)
            shot = s.shot(rect, name="%s_t%d_texture" % (key, t))
            after = section_layers(s, rect)
            fpath = os.path.join(s.run_dir, "%s_t%d_frame.png" % (key, t))
            frame = frame_capture(s, rect, fpath)
            # the separating pair (2nd run): the same tick's texture again AFTER the game's own frame looked at the rect
            # (whole now: the neighbour meshes were stale until the real camera looked; still cut: the texture render
            # itself drops them), and a texture of the rect moved 8 cells east (does the cut follow the section line?)
            again = s.shot(rect, name="%s_t%d_texture_after_frame" % (key, t))
            moved = (rect[0] + 8, rect[1], rect[2], rect[3])
            shifted = s.shot(moved, name="%s_t%d_texture_moved" % (key, t))
            rows[t] = {"tick": shot.tick, "texture": shot.path, "frame": frame, "texture_after_frame": again.path,
                       "texture_moved": shifted.path, "moved_rect": moved, "smokeHead": smoke_rows(s, rect),
                       "sections_before_texture": before, "sections_after_texture": after}
            s.focus(AWAY)
        out["blasts"][key] = {"at": at, "rect": rect, "rows": rows}
    with open(os.path.join(s.run_dir, "probe.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("PROBE WROTE", os.path.join(s.run_dir, "probe.json"))
