"""Paint one sheet of liquid containers through the one Codex door: `python3 paint.py <pair> [<pair> ...]`, or `--print`.

One sheet is one pair of container and material: 4 columns (the looks) x 3 rows (full, empty, dirty). The painter works in
key colours that cut.py reads: neutral grey is the container's own material (mask green), magenta is the liquid or the dirt
(mask red), pure green is a second metal that never takes the material's colour, every other hue is plain paint."""
import argparse, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODEX = Path(os.environ.get("RM_IMAGE_SKILLS_ROOT", os.path.expanduser("~/dev/MandrakeWorkflows/skills"))) / "generating-images/scripts/codex_image.py"

COMMON = """Canvas 2048x1536, landscape, on a fully transparent background with real alpha. A sprite sheet of {what}: exactly 12 separate
objects in a strict grid of 4 columns and 3 rows, every object centred in its own 512x512 cell with wide empty space around it, all the
same height, nothing crossing into a neighbour's cell.

Style and camera: the painterly RimWorld item style of image 1 (hand-painted, soft shading, no drawn outline, bold shapes that read at
40 pixels), the same slightly raised front view as image 1, light from above. Image 1 shows today's four looks, left to right; take each
look's character from its column, and build the object from {material}.

Colours are a strict code:
- {material} is painted ONLY in neutral greyscale, bright: light greys and whites with soft grey shading and texture.
- {red} is painted in saturated magenta (#FF00FF, darker magenta for shading). Magenta appears nowhere else.
- {second}
- Painted accents named below use red, orange, yellow, teal or blue.
Every lamp or indicator is a small dark unlit slot.

The columns, left to right:
{cols}

The rows. The object in one column is the same object, same size, same position, same angle in all three rows; only its state changes:
{rows}"""

