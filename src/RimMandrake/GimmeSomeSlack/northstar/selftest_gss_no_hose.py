#!/usr/bin/env python3
"""L22 no_hose_in_gss (GSS dense proofs 2026-11-12): the hose moved to FlowWorks, so Gimme Some Slack ships no hose.

The check: no def under Defs/ or Patches/ whose type (element tag), Class attribute or any field but prose (label, texPath,
topTexPath, texturePath, xpath ... all of them; description and the like skipped) names a hose, a reel or a pipe; no texture
file so named; no C# type so named under Source/; and no texture path in shipped C# (a string literal holding a "/", or a piece
of one built by concatenation, or a RM_/RSW_/RUT_ defName literal, under Source/ outside SelfTest/, which is its own project and never ships) that names one. XML is PARSED (comments and the About description that says where the
hose went are not defs). The shared draw-order table (_Shared/SlackGeometry/DrawOrder.cs: LayerHose, HoseQueue) is
compiled into the DLL but is not under this mod's Source/ and names an altitude, not a thing; it is not scanned.

Mutants, each in a temp copy of the mod (never the tree): a planted RM_HoseReel ThingDef, a planted texture, a planted
C# class, a planted Patches def, a texture inside a Hose/ folder and a comp named only by its Class attribute (both added by the
blind challenge of 2026-11-15, which saw them pass the old scan), a planted pipe ThingDef (blind cycle 2: the bar says "no pipe",
the old scan read hose|reel only), and three blind cycle 3 saw pass (a hose texture drawn from C# by a path literal, a pipe span
path built by concatenation, a ThingDef labelled "garden hose reel" under an innocent defName), and five blind cycle 4 saw pass (a
hose texture in a texture field the old tag list did not name, topTexPath; a reel texture in texturePath; a FlowWorks hose def type
under an innocent defName, named only by its element tag; an RM_HoseReel defName literal in C#, no "/" in it; a patch whose xpath
reaches into a hose reel's drawing) must each go red BY NAME; and five blind cycle 5 saw pass (a hose def under 1.6/Defs and a
hose texture under Common/, folders the game loads beside the root; a leftover assembly in Assemblies/ holding hose types; a
hose texture path joined from slash-free pieces; Mod Settings text saying the mod draws Mod Settings text saying the mod draws hoses); and two the 0.2.0 blind
cycle 1 saw pass (a FlowWorks hose picture copied in under an innocent name, read by its bytes; a def description promising a
hose, player text like the settings header that shipped one). A translation key is not a defName (nightly red of 2026-12-26: the
information card's "RM_GSS_Card_Pipes_Label" and "RM_GSS_Card_Whose_Label" read as hose defs): a RM_ literal is passed only when
this mod's own Keyed file declares the key AND the literal is translated on the spot, and the text that the Languages files
show the player is read for a promised hose instead. The clean copy, a hose
COMMENT and the slide-under setting's "pipe or hose port" text must stay green.
Exit 0 green, 1 red, 2 instrument broke (a mutant that never applied, or the clean copy read red).
"""
import contextlib
import hashlib
import io
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # the mod folder; this file sits in northstar/ so it never moves the mod hash
WORD = re.compile(r"hose|reel|pipe", re.I)   # the bar: "No hose, reel or pipe is drawn by this mod" (pipe added, blind cycle 2)
LIT = re.compile(r'"((?:[^"\\\n]|\\.)*)"')   # a C# string literal; one holding a "/" is (part of) a texture path
TYPE = re.compile(r"\b(?:class|struct|enum|interface|record)\s+(\w*(?:Hose|Reel|Pipe|hose|reel|pipe)\w*)")
# a defName literal by the naming scheme (RM_/RSW_/RUT_), e.g. DefDatabase lookups: no "/" in it (blind cycle 4)
DEFNAME = re.compile(r"^(?:RM|RSW|RUT)_\w+$")
# the literal is a translation key where it stands: "KEY".Translate(...)
TRANSLATED = re.compile(r"\s*\.\s*(?:Translate|TranslateSimple|CanTranslate)\s*\(")
# blind cycle 5: a hose or reel as a name part, never inside "those" (bare literals, assembly identifiers, player text)
HOSE_PART = re.compile(r"(?<![A-Za-z])(?i:hose|reel)|Hose|Reel")
# player-facing text that says this mod draws a hose or flexible pipe; text about a port (the slide-under setting) or
# naming FlowWorks (where the hose went) is not such a claim
CLAIM = re.compile(r"(?i)\bhoses?\b|\breels?\b|\bflexible pipes?\b")
# names compiled into the GSS DLL from the shared draw-order table (_Shared/SlackGeometry/DrawOrder.cs, altitudes, not
# things) and the legacy settings-file name LegacyName maps for FlowWorks to import (Core/LegacyName.cs)
ALLOWED_NAMES = {"HoseBaseLift", "HoseFittingLift", "HoseQueue", "HoseTopAltitude", "LayerHose", "FireHosesMod"}


