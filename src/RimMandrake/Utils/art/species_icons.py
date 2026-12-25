#!/usr/bin/env python3
"""species_icons.py — the small icons of the Star Wars species, made by program from our own painted heads: no drawing job.

    species_icons.py build [--out DIR]       every icon whose head picture is ours -> DIR (default DATA/icons), and DIR/sheet.png
    species_icons.py install [--dry-run]     art.py install of each icon that differs from the shipped one, and point the defs at it

A xenotype icon is the head from the front, a head-gene icon the same head from the side, both in a skin colour the species has.
Before this 46 species shared 12 generic signs, or wore another author's flat outlined picture."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import species_heads_own as O  # noqa: E402

SIZE, MARGIN = 128, 5
XENO_DIR, GENE_DIR = "RimMandrakeSW/Icons/Xenotypes", O.ICONS
OR, SWX = "RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads", "RimMandrakeSW/SWX/Pawn/HeadType"
DEFS = O.REPO / O.MOD / "Defs"
X = O.X
PAINTED = (255, 255, 255)      # a full-colour painting he picked: shown as it is
ORANGE, BROWN, SAGE, SAND = (210, 114, 63), (143, 117, 77), (82, 152, 94), (222, 190, 150)
# species: (head picture without its facing, colour, its head gene, its xenotypes)
HEADS = {
    "Abednedo": (None, (229, 143, 97), "RSW_AbednedoHead", ("Abednedo",)),
    "Aqualish": (None, (101, 88, 67), "RSW_AqualishHead", ("Aqualish",)),
    "Bith": (None, (242, 220, 205), "RSW_BithHead", ("Bith",)),
    "Bothan": (None, (190, 140, 90), "RSW_BothanHead", ("Bothan",)),
    "Cathar": (None, (199, 130, 80), "RSW_CatharHead", ("Cathar",)),
    "Cerean": (None, SAND, "RSW_CereanHead", ("Cerean",)),
    "Dathomirian": (None, (171, 72, 62), "RSW_DathomirianHead", ("Dathomirian",)),
    "Duros": (None, (100, 165, 193), "RSW_DurosHead", ("Duros",)),
    "Gand": (None, BROWN, "RSW_Head_gand", ("Gand",)),
    "Geonosian": (None, BROWN, "RSW_GeonosianHead", ("GeonosianVariants",)),
    "Gungan": (None, (178, 146, 96), "RSW_GunganHead", ("Gungan",)),
    "Herglic": (None, (110, 116, 124), "RSW_HerglicHead", ("Herglic",)),
    "Hutt": (None, (169, 168, 96), "RSW_Head_hutt", ("Hutt",)),
    "Iktotchi": (None, (200, 96, 86), "RSW_IktotchiHead", ("Iktotchi",)),
    "Ithorian": (None, BROWN, "RSW_IthorianHead", ("Ithorian",)),
    "Kaminoan": (None, (250, 240, 240), "RSW_KaminoanHead", ("Kaminoan",)),
    "Kubaz": (None, (120, 125, 90), "RSW_Head_kubaz", ("Kubaz",)),
    "Lasat": (None, PAINTED, "RSW_LasatHead", ("Lasat",)),
    "Mimbanese": (None, PAINTED, "RSW_MimbaneseHead", ("Mimbanese",)),
    "Mirialan": (None, (168, 199, 72), "RSW_MirialanHead", ("Mirialan",)),
    "MonCalamari": (None, ORANGE, "RSW_MonCalamariHead", ("MonCalamari",)),
    "Muun": (None, (200, 180, 165), "RSW_Head_quarren", ("Muun",)),
    "Neimoidian": (None, (139, 149, 91), None, ("Neimoidian",)),
    "Nelvaanian": (None, PAINTED, "RSW_NelvaanianHead", ("Nelvaanian",)),
    "Nikto": (None, (158, 146, 110), "RSW_NiktoHead", ("Nikto",)),
    "Ortolan": (None, PAINTED, "RSW_OrtolanHead", ("Ortolan",)),
    "Pantoran": (None, (100, 165, 193), "RSW_PantoranHead", ("Pantoran",)),
    "Pyke": (None, (126, 189, 215), "RSW_PykeHead", ("Pyke",)),
    "Quarren": (None, ORANGE, "RSW_QuarrenHead", ("Quarren",)),
    "Rakata": (None, (171, 94, 54), "RSW_RakatanHead", ("Rakata",)),
    "Selkath": (None, (100, 165, 193), "RSW_Head_selkath", ("Selkath",)),
    "Sith": (None, (199, 72, 72), "RSW_Head_Bone", ("SithKissai", "SithMassassi", "SithZ")),
    "Sullustan": (None, (255, 225, 190), "RSW_SullustanHead", ("Sullustan",)),
    "Taung": (None, (150, 152, 130), "RSW_Head_taung", ("Taung",)),
    "Togruta": (None, (210, 100, 66), "RSW_TogrutaHead", ("Togruta",)),
    "Trandoshan": (None, SAGE, "RSW_TrandoshanHead", ("Trandoshan",)),
    "Twilek": (None, (80, 189, 154), "RSW_TwilekHead", ("Twilek",)),
    "Wookiee": (None, (132, 83, 47), "RSW_WookieeHead", ("Wookiee",)),
    "Zygerrian": (None, BROWN, "RSW_ZygerrianHead", ("Zygerrian",)),
}
# a layer the head is never seen without: its picture (without the facing), drawn over the head with the same colour or its own
OVER = {"Togruta": ("RimMandrakeSW/OR/OuterRim/Genes/Headbone/Montrals", None), "Dathomirian": ("RimMandrakeSW/Parts/Horns/Horns_Crown", (232, 218, 190))}


def head_stems() -> dict:
    """{gene: the first head picture (no facing) that it forces}, over the shipped defs."""
    heads, genes = {}, {}
    for f in sorted(O.REPO.glob("src/RimStarWars/*/Defs/**/*.xml")):
        r = ET.parse(f).getroot()
        heads.update({h.findtext("defName"): h.findtext("graphicPath") for h in r.iter("HeadTypeDef")})
        genes.update({g.findtext("defName"): [li.text for li in g.findall("forcedHeadTypes/li")] for g in r.iter("GeneDef")
                      if g.find("forcedHeadTypes") is not None})
    males = lambda hs: sorted(hs, key=lambda h: "emale" in (heads.get(h) or ""))        # noqa: E731
    return {g: heads.get(males(hs)[0]) for g, hs in genes.items() if hs}


def picture(stem: str, view: str):
    """The installed picture, or a built part that is not installed yet, or None."""
    from PIL import Image
    import species_parts
    for root in (O.TEX, species_parts.data() / "parts"):
        p = root / f"{stem}_{view}.png"
        if p.is_file():
            return Image.open(p).convert("RGBA").resize((512, 512))
    return None


def icon(stem: str, colour, view: str, over=None):
    """The head, tinted as the game tints it, cut to what is drawn and set in the middle of a square icon."""
    from PIL import Image
    from species_lineup import tinted
    im = tinted(picture(stem, view), colour)
    if over:
        o = picture(over[0], view)
        if o is not None:
            im.alpha_composite(tinted(o, over[1] or colour))
    box = im.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox()
    im = im.crop(box)
    f = (SIZE - 2 * MARGIN) / max(im.size)
    im = im.convert("RGBa").resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS).convert("RGBA")
    out = Image.new("RGBA", (SIZE, SIZE))
    out.alpha_composite(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
    return out


def every() -> list[tuple[str, object, str, list, str | None]]:
    """(species, icon image, icon path, [xenotype defNames], gene defName or None) of every icon that can be made now."""
    stems, out = head_stems(), []
    for sp, (stem, colour, gene, xenos) in HEADS.items():
        s = stem or stems.get(gene or "RSW_DurosHead")       # the Neimoidian wears the Duros head
        if s is None or picture(s, "south") is None:
            print(f"{sp}: no head picture")
            continue
        out.append((sp, icon(s, colour, "south", OVER.get(sp)), f"{XENO_DIR}/Xeno_{sp}", [X + x for x in xenos], None))
        if gene:
            out.append((sp, icon(s, colour, "east", OVER.get(sp)), f"{GENE_DIR}/Gene_{sp}Head", [], gene))
    from species_lineup import TINT
    for sp, o in O.OWN.items():
        if O.installed(sp):
            v = next(iter(o["heads"]))
            out.append((sp, icon(O.tex(sp, v), TINT[sp], "south"), f"{XENO_DIR}/Xeno_{sp}", list(o["xenotypes"]), None))
            out.append((sp, icon(O.tex(sp, v), TINT[sp], "east"), f"{GENE_DIR}/Gene_{sp}Head", [], O.gene_name(sp)))
    return out


def point(text: str, tag: str, name: str, path: str) -> str:
    """The def `name` with its iconPath set to `path` (added after the description when the def has none)."""
    m = re.search(rf"<{tag}(?: [^>]*)?>(?:(?!</{tag}>).)*?<defName>{name}</defName>.*?</{tag}>", text, re.S)
    if m is None:
        return text
    b = m.group(0)
    new = re.sub(r"<iconPath>[^<]*</iconPath>", f"<iconPath>{path}</iconPath>", b, count=1)
    if "<iconPath>" not in b:
        new = b.replace("</description>", f"</description>\n    <iconPath>{path}</iconPath>", 1)
    return text[:m.start()] + new + text[m.end():]


def icon_paths() -> dict:
    """{xenotype defName: icon path} of every installed species icon, for gen_races_mod.py: a re-run keeps them."""
    want = {**{X + x: sp for sp, (*_, xenos) in HEADS.items() for x in xenos}, **{x: sp for sp, o in O.OWN.items() for x in o["xenotypes"]}}
    return {x: f"{XENO_DIR}/Xeno_{sp}" for x, sp in want.items() if (O.TEX / f"{XENO_DIR}/Xeno_{sp}.png").is_file()}


def cmd_build(a) -> int:
    from PIL import Image, ImageDraw
    import species_parts
    out = Path(a.out) if a.out else species_parts.data().parent / "species_icons"
    rows = every()
    for sp, im, path, *_ in rows:
        f = out / f"{path}.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        im.save(f)
    big, across = 96, 12
    sheet = Image.new("RGBA", (across * (big + 8), -(-len(rows) // across) * (big + 50)), (42, 43, 44, 255))
    d = ImageDraw.Draw(sheet)
    for n, (sp, im, path, *_) in enumerate(rows):
        x, y = n % across * (big + 8), n // across * (big + 50)
        sheet.alpha_composite(im.resize((big, big), Image.LANCZOS), (x, y + 14))
        sheet.alpha_composite(im.resize((24, 24), Image.LANCZOS), (x, y + 14 + big))     # as small as the game shows it
        d.text((x + 2, y), sp, fill=(230, 230, 230, 255))
    sheet.save(out / "sheet.png")
    print(f"{len(rows)} icons -> {out}")
    return 0


def cmd_install(a) -> int:
    from PIL import Image, ImageChops
    stage = O.REPO / "Transient/species_icons"
    bad = n = 0
    rows = every()
    for sp, im, path, *_ in rows:
        live = O.TEX / f"{path}.png"
        if live.is_file() and ImageChops.difference(Image.open(live).convert("RGBA"), im).getbbox(alpha_only=False) is None:
            continue
        n += 1
        if a.dry_run:
            continue
        f = stage / f"{Path(path).name}.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        im.save(f)
        r = subprocess.run([sys.executable, "src/RimMandrake/Utils/art/art.py", "install", "StarWarsRaces", f"{path}.png", "--file", str(f), "--why",
                            f"made by species_icons.py from our own painted {sp} head"], cwd=O.REPO, capture_output=True, text=True,
                           timeout=600)       # hang guard: about 5 s each
        if r.returncode:
            print(path, "rc", r.returncode, (r.stdout + r.stderr).strip()[-200:])
            bad += 1
        f.unlink(missing_ok=True)
    print(f"{n} icon(s) {'to install' if a.dry_run else 'installed'}, {bad} failed")
    if bad or a.dry_run:
        return 1 if bad else 0
    for f in sorted(O.REPO.glob("src/RimStarWars/*/Defs/**/*.xml")):
        t = new = f.read_text(encoding="utf-8")
        for sp, im, path, xenos, gene in rows:
            for x in xenos:
                new = point(new, "XenotypeDef", x, path) if f">{x}<" in new else new
            if gene and f">{gene}</defName>" in new:
                new = point(new, "GeneDef", gene, path)
        if new != t:
            f.write_text(new, encoding="utf-8")
            print("points at our icons:", f.relative_to(O.REPO))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out")
    b.set_defaults(fn=cmd_build)
    i = sub.add_parser("install")
    i.add_argument("--dry-run", action="store_true")
    i.set_defaults(fn=cmd_install)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
