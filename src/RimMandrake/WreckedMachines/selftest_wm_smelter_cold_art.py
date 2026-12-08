#!/usr/bin/env python3
# selftest-tier: default
"""The automated smelter draws its approved cold pictures, in all four grades and facings, and the art ledger keeps them.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_smelter_cold_art.py

Item RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT. The owner approved the redone smelter art
(2026-12-01). The cold picture is the permanent picture: no flame, glow or smoke. The fire is a separate layer that the
Wrecked Machines 0.2.0 code will draw; no lit picture goes into Textures.

The approved sources (masters at 256 px a cell, in art_source/NextArt_2026-11-30/):
  Wrecked                       smelter_grades/pictures/Smelter_Wrecked_<facing>.png (Wrecked has no fire layer)
  Kludged, Refurbished, Pristine smelter_lights/bases/Smelter_<grade>_<facing>_cold.png
The slot is the master reduced to half size (the VFE canvas, 128 px a cell), with a Lanczos filter on premultiplied alpha.

ROWS
  slots_resolve   each grade's def draws a texPath under this mod's Textures, with a file for each facing: the three level
                  defs, and the factory mod's VFEFactory_AutomatedSmelter as this mod's patch sets it (the Pristine grade)
  approved_bytes  each slot file has the slot canvas (512 x 640 or 640 x 512) and its pixels equal the reduced approved
                  cold source (no channel off by more than TOL levels of 255)
  ledger_kept     the art ledger's live picture of each slot is the file's bytes, and an owner keep protects it

Exit 0 all PASS; 1 a FAIL; 2 COULD NOT LOOK (a source picture or the art ledger cannot be read). A slim clone holds no
media: run `python3 src/RimMandrake/Utils/scratch_clone.py shape . --full` first.
"""
import hashlib
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
ART = os.path.join(HERE, "art_source", "NextArt_2026-11-30")
FACINGS = ("south", "east", "north", "west")
DEFS = {"Wrecked": "RM_WM_AutomatedSmelter_Wrecked", "Kludged": "RM_WM_AutomatedSmelter_Kludged",
        "Refurbished": "RM_WM_AutomatedSmelter_Refurbished", "Pristine": "VFEFactory_AutomatedSmelter"}
TOL = 2   # the same Lanczos reduction re-encoded reads 0; another picture of the machine reads far above this


class CouldNotLook(Exception):
    pass


def source(grade, facing):
    if grade == "Wrecked":
        return os.path.join(ART, "smelter_grades", "pictures", "Smelter_Wrecked_%s.png" % facing)
    return os.path.join(ART, "smelter_lights", "bases", "Smelter_%s_%s_cold.png" % (grade, facing))