def content_roots(mod):
    """The folders the game loads content from: the mod root, any version folder (1.6) or Common/ beside it, and every
    folder LoadFolders.xml names (blind cycle 5: a def under 1.6/Defs ships though no root scan sees it)."""
    roots = [mod] + sorted(d for d in mod.iterdir() if d.is_dir() and re.fullmatch(r"\d+\.\d+|Common", d.name))
    lf = mod / "LoadFolders.xml"
    if lf.is_file():
        try:
            for li in ET.parse(lf).getroot().iter("li"):
                if li.text and li.text.strip() not in ("/", ""):
                    roots.append(mod / li.text.strip().strip("/"))
        except ET.ParseError:
            pass
    seen, out = set(), []
    for r in roots:
        if r.is_dir() and r.resolve() not in seen:
            seen.add(r.resolve()); out.append(r)
    return out
# prose fields: they may say where the hose went; every other element's text is a def field and is read (blind cycle 4: the
# old fixed tag list missed topTexPath, texturePath and every modExtension field; label stays read, blind cycle 3)
PROSE = {"description", "jobString", "reportString", "letterText", "letterLabel", "tooltip", "text"}


FLOWWORKS_TEXTURES = HERE.parent / "FlowWorks" / "Textures"
_hose_pictures = {}


def hose_pictures():
    """sha256 -> path of every FlowWorks picture whose path names a hose, reel or pipe (0.2.0 blind cycle 1: a hose picture
    copied here under an innocent name passed every name scan). Empty = could not look; main() stops on it."""
    if not _hose_pictures and FLOWWORKS_TEXTURES.is_dir():
        for f in FLOWWORKS_TEXTURES.rglob("*.png"):
            rel = str(f.relative_to(FLOWWORKS_TEXTURES))
            if WORD.search(rel):
                _hose_pictures[hashlib.sha256(f.read_bytes()).hexdigest()] = rel
    return _hose_pictures


