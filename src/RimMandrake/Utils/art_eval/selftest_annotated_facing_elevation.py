#!/usr/bin/env python3
"""Check the reviewed Karrask rear through installed and staged facing truth."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import runner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "art"))
import facing_scale_lint as F  # noqa: E402

ROOT = F.REPO
REVIEW = ROOT / "infrastructure/state/delegated/2026-12-02/RM_Karrask__faces__r2.json"
KARRASK = Path("src/RimMandrake/Stillsand/Textures/Things/Pawn/Animal/RM_Karrask")


def sprite(name):
    relative = KARRASK / name
    path = ROOT / relative
    if path.is_file():
        return path.read_bytes()
    # Sparse bench clones omit PNGs from disk.
    return subprocess.check_output(["git", "show", f"HEAD:{relative.as_posix()}"], cwd=ROOT)


def staged_truth(review, files, texpath, **staged):
    context = review["facing_truth"]
    spec = {
        "subject": review["subject"],
        "template": "creature",
        "target_texpath": texpath,
        "images": dict(files, **staged),
    }
    with patch.object(runner, "facing_context",
                      return_value=(context["view"], context["plan"], "Karrask rear review")):
        return runner.facing_truth(spec)


def t_reviewed_rear_uses_claw_row(review, files):
    north = files["north"]
    sha = hashlib.sha256(north.read_bytes()).hexdigest()
    assert any(v["facing"] == "north" and v["verdict"] == "KEEP" for v in review["verdicts"]), review
    assert sha == review["source_sha256"]["north"] == review["image_sha256"]["north.png"], sha
    assert hashlib.sha256(files["south"].read_bytes()).hexdigest() == review["source_sha256"]["south"]
    context = review["facing_truth"]
    assert (context["view"], context["plan"], context["verdict"]) == ("elevation", "quadruped", "ok"), context
    rear = F.measure_file(north)
    assert F.ground_row_of(north) == 239, rear
    assert (rear["H"], rear["y1"], rear["feet"]) == (256, 251, 1), rear
    east = F.measure_file(files["east"])
    assert east["feet"] >= 2, east
    result = F.truth(files, "elevation", "quadruped")
    assert result["verdict"] == "ok" and not result["feet_off"], result
    grounded_ratio = (240 - rear["y0"]) / (256 * east["h"])
    assert result["ratios"]["d_north"] == round(grounded_ratio, 3), result
    overhead = F.truth(files, "topdown", "quadruped")
    assert any(f["facing"] == "north" and f["key"] == "d_north" for f in overhead["flags"]), overhead
    print(f"PASS reviewed-rear-uses-claw-row: Karrask claws 239, tail {rear['y1']}, "
          f"feet signal {rear['feet']}, north/east elevation height {grounded_ratio:.3f}", flush=True)
    return result


def t_staged_rear_uses_claw_row(review, files, north, installed):
    north.write_bytes(files["north"].read_bytes())
    result = staged_truth(review, files, review["facing_truth"]["texpath"], north=north)
    assert result["verdict"] == "ok" and not result["feet_off"], result
    assert result["ratios"]["d_north"] == installed["ratios"]["d_north"], result
    print("PASS staged-rear-uses-claw-row")


def t_stale_or_unrelated_row_is_ignored(review, files, north):
    # Changing PNG bytes leaves the row stale even when the pixels still decode.
    payload = files["north"].read_bytes()
    for texpath, png in (("Other/Other", payload), (review["facing_truth"]["texpath"], payload + b"changed")):
        north.write_bytes(png)
        result = staged_truth(review, files, texpath, north=north)
        assert result["verdict"] == "FLAG" and result["feet_off"].get("north", 0) > F.FEET_TOL, result
        assert any(f["facing"] == "north" and f["key"] == "d_north" for f in result["flags"]), result
    print("PASS stale-or-unrelated-row-is-ignored")


def t_unrelated_facing_ignores_claw_row(review, files, south):
    south.write_bytes(files["north"].read_bytes())
    result = staged_truth(review, files, review["facing_truth"]["texpath"], south=south)
    assert result["feet_off"].get("south", 0) > F.FEET_TOL, result
    print("PASS unrelated-facing-ignores-claw-row")



def t_verified_swimmer_camera_uses_elevation():
    """No feet are visible on a swimming body; a reviewed camera is still elevation."""
    from PIL import Image, ImageDraw
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        files = {}
        for face, box in (("east", (12, 150, 244, 210)),
                          ("south", (72, 150, 184, 210)),
                          ("north", (72, 150, 184, 210))):
            im = Image.new("RGBA", (256, 256))
            ImageDraw.Draw(im).ellipse(box, fill=(120, 100, 70, 255))
            files[face] = folder / (face + ".png")
            im.save(files[face])
        target = "Things/TestSwimmer"
        table = folder / "annotations.json"
        annotations = {target + "_" + f + ".png": {
            "sha256": hashlib.sha256(files[f].read_bytes()).hexdigest(),
            "camera": "elevation", "why": "reviewed ground-camera swimmer; rigid base is occluded"
        } for f in ("south", "north")}
        with patch.object(F, "GROUND", folder / "absent.json"):
            before = F.truth(files, "elevation", "quadruped", texpath=target)
        assert before["verdict"] == "FLAG", before
        # Identical PNGs isolate the facing as the only difference between the two lookups.
        south_key = target + "_south.png"
        assert annotations[south_key]["sha256"] == annotations[target + "_north.png"]["sha256"]
        table.write_text(json.dumps({south_key: annotations[south_key]}))
        with patch.object(F, "GROUND", table):
            south_only = F.truth(files, "elevation", "quadruped", texpath=target)
        flags = {(flag["facing"], flag["key"]) for flag in south_only["flags"]}
        assert ("north", "d_north") in flags, south_only
        assert ("south", "d_south") not in flags, south_only
        table.write_text(json.dumps(annotations))
        with patch.object(F, "GROUND", table):
            annotated = F.truth(files, "elevation", "quadruped", texpath=target)
            assert annotated["verdict"] == "ok", annotated
            assert F.ground_row_of(files["north"], texture_file=target + "_north.png") is None
            overhead = F.truth(files, "topdown", "quadruped", texpath=target)
            assert overhead["verdict"] == "FLAG", overhead
            unrelated = F.truth(files, "elevation", "quadruped", texpath="Other/Swimmer")
            assert unrelated["verdict"] == "FLAG", unrelated
            files["north"].write_bytes(files["north"].read_bytes() + b"changed")
            stale = F.truth(files, "elevation", "quadruped", texpath=target)
            assert any(v["facing"] == "north" and v["key"] == "d_north" for v in stale["flags"]), stale
        print("PASS verified-swimmer-camera-uses-elevation: stale, other target, and explicit overhead still flag")


def main():
    t_verified_swimmer_camera_uses_elevation()
    review = json.loads(REVIEW.read_text())
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        installed = folder / "RM_Karrask"
        installed.mkdir()
        files = {}
        for facing, suffix in (("east", ""), ("south", "_south"), ("north", "_north")):
            name = f"RM_Karrask{suffix}.png"
            path = installed / name
            path.write_bytes(sprite(name))
            files[facing] = path
        baseline = t_reviewed_rear_uses_claw_row(review, files)
        t_staged_rear_uses_claw_row(review, files, folder / "north.png", baseline)
        t_stale_or_unrelated_row_is_ignored(review, files, folder / "north.png")
        t_unrelated_facing_ignores_claw_row(review, files, folder / "south.png")


if __name__ == "__main__":
    main()
