#!/usr/bin/env python3
"""selftest_flyer_cutout_area.py - the promises of design/specs/2026-11-26-flyer-cutout-area/boundary.md, one test each.

Offline, synthetic frames in a temp dir. A wing of 1 px rows in two far-apart colours is the planted fault's material:
point sampling under |sy| 0.5 skips rows and turns it to specks. The byte-identity of every set that does not opt in is
also read by selftest_flyer_tier_two.py and selftest_flyer_tier_three.py (installed frames == bake).
Exit 0 = all pass, 1 = a test failed.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flyer_cutout as FC  # noqa: E402

TOOL = HERE / "flyer_eye_checks.py"
CUT = HERE / "flyer_cutout.py"
PREFIX = "Striped_Flying_"
N = 5
SIZE = 128
WING = {"poly": [[0, 28], [54, 28], [54, 102], [0, 102]], "hinge": [54, 64], "sign": 1,
        "poses": [[0, 1, 1.0], [0, 1, 0.7], [0, 1, -0.1], [0, 1, 0.7], [0, 1, 1.0]]}
EAST = {"master": 1, "falloff": 0, "protect": [[[54, 40], [80, 40], [80, 90], [54, 90]]], "wings": [WING]}


def striped() -> Image.Image:
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([54, 40, 80, 90], fill=(90, 90, 90, 255))
    for y in range(30, 100):
        d.line([(6, y), (53, y)], fill=(250, 240, 230, 255) if y % 2 else (20, 10, 60, 255))
    return im


def seed(t: Path) -> Path:
    src = t / "src"
    src.mkdir(exist_ok=True)
    m = striped()
    m.save(src / "master.png")
    for k in range(1, N + 1):
        m.save(src / f"{PREFIX}{k}_east.png")
    return src


def tool(t: Path, cfg: dict, *args) -> tuple[int, str]:
    path = t / "cfg.json"
    path.write_text(json.dumps(cfg))
    r = subprocess.run([sys.executable, str(TOOL), args[0], str(path), *args[1:]], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def cfg(**east) -> dict:
    return {"set": "Striped", "prefix": PREFIX, "facings": {"east": dict(EAST, **east)}}


def t_a_facing_without_area_bakes_as_before(t: Path) -> list[str]:
    layer = np.asarray(striped())
    body = np.zeros(layer.shape[:2], bool)
    body[40:91, 54:81] = True
    bad = [f"area off is not one sample per pixel at sy {sy}" for sy in (1.0, 0.7, 0.45, -0.1)
           if FC.area_rows(sy, False) != 1
           or not np.array_equal(FC.bend(layer, body, (54, 64), 3, 1, sy, 8),
                                 FC.bend(layer, body, (54, 64), 3, 1, sy, 8, False))]
    bad += [f"area on at sy {sy} took {FC.area_rows(sy, True)} rows" for sy in (1.0, 0.7, 0.5) if FC.area_rows(sy, True) != 1]
    return bad


def t_a_squashed_pose_with_area_reads_every_row(t: Path) -> list[str]:
    src = seed(t)
    out = []
    rc, txt = tool(t, cfg(), "alias", "--src", str(src))
    if not (rc == 1 and "ALIAS   Striped: RED" in txt):
        out.append("point-sampled squash is not RED: " + txt)
    rc, txt = tool(t, cfg(area=True), "alias", "--src", str(src))
    if not (rc == 0 and "ALIAS   Striped: GREEN" in txt):
        out.append("area-sampled squash is not GREEN: " + txt)
    return out


def t_the_squash_row_honours_area(t: Path) -> list[str]:
    src = seed(t)
    out = []
    for c, want in ((cfg(), "SQUASH  RED, east wing 0: frame 3 sy -0.1"), (cfg(area=True), "SQUASH  GREEN")):
        (t / "sq.json").write_text(json.dumps(c))
        r = subprocess.run([sys.executable, str(TOOL), "audit", str(src), "--prefix", PREFIX, "--n", str(N),
                            "--config", str(t / "sq.json")], capture_output=True, text=True)
        if want not in r.stdout:
            out.append(f"want {want!r}: {r.stdout[-300:]}")
    return out


def t_build_re_bakes_from_the_recorded_source(t: Path) -> list[str]:
    src = seed(t)
    spec = {"path": str(src / "master.png"), "rev": None, "pad": 0}
    c = cfg(area=True, source=spec, master=3)        # frame 3 of src is not the master: the source must win
    Image.new("RGBA", (SIZE, SIZE), (255, 0, 0, 255)).save(src / f"{PREFIX}3_east.png")
    (t / "b.json").write_text(json.dumps(dict(c, folder=str(src))))
    out_dir = t / "built"
    r = subprocess.run([sys.executable, str(CUT), "build", str(t / "b.json"), "--src", str(src), "--out", str(out_dir)],
                       capture_output=True, text=True)
    want, _, _ = FC.compose_facing(FC.source_master(spec, SIZE), c["facings"]["east"], N)
    got = [np.asarray(Image.open(out_dir / f"{PREFIX}{k}_east.png").convert("RGBA")) for k in range(1, N + 1)] \
        if (out_dir / f"{PREFIX}1_east.png").exists() else []
    if len(got) != N or not all(np.array_equal(a, b) for a, b in zip(got, want)):
        return [f"build did not bake from the source (rc {r.returncode}): {r.stdout[-200:]}{r.stderr[-300:]}"]
    soft = np.array(striped())
    soft[60, 70, 3] = 250                            # boundary pixel: at opaque_from -> made solid
    soft[60, 71, 3] = 251                            # above opaque_from -> made solid
    soft[60, 72, 3] = 249                            # below opaque_from -> left unchanged
    Image.fromarray(soft, "RGBA").save(src / "soft.png")
    m = FC.source_master({"path": str(src / "soft.png"), "rev": None, "pad": 0, "opaque_from": 250}, SIZE)
    if m[60, 70, 3] != 255 or m[60, 71, 3] != 255 or m[60, 72, 3] != 249 or m[0, 0, 3] != 0:
        return [f"opaque_from 250 wrong: 250->{m[60, 70, 3]}, 251->{m[60, 71, 3]}, 249->{m[60, 72, 3]}, 0->{m[0, 0, 3]}"]
    return []


def t_the_baked_row_reads_the_shipped_frames(t: Path) -> list[str]:
    src = seed(t)
    spec = {"path": str(src / "master.png"), "rev": None, "pad": 0}
    c = cfg(area=True, source=spec)
    baked, _, _ = FC.compose_facing(FC.source_master(spec, SIZE), c["facings"]["east"], N)
    good = t / "baked"
    good.mkdir(exist_ok=True)
    for k, fr in enumerate(baked, 1):
        Image.fromarray(fr, "RGBA").save(good / f"{PREFIX}{k}_east.png")
    out = []
    rc, txt = tool(t, c, "alias", "--src", str(good))
    if not (rc == 0 and "BAKED   Striped east: GREEN" in txt):
        out.append("the area bake does not read BAKED GREEN: " + txt)
    bad = np.array(baked[2])
    bad[64, 20] = (255, 0, 0, 255)
    Image.fromarray(bad, "RGBA").save(good / f"{PREFIX}3_east.png")
    rc, txt = tool(t, c, "alias", "--src", str(good))
    if not (rc == 1 and "BAKED   Striped east: RED, frames [3]" in txt):
        out.append("one changed pixel does not read BAKED RED: " + txt)
    return out


def t_a_facing_it_cannot_read_is_unmeasured(t: Path) -> list[str]:
    (t / "empty").mkdir(exist_ok=True)
    out = []
    rc, txt = tool(t, cfg(), "alias", "--src", str(t / "empty"))
    if not (rc == 2 and "UNMEASURED" in txt and "GREEN" not in txt):
        out.append("an unreadable facing is not UNMEASURED: " + txt)
    spec = {"path": str(seed(t) / "master.png"), "rev": None, "pad": 0}     # a recorded source, but no frames to read
    rc, txt = tool(t, cfg(area=True, source=spec), "alias", "--src", str(t / "empty"))
    if not (rc == 2 and "BAKED   Striped east: UNMEASURED" in txt and ": RED" not in txt):
        out.append("a sourced facing with no frames is not UNMEASURED: " + txt)
    return out


def bellied() -> Image.Image:
    """A body with a pale belly that bulges past the protect box into a brown wing's polygon (the Porg rip)."""
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 30, 60, 100], fill=(110, 80, 50, 255))                      # brown wing, folded at the side
    d.ellipse([44, 30, 100, 100], fill=(200, 196, 190, 255))                       # pale belly, wider than the box
    return im