def scan(mod):
    """Every hose/reel/pipe thing the mod ships, as 'kind: name (file)' strings (FlowWorks' pipe-pole spans are drawn with
    FlowWorks' own art and defs, so GSS ships no pipe of its own)."""
    mod = Path(mod)
    hits = []
    roots = content_roots(mod)
    for top in [r / t for r in roots for t in ("Defs", "Patches")]:
        for f in sorted(top.rglob("*.xml")) if top.is_dir() else []:
            try:
                root = ET.parse(f).getroot()
            except ET.ParseError as e:
                hits.append("unparsable: %s (%s)" % (f.name, e))
                continue
            for el in root.iter():
                if not isinstance(el.tag, str):
                    continue                    # a comment or processing instruction
                # the element's own tag: a def TYPE (<RimMandrake.FlowWorks.HoseLookDef>) names it under an innocent defName (blind cycle 4)
                if WORD.search(el.tag):
                    hits.append("tag: %s (%s)" % (el.tag, f.relative_to(mod)))
                # every def field but prose: label too (a hose reel under an innocent defName and texPath, blind cycle 3), any
                # texture field (topTexPath, texturePath, spanTexPath ...), and a patch's xpath into a hose def (blind cycle 4)
                if el.tag not in PROSE and el.text and el.text.strip() and WORD.search(el.text):
                    hits.append("%s: %s (%s)" % (el.tag, el.text.strip()[:120], f.relative_to(mod)))
                # prose is player text: it may not promise a hose, a reel or a flexible pipe (0.2.0 blind cycle 1)
                elif el.tag in PROSE and el.text and CLAIM.search(el.text) and not re.search(r"(?i)\bports?\b|FlowWorks", el.text):
                    hits.append("prose: %s (%s)" % (el.text.strip()[:120], f.relative_to(mod)))
                # a comp, worker or graphic named by its Class attribute (<li Class="CompProperties_HoseReel" />) is a class too
                cls = el.get("Class")
                if cls and WORD.search(cls):
                    hits.append("Class: %s (%s)" % (cls, f.relative_to(mod)))
    for tex in [r / "Textures" for r in roots]:
        for f in sorted(tex.rglob("*")) if tex.is_dir() else []:
            # the whole path under Textures/, so a hose texture inside a Hose/ folder is seen (the bar's false pass: "missing a texture folder")
            if f.is_file() and WORD.search(str(f.relative_to(tex))):
                hits.append("texture: %s" % f.relative_to(mod))
            elif f.is_file() and f.suffix.lower() == ".png":
                copied = hose_pictures().get(hashlib.sha256(f.read_bytes()).hexdigest())
                if copied:
                    hits.append("picture: %s is FlowWorks' %s" % (f.relative_to(mod), copied))
    # player text in the language files: it may not promise a hose, a reel or a flexible pipe; the Keyed tags are this mod's keys
    keys = set()
    for lang in [r / "Languages" for r in roots]:
        for f in sorted(lang.rglob("*.xml")) if lang.is_dir() else []:
            try:
                root = ET.parse(f).getroot()
            except ET.ParseError as e:
                hits.append("unparsable: %s (%s)" % (f.name, e))
                continue
            for el in root.iter():
                if not isinstance(el.tag, str):
                    continue
                if el is not root and "Keyed" in f.relative_to(lang).parts:
                    keys.add(el.tag)
                if el.text and CLAIM.search(el.text) and not re.search(r"(?i)\bports?\b|FlowWorks", el.text):
                    hits.append("language: %s (%s)" % (el.text.strip()[:120], f.relative_to(mod)))
    # what ships as code: every assembly the game loads, read for hose and reel type and member names (blind cycle 5: a
    # leftover hose DLL in Assemblies/ ships its classes whatever Source/ holds)
    for asm in [r / "Assemblies" for r in roots]:
        for f in sorted(asm.glob("*.dll")) if asm.is_dir() else []:
            names = set(m.group(0).decode("ascii") for m in re.finditer(rb"[A-Za-z_][A-Za-z0-9_]{2,}", f.read_bytes()))
            for n in sorted(names):
                if HOSE_PART.search(n) and n not in ALLOWED_NAMES:
                    hits.append("assembly: %s (%s)" % (n, f.relative_to(mod)))
    src = mod / "Source"
    for f in sorted(src.rglob("*.cs")) if src.is_dir() else []:
        text = re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read_text(encoding="utf-8", errors="replace"), flags=re.S)
        for m in TYPE.finditer(text):
            hits.append("type: %s (%s)" % (m.group(1), f.relative_to(mod)))
        if "SelfTest" in f.relative_to(src).parts:
            continue                        # the selftest project is never shipped: its literals draw nothing
        for m in LIT.finditer(text):
            lit = m.group(1)
            if "/" in lit and WORD.search(lit):
                hits.append("texpath: %s (%s)" % (lit[:80], f.relative_to(mod)))
            elif DEFNAME.match(lit) and lit in keys and TRANSLATED.match(text, m.end()):
                continue                    # a translation key of this mod, not a defName; its text is read above
            elif DEFNAME.match(lit) and WORD.search(lit):
                hits.append("defname-literal: %s (%s)" % (lit[:80], f.relative_to(mod)))
            elif not re.search(r"\s", lit) and HOSE_PART.search(lit) and lit not in ALLOWED_NAMES:
                # a path piece joined without a "/" literal (string.Join("/", ..., "Hose", ...)), blind cycle 5
                hits.append("literal: %s (%s)" % (lit[:80], f.relative_to(mod)))
            elif re.search(r"\s", lit) and CLAIM.search(lit) and not re.search(r"(?i)\bports?\b|FlowWorks", lit):
                # player-facing text saying this mod draws a hose or a flexible pipe (the settings header, blind cycle 5)
                hits.append("text: %s (%s)" % (lit[:80], f.relative_to(mod)))
    return hits


