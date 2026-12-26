#!/usr/bin/env python3
"""Selftest: five faults of our XML that a live game logged, read from the files (2026-12-25, a list of 38 mods).

Promises:
1. A def of ours that names a def of an optional donor carries MayRequire for that donor. Without it, each load
   without the donor logs "Could not resolve cross-reference".
2. No two RM_DefAlias rows that can apply to a TerrainDef claim one saved terrain hash. Two that do log
   "def alias terrain-hash conflict", and the second one is dropped for terrain. A row whose old def was not a
   terrain says so with <defType>.
3. UtinniPatches ships no VanillaAnimalsExpandedWaste.dll, and no XML of ours names a class of that assembly. Its DefOf asks
   for 15 defs that we never ported, so it logs 15 errors in each load.
4. The class that took over from that DLL is in the csproj.
5. Each name list that a rule of ours reads (Rule_File) is a file with names in a mod of ours. Without it, an animal that gets a
   name logs "No string files for", and the rule has no word to give.

    python3 src/RimMandrake/Utils/selftest_known_load_faults.py
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET

SRC = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTINNI = os.path.join(SRC, "RimUtinni", "UtinniPatches")
OPTIONAL = {"SEX_AlwaysAphrodor": "lovelydovey.sex.withrosaline", "SEX_Ovipositor": "lovelydovey.sex.withrosaline",
            "VRE_Curiosity_Social": "vanillaracesexpanded.genie",
            "OuterRim_StormtrooperTraining": "neronix17.outerrim.galacticempire"}
DONOR_NS = "VanillaAnimalsExpandedWaste."
fails = []


def check(ok, what, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else ": %s" % detail))
    if not ok:
        fails.append(what)


def unguarded(root):
    """The optional donors' defs that `root` names with no MayRequire for the donor on the element or above it."""
    out = []

    def walk(e, have):
        have = have | {p.strip().lower() for p in (e.get("MayRequire") or "").split(",")}
        need = OPTIONAL.get((e.text or "").strip())
        if need and e.tag != "defName" and need not in have:
            out.append(e.text.strip())
        for c in e:
            walk(c, have)
    walk(root, frozenset())
    return out


def stable_hash(s):
    h = 23
    for c in s:
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    return h - (1 << 32) if h & 0x80000000 else h


def terrain_claims(root):
    """(saved hash, old name) of each alias row that can apply to a TerrainDef (RM_DefAliases.cs, SavedTerrainHash)."""
    out = []
    for li in root.iterfind(".//aliases/li"):
        name, kind, own = (li.findtext("from") or "").strip(), (li.findtext("defType") or "").strip(), li.findtext("fromHash")
        if name and kind in ("", "TerrainDef", "Verse.TerrainDef"):
            h = stable_hash(name)
            out.append((int(own) if own else (h - 65535 * int(h / 65535)) & 0xFFFF, name))
    return out


def conflicts(claims):
    seen = {}
    for h, name in claims:
        seen.setdefault(h, set()).add(name)
    return sorted(sorted(v) for v in seen.values() if len(v) > 1)


# The two readers, on planted XML first.
P = "<Defs><X><li%s>VRE_Curiosity_Social</li></X></Defs>"
check(unguarded(ET.fromstring(P % "")) == ["VRE_Curiosity_Social"], "a bare donor name is found")
check(unguarded(ET.fromstring(P % ' MayRequire="other.mod"')) == ["VRE_Curiosity_Social"], "a guard for another mod is no guard")
check(unguarded(ET.fromstring(P % ' MayRequire="VanillaRacesExpanded.Genie"')) == [], "a guard for the donor passes")
A = ("<Defs><D><aliases><li><from>RUT_BreaklightClear</from></li><li><from>RUT_GaslightChemistry</from>%s</li></aliases>"
     "</D></Defs>")
check(terrain_claims(ET.fromstring(A % ""))[0][0] == 21517, "the hash is the one that the game logged (21517)")
check(conflicts(terrain_claims(ET.fromstring(A % ""))) == [["RUT_BreaklightClear", "RUT_GaslightChemistry"]],
      "two rows of one hash are found")
check(conflicts(terrain_claims(ET.fromstring(A % "<defType>ResearchProjectDef</defType>"))) == [], "a row of another def type passes")



def name_lists(root):
    """The Languages/English/Strings file of each rule that takes its words from a file."""
    out = []
    for li in root.iter("li"):
        if li.get("Class") == "Rule_File":
            out += [t.strip() for t in [li.findtext("path")] + [x.text for x in li.iterfind("pathList/li")] if t and t.strip()]
    return out


check(name_lists(ET.fromstring('<Defs><li Class="Rule_File"><path>A/B</path></li></Defs>')) == ["A/B"], "a name list is found")
shipped = {os.path.relpath(p, SRC).replace(os.sep, "/").split("/Languages/English/Strings/")[1][:-4]
           for p in glob.glob(os.path.join(SRC, "*", "*", "Languages", "English", "Strings", "**", "*.txt"), recursive=True)
           if open(p, encoding="utf-8-sig").read().strip()}

bare, claims, classes, wordless, parsed = [], [], [], [], 0
for p in sorted(glob.glob(os.path.join(SRC, "*", "*", "**", "*.xml"), recursive=True)):
    if os.sep + "Defs" + os.sep not in p and os.sep + "Patches" + os.sep not in p:
        continue
    rel = os.path.relpath(p, SRC)
    try:
        root = ET.parse(p).getroot()
    except ET.ParseError:
        continue
    parsed += 1
    if os.sep + "Defs" + os.sep in p:
        bare += ["%s %s" % (rel, n) for n in unguarded(root)]
    claims += terrain_claims(root)
    wordless += ["%s %s" % (rel, n) for n in name_lists(root) if n not in shipped]
    classes += ["%s %s" % (rel, v) for e in root.iter() for v in list(e.attrib.values()) + [(e.text or "").strip()]
                if v.startswith(DONOR_NS)]
check(parsed > 500, "the sweep read our XML", "%d files" % parsed)
check(not bare, "each optional donor's def carries its MayRequire", bare)
check(len(claims) > 20 and not conflicts(claims), "no two aliases claim one terrain hash", conflicts(claims) or claims)
check(not wordless, "each name list that a rule reads is shipped, with names in it", wordless)
check(not classes, "no XML names a class of the donor DLL", classes)
check(not os.path.exists(os.path.join(UTINNI, "Assemblies", "VanillaAnimalsExpandedWaste.dll")), "the donor DLL is not shipped",
      "it is in Assemblies/")
with open(os.path.join(UTINNI, "Source", "RimMandrake.Utinni.UtinniPatches.csproj"), encoding="utf-8") as fh:
    check('Include="RUT_IngestionOutcomeDoer_Toxic.cs"' in fh.read(), "our toxic-meat class is built", "not in the csproj")

print("FAIL %d" % len(fails) if fails else "PASS")
sys.exit(1 if fails else 0)
