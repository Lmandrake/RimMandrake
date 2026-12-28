#!/usr/bin/env python3
"""selftest_swbestiary_pack_overlays.py -- every adult land body of every packAnimal race in src/ shows
real saddlebags when loaded (PACK_OVERLAYS_BUILD_SHARED_SADDLEBAGS).

Run bare: python3 src/RimStarWars/SWBestiary/selftest_swbestiary_pack_overlays.py   (exit 0 = clean)

Rule, per adult graphic and facing: <texPath>Pack_<facing>.png exists, is not the transparent placeholder,
is not a byte copy of the body, has the body's aspect (same quad), and its gear lies mostly on the
body's silhouette. Juvenile `_j` and `*Young` looks and `*_Swimming` bodies are waived by the item, except the
juveniles listed under `young` in art/pack_overlay_groups.json. No gear pixel covers an outlined `front` part (a
head or a tail). Break probes prove each
check can fail; the census must see at least 50 races and Ronto, and the group table must hold them all.

Shared, fitted: every graphic the fit installed (art/pack_overlay_installed.json) must be pixel-equal to
pack_overlay_fit.render() of its group's shared render packoverlay_<group>_v1_<facing>
(committed in art/pack_overlay_sources/, sha256-pinned)
on the body as it is NOW. A hand-painted or flat-filled Pack fails, and so does a Pack fitted to a body that
was redrawn after the fit (re-run `pack_overlay_fit.py --apply --refit`). Every other adult Pack is named
donor art in DONOR_PACK, so nothing reaches the gear checks by being neither.

Swimming pictures made from the walking ones (art/swim_from_walk.py BODIES) must equal its render of the walking
pictures as they are NOW (a row marked `waits` is not installed yet), so an animal whose walking set is redrawn never keeps an older look in the water.
"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "art"))
import pack_overlay_fit as fit  # noqa: E402
import swim_from_walk as swim  # noqa: E402

FAILS = []
MIN_ON_BODY = 0.35     # share of gear pixels over opaque body; winged bodies keep gear on a thin trunk
MIN_COVER = 0.004      # the gear must show at play zoom
# donor Pack art drawn for these very bodies, which rims a foreshortened back by design (looked at 2026-11-02)
DRAWN_FOR_THE_BODY = ("swanimals/Behemoth/JawaBehemoth_f", "swanimals/Behemoth/JawaBehemoth_m")
# drawn Pack art the fit kept (real_pack_exists), not made from the shared overlays (measured 2026-11-02)
DONOR_PACK = DRAWN_FOR_THE_BODY + ("swanimals/Bantha/Bantha", "Things/Pawn/Animal/RM_Holcorobeus/RM_Holcorobeus")

# Hash decoded pixels so PNG re-encoding alone does not change the approved donor art.
DONOR_RGBA = {
    ('Things/Pawn/Animal/RM_Holcorobeus/RM_Holcorobeus', 'east'):
        "0036c650311c9915ce81a83576c0f25cee02b1fe2120c1e585041fabcb9d952d",
    ('Things/Pawn/Animal/RM_Holcorobeus/RM_Holcorobeus', 'south'):
        "4c36448c728d74295371226853ceee2b828c6dcf5285816fc6f0feaad2fda57b",
    ('Things/Pawn/Animal/RM_Holcorobeus/RM_Holcorobeus', 'north'):
        "a4fbf22733da4d258c7604448948368111267251c5a18836efe8c4bf064d8cbe",
    ('swanimals/Bantha/Bantha', 'east'):
        "7030b3ad92898d13f029b911a262a636ef50c649c8c883c1225fd9e212f2f6d9",
    ('swanimals/Bantha/Bantha', 'south'):
        "50ecdb4d78367a26bf05bc6e9efe77f33cc1476a42aaeafa15ed6beb5589b4a3",
    ('swanimals/Bantha/Bantha', 'north'):
        "f658ce1ca31ac67b1cddc34581923ebefbd579d661d6960a2de19180590fa435",
    ('swanimals/Behemoth/JawaBehemoth_f', 'east'):
        "eae1bf17cb043d223aa1c9c2c3bcc05cdde01119eca2d0f671286483b22aee12",
    ('swanimals/Behemoth/JawaBehemoth_f', 'south'):
        "4631c15402fce27e1e42a5dec5cc6a9bc6bfb749ab4fb5987c88a6adf0be150f",
    ('swanimals/Behemoth/JawaBehemoth_f', 'north'):
        "c940099f02f235fb41b7a8ec5a6dd352d82205eb75d7bf09b5304acb2a319dfc",
    ('swanimals/Behemoth/JawaBehemoth_m', 'east'):
        "eae1bf17cb043d223aa1c9c2c3bcc05cdde01119eca2d0f671286483b22aee12",
    ('swanimals/Behemoth/JawaBehemoth_m', 'south'):
        "4631c15402fce27e1e42a5dec5cc6a9bc6bfb749ab4fb5987c88a6adf0be150f",
    ('swanimals/Behemoth/JawaBehemoth_m', 'north'):
        "c940099f02f235fb41b7a8ec5a6dd352d82205eb75d7bf09b5304acb2a319dfc",
}


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def judge(pack, body, on_body=True):
    """Why this Pack picture is not real gear on this body, or None."""
    if pack.size == (4, 4) or pack.getchannel("A").getbbox() is None:
        return "placeholder"
    if abs(pack.width / pack.height - body.width / body.height) > 0.01:
        return "aspect differs from the body"
    b = body.resize(pack.size, Image.BILINEAR)
    if np.array_equal(np.array(b), np.array(pack)):
        return "byte copy of the body"
    g = np.array(pack.getchannel("A")) > 128
    if g.mean() < MIN_COVER:
        return "gear too small: %.3f of canvas" % g.mean()
    on = (np.array(b.getchannel("A")) > 128)[g].mean()
    if on_body and on < MIN_ON_BODY:
        return "gear off the body: %.2f on silhouette" % on
    return None


def same(a, b):
    """Pixel-equal RGBA pictures of the same size."""
    return a.size == b.size and np.array_equal(np.array(a.convert("RGBA")), np.array(b.convert("RGBA")))


def covered(pack, polygon):
    """Share of an outlined front part that gear covers, its one-pixel rim left out."""
    full = Image.new("RGBA", pack.size, (0, 0, 0, 255))
    inside = np.array(fit.part_in_front(full, polygon).getchannel("A")) == 0
    for axis in (0, 1):
        inside &= np.roll(inside, 1, axis) & np.roll(inside, -1, axis)
    return float((np.array(pack.getchannel("A")) > 0)[inside].mean()) if inside.any() else None


def close(a, b):
    """Same picture; a resampler may round one step differently between library versions."""
    return a.size == b.size and int(np.abs(np.array(a).astype(int) - np.array(b).astype(int)).max()) <= 2


def probe_mixed_export():
    with tempfile.TemporaryDirectory() as tmp:
        tex = "Animal"
        body = Image.new("RGBA", (32, 32), (90, 60, 40, 255))
        drawn = Image.new("RGBA", body.size)
        drawn.paste((120, 80, 40, 255), (0, 0, 32, 32))
        for n in range(32):
            drawn.putpixel((n, n), (n * 7, n * 5, n * 3, 255))
        body.save(Path(tmp) / "Animal_east.png")
        drawn.save(Path(tmp) / "AnimalPack_east.png")
        out = Path(tmp) / "export"
        row = ("Race", tex, "quadruped", tmp, {})
        rendered = {f: (body, drawn) for f in ("east", "north")}
        with patch.object(fit, "targets", return_value=[row]), patch.object(fit, "fitted", return_value=set()), \
                patch.object(fit, "overlays", return_value={}), patch.object(fit, "render", return_value=rendered):
            fit.main(["--export", str(out)])
        files = sorted(p.name for p in out.iterdir())
        check("probe: mixed export preserves drawn facing and fills the missing one", files == ["AnimalPack_north.png"], files)


def main():
    rows = fit.census()
    races = {r for r, _t in rows}
    with open(fit.GROUPS, encoding="utf-8") as fh:
        cfg = json.load(fh)
    grouped = {r for rs in cfg["groups"].values() for r in rs}
    check("census sees RSW_Ronto and >= 50 pack races", "RSW_Ronto" in races and len(races) >= 50, len(races))
    check("every pack race is in a group", races <= grouped, sorted(races - grouped))
    check("no stale race in the groups", grouped <= races, sorted(grouped - races))

    # break probes
    probe_mixed_export()
    body = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    body.paste((90, 60, 40, 255), (10, 20, 54, 50))
    gear = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    gear.paste((120, 80, 40, 255), (20, 22, 44, 40))
    off = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    off.paste((120, 80, 40, 255), (0, 0, 40, 14))
    check("probe: good gear passes", judge(gear, body) is None, judge(gear, body))
    check("probe: placeholder reddens", judge(Image.new("RGBA", (4, 4)), body) == "placeholder")
    check("probe: body copy reddens", judge(body, body) == "byte copy of the body")
    check("probe: off-body gear reddens", "off the body" in (judge(off, body) or ""))

    square = [[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]]
    check("probe: gear over a front part is seen", covered(gear, square) > 0.2, covered(gear, square))
    check("probe: the cut clears a front part", covered(fit.part_in_front(gear, square), square) == 0)
    check("probe: the cut leaves gear beside a front part", fit.part_in_front(off, square).getpixel((4, 4))[3] == 255)

    for tex, by_facing in cfg["overrides"].items():
        for f, ov in by_facing.items():
            if ov.get("front"):
                pack = Image.open(os.path.join(fit.tex_root(tex), tex + "Pack_%s.png" % f)).convert("RGBA")
                check("%s %s: no gear over the head or tail" % (tex, f), covered(pack, ov["front"]) == 0,
                      covered(pack, ov["front"]))

    walk = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    walk.paste((90, 60, 40, 255), (10, 10, 54, 50))
    pose = dict(tip=0.0, sink=0.0, line=dict(south=0.5))
    wet = np.array(swim.swim(walk, "south", pose))
    check("probe: above the water the walking pixels stay", wet[18, 32].tolist() == [90, 60, 40, 255], wet[18, 32])
    check("probe: under the water the body thins and ends", 0 < wet[36, 32, 3] < 160 and wet[48, 32, 3] == 0,
          (wet[36, 32], wet[48, 32]))
    walk.paste((240, 20, 180, 255), (32, 10, 54, 50))
    pose["sink"] = 0.06
    sharp = swim.swim(walk, "south", pose)
    want = [walk.getpixel((x, 18)) for x in (31, 32)]
    got = [sharp.getpixel((x, 20)) for x in (31, 32)]
    check("probe: a shifted dry color boundary stays exact", got == want, (got, want))

    check("at least one swimming set is made from its walking set", any(not r.get("waits") for r in swim.BODIES.values()))
    for tex, row in swim.BODIES.items():
        if row.get("waits"):
            continue
        for f, want in swim.render(tex).items():
            have = Image.open(os.path.join(swim.TEXTURES, tex + "_%s.png" % f)).convert("RGBA")
            check("%s %s is made from the walking picture of now" % (tex, f), close(have, want),
                  "re-run art/swim_from_walk.py and install its output")

    ours = fit.fitted()
    by_race = {r: g for g, rs in cfg["groups"].items() for r in rs}
    try:
        overs = fit.overlays()
    except Exception as exc:                       # the shared sources are the proof; never skip without them
        check("shared overlay sources packoverlay_<group>_v1_<facing> readable", False, repr(exc))
        overs = None
    probe = None
    if overs is not None:
        check("all 12 shared overlay sources load", len(overs) == 12, len(overs))
        probe = next(((race, tex) for race, tex in rows if tex in ours), None)
    if probe:
        race, tex = probe
        root = fit.tex_root(tex)
        row = (race, tex, by_race[race], root, cfg["overrides"].get(tex, {}))
        fitted_e = fit.render(row, overs)["east"][1]
        a = np.array(fitted_e)
        x0, y0, x1, y1 = fitted_e.getchannel("A").getbbox()
        flat = np.zeros_like(a)
        flat[y0:y1, x0:x1] = (120, 80, 40, 255)    # the blind checker's mutant: one brown fill over the gear bbox
        flat = Image.fromarray(flat, "RGBA")
        other = (by_race[race] == "quadruped") and "biped" or "quadruped"
        wrong = fit.render((race, tex, other, root, {}), overs)["east"][1]
        check("probe: fit reproduces itself", same(fitted_e, fit.render(row, overs)["east"][1]))
        check("probe: flat fill over the gear is not the shared overlay", not same(flat, fitted_e))
        check("probe: flat fill still passes the gear checks (why the reproduction check exists)",
              judge(flat, fit.raw_body(root, tex, "east")) is None)
        check("probe: another group's overlay is not this group's", not same(wrong, fitted_e))

    checked = reproduced = 0
    for race, tex in rows:
        if fit.waived(tex) or overs is None:
            continue
        if tex not in ours:
            check("%s is fitted or named donor Pack art" % tex, tex in DONOR_PACK, "neither (%s)" % race)
            continue
        root = fit.tex_root(tex)
        if root is None:
            continue                               # reported by the loop below
        row = (race, tex, by_race.get(race), root, cfg["overrides"].get(tex, {}))
        if row[2] is None:
            continue                               # reported by the group checks above
        for f, (_b, want) in fit.render(row, overs).items():
            p = os.path.join(root, tex + "Pack_%s.png" % f)
            if not os.path.isfile(p):
                continue                           # reported by the loop below
            reproduced += 1
            if not same(Image.open(p), want):
                check("%s %s is the shared %s overlay fitted to the current body" % (tex, f, row[2]), False,
                      "differs from pack_overlay_fit.render(); hand-made, or the body changed after the fit")
    check("%d fitted Pack facings reproduce from the shared overlays" % reproduced,
          reproduced >= 150 and not [x for x in FAILS if "shared" in x or "fitted or named" in x],
          "%d reproduced" % reproduced)

    checked = 0
    for race, tex in rows:
        if fit.waived(tex):
            continue
        root = fit.tex_root(tex)
        if root is None:
            check(tex, False, "body texture not found in src/ (%s)" % race)
            continue
        for f in fit.FACINGS + (("west",) if fit.is_single(root, tex) else ()):
            p = os.path.join(root, tex + "Pack_%s.png" % f)
            if not os.path.isfile(p):
                check("%s %s" % (tex, f), False, "no Pack file (%s)" % race)
                continue
            pack = Image.open(p).convert("RGBA")
            if tex in DONOR_PACK and tex not in ours:
                check("%s %s matches its donor art" % (tex, f),
                      hashlib.sha256(pack.tobytes()).hexdigest() == DONOR_RGBA.get((tex, f)))
            why = judge(pack, fit.raw_body(root, tex, f), tex not in DRAWN_FOR_THE_BODY)
            checked += 1
            if why:
                check("%s %s" % (tex, f), False, why)
    check("%d Pack facings of %d races are real gear" % (checked, len(races)), checked >= 120 and not FAILS,
          "%d checked" % checked)
    if FAILS:
        print("\n%d pack-overlay check(s) FAILED" % len(FAILS))
        return 1
    print("\nall pack-overlay checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