def _copy(dst, src=HERE):
    tops = ["Defs", "Patches", "Textures", "Source", "Assemblies", "About", "Languages"] + [r.name for r in content_roots(src)[1:]]
    for top in tops:
        if (src / top).is_dir():
            shutil.copytree(src / top, Path(dst) / top, ignore=shutil.ignore_patterns("bin", "obj"))
    if (src / "LoadFolders.xml").is_file():
        shutil.copy(src / "LoadFolders.xml", Path(dst) / "LoadFolders.xml")
    return Path(dst)


def _plant_def(m):
    p = m / "Defs" / "RM_Planted.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_HoseReel</defName>'
                 '<thingClass>Building</thingClass></ThingDef></Defs>\n', encoding="utf-8")
    return "defName: RM_HoseReel"


def _plant_tex(m):
    d = m / "Textures" / "Things"
    d.mkdir(parents=True, exist_ok=True)
    (d / "RM_HoseReel_south.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return "texture: Textures/Things/RM_HoseReel_south.png"


def _plant_type(m):
    (m / "Source" / "Planted.cs").write_text("namespace X { public class Building_HoseReel : object { } }\n", encoding="utf-8")
    return "type: Building_HoseReel"


def _plant_patch(m):
    d = m / "Patches"
    d.mkdir(exist_ok=True)
    (d / "RM_Planted.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<Patch><Operation Class="PatchOperationAdd">'
                                      '<xpath>Defs</xpath><value><ThingDef><defName>RM_FireHose</defName></ThingDef></value>'
                                      '</Operation></Patch>\n', encoding="utf-8")
    return "defName: RM_FireHose"


def _plant_tex_folder(m):
    d = m / "Textures" / "Things" / "Hose"
    d.mkdir(parents=True, exist_ok=True)
    (d / "Segment_south.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return "texture: Textures/Things/Hose/Segment_south.png"


def _plant_class_attr(m):
    d = m / "Patches"
    d.mkdir(exist_ok=True)
    (d / "RM_PlantedComp.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<Patch><Operation Class="PatchOperationAdd">'
                                          '<xpath>Defs/ThingDef[defName="PowerConduit"]/comps</xpath><value>'
                                          '<li Class="CompProperties_HoseReel" /></value></Operation></Patch>\n', encoding="utf-8")
    return "Class: CompProperties_HoseReel"


def _plant_pipe(m):
    p = m / "Defs" / "RM_PlantedPipe.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_WaterPipe</defName>'
                 '<thingClass>Building</thingClass></ThingDef></Defs>\n', encoding="utf-8")
    return "defName: RM_WaterPipe"


def _plant_code_literal(m):
    (m / "Source" / "PlantedLiteral.cs").write_text('namespace X { static class D { static object T() => Verse.ContentFinder<UnityEngine.Texture2D>'
                                                    '.Get("RimMandrake/FlowWorks/Hose/HoseSegment", false); } }\n', encoding="utf-8")
    return "texpath: RimMandrake/FlowWorks/Hose/HoseSegment"


def _plant_code_concat(m):
    (m / "Source" / "PlantedConcat.cs").write_text('namespace X { static class D { static string P(string look) => '
                                                   '"RimMandrake/GimmeSomeSlack/Aerial/" + look + "/PipeSpan"; } }\n', encoding="utf-8")
    return "texpath: /PipeSpan"


def _plant_label(m):
    p = m / "Defs" / "RM_PlantedLabel.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_CordCoil</defName><label>garden hose reel</label>'
                 '<thingClass>Building</thingClass><graphicData><texPath>RimMandrake/GimmeSomeSlack/Aerial/Coil</texPath></graphicData>'
                 '</ThingDef></Defs>\n', encoding="utf-8")
    return "label: garden hose reel"


