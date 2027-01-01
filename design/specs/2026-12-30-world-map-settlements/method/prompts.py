"""The words given to the picture model. towns: one picture each; grounds and seals: sheets of four."""
TOWN = ("Square picture, fully transparent background with real alpha: only the town itself is painted, everything between and around its "
"buildings is empty and transparent.\n"
"Image 1 is a plan drawing: take only the arrangement from it, simplified to its few biggest shapes. Image 2 is the painted ground of a planet map on "
"which the town will lie: match its look exactly, a painterly satellite photograph with natural weathered colour and fine texture.\n"
"Subject: one small desert-planet town seen from exactly overhead, a plumb vertical satellite view from several kilometres up: only roofs and ground plans show, every tower and dome is centred on its own base. {d} Round these big shapes crowd dozens of tiny huts, sheds, walls, yards and parked things of the same people, a hundred times smaller, so that it reads as a real inhabited town and not as a model.\n"
"Composition: the town is one compact group that fills 85 percent of the canvas, centred. Few large bold shapes with a clear outline of the whole group, "
"so that it is still recognised when the picture is shrunk to 70 pixels; the tiny buildings thin out toward the rim. Roads fade into dust before they reach the edge.\n"
"Light: strong sun from the top left. The top-left side of every roof and wall is bright, the bottom-right side is in deep shade, and each building throws a short "
"dark shadow to the bottom right.\n"
"Style: realistic painted aerial view; shapes are told apart by light, shade and material alone, with soft natural edges; dust and wear on every roof; muted earthy colour.")
D = dict(
Hutts="The palace of a Hutt crime lord: one huge fat round drum of gold-brown plaster with a very thick wall and a heavy shallow dome, two small round drums grown onto it, "
 "a wide straight dark-red road that runs from the right edge straight into its great door, three smaller gold domes standing along the road, and apart from them a round walled well with blue-green water.",
Homestead="Moisture farmers: seven small lime-white round domes pressed together like a fist round a shaded yard, a short porch with a blue door, a wide loose ring of slender grey vaporator "
 "towers standing alone round it, a small blue water trough, one small green garden bed.",
Junkers="A scavenger lair in crashed starships: one large burnt-black starship hull lying askew, broken open so that its spine and straight ribs show on both sides like the skeleton of a fish in plan view, torn dark plates between "
 "some ribs, two smaller black wrecks each at a different angle, a foul olive-green pond with orange flames burning on it, a few rusty fuel drums, small patches of hazard yellow.",
Tusken="A Tusken Raider camp: about eleven small round tents of ochre hide on bent poles with ribbed tops, scattered with no straight line along the foot of one long dark jagged rock outcrop at the "
 "bottom, a ring of white stones round a single small fire, a group of shaggy brown banthas standing out in the sun at the top.",
Moot="A Jawa trade meet: two huge rust-brown sandcrawlers seen from directly above as long blunt rusty roof decks, each narrowing to a wedge nose, thin dark tread strips showing along both long sides, standing nose to nose in a line with a gap between them, two rows of flat square cream and ochre cloth "
 "awnings seen from above like patches, strings of tiny warm yellow lamps, three small rusty half-buried hull burrows round them.",
Empire="An Imperial garrison: a perfectly square compound with a thick straight dark-grey wall, a strict grid of twelve identical flat grey boxes inside, one round pale landing pad with a white cross "
 "and a folded-wing grey shuttle on it, thin white painted lines, one gate at the bottom, a few small red markings, evenly spaced white lamp posts. Its paved floor inside the wall is painted mid grey.",
FreeDroids="A town of runaway droids: four long rows of short bare-metal fins standing side by side like the teeth of combs, all joined by one thick bright orange pipe that runs through the middle and branches to each row, "
 "five round steel tanks, one small wind machine. Cold grey metal with rust.",
Wildsteam="A Wookiee forest village: one gigantic ancient round tree crown of deep olive green in the middle with a hollow lit wooden heart, great living roots curling out like arms, six soft mossy round root-houses "
 "each with one dark opening strung along the roots, round wooden platforms joined by rope walks, a small cool turquoise pool.",
Deepwater="A Mon Calamari water town: three groups of smooth pearl-white round shell domes, in each group every dome larger than the last so that the group curls like a spiral snail shell, small inner domes glowing "
 "soft blue-green with water inside, thin plank walks that join the three groups and one long pier to the bottom.",
Hive="A Geonosian hive: a rough mound of red-brown rock with five round hollows sunk into it, each hollow with a scalloped edge like a flower and dark inside with a faint orange forge glow, chewed mud tunnels joining them, "
 "and between them nine tall tapering spires of chewed red-brown mud seen from above that throw long shadows, thin chimneys.",
Helix="A gene cult laboratory: one large seamless white square building made of three squares set one inside another like a target, each inner square higher and whiter, pale teal glass strips, two smaller white square "
 "buildings of the same kind beside it, one hard bright lamp mast at each of the four corners, one thin violet drain line that leaves the lowest corner.",
Blackstar="A bounty hunters' post: one large dark blue star-shaped building of eight long narrow steel cells round a round hub, wide at the outer ends, beside it a big round pale-grey landing ground with one "
 "small gunship parked on it, a second smaller five-pointed dark blue star building.")
