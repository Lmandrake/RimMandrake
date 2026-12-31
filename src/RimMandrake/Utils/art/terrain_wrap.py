#!/usr/bin/env python3
"""terrain_wrap.py - does a terrain texture repeat without a visible line, and repair it when it does not.

The game repeats a terrain file edge to edge across the map. Our regenerated terrain renders of 2026-11 carried a 1-px
dark frame on all four edges (none of the donor files did), which draws a thin grid line at every repeat, and some had
a content step at the wrap. Measured on the 15 Alpha Biomes polluted grounds (RIMMANDRAKE_JUDGE_THIRTY_TWO_ALPHA_
RENDERS_THEIR_MAKER_PASSED_BY_EYE): edge rows 3-26 levels darker than their neighbours; wrap step up to 6x the
interior pixel step. Donor textures: frame 0-2, wrap 1.0-1.2x.

    terrain_wrap.py check <png>...              exit 1 when any file has a frame or a wrap step (prints why)
    terrain_wrap.py heal <in.png> <out.png>     remove the frame and cross-fade the wrap (same size and mode)
    terrain_wrap.py manifest <json>             exit 1 unless every row's live bytes are the recorded bytes, the
                                                verdict is KEEP, and a terrain row passes `check` (a row on a mod the
                                                owner holds passes unmeasured when it names its stored repair).
                                                Exit 1 also when the manifest is missing; 2 when a picture cannot be read
    terrain_wrap.py census [--owed <json>]      every repeating ground the repo tracks (src/Rim*/*/Textures/Terrain/
                                                **.png, decals skipped): exit 1 when one has a frame or a wrap step and
                                                no owed row covers it; 2 when a picture or the owed file cannot be read.
                                                An owed row {path, sha256, why, item, repair_store_sha?} covers a
                                                file only while its live bytes are the recorded bytes and it names the
                                                stop that is not ours (his keep, a pipe off) and the ledger item that
                                                holds the work

A decal is a picture with real alpha (more than DECAL_ALPHA_SHARE of its pixels below full alpha): it is drawn once,
never tiled, so a frame on it draws no grid. `install_refusal` is the seam guard that artledger.install runs on every
picture it writes under Textures/Terrain/ (page design/specs/terrain-wrap/boundary.md).

The checks see only the frame and the wrap join. A line the repair itself draws INSIDE the file (the 2026-11-26 first
repair blended toward a half-shifted copy and drew the old wrap seam at the midline of each border band) is not seen:
look at a 2x2 tile of a repair before you install it.

`heal`: the outer row and column take their inner neighbours, then on each axis the last B px (B = width / 8) are
cross-faded onto the first B px with a contrast-preserving blend ((1-s)(a1-mu) + s(a2-mu) over sqrt((1-s)^2 + s^2)),
giving a file B px shorter that wraps by construction, resized back with Lanczos (a 12.5 % upscale).
"""
import hashlib
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

FRAME_MAX = 2.0   # luminance levels an edge row/column may sit below its neighbour (donors: 0-2; our frames: 3-26)
WRAP_MAX = 1.5    # wrap step over the interior neighbour step (donors 0.97-1.22; repaired 0.97-1.23; broken 1.6-6.2)
LAID_LINES = 8    # so many steps inside a picture, as strong as the step at its edge, make that edge a joint of a laid floor
LAID_SLACK = 1.25 # the paint of one joint differs from the next
DECAL_ALPHA_SHARE = 0.01   # share of pixels below full alpha that makes a decal (FlowWorks debris flakes: 0.986-1.0;
                           # every opaque ground in the repo: 0.0, measured 2026-12-02 over the 74 Terrain files)
CENSUS_GLOB = "src/Rim*/*/Textures/Terrain/**"