BELLY_CFG = {"master": 1, "falloff": 0, "protect": [[[60, 30], [100, 30], [100, 100], [60, 100]]],
             "wings": [{"poly": [[0, 20], [60, 20], [60, 110], [0, 110]], "hinge": [58, 40], "sign": 1,
                        "poses": [[30, 1, 1.0]] * N}]}


def t_keep_pale_keeps_the_belly_in_the_plate(t: Path) -> list[str]:
    im = bellied()
    # A pale wing-tip spot separated from the protected belly by brown wing pixels: must stay in the wing layer.
    ImageDraw.Draw(im).rectangle([24, 55, 32, 70], fill=(200, 196, 190, 255))
    m = np.asarray(im)
    rule = {"min_value": 140, "max_sat": 0.16}
    _, w0 = FC.split(m, BELLY_CFG)
    plate, w1 = FC.split(m, dict(BELLY_CFG, keep_pale=rule))
    xs = np.arange(SIZE)[None, :]
    pale = (m[..., :3].min(-1) > 180) & (m[..., 3] > 0)
    belly_pale = pale & (xs >= 40)
    wing_spot = pale & (xs < 40)
    before = int(((w0[0][..., 3] > 0) & belly_pale).sum())
    after = int(((w1[0][..., 3] > 0) & belly_pale).sum())
    in_plate = int(((plate[..., 3] > 0) & belly_pale).sum())
    spot_in_wing = int(((w1[0][..., 3] > 0) & wing_spot).sum())
    brown_kept = int(((w1[0][..., 3] > 0) & ~pale).sum()) == int(((w0[0][..., 3] > 0) & ~pale).sum())
    out = []
    if not (before > 100 and after == 0):
        out.append(f"belly in the wing layer: {before} px without keep_pale, {after} with it (want >100, then 0)")
    if in_plate != int(belly_pale.sum()):
        out.append(f"belly pale pixels did not stay in plate: {in_plate} of {int(belly_pale.sum())}")
    if spot_in_wing != int(wing_spot.sum()):
        out.append(f"disconnected pale wing spot left the wing layer: {spot_in_wing} of {int(wing_spot.sum())}")
    if not brown_kept:
        out.append("keep_pale moved brown wing pixels out of the wing layer")
    return out