SECOND = "{} painted in shaded pure green (#00FF00, darker green for shading), as a code colour for plain iron. Green appears nowhere else."
PAIRS = {
 "bottle_metal": dict(what="metal drinking flasks", material="solid opaque metal", red="Dried dirt",
  second=SECOND.format("Small fittings that are not the body (retaining chain, wire, clasp) are"),
  cols="""1. Scrapper: an oddly shaped, lopsided hammered flask beaten from scrap plates, dented, riveted patch, rough weld seams, bent neck, wire wrapped round the neck.
2. Industrial: a plain straight cylindrical canteen flask of one pressed sheet with two rolled ribs and a knurled screw cap, a hazard-stripe band in yellow and dark grey.
3. Modern: a slim soda-style drawn-aluminium bottle with a curved waist that ends below in a plain straight cylinder with a flat rolled rim, like the foot of a drinks can, smooth brushed metal with bright streak reflections, a wide printed swirl label band in red, orange, yellow and teal around the middle, a crimped screw cap.
4. Futuristic: a hexagonal faceted metal canteen: plain solid front face with one engraved seam across it, dark bevelled side panels, a hexagonal cap.
All four bodies are unbroken metal from neck to base.""",
  rows="""Row 1, FULL: closed, the metal cap screwed on tight, clean.
Row 2, EMPTY: open, the cap is off and hangs on its short green chain beside the neck, the open round mouth shows a dark hollow, clean.
Row 3, DIRTY: exactly as row 2, plus a crust of dried magenta dirt around the lip of the open mouth and a few thin dried magenta drips running down the neck and shoulder."""),
 "bottle_leather": dict(what="leather water skins", material="thick stitched leather", red="Dried dirt",
  second=SECOND.format("Metal fittings (buckles, rivets, neck ring, clasp) are"),
  cols="""1. Scrapper: a lumpy odd-shaped skin sewn from mismatched hide scraps with big crude laced stitches, a neck bound with cord, a whittled plug.
2. Industrial: a plain upright leather flask with even stout seams down both sides, a moulded leather collar, a green screw stopper, a short shoulder strap.
3. Modern: a slim neat bota-style skin with fine double stitching and a wide woven band in red, orange, yellow and teal stripes round the middle, a green spout.
4. Futuristic: a hexagonal panelled leather canteen, six flat stitched panels held in a slim dark charcoal frame, a hexagonal green cap.""",
  rows="""Row 1, FULL: plump, round and taut, stopper pushed in, clean.
Row 2, EMPTY: slack and sagging, the sides caved in with soft folds and creases, the stopper out and hanging on a cord beside the neck, a dark open mouth, clean.
Row 3, DIRTY: exactly as row 2, plus a crust of dried magenta dirt around the lip of the open mouth and a few thin dried magenta drips running down the neck."""),
 "bottle_glass": dict(what="everyday glass drink bottles", material="thick clear glass", red="The liquid (rows 1) or dried residue (row 3)",
  second=SECOND.format("The metal caps, wires and frames are"),
  cols="""1. Scrapper: an oddly shaped, lopsided bottle of remelted wavy thick glass, uneven shoulders, bubbles in the glass, a hammered green cap, green wire twisted round the neck, a riveted green metal patch low on one side.
2. Industrial: a plain straight cylindrical glass water bottle with thick heavy base, moulded ribs, a wide mouth and a green screw cap.
3. Modern: a slim classic glass soda bottle with a curved waist, moulded vertical flutes and a flat thick round glass base, a wide printed swirl label band in red, orange, yellow and teal round the middle, a green crown cap.
4. Futuristic: a hexagonal glass canteen, flat glass facets held between slim green metal edge rails, with a hexagonal green cap and base.
The glass is painted as solid light grey glass with crisp white reflections along the edges, a thick visible base and a darker grey hollow inside.""",
  rows="""Row 1, FULL: filled with flat calm magenta liquid from the base up to the shoulder, a clear level line, bare glass above the level, white reflections of the glass running over the liquid.
Row 2, EMPTY: only bare clean glass, the far wall and thick base visible through it.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue inside: a thin uneven crust on the very bottom, no deeper than a tenth of the bottle, and a few thin broken vertical dried streaks on the walls; most of the glass stays bare."""),
 "bucket_metal": dict(what="metal buckets", material="solid metal", red="The liquid (row 1) or dried residue (row 3)",
  second=SECOND.format("The wire bail handles and their pivots are"),
  cols="""1. Scrapper: a crooked eight-sided bucket of riveted mismatched scrap plates with sound watertight sides, dents, weld seams, a rope-wrapped handle.
2. Industrial: a straight round galvanised pail with a rolled rim, two pressed ribs and a hazard-stripe band in yellow and dark grey.
3. Modern: a smooth round pressed-metal pail with a pouring lip, a broad glossy orange painted band round the middle and an orange handle grip, bare metal above and below the band.
4. Futuristic: a hexagonal machined metal bucket with chamfered panels, dark seams, dark unlit slots.""",
  rows="""Row 1, FULL: the open top shows a flat calm magenta liquid surface close to the brim.
Row 2, EMPTY: the open top shows the bare clean inner wall and the bare floor deep inside, softly shadowed.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue inside: an uneven dried patch on the floor deep inside and a few thin broken dried streaks down the inner wall; most of the inner wall stays bare."""),
 "bucket_wood": dict(what="wooden buckets", material="wood: upright staves with visible grain and gaps", red="The liquid (row 1) or dried residue (row 3)",
  second=SECOND.format("The iron hoops, handle wires and brackets are"),
  cols="""1. Scrapper: a crooked bucket of mismatched rough staves of uneven height, one nailed patch board, one bent green hoop, a rope handle in frayed yellow-brown rope.
2. Industrial: a straight coopered pail of even staves with two broad green iron hoops, a hazard-stripe band painted in yellow and dark grey on the staves, a green wire handle with a wooden grip.
3. Modern: a neat pail of smooth narrow planed staves with a broad glossy orange painted band round the middle, two slim green hoops, a green handle with an orange grip.
4. Futuristic: a hexagonal bucket of six flat laminated wood panels held in slim dark charcoal corner rails, a flat charcoal handle.""",
  rows="""Row 1, FULL: the open top shows a flat calm magenta liquid surface close to the brim.
Row 2, EMPTY: the open top shows the bare clean inner staves and the bare wooden floor deep inside, softly shadowed.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue inside: an uneven dried patch on the floor deep inside and a few thin broken dried streaks down the inner staves; most of the inner wall stays bare."""),
 "bucket_leather": dict(what="leather buckets", material="thick stiff stitched leather", red="The liquid (row 1) or dried residue (row 3)",
  second=SECOND.format("Metal fittings (rim rings, rivets, buckles, handle rings) are"),
  cols="""1. Scrapper: a slumped lopsided bucket sewn from mismatched hide scraps with big crude laced stitches, a rough rim bound with cord, a twisted leather handle.
2. Industrial: a straight round old-fire-brigade leather bucket with a stout riveted side seam, a rolled leather rim, a stitched base, a hazard-stripe band painted in yellow and dark grey, a leather strap handle on green rings.
3. Modern: a neat round smooth leather bucket with fine double stitching, a broad glossy orange painted band round the middle, a leather strap handle with an orange grip.
4. Futuristic: a hexagonal bucket of six flat stitched leather panels in slim dark charcoal corner rails, a flat leather strap handle.""",
  rows="""Row 1, FULL: the open top shows a flat calm magenta liquid surface close to the brim.
Row 2, EMPTY: the open top shows the bare clean inner leather and the bare stitched floor deep inside, softly shadowed.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue inside: an uneven dried patch on the floor deep inside and a few thin broken dried streaks down the inner wall; most of the inner wall stays bare."""),
 "barrel_metal": dict(what="metal liquid drums", material="solid metal", red="The liquid (row 1) or dried residue (row 3)",
  second=SECOND.format("The frame and clamps round the glass gauge, and the bung chain, are"),
  cols="""1. Scrapper: a dented lopsided drum of riveted scrap plates, weld seams, a torn edge folded over.
2. Industrial: a standard straight steel drum with two rolled hoops, bare metal, a hazard-stripe band in yellow and dark grey round the middle.
3. Modern: a smooth rounded metal keg with rolled collars and a painted band of red, white-free yellow and blue stripes round the middle.
4. Futuristic: a hexagonal machined metal cask with chamfered panels, dark seams, dark unlit slots.
Each drum has on its front one broad upright glass gauge, a fifth of the drum's width and half its height, in a green frame, and one round bung hole in its top face.""",
  rows="""Row 1, FULL: the bung is screwed into the top, and the gauge is filled with flat magenta liquid to near its top.
Row 2, EMPTY: the bung is out and hangs on its chain over the rim, the bung hole is a dark open hole, and the gauge is bare light grey glass with a white reflection.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue: a thin uneven crust at the very bottom of the gauge with one or two thin broken streaks above it, and a dried crust round the open bung hole with thin dried drips running from it over the rim; most of the gauge stays bare."""),
 "barrel_wood": dict(what="wooden barrels", material="wood: upright staves with visible grain", red="The liquid (row 1) or dried residue (row 3)",
  second=SECOND.format("The iron hoops, and the frame round the glass gauge, are"),
  cols="""1. Scrapper: a crooked bulging barrel of mismatched rough staves, one nailed patch board, bent mismatched green hoops, frayed yellow-brown rope lashed round it.
2. Industrial: a classic coopered barrel with a bulging middle, even staves, four broad green iron hoops, a hazard-stripe mark painted in yellow and dark grey.
3. Modern: a neat straight-sided cask of smooth narrow planed staves with slim green hoops and a painted band of red, yellow and blue stripes round the middle.
4. Futuristic: a hexagonal cask of six flat laminated wood panels in slim dark charcoal corner rails, with charcoal top and bottom collars.
Each barrel has on its front one broad upright glass gauge, a fifth of the barrel's width and half its height, in a green frame, and one round bung hole in its wooden top face.""",
  rows="""Row 1, FULL: a wooden bung is plugged into the top, and the gauge is filled with flat magenta liquid to near its top.
Row 2, EMPTY: the bung lies beside the open dark bung hole on the top face, and the gauge is bare light grey glass with a white reflection.
Row 3, DIRTY: exactly as row 2, plus dried magenta residue: a thin uneven crust at the very bottom of the gauge with one or two thin broken streaks above it, and a dried crust round the open bung hole with thin dried drips running from it over the rim; most of the gauge stays bare."""),
}


def prompt(pair):
    return COMMON.format(**PAIRS[pair])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pairs", nargs="+", choices=list(PAIRS), help="each one is a paid picture and replaces its sheet in paint/")
    ap.add_argument("--print", action="store_true", help="print the prompt and paint nothing")
    args = ap.parse_args()
    failed = False
    for n in args.pairs:
        if args.print:
            print(f"=== {n}\n{prompt(n)}\n"); continue
        out = HERE / "paint" / f"{n}.png"
        r = subprocess.run([sys.executable, str(CODEX), "edit", "--force", "--job-name", f"Art: FlowWorks containers, {n}",
                            "--image", str(HERE / "ref" / f"{n.split('_')[0]}_today.png"), "--out", str(out), "--prompt", prompt(n)],
                           capture_output=True, text=True)
        print(n, "exit", r.returncode, (r.stdout + r.stderr).strip()[-400:])
        failed |= r.returncode != 0
    sys.exit(int(failed))
