#!/usr/bin/env python3
"""selftest_terrain_wrap.py - terrain_wrap.py and the install seam guard, on synthetic textures (no repo art read).

Each `t_<promise>` below is a promise of design/specs/terrain-wrap/boundary.md:
  * check: tileable noise passes; the same noise with a 1-px dark frame fails; content that does not wrap fails;
  * heal: makes the framed and the non-wrapping files pass, keeps size and mode, keeps a clean file's centre;
  * manifest: passes a row whose bytes match, fails on changed bytes, a REDO and a framed terrain row, passes a held
    row that names its stored repair, and reads a missing manifest as unmet;
  * census: a framed repeating terrain fails; a decal (real alpha) and an owed row whose bytes are still the recorded
    ones do not; a stale owed row is measured; a missing owed file is UNMEASURED (exit 2), never a pass;
  * install: artledger.install refuses a framed repeating terrain under Textures/Terrain/ with its repair named, and
    installs the healed file, a framed decal and a framed picture outside Terrain/.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
from io import BytesIO

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import terrain_wrap as TW  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def tileable(n=256, seed=1):
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.normal(size=(n, n)))
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n)))
    img = np.real(np.fft.ifft2(f * np.exp(-(k * 40) ** 2)))     # periodic by construction
    img = (img - img.min()) / (img.max() - img.min()) * 120 + 60
    return np.stack([img, img * 0.9, img * 0.7], -1).astype(np.uint8)


def framed_of(a):
    f = a.copy()
    f[0] = f[-1] = (f[0] * 0.8).astype(np.uint8)
    f[:, 0] = f[:, -1] = (f[:, 0] * 0.8).astype(np.uint8)
    return f


def decal_of(a):
    """A framed sprite with real alpha: a disc on a transparent field (a debris flake, drawn once, never tiled)."""
    n = a.shape[0]
    yy, xx = np.mgrid[:n, :n]
    alpha = np.where(np.hypot(yy - n / 2, xx - n / 2) < n / 3, 255, 0).astype(np.uint8)
    return np.dstack([framed_of(a), alpha])


def save(a, d, name, mode="RGB"):
    p = os.path.join(d, name)
    Image.fromarray(a, mode).save(p)
    return p


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def t_check_finds_frame_and_wrap(d):
    clean = tileable()
    p_clean = save(clean, d, "clean.png")
    ok(TW.problems(p_clean) == [], "tileable noise passes: %s" % TW.problems(p_clean))
    p_framed = save(framed_of(clean), d, "framed.png")
    ok(any("frame" in x for x in TW.problems(p_framed)), "1-px dark frame fails: %s" % TW.problems(p_framed))
    ramp = clean.astype(float) + np.linspace(0, 40, clean.shape[1])[None, :, None]
    p_ramp = save(np.clip(ramp, 0, 255).astype(np.uint8), d, "ramp.png")
    ok(any("wrap" in x for x in TW.problems(p_ramp)), "content that does not wrap fails: %s" % TW.problems(p_ramp))


def t_a_joint_on_the_repeat_is_no_line(d):
    def planks(every, edge=0.7, n=256):
        a = tileable(n).astype(float)
        for x in range(every, n, every):          # a joint of two points each `every` points, one of them on the repeat
            a[:, x - 1] *= 0.7
            a[:, x] *= 0.75
        a[:, -1] *= edge
        a[:, 0] *= edge
        return np.clip(a, 0, 255).astype(np.uint8)
    laid, dark, two = (save(planks(*x), d, "laid_%d.png" % i) for i, x in enumerate(((16,), (16, 0.2), (100,))))
    ok(TW.problems(laid) == [], "a floor of 16 planks with a joint on the repeat passes: %s" % TW.problems(laid))
    ok(any("frame" in x for x in TW.problems(dark)), "the same floor with an edge darker than its joints fails: %s" % TW.problems(dark))
    ok(any("frame" in x for x in TW.problems(two)), "two lines inside do not make a laid floor: %s" % TW.problems(two))


def t_heal_repairs_and_keeps_size_and_mode(d):
    clean = tileable()
    framed = framed_of(clean)
    ramp = np.clip(clean.astype(float) + np.linspace(0, 40, clean.shape[1])[None, :, None], 0, 255).astype(np.uint8)
    srcs = [save(framed, d, "h_framed.png"), save(ramp, d, "h_ramp.png"),
            save(np.dstack([framed, np.full(framed.shape[:2], 255, np.uint8)]), d, "h_framed_rgba.png", "RGBA")]
    for src in srcs:
        out = src[:-4] + "_healed.png"
        TW.heal(src, out)
        a, b = Image.open(src), Image.open(out)
        ok(TW.problems(out) == [] and a.size == b.size and a.mode == b.mode,
           "heal repairs %s, same size and mode: %s" % (os.path.basename(src), TW.problems(out)))
    p_clean = save(clean, d, "h_clean.png")
    out = os.path.join(d, "h_clean_healed.png")
    TW.heal(p_clean, out)
    c = np.asarray(Image.open(out)).astype(float)[64:-64, 64:-64]
    n = clean.shape[0]
    kept = n - n // 8          # heal cross-fades the last eighth into the first and stretches the rest back to size: the centre is that rest, stretched
    want = np.asarray(Image.fromarray(clean[:kept, :kept]).resize((n, n), Image.LANCZOS)).astype(float)[64:-64, 64:-64]
    off = abs(c - want).mean()
    ok(off < 3, "heal keeps a clean file's centre: %.2f levels from the original's" % off)


def t_small_textures(d):
    for w, h in ((8, 8), (1, 8), (8, 1), (1, 1)):
        src = os.path.join(d, f"small_{w}_{h}.png")
        dst = os.path.join(d, f"small_{w}_{h}_healed.png")
        Image.new("RGB", (w, h), (90, 100, 110)).save(src)
        try:
            ok(TW.main(["check", src]) == 0, f"check accepts clean {w}x{h} PNG")
        except Exception as e:
            ok(False, f"check on {w}x{h} raised {e!r}")
        try:
            TW.heal(src, dst)
            with Image.open(dst) as healed:
                ok(healed.size == (w, h) and healed.mode == "RGB" and not TW.problems(dst),
                   f"heal keeps clean {w}x{h} PNG readable, size and mode intact")
        except Exception as e:
            ok(False, f"heal on {w}x{h} raised {e!r}")


def t_manifest_corrupt_picture_exits_unmeasured(d):
    import subprocess

    picture = os.path.join(d, "corrupt.png")
    with open(picture, "wb") as f:
        f.write(b"corrupt PNG bytes")
    manifest = os.path.join(d, "corrupt_manifest.json")
    with open(manifest, "w") as f:
        json.dump({"rows": [{"path": picture, "sha256": sha(picture), "verdict": "KEEP", "terrain": True}]}, f)
    result = subprocess.run([sys.executable, TW.__file__, "manifest", manifest],
                            capture_output=True, text=True)
    ok(result.returncode == 2 and "UNMEASURED" in result.stdout,
       f"manifest: matching corrupt PNG is unmeasured (exit {result.returncode})")


def t_manifest_reads_live_bytes_verdict_and_tiling(d):
    p_clean = save(tileable(), d, "m_clean.png")
    p_framed = save(framed_of(tileable()), d, "m_framed.png")
    rows = [{"path": p_clean, "sha256": sha(p_clean), "verdict": "KEEP", "terrain": True}]
    man = os.path.join(d, "m.json")

    def run(rows):
        json.dump({"rows": rows}, open(man, "w"))
        return TW.check_manifest(man, root="/")
    ok(run(rows) == [], "manifest: matching KEEP terrain row passes")
    ok(run([dict(rows[0], sha256="0" * 64)]) != [], "manifest: changed bytes fail")
    ok(run([dict(rows[0], verdict="REDO")]) != [], "manifest: a REDO fails")
    ok(run([{"path": p_framed, "sha256": sha(p_framed), "verdict": "KEEP", "terrain": True}]) != [],
       "manifest: a framed terrain fails")
    ok(run([{"path": p_framed, "sha256": sha(p_framed), "verdict": "KEEP", "terrain": True,
             "held": "Contagion", "repair_store_sha": "ab" * 32}]) == [],
       "manifest: a held row with its stored repair passes unmeasured")
    ok(run([{"path": p_framed, "sha256": sha(p_framed), "verdict": "KEEP", "terrain": True, "held": "X"}]) != [],
       "manifest: a held row without a stored repair fails")
    try:
        run([dict(rows[0], path=os.path.join(d, "gone.png"))])
        ok(False, "manifest: an unreadable picture raises Unreadable (exit 2), never a verdict")
    except TW.Unreadable:
        ok(True, "manifest: an unreadable picture raises Unreadable (exit 2), never a verdict")
    ok(TW.main(["manifest", os.path.join(d, "none.json")]) == 1, "manifest: a missing manifest exits 1 (need unmet)")


def t_census_skips_decals_and_owed_rows(d):
    root = os.path.join(d, "repo")
    terr = os.path.join(root, "src", "RimMandrake", "Fix", "Textures", "Terrain", "Surfaces")
    os.makedirs(terr)
    clean, framed, framed2 = (save(a, terr, n) for a, n in ((tileable(), "Clean.png"), (framed_of(tileable(seed=2)), "Framed.png"),
                                                            (framed_of(tileable(seed=3)), "Kept.png")))
    decal = save(decal_of(tileable(seed=4)), terr, "Flake.png", "RGBA")
    rel = lambda p: os.path.relpath(p, root).replace(os.sep, "/")   # noqa: E731
    paths = [rel(p) for p in (clean, framed, framed2, decal)]
    bad = TW.census(root, paths)
    ok(TW.is_decal(decal) and not TW.is_decal(clean), "census: real alpha marks a decal, an opaque ground is none")
    ok(sorted(b["path"] for b in bad["bad"]) == sorted([rel(framed), rel(framed2)]) and bad["decals"] == [rel(decal)],
       "census: both framed grounds fail, the framed decal is skipped: %s" % bad)
    owed = [{"path": rel(framed2), "sha256": sha(framed2), "why": "owner-kept: his act", "item": "RIMMANDRAKE_X_Y_Z"}]
    r = TW.census(root, paths, owed)
    ok([b["path"] for b in r["bad"]] == [rel(framed)] and [o["path"] for o in r["owed"]] == [rel(framed2)],
       "census: an owed row whose bytes are the recorded bytes is owed, not failed: %s" % r)
    stale = [dict(owed[0], sha256="0" * 64)]
    ok(sorted(b["path"] for b in TW.census(root, paths, stale)["bad"]) == sorted([rel(framed), rel(framed2)]),
       "census: an owed row whose bytes changed is measured again")
    for k in ("why", "item"):
        ok(sorted(b["path"] for b in TW.census(root, paths, [dict(owed[0], **{k: ""})])["bad"])
           == sorted([rel(framed), rel(framed2)]), "census: an owed row with no %s is no excuse" % k)
    ok(TW.census(root, [rel(clean), rel(decal)])["bad"] == [], "census: clean grounds and decals pass")
    ok(TW.main(["census", "--owed", os.path.join(d, "none.json")]) == 2,
       "census: a missing owed file exits 2 (could not look), never a verdict")


def t_install_refuses_framed_repeating_terrain(d):
    os.environ["ARTSTORE"] = os.path.join(d, "store")
    os.environ["ART_LEDGER_DIR"] = os.path.join(d, "ledger")
    os.environ["ART_SRC_ROOT"] = os.path.join(d, "src")
    os.environ["ART_SEAT"] = "BUILD"
    for k in ("RIMFLOW_SEAT", "AGENT_SEAT"):
        os.environ.pop(k, None)
    os.makedirs(os.path.join(d, "src", "FixtureMod", "Textures", "Terrain"))
    import artledger as L

    def pic(a, mode="RGB"):
        b = BytesIO()
        Image.fromarray(a, mode).save(b, "PNG")
        data = b.getvalue()
        L.store_put_bytes(data)
        return L.sha256_bytes(data), data

    mod, why = "src/FixtureMod", "delegated: art " + os.path.relpath(os.path.abspath(__file__), os.path.join(HERE, "..", "..", "..", ".."))
    s_framed, data_framed = pic(framed_of(tileable(seed=5)))
    try:
        L.install(mod, "Terrain/Surfaces/Ground.png", s_framed, why=why)
        ok(False, "install: a framed repeating terrain is refused")
    except L.Refused as e:
        ok("terrain_wrap.py heal" in str(e), "install: a framed repeating terrain is refused, with its repair: %s" % e)
    try:
        L.install(mod, "Terrain/Surfaces/Ground2.png", s_framed, owner_said="use this one")
        ok(False, "install: his words do not install a framed terrain either")
    except L.Refused:
        ok(True, "install: his words do not install a framed terrain either")
    src = os.path.join(d, "framed_in.png")
    open(src, "wb").write(data_framed)
    out = os.path.join(d, "framed_healed.png")
    TW.heal(src, out)
    healed = open(out, "rb").read()
    L.store_put_bytes(healed)
    r = L.install(mod, "Terrain/Surfaces/Ground.png", L.sha256_bytes(healed), why=why)
    ok(r["status"] == "installed", "install: the healed terrain installs")
    s_decal, _ = pic(decal_of(tileable(seed=6)), "RGBA")
    ok(L.install(mod, "Terrain/Debris/Flake.png", s_decal, why=why)["status"] == "installed",
       "install: a framed decal (real alpha) under Terrain/ installs")
    ok(L.install(mod, "Things/Item/Framed.png", s_framed, why=why)["status"] == "installed",
       "install: a framed picture outside Terrain/ installs (the guard reads only repeating ground)")


def main():
    d = tempfile.mkdtemp(prefix="st_terrain_wrap_")
    try:
        for t in (t_check_finds_frame_and_wrap, t_a_joint_on_the_repeat_is_no_line, t_heal_repairs_and_keeps_size_and_mode,
                  t_small_textures, t_manifest_corrupt_picture_exits_unmeasured,
                  t_manifest_reads_live_bytes_verdict_and_tiling, t_census_skips_decals_and_owed_rows,
                  t_install_refuses_framed_repeating_terrain):
            try:
                t(d)
            except Exception as e:  # noqa: BLE001  a missing function or a crash is a failed promise, not a stop
                ok(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(d, True)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