def _plant_toptexpath(m):
    p = m / "Defs" / "RM_PlantedTop.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_PlantedMast</defName><modExtensions>'
                 '<li><topTexPath>RimMandrake/FlowWorks/Hose/HoseReelTop</topTexPath></li></modExtensions></ThingDef></Defs>\n', encoding="utf-8")
    return "topTexPath: RimMandrake/FlowWorks/Hose/HoseReelTop"


def _plant_texturepath(m):
    p = m / "Defs" / "RM_PlantedOverlay.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><DesignationDef><defName>RM_PlantedMark</defName>'
                 '<texturePath>RimMandrake/FlowWorks/Hose/ReelOverlay</texturePath></DesignationDef></Defs>\n', encoding="utf-8")
    return "texturePath: RimMandrake/FlowWorks/Hose/ReelOverlay"


def _plant_def_type_tag(m):
    p = m / "Defs" / "RM_PlantedLook.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><RimMandrake.FlowWorks.HoseLookDef><defName>RM_Look_Scrapper</defName>'
                 '</RimMandrake.FlowWorks.HoseLookDef></Defs>\n', encoding="utf-8")
    return "tag: RimMandrake.FlowWorks.HoseLookDef"


def _plant_defname_literal(m):
    (m / "Source" / "PlantedDefName.cs").write_text('namespace X { static class D { public const string LegacyReelDef = "RM_HoseReel"; } }\n',
                                                    encoding="utf-8")
    return "defname-literal: RM_HoseReel"


def _plant_patch_xpath(m):
    d = m / "Patches"
    d.mkdir(exist_ok=True)
    (d / "RM_PlantedXpath.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<Patch><Operation Class="PatchOperationAdd">'
                                           '<xpath>Defs/ThingDef[defName="RM_HoseReel"]/graphicData</xpath><value><drawSize>(2,2)</drawSize>'
                                           '</value></Operation></Patch>\n', encoding="utf-8")
    return 'xpath: Defs/ThingDef[defName="RM_HoseReel"]/graphicData'


def _plant_version_folder_def(m):
    d = m / "1.6" / "Defs"
    d.mkdir(parents=True, exist_ok=True)
    (d / "RM_Planted.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_HoseReel</defName>'
                                      '<thingClass>Building</thingClass></ThingDef></Defs>\n', encoding="utf-8")
    return "defName: RM_HoseReel"


