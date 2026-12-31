"""The words for the picture model: one sheet of the sixteen kinds of marked place, and the same sheet spent. draw.sh gives them to Codex."""
# in the order of the cells: left to right, then top to bottom. The name is the end of the defName of the kind.
KINDS = dict(
LaunchSite="a broken launch gantry: one tall leaning lattice tower of rusty orange-red steel with two broken arms, on a cracked round pad of pale concrete, one slim white pod still standing beside it",
OldVault="a sealed vault: a low heavy bunker of pale weathered concrete, half buried, with one huge round dark steel door like a bank safe in its front",
OldGarrison="an old fort: a square ring of thick broken dark-grey walls with four squat corner towers, one long gun barrel standing up out of one tower",
FuelWorks="an old refinery: three fat round storage tanks, white with long streaks of rust, two tall thin distilling columns, one thick pipe between them",
OldHarbor="a dead port: the big rust-red hull of a stranded ship leaning on its side against a broken stone pier with one bent crane",
OldQuarry="an old open quarry: a deep square pit cut in pale stone with four big steps down into black shade, a dead yellow digging machine at its edge",
Uplink="an uplink mast: one huge pale round dish antenna tilted up at the sky on a tall dark steel mast",
JunkField="a field of junk: a high heap of wrecked machines, bent ship ribs, crushed hulls in faded orange, blue-grey and rust",
Ruins="a dead town: tall broken walls of sand-coloured stone with empty arched windows, one cracked dome with a hole, fallen columns",
OldVent="an old vent: a squat round chimney of cracked black iron and stone, split open, with one thick white plume of steam that leans to the right",
Oasis="an oasis: one bright turquoise pool that mirrors the sky, ringed by a dense dark-green crown of palms and reeds",
GiantBones="the skeleton of a giant beast: a long row of huge curved bone-white ribs that stand up like arches, a great horned skull in front",
GreatCavern="a great cavern: one broad hump of dark brown rock with one enormous black cave mouth that opens toward the viewer",
RichLode="a rich lode: a steep split crag of near-black rock with thick shining veins of gold and copper-green ore in its cracks",
Sarlacc="a living sarlacc: a round pit in the ground, a wet dark-red throat ringed by three rows of long pale teeth that point inward, a few thick tentacles that curl over the rim",
DeadSarlacc="a dead sarlacc: a dry round pit, a wide ring of huge broken bone-grey teeth like a crown of old ribs round an empty black hole, no flesh and no tentacles")
LOOK = ("Seen from high in the air at a steep downward angle, about 60 degrees down, so that its height shows: its top stands toward the top of the picture. "
"Strong low sun from the LEFT and a little from above: left faces bright and warm, right faces in deep shade.")
STYLE = ("STYLE: a real high-resolution aerial photograph with the richness of a fine painting, natural weathered colour, real materials with dust and wear, soft natural edges. "
"Nothing is drawn with lines: an edge is only light against shade. True and serious, no text, no numbers, no frame, no border.")
SHEET = ("Square sheet with sixteen separate small pictures in an even grid of 4 columns and 4 rows, one centred in each cell, with a wide empty gap round each. "
"Fully transparent background with real alpha: only the thing itself is painted, with no ground under it, no sand, no disc, no tile and no shadow on the ground; its foot ends in an uneven natural edge.\n"
"Image 1 is a piece of the planet map on which they will lie, with one great mountain: match its light, its natural colour and its rich painted surface, but take none of its ground.\n"
"Each is one lonely place on a wild desert planet, as a pilot sees it from a high ship. {look} "
"Each has one big bold shape and few parts, so that it is still known when the picture is shrunk to 30 pixels, strong light against strong shade, and fills 80 percent of its cell. "
"All sixteen have the same light and the same angle of view.\n{cells}\n{style}")
SPENT = ("Image 1 is a sheet of sixteen painted places. Paint the same sheet again after each place was stripped bare and left for a hundred years: the same places at the same positions, the same size, "
"the same angle, the same light from the left, and still known as the same thing, but dead. What could be carried off is gone: panels, doors, pods, machines, ore. Only the bare broken bones of each are left, "
"collapsed lower, half buried in grey dust. All colour is gone out of them: cold ash grey and dark umber, no gold, no red, no white, no green, no steam. "
"Fully transparent background with real alpha, no ground, no shadow on the ground.\n{style}")
WHERE = ("first", "second", "third", "fourth")


def sheet():
    cells = "\n".join("Row %d, %s picture: %s." % (i // 4 + 1, WHERE[i % 4], t) for i, t in enumerate(KINDS.values()))
    return SHEET.format(look=LOOK, cells=cells, style=STYLE)


def spent():
    return SPENT.format(style=STYLE)


def sarlacc():
    """The living and the dead sarlacc on one wide picture."""
    import os
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sarlacc.txt"), encoding="utf-8") as fh:
        return fh.read()


if __name__ == "__main__":
    import sys
    print({"sheet": sheet, "spent": spent, "sarlacc": sarlacc}[sys.argv[1]]())
