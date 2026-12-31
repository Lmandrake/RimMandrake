"""The words for the picture model: one sheet of the sixteen kinds of marked place, and the same sheet spent. draw.sh gives them to Codex."""
# in the order of the cells: left to right, then top to bottom. The name is the end of the defName of the kind.
KINDS = dict(
LaunchSite="a dead starship landing pad: a round pad of pale plated alloy with a ring of six inward-curved docking claws like the legs of a beetle, rusty orange, two of them snapped; one small flat wedge-shaped starship with two fat round engine nacelles rests on the pad",
OldVault="a sealed vault: a low heavy faceted bunker of pale alloy and concrete, half buried, with one huge round iris door of overlapping dark blades in its front and one thin ring of cold cyan light round the iris",
OldGarrison="an old blaster fort: a six-sided ring of low thick sloped slab walls of dark grey armour plate, broken in one place, no towers and no battlements, in its middle one squat dome turret with two long parallel cannon barrels, beside it one shield emitter: a tall fork that holds a pale blue glowing ball",
FuelWorks="an old gas works of another world: three big spheres of white metal streaked with rust, each held in a cradle of curved ribs, joined by one thick coil of ring-shaped magnets that winds round one tall spindle that swells in the middle; one small amber glow",
OldHarbor="a dead port where the water was: the huge broken carcass of a hover barge, a flat broad beetle-shaped rust-red hull of overlapping plates with no deck house, no masts and no keel, split open along its side so that its ribs show, three huge round engine bells at its stern and a row of dead round hover discs under its edge, tilted against a broken landing dock of thick alloy slabs",
OldQuarry="an old open quarry: a deep pit cut in pale stone with four perfectly smooth beam-cut steps down into black shade; at its edge one dead cutting machine: a thick rusty yellow metal ring that stands upright on its edge like a gate, with four short prongs that point to its middle and one pale lens on each prong; no legs, no arms, no wheels, no insect, no creature",
Uplink="an uplink: two unequal curved horns of dark metal that rise from one low heavy base and nearly close to a great open circle, one of them taller, and in the middle of the open circle one floating faceted cyan crystal that glows; no mast, no needle, no tower, no dish, no lattice",
JunkField="a field of junk: a low wide heap of droid and hull scrap, on it one huge half-buried round droid head with one big dark eye, tilted, beside it one thick broken walker leg with a round knee joint and a three-toed metal foot that sticks up out of the heap, round them crushed six-sided hull plates in faded orange, blue-grey and rust; no wing, no fin, no jet engine, no aircraft, no car",
Ruins="a dead desert town of another world: a tight cluster of six low rounded mud-white domes of different size, half of them broken open like eggshells, with round doors, three snapped slim water-condenser masts with stacked fins between them, and one buried metal ring that still glows faintly blue; no columns, no arches, no straight stone walls",
OldVent="an old vent: a squat round machine chimney of cracked black alloy, ringed by six heavy curved clamps with dull orange glowing slots between them, split open, with one thick white plume of steam that leans to the right",
Oasis="an oasis of another world: one large bright turquoise pool that mirrors the sky, ringed by alien growths: tight clusters of big smooth translucent ember-orange globes, each as large as a house, on thick twisted black stalks, and three tall teal tendrils that curl at the top round one small glowing globe each; no leaf, no frond, no fan, no branch, no coral, no fern, no palm, no reed, no mushroom, no tree",
GiantBones="the skeleton of a giant alien beast: a double row of huge flat blade-shaped bone-white ribs that cross over each other at their tips, and in front a broad skull like a shield with six eye holes in two rows and four jaws that open like a flower; no horns, nothing like a cow, a horse, a whale or a dinosaur",
GreatCavern="a great cavern: one broad hump of dark brown rock with one enormous black cave mouth that opens toward the viewer",
RichLode="a rich lode: a steep split crag of near-black rock with thick shining veins of gold and copper-green ore in its cracks",
Sarlacc="a living sarlacc: a round pit in the ground, a wet dark-red throat ringed by three rows of long pale teeth that point inward, a few thick tentacles that curl over the rim",
DeadSarlacc="a dead sarlacc: a dry round pit, a wide ring of huge broken bone-grey teeth like a crown of old ribs round an empty black hole, no flesh and no tentacles")
# The user, 2026-12-31: "please don't use terrestrial plants, animals, or vessels in these images ... add something sci-fi to all such shapes, not just this one."
STRANGE = ("NOTHING FROM EARTH: this is a far world of starships, droids and lost machines. No plant, animal, vessel, building or machine that is known from Earth: no boat, mast, crane, lattice tower, "
"palm, castle, column, arched window, church, oil tank, excavator, radio dish, space rocket, cow, horse or dinosaur. Each made thing carries one clear science-fiction part. "
"Invent your own shapes; copy no film.\n")
LOOK = ("Seen from high in the air at a steep downward angle, about 60 degrees down, so that its height shows: its top stands toward the top of the picture. "
"Strong low sun from the LEFT and a little from above: left faces bright and warm, right faces in deep shade.")
STYLE = ("STYLE: a real high-resolution aerial photograph with the richness of a fine painting, natural weathered colour, real materials with dust and wear, soft natural edges. "
"Nothing is drawn with lines: an edge is only light against shade. True and serious, no text, no numbers, no frame, no border.")
SHEET = ("Square sheet with sixteen separate small pictures in an even grid of 4 columns and 4 rows, one centred in each cell, with a wide empty gap round each. "
"Fully transparent background with real alpha: only the thing itself is painted, with no ground under it, no sand, no disc, no tile and no shadow on the ground; its foot ends in an uneven natural edge.\n"
"Image 1 is a piece of the planet map on which they will lie, with one great mountain: match its light, its natural colour and its rich painted surface, but take none of its ground.\n"
"Each is one lonely place on a wild desert planet, as a pilot sees it from a high ship. {look} "
"Each has one big bold shape and few parts, so that it is still known when the picture is shrunk to 30 pixels, strong light against strong shade, and fills 80 percent of its cell. "
"All sixteen have the same light and the same angle of view.\n{strange}{cells}\n{style}")
SPENT = ("Image 1 is a sheet of sixteen painted places. Paint the same sheet again after each place was stripped bare and left for a hundred years: the same places at the same positions, the same size, "
"the same angle, the same light from the left, and still known as the same thing, but dead. What could be carried off is gone: panels, doors, ships, pods, machines, lights, ore. Only the bare broken bones of each are left, "
"collapsed lower, half buried in grey dust. All colour is gone out of them: cold ash grey and dark umber, no gold, no red, no white, no green, no light, no steam. "
"Fully transparent background with real alpha, no ground, no shadow on the ground.\n{strange}{style}")
# The Kiln: one place of the planet, on a sheet of its own (assets/kiln.webp).
KILN = ("One single picture: one lonely place on a wild desert planet, as a pilot sees it from a high ship, in the middle of a square, filling 80 percent of it. "
"Fully transparent background with real alpha: only the thing itself, no ground round it, no sand, no disc and no shadow on the ground; its outer edge is uneven and natural.\n"
"Image 1 shows other signs of the same planet map: match their light, their natural colour, their size of detail and their rich painted surface, but copy none of them.\n"
"The thing: the glassed blast crater where a great detonator destroyed a whole desert town a long time ago. One very wide shallow round bowl with a raised torn rim. "
"Its floor is a sheet of dark bottle-green and black glass that melted out of the sand, cracked in long lines from the middle, with one bright glint of the sun on it. "
"The scorched rim is burnt rust-red and black and throws short dark rays of burnt ground outward. Round the rim stand the melted stumps of seven low rounded mud-white domes, "
"slumped and dripped toward the outside like candle wax, broken open like eggshells, small beside the crater. The crater is a pit, not a mountain: nothing rises in its middle, no water, no lava, no smoke, no teeth. "
"Seen from high in the air at a steep downward angle, about 60 degrees down, so the bowl is a wide oval. Strong low sun from the LEFT and a little from above: the inner wall at the right is bright and warm, the inner wall at the left is in deep shade. "
"One big bold shape, so that it is still known as a crater when the picture is shrunk to 30 pixels.\n{strange}{style}")
# A few kinds painted again on a sheet of their own: the living form over its spent form. mend.py lays them into the two sheets.
AGAIN = ("Wide sheet with {twice} separate small pictures in an even grid of {n} columns and 2 rows, one centred in each cell, with a wide empty gap round each. "
"Fully transparent background with real alpha: only the thing itself is painted, with no ground under it, no sand, no disc, no tile and no shadow on the ground; its foot ends in an uneven natural edge.\n"
"Image 1 shows other signs of the same planet map: match their light, their angle of view, their natural colour and their rich painted surface, but copy none of them.\n"
"Each is one lonely place on a wild desert planet, as a pilot sees it from a high ship. {look} "
"Each has one big bold shape and few parts, so that it is still known when the picture is shrunk to 30 pixels, and fills 80 percent of its cell.\n{strange}{cells}\n"
"Bottom row: under each picture the same place at the same size and angle after it was stripped bare and left for a hundred years: still known as the same thing, but dead, broken, lower, half buried in grey dust, "
"what glowed and what could be carried off is gone, cold ash grey and dark umber alone, no colour, no light.\n{style}")
WHERE = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth",      # one for each kind: again() may name them all in one row
         "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth")


def sheet():
    cells = "\n".join("Row %d, %s picture: %s." % (i // 4 + 1, WHERE[i % 4], t) for i, t in enumerate(KINDS.values()))
    return SHEET.format(look=LOOK, cells=cells, style=STYLE, strange=STRANGE)


def spent():
    return SPENT.format(style=STYLE, strange=STRANGE)


def sarlacc():
    """The living and the dead sarlacc on one wide picture."""
    import os
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sarlacc.txt"), encoding="utf-8") as fh:
        return fh.read()


def kiln():
    return KILN.format(style=STYLE, strange=STRANGE)


def again(names):
    """These kinds alone, living over spent: `prompts.py again:Oasis,Uplink`."""
    cells = "\n".join("Top row, %s picture: %s." % (WHERE[i], KINDS[n]) for i, n in enumerate(names))
    return AGAIN.format(n=len(names), twice=2 * len(names), look=LOOK, cells=cells, style=STYLE, strange=STRANGE)


if __name__ == "__main__":
    import sys
    what = sys.argv[1]
    print(again(what[6:].split(",")) if what.startswith("again:") else {"sheet": sheet, "spent": spent, "sarlacc": sarlacc, "kiln": kiln}[what]())