def _plant_common_texture(m):
    d = m / "Common" / "Textures" / "Things"
    d.mkdir(parents=True, exist_ok=True)
    (d / "RM_HoseReel_south.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return "texture: Common/Textures/Things/RM_HoseReel_south.png"


def _plant_assembly(m):
    d = m / "Assemblies"
    d.mkdir(exist_ok=True)
    (d / "RimMandrakeFireHoses.dll").write_bytes(b"MZ\x90\x00\x03\x00Building_HoseReel\x00CompProperties_HoseReel\x00")
    return "assembly: Building_HoseReel"


def _plant_joined_path(m):
    (m / "Source" / "PlantedJoin.cs").write_text('namespace X { static class D { static string P() => string.Join("/", "RimMandrake", '
                                                 '"FlowWorks", "Hose", "HoseSegment"); } }\n', encoding="utf-8")
    return "literal: Hose"


def _plant_settings_text(m):
    (m / "Source" / "PlantedText.cs").write_text('namespace X { static class D { const string H = "Drawn flexible hoses and wires '
                                                 'to better display simple circuit-like plans underneath."; } }\n', encoding="utf-8")
    return "text: Drawn flexible hoses"


def _plant_copied_picture(m):
    src = min(hose_pictures().values())
    d = m / "Textures" / "Things"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(FLOWWORKS_TEXTURES / src, d / "CoilEnd.png")
    return "picture: Textures/Things/CoilEnd.png is FlowWorks'"


def _plant_description(m):
    p = m / "Defs" / "RM_PlantedProse.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><ThingDef><defName>RM_PlantedCoil</defName>'
                 '<description>A wheeled fire hose on a stand.</description></ThingDef></Defs>\n', encoding="utf-8")
    return "prose: A wheeled fire hose"


def _keyed(m, key, text):
    d = m / "Languages" / "English" / "Keyed"
    d.mkdir(parents=True, exist_ok=True)
    (d / "RM_Planted.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<LanguageData><%s>%s</%s></LanguageData>\n'
                                      % (key, text, key), encoding="utf-8")


def _plant_language_text(m):
    _keyed(m, "RM_GSS_Planted_Coil", "A fire hose lies coiled here.")
    return "language: A fire hose lies coiled here."


def _plant_undeclared_key(m):
    (m / "Source" / "PlantedKey.cs").write_text('namespace X { static class D { static string S() => "RM_GSS_Planted_HoseReel".Translate(); } }\n',
                                                encoding="utf-8")
    return "defname-literal: RM_GSS_Planted_HoseReel"


def _plant_key_as_def(m):
    _keyed(m, "RM_HoseReel", "Coil")
    (m / "Source" / "PlantedKeyDef.cs").write_text('namespace X { static class D { static string S() => "RM_HoseReel".Translate(); '
                                                   'static object T() => DefDatabase<ThingDef>.GetNamed("RM_HoseReel"); } }\n', encoding="utf-8")
    return "defname-literal: RM_HoseReel"


def _green_capitalized_subword(m):
    (m / "Source" / "PlantedCapitalized.cs").write_text(
        'namespace X { static class D { const string A = "Those"; const string B = "Whose"; const string C = "Chosen"; } }\n',
        encoding="utf-8",
    )
    d = m / "Assemblies"
    d.mkdir(exist_ok=True)
    (d / "PlantedInnocent.dll").write_bytes(b"MZ\x90\x00\x03\x00WhosePower\x00ChosenStyle\x00Freelance\x00")
    return None


def _green_translation_key(m):
    _keyed(m, "RM_GSS_Planted_WhosePipes", "Whose power")
    (m / "Source" / "PlantedKeyed.cs").write_text('namespace X { static class D { static string S() => "RM_GSS_Planted_WhosePipes".Translate(); } }\n',
                                                  encoding="utf-8")
    return None


def _green_port_text(m):
    (m / "Source" / "PlantedPort.cs").write_text('namespace X { static class D { const string L = "Cords slide under buildings at a '
                                                 'diagonal (never onto a pipe or hose port)"; } }\n', encoding="utf-8")
    return None


def _green_selftest_literal(m):
    d = m / "Source" / "SelfTest"
    d.mkdir(parents=True, exist_ok=True)
    (d / "PlantedTestString.cs").write_text('namespace X { static class T { const string S = "a/hose/legacy name read"; } }\n', encoding="utf-8")
    return None


