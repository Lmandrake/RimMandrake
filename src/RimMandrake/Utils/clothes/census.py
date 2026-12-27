#!/usr/bin/env python3
"""census.py: every garment and headgear of the base game and the five expansions, and the worn pictures it draws.

    python3 src/RimMandrake/Utils/clothes/census.py [--out garments.json]

Read from the Defs of the installed game (parents merged) and from the picture index of `art/vanilla_art.py extract`.
A worn picture is the one that ApparelGraphicRecordGetter.TryGetGraphicApparel asks for: `<wornPath>_<BodyType>` for a garment
of the body, `<wornPath>` for headgear, eye cover and packs. The row says for each path: which facings exist, which have a mask
(`_southm`), the picture size, the styles that share the def, and which of OUR mods ships the same texture path today.
"""
from __future__ import annotations
import argparse, copy, csv, glob, json, os, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE.parents[1] / "art"))
import vanilla_art  # noqa: E402

PACKS = ("Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")
BODIES = ("Male", "Female", "Thin", "Fat", "Hulk", "Child", "Baby")
FACINGS = ("south", "east", "north", "west")


def _merge(par, ch):
    if (ch.get("Inherit") or "").lower() == "false":
        return copy.deepcopy(ch)
    out = copy.deepcopy(par)
    out.attrib.update(ch.attrib)
    if ch.text and ch.text.strip():
        out.text = ch.text
    if len(ch) and all(c.tag == "li" for c in ch):
        for c in ch:
            out.append(copy.deepcopy(c))
        return out
    for c in ch:
        o = out.find(c.tag)
        if o is None:
            out.append(copy.deepcopy(c))
        else:
            i = list(out).index(o)
            out.remove(o)
            out.insert(i, _merge(o, c))
    return out


def load_defs(tags):
    named, defs = {}, []
    for pack in PACKS:
        for f in sorted(glob.glob(f"{vanilla_art.GAME}/Data/{pack}/Defs/**/*.xml", recursive=True)):
            for d in ET.parse(f).getroot():
                if d.tag in tags:
                    if d.get("Name"):
                        named[d.tag, d.get("Name")] = d
                    defs.append((pack, d))

    def resolve(d):
        p = named.get((d.tag, d.get("ParentName")))
        return _merge(resolve(p), d) if p is not None else d
    return [(p, resolve(d)) for p, d in defs if (d.get("Abstract") or "").lower() != "true"]


def picture_index():
    base = Path(vanilla_art.bundle_root())
    out = {}
    for pack in ("rimworld", "royalty", "ideology", "biotech", "anomaly", "odyssey"):
        for d in base.glob(f"ludeon.rimworld{'' if pack == 'rimworld' else '.' + pack}*/textures"):
            for f in d.rglob("*.png"):
                out[str(f.relative_to(d))[:-4].lower()] = str(f)
    return out


def our_index():
    out = {}
    for t in (ROOT / "src").glob("Rim*/*/"):
        for tex in list(t.glob("Textures")) + list(t.glob("*/Textures")):
            for f in tex.rglob("*.png"):
                out.setdefault(str(f.relative_to(tex))[:-4].lower(), []).append(f"{t.parent.name}/{t.name}")
    return out


def pictures(path, idx, ours, bodies):
    """The worn pictures of one worn path: {body or "": {facing: {file, size, mask}}}."""
    from PIL import Image
    res = {}
    for b in bodies:
        stem = f"{path}_{b}" if b else path
        got = {}
        for f in FACINGS:
            k = f"{stem}_{f}".lower()
            if k in idx:
                got[f] = {"file": idx[k], "size": Image.open(idx[k]).size[0], "mask": idx.get(k + "m"), "ours": ours.get(k)}
        if got:
            res[b] = got
    return res