def t_a_wing_layer_carrying_belly_is_red(t: Path) -> list[str]:
    src = t / "src"
    src.mkdir()
    for k in range(1, N + 1):
        bellied().save(src / f"{PREFIX}{k}_east.png")
    out = []
    for c, rc_want, word in ((BELLY_CFG, 1, "RED"), (dict(BELLY_CFG, keep_pale={"min_value": 140, "max_sat": 0.16}), 0, "GREEN")):
        rc, txt = tool(t, {"set": "Striped", "prefix": PREFIX, "facings": {"east": c}}, "belly", "--src", str(src))
        if rc != rc_want or f"east wing 0: {word}" not in txt:
            out.append(f"want {word} (exit {rc_want}), got exit {rc}: {txt}")
    rc, txt = tool(t, {"set": "Striped", "prefix": PREFIX, "facings": {"east": BELLY_CFG}}, "belly", "--src", str(t / "none"))
    if rc != 2 or "UNMEASURED" not in txt:
        out.append(f"no frames is not UNMEASURED: exit {rc}: {txt}")
    return out


def t_a_wing_source_turns_the_whole_wing(t: Path) -> list[str]:
    """A wing drawn partly UNDER the body: cut from the flat master, its hidden part is missing and the turned wing
    shows a gap; with `wing_src` the layer is the whole wing and the plate stays the master's body in every frame."""
    wing_col, body_col = (200, 220, 255, 255), (90, 90, 90, 255)
    src_im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(src_im).rectangle([6, 50, 70, 78], fill=wing_col)        # the wing runs under the body to x 70
    src_im.save(t / "wing.png")
    master = src_im.copy()
    ImageDraw.Draw(master).rectangle([54, 40, 80, 90], fill=body_col)
    m = np.asarray(master)
    fc = {"master": 1, "falloff": 0, "order": "under", "protect": [[[54, 40], [80, 40], [80, 90], [54, 90]]],
          "wings": [{"poly": [[0, 28], [76, 28], [76, 102], [0, 102]], "hinge": [62, 64], "sign": 1,
                     "poses": [[0, 1.0], [35, 1.0], [0, 1.0], [-35, 1.0], [0, 1.0]]}]}
    with_src = dict(fc, wing_src={"path": str(t / "wing.png"), "rev": None, "pad": 0})
    out = []
    hidden = np.zeros(m.shape[:2], bool)
    hidden[50:79, 54:71] = True                                              # wing pixels the body covers in the master
    _, w_flat = FC.split(m, fc)
    plate, w_src = FC.split(m, with_src)
    if int(((w_src[0][..., 3] > 0) & hidden).sum()) != int(hidden.sum()):
        out.append(f"wing layer lacks the hidden wing: {int(((w_src[0][..., 3] > 0) & hidden).sum())} of {int(hidden.sum())}")
    if int(((w_flat[0][..., 3] > 0) & hidden).sum()) != 0:
        out.append("control broken: the flat cut already holds hidden pixels")
    body = np.zeros(m.shape[:2], bool)
    body[40:91, 54:81] = True
    if not np.array_equal(np.where(body[..., None], m, 0), np.where(body[..., None], plate, 0)) or (plate[~body, 3] > 0).any():
        out.append("the plate is not the master's body inside protect")
    frames, plate2, covers = FC.compose_facing(m, with_src, N)
    if FC.plate_identical(frames, plate2, covers) != 1.0:
        out.append(f"body not identical in every frame: {FC.plate_identical(frames, plate2, covers)}")
    flat, _, _ = FC.compose_facing(m, fc, N)
    near_root = np.zeros(m.shape[:2], bool)
    near_root[30:100, 40:54] = True                                          # just outside the body, by the hinge
    def wing_px(f):
        return int((np.all(f[..., :3] == wing_col[:3], -1) & (f[..., 3] > 0) & near_root).sum())
    if not wing_px(frames[1]) > wing_px(flat[1]):
        out.append(f"turned wing near its root: {wing_px(frames[1])} px with wing_src, {wing_px(flat[1])} without (want more)")
    other = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(other).rectangle([84, 50, 120, 78], fill=(255, 200, 0, 255))   # a second wing on its own layer
    other.save(t / "wing2.png")
    two = dict(with_src, wings=with_src["wings"] + [{"poly": [[80, 28], [127, 28], [127, 102], [80, 102]], "hinge": [80, 64],
               "sign": -1, "order": "over", "wing_src": {"path": str(t / "wing2.png"), "rev": None, "pad": 0},
               "poses": [[0, 1.0]] * N}])
    _, w_two = FC.split(m, two)
    if int((w_two[1][..., 3] > 0).sum()) != 37 * 29 or int(((w_two[0][..., 3] > 0) & hidden).sum()) != int(hidden.sum()):
        out.append(f"a wing's own wing_src not used: {int((w_two[1][..., 3] > 0).sum())} px (want {37 * 29})")
    return out


