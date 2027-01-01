#!/usr/bin/env python3
"""skin_home.py: the Python reader of the one home of the interface skin (Textures/Skin/skin.xml), its checks, and the
writer of the RimThemes theme's colours from it. Page: design/specs/2026-12-31-jawa-interface/one_skin.md.

    python3 skin_home.py check     one line for each fault; exit 1 when there is one
    python3 skin_home.py sync      write the home's colours into the RimThemes theme's meta.xml
    python3 skin_home.py css       print the colours as CSS variables (for a mock page)

Danger guarded: two homes. The RimThemes theme folder keeps its own copy of some colours and pictures (RimThemes
reads only its own files), so `check` fails when a copy differs from the home; `sync` rewrites the meta.xml colours
and `_artsrc/gen_skin.py` copies the button pictures.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
THEME = os.path.join("RimThemes", "Utinni Shell")
# the home's <game> fields that RimThemes also sets, and the key or file name it uses for each
THEME_COLOUR_KEYS = {
    "Verse.Widgets.WindowBGFillColor": "Widgets.WindowBGFillColor",
    "Verse.Widgets.WindowBGBorderColor": "Widgets.WindowBGBorderColor",
    "Verse.Widgets.MenuSectionBGFillColor": "Widgets.MenuSectionBGFillColor",
    "Verse.Widgets.MenuSectionBGBorderColor": "Widgets.MenuSectionBGBorderColor",
    "Verse.Widgets.OptionUnselectedBGFillColor": "Widgets.OptionUnselectedBGFillColor",
    "Verse.Widgets.OptionSelectedBGFillColor": "Widgets.OptionSelectedBGFillColor",
    "Verse.GenUI.MouseoverColor": "GenUI.MouseoverColor",
    "Verse.FloatMenuOption.ColorBGActive": "FloatMenuOption.ColorBGActive",
    "Verse.FloatMenuOption.ColorBGActiveMouseover": "FloatMenuOption.ColorBGActiveMouseover",
}
THEME_TEXTURE_FILES = {
    "Verse.Widgets.ButtonBGAtlas": "Widgets.ButtonBGAtlas.png",
    "Verse.Widgets.ButtonBGAtlasMouseover": "Widgets.ButtonBGAtlasMouseover.png",
    "Verse.Widgets.ButtonBGAtlasClick": "Widgets.ButtonBGAtlasClick.png",
    "Verse.Command.BGTex": "Command.BGTex.png",
}
# The pairs of text colour and ground that a window shows, and the least contrast of each (WCAG 2: 7 is the strict bar
# for small text, 4.5 the bar for text). Danger guarded: amber on dark glass that reads well in a picture and tires the
# eye over a whole game.
CONTRAST = [(text, ground, 7.0) for text in ("ink", "quiet", "link", "linkOver", "bad", "good") for ground in ("face", "plate", "menuRow")]
CONTRAST += [("ink", "plateChosen", 7.0), ("ink", "menuRowHover", 7.0), ("quiet", "plateChosen", 3.5), ("inkOnLit", "litTop", 7.0), ("inkOnLit", "litBottom", 7.0)]
CONTRAST += [("heading", "face", 7.0), ("key", "plate", 7.0), ("researchLockedInk", "researchLocked", 5.5), ("quiet", "labelPlate", 5.5)] + [("ink", bar, 5.5) for bar in ("barCalm", "researchDone", "researchNow")]
# strong to weak: long text, then what matters, then what rests
STRENGTHS = ("ink", "accent", "line", "lineDim")


class SkinError(Exception):
    pass


def parse_colour(text):
    parts = [p.strip() for p in (text or "").split(",")]
    if len(parts) not in (3, 4):
        raise SkinError("not r,g,b or r,g,b,a: %r" % text)
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        raise SkinError("not r,g,b or r,g,b,a: %r" % text)
    if any(n < 0 or n > 255 for n in nums):
        raise SkinError("a part is outside 0 to 255: %r" % text)
    return tuple(int(n) if n == int(n) else n for n in nums)


def luminance(c):
    f = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in (x / 255.0 for x in c[:3])]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def contrast(a, b):
    """The WCAG 2 contrast of two colours, 1 to 21."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def over(top, under):
    """`top` with its own alpha, laid over the opaque colour `under`."""
    a = (top[3] if len(top) == 4 else 255) / 255.0
    return tuple(t * a + u * (1 - a) for t, u in zip(top[:3], under[:3]))


