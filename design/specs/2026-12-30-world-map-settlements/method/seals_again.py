#!/usr/bin/env python3
"""seals_again.py - the five seals that showed a thing from Earth, painted again: the words for the picture model, and the cut.

  python3 seals_again.py words <sheet>              the words for one sheet of four candidates (draw: see below)
  python3 seals_again.py style OUT.png              the picture that goes with the words: four seals of the set that stay
  python3 seals_again.py cut <folder of the sheets>  writes ../assets/seals/<People>.webp for the six that were chosen

One sheet is one call:  codex_image.py edit --image style.png --prompt "$(python3 seals_again.py words deep)" --out cand_deep.png
Then src/RimUtinni/UtinniPatches/bake_settlement_art.py makes the seal, the sign of the hologram and the icon of the faction from the asset.

The user, 2026-12-31, of the signs of the world map: "please don't use terrestrial plants, animals, or vessels in these images". Until then the five showed a swordfish
(Deepwater), three leaves (Wildsteam), a human skull with spanners (Junkers), a honeycomb (Hive) and the ladder of DNA (Helix). The other seven are signs of Star Wars itself and stay.
Clan is the sign of the player's own clan: until then its settlement had the plain house of the game.
Needs numpy, scipy and Pillow.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEALS = os.path.join(HERE, "..", "assets", "seals")
STAY = "Empire Tusken Moot Blackstar".split()
CORNERS = ("Top left", "Top right", "Bottom left", "Bottom right")
CHOSEN = dict(Deepwater=("deep", 0), Wildsteam=("wild", 1), Junkers=("junk", 1), Hive=("hive", 0), Helix=("helix", 1),
              Clan=("clan", 1))      # which candidate of which sheet. The judge that chose had not made them

HEAD = """Square sheet with four separate round medals in a 2 by 2 grid, one centred in each quarter, all exactly the same size, with a wide empty transparent gap between them. Fully transparent background with real alpha.
Image 1 shows four other medals of the same set: match their metal, their rim, their size of relief, their light and their wear exactly, but copy none of their emblems.
Each medal is a thick round coin of old worn metal seen from straight above: a plain narrow raised rim, a darker recessed field, and one emblem standing out in bright polished raised relief, large, filling three quarters of the medal, in a few bold unbroken shapes, so that the sign reads as light on dark even when the medal is shrunk to 30 pixels. Scratches, dents, dust in the grooves.
NOTHING FROM EARTH: this is a far world of starships, droids and strange peoples. The emblem shows no plant, no leaf, no tree, no flower, no fish, no whale, no bird, no shell, no animal, no boat, no anchor, no ship's wheel, no crown, no Celtic knot, no hot-spring sign, no flame, no sign that is known from Earth.
"""
TAIL = "\nAll four have the same metal: %s. Light: strong light from the top left, bright upper-left bevels, dark lower-right bevels. Realistic photographed metal in muted colour. No text, no letters."
SHEETS = dict(
    deep=("teal verdigris bronze field with the emblem in pale worn bronze", [
        "two long webbed hands of an amphibian alien, three broad fingers each with round suction tips, seen from the front, rising from the lower rim and held open like a bowl, and between them one large perfect ball of water that floats free, cut across its middle by one level line",
        "the head of a Mon Calamari of Star Wars seen exactly from the front as a bold sign: a very tall broad dome of a skull, two huge round eyes set far out at both sides, a wide flat mouth line, two short chin barbels",
        "a deep cistern seen in section: three nested arches of an alien vault, smooth and stretched to one side, over one large drop of water that hangs in the middle, and under it three level lines of water",
        "one great round water gate of an alien lock: a thick ring of six curved overlapping iris blades nearly closed, with one big drop of water in the small opening in its middle",
    ]),
    wild=("bright moss-green enamel field, clearly green, with the emblem in pale worn bronze", [
        "a bowcaster of a far world, lying diagonally as a bold sign: one long thick straight gun body with a shoulder stock at the lower left, a round sight on top and a wide muzzle at the upper right; across it near the muzzle a short thick bow, curved backward, with one big round metal ball on each bow tip and a taut double cord from tip to tip",
        "a bowcaster of a far world, seen from straight above, pointing up, as a bold sign: a long thick gun body from the lower rim to the upper rim, near its top a wide shallow bow that sweeps downward at both sides, one big round metal ball on each bow tip, and a taut cord from each ball back to the gun body, so that bow and cord make a wide arrowhead",
        "the face of a kind shaggy giant of the forest seen exactly from the front as a bold sign: a broad round head covered in long hair that falls in seven thick locks from the crown to below the chin, a flat broad ape-less nose, two deep round eyes, a wide closed mouth with two short lower teeth, and across the chest under it one thick strap with four square blocks",
        "two huge open shaggy arms seen from the front that bend round and hold one round house pod with one round lit door between them, the whole a closed circle",
    ]),
    junk=("burnt orange-brown rusty iron with a dark soot-black field, the emblem in bright worn iron", [
        "a heavy welded armour helmet of an industrial spacer, seen from the front: a wide squat dome of thick riveted plates, one narrow dark slit for the eyes, a big round grille of four bars where the mouth is, two short exhaust pipes at the sides; behind it two crossed hydraulic claws, each with two thick pincer jaws",
        "a heavy welded armour helmet of an industrial spacer, seen from the front, shaped like a broad brute face: two uneven round lens eyes, one large and one small, thick weld seams, a jaw of five square steel blocks; behind it two crossed cutting torches of a far world with round nozzles",
        "one great mechanical claw of a scrap walker seen from the front: three thick jointed pincers that close on a torn hull plate",
        "a torn hull plate with a ragged lower edge, and standing out on it a brute welded helmet with one wide dark eye slit and square steel teeth",
    ]),
    hive=("red clay-coloured copper with a dark red-brown field, the emblem in bright copper", [
        "the head of a Geonosian of Star Wars seen exactly from the front as a bold sign: a long narrow skull that rises to a tall blunt crest, two bulging oval eyes set far apart, flat ridged cheeks that flare out like shields, a small narrow mouth",
        "a foundry tower of a far world: five tall uneven tapering spires of chewed rock grown together, the middle one highest, each with a few dark round holes, and under them one bright open forge mouth",
        "seven chambers of very different size and uneven rounded shape grown together in a loose curl round one large round forge hole, like cells of chewed clay; no regular hexagon, no honeycomb",
        "two narrow ribbed alien wings that point down at both sides of one tall blunt spire with a round forge hole in its middle",
    ]),
    helix=("pale lilac silver with a dark violet field, the emblem in bright silver", [
        "a rising stair of eight thick wedge-shaped steps that turn round one thin upright needle, wide at the foot and small at the top, seen from the front, and over the top step one bright faceted crystal; no second strand, no rungs, no ladder",
        "three thick smooth bands that rise side by side from one point at the bottom, twist once round each other and open wide at the top round one round bright pearl; no rungs between them, not a double helix",
        "the outline of a tall slender alien body with its arms at its sides, drawn as three nested outlines, each one larger and cleaner than the one inside it, in the innermost one small bright ball",
        "one tall smooth narrow oval pod standing upright, held between two unequal curved prongs of a machine, and in the pod one thin rising spiral line",
    ]),
    clan=("dark blue-green enamel field with the emblem in pale worn steel", [
        "a sandcrawler of Star Wars seen from the side as a bold solid sign: one huge slab of a hull whose high front slopes forward over the ground like a wedge, the back end lower and straight, two thick plain tracks under it with a gap between them, one row of three small dark ports high on the hull; no wheels, no chimney, no house, no train",
        "a sandcrawler of Star Wars seen exactly from the front as a bold solid sign: a tall slab of a hull that is wide at the top and narrow at the foot, a great dark loading mouth with its ramp let down in the middle, two bright eye lamps high up, a thick track at each side",
        "two small hooded figures of Jawas of Star Wars seen from the front as a bold sign, side by side, with round glowing eyes and no face, who hold one big round machine part high over their heads between them",
        "one open three-fingered gloved hand seen from the front, and over its palm a droid's round eye with one ring round it",
    ]))


def words(sheet):
    metal, four = SHEETS[sheet]
    return HEAD + "\n".join("%s: %s." % (c, t) for c, t in zip(CORNERS, four)) + TAIL % metal


def style(out):
    from PIL import Image
    im = Image.new("RGBA", (1040, 1040), (0, 0, 0, 0))
    for i, k in enumerate(STAY):
        im.paste(Image.open(os.path.join(SEALS, k + ".webp")).convert("RGBA").resize((500, 500)), (10 + (i % 2) * 520, 10 + (i // 2) * 520))
    im.save(out)


# {people: (how much of its own colour the enamel of the field takes, the colour of a middle light, how much brighter the metal of the emblem is)}. A dark field lost its colour at
# 30 pixels, and three of the five are faces
ENAMEL = dict(Deepwater=(0.75, (12, 70, 68), 1.12), Wildsteam=(0.75, (46, 62, 20), 1.10), Junkers=(0.35, (44, 24, 16), 1.42), Hive=(0.0, None, 1.12), Helix=(0.35, (70, 42, 88), 1.05), Clan=(0.0, None, 1.1))


def cut(folder):
    import numpy as np
    from PIL import Image, ImageFilter
    from scipy import ndimage as nd
    for name, (sheet, at) in CHOSEN.items():
        a = np.asarray(Image.open(os.path.join(folder, "cand_%s.png" % sheet)).convert("RGBA")).astype(float)
        h = a.shape[0] // 2
        q = a[(at // 2) * h:(at // 2 + 1) * h, (at % 2) * h:(at % 2 + 1) * h]
        label, n = nd.label(q[..., 3] > 128)
        disc = nd.binary_fill_holes(label == 1 + int(np.argmax(nd.sum(label > 0, label, range(1, n + 1)))))
        disc = nd.binary_opening(disc, iterations=6)                  # specks of colour that the drawing left on the rim
        ys, xs = np.where(disc)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        inside = nd.binary_erosion(disc, iterations=3)
        near = nd.distance_transform_edt(~inside, return_distances=False, return_indices=True)
        rgb = q[..., :3][near[0], near[1]]                            # under the clear parts lies the nearest colour of the rim
        way, share, tone, metal = nd.distance_transform_edt(disc) / ((x1 - x0) / 2), *ENAMEL[name]
        light = np.asarray(Image.fromarray(rgb.astype("uint8")).convert("L").filter(ImageFilter.GaussianBlur(1.2))).astype(float)
        dark = np.clip((92 - light) / 34, 0, 1)
        rgb = rgb * (1 + (metal - 1) * (1 - dark) * np.clip((way - 0.07) / 0.03, 0, 1))[..., None]
        if share:
            field = dark * np.clip((way - 0.07) / 0.03, 0, 1) * share
            own = np.array(tone, float) * (0.42 + light[..., None] / 78)
            rgb = rgb * (1 - field[..., None]) + own * field[..., None]
        out = np.dstack([rgb, 255.0 * disc])[y0:y1, x0:x1]
        im = Image.fromarray(np.clip(out, 0, 255).astype("uint8"), "RGBA")
        small = im.convert("RGB").resize((484, 490), Image.LANCZOS)
        cover = im.getchannel("A").resize((484, 490), Image.LANCZOS)
        whole = Image.new("RGBA", (512, 512), tuple(int(v) for v in rgb[y0 + 4, (x0 + x1) // 2]) + (0,))
        small.putalpha(cover)
        whole.paste(small, (14, 11))
        whole.save(os.path.join(SEALS, name + ".webp"), quality=94, method=6)
        print(name)


if __name__ == "__main__":
    dict(words=lambda s: print(words(s)), style=style, cut=cut)[sys.argv[1]](sys.argv[2])