G = dict(
Hutts="a broad round yard of trampled yellow-brown earth, one wide straight dark-red dirt road that enters from the right and ends in the middle, wagon ruts beside it, a small round patch of lush green garden",
Junkers="a large scorched ring: black burnt earth and soot with a pale grey ash middle, scattered dark metal scraps, oily green-brown puddles, long gouges where a ship slid in",
Tusken="a pale trampled round patch in sand, a few old black fire scars, many thin winding beast tracks that lead away in all directions",
Moot="a trampled pale yard crossed by several pairs of broad parallel sandcrawler tread tracks that curve in from the edges and cross, dark oil stains, specks of scrap",
Empire="a perfectly square area of flat levelled pale-grey ground with sharp straight borders, faint straight grid lines and a round black engine burn in one corner, one straight pale road leaving at the bottom",
Hive="fans of red-brown mine spoil poured out in five heaps round dark round pits, pale worn tunnels tops between them, dust streaks",
Homestead="a pale worn yard with five small round green and yellow irrigated fields round it, thin dirt tracks between them, a wide ring of small dots of dry posts",
Wildsteam="a mossy forest clearing with a small turquoise spring in the middle, curved foot paths, neat rows of tiny young trees, brown leaf litter",
Deepwater="a pale sand bar in the shape of a crescent with round shallow turquoise terraced pools, wet dark sand, a few plank lines",
Helix="a bleached sterile white-grey square of dead ground with a faint second square inside it, and one thin violet stained drain that runs away from its lower corner",
Blackstar="bare trampled dark-brown ground with eight thin separate foot paths that lead away like the rays of a star, and beside it one big round engine-burnt landing circle",
FreeDroids="ground stained with rust and dark oil in long parallel strips, a straight trench with an orange-brown pipe line through the middle that branches twice")
SH = ["Hutts Junkers Tusken Moot","Empire Hive Homestead Blackstar","Wildsteam Deepwater Helix FreeDroids"]
SH2="Hutts Junkers Tusken FreeDroids"   # the second sheet of seals: four that the judge could not read or tell apart at globe size
P4 = ["top left","top right","bottom left","bottom right"]
def ground(i):
    n=SH[i].split()
    return ("Square sheet with four separate pictures in a 2 by 2 grid, one centred in each quarter with a wide empty transparent gap between them. Fully transparent background with real alpha.\n"
    "Image 1 is the painted ground of a planet map: match its look exactly, a painterly satellite photograph with natural weathered colour and fine texture.\n"
    "Each picture is a patch of ground worn by people, seen from straight overhead from high in the air: only flat ground, the place where a town will be set later, empty of buildings. "
    "The rim of each patch is ragged and thins out softly to nothing, like dust and wear fading into wild land.\n"
    + "\n".join(f"{p.capitalize()}: {G[k]}." for p,k in zip(P4,n)) + "\nLight: sun from the top left. Muted earthy colour, each patch clearly paler or darker than normal desert ground.")