def read(mod_dir=HERE):
    """{'name', 'colours': {name: (r,g,b[,a])}, 'textures': {name: path}, 'numbers': {name: float},
    'game': [{'field', 'colour'|'texture'|'solid'}]}. Raises SkinError on a file that the game would refuse."""
    path = os.path.join(mod_dir, "Textures", "Skin", "skin.xml")
    if not os.path.isfile(path):
        raise SkinError("no home: %s is missing" % path)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        raise SkinError("%s is not XML: %s" % (path, e))
    if root.tag != "Skin":
        raise SkinError("the root element is %r, not Skin" % root.tag)
    home = {"name": (root.findtext("name") or "").strip(), "colours": {}, "textures": {}, "glows": {}, "numbers": {}, "game": []}
    for el in root.find("colours") if root.find("colours") is not None else []:
        try:
            home["colours"][el.tag] = parse_colour(el.text)
        except SkinError as e:
            raise SkinError("colour <%s>: %s" % (el.tag, e))
    for el in root.find("textures") if root.find("textures") is not None else []:
        home["textures"][el.tag] = (el.text or "").strip()
        if el.get("glow"):
            home["glows"][el.tag] = el.get("glow").strip()
    for el in root.find("numbers") if root.find("numbers") is not None else []:
        try:
            home["numbers"][el.tag] = float(el.text)
        except (TypeError, ValueError):
            raise SkinError("number <%s> is not a number: %r" % (el.tag, el.text))
    for li in root.find("game") if root.find("game") is not None else []:
        line = {c.tag: (c.text or "").strip() for c in li}
        kinds = [k for k in ("colour", "texture", "solid") if k in line]
        if not line.get("field") or len(kinds) != 1:
            raise SkinError("a <game> line needs one <field> and one of <colour>, <texture>, <solid>: %r" % line)
        name = line[kinds[0]]
        if name not in (home["textures"] if kinds[0] == "texture" else home["colours"]):
            raise SkinError("<game> field %s asks for %s %r, which the home does not name" % (line["field"], kinds[0], name))
        home["game"].append(line)
    return home


def theme_colour(c):
    return "(%s)" % ",".join(str(x) for x in c)


def _texture_file(mod_dir, content_path):
    return os.path.join(mod_dir, "Textures", *content_path.split("/")) + ".png"


def check_colours(colours):
    """Faults of legibility: a text colour too near its ground, or the strengths of amber out of their order."""
    bad = []
    ground = colours.get("face")
    for text, under, least in CONTRAST:
        if text not in colours or under not in colours or ground is None:
            bad.append("contrast of %s on %s: the home does not name both" % (text, under))
            continue
        got = contrast(colours[text], over(colours[under], ground))
        if got < least:
            bad.append("contrast of %s on %s is %.1f, under %.1f: the text is hard to read" % (text, under, got, least))
    light = [(n, luminance(colours[n])) for n in STRENGTHS if n in colours]
    for (a, la), (b, lb) in zip(light, light[1:]):
        if la <= lb:
            bad.append("the light of %s is not stronger than that of %s: what rests would outshine what matters" % (a, b))
    if ground is not None and len(ground) == 4 and ground[3] != 255:
        bad.append("face is not opaque: the scene would show through each window")
    return bad