def reduce(path):
    """The master at half size: the slot's picture."""
    from PIL import Image
    try:
        im = Image.open(path).convert("RGBA")
    except OSError as e:
        raise CouldNotLook("%s: %s" % (path, e))
    return im.resize((im.width // 2, im.height // 2), Image.LANCZOS)   # Pillow premultiplies RGBA for this filter


def texpaths(mod):
    """{defName: texPath} from the mod's Defs, and the texPath that the mod's Patches set on a def (the later wins)."""
    from lxml import etree

    # Minimal external def for the offline check. The patch must select its texPath.
    pristine = etree.fromstring(
        ("<Defs><ThingDef><defName>%s</defName><graphicData><texPath>Factory/Smelter</texPath>"
         "</graphicData></ThingDef></Defs>") % DEFS["Pristine"]
    )
    pristine_slot = pristine.find("ThingDef/graphicData/texPath")
    out = {}
    for sub in ("Defs", "Patches"):
        for dp, _dn, fn in os.walk(os.path.join(mod, sub)):
            for f in sorted(fn):
                if not f.endswith(".xml"):
                    continue
                try:
                    root = ET.parse(os.path.join(dp, f)).getroot()
                except (OSError, ET.ParseError) as e:
                    raise CouldNotLook("%s: %s" % (f, e))
                for d in root.iter("ThingDef"):
                    name, tex = (d.findtext("defName") or "").strip(), (d.findtext("graphicData/texPath") or "").strip()
                    if name and tex and name != DEFS["Pristine"]:
                        out[name] = tex
                for op in root.findall("Operation") if sub == "Patches" and root.tag == "Patch" else ():
                    if op.get("Class") != "PatchOperationReplace":
                        continue
                    xp = (op.findtext("xpath") or "").strip()
                    tex = (op.findtext("value/texPath") or "").strip()
                    if not xp or not tex:
                        continue
                    try:
                        matches = pristine.xpath(xp if xp.startswith("/") else "/" + xp)
                    except etree.XPathError:
                        continue
                    if matches == [pristine_slot]:
                        out[DEFS["Pristine"]] = tex
                        pristine_slot.text = tex
                for op in root.iter("Operation"):
                    xp = (op.findtext("xpath") or "").replace(" ", "")
                    tex = (op.findtext("value/texPath") or "").strip()
                    for name in DEFS.values():
                        if name != DEFS["Pristine"] and tex and 'defName="%s"' % name in xp and xp.endswith("graphicData/texPath"):
                            out[name] = tex
    return out


def check(mod, ledger=True):
    """{row: [faults]} for the mod folder `mod`."""
    import numpy as np
    from PIL import Image
    bad = {"slots_resolve": [], "approved_bytes": [], "ledger_kept": []}
    tex = texpaths(mod)
    slots = {}
    for grade, dn in DEFS.items():
        t = tex.get(dn)
        if not t:
            bad["slots_resolve"].append("%s: %s draws no texPath of this mod" % (grade, dn))
            continue
        for f in FACINGS:
            p = os.path.join(mod, "Textures", *(t + "_" + f + ".png").split("/"))
            if not os.path.isfile(p):
                bad["slots_resolve"].append("%s %s: no file %s" % (grade, f, os.path.relpath(p, mod)))
                continue
            slots[(grade, f)] = p
    for (grade, f), p in sorted(slots.items()):
        want = np.asarray(reduce(source(grade, f)), dtype=np.int16)
        have_im = Image.open(p).convert("RGBA")
        have = np.asarray(have_im, dtype=np.int16)
        if have.shape != want.shape:
            bad["approved_bytes"].append("%s %s: canvas %s, the approved cold picture reduces to %s"
                                         % (grade, f, have_im.size, want.shape[1::-1]))
            continue
        d = int(np.abs(have - want).max())
        if d > TOL:
            bad["approved_bytes"].append("%s %s: differs from the approved cold picture by up to %d levels (limit %d)"
                                         % (grade, f, d, TOL))
    if ledger:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "art"))
        try:
            import artledger as L
            idx = L.Index()
        except Exception as e:   # the ledger is a tool of its own: any failure to read it is COULD NOT LOOK
            raise CouldNotLook("the art ledger: %s" % e)
        modkey = os.path.relpath(mod, REPO).replace(os.sep, "/")
        for (grade, f), p in sorted(slots.items()):
            rel = os.path.relpath(p, os.path.join(mod, "Textures")).replace(os.sep, "/")
            sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
            ev = idx.live.get((modkey, rel))
            if not ev or ev.get("sha") != sha:
                bad["ledger_kept"].append("%s %s: the ledger's live picture is %s, the file is %s"
                                          % (grade, f, (ev or {}).get("sha", "none")[:12], sha[:12]))
            elif not idx.protected(sha):
                bad["ledger_kept"].append("%s %s: no owner keep protects %s" % (grade, f, sha[:12]))
    return bad


def main():
    try:
        bad = check(HERE)
    except (CouldNotLook, ImportError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for row, faults in bad.items():
        print("%-15s %s%s" % (row, "PASS" if not faults else "FAIL %d" % len(faults),
                              "".join("\n    " + x for x in faults[:6])))
    n = sum(1 for v in bad.values() if v)
    print("SMELTER_COLD_ART: %s (%d rows, %d not PASS, %d slots)" % ("PASS" if not n else "FAIL", len(bad), n,
                                                                    len(DEFS) * len(FACINGS)))
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
