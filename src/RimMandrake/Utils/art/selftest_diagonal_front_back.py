#!/usr/bin/env python3
"""selftest_diagonal_front_back.py: offline checks of diagonal_front_back.py on synthetic sprites (no image model).

Item RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL. Checks: the guides turn the head toward the
viewer for south and away for north; a long low side view takes the shallow angle; the prompts ask for the face (south)
and no face (north) and forbid the cross-section; draw sends [kept side, guide] to the image tool; fit takes the largest
scale the lint passes, keeps the side view's bottom row, and says NO_SCALE_PASSES when none passes.
"""
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import diagonal_front_back as D  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"  got: {detail}"))
    if not cond:
        FAILS.append(name)


def side(path: Path, w: int, h: int, canvas: int = 256) -> Path:
    """A grey body w x h px with a red head at its right end, bottom at row 200."""
    im = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    x0 = (canvas - w) // 2
    dr.ellipse((x0, 200 - h, x0 + w, 200), fill=(120, 120, 120, 255))
    dr.ellipse((x0 + w - h, 200 - h, x0 + w, 200), fill=(220, 20, 20, 255))
    im.save(path)
    return path


def red_centroid(im: Image.Image):
    px = [(x, y) for y in range(im.height) for x in range(im.width)
          if (lambda p: p[3] > 128 and p[0] > 180 and p[1] < 80)(im.getpixel((x, y)))]
    return (sum(p[0] for p in px) / len(px), sum(p[1] for p in px) / len(px)) if px else None


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        long_low = side(t / "LongLow_east.png", 200, 50)
        compact = side(t / "Compact_east.png", 120, 80)

        check("a long low side view takes the shallow angle", D.default_deg(long_low) == D.DEG_SHALLOW,
              (D.side_aspect(long_low), D.default_deg(long_low)))
        check("a compact side view takes the steep angle", D.default_deg(compact) == D.DEG_STEEP,
              (D.side_aspect(compact), D.default_deg(compact)))

        g = D.guides(compact, t / "g", 30)
        c = D.GUIDE_PX / 2
        hs = red_centroid(Image.open(g["guides"]["south"]))
        hn = red_centroid(Image.open(g["guides"]["north"]))
        check("south guide: the head swings down and right, toward the viewer", hs and hs[0] > c and hs[1] > c, hs)
        check("north guide: the head swings up and right, away from the viewer", hn and hn[0] > c and hn[1] < c, hn)

        # a side picture drawn on a slant (Iliss: head up-right about 35 deg) is levelled first, so the two guides are
        # mirror images of one steepness (else south comes out level, north steep, and the lint's north/south width
        # and height ratios fail at every scale: Iliss and swimming Blarth r1, 2026-12-03)
        slant = Image.open(side(t / "Mid_east.png", 180, 70)).rotate(35, resample=Image.BICUBIC)
        slant.save(t / "Slant_east.png")
        check("the body axis of a slanted side picture is read", abs(D.axis_deg(slant) - 35) <= 4, D.axis_deg(slant))
        gsl = D.guides(t / "Slant_east.png", t / "gsl", 30)
        bs = D.solid_box(Image.open(gsl["guides"]["south"]))
        bn = D.solid_box(Image.open(gsl["guides"]["north"]))
        ws, hs2, wn, hn2 = bs[2] - bs[0], bs[3] - bs[1], bn[2] - bn[0], bn[3] - bn[1]
        check("a slanted side picture gives south and north guides of one steepness",
              0.9 <= ws / wn <= 1.1 and 0.9 <= hs2 / hn2 <= 1.1, (ws, hs2, wn, hn2))
        check("a round body is not levelled", D.axis_deg(Image.open(side(t / "Round_east.png", 90, 80))) == 0.0)

        ps, pn = D.prompt("south", "Testfish", "A grey body."), D.prompt("north", "Testfish", "A grey body.")
        check("south prompt asks for the face toward the viewer", "face turned toward" in ps and "IN FRONT" in ps, ps)
        check("north prompt forbids a face", "NO eye, NO face" in pn and "BEHIND" in pn, pn)
        check("both prompts forbid the cross-section", "Do NOT draw a head-on" in ps and "Do NOT draw a tail-on" in pn)
        check("a low animal gets the shallow wording", "SHALLOW" in D.prompt("north", "X", "Y", low=True)
              and "SHALLOW" not in pn)

        calls = []

        class R:
            returncode, stderr = 0, ""

        def fake(cmd, **kw):
            calls.append(cmd)
            Path(cmd[cmd.index("--out") + 1]).write_bytes(b"png")
            return R()

        res = D.draw(compact, t / "d", "Testfish", "A grey body.", runner=fake)
        imgs = [c2[i + 1] for c2 in calls for i, a in enumerate(c2) if a == "--image"]
        check("draw sends the kept side and its guide for each view", len(calls) == 2 and imgs[0] == str(compact)
              and imgs[1].endswith("guide_south.png") and imgs[3].endswith("guide_north.png"), imgs)
        check("draw records each view", all(v["ok"] for v in res["views"].values())
              and (t / "d/r1/draw_north.json").is_file(), res["views"])

        # fit against a fake lint: ok while each view's visible height is at most 1.2x the side view's
        e = Image.open(compact)
        eh = D.solid_box(e)[3] - D.solid_box(e)[1]

        def truth(files, view, plan):
            for f in ("south", "north"):
                b = D.solid_box(Image.open(files[f]).convert("RGBA"))
                if b[3] - b[1] > 1.2 * eh:
                    return {"verdict": "FLAG", "severity": 1}
            return {"verdict": "ok", "severity": 0}

        rs = D.guide(compact, "south", 30, 512)
        rn = D.guide(compact, "north", 30, 512)
        rs.save(t / "raw_s.png")
        rn.save(t / "raw_n.png")
        rec = D.fit(compact, t / "raw_s.png", t / "raw_n.png", t / "fit", truth=truth)
        check("fit passes the lint", rec["verdict"] == "ok", rec)
        if rec["verdict"] == "ok":
            s = Image.open(rec["files"]["south"]).convert("RGBA")
            sb = D.solid_box(s)
            check("fit keeps the side view's bottom row", abs(sb[3] - D.solid_box(e)[3]) <= 1, (sb, D.solid_box(e)))
            check("fit takes the largest passing scale (height within 3 px under the bound)",
                  1.2 * eh - 3 <= sb[3] - sb[1] <= 1.2 * eh, (sb[3] - sb[1], eh))
            check("fit writes fit.json", json.loads((t / "fit/fit.json").read_text())["verdict"] == "ok")
        never = D.fit(compact, t / "raw_s.png", t / "raw_n.png", t / "fit2",
                      truth=lambda *a: {"verdict": "FLAG", "severity": 1})
        check("fit says NO_SCALE_PASSES when no scale passes", never["verdict"] == "NO_SCALE_PASSES", never)
        high_east, tall_raw = t / "High_east.png", t / "tall.png"
        high = Image.new("RGBA", (100, 100))
        ImageDraw.Draw(high).rectangle((25, 30, 74, 59), fill=(100, 120, 140, 255))
        high.save(high_east)
        tall = Image.new("RGBA", (20, 100), (100, 120, 140, 255))
        tall.save(tall_raw)
        fitted = D.fit(high_east, tall_raw, tall_raw, t / "fit_high",
                       truth=lambda *a: {"verdict": "ok"})
        boxes = [D.solid_box(Image.open(fitted["files"][f])) for f in ("south", "north")]
        check("fit keeps tall redraws above the east bottom row, clear of the canvas top edge",
              all(box[3] == 60 and box[1] >= 1 for box in boxes), boxes)
        import facing_regen as FR
        old_north = t / "old_north.png"
        high.save(old_north)
        regenerated = FR.conform(
            {"files": {"north": str(old_north)}, "silhouette": {
                "east": {"h": 0.98, "bottom": 0.99}, "north": {"cx": 0.5}}},
            "north", t / "regen", raw=tall_raw)
        box = D.solid_box(Image.open(regenerated))
        check("conform fits the whole tall redraw above the east feet",
              box == (40, 1, 60, 99), box)
        check("facing_regen advises the diagonal method for a long low side view",
              "diagonal_front_back.py" in FR.long_body_hint({"files": {"east": str(long_low)}}))
        check("facing_regen advises it for a fish plan", "plan fish" in FR.long_body_hint(
            {"plan": "fish", "files": {"east": str(compact)}}))
        check("facing_regen gives no advice for a compact walker", FR.long_body_hint({"files": {"east": str(compact)}}) == "")
    print(("FAIL: %d failure(s)" % len(FAILS)) if FAILS else "PASS: selftest_diagonal_front_back")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
