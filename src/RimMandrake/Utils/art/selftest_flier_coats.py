#!/usr/bin/env python3
"""selftest_flier_coats.py - a flier with a coat that has no flight frames of its own goes red.

  LIVE     every coat of every flier of ours has its frames (the excused kinds stand by name in flier_coats.EXCUSED), and the
           in-game patch reads the same file names as this check
  RED      on a made-up mod: a second coat with no frames, with one frame missing, and a female with a picture of her own and
           no prefix of her own are each named
  GREEN    a full set passes; a kind with no flip-book needs none; a coat that is the first coat again needs none
    python3 src/RimMandrake/Utils/art/selftest_flier_coats.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flier_coat_frames as FCF  # noqa: E402
import flier_coats as FC  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

fails = []
KIND = """<Defs><PawnKindDef><defName>RM_Test</defName>{book}<lifeStages><li><bodyGraphicData><texPath>A/T</texPath></bodyGraphicData>{her}
</li></lifeStages><alternateGraphics><li><texPath>{coat}</texPath></li></alternateGraphics></PawnKindDef></Defs>"""
BOOK = ("<flyingAnimationFramePathPrefix>A/T_Flying_</flyingAnimationFramePathPrefix>"
        "<flyingAnimationFrameCount>2</flyingAnimationFrameCount>")
HER = "<femaleGraphicData><texPath>A/F</texPath></femaleGraphicData>"


def ok(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name, extra if not cond else "")
    if not cond:
        fails.append(name)


def case(d: Path, frames, coat="A/V", book=BOOK, her=""):
    src = d / "src"
    mod = src / "RimMandrake/M"
    (mod / "Defs").mkdir(parents=True, exist_ok=True)
    (mod / "Textures/A").mkdir(parents=True, exist_ok=True)
    for p in (mod / "Textures/A").glob("*.png"):
        p.unlink()
    (mod / "Defs/k.xml").write_text(KIND.format(book=book, her=her, coat=coat))
    for f in frames:
        (mod / f"Textures/{f}.png").write_bytes(b"")
    return FC.missing(src)[0]


def main() -> int:
    bad, rows = FC.missing()
    lost = FC.MUST_SEE - {c.kind for c in rows}
    ok("the scan sees the known second coats", not lost, lost)
    ok("every coat of every flier has flight frames of its own", not bad, bad)
    cs = (FC.REPO / "src/RimMandrake/CreatureBehaviors/Source/RM_CoatFlight.cs").read_text(encoding="utf-8")
    ok("the patch and the check read the same file names", f'Suffix = "{FC.SUFFIX}"' in cs
       and all(f'"_{f}"' in cs for f in FC.FACINGS))
    full = [f"A/V_Flying_{n}_{f}" for n in (1, 2) for f in FC.FACINGS]
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        r = case(d, [])
        ok("a second coat with no frames is named", len(r) == 1 and "A/V" in r[0], r)
        r = case(d, full[:-1])
        ok("one missing frame is named", len(r) == 1 and "2_south" in r[0], r)
        ok("a full set passes", case(d, full) == [])
        r = case(d, full, her=HER)
        ok("a female with her own picture and no prefix is named", len(r) == 1 and "A/F" in r[0], r)
        ok("a kind with no flip-book needs no frames", case(d, [], book="") == [])
        ok("a coat that is the first coat again needs none", case(d, [], coat="A/T") == [])
        fem_book = BOOK + "<flyingAnimationFramePathPrefixFemale>A/F_f_Flying_</flyingAnimationFramePathPrefixFemale>"
        fem_full = [f"A/F_f_Flying_{n}_{f}" for n in (1, 2) for f in FC.FACINGS]
        r = case(d, full + fem_full[:-1], book=fem_book, her=HER)
        ok("a female with a prefix and one missing frame is named", len(r) == 1 and "A/F_f_Flying_" in r[0] and "2_south" in r[0], r)
        ok("a female with a distinct prefix and all frames passes", case(d, full + fem_full, book=fem_book, her=HER) == [])
        FC.EXCUSED["RM_Test"] = "selftest"
        try:
            ok("an excused kind with a dimorphic female and no prefix passes", case(d, [], her=HER) == [])
        finally:
            FC.EXCUSED.pop("RM_Test", None)
    _check_git_tracked(full)
    _check_coat_frames()
    print(f"{'FAIL' if fails else 'PASS'} flier coats: {len(rows)} second coats looked at, {len(fails)} failed")
    return 1 if fails else 0


def _check_git_tracked(full):
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        src = repo / "src"
        mod = src / "RimMandrake/M"

        def git(*args):
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                           check=True, capture_output=True)

        git("init", "-q")
        case(repo, full)
        git("add", ".")
        git("commit", "-q", "-m", "init")
        target = mod / f"Textures/{full[-1]}.png"
        target.unlink()
        r = FC.missing(src)[0]
        ok("an unstaged deleted coat frame is named", len(r) == 1 and "2_south" in r[0], r)
        git("checkout", "--", ".")
        git("sparse-checkout", "set", "--no-cone", "/*", "!*.png")
        ok("a slim checkout with all committed frames passes", FC.missing(src)[0] == [])
        git("sparse-checkout", "disable")
        git("rm", "-q", str(target.relative_to(repo)))
        git("commit", "-q", "-m", "drop one frame")
        git("sparse-checkout", "set", "--no-cone", "/*", "!*.png")
        r = FC.missing(src)[0]
        ok("a slim checkout with one frame never committed is named", len(r) == 1 and "2_south" in r[0], r)


def _rgba(size, color):
    a = np.zeros((size, size, 4), dtype=np.float32)
    m = size // 6
    a[m:size - m, m:size - m] = color
    return a


def _check_coat_frames():
    first = _rgba(24, (180, 90, 40, 255))
    second_big = _rgba(48, (40, 120, 200, 255))
    try:
        coat_map = FCF.Coat(first, second_big)
        painted = coat_map.paint(first)
        ok("flier_coat_frames fits coats of different canvas sizes",
           painted.shape == first.shape and painted[12, 12, 2] > painted[12, 12, 0], painted[12, 12])
    except Exception as e:
        ok("flier_coat_frames fits coats of different canvas sizes", False, f"{type(e).__name__}: {e}")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        tex = root / "Textures/A"
        tex.mkdir(parents=True)
        out = root / "out"
        out.mkdir()
        Image.fromarray(first.astype(np.uint8)).save(tex / "T_east.png")
        Image.fromarray(first.astype(np.uint8)).save(tex / "T_Flying_1_east.png")
        Image.fromarray(_rgba(24, (40, 120, 200, 255)).astype(np.uint8)).save(tex / "F_east.png")
        c = FC.Coat("RM_Test", "A/T", "A/F", "A/T_Flying_", 1, root, "A/F_f_Flying_", "k.xml")
        FCF.make((c, "east", out))
        ok("flier_coat_frames names female output frames from coat.own",
           (out / "F_f_Flying_1_east.png").is_file() and not (out / "F_Flying_1_east.png").exists(),
           sorted(p.name for p in out.iterdir()))


if __name__ == "__main__":
    sys.exit(main())