def _green_comment(m):
    p = m / "Defs" / "RM_PlantedComment.xml"
    p.write_text('<?xml version="1.0" encoding="utf-8"?>\n<Defs><!-- the hose reel lives in FlowWorks now --></Defs>\n', encoding="utf-8")
    return None


def main(here=HERE, _check_dirty_exit=True):
    if not (here / "Defs").is_dir():
        print("UNMEASURED: no Defs folder beside the selftest"); return 2
    if not hose_pictures():
        print("UNMEASURED: no hose, reel or pipe picture under %s, so a copied one could not be seen" % FLOWWORKS_TEXTURES); return 2
    real = scan(here)
    ok = True
    print("%s  T1_tree_ships_no_hose  %s" % ("PASS" if not real else "FAIL", real or "0 hose/reel/pipe defs, textures or types"))
    if real:
        return 1
    for name, plant in (("M1_planted_thingdef", _plant_def), ("M2_planted_texture", _plant_tex), ("M3_planted_class", _plant_type),
                        ("M4_planted_patch_def", _plant_patch),
                        ("M5_planted_texture_folder", _plant_tex_folder), ("M6_planted_comp_class_attr", _plant_class_attr), ("M7_planted_pipe_def", _plant_pipe),
                        ("M8_planted_code_texture_literal", _plant_code_literal), ("M9_planted_code_concat_path", _plant_code_concat),
                        ("M10_planted_label_hose_reel", _plant_label),
                        ("M11_planted_toptexpath", _plant_toptexpath), ("M12_planted_texturepath", _plant_texturepath),
                        ("M13_planted_def_type_tag", _plant_def_type_tag), ("M14_planted_defname_literal", _plant_defname_literal),
                        ("M15_planted_patch_xpath", _plant_patch_xpath),
                        ("M16_planted_version_folder_def", _plant_version_folder_def), ("M17_planted_common_texture", _plant_common_texture),
                        ("M18_planted_assembly_hose_types", _plant_assembly), ("M19_planted_joined_path_pieces", _plant_joined_path),
                        ("M20_planted_settings_text_hoses", _plant_settings_text), ("M21_planted_hose_picture_copied", _plant_copied_picture),
                        ("M22_planted_description_hose", _plant_description),
                        ("M23_planted_language_text_hose", _plant_language_text), ("M24_planted_undeclared_key", _plant_undeclared_key),
                        ("M25_planted_key_used_as_def", _plant_key_as_def),
                        ("G5_capitalized_subword_stays_green", _green_capitalized_subword),
                        ("G4_translation_key_stays_green", _green_translation_key),
                        ("G3_port_text_stays_green", _green_port_text),
                        ("G2_selftest_literal_stays_green", _green_selftest_literal),
                        ("G1_hose_comment_stays_green", _green_comment), ("G0_clean_copy", None)):
        with tempfile.TemporaryDirectory(prefix="gss_nohose_") as tmp:
            m = _copy(tmp, here)
            before = scan(m)
            if before:                      # the clean copy must read green, or no mutant result means anything
                print("UNMEASURED  %s  clean copy read red: %s" % (name, before)); return 2
            want = plant(m) if plant else None
            got = scan(m)
        if want is None:
            good = not got
        else:
            good = any(h.startswith(want) for h in got)
        print("%s  %s  want=%s got=%s" % ("PASS" if good else "FAIL", name, want or "green", got))
        ok &= good
    if _check_dirty_exit:
        with tempfile.TemporaryDirectory(prefix="gss_nohose_rc_") as tmp:
            dm = _copy(tmp, here)
            _plant_def(dm)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(dm, _check_dirty_exit=False)
        good = (rc == 1) and "FAIL  T1_tree_ships_no_hose" in buf.getvalue() and "UNMEASURED" not in buf.getvalue()
        print("%s  M26_dirty_tree_exits_1  want=1 got=%d" % ("PASS" if good else "FAIL", rc))
        ok &= good
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