def _lum(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(float).mean(axis=2)


def frame_step(a):
    steps = []
    for rows in (a, a.T):
        if len(rows) > 1:
            steps.extend((rows[1].mean() - rows[0].mean(), rows[-2].mean() - rows[-1].mean()))
    return max(steps, default=0.0)


def wrap_ratio(a):
    wrap, inner = 0.0, 0.0
    for rows in (a, a.T):
        if len(rows) > 1:
            wrap += abs(rows[0] - rows[-1]).mean()
            inner += abs(np.diff(rows, axis=0)).mean()
    return wrap / inner if inner else 0.0


def laid(a):
    """(frame, wrap): is the step at the edge one of the picture's own lines? A laid floor (planks, slabs, bricks) has a joint on the repeat, as strong
    as the joints inside it. True when, on each axis, LAID_LINES or more steps inside the picture are about as strong as the step at the edge."""
    frame = wrap = True
    for rows in (a, a.T):
        if len(rows) < 2 * LAID_LINES:
            return False, False
        mean, step = rows.mean(1), np.sort(abs(np.diff(rows, axis=0)).mean(1))[-LAID_LINES]
        line = np.sort(abs(np.diff(mean[1:-1])))[-LAID_LINES]
        frame &= max(mean[1] - mean[0], mean[-2] - mean[-1]) <= max(FRAME_MAX, LAID_SLACK * line)
        wrap &= abs(rows[0] - rows[-1]).mean() <= LAID_SLACK * step
    return frame, wrap


def problems(p):
    a = _lum(p)
    out = []
    f, r = frame_step(a), wrap_ratio(a)
    f_laid, r_laid = laid(a) if f > FRAME_MAX or r > WRAP_MAX else (False, False)
    f, r = 0.0 if f_laid else f, 0.0 if r_laid else r
    if f > FRAME_MAX:
        out.append("frame: edge rows %.1f levels darker than their neighbours (max %.1f)" % (f, FRAME_MAX))
    if r > WRAP_MAX:
        out.append("wrap: step at the join %.2fx the interior step (max %.2f)" % (r, WRAP_MAX))
    return out


def is_decal(src):
    """True when the picture has real alpha (a sprite drawn once), so it never repeats edge to edge."""
    a = np.asarray(Image.open(src).convert("RGBA"))[..., 3]
    return bool((a < 255).mean() > DECAL_ALPHA_SHARE)


def install_refusal(rel, data):
    """'' when `data` may be installed at Textures/<rel>; else why not, with the repair. Only an opaque picture under
    Terrain/ is read; a picture this gate cannot open is not its call (placeholder_refusal reads the same way)."""
    if not rel.replace("\\", "/").lstrip("/").startswith("Terrain/"):
        return ""
    try:
        if is_decal(io.BytesIO(data)):
            return ""
        pr = problems(io.BytesIO(data))
    except Exception:                                  # noqa: BLE001  not a readable image: not this gate's call
        return ""
    if not pr:
        return ""
    return ("%s: a repeating terrain must wrap without a line, and this one would draw a grid line at every repeat "
            "(%s). Repair: python3 src/RimMandrake/Utils/art/terrain_wrap.py heal <in.png> <out.png>, look at a 2x2 "
            "tile of <out.png>, then install <out.png>" % (rel, "; ".join(pr)))


def _axis_fade(a):
    width = a.shape[1]
    B = min(max(8, width // 8), width // 2)
    if B == 0:
        return a
    W = width - B
    mu = a.reshape(-1, a.shape[-1]).mean(0)
    s = (np.arange(B) + 0.5) / B
    s = (s * s * (3 - 2 * s)).reshape((1, B, 1))
    a1, a2 = a[:, W:W + B], a[:, :B]
    out = a[:, :W].copy()
    out[:, :B] = mu + ((1 - s) * (a1 - mu) + s * (a2 - mu)) / np.sqrt((1 - s) ** 2 + s ** 2)
    return out


def heal(src, dst):
    im = Image.open(src)
    mode, (w, h) = im.mode, im.size
    a = np.asarray(im.convert("RGBA" if "A" in mode else "RGB")).astype(float).copy()
    if h > 1:
        a[0], a[-1] = a[1].copy(), a[-2].copy()
    if w > 1:
        a[:, 0], a[:, -1] = a[:, 1].copy(), a[:, -2].copy()
    b = _axis_fade(a)
    b = np.swapaxes(_axis_fade(np.swapaxes(b, 0, 1)), 0, 1)
    b = np.clip(b, 0, 255)
    chans = [np.asarray(Image.fromarray(b[..., i].astype(np.float32), "F").resize((w, h), Image.LANCZOS))
             for i in range(b.shape[2])]
    out = np.clip(np.stack(chans, -1) + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(out, "RGBA" if "A" in mode else "RGB").convert(mode).save(dst, optimize=True)


class Unreadable(Exception):
    pass


def _bytes(root, rel):
    """The live bytes of a repo picture: the working file, else the blob at HEAD (a slim clone has no media on disk;
    git fetches the blob on demand). -> bytes, or raises Unreadable."""
    p = os.path.join(root, rel)
    if os.path.exists(p):
        with open(p, "rb") as f:
            return f.read()
    r = subprocess.run(["git", "-C", root, "cat-file", "blob", "HEAD:" + rel], capture_output=True, timeout=300)
    if r.returncode:
        raise Unreadable("%s: not on disk and not in git HEAD (%s)" % (rel, r.stderr.decode(errors="replace").strip()))
    return r.stdout


def check_manifest(path, root=None):
    """-> [problem lines]. Rows: {path, sha256, verdict, terrain, held?, repair_store_sha?}; paths relative to root."""
    root = root or _root()
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    out = []
    for r in rows:
        try:
            data = _bytes(root, r["path"])
        except OSError as e:
            raise Unreadable(f"{r['path']}: {e}") from e
        if hashlib.sha256(data).hexdigest() != r["sha256"]:
            out.append("%s: live bytes are not the judged bytes %s" % (r["path"], r["sha256"][:12]))
            continue
        if r.get("verdict") != "KEEP":
            out.append("%s: verdict %s" % (r["path"], r.get("verdict")))
        if r.get("terrain"):
            if r.get("held"):
                if not r.get("repair_store_sha"):
                    out.append("%s: held (%s) with no stored repair" % (r["path"], r["held"]))
                continue
            try:
                issues = problems(io.BytesIO(data))
            except (OSError, ValueError, Image.DecompressionBombError) as e:
                raise Unreadable(f"{r['path']}: {e}") from e
            out += ["%s: %s" % (r["path"], x) for x in issues]
    return out


def _tracked_terrain(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "--", CENSUS_GLOB], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise Unreadable("git ls-files in %s: %s" % (root, r.stderr.strip()))
    return [p for p in r.stdout.split("\n") if p.lower().endswith(".png")]


def census(root, paths=None, owed=None):
    """-> {"bad": [{path, problems}], "owed": [owed rows that cover a bad file], "decals": [paths], "clean": n}.
    `paths` are relative to root (default: every tracked PNG under CENSUS_GLOB). Raises Unreadable."""
    rows = {r["path"]: r for r in (owed or [])}
    out = {"bad": [], "owed": [], "decals": [], "clean": 0}
    for rel in (paths if paths is not None else _tracked_terrain(root)):
        data = _bytes(root, rel)
        if is_decal(io.BytesIO(data)):
            out["decals"].append(rel)
            continue
        pr = problems(io.BytesIO(data))
        if not pr:
            out["clean"] += 1
            continue
        row = rows.get(rel)
        if row and row.get("why") and row.get("item") and hashlib.sha256(data).hexdigest() == row.get("sha256"):
            out["owed"].append(row)
        else:
            out["bad"].append({"path": rel, "problems": pr})
    return out


def _root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))


def main(argv):
    if argv[:1] == ["check"] and argv[1:]:
        bad = 0
        for p in argv[1:]:
            pr = problems(p)
            bad += bool(pr)
            print("%s  %s" % ("BAD " if pr else "OK  ", p) + ("".join("\n      " + x for x in pr)))
        return 1 if bad else 0
    if argv[:1] == ["heal"] and len(argv) == 3:
        heal(argv[1], argv[2])
        print("; ".join(problems(argv[2])) or "OK  %s" % argv[2])
        return 0
    if argv[:1] == ["manifest"] and len(argv) == 2:
        if not os.path.exists(argv[1]):
            print("no manifest: %s" % argv[1])
            return 1
        try:
            out = check_manifest(argv[1])
        except Unreadable as e:
            print("UNMEASURED: %s" % e)
            return 2
        print("\n".join(out) or "OK  every row: judged bytes live, KEEP, terrain repeats clean")
        return 1 if out else 0
    if argv[:1] == ["census"] and argv[1:2] in ([], ["--owed"]) and len(argv) in (1, 3):
        owed = None
        if len(argv) == 3:
            try:
                with open(argv[2], encoding="utf-8") as f:
                    owed = json.load(f)["rows"]
            except (OSError, ValueError, KeyError) as e:
                print("UNMEASURED: owed file %s cannot be read (%s)" % (argv[2], e))
                return 2
        try:
            r = census(_root(), owed=owed)
        except Unreadable as e:
            print("UNMEASURED: %s" % e)
            return 2
        for b in r["bad"]:
            print("BAD   %s\n      %s" % (b["path"], "\n      ".join(b["problems"])))
        for o in r["owed"]:
            print("OWED  %s  (%s; held by %s)" % (o["path"], o["why"], o["item"]))
        print("census: %d bad, %d owed, %d clean, %d decals skipped" % (len(r["bad"]), len(r["owed"]), r["clean"],
                                                                         len(r["decals"])))
        return 1 if r["bad"] else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
