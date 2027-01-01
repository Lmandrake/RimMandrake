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

if __name__ == "__main__":
    sys.exit(H.run("Graffiti", "lint_graffiti_defs.py", PLANTS, keep=("Textures",)))   # the awful-drawings check reads the pictures
