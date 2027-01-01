#!/usr/bin/env python3
"""selftest_flyer_size_census.py - a flyer that is far larger or smaller in the air than on the ground is caught.

Planted defs, no game and no repo art; then the defs of src/ themselves. Exit 0 = all pass, 1 = a check failed."""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flyer_size_census as C  # noqa: E402

FAILS: list[str] = []


def want(ok: bool, what: str) -> None:
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def kind(number: str, flag: str, sizes, colours=None, inherit="true", female=None) -> ET.Element:
    li = ""
    for i, s in enumerate(sizes):
        c = f"<color>{colours[i]}</color>" if colours else ""
        li += f"<li><bodyGraphicData><drawSize>{s}</drawSize>{c}</bodyGraphicData>"
        li += f"<femaleGraphicData><drawSize>{female}</drawSize></femaleGraphicData>" if female else ""
        li += "</li>"
    return ET.fromstring(f"<PawnKindDef><flyingAnimationFramePathPrefix>x</flyingAnimationFramePathPrefix>"
                         f"<flyingAnimationDrawSize>{number}</flyingAnimationDrawSize>"
                         f"<flyingAnimationDrawSizeIsMultiplier>{flag}</flyingAnimationDrawSizeIsMultiplier>"
                         f"<flyingAnimationInheritColors>{inherit}</flyingAnimationInheritColors>"
                         f"<lifeStages>{li}</lifeStages></PawnKindDef>")


def planted_repo() -> None:
    """main() on a planted repo: a flyer on a parent def is judged, a broken def file is named and exits 2."""
    stages = "<lifeStages><li><bodyGraphicData><drawSize>1.0</drawSize></bodyGraphicData></li></lifeStages>"
    prefix = "<flyingAnimationFramePathPrefix>x</flyingAnimationFramePathPrefix>"
    defs = (f'<Defs><PawnKindDef Name="P" Abstract="True"><flyingAnimationDrawSize>8.52</flyingAnimationDrawSize></PawnKindDef>'
            f'<PawnKindDef Name="Q" ParentName="P" Abstract="True">{prefix}</PawnKindDef>'
            f'<PawnKindDef ParentName="P"><defName>T_Number</defName>{prefix}{stages}</PawnKindDef></Defs>')
    # the child in its own file, read before its parents
    child = f'<Defs><PawnKindDef ParentName="Q"><defName>T_Prefix</defName>{stages}</PawnKindDef></Defs>'
    keep = C.REPO
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "src/Tier/Mod/Defs"
        d.mkdir(parents=True)
        (d / "b_parents.xml").write_text(defs)
        (d / "a_child.xml").write_text(child)

        def run() -> tuple[object, str]:
            out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out):
                    return C.main([]), out.getvalue()
            except Exception as e:  # noqa: BLE001 - a crash is a red check, named
                return type(e).__name__, out.getvalue()

        C.REPO = Path(td)
        try:
            rc, txt = run()
            want(rc == 1 and "OFF T_Number:" in txt, f"planted: a number that stands on a parent def is red (rc {rc})")
            want("OFF T_Prefix:" in txt, "planted: a flyer whose prefix stands on a parent def is judged")
            want("2 flyers," in txt, "an abstract parent is no flyer")
            (d / "broken.xml").write_text("<Defs><PawnKindDef></Defs>")
            rc, txt = run()
            want(rc == 2 and "UNMEASURED" in txt and "broken.xml" in txt,
                 f"planted: a def file that cannot be read is named and exits 2 (rc {rc})")
        finally:
            C.REPO = keep


def main() -> int:
    grey = ["(255,255,255)", "(254,254,254)", "(253,253,253)"]
    bad = lambda pk: C.faults(C.sizes(pk))  # noqa: E731
    rows = C.sizes(kind("1.6", "false", [1.6, 3.0, 4.5]))
    want(abs(rows[-1][2] - 7.2) < 1e-9, "the soorrak's numbers give the 7.2 squares that were seen in the game")
    want(not bad(kind("1.6", "false", [1.6, 3.0, 4.5])), "stays green: a plain factor on every stage")
    want(not bad(kind("1.7", "false", [0.45, 0.75, 0.87])),
         "stays green: the game's own duck")
    want(len(bad(kind("8.52", "false", [2.735, 8.205, 10.94]))) == 3, "planted: squares written as the number (tibidee) is red")
    want(bool(bad(kind("1.0", "true", [1.939, 3.877, 6.785], grey))), "planted: the flag multiplies a large stage twice (dactillion) is red")
    want(bool(bad(kind("1.25", "true", [0.15, 0.22, 0.3], grey))), "planted: the flag shrinks a small stage (dustflutter) is red")
    want(bool(bad(kind("1.0", "true", [0.5, 1.0, 2.0], inherit="false"))), "planted: every stage takes the baby's frame size is red")
    want([r[1:] for r in C.sizes(kind("1.5", "false", [1.0], female="3.0"))] == [(1.0, 1.5), (3.0, 4.5)],
         "the female picture is read on her own size")
    planted_repo()
    found = C.kinds()
    want(bool(found), f"the flyers of src/ are found ({len(found)})")
    off = {d: f for d, _p, pk in found if (f := bad(pk))}
    want(not off, f"every flyer of src/ is about its own size in the air {list(off.items())[:4] if off else ''}")
    print(f"{'OK' if not FAILS else 'FAILED'}: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
