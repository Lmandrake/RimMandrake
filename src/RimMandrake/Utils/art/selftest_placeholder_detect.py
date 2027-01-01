#!/usr/bin/env python3
"""selftest_placeholder_detect.py — placeholder_detect.py's guarantees (owner, 2026-10-05, Grey Sea sheet).

Part 1, synthetic: a flat ellipse / cube / wedge reads FLAT; a noisy painted blob reads real; a tiny sprite is not
judged; borrowed-texPath rule fires on a fish on Things/Plant/*, on a vanilla item path shared by subjects, and does
NOT fire on our own folder, a donor mod tree, a Juv life stage or a name-matching texPath.
Part 2, a SANITY PROBE on the real repo: the Grey Sea script-drawn creatures must classify PLACEHOLDER and real
artpipe renders + the installed Orruhmu set must classify REAL; the run fails if the probe cannot see either.
"""
from __future__ import annotations

# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_placeholder_detect_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[4] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import glob
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import placeholder_detect as P  # noqa: E402

FAILS = []


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:300]}]"))
    if not cond:
        FAILS.append(msg)


def run() -> int:
    import numpy as np
    from PIL import Image, ImageDraw
    d = Path(tempfile.mkdtemp())
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((20, 30, 108, 100), fill=(90, 100, 110, 255))
    im.save(d / "ell.png")
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon([(10, 100), (60, 20), (110, 100)], fill=(120, 60, 40, 255), outline=(30, 20, 10, 255))
    im.save(d / "wedge.png")
    rng = np.random.default_rng(3)
    a = np.zeros((128, 128, 4), np.uint8)
    yy, xx = np.mgrid[:128, :128]
    m = (xx - 64) ** 2 + (yy - 64) ** 2 < 50 ** 2
    a[m, :3] = (rng.integers(60, 200, (int(m.sum()), 3)) + (xx[m, None] // 2)).clip(0, 255)
    a[m, 3] = 255
    Image.fromarray(a).save(d / "painted.png")
    Image.new("RGBA", (8, 8), (9, 9, 9, 255)).save(d / "tiny.png")
    check(P.is_flat(P.pixel_metrics(d / "ell.png")), "flat ellipse is FLAT")
    check(P.is_flat(P.pixel_metrics(d / "wedge.png")), "outlined wedge is FLAT")
    check(not P.is_flat(P.pixel_metrics(d / "painted.png")), "noisy painted blob is not FLAT")
    check(not P.is_flat(P.pixel_metrics(d / "tiny.png")), "a tiny sprite is not judged")
    sh = {"Things/Item/Resource/MeatFoodRaw/Meat_Small": {"a", "b", "c"}, "Things/Plant/RM_Fam/RM_Fam": {"x", "y"},
          "swanimals/K/K": {"a", "b"}, "Things/Pawn/Animal/SeaBeasts/Faa/Faa": {"faa", "faa"}}
    b = P.borrowed_reason
    check(b("RM_HaarnCatch", "fish", "Things/Plant/Echeveria/EcheveriaA", sh), "fish on a plant texPath is BORROWED")
    check(b("RM_Duul", "fish", "Things/Item/Resource/MeatFoodRaw/Meat_Small", sh), "vanilla meat shared by 3 is BORROWED")
    check(not b("RM_X", "flora", "Things/Plant/RM_Fam/RM_Fam", sh), "own-folder family texture is not BORROWED")
    check(not b("RSW_V", "fauna", "swanimals/K/K", sh), "donor mod tree is not BORROWED")
    check(not b("RSW_FaaJuv", "fauna", "Things/Pawn/Animal/SeaBeasts/Faa/Faa", sh), "Juv life stage of the same subject is fine")
    check(not b("RM_Brinecomb", "flora", "Things/Plant/RM_Brinecomb/RM_Brinecomb_a", sh), "name-matching texPath is fine")
    check(not b("AA_Thing", "fauna", "Things/Pawn/Animal/Other/Other", sh), "a donor-prefixed def is not judged by name")
    # part 2: sanity probe on real files
    base = P.SRC / "RimMandrake/TerminalBiomes/Textures/Things/Pawn/Animal"
    # The Grey Sea's script-drawn placeholders were retired from src when the owner's sheet
    # picks replaced them (2026-10-06); their bytes stay in the art store, so probe those.
    import artledger as L
    flat_shas = {"Corrik": "92592a786b3ed9ea23a0ea87e16f300c64a58063e082cb0327e0452e3761ccb5",
                 "Grusk": "5a57a36031d4427dd08c5aa266e5d09efb884ac56925b70fc7ff760e633359d3",
                 "Haarn": "ef333852c0fbd8cc81ebea9dd2115eadafe1c489bd032e44b997bbb246d2489f",
                 "Karrud": "882eef22f486a2e6673129751ae977a25e1326cb839206441e32dc6f88acdd11",
                 "Nissik": "ccc6c1368a1e20604c4f5d8c757bf7a547af76c1540140f05fb42cb4cf36f20c",
                 "Oomal": "20151c64451ac9fddbf882d943fcf52e1a335902aa25d1ded6bee0be2c32e100"}
    pd = Path(tempfile.mkdtemp(prefix="ph_probe_"))
    flat = []
    for n, sha in flat_shas.items():
        if L.store_has(sha):
            (pd / f"RM_{n}.png").write_bytes(L.store_get(sha))
            flat.append(pd / f"RM_{n}.png")
    check(len(flat) >= 3, "probe can see the Grey Sea placeholder bytes (art store)", len(flat))
    check(all(P.is_flat(P.pixel_metrics(f)) for f in flat), "Grey Sea script-drawn shapes classify FLAT")
    real = sorted(glob.glob(str(base / "RM_Orruhmu/*.png")))
    check(len(real) >= 3, "probe can see the installed Orruhmu render", len(real))
    check(not any(P.is_flat(P.pixel_metrics(f)) for f in real), "installed Orruhmu render classifies REAL")
    # Frozen fixture, not a live sample: a random.sample over the unsorted live _artsrc glob drew a
    # different 150 every time a render landed, and _artsrc also keeps renders of jobs that FAILED
    # validation (red squares) and white monochrome icons, which are flat-colour by any measure.
    # So the check went red or green on what the queue had produced, not on the detector.
    fx = json.loads((HERE / "fixtures" / "placeholder_detect_frozen.json").read_text(encoding="utf-8"))
    fd = Path(tempfile.mkdtemp(prefix="ph_frozen_"))

    def frozen(kind):
        out = []
        for n, sha in fx[kind].items():
            if L.store_has(sha):
                (fd / f"{kind}_{n}.png").write_bytes(L.store_get(sha))
                out.append(fd / f"{kind}_{n}.png")
        return out
    real_r, flat_r = frozen("real"), frozen("flat")
    check(len(real_r) == len(fx["real"]) == 150, "probe can see all 150 frozen real artpipe renders (art store)",
          len(real_r))
    bad = [f.name for f in real_r if P.is_flat(P.pixel_metrics(f))]
    check(real_r and not bad, f"{len(real_r)} frozen real artpipe renders all classify REAL", bad[:3])
    check(len(flat_r) == len(fx["flat"]) == 9, "probe can see the 9 frozen flat artpipe renders (art store)",
          len(flat_r))
    bad = [f.name for f in flat_r if not P.is_flat(P.pixel_metrics(f))]
    check(flat_r and not bad, "frozen red-square / monochrome-icon renders classify FLAT", bad[:3])
    # part 3 (owner rule 2026-10-07 22:33 PDT): the GEOMETRIC detector, calibrated on the 21 shipped circles
    # (bytes from the art store, so the probe survives their replacement) and on low-colour REAL painted sprites.
    circles = {
    "RM_Ammeth": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Cistrel": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Corvath": "069a3293603b7b07335cd5b1f950d38b422cea3b48960c2831678336bcdc6c05",
    "RM_Halquin": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Maulith": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Nubrith": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Plennith": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Seepril": "069a3293603b7b07335cd5b1f950d38b422cea3b48960c2831678336bcdc6c05",
    "RM_Skethral": "a1dd249a73aad0e68bf64a47429456a4d0b4275ab93fc1a75776e28ac00b5a82",
    "RM_Skimmel": "c9135bff70ffa299824c9a58b4891e6938c2b42ef74723ccf03acf6708836fb6",
    "RM_Sodderel": "069a3293603b7b07335cd5b1f950d38b422cea3b48960c2831678336bcdc6c05",
    "RM_Thulvane": "a1dd249a73aad0e68bf64a47429456a4d0b4275ab93fc1a75776e28ac00b5a82",
    "RM_Tullick": "c9135bff70ffa299824c9a58b4891e6938c2b42ef74723ccf03acf6708836fb6",
    "RM_Varnoth": "a1dd249a73aad0e68bf64a47429456a4d0b4275ab93fc1a75776e28ac00b5a82",
    "RM_Verrow": "25b911d827a8be59ea71f20ba9ec1387305c503d86cb4bb822413510e594f4bc",
    "RM_Wanlith": "c9135bff70ffa299824c9a58b4891e6938c2b42ef74723ccf03acf6708836fb6",
    "RM_Brennoth": "e34a12a61138f08702a603b800ade9755b25848ad0cbdc0b91989b02ef65e7ab",
    "RM_Dulloth": "8f512995cc23679dd2a83b73c538968e49afb8124c4106e7bb41c1242c9d63ce",
    "RM_Kollavane": "edd16ecc48183243f944e5ee252a496975955e28552c7b2bdb36b34a8fb1c08e",
    "RM_Ruddreth": "590add898a7791919c445fd564571aa137236a68563c64bcaf0ea7f340734702",
    "RM_Sorrivel": "b8b5856ddaaabd7071c518459fd6071aef4c136fbd2fad2247b0276ce16d37d1",
    }
    pos = [(n, L.store_get(s)) for n, s in circles.items() if L.store_has(s)]
    check(len(pos) == 21, "probe can see all 21 known circle placeholders (art store)", len(pos))
    tp = [n for n, b_ in pos if P.is_placeholder(b_)]
    check(len(tp) == len(pos), f"geometric detector catches {len(tp)}/{len(pos)} known circles",
          [n for n, _ in pos if n not in tp])
    neg = []
    # AloeVera/JadePlant were retired 2026-10-16 (PLANT_TIER); ScorchedStars now lives in RM_ twins
    for rel in ("RimMandrake/Scarlands/Textures/Things/Plant/RM_ScorchedStars",
                "RimMandrake/Wastes/Textures/Things/Plant/RM_WastesScorchedStars"):
        neg += glob.glob(str(P.SRC / rel / "*.png"))
    neg += real
    check(len(neg) >= 6, "probe can see the low-colour real sprites (ScorchedStars x2 / Orruhmu)", len(neg))
    fp = [f for f in neg if P.is_placeholder(f)]
    check(not fp, f"0/{len(neg)} low-colour real sprites read as placeholder", fp[:3])
    fpa = [f.name for f in real_r if P.is_placeholder(f)]
    check(real_r and not fpa, f"0/{len(real_r)} frozen real artpipe renders read as placeholder", fpa[:3])
    # of the 9 FLAT renders, exactly the 6 red squares are geometric; the 2 monochrome icons and the glow band are not
    squares = {"dessic_mastmot_j_dessicated_v1", "dessic_paintedspat_dessicated_v1", "dessic_raxshir_dessicated_v1",
               "dessic_snoruuk_j_dessicated_v1", "kit_eyeburst_v1_south", "tallvv_crown_v2"}
    geo = {f.name[len("flat_"):-len(".png")] for f in flat_r if P.is_placeholder(f)}
    check(len(flat_r) == 9 and geo == squares, "geometric detector: the 6 red-square renders, not the icons / glow band",
          sorted(geo ^ squares))
    for name, draw in (("rect", lambda d_: d_.rectangle((10, 10, 110, 90), fill=(90, 120, 80, 255))),
                       ("outlined circle", lambda d_: d_.ellipse((14, 14, 114, 114), fill=(120, 80, 40, 255),
                                                                outline=(10, 10, 10, 255), width=3))):
        im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        draw(ImageDraw.Draw(im))
        im.save(d / "g.png")
        check(P.is_placeholder(d / "g.png"), f"synthetic {name} is a geometric placeholder")
    check(not P.is_placeholder(d / "painted.png"), "noisy painted round blob is not a geometric placeholder")
    # a light mask (one colour, its alpha fading from the centre) is no stand-in; a disc with a soft rim, and a half-clear one, are
    r = np.hypot(xx - 63.5, yy - 63.5) / 64
    for name, alpha, want in (("light falloff", 255 * np.clip(1 - r, 0, 1) ** 1.6, False),
                              ("disc with a soft rim", 255 * np.clip((0.9 - r) / 0.2, 0, 1), True),
                              ("half-clear disc", 150 * (r < 0.8), True)):
        g = np.full((128, 128, 4), 255, np.uint8)
        g[..., 3] = alpha.astype(np.uint8)
        Image.fromarray(g).save(d / "g.png")
        check(P.is_placeholder(d / "g.png") is want, f"{name}: placeholder {want}", P.geometry_metrics(d / "g.png"))
    tri = P.is_placeholder(d / "wedge.png")
    check(not tri, "a flat triangle is not claimed as circle/rect (FLAT rule covers it)")
    print(f"calibration precision: {len(tp)} TP / {len(tp) + len(fp) + len(fpa)} flagged; "
          f"recall {len(tp)}/{len(pos)}; negatives {len(neg) + len(real_r)}")
    print(f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(run())
