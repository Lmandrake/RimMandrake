#!/usr/bin/env python3
"""gen_races_mod.py keeps the species-head redraw (SPECIES_HEADS_REDRAW_GREY_FOR_TINT) on a re-run.

The redraw made two changes that live only in the committed mod, and a re-run of the generator rebuilds heads, genes and
textures from the donor mods:
  1. DEFS: the Togruta and Dathomirian head bases lose `useSkinShader false` + `shaderType CutoutComplex`, and the
     montrals gene draws in the skin colour with the skin shader (species_heads_redraw.py wire). The generator must
     make the same edit on the donor text, or a re-run puts the heads back on CutoutComplex with their colour masks.
  2. TEXTURES: the redrawn head pictures (and the retired colour masks) are ours now. copy_textures must not copy the
     donor bytes over them.
Offline: no donor mod, no def dump.
"""
import os
import sys
import tempfile
import types
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_races_mod as g  # noqa: E402

# which heads are redrawn is read from the installed pictures, and it grows; the test pins it
_driver = g._species_heads_redraw()
_sets = [s for s in _driver.sets() if s["species"] not in ("Nikto", "Bith")] + [
    dict(target_def="RSW_Planted", tex="x", module="head", species="Planted")]
_driver.redrawn_sets = lambda: _sets

fails = 0


def check(what, ok, detail=None):
    global fails
    print(("PASS " if ok else "FAIL ") + what + ("" if ok or detail is None else f"  ({detail})"))
    fails += 0 if ok else 1


def head_base(name, keep_tags=True):
    inner = "<useSkinShader>false</useSkinShader><shaderType>CutoutComplex</shaderType>" if keep_tags else ""
    return ET.fromstring(
        f'<HeadTypeDef Name="{name}" ParentName="AverageBase" Abstract="True"><modExtensions>'
        f'<li Class="TabulaRasa.DefModExt_HeadTypeStuff">{inner}</li></modExtensions></HeadTypeDef>')


def montrals(donor=True):
    node = ("<colorType>Hair</colorType><parentTagDef>Head</parentTagDef><shaderTypeDef>CutoutComplex</shaderTypeDef>"
            if donor else "<colorType>Skin</colorType><parentTagDef>Head</parentTagDef>"
                          "<useSkinShader>true</useSkinShader><useRottenColor>true</useRottenColor>")
    return ET.fromstring(
        "<GeneDef><defName>RSW_TogrutaMontrals</defName><renderNodeProperties><li>"
        "<nodeClass>PawnRenderNode_AttachmentHead</nodeClass>"
        f"<texPath>RimMandrakeSW/OR/OuterRim/Genes/Headbone/Montrals</texPath>{node}</li></renderNodeProperties>"
        "</GeneDef>")


def tags(e):
    li = e.find("modExtensions/li")
    return [(c.tag, c.text) for c in li]


# --- 1. defs
for base in ("RimMandrake_TogrutaHeadBase", "RimMandrake_DathomirianHeadBase"):
    e = head_base(base)
    g.apply_overrides({"HeadTypeDef": [e]}, set())
    check(f"{base}: donor useSkinShader false + CutoutComplex removed", tags(e) == [], tags(e))
    again = head_base(base, keep_tags=False)
    g.apply_overrides({"HeadTypeDef": [again]}, set())
    check(f"{base}: an already-wired base stays wired", tags(again) == [], tags(again))
nikto = head_base("RSW_Nikto")
g.apply_overrides({"HeadTypeDef": [nikto]}, set())
check("a head kept off the skin shader (RSW_Nikto) keeps both tags",
      tags(nikto) == [("useSkinShader", "false"), ("shaderType", "CutoutComplex")], tags(nikto))
planted = head_base("RSW_Planted")
g.apply_overrides({"HeadTypeDef": [planted]}, set())
check("a head of ours takes the skin shader without a hand-kept list", tags(planted) == [], tags(planted))
other = head_base("RimMandrake_NoSuchHeadBase")
g.apply_overrides({"HeadTypeDef": [other]}, set())
check("another head base keeps its shaderType (only useSkinShader false goes)",
      tags(other) == [("shaderType", "CutoutComplex")], tags(other))

for donor in (True, False):
    m = montrals(donor)
    g.apply_overrides({"GeneDef": [m]}, set())
    li = m.find("renderNodeProperties/li")
    got = {c.tag: c.text for c in li}
    check(f"montrals ({'donor' if donor else 'already wired'}): skin colour, skin shader, no CutoutComplex",
          got.get("colorType") == "Skin" and got.get("useSkinShader") == "true"
          and got.get("useRottenColor") == "true" and "shaderTypeDef" not in got
          and [c.tag for c in li].count("useSkinShader") == 1, got)

# --- 2. textures: copy_textures copies no donor bytes over a redrawn head, a montrals facing or a retired mask
with tempfile.TemporaryDirectory() as tmp:
    donor = Path(tmp) / "donor"
    rels = ["Things/Pawn/Humanlike/Heads/Bothan/Female_Bothan_south.png",
            "Things/Pawn/Humanlike/Heads/Togruta/Female_Togruta0_southm.png",
            "OuterRim/Genes/Headbone/Montrals_east.png",
            "Things/Pawn/Humanlike/Heads/Nikto/Nikto_Head_south.png"]
    for r in rels:
        (donor / r).parent.mkdir(parents=True, exist_ok=True)
        (donor / r).write_bytes(b"donor")
    texidx = {"OR": {r[:-4].lower(): str(donor / r) for r in rels}}
    texhits = {("OR", "Things/Pawn/Humanlike/Heads/Bothan/Female_Bothan"),
               ("OR", "Things/Pawn/Humanlike/Heads/Togruta/Female_Togruta0"),
               ("OR", "OuterRim/Genes/Headbone/Montrals"),
               ("OR", "Things/Pawn/Humanlike/Heads/Nikto/Nikto_Head")}
    copied = []

    class FakeWriter:
        def __init__(self, *_a, **_k):
            pass

        def copy(self, src, dst):
            copied.append(Path(dst).relative_to(Path(tmp) / "out" / "Textures").as_posix())
            return True

        def report(self):
            pass

    saved = (g.DONORS, g.OUT, sys.modules.get("artwrite"))
    g.DONORS = {"OR": dict(tex=[str(donor)])}
    g.OUT = str(Path(tmp) / "out")
    sys.modules["artwrite"] = types.SimpleNamespace(TextureWriter=FakeWriter)
    try:
        g.copy_textures(texhits, texidx)
    finally:
        g.DONORS, g.OUT = saved[0], saved[1]
        if saved[2] is None:
            sys.modules.pop("artwrite", None)
        else:
            sys.modules["artwrite"] = saved[2]
    check("copy_textures still copies a head that is not redrawn (Nikto)",
          copied == ["RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/Nikto/Nikto_Head_south.png"], copied)

print(f"selftest_gen_races_skin_heads: {fails} failed")
sys.exit(1 if fails else 0)
