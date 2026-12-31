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
    home = {"name": (root.findtext("name") or "").strip(), "colours": {}, "textures": {}, "numbers": {}, "game": []}
    for el in root.find("colours") if root.find("colours") is not None else []:
        try:
            home["colours"][el.tag] = parse_colour(el.text)
        except SkinError as e:
            raise SkinError("colour <%s>: %s" % (el.tag, e))
    for el in root.find("textures") if root.find("textures") is not None else []:
        home["textures"][el.tag] = (el.text or "").strip()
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


def check(mod_dir=HERE):
    """A list of faults; empty when the home is whole and the RimThemes copies match it."""
    try:
        home = read(mod_dir)
    except SkinError as e:
        return [str(e)]
    bad = []
    if not home["game"]:
        bad.append("the home's <game> list is empty: the skin would reach nothing")
    from PIL import Image
    for name, content_path in sorted(home["textures"].items()):
        p = _texture_file(mod_dir, content_path)
        if not os.path.isfile(p):
            bad.append("texture %s: no picture at Textures/%s.png" % (name, content_path))
    frame = home["textures"].get("windowFrame")
    if frame and os.path.isfile(_texture_file(mod_dir, frame)):
        im = Image.open(_texture_file(mod_dir, frame)).convert("RGBA")
        if im.width != im.height or im.width % 4:
            bad.append("windowFrame is %dx%d: a 9-slice atlas is square, its side a multiple of 4" % im.size)
        elif im.getpixel((im.width // 2, im.height // 2))[3] != 0:
            bad.append("windowFrame has no clear middle: it would cover the window's face")
        else:
            # the solid band, counted from the left edge at mid height (the thin line inside it is not band)
            band = next(i for i in range(im.width // 2 + 1) if im.getpixel((i, im.height // 2))[3] < 200)
            if home["numbers"].get("windowFaceInset", 0) >= band:
                bad.append("windowFaceInset %g is not under the frame's %d px band: the map would show between them"
                           % (home["numbers"].get("windowFaceInset", 0), band))
            if band > 18:
                bad.append("the frame's band is %d px: over 18 px it covers a window's content (Window.Margin)" % band)
            elif im.width > 36 and im.crop((18, 18, im.width - 18, im.height - 18)).getchannel("A").getextrema()[1] >= 200:
                bad.append("windowFrame paints opaque pixels inside the 18 px Window.Margin content area")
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