# The signs of Deepwater and Helix in S are out of use since 2026-12-31: the user took new ones, whose words stand in seals_again.py. The words of the other ten made the coins that are in use.
S = dict(Hutts=("old brass gold","the Hutt clan sign"),Junkers=("burnt orange-brown iron","the torn hide with a skull"),Tusken=("sand-worn ochre bronze","the Tusken mask"),Moot=("dark rusty copper","the hooded Jawa face with two bright amber eyes"),
Empire=("cold pale steel grey","the six-spoked Imperial cog"),Hive=("red clay-coloured copper","the seven-cell honeycomb"),Homestead=("whitened violet-blue enamel on steel","the domed hut with an arched door"),Blackstar=("deep crimson enamel on dark iron","the horned skull"),
Wildsteam=("mossy green bronze","the three leaves"),Deepwater=("teal verdigris bronze","the long-nosed fish"),Helix=("pale lilac silver","the double spiral ladder"),FreeDroids=("blue-grey steel","the dome-headed droid"))
S2=dict(Hutts=('bright polished yellow gold on a deep dark green enamel field','the Hutt clan sign in bold thick strokes'),Junkers=('burnt orange-brown rusty iron with a dark soot-black field','one big bold skull with crossed wrenches behind it on a torn hide, the skull large and simple, filling the medal'),
Tusken=('pale bone-white and sand-coloured metal on a dark brown field','the Tusken mask in a few bold unbroken shapes: two round eye tubes, the mouth grille, the wrapped head'),FreeDroids=('blue-grey steel on a dark navy field','the dome-headed droid as a bold plain cast silhouette: dome with one big round eye, plain body, two legs'))
def seal(i):
    n=(SH+[SH2])[i].split(); S=dict(globals()['S'],**(S2 if i==3 else {}))
    return ("Square sheet with four separate round medals in a 2 by 2 grid, one centred in each quarter, all exactly the same size, with a wide empty transparent gap between them. Fully transparent background with real alpha.\n"
    "Image 1 shows four emblems in the same four places: engrave each emblem faithfully, same shape and proportions, large, filling three quarters of its medal.\n"
    "Each medal is a thick round coin of old worn metal seen from straight above: a plain narrow raised rim, a darker recessed field, and the emblem standing out in bright polished raised relief, so that the sign reads as light on dark "
    "even when the medal is shrunk to 60 pixels. Scratches, dents, dust in the grooves.\n"
    + "\n".join(f"{p.capitalize()}: {S[k][0]}, with {S[k][1]}." for p,k in zip(P4,n)) + "\nLight: strong light from the top left, bright upper-left bevels, dark lower-right bevels. Realistic photographed metal in muted colour.")
# the second drawing of two grounds, one picture each: the first ones showed a square
G2 = dict(
Hive="a wide low apron of loose red-ochre dust and spoil, shaped like an uneven splash with long thin tongues, NOT round and NOT square; five or six low spoil heaps of very different sizes at uneven places near the rim, only two of them with a small dark dig hole; pale foot tracks wander between them",
Empire="a mountain slope that machines cut and filled into a level terrace: grey-brown crushed gravel in the middle, around it an uneven bank of broken rock and pushed earth that runs out into the slope in ragged tongues, a few bulldozer scrape marks; NO square, NO paving, NO straight lines, NO grid, NO black stain")
def ground2(k): return f"""One picture, centred in a square with a wide empty transparent margin. Fully transparent background with real alpha.
Image 1 is the painted ground of a planet map: match its look exactly, a painterly satellite photograph with natural weathered colour and fine texture.
A patch of ground worn by people, seen from straight overhead from high in the air: only ground, the place where a town will be set later, empty of buildings: {G2[k]}.
The rim is ragged and uneven and thins out softly to nothing, like dust fading into wild land. Light: sun from the top left. Muted earthy colour."""
