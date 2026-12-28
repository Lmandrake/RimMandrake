#!/usr/bin/env python3
"""selftest_pack_fit.py — the bags go to the sides of a wider body, stay on a body that they fit, and stay in the picture."""
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_fit as PF  # noqa: E402


def pic(*boxes, colour=(90, 60, 40, 255)):
    im = Image.new("RGBA", (100, 100))
    for b in boxes:
        im.paste(colour, b)
    return im


def bags(im):
    return PF.box(im.crop((0, 0, 50, 100))), PF.box(im.crop((50, 0, 100, 100)))


FAILS = []


def check(ok, what, got):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else f"  [{got}]"))
    if not ok:
        FAILS.append(what)


pack = pic((40, 30, 48, 45), (52, 30, 60, 45))
got = bags(PF.fit(pic((20, 10, 80, 90)), pack))
check(got == ((16, 30, 24, 45), (26, 30, 34, 45)), "a wide body carries one bag on each edge", got)
got = bags(PF.fit(pic((44, 10, 56, 90)), pack))
check(got == bags(pack), "a body that the bags fit keeps them where they are", got)
got = bags(PF.fit(pic((48, 10, 52, 90)), pack))
check(got == bags(pack), "a narrower body never pulls the bags inward", got)
got = bags(PF.fit(pic((20, 10, 80, 90)).resize((200, 200)), pack))
check(got == ((16, 30, 24, 45), (26, 30, 34, 45)), "a body at a different resolution still puts each bag on its edge", got)
got = bags(PF.fit(pic((0, 10, 100, 90)), pack))
check(got == ((0, 30, 8, 45), (42, 30, 50, 45)), "a bag never leaves the picture", got)
got = PF.box(PF.fit(pic((20, 60, 80, 90)), pack))
check(got == PF.box(pack), "no body at the height of the bags: nothing moves", got)
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp) / "Animal"
    body = pic((20, 10, 80, 90))
    body.save(f"{base}_south.png")
    body.save(f"{base}_north.png")
    pack.save(f"{base}Pack_south.png")
    with patch("artledger.install_image", return_value={"status": "installed"}) as install:
        rc = PF.main(["fit", str(base)])
    check(rc == 1 and not install.called, "missing north Pack leaves south untouched", install.call_args_list)
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
sys.exit(1 if FAILS else 0)