def census():
    idx, ours = picture_index(), our_index()
    rows, styles = [], {}
    txt = lambda e, t: (e.findtext(t) or "").strip()
    all_ = load_defs({"ThingDef", "ThingStyleDef", "StyleCategoryDef"})
    style_of = {}
    for _, d in all_:
        if d.tag == "StyleCategoryDef":
            for li in d.findall("thingDefStyles/li"):
                style_of.setdefault(txt(li, "styleDef"), []).append(txt(li, "thingDef"))
    layer_of, seen = {}, {}

    def row(pack, name, label, desc, path, d, head, kind, wearer):
        r = {"pack": pack, "name": name, "label": label, "description": desc, "path": path, "kind": kind, "head": head, **wearer}
        r["pictures"] = pictures(path, idx, ours, ("",) if head else BODIES)
        if not r["pictures"]:       # a pack is drawn without a body type; a def can also name a picture that does not exist
            r["pictures"] = pictures(path, idx, ours, ("",))
        r["shares"] = seen.get(path.lower())
        seen.setdefault(path.lower(), name)
        rows.append(r)

    for pack, d in all_:
        a = d.find("apparel")
        if d.tag != "ThingDef" or a is None:
            continue
        layers = [x.text for x in a.findall("layers/li")]
        w = {"layers": layers, "groups": [x.text for x in a.findall("bodyPartGroups/li")],
             "stuff": [x.text for x in d.findall("stuffCategories/li")], "mask": txt(a, "useWornGraphicMask") == "true",
             "color": txt(d, "graphicData/color"), "item": txt(d, "graphicData/texPath"),
             "stages": txt(a, "developmentalStageFilter"), "gender": txt(a, "gender"),
             "colorable": d.find("colorGenerator") is not None or bool(d.findall("stuffCategories/li"))
             or any(txt(c, "compClass") == "CompColorable" for c in d.findall("comps/li")),
             "worn_data": a.find("wornGraphicData") is not None}
        head = bool(layers) and any(x in ("Overhead", "EyeCover") for x in layers)
        layer_of[txt(d, "defName")] = (head, w)
        paths = [p for p in [txt(a, "wornGraphicPath")] + [x.text for x in a.findall("wornGraphicPaths/li")] if p]
        for p in dict.fromkeys(paths):
            row(pack, txt(d, "defName"), txt(d, "label"), txt(d, "description"), p, d, head, "worn", w)
        for n in a.findall("renderNodeProperties/li"):
            for p in filter(None, [txt(n, "texPath")] + [x.text for x in n.findall("texPaths/li")]):
                r_head = "Head" in txt(n, "parentTagDef")
                row(pack, txt(d, "defName"), txt(d, "label"), txt(d, "description"), p, d, r_head, "node", w)
                if not rows[-1]["pictures"]:
                    rows[-1]["pictures"] = pictures(p, idx, ours, BODIES)
        if not paths and not a.findall("renderNodeProperties/li"):
            rows.append({"pack": pack, "name": txt(d, "defName"), "label": txt(d, "label"), "description": "", "path": "", "kind": "not drawn",
                         "head": head, **w, "pictures": {}, "shares": None})
    for pack, d in all_:
        if d.tag == "ThingStyleDef" and txt(d, "wornGraphicPath"):
            n = txt(d, "defName")
            of = [x for x in style_of.get(n, []) if x in layer_of]
            head, w = layer_of.get(of[0], (False, {})) if of else (False, {})
            w = dict(w, mask=txt(d, "useWornGraphicMask") == "true" or (d.find("useWornGraphicMask") is None and w.get("mask", False)))
            row(pack, n, txt(d, "overrideLabel") or n, "style of " + ", ".join(of), txt(d, "wornGraphicPath"), d, head, "style", w)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = census()
    if a.out:
        json.dump(rows, open(a.out, "w"), indent=1)
    from collections import Counter
    drawn = [r for r in rows if r["pictures"]]
    uniq = {r["path"].lower(): r for r in drawn if not r["shares"]}
    print("defs with apparel:", len({r["name"] for r in rows if r["kind"] != "style"}), "| never drawn on a person:", sum(r["kind"] == "not drawn" for r in rows))
    print("rows by kind:", dict(Counter(r["kind"] for r in rows)))
    print("worn looks (different picture sets):", len(uniq), "| body:", sum(not r["head"] and "" not in r["pictures"] for r in uniq.values()),
          "| head:", sum(r["head"] for r in uniq.values()), "| packs and other:", sum(not r["head"] and "" in r["pictures"] for r in uniq.values()))
    print("pictures:", sum(len(f) for r in uniq.values() for f in r["pictures"].values()),
          "| masks:", sum(bool(p["mask"]) for r in uniq.values() for f in r["pictures"].values() for p in f.values()))
    print("sizes:", dict(Counter(p["size"] for r in uniq.values() for f in r["pictures"].values() for p in f.values())))
    print("body types:", dict(Counter(b for r in uniq.values() for b in r["pictures"])))
    print("already replaced by a mod of ours:", {o for r in uniq.values() for f in r["pictures"].values() for p in f.values() for o in (p["ours"] or [])} or "none")
    print("a path that names no picture:", [(r["name"], r["path"]) for r in rows if r["path"] and not r["pictures"]])


if __name__ == "__main__":
    main()