def t_a_copy_wing_leaves_the_plate_whole(t: Path) -> list[str]:
    """A folded wing that hides the body (Krizzak, whose static paints no abdomen under it): with `"copy": true` the
    moving wing is a copy and the master's wing stays in the plate, so a lifted wing uncovers nothing. A copy wing still
    claims its pixels from a later wing; without `copy` the wing leaves the plate as before (the planted contrast)."""
    m = np.array(bellied())
    m[0, 0] = (12, 34, 56, 0)
    wing = dict(BELLY_CFG["wings"][0], copy=True)
    later = {"poly": [[0, 20], [60, 20], [60, 110], [0, 110]], "hinge": [58, 40], "sign": 1, "poses": [[0, 1, 1.0]] * N}
    plate, wings = FC.split(m, dict(BELLY_CFG, wings=[wing, later]))
    plate0, control_wings = FC.split(m, BELLY_CFG)
    frames, plate_c, covers = FC.compose_facing(m, dict(BELLY_CFG, wings=[wing], order="over"), N)
    solid = m[..., 3] > 0
    out = []
    if not np.array_equal(plate, m):
        out.append(f"copy wing: plate differs from the master on {int((plate != m).any(-1).sum())} px (want 0)")
    if not np.array_equal(wings[0], control_wings[0]):
        out.append("copy wing: the moving layer differs from the non-copy wing layer")
    if (wings[1][..., 3] > 0).any():
        out.append("copy wing: a later wing took pixels the copy wing claimed")
    if not ((plate0[..., 3] == 0) & solid).any():
        out.append("without copy the wing did not leave the plate (the contrast case is broken)")
    holes = int(((frames[0][..., 3] == 0) & solid).sum())
    if holes:
        out.append(f"copy wing lifted 30 deg: {holes} master px see-through in frame 1 (want 0)")
    return out


