#!/usr/bin/env python3
"""Planted-defect selftest for lint_graffiti_defs.py: clean on the real mod and every mark in the repo, then one planted defect at a time.

    python3 src/RimMandrake/Graffiti/selftest_graffiti_lint.py
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modpack_lint_harness as H  # noqa: E402

D = "Defs/ThingDefs_Graffiti.xml"
G = "Defs/ThingDefs_GraffitiMemeGlyphs.xml"
M = "Source/RM_GraffitiMod.cs"
PLANTS = [
    ("form is not an enum name", D, "<form>Tag</form>", "<form>Tagg</form>", "gr-ext"),
    ("negative pool weight", D, "<poolWeight>", "<poolWeight>-", "gr-ext"),
    ("awful drawings in a folder with no picture", D, "RM_Graffiti_Piece_Awful<", "RM_Graffiti_Piece_Awfull<", "gr-ext"),
    ("minArtistic far too high", D, "<minArtistic>4</minArtistic>", "<minArtistic>60</minArtistic>", "gr-ext"),
    ("thingClass back to plain Filth", D, "<thingClass>RimMandrake.Graffiti.Filth_Mark</thingClass>", "<thingClass>Filth</thingClass>", "gr-class"),
    ("category not Filth", D, "<category>Filth</category>", "<category>Item</category>", "gr-class"),
    ("slider wider than the kernel clamp", M, "list.Slider(paintIntervalTicks, 60f, 1000f)", "list.Slider(paintIntervalTicks, 0f, 1000f)", "gr-slider"),
    ("default outside the clamp", M, "public static int paintIntervalTicks = 250;", "public static int paintIntervalTicks = 5000;", "gr-slider"),
    ("kernel imports Verse", "Source/Kernel/RM_GraffitiKernel.cs", "using System;", "using System;\nusing Verse;", "gr-kernel-pure"),
    ("kernel missing from the csproj", "Source/Graffiti.csproj", '<Compile Include="Kernel\\RM_GraffitiKernel.cs" />', "", "compile-listed"),
    ("graphicClass names Graphic_Linked directly (ResolveIcon NRE)", D, "<graphicClass>Graphic_Random</graphicClass>", "<graphicClass>Graphic_Linked</graphicClass>", "linked-graphicclass"),
    ("settings key differs", M, 'Scribe_Values.Look(ref breachBiasEnabled, "breachBiasEnabled", true)', 'Scribe_Values.Look(ref breachBiasEnabled, "breachBias", true)', "settings-scribed"),
]

def check_sibling_awful_tex():
    """Regression: awfulTexPath in a sibling mod resolves against sibling mods' Textures/ while keeping --mod-dir isolated from real Graffiti."""
    import contextlib
    import io
    import shutil
    import tempfile
    import lint_graffiti_defs

    real_repo = lint_graffiti_defs.REPO
    real_graffiti = os.path.join(real_repo, "src", "RimMandrake", "Graffiti")
    tmp = tempfile.mkdtemp(prefix="graffiti_sibling_awful_")
    bad = 0
    try:
        fake_repo = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(fake_repo, "src", "RimMandrake"))
        os.makedirs(os.path.join(fake_repo, "src", "RimUtinni"))
        os.symlink(real_graffiti, os.path.join(fake_repo, "src", "RimMandrake", "Graffiti"))
        os.symlink(os.path.join(real_repo, "src", "RimUtinni", "SacredGraffiti"), os.path.join(fake_repo, "src", "RimUtinni", "SacredGraffiti"))

        sib = os.path.join(fake_repo, "src", "RimUtinni", "FakeSibling")
        os.makedirs(os.path.join(sib, "Defs"))
        png_dir = os.path.join(sib, "Textures", "Things", "Filth", "Art", "FakeSibling_Awful")
        os.makedirs(png_dir)
        png = os.path.join(png_dir, "awful_0.png")
        open(png, "wb").close()
        open(os.path.join(sib, "Defs", "FakeMark.xml"), "w", encoding="utf-8").write(
            '<?xml version="1.0" encoding="utf-8"?><Defs><ThingDef>'
            '<defName>RUT_FakeSiblingMark</defName>'
            '<thingClass>RimMandrake.Graffiti.Filth_Mark</thingClass>'
            '<category>Filth</category>'
            '<modExtensions><li Class="RimMandrake.Graffiti.ModExtension_Graffiti">'
            '<category>Mural</category><form>Piece</form>'
            '<awfulTexPath>Things/Filth/Art/FakeSibling_Awful</awfulTexPath>'
            '</li></modExtensions></ThingDef></Defs>\n'
        )

        def run_lint(mod_dir):
            buf = io.StringIO()
            old_repo = lint_graffiti_defs.REPO
            lint_graffiti_defs.REPO = fake_repo
            try:
                with contextlib.redirect_stdout(buf):
                    rc = lint_graffiti_defs.main(["--mod-dir", mod_dir, "--quiet"])
            finally:
                lint_graffiti_defs.REPO = old_repo
            return rc, buf.getvalue()

        rc, out = run_lint(real_graffiti)
        ok1 = rc == 0
        print(("ok   " if ok1 else "FAIL ") + "sibling mod awfulTexPath in its own Textures/ is clean"
              + ("" if ok1 else " | " + " / ".join(l for l in out.splitlines() if l.startswith("ERROR"))))
        bad += not ok1

        os.remove(png)
        rc, out = run_lint(real_graffiti)
        ok2 = rc == 1 and any(l.startswith("ERROR gr-ext:") and "FakeSibling_Awful" in l for l in out.splitlines())
        print(("ok   " if ok2 else "FAIL ") + "sibling mod awfulTexPath with no png fails"
              + ("" if ok2 else f" | rc={rc} out={out.strip()}"))
        bad += not ok2

        open(png, "wb").close()
        no_tex = os.path.join(tmp, "RimMandrake", "Graffiti")
        shutil.copytree(real_graffiti, no_tex, ignore=shutil.ignore_patterns("Textures", "Assemblies", "__pycache__", "obj", "bin", "Languages", "About"))
        shared = os.path.join(real_repo, "src", "RimMandrake", "_Shared")
        if os.path.isdir(shared):
            shutil.copytree(shared, os.path.join(tmp, "RimMandrake", "_Shared"))
        rc, out = run_lint(no_tex)
        ok3 = rc == 1 and any(l.startswith("ERROR gr-ext:") and "RM_Graffiti_Piece_Awful" in l for l in out.splitlines())
        print(("ok   " if ok3 else "FAIL ") + "--mod-dir Graffiti without awfulTexPath pngs stays isolated from real"
              + ("" if ok3 else f" | rc={rc} out={out.strip()}"))
        bad += not ok3
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


if __name__ == "__main__":
    rc = H.run("Graffiti", "lint_graffiti_defs.py", PLANTS, keep=("Textures",))   # the awful-drawings check reads the pictures
    rc2 = check_sibling_awful_tex()
    sys.exit(1 if (rc or rc2) else 0)