def check_pictures(mod_dir, home):
    """Faults of the pictures: one is missing, a glow twin has another size, or the frame does not fit a window."""
    from PIL import Image
    bad, size = [], {}
    for name, content_path in sorted(home["textures"].items()):
        p = _texture_file(mod_dir, content_path)
        if not os.path.isfile(p):
            bad.append("texture %s: no picture at Textures/%s.png" % (name, content_path))
            continue
        with Image.open(p) as im:
            size[name] = im.size
        glow = home["glows"].get(name)
        if glow and not os.path.isfile(_texture_file(mod_dir, glow)):
            bad.append("texture %s: no glow picture at Textures/%s.png" % (name, glow))
        elif glow:
            with Image.open(_texture_file(mod_dir, glow)) as im:
                if im.size != size[name]:
                    bad.append("texture %s is %dx%d and its glow picture %dx%d: the two cannot be mixed" % ((name,) + size[name] + im.size))
    num = home["numbers"]
    corner, depth = num.get("windowFrameCorner", 0), num.get("windowFrameDepth", 0)
    if depth > 18 or depth > corner:
        bad.append("windowFrameDepth is %g: over 18 px (Window.Margin) or over the corner, the frame covers a window's content" % depth)
    if "windowCorners" in size:
        for p in [_texture_file(mod_dir, home["textures"]["windowCorners"])] + (
                [_texture_file(mod_dir, home["glows"]["windowCorners"])] if "windowCorners" in home["glows"] else []):
            if not os.path.isfile(p):
                continue
            im = Image.open(p).convert("RGBA")
            if im.size != (corner * 4, corner * 4):
                bad.append("windowCorners is %dx%d: four corners of %g px at two picture pixels each are %gx%g" % (im.size + (corner, corner * 4, corner * 4)))
                continue
            alpha = im.getchannel("A")
            inside = alpha.crop((int(depth * 2), int(depth * 2), int(corner * 4 - depth * 2), int(corner * 4 - depth * 2)))
            if inside.getextrema()[1] >= 128:
                bad.append("windowCorners paints over the content area of a window (inside %g px)" % depth)
            band = next((i for i in range(im.width) if alpha.getpixel((i, im.height // 2)) < 200), im.width) / 2.0
            if num.get("windowFaceInset", 0) >= band:
                bad.append("windowFaceInset %g is not under the frame's %g px band: the map would show between them" % (num.get("windowFaceInset", 0), band))
    for name, flat in (("windowEdgeH", 1), ("windowEdgeV", 0)):
        if name in size and size[name][flat] != depth * 4:
            bad.append("%s is %dx%d: its two edges side by side are %g px deep" % ((name,) + size[name] + (depth * 4,)))
    if "windowFace" in size and "quiet" in home["colours"]:
        im = Image.open(_texture_file(mod_dir, home["textures"]["windowFace"])).convert("RGB")
        top = tuple(e[1] for e in im.getextrema())
        got = contrast(home["colours"]["quiet"], top)
        if got < 7.0:
            bad.append("the brightest place of the glass leaves quiet text a contrast of %.1f, under 7" % got)
    return bad


def check(mod_dir=HERE):
    """A list of faults; empty when the home is whole and the RimThemes copies match it."""
    try:
        home = read(mod_dir)
    except SkinError as e:
        return [str(e)]
    bad = []
    if not home["game"]:
        bad.append("the home's <game> list is empty: the skin would reach nothing")
    bad += check_colours(home["colours"]) + check_pictures(mod_dir, home)
    meta_path = os.path.join(mod_dir, THEME, "meta.xml")
    if os.path.isfile(meta_path):
        meta = ET.parse(meta_path).getroot()
        for line in home["game"]:
            key = THEME_COLOUR_KEYS.get(line["field"])
            if key and "colour" in line:
                want = theme_colour(home["colours"][line["colour"]])
                got = (meta.findtext(key) or "").strip()
                if got != want:
                    bad.append("RimThemes meta.xml %s is %s, the home says %s (run skin_home.py sync)" % (key, got or "missing", want))
            fname = THEME_TEXTURE_FILES.get(line["field"])
            if fname and "texture" in line:
                a = _texture_file(mod_dir, home["textures"][line["texture"]])
                b = os.path.join(mod_dir, THEME, "Textures", fname)
                if os.path.isfile(a) and (not os.path.isfile(b) or open(a, "rb").read() != open(b, "rb").read()):
                    bad.append("RimThemes picture %s differs from the home's %s" % (fname, line["texture"]))
    return bad


def sync(mod_dir=HERE):
    """Write the home's colours into the theme's meta.xml (only the keys that the home also sets). Returns the count changed.
    The theme's pictures come from _artsrc/gen_textures.py and gen_skin.py copies them to the home's paths."""
    home = read(mod_dir)
    meta_path = os.path.join(mod_dir, THEME, "meta.xml")
    text = open(meta_path, encoding="utf-8").read()
    changed = 0
    for line in home["game"]:
        key = THEME_COLOUR_KEYS.get(line["field"])
        if not key or "colour" not in line:
            continue
        want = theme_colour(home["colours"][line["colour"]])
        pat = re.compile(r"(<%s>)([^<]*)(</%s>)" % (re.escape(key), re.escape(key)))
        m = pat.search(text)
        if m is None:
            text = text.replace("</RimThemes>", "  <%s>%s</%s>\n</RimThemes>" % (key, want, key))
            changed += 1
        elif m.group(2).strip() != want:
            text = pat.sub(lambda mm: mm.group(1) + want + mm.group(3), text, count=1)
            changed += 1
    if changed:
        open(meta_path, "w", encoding="utf-8").write(text)
    return changed


def css(mod_dir=HERE):
    home = read(mod_dir)
    out = []
    for name, c in home["colours"].items():
        out.append("  --%s: rgba(%s,%s,%s,%.3g);" % (name, c[0], c[1], c[2], (c[3] / 255.0) if len(c) == 4 else 1))
    return ":root {\n%s\n}" % "\n".join(out)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="The one home of the interface skin: check it, write the RimThemes copies, or print it as CSS.")
    ap.add_argument("cmd", nargs="?", default="check", choices=("check", "sync", "css"),
                    help="check (default): faults, exit 1 when there is one; sync: write the RimThemes meta.xml colours; css: print CSS variables")
    cmd = ap.parse_args(argv[1:]).cmd
    try:
        if cmd == "check":
            bad = check()
            for b in bad:
                print("FAULT  " + b)
            print("skin home: %s" % ("%d fault(s)" % len(bad) if bad else "whole, and the RimThemes copies match"))
            return 1 if bad else 0
        if cmd == "sync":
            print("skin home: %d key(s) of the RimThemes meta.xml changed" % sync())
            return 0
        if cmd == "css":
            print(css())
            return 0
    except SkinError as e:
        print("FAULT  %s" % e)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