def t_falloff_exclude_frees_the_wing_from_excluded_body_parts(t: Path) -> list[str]:
    """`falloff_exclude` keeps excluded body parts (e.g. legs near a lower wing tip) static in the plate while
    removing them from bend()'s falloff distance map, so the wing tip rotates freely instead of shearing into a hook.
    Without `falloff_exclude`, the nearby leg drags the tip back (contrast case)."""
    base = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    d.rectangle([60, 24, 96, 56], fill=(90, 90, 90, 255))          # upper body / neck anchor
    d.rectangle([10, 40, 59, 54], fill=(220, 200, 140, 255))      # wing extending left
    no_leg = np.array(base)
    with_leg = no_leg.copy()
    with_leg[62:110, 12:34] = (70, 55, 45, 255)                   # leg directly below the wing tip
    fc_plain = {"master": 1, "order": "over", "falloff": 36,
                "protect": [[[60, 24], [96, 24], [96, 56], [60, 56]]],
                "wings": [{"poly": [[0, 20], [60, 20], [60, 58], [0, 58]], "hinge": [60, 47], "sign": 1,
                           "poses": [[0, 1.0], [10, 1.0], [20, 1.0], [10, 1.0]]}]}
    fc_ex = dict(fc_plain, falloff_exclude=[[[0, 58], [128, 58], [128, 128], [0, 128]]])
    frames_plain, _, _ = FC.compose_facing(with_leg, fc_plain, 4)
    frames_ex, plate_ex, covers_ex = FC.compose_facing(with_leg, fc_ex, 4)
    frames_ref, _, _ = FC.compose_facing(no_leg, fc_plain, 4)
    out = []
    if FC.plate_identical(frames_ex, plate_ex, covers_ex) != 1.0:
        out.append(f"falloff_exclude: plate not identical ({FC.plate_identical(frames_ex, plate_ex, covers_ex)})")
    # Leg pixels outside the wing sweep (bottom of leg) stay identical to master in every frame
    if not all(np.array_equal(fr[92:110, 12:34], with_leg[92:110, 12:34]) for fr in frames_ex):
        out.append("falloff_exclude: excluded leg pixels did not stay static in the plate")
    # Wing tip (x in 10..34) in frame 3: with falloff_exclude it must swing noticeably lower than plain,
    # and match the leg-free reference on the wing colour pixels
    wing_col = np.array([220, 200, 140])
    def tip_mean_y(fr):
        m = (fr[..., 3] > 128) & (np.abs(fr[..., :3].astype(int) - wing_col).max(-1) < 30)
        ys, xs = np.nonzero(m)
        sel = xs <= 34
        return float(ys[sel].mean()) if sel.any() else float("nan")
    y_plain, y_ex, y_ref = tip_mean_y(frames_plain[2]), tip_mean_y(frames_ex[2]), tip_mean_y(frames_ref[2])
    if not (y_ex > y_plain + 3.0):
        out.append(f"falloff_exclude did not free wing tip from leg: plain y={y_plain:.1f}, ex y={y_ex:.1f}, ref y={y_ref:.1f}")
    if abs(y_ex - y_ref) > 0.25:
        out.append(f"falloff_exclude tip differs from leg-free reference: ex y={y_ex:.2f}, ref y={y_ref:.2f}")
    # Also verify flyer_eye_checks.alias honours falloff_exclude (no crash, GREEN when area=True)
    src = t / "fex_src"
    src.mkdir(exist_ok=True)
    for k in range(1, 5):
        Image.fromarray(with_leg, "RGBA").save(src / f"{PREFIX}{k}_east.png")
    sq_wing = dict(fc_ex["wings"][0], poses=[[0, 1.0, 1.0], [10, 1.0, 0.3], [20, 1.0, 0.3], [10, 1.0, 1.0]])
    rc, txt = tool(t, {"set": "Ex", "prefix": PREFIX, "facings": {"east": dict(fc_ex, area=True, wings=[sq_wing])}},
                   "alias", "--src", str(src))
    if rc != 0 or "ALIAS   Ex: GREEN" not in txt:
        out.append(f"alias with falloff_exclude + area did not read GREEN (rc {rc}): {txt[-250:]}")
    return out


def main() -> int:
    fails = 0
    for test in (t_a_facing_without_area_bakes_as_before, t_a_squashed_pose_with_area_reads_every_row,
                 t_the_squash_row_honours_area, t_build_re_bakes_from_the_recorded_source,
                 t_the_baked_row_reads_the_shipped_frames, t_a_facing_it_cannot_read_is_unmeasured,
                 t_keep_pale_keeps_the_belly_in_the_plate, t_a_wing_layer_carrying_belly_is_red,
                 t_a_wing_source_turns_the_whole_wing, t_a_copy_wing_leaves_the_plate_whole,
                 t_falloff_exclude_frees_the_wing_from_excluded_body_parts):
        with tempfile.TemporaryDirectory() as d:
            errs = test(Path(d))
        print(("FAIL " if errs else "ok   ") + test.__name__ + "".join("\n     " + e for e in errs))
        fails += bool(errs)
    print(f"selftest_flyer_cutout_area: {'FAIL' if fails else 'PASS'} ({fails} failed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
