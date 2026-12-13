"""Compose current deck/cable textures and post candidates on the existing scene.

The renderer is the existing JettyBridgeRedesign scene with its post, deck and
cable hooks reading these assets. All dimensions come from the current style
XML. This is an offline projection, never a live capture. Towers stay upright
in both orientations. 152 px/cell matches the station-61 deck-square span.
"""
import sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw
from check import HERE, FLOW, ASSETS

sys.path.insert(0, str(HERE.parent / "JettyBridgeRedesign"))
import gen_render as G
import render as R

TEX = FLOW / "Textures"
STYLES = ET.parse(FLOW / "Defs/Pits/ThingDefs/RM_SuspensionStyles.xml").getroot()
TARGETS = [
    ("scrapper", "RM_SuspensionDeck_Steel_Scrapper"),
    ("industrial", "RM_SuspensionDeck_Steel_Industrial"),
    ("modern", "RM_SuspensionDeck_Steel_Modern"),
    ("futuristic", "RM_SuspensionDeck_Steel_Futuristic"),
    ("heavy", "RM_SuspensionDeck_Heavy_Industrial"),
    ("jetty_steel", "RM_SuspensionJetty_Steel_Industrial"),
    ("jetty_heavy", "RM_SuspensionJetty_Heavy_Industrial"),
]


def extension(name):
    sd = next(e for e in STYLES if e.findtext("defName") == name)
    return next(e for e in sd.findall("modExtensions/li")
                if e.get("Class", "").endswith("RM_DeckArtExtension"))


def scene(key, style, ns, ppc, before=False):
    ext = extension(style)
    look = style.rsplit("_", 1)[1]
    # Names in the original scene's spec; values in the shipped extension.
    fields = {"deck_w":"deckWidth", "post_h":"postHeight", "post_w":"postWidth",
              "post_out":"postOut", "post_inset":"postInset", "cable_w":"cableThick",
              "sag_low":"sagLow", "hanger_pitch":"hangerPitch", "hanger_w":"hangerFactor"}
    spec = {k:float(ext.findtext(v)) for k,v in fields.items() if ext.findtext(v)}
    # PrintEnd has no mockup lashing circles over the saddles. Suppress only
    # that decorative pass; the existing renderer retains it by default.
    spec.update(posts="twin", cable_end_h=.02, lashing_caps=False, fan=int(ext.findtext("fan", "1")),
                doubled=ext.findtext("doubled") == "true")
    # RM_RailingLayerMath.CableThicknessForLook: the same cut as PrintEnd.
    spec["cable_w"] *= {"Scrapper":.6,"Industrial":.6,"Modern":1,"Futuristic":.5}[look]
    strip = ext.findtext("strip")
    post = Image.open(HERE / ("before" if before else "candidates") / (key+".png")).convert("RGBA")
    cable = Image.open(TEX / (ext.findtext("cable")+".png")).convert("RGBA")

    def deck(n, look, spec, seed, ends, P):
        out = Image.new("RGBA", (n*P, P))
        for i in range(n):
            piece = "solo" if n == 1 else "root" if i == 0 else "tip" if i == n-1 else "mid"
            tile = Image.open(TEX / (strip+"_"+piece+".png")).convert("RGBA").resize((P,P), Image.Resampling.LANCZOS)
            out.alpha_composite(tile, (i*P,0))
        return out

    def tower(sc, draw, foot, h, w, look, kind, spec):
        H = h*sc.P*1.06
        width = min(max(H*post.width/post.height, w*1.1), w*1.9)
        im = post.convert("RGBa").resize((max(2,round(width)),round(H)), Image.Resampling.BOX).convert("RGBA")
        G.safe_paste(sc.img, im, foot[0]-im.width/2, foot[1]-im.height+.02*sc.P)

    def wire(sc, draw, p, h, q, g, w, look, spec, style=None):
        G.lay_along(sc.img, cable, sc.scr(p,h), sc.scr(q,g), w)

    R.HOOKS.update(deck=deck, post=tower, cable=wire)
    if "Jetty" in style:
        return R.jetty(look, spec, 5, "N" if ns else "E", 2, ppc, human=True)
    return R.bridge(look, spec, 5, ns, ppc, human=True)


def main():
    out = HERE / "evidence"
    out.mkdir(exist_ok=True)
    for key, style in TARGETS:
        for ppc in (152,32):
            images = []
            for ns in (False,True):
                old, new = scene(key,style,ns,ppc,True), scene(key,style,ns,ppc)
                panel = Image.new("RGB", (old.width*2,old.height+28), (42,39,35))
                panel.paste(old.convert("RGB"),(0,28)); panel.paste(new.convert("RGB"),(old.width,28))
                ImageDraw.Draw(panel).text((8,7),f"{key} {'NS' if ns else 'EW'} | BEFORE (left) / CANDIDATE (right) | offline | {ppc} px/cell",fill="white")
                images.append(panel)
            sheet = Image.new("RGB",(max(im.width for im in images),sum(im.height for im in images)),(42,39,35))
            y=0
            for im in images:
                sheet.paste(im,(0,y)); y+=im.height
            sheet.save(out / f"{key}_{ppc}.png")
            print(out / f"{key}_{ppc}.png")


if __name__ == "__main__":
    main()
