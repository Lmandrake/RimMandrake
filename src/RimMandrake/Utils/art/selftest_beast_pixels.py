#!/usr/bin/env python3
"""selftest_beast_pixels.py - a beast whose picture is too small for its size is listed, and no other.

A small made-up repo in a temporary folder: no repo art, no game. Exit 0 = all pass, 1 = a check failed."""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beast_pixels as B  # noqa: E402

FAILS: list[str] = []


def want(ok: bool, what: str, detail="") -> None:
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else f"  [{str(detail)[:400]}]"))
    if not ok:
        FAILS.append(what)


def stage(tex: str, size, more: str = "") -> str:
    return f"<li><bodyGraphicData><texPath>{tex}</texPath><drawSize>{size}</drawSize></bodyGraphicData>{more}</li>"


DEFS = f"""<Defs>
<PawnKindDef Name="Base" Abstract="True"><lifeStages>{stage('b/Child', 10)}</lifeStages></PawnKindDef>
<PawnKindDef ParentName="Base"><defName>T_Child</defName></PawnKindDef>
<PawnKindDef><defName>T_Big</defName><lifeStages>{stage('b/Big', 2)}{stage('b/Big', 8)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Full</defName><lifeStages>{stage('b/Full', 30)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Small</defName><lifeStages>{stage('b/Small', 2)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Grown</defName><lifeStages>{stage('b/Grown', 1)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Elsewhere</defName><lifeStages>{stage('game/Muffalo', 9)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Flyer</defName><flyingAnimationFramePathPrefix>b/Flyer_Flying_</flyingAnimationFramePathPrefix>
 <flyingAnimationDrawSize>1.5</flyingAnimationDrawSize><lifeStages>{stage('b/Flyer', 4)}</lifeStages></PawnKindDef>
<PawnKindDef><defName>T_Swimmer</defName><lifeStages>{stage('b/Swimmer', 4, '<swimmingGraphicData><texPath>b/Swimmer_Swimming</texPath><drawSize>4</drawSize></swimmingGraphicData>')}</lifeStages></PawnKindDef>
</Defs>"""
PATCH = """<Patch><Operation Class="PatchOperationReplace"><xpath>Defs/PawnKindDef[defName="T_Grown"]/lifeStages/li/bodyGraphicData/drawSize</xpath>
<value><drawSize>6</drawSize></value></Operation></Patch>"""
PICTURES = {"Child": 256, "Big": 512, "Full": 1024, "Small": 256, "Grown": 256, "Flyer": 512, "Flyer_Flying_1": 256, "Flyer_Flying_2": 256,
            "Swimmer": 512, "Swimmer_Swimming": 128}


def run(repo: Path, *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    B.REPO = repo
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = B.main(list(argv))
    return rc, out.getvalue()


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        repo, mod = Path(td), Path(td) / "src/Tier/Mod"
        for sub in ("Defs", "Patches", "Textures/b"):
            (mod / sub).mkdir(parents=True)
        (mod / "Defs/a.xml").write_text(DEFS)
        (mod / "Patches/p.xml").write_text(PATCH)
        for name, n in PICTURES.items():
            for f in ("east", "south", "north"):
                Image.new("RGBA", (n, n)).save(mod / f"Textures/b/{name}_{f}.png")
        Image.new("RGBA", (64, 64)).save(mod / "Textures/b/Full_eastm.png")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)

        rc, txt = run(repo, "--json", "--all")
        rows = {(r["beast"], r["picture"]): r for r in json.loads(txt)}
        state = {k[1]: r["state"] for k, r in rows.items()}
        want(rc == 1, "a short picture makes the program exit 1", rc)
        want(state.get("b/Big") == "SHORT" and rows["T_Big", "b/Big"]["squares"] == 8, "the largest life stage counts, not the baby", rows.get(("T_Big", "b/Big")))
        want(state.get("b/Child") == "SHORT", "a size that stands on the parent def is read", state)
        want(state.get("b/Grown") == "SHORT", "a size that a patch gives is read: the def alone would pass", state)
        want(state.get("b/Flyer_Flying_*") == "SHORT" and rows["T_Flyer", "b/Flyer_Flying_*"]["squares"] == 6, "a flight frame is drawn at stage x number", state)
        want(state.get("b/Swimmer_Swimming") == "SHORT" and state.get("b/Swimmer") == "OK", "a swimming picture is judged on its own", state)
        want(state.get("b/Full") == "CEILING", "stays green: 1024 is the most the rule asks; a colour mask is no picture", state)
        want(state.get("b/Small") == "OK", "stays green: a small beast with a small file", state)
        want(state.get("game/Muffalo") == "NO FILE", "a picture that we do not ship is not measured, and says so", state)
        want(run(repo, "T_Small")[0] == 0, "stays green: a named beast that is right exits 0")
        want(run(repo, "T_Nobody")[0] == 2, "a name that fits no beast exits 2, not 0")
        (mod / "Defs/broken.xml").write_text("<Defs><PawnKindDef></Defs>")
        want(run(repo, "T_Small")[0] == 2, "a def file that cannot be read exits 2, not 0")
    print(f"{'OK' if not FAILS else 'FAILED'}: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
