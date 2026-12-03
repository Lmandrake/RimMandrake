#!/usr/bin/env python3
"""selftest_facing_scale_lint.py — facing_scale_lint measures silhouettes, judges facings against the vanilla
calibration, picks rescale vs regenerate, and rescales about the feet keeping the canvas.

Part 1, synthetic sprites (no game files). Part 2, SANITY PROBES on real art when the game install is visible:
vanilla Muffalo passes the top-down model; the owner-flagged Anooba male (fixed 2026-10-15) passes the elevation model
and its pre-fix N/S (an east with 1.5x-tall S/N) fails it.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import facing_scale_lint as F  # noqa: E402

FAILS = []


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:400]}]"))
    if not cond:
        FAILS.append(msg)


def legged(w, h, canvas=200, legs=True):
    """A creature-ish block of w x h px standing on the canvas floor (two feet when legs)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y1 = (canvas - w) // 2, canvas - 10
    body_bottom = y1 - (h // 3 if legs else 0)
    d.rectangle([x0, y1 - h, x0 + w - 1, body_bottom], fill=(120, 80, 40, 255))
    if legs:
        d.rectangle([x0, body_bottom, x0 + 8, y1], fill=(120, 80, 40, 255))
        d.rectangle([x0 + w - 9, body_bottom, x0 + w - 1, y1], fill=(120, 80, 40, 255))
    return im


def main() -> int:
    cal = F.load_cal()
    from unittest.mock import patch

    base = {"texPath": "Beast/Base", "drawSize": [1.0, 1.0]}
    stale_base = dict(base, drawSize=[2.0, 2.0])
    patched = dict(base, texPath="Beast/Patched")
    deployed = {"Beast": {"mod": "Example", "graphics": [base]}}
    dumped = {"Beast": {"mod": "Example", "graphics": [stale_base, patched]}}
    with patch.object(F, "deployed_kinds", return_value=deployed), patch.object(F, "dump_kinds", return_value=dumped):
        graphics = F.roster({"Beast"})["Beast"]["graphics"]
    check(len(graphics) == 2 and base in graphics and patched in graphics,
          "roster keeps patch-only textures and prefers deployed data for shared paths", graphics)

    s = F.silhouette(legged(120, 60))
    check(abs(s["h"] - 60 / 200) < 0.01 and abs(s["w"] - 120 / 200) < 0.01, "silhouette measures bbox as canvas fraction", s)
    check(s["feet"] == 2, "two separate feet are counted", s["feet"])
    check(F.silhouette(legged(120, 60, legs=False))["feet"] == 1, "a legless blob has one run at the bottom")
    from PIL import Image
    check(F.silhouette(Image.new("RGBA", (8, 8))) is None, "an empty picture has no silhouette")

    # elevation: S and N 1.5x as tall as E -> both flagged, rescale (uniform) to ~1.0
    m = {"east": F.silhouette(legged(160, 60)), "south": F.silhouette(legged(90, 90)),
         "north": F.silhouette(legged(90, 90))}
    j = F.judge(m, cal, "elevation", "quadruped")
    check({f["facing"] for f in j["flags"]} == {"south", "north"}, "elevation: 1.5x-tall S and N are flagged", j)
    check({"south", "north"} <= j["fixes"].keys()
          and all(x["action"] == "rescale" and 0.6 < x["scale"] < 0.8 for x in j["fixes"].values()),
          "uniform oversize -> rescale down to the band's inter-quartile edge", j["fixes"])
    check(not F.judge({"east": m["east"], "south": F.silhouette(legged(90, 62)), "north": F.silhouette(legged(90, 61))},
                      cal, "elevation", "quadruped")["flags"], "elevation: equal heights pass")
    rear = {"east": F.silhouette(legged(180, 50)), "north": F.silhouette(legged(65, 52))}
    rear["north"]["feet"] = 1
    rear["north"]["ground"] = 0.93
    check(not F.judge(rear, cal, "elevation", "quadruped")["flags"],
          "annotated ground row selects the elevation model when a tail hides the feet signal")
    check(F.judge(rear, cal, "topdown", "quadruped")["flags"],
          "a ground row does not change the model for top-down art")
    # top-down model allows the same picture (vanilla's N/S stand taller by the foreshortened length)
    check(not F.judge(m, cal, "topdown", "quadruped")["flags"] or j["severity"] > F.judge(m, cal, "topdown", "quadruped")["severity"],
          "top-down model is more lenient than elevation for tall S/N")
    # both S and N too small -> shrink east instead of enlarging two facings
    small = {"east": F.silhouette(legged(160, 120)), "south": F.silhouette(legged(60, 60)),
             "north": F.silhouette(legged(60, 60))}
    js = F.judge(small, cal, "elevation", "quadruped")
    check("east" in js["fixes"] and js["fixes"]["east"]["scale"] < 1, "both S/N too small -> the fix shrinks east",
          js["fixes"])

    # rescale keeps canvas and the feet
    src = legged(90, 90)
    out = F.rescale(src, 0.5)
    a, b = F.silhouette(src), F.silhouette(out)
    check(out.size == src.size, "rescale keeps the canvas size")
    check(abs(a["y1"] - b["y1"]) <= 1 and abs(a["cx"] - b["cx"]) < 0.01, "rescale keeps the ground-contact point",
          (a, b))
    check(abs(b["h"] - a["h"] * 0.5) < 0.02, "rescale shrinks the silhouette by the factor", (a["h"], b["h"]))

    # seating: feet row = east's, centred (shift only), deliberate offset kept, rescale(east=) applies it
    from PIL import Image
    east = F.silhouette(legged(120, 90))                  # feet at canvas row 190 of 200
    low = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    low.paste(legged(60, 80).crop((0, 0, 200, 200)), (8, 5))   # 5 px low, 8 px (4%) right
    r, info = F.reseat(low, east)
    b = F.silhouette(r)
    check(abs(b["bottom"] - east["bottom"]) < 0.006 and abs(b["cx"] - 0.5) < 0.006, "reseat puts feet on east's row, centred", (b, east))
    check(F.silhouette(low)["area"] == b["area"], "reseat is shift-only (area unchanged)")
    off = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    off.paste(legged(40, 60), (50, 0))                    # 25% off-centre on purpose
    ro, io = F.reseat(off, east)
    check(io["kept_offset"] and io["dx"] == 0, "reseat keeps a deliberate >5% offset", io)
    # a picture whose top rows hold thin outline (1 opaque px per row, or soft edge alpha) is never clipped by a reseat
    # upward: the silhouette ignores those rows, the clamp must not (Bulwark north, 2026-12-02: 3 rows cut flat)
    import numpy as np
    tall = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    tall.paste(legged(60, 150), (0, 0))                   # silhouette top at row 30, feet at row 190
    for k, y in enumerate((27, 28, 29)):
        tall.putpixel((100 + k, y), (0, 0, 0, 255))      # one opaque px per row: below MIN_RUN, so not in the silhouette
    tall.putpixel((90, 26), (0, 0, 0, 60))              # soft edge alpha
    up, _ = F.reseat(tall, {"bottom": 0.80})            # asks 30 px up; only 26 rows are free
    a0, a1 = np.asarray(tall)[:, :, 3], np.asarray(up)[:, :, 3]
    check(int((a1 > 0).sum()) == int((a0 > 0).sum()) and int(a1.sum()) == int(a0.sum()),
          "reseat clips no visible pixel (thin top rows kept)", (int((a0 > 0).sum()), int((a1 > 0).sum())))
    rr = F.rescale(legged(90, 90), 0.5, east)
    check(abs(F.silhouette(rr)["bottom"] - east["bottom"]) < 0.006, "rescale(east=) seats the feet on east's row")
    # a picture standing high, enlarged and then seated lower: no row may be cut at the canvas top before the seat
    # moves it down (dessicated_nautilant north, 2026-12-03: its shell tip came out flat)
    from PIL import Image as _I
    hi_src = _I.new("RGBA", (200, 200), (0, 0, 0, 0))
    hi_src.paste(legged(80, 150), (0, -40), legged(80, 150))             # a body standing 40 px above the floor
    low_east = F.silhouette(legged(150, 60))                                # east stands on the floor (row 190)
    up = F.rescale(hi_src, 1.15, low_east)
    a0, a1 = F.silhouette(hi_src), F.silhouette(up)
    check(abs(a1["h"] - a0["h"] * 1.15) < 0.02 and abs(a1["bottom"] - low_east["bottom"]) < 0.006,
          "rescale(east=) enlarges a high-standing picture whole, then seats it (nothing cut at the top)",
          (a0["h"], a1["h"], a1["bottom"], low_east["bottom"]))
    # lint rule: FEET_TOL
    check(F.FEET_TOL == 0.03, "feet-row tolerance is 3% of the canvas")

    # calibration sanity
    q = cal["quantiles"]
    check(cal["n"] >= 100, "calibration covers >= 100 vanilla animals", cal["n"])
    check(q["d_south"]["p02.5"] < 1 < q["d_south"]["p97.5"], "vanilla depth-model band contains 1", q["d_south"])
    lo, hi = F.elevation_band(cal)
    check(0.8 < lo < 1 < hi < 1.25, "elevation band is a modest tolerance around 1", (lo, hi))

    # CALIBRATION (2026-10-16, ROSTER_FACINGS_SHRINK_FRONT_VIEWS_STAND_TALL): per-body-plan envelope bands
    check(cal.get("vanilla_flag_rate", 1) <= F.TARGET_FLAG_RATE,
          "calibration: vanilla flags <= 5% of itself (leave-one-out)", cal.get("vanilla_flag_rate"))
    check(cal["plans"]["quadruped"]["n"] >= 50 and cal["plans"]["flyer"]["n"] >= 15, "calibration: quadruped and flyer plans are populated")
    check(all(cal["plans"][p]["d_south"]["band"][0] < 1 < cal["plans"][p]["d_south"]["band"][1] for p in cal["plans"]),
          "calibration: every plan's south band contains the depth model's 1")
    import facing_body_plan as BP
    ft = lambda **k: dict({"legs": 0, "arms": 0, "wings": 0, "fins": 0, "insect": 0, "blobby": 0, "head": 1,  # noqa: E731
                           "shell": 0, "foot": 0, "claws": 0, "pads": 0}, **k)
    for name, feats, want in (("four paws", ft(legs=4, pads=4), "quadruped"), ("hooves", ft(legs=4, pads=4), "quadruped"),
                              ("claws no pads", ft(legs=4, claws=20), "lowslung"), ("shell", ft(legs=4, shell=2), "lowslung"),
                              ("2 legs 2 feet, no arms", ft(legs=2, foot=2), "flyer"), ("wings", ft(legs=2, wings=2), "flyer"),
                              ("2 legs and arms", ft(legs=2, arms=2), "biped"), ("no limbs, head", ft(), "serpent"),
                              ("no limbs, fins", ft(fins=4), "fish"), ("no limbs, tentacle", ft(blobby=3), "blob"),
                              ("six legs insect", ft(legs=6, insect=11), "insect"), ("legless larva", ft(insect=3), "serpent")):
        check(BP.plan_from_features(feats) == want, f"body plan: {name} -> {want}", BP.plan_from_features(feats))
    try:
        got = {k: BP.plan_of_kind(k)[0] for k in ("Cobra", "Iguana", "Chicken", "Horse", "Megascarab", "Tortoise")}
    except (OSError, KeyError, ImportError):
        got = None                                       # DefDump not visible on this machine
    if got:
        check(got == {"Cobra": "serpent", "Iguana": "lowslung", "Chicken": "flyer", "Horse": "quadruped",
                      "Megascarab": "insect", "Tortoise": "lowslung"}, "body plan: real vanilla races classify from their BodyDef", got)
    # the owner-approved Pyrelands rescales: OLD art (git 3791e139ea^) must flag, the new art must pass.
    # FireWasp left this set 2026-10-31: he purged that art and banned it.
    fx = HERE / "fixtures" / "facing_known_positives"
    for kind, base, plan in (("Anooba male", "Anooba_m", "quadruped"), ("Furnace beast", "FurnaceBeast_Giant", "quadruped")):
        res = {}
        for ver in ("old", "new"):
            mm = {f: F.measure_file(fx / ver / f"{base}_{f}.png") for f in ("east", "south", "north")}
            res[ver] = F.judge(mm, cal, "elevation", plan)
        check(bool(res["old"]["flags"]) and not res["new"]["flags"],
              f"known positive: {kind} flags on its old art and passes on the new", (res["old"]["ratios"], res["new"]["flags"]))

    # part 2: real art
    if F.GAME_DATA.is_dir():
        vf = F.vanilla_faces("Muffalo")
        if len(vf) == 3:
            mv = {f: F.measure_file(p) for f, p in vf.items()}
            check(not F.judge(mv, cal, "topdown", "quadruped")["flags"], "SANITY: vanilla Muffalo passes", F.judge(mv, cal)["ratios"])
        else:
            check(False, "SANITY: vanilla Muffalo textures are visible to the probe", vf)
        repo = HERE.parents[3]
        base = repo / "src/RimStarWars/SWBestiary/Textures/RimStarWars/SWBestiary/Anooba/Anooba_m_"
        if (base.parent / "Anooba_m_east.png").is_file():
            ma = {f: F.measure_file(f"{base}{f}.png") for f in ("east", "south", "north")}
            ja = F.judge(ma, cal, "elevation", "quadruped")
            check(not ja["flags"], "SANITY: the fixed Anooba male passes the elevation model", ja["ratios"])
            pre = {"east": ma["east"], **{f: dict(ma[f], h=ma[f]["h"] * 1.55) for f in ("south", "north")}}
            check(len(F.judge(pre, cal, "elevation", "quadruped")["flags"]) == 2, "SANITY: its pre-fix proportions (1.55x) fail")
    q = {k: {"p02.5": 0.8, "p25": 0.95, "p75": 1.05, "p97.5": 1.2, "band": [0.8, 1.2]} for k in ("d_south", "d_north")}
    q.update({k: {"band": [0.3, 1.1]} for k in ("w_south", "w_north")})
    r = {"d_south": 1.1, "w_south": 0.6, "d_north": 1.3, "w_north": 0.6}
    refused = {"north": {"action": "regenerate"}}
    jf = F.common_factor(r, q, {}, [], refused)
    check(jf and jf["south"]["scale"] == jf["north"]["scale"] < 1 and 0.8 <= r["d_north"] * jf["north"]["scale"] <= 1.2,
          "common factor: one S+N shrink lands both heights in band", jf)
    check(F.common_factor(dict(r, d_north=2.2), q, {}, [], refused) is None, "common factor: heights too far apart refuse")
    check(F.common_factor(dict(r, d_south=3.0, d_north=3.0), q, {}, [], refused) is None,
          "common factor: never below the MIN_SHRINK floor", F.MIN_SHRINK)
    check(F.common_factor(r, q, {}, [], {"north": {"action": "rescale"}}) is None, "common factor: only where a rescale was refused")
    ok, bad = {"def": "D", "slot": "s", "view": "elevation", "verdict": "ok", "texPath": "a", "severity": 0}, None
    bad = dict(ok, verdict="FLAG", texPath="b")
    donor = dict(bad, view="topdown", texPath="c")
    check([x["texPath"] for x in F.gate([ok, bad, donor], {})[0]] == ["b"], "gate: our FLAG is open, donor art is not ours")
    check(F.gate([ok, bad], {"b": "why"})[0] == [], "gate: a waived row is closed")
    check(F.gate([ok], {"b": "why"})[1] == ["b"], "gate: a waiver that no longer flags is stale")
    # N:S out of band while both heights sit in band (a top-down north over a ground-camera south): the taller view
    # is redrawn, never "rescaled x1.0", and the common S+N factor (which keeps N:S) does not paper over it
    vh = {"d_south": 1.11, "d_north": 1.12, "ns": 2.42, "nsw": 1.0, "w_south": 0.5, "w_north": 0.5}   # RM_Vhakk, 2026-11-01
    real_ratios = F.ratios
    F.ratios = lambda m, coef: dict(vh)                    # noqa: E731  (the judge's own measuring is tested above)
    try:
        mm = {f: dict(F.silhouette(legged(120, 60)), feet=2) for f in ("east", "south", "north")}
        jn = F.judge(mm, cal, "topdown", "quadruped")
    finally:
        F.ratios = real_ratios
    nsf = [x for x in jn["flags"] if x["key"] == "ns"]
    check(nsf and nsf[0]["facing"] == "north" and jn["fixes"].get("north", {}).get("action") == "regenerate"
          and "south" not in jn["fixes"], "ns flag: the taller view is redrawn, no common factor", jn)
    # joint seat (gen 3): a near-full-canvas north cannot rise to a high-standing east -> the shared row drops to
    # the lowest one every facing reaches; when east already stands low enough, east's own row is kept
    hi_east = {"bottom": 0.70, "H": 200, "y1": 139}
    row = {"silhouette": {"east": hi_east, "north": {"h": 0.97}, "south": {"h": 0.5}},
           "fixes": {"north": {"action": "reseat", "scale": 1.0}, "south": {"action": "rescale", "scale": 0.5}}}
    check(abs(F.seat_row(row) - 0.97) < 1e-9, "seat_row: a too-tall north drags the shared row down", F.seat_row(row))
    row["silhouette"]["north"]["h"] = 0.4
    check(F.seat_row(row) == 0.70, "seat_row: east's own row when every facing can reach it", F.seat_row(row))
    # a faint top (alpha under the silhouette's threshold: a crown, a fringe) needs room too: budgeted on the
    # silhouette alone, the enlarged north was clamped 3 px under the shared row (FalumpasetE north, 2026-12-03)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        fr = legged(80, 120)                                                  # body rows 70..190
        from PIL import ImageDraw as _D
        _D.Draw(fr).rectangle([70, 30, 129, 69], fill=(120, 80, 40, 60))   # 40 faint rows above the body
        fp = Path(td) / "x_north.png"
        fr.save(fp)
        e190 = F.silhouette(legged(150, 60))
        row = {"silhouette": {"east": e190, "north": F.silhouette(fr)}, "files": {"north": str(fp)},
               "fixes": {"north": {"action": "rescale", "scale": 1.21}}}
        t = F.seat_row(row)
        scaled = F.rescale(fr, 1.21, {"bottom": t})
        seated = F.silhouette(scaled)
        reach = (191 - 30) * 1.21 / 200                                      # faint top to feet, enlarged
        check(t >= reach - 1e-9 and abs(seated["bottom"] - t) < 0.006, "seat_row: a faint top's room is budgeted, "
              "so the enlarged north stands whole on the shared row", (t, reach, seated["bottom"]))
        crown_top = round((t - reach) * scaled.height)
        crown_alpha = scaled.getpixel((scaled.width // 2, crown_top + 5))[3]
        check(50 <= crown_alpha <= 70, "rescale: the faint crown survives near its expected top", crown_alpha)
        # an invisible halo (alpha 4) is no room to budget and no pixel to save: it must not move the shared row or
        # the seat (FaaVariant north and east, 2026-12-03: a halo dragged S/N 12 px under an east that could not follow)
        halo = legged(80, 120)
        _D.Draw(halo).rectangle([20, 2, 179, 69], fill=(120, 80, 40, 4))
        hp = Path(td) / "h_north.png"
        halo.save(hp)
        row_h = {"silhouette": {"east": e190, "north": F.silhouette(halo)}, "files": {"north": str(hp)},
                 "fixes": {"north": {"action": "rescale", "scale": 1.21}}}
        th = F.seat_row(row_h)
        sh = F.silhouette(F.rescale(halo, 1.21, {"bottom": th}))
        check(th == e190["bottom"] and abs(sh["bottom"] - th) < 0.006, "seat_row and rescale: an invisible halo "
              "neither drops the shared row nor stands the facing low", (th, e190["bottom"], sh["bottom"]))
    tall = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    tall.paste(legged(60, 190), (0, -5))                 # spans rows 0..190: cannot rise to 0.70
    rt = F.silhouette(F.reseat(tall, {"bottom": 0.97})[0])
    check(abs(rt["bottom"] - 0.97) < 0.006, "reseat seats a tall picture on the dropped row", rt)
    # ground rows: a front view whose lowest pixels are feelers dangling toward the camera is seated on its rigid
    # body's ground row (annotation bound to the file's sha256); no annotation, or a changed file, falls back to the
    # silhouette bottom
    import hashlib, json, tempfile
    from PIL import Image, ImageDraw
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        east_png = td / "Beast_east.png"
        legged(120, 90).save(east_png)                      # claws end on row 189 (bottom 190/200 = 0.95)

        def front(dy):                                       # same beast, claws on row 189+dy, a feeler 20 px lower
            im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rectangle([60, 60 + dy, 139, 189 + dy], fill=(120, 80, 40, 255))
            d.rectangle([98, 150 + dy, 101, 189 + dy + 20], fill=(200, 120, 120, 255))      # the feeler
            return im
        south_png, north_png = td / "Beast_south.png", td / "Beast_north.png"
        legged(120, 90).save(north_png)
        gpath = td / "ground.json"
        real_g = F.GROUND
        F.GROUND = gpath
        try:
            gpath.write_text("{}")
            files = {"east": str(east_png), "south": str(south_png), "north": str(north_png)}
            front(0).save(south_png)                         # claws on east's row, feeler 20 px below
            t1 = F.truth(files, "elevation", None)
            check("south" in t1["feet_off"], "ground rows: unannotated, the feeler tip counts as the feet row (offset seen)", t1["feet_off"])
            sha = hashlib.sha256(south_png.read_bytes()).hexdigest()
            gpath.write_text(json.dumps({"Beast_south.png": {"sha256": sha, "ground_row": 189, "why": "claws"}}))
            t2 = F.truth(files, "elevation", None)
            check(not t2["feet_off"], "ground rows: an annotated rigid-body row replaces the feeler tip", t2["feet_off"])
            front(-5).save(south_png)                        # a changed file: the annotation no longer applies (feeler to the canvas edge)
            t3 = F.truth(files, "elevation", None)
            check("south" in t3["feet_off"], "ground rows: a file whose sha256 changed ignores the annotation", t3["feet_off"])
            front(-30).save(south_png)                       # claws 30 px above east's row: moved too far, annotation true
            sha = hashlib.sha256(south_png.read_bytes()).hexdigest()
            gpath.write_text(json.dumps({"Beast_south.png": {"sha256": sha, "ground_row": 159, "why": "claws"}}))
            t4 = F.truth(files, "elevation", None)
            check("south" in t4["feet_off"],
                  "ground rows: an annotated picture whose claws stand off east's row stays flagged (planted fault)", t4["feet_off"])
            # height: a tail lying back toward the camera hangs below the rigid body; with the body's ground row
            # recorded, the creature's height is top to ground row, not top to tail tip (Harvester north, 2026-12-02)
            def tailed(body_h, tail):                        # 200x300 canvas: body standing on row 189, a tail strip below
                im = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.rectangle([60, 190 - body_h, 139, 189], fill=(120, 80, 40, 255))
                if tail:
                    d.rectangle([94, 150, 105, 189 + tail], fill=(90, 60, 30, 255))
                return im
            files2 = {"east": str(td / "Tail_east.png"), "south": str(td / "Tail_south.png"),
                      "north": str(td / "Tail_north.png")}
            tailed(90, 0).save(files2["east"])
            tailed(90, 0).save(files2["south"])

            def annotate(png, row):
                sha2 = hashlib.sha256(Path(png).read_bytes()).hexdigest()
                gpath.write_text(json.dumps({"Tail_north.png": {"sha256": sha2, "ground_row": row, "why": "tail"}}))
            tailed(90, 0).save(files2["north"])
            check(F.truth(files2, "elevation", None)["verdict"] == "ok", "ground rows: an untailed north of east's height passes")
            tailed(90, 6).save(files2["north"])                # a 6 px tail: the silhouette bottom stays inside FEET_TOL
            gpath.write_text("{}")
            t5 = F.truth(files2, "elevation", None)
            check(t5["verdict"] == "ok", "ground rows: a short unannotated tail passes as it always did", t5["flags"])
            tailed(90, 60).save(files2["north"])
            annotate(files2["north"], 189)
            t6 = F.truth(files2, "elevation", None)
            check(t6["verdict"] == "ok", "ground rows: an annotated tail toward the camera is not read as height", t6["flags"])
            tailed(150, 60).save(files2["north"])              # the body itself 1.67x east's height: a real size fault
            annotate(files2["north"], 189)
            t7 = F.truth(files2, "elevation", None)
            check(any(x["key"] in ("d_north", "ns") for x in t7["flags"]),
                  "ground rows: an annotated north whose body is too tall stays flagged (planted fault)", t7["flags"])
        finally:
            F.GROUND = real_g

    # N:S WIDTH: a back view drawn much narrower than the front shrinks the creature when it turns away, even when both
    # heights sit in band (RM_Brathek north, 2026-12-02: N:S width 0.74, heights ok, the lint read ok; the owner saw it)
    nsw_lo, nsw_hi = cal["quantiles"]["nsw"]["min"], cal["quantiles"]["nsw"]["max"]
    east_b = F.silhouette(legged(170, 60))
    wide = {"east": east_b, "south": F.silhouette(legged(100, 62)), "north": F.silhouette(legged(100, 62))}
    check(not F.judge(wide, cal, "elevation", "quadruped")["flags"], "N:S width: equal widths pass")
    narrow = dict(wide, north=F.silhouette(legged(round(100 * (nsw_lo - 0.08)), 62)))
    jn = F.judge(narrow, cal, "elevation", "quadruped")
    check([(x["facing"], x["key"]) for x in jn["flags"]] == [("north", "nsw")],
          "N:S width: a north narrower than vanilla's narrowest is flagged on the north", jn["flags"])
    fx = jn["fixes"].get("north", {})
    check(fx.get("action") == "regenerate" and "height" in fx.get("why", ""),
          "N:S width: a narrow north of full height is a different drawing (widening would make it too tall)", fx)
    k = nsw_lo - 0.08                      # the whole north drawn smaller (the Brathek case): a pure scale problem
    small_n = dict(wide, north=F.silhouette(legged(round(100 * k), round(62 * k))))
    fs = F.judge(small_n, cal, "elevation", "quadruped")["fixes"].get("north", {})
    check(fs.get("action") == "rescale" and fs.get("scale", 0) > 1, "N:S width: a uniformly small north is enlarged", fs)
    broad = dict(wide, north=F.silhouette(legged(round(100 * (nsw_hi + 0.08)), 62)))
    jb = F.judge(broad, cal, "elevation", "quadruped")
    check([(x["facing"], x["key"]) for x in jb["flags"]] == [("south", "nsw")],
          "N:S width: a north wider than vanilla's widest flags the narrower south", jb["flags"])
    jm = F.judge(dict(narrow, south=dict(narrow["south"], feet=1)), cal, "elevation", "quadruped")   # south: top-down
    check(jm["views"]["south"] != jm["views"]["north"] and not any(x["key"] == "nsw" for x in jm["flags"]),
          "N:S width: not compared when S and N are drawn from different views", jm)
    # a rescale offered for a N:S width flag must clear it: the shared S+N factor (common_factor) keeps N:S width by
    # construction, so it never may stand in for a refused widen (RM_Doss and 48 more repo rows, 2026-12-03).
    # Swept: north width 40..76 px, north and south heights 50..77 px on one 170 x 60 px east.
    swept, left = 0, []
    for nw in range(40, 80, 4):
        for nh in range(50, 80, 3):
            for sh in range(50, 80, 3):
                m = {"east": east_b, "south": F.silhouette(legged(100, sh)), "north": F.silhouette(legged(nw, nh))}
                j = F.judge(m, cal, "elevation", "quadruped")
                fx = j["fixes"]
                if not any(x["key"] == "nsw" for x in j["flags"]) or \
                        any(fx.get(f, {}).get("action") == "regenerate" for f in ("south", "north")):
                    continue
                swept += 1
                after = j["ratios"]["nsw"] * fx.get("north", {}).get("scale", 1.0) / fx.get("south", {}).get("scale", 1.0)
                if not nsw_lo <= after <= nsw_hi:
                    left.append((nw, nh, sh, round(after, 3), fx))
    check(swept > 0 and not left, f"N:S width: every rescale offered for a N:S width flag clears it ({swept} swept)",
          f"{len(left)} leave it outside {nsw_lo:.2f}-{nsw_hi:.2f}, e.g. {left[:1]}")
    # real art: the Brathek north before the 2026-12-02 enlargement flags, the installed one passes
    import subprocess
    import tempfile
    repo = HERE.parents[3]
    rel = "src/RimMandrake/FeverWood/Textures/Things/Pawn/Animal/RM_Brathek/RM_Brathek_"
    old = subprocess.run(["git", "-C", str(repo), "show", f"e9c3de072be:{rel}north.png"], capture_output=True, timeout=120)
    if old.returncode == 0 and (repo / f"{rel}east.png").is_file() and (repo / f"{rel}east.png").stat().st_size > 0:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "RM_Brathek_north.png"
            p.write_bytes(old.stdout)
            files = {f: str(repo / f"{rel}{f}.png") for f in ("east", "south")}
            t_old = F.truth(dict(files, north=str(p)), "elevation", "serpent")
            t_new = F.truth(dict(files, north=str(repo / f"{rel}north.png")), "elevation", "serpent")
        check(any(x["key"] == "nsw" and x["facing"] == "north" for x in t_old["flags"]),
              "SANITY: the Brathek north before its enlargement (N:S width 0.74) flags", t_old)
        check(t_new["verdict"] == "ok", "SANITY: the enlarged Brathek north passes", t_new)
    else:
        print("SKIP Brathek probe: git object or media not in this clone (slim clone; not a pass)")
    print(f"\n{'FAIL' if FAILS else 'OK'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
