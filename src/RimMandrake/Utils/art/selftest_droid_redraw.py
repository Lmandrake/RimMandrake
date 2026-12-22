#!/usr/bin/env python3
"""Selftest of droid_redraw.py: which droids are owed, how each is painted, the size of a set, and what a redrawn droid's race
def becomes. Offline, no queue, no model. Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import droid_redraw as R  # noqa: E402
import people_art_rounds as P  # noqa: E402
import people_gear_feed as F  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def block(x0, y0, x1, y1, n=512):
    im = np.zeros((n, n, 4), np.float32)
    im[y0:y1, x0:x1] = (0.7, 0.7, 0.7, 1)
    return im


def main() -> int:
    spec = importlib.util.spec_from_file_location("gen_droidworks_defs", R.GENERATOR)
    G = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(G)
    every = {s["slot"]: s for s in R.sets()}
    left = {R.slot_of(t) for t in R.REFUSED}
    check("every droid with a donor's picture has words", not set(R.undescribed()) - left, R.undescribed())
    check("and every droid that has words is a set some race shows", not set(R.TEXT) - {s["tex"] for s in every.values()},
          set(R.TEXT) - {s["tex"] for s in every.values()})
    check("slots are unique, and an HK of one mod is not the HK of the other", len(every) == len(R.sets()) and {"kotor_HK", "or_HK"} <= set(every))
    mixed = [s["slot"] for s in every.values() if s["tex"] in R.TEXT and (len(s["colours"]) == 1 and not R.painted_colour(s)
                                                                          or len(set(s["colours"]) - {R.WHITE}) > 1 and R.painted_colour(s))]
    check("a droid of one colour has colour words, a picture that several colours tint has none", not mixed, mixed)
    check("only a picture that several colours share is grey", R.painted_colour(every["jds_B1_Battle_Droids"])
          and not R.painted_colour(every["kotor_HK"]) and not R.painted_colour(every["or_Protocol"]))
    bad = [s for t, (slug, *_) in R.TEXT.items() if slug and not (R.CANON / slug / "description.md").is_file() for s in [t]]
    check("every canon folder named exists", not bad, bad)
    check("a droid the image service refused to draw is never asked for again, and the feeder names it", R.REFUSED
          and not R.REFUSED & {s["tex"] for s in R.owed()} and {every["or_Astromech"]["slot"]} <= set(R.undescribed()))
    banned = re.compile(r"\b(three|3) (facings|views)\b|\btop down\b|black outline|keyline", re.I)
    hit = [s["slot"] for s in every.values() if s["tex"] in R.TEXT and banned.search(R.prompt_for(s))]
    check("no prompt holds words the queue refuses", not hit, hit)
    ids = {R.job_base(s, 1) for s in every.values()}
    check("the feeder files the droids that are owed", ids & {r["id"] for r in F.owed(set())} == {R.job_base(s, 1) for s in R.owed()})
    check("and not one that the queue holds", not ids & {r["id"] for r in F.owed({f"{i[:-1]}2_south" for i in ids})})
    check("the rounds take droids too", "droids" in {k.name for k in P.KINDS})

    # size: equally tall from every side, on the shipped ground line, never far wider than the shipped droid
    donor = {"south": block(200, 100, 300, 400)[..., 3], "east": block(180, 110, 320, 400)[..., 3], "north": block(200, 100, 300, 400)[..., 3]}
    got = R.fit_set({"south": block(100, 50, 200, 450), "east": block(100, 100, 200, 300), "north": block(100, 50, 200, 450)}, donor)
    b = {f: R.box(im[..., 3]) for f, im in got.items()}
    check("every view of a droid is equally tall and stands on one line", len({(v[1], v[3]) for v in b.values()}) == 1 and abs(b["south"][3] - 400) <= 1, b)
    # a droid that the game tints: neutral grey in every view, as light as the shipped one, and its lights still glow
    warm, cold = block(100, 50, 200, 450), block(100, 50, 200, 450)
    warm[..., :3], cold[..., :3] = (0.55, 0.50, 0.45), (0.46, 0.50, 0.54)
    warm[100:120, 140:160, :3] = (1.0, 0.7, 0.1)
    pale = block(100, 50, 200, 450)
    pale[..., :3] = 0.7
    got = R.neutral({"south": warm, "east": cold}, {"south": pale})
    s_, e_ = got["south"][300, 150, :3], got["east"][300, 150, :3]
    check("a tinted droid has no hue of its own, in any view", np.ptp(s_) < 0.01 and np.ptp(e_) < 0.01 and abs(s_[0] - e_[0]) < 0.03, (s_, e_))
    check("it is as light as the shipped one", abs(s_[0] - 0.7) < 0.05, s_)
    check("and its lights keep their colour", np.ptp(got["south"][110, 150, :3]) > 0.6, got["south"][110, 150])
    wide = R.fit_set({f: block(10, 200, 500, 300) for f in donor}, donor)
    w = {f: R.box(im[..., 3]) for f, im in wide.items()}
    check("a wide droid is drawn smaller, not cut", all(v[2] - v[0] <= R.WIDER * 140 + 2 for v in w.values()), w)

    # the canon a card answers
    sharp, plain = (R.canon_card(every[f"jds_Droideka_{n}Droid"]) for n in ("Sharpshooter_", ""))
    check("a line about the sniper variant is asked of the sniper only", any("Sharpshooter variant" in m for m in sharp["must_show"])
          and not any("Sharpshooter variant" in m for m in plain["must_show"]) and any("Three red" in m for m in plain["must_show"])
          and not any("Three red" in m for m in sharp["must_show"]))
    check("a grey picture is not asked for colours", not any(m.startswith("FINISH") for m in R.canon_card(every["kotor_HK"])["must_show"]))

    # the race def of a redrawn droid
    gfx = dict(shaderType="CutoutComplex", bodyTypes=["Male"], body_stem="OuterRim/Droid/B1/Body/Naked_Male", head_stem="OuterRim/Droid/B1/Head/Head")
    tan = ([((239, 228, 176, 255), 100)], None)
    g, c = G.whole_figure(dict(gfx), tan, {gfx["body_stem"]: "colour"})
    check("a droid painted in colour loses its head picture, its mask and its tint", g["head_stem"] is None and g["shaderType"] == "Cutout" and c == G.WHITE)
    g, c = G.whole_figure(dict(gfx), tan, {gfx["body_stem"]: "tinted"})
    check("a grey one loses its head picture and its mask, and keeps its tint",
          g["head_stem"] is None and g["shaderType"] == "Cutout" and c == tan)
    g, c = G.whole_figure(dict(gfx), tan, {})
    check("one still on the donor's picture is untouched", g == gfx and c == tan)
    check("a droid without a colour of its own is white, never a human skin tone", G.whole_figure(dict(gfx), None, {})[1] == G.WHITE)
    bare = [d.findtext("defName") for x in R.RACES.glob("Races_*.xml") for d in ET.parse(x).getroot()
            if (d.findtext("alienRace/graphicPaths/body/path") or "") and "skin" not in [
                li.findtext("name") for li in d.iterfind("alienRace/generalSettings/alienPartGenerator/colorChannels/li")]]
    check("and no shipped droid race lacks one", not bare, bare)

    # a droid that is already wired names no head any more; a second fit must still measure the shipped head and body
    with tempfile.TemporaryDirectory() as td:
        tex = "KotOR/Droid/HK/HK_body"
        for name, pic in ((tex, block(150, 250, 350, 500)), ("KotOR/Droid/HK/HK_head", block(180, 180, 330, 330))):
            q = Path(td) / "outline" / (R.TEX / f"{name}_south.png").relative_to(R.REPO)
            q.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray((pic * 255).astype(np.uint8)).save(q)
        with patch.object(R.W, "data", return_value=Path(td)):
            tall = [R.box(R.donor_alpha(dict(tex=tex, head=h), "south")) for h in ("KotOR/Droid/HK/HK_head", None)]
        check("a wired droid is measured with the head it was shipped with", tall[0] == tall[1] and tall[0][1] < 100, tall)

    # wiring names only droids whose picture is ours, and retires what no def names
    check("a droid on a donor's picture is not wired", not {s["tex"] for s in R.owed()} & set(R.redrawn(json.loads(R.WHOLE.read_text()))))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for n in ("B1/Body/Naked_Male_south", "B1/Body/Naked_Male_southm", "B1/Head/Head_south", "HK/HK_body_south", "HK/HK_bodymask_south",
                  "HK/HK_head_south", "HK/HK_headmask_south"):
            (root / R.MOD / "Textures" / n).parent.mkdir(parents=True, exist_ok=True)
            (root / R.MOD / "Textures" / f"{n}.png").write_bytes(b"x")
        (root / R.MOD / "Defs").mkdir()
        (root / R.MOD / "Defs/Item.xml").write_text("<Defs><ThingDef><texPath>HK/HK_head</texPath></ThingDef></Defs>")
        with patch.object(R, "REPO", root), patch.object(R, "TEX", root / R.MOD / "Textures"):
            gone = sorted(p.stem for p in R.unused({"B1/Body/Naked_Male": "colour", "HK/HK_body": "tinted"}))
        check("masks and unnamed heads go, a head that an item shows stays", gone == ["HK_bodymask_south", "Head_south", "Naked_Male_southm"], gone)

    # an install takes only the bytes the verdict judged, mirrors east for a west view, and fills a lone picture from south
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        tex = "Test/Droid"
        for suf in ("_south", "_east", "_north", "_west", ""):
            p = root / "tex" / f"{tex}{suf}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"donor")
        fit = root / "fit"
        fit.mkdir()
        for f, left in (("south", 10), ("east", 200), ("north", 50)):
            im = np.zeros((4, 4, 4), np.uint8)
            im[:, 0] = (left, 0, 0, 255)
            Image.fromarray(im).save(fit / f"{f}.png")
        sp = dict(images=dict(south=str(fit / "south.png")),
                  pictures={f"{f}.png": R.D.sha(fit / f"{f}.png") for f in R.FACINGS})
        s = dict(tex=tex)
        with patch.object(R, "TEX", root / "tex"):
            plan = dict(R.install_plan(s, sp))
            want = {f"{tex}_{f}.png" for f in R.FACINGS + ("west",)} | {f"{tex}.png"}
            east = np.asarray(Image.open(fit / "east.png"))
            west_ok = (f"{tex}_west.png" in plan
                       and (np.asarray(Image.open(plan[f"{tex}_west.png"])) == east[:, ::-1]).all())
            check("install plans every facing, mirrors east into west, and reuses south for the lone picture",
                  set(plan) == want and plan.get(f"{tex}.png") == fit / "south.png" and west_ok, plan)
            for suf in ("_west", ""):
                (root / "tex" / f"{tex}{suf}.png").unlink()
            plan3 = dict(R.install_plan(s, sp))
            check("a three-facing droid installs only south, east and north",
                  set(plan3) == {f"{tex}_{f}.png" for f in R.FACINGS}, plan3)
            (fit / "north.png").write_bytes(b"changed")
            try:
                R.install_plan(s, sp)
                check("a droid picture changed after its verdict is refused", False)
            except ValueError:
                check("a droid picture changed after its verdict is refused", True)
    print(f"selftest_droid_redraw: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
