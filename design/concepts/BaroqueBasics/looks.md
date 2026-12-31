# Baroque Basics: the four looks, for the painter

This page tells a painter who never spoke to the user what each of the four looks is. A program reads this page:
`src/RimMandrake/Utils/repaint/looks.py` puts the words of a look and the line of a thing into each order, word for word. So
a change here changes what is painted next. Each order is one guide sheet: pale drafts of the thing above, and on the lower strip
of the sheet finished pictures of ours in the same look. The keys (`Materials:` and so on) and the tables keep their form.

The user, 2026-12-31, 7:56 AM PST, on the sheet of four rooms: "I LOVE the sandstone/patina look of that workbench for
industrial. The scrapper version should be nastier, the modern one should look like you can see it in a modern day factory,
and the futuristic one should look sleek and cyberpunk. The furniture is SO much better than basegame, and it all feels like
moisture farmers to me, to be honest. But each of these looks should have their own furniture too. The modern one should look
like things you could find in a living room."

Everything else on this page is a helper's reading of those words, written the same day. The user has not ruled on it. The
user rules on the pictures.

## What all four looks share

- **The place.** A dry, bright, dusty world of rock and sand, far from any city, in the manner of the Star Wars desert planets.
  Everything was carried there, is used every day and is mended there. The orders to the painter name no film.
- **The hand.** Broad matte planes, soft visible brushstrokes, soft light from the upper left. An edge is the material that
  turns from the light. There is no drawn black line round a part.
- **The size.** The player sees one cell at 32 to 64 pixels. Each thing has two to five large parts with a clear step of light
  and dark between them. A detail smaller than a hand is left out.
- **The ground.** The ground of the planet is middle brown. Each thing has a light part and a dark part, so that it stands clear.
- **The four looks tell apart at a glance**, by their edges first: torn and crooked (Scrapper), thick and rounded (Industrial),
  thin and square (Modern), long and tapered with a line of light (Futuristic).

## The painter's two marks

The game colours a part of most furniture by itself: with the material that it is built from (wood, steel, stone, cloth) or with
the paint that the player puts on it. The painter marks that part, and a program turns the mark into the tint mask of the game.
So the mask follows the painted edges.

- **Pure magenta (255, 0, 255):** the part that takes the material. Its light places are full magenta, its shade is dark magenta.
- **Pure green (0, 255, 0):** the blanket of a bed, shaded in the same way.
- Everything else keeps its own colours: straps, bolts, legs of another metal, the mattress, the pillow and the turned-down sheet.
- No look has a magenta, a hot pink or a leaf green of its own. A pink neon light would be cyberpunk too; it is left out for this reason.

## Industrial

Why the workbench that he loves works (the fabrication bench of the repaint,
`src/RimMandrake/Repaint/Textures/Things/Building/Production/FabricationBench_south.png`):

- The bench is a few big blocks. Four thick housings with rounded corners sit on one heavy slab. The eye counts them at 32 pixels.
- The light part is on the dark part. The housings are pale sandstone (measured about 170, 153, 128) on a slab of brown patina
  (115, 91, 66) and dark grey-green stone. So the bench reads on any ground.
- The metal is spare. Short collars of dark ochre bronze (97, 72, 42) join the blocks, and only the tool tips are bright.
- The age is quiet. Brown and grey-green stains lie in the joints and along the edges. The faces are calm. Nothing is broken.
- The bench has no lamp, no sign, no stripe and no writing. The bench could stand in a workshop for two hundred years.

Materials: thick cast housings of pale sandstone-coloured ceramic and stone, a dark grey-green stone base, collars and hinges of dark ochre bronze, a brown patina like old oiled leather on the metal, bright steel only where a tool works.
Colours: pale sand, warm grey, brown patina, dark ochre, a breath of dull verdigris in the joints; light blocks on a dark base.
Wear: two hundred years of careful use: corners worn round, soft brown stains in the joints, a polished place where hands rest; whole and sound everywhere.
Light: no lamps of its own; heat shows as a deep orange glow inside a mouth of stone.
Shapes: few heavy blocks with thick walls and rounded corners, set evenly, joined by short thick collars; everything squat, solid and calm.
Never: hazard stripes, painted signs, thin sheet metal, bright chrome, loose cables, rough trash, small gears for show.
Like: an old foundry lathe with a cast headstock; a carved stone kitchen of a cave village in the desert; the bronze valves of an old waterworks.
Beside the strip: the lower strip shows this very look; the new thing is made in the same workshop, of the same stone, bronze and patina.

Note for later: the wiring, the battery and the lamps of this look have black iron with yellow stripes today. These three do not match the
workbench. The new pictures follow the workbench. Whether the wiring is drawn again is not decided.

| thing | what is painted | magenta: takes the material |
|---|---|---|
| Bed | a low heavy cot: a thick frame with rounded corners and four blunt posts with small bronze caps, a headboard like one carved block, a firm pale mattress, one bolster pillow, a heavy blanket with one deep fold and the sheet turned down | the whole frame: posts, rails, headboard and footboard |
| DoubleBed | a wide heavy cot for two: a thick frame with rounded corners and four blunt posts with small bronze caps, a headboard like one long carved block, two bolster pillows, one heavy blanket with a deep fold and the sheet turned down | the whole frame: posts, rails, headboard and footboard |
| EndTable | a squat block of pale sandstone with rounded corners, a thick slab for a top and two drawers with bronze pulls in its front | the slab of the top |
| Dresser | a long low chest: a body of pale sandstone blocks with rounded corners, four deep drawers with thick bronze pulls, a heavy slab on top | the slab of the top and the drawer fronts |
| Table1x2c | a thick table slab with rounded edges on two pale sandstone blocks, bronze collars where the slab meets the blocks, the top bare and calm | the slab |
| DiningChair | a stout chair: a thick rounded seat, a back that is one bent bar as thick as an arm, short sandstone-pale legs with bronze collars | the seat and the back |
| Armchair | a deep heavy chair: a shell of pale sandstone with thick rounded arms and a bronze foot rail, filled with worn thick cushions | the cushions of the seat and the back |
| Shelf | a low open shelf like a stone trough: a thick pale frame with rounded corners, two wide shallow bays, empty, a bronze collar at each corner | the floor of the bays |
| ElectricSmithy | a smith's bench: a dark slab with brown patina, in its middle a thick pale stone forge with a glowing orange mouth, behind it a cast hood, at one end a rounded pale motor housing with bronze collars, at the other end three steel bars | nothing |
| ElectricStove | a cook's bench: a dark slab with brown patina, four round cooking plates of dark iron set in a pale stone block, a rounded pale oven housing with a bronze door bar at one end, a worn wooden cutting board at the other | nothing |
| ToolCabinet | a squat tool chest of thick pale castings with rounded corners, six drawers with bronze bars in its front, a dark patina top with a shallow tray | nothing |
| PlantPot | a thick round trough carved from one block, a bronze band round its middle, filled with dark earth, no plant | the pot |

## Scrapper

It must be nastier than anything that we have. The tank and the barrel of this look today are the mildest it may be.

Materials: torn sheet metal with rust holes, bent pipes of different sizes, half an engine cover, car springs, wire rope, greasy rags, cracked rubber, planks with nails; no two parts come from the same machine.
Colours: orange and black rust, black grease, dirty grey steel, one or two scraps of faded paint, dull red or dull blue, from whatever the part was before.
Wear: filthy and brutal: fat lumpy weld beads, burn marks round each weld, oil that ran down and dried, sharp torn edges, a corner propped on a brick or on a bent wheel rim, dents nobody beat out.
Light: a bare bulb, or a dirty orange fire seen through a torn hole; nothing else shines.
Shapes: crooked and lopsided, one leg shorter than the others, patches that overlap at odd angles, pieces that stick out past the edge; the outline is ragged, and still the thing is known at once.
Never: a straight clean edge, two matching legs, a neat row of rivets, fresh paint, polish, cosy wood, a charming cottage look.
Like: a stove made from an oil drum in a scrapyard; a car-breaker's yard after rain and heat; a boat's engine room that nobody cleaned for thirty years.
Beside the strip: the things on the lower strip are the tidiest of this look; the new thing is much dirtier, more broken and more crooked than they are.

| thing | what is painted | magenta: takes the material |
|---|---|---|
| Bed | a cot beaten together from bent pipes and torn sheet metal: four posts of four different pipes, a headboard cut from a machine cover with a rust hole, sagging wire springs at the edge, a stained lumpy mattress, a rag bundle for a pillow, a coarse patched blanket with the grey sheet turned down | the whole frame: posts, rails, headboard and footboard |
| DoubleBed | two scrap cots welded into one wide crooked bed: posts of different pipes, a headboard of two torn machine covers with a fat weld between them, a stained lumpy mattress, two unequal rag pillows, one huge coarse patched blanket with the grey sheet turned down | the whole frame: posts, rails, headboard and footboard |
| EndTable | a dented metal box on three bent pipe legs and a brick, a crooked plate welded on for a top, one drawer from another cabinet jammed in, hanging a little open | the plate of the top |
| Dresser | a long wreck of a cupboard: four drawers of four different sizes and paints jammed into a rusty frame, one held shut with wire, a bent greasy plate on top | the drawer fronts |
| Table1x2c | a table top of overlapping plates and planks nailed and welded at odd angles, on legs that are a pipe, a car spring and a wheel rim; the top is stained but free | the plates and planks of the top |
| DiningChair | a chair from a ripped-out tractor seat on bent pipe legs of unequal length, a back of one twisted bar and a strip of torn rubber | the seat |
| Armchair | the seat of a wrecked vehicle on a skid of welded pipes: split upholstery with dirty stuffing coming out, tape and wire round one arm, one arm a bare pipe | the upholstery |
| Shelf | a low rack of rusty angle iron with crooked corners, two bays floored with torn grating and sheet metal, empty, one corner propped on a brick | the floor of the bays |
| ElectricSmithy | a smith's bench of black greasy plate: a cut-open boiler with a dirty orange fire in its torn mouth, a hood hammered from a car bonnet, a burnt motor strapped on with wire rope at one end, a heap of crooked iron at the other | nothing |
| ElectricStove | a cook's bench of dented sheet metal: four unequal hot plates, one of them a brake disc, an oven that is a scorched oil drum on its side with a wired-on door at one end, a hacked greasy board at the other | nothing |
| ToolCabinet | a battered locker laid on its back: six drawers of rusty and faded metal, bent and unequal, a crowbar for a handle, a lid patched with a road-worn plate, grease everywhere | nothing |
| PlantPot | the bottom half of a rusty oil drum with a torn, hammered-over rim and weld scars, filled with dark earth, no plant | the drum |

## Modern

Machines and benches stand in a factory of today. Furniture stands in a living room of today. Nobody would look twice at either;
only the dust says where this is.

Materials: machines: powder-coated sheet steel, brushed stainless steel, aluminium profiles, black rubber feet, a small dark screen; furniture: smooth veneered boards, thin black steel legs, thick woven fabric, white lacquer, a little glass.
Colours: machines: light grey with one strong factory colour, blue or orange, and a black base; furniture: white, warm grey, charcoal and calm boards.
Wear: a few years old: light scuffs at the corners, a little pale dust on the top faces, cleaned every week.
Light: machines: one small green or white lamp and a red stop button; furniture: none.
Shapes: machines: square cabinets with rounded sheet-metal corners, doors, a slanted control panel, a clear work space; furniture: long, low and plain, thin tops, thin legs, square cushions.
Never: rust, rivets, patches, carved ornament, brass, glowing lines, sagging rags, a rough plank.
Like: a machining centre in a car-parts factory; a stainless kitchen line of a restaurant; the living room in a furniture shop's catalogue.
Beside the strip: the lower strip gives the light and the brushwork; the new thing is as plain and as much of today as they are.

| thing | what is painted | magenta: takes the material |
|---|---|---|
| Bed | a plain low bed from a furniture shop: a thin square frame, a smooth flat headboard, short legs set back, a thick white mattress, one plump white pillow, a smooth quilted duvet with the white sheet turned down | the whole frame: rails, headboard and footboard |
| DoubleBed | a wide low bed from a furniture shop: a thin square frame, a wide headboard with two flat padded panels, a thick white mattress, two plump white pillows, one smooth quilted duvet with the white sheet turned down | the whole frame: rails, headboard and footboard |
| EndTable | a small square bedside cabinet with a thin top, two flat handleless drawer fronts in white lacquer and thin black steel legs | the top and the side panels |
| Dresser | a long low sideboard: a smooth body with a thin top, four flat white drawer fronts with a finger gap between them, thin black steel legs | the top and the body |
| Table1x2c | a plain dining table: one thin smooth rectangular top with crisp edges on a thin black steel frame, the top bare | the top |
| DiningChair | a simple dining chair: a moulded shell of one piece for seat and back, on four thin black steel legs | the shell |
| Armchair | one square seat of a living-room sofa: thick boxy seat and back cushions in woven fabric with piped seams, low square arms, thin black steel feet | all of the fabric |
| Shelf | a low open shelving unit from a furniture shop: thin smooth boards in a thin black steel frame, two wide empty bays | the boards |
| ElectricSmithy | a metalworking cell of today: a light grey powder-coated bench with a blue base, in its middle an induction forge with a neat square glowing orange opening, behind it a stainless extraction hood, at one end a slanted control panel with a dark screen and a red stop button, at the other end a tidy rack with three steel bars | nothing |
| ElectricStove | a restaurant kitchen line in brushed stainless steel: a black glass hob with four round cooking zones, a built-in oven with a dark glass door and a steel bar handle at one end, a clean pale cutting board at the other | nothing |
| ToolCabinet | a workshop tool cabinet of today: a wide powder-coated steel chest in strong blue, six flat drawers with full-width aluminium grips in its front, a black rubber mat on top | nothing |
| PlantPot | a smooth round planter with a thin crisp rim and a slim matte shadow gap at its foot, filled with dark earth, no plant | the planter |

## Futuristic

Sleek and cyberpunk: a night city's machines, shipped to the desert. Dark satin bodies, sharp long lines and a thread of light. The
battery and the barrel of this look today are too white and too clean; the new pictures are darker.

Materials: satin graphite composite, black glass, pale ceramic edge plates, brushed titanium, tight ribbed technical fabric, light strips sunk into a groove.
Colours: about half graphite and black glass, a third pale ceramic and titanium, and thin lines of electric cyan with one small amber light; pale edges round a dark body, so that it stands clear of brown ground.
Wear: nearly new but lived with: a few fine scratches, sand in one seam, a small scuffed corner; no rust.
Light: one thin continuous line of electric cyan that follows the main edge, and one small amber point; the glow stays inside its groove and does not colour the parts beside it.
Shapes: long tapered wedges, one cut-off corner, parts that float over a dark gap, panels that meet in one fine seam, no visible screws or legs.
Never: rust, rivets, wood grain, round friendly toy shapes, many small lights, writing, a plain white box, magenta or pink light.
Like: a racing motorcycle's fairing in carbon and titanium; the front of a server rack in a dark data centre; a sleeping pod in a capsule hotel.
Beside the strip: the lower strip gives the light line and the edges; the new thing is darker, sharper and sleeker than they are, graphite where they are white.

| thing | what is painted | magenta: takes the material |
|---|---|---|
| Bed | a sleek sleeping berth: a tapered frame that floats over a dark gap, a swept-back headboard with one cyan light line, a thin firm graphite mattress, one low pale contoured pillow, a smooth thin blanket with a pale sheet edge turned down | the whole frame: rails, headboard and footboard |
| DoubleBed | a sleek wide sleeping berth for two: a tapered frame that floats over a dark gap, a wide swept-back headboard with one cyan light line, two low pale contoured pillows, one smooth thin blanket with a pale sheet edge turned down | the whole frame: rails, headboard and footboard |
| EndTable | a small tapered pillar with a cut-off corner: a black glass top with a pale ceramic rim, two flush drawer fronts with one cyan line between them | the drawer fronts and the side panels |
| Dresser | a long low wedge: four flush drawer fronts under one unbroken cyan line, a black glass top with pale ceramic edges, floating over a dark gap | the drawer fronts |
| Table1x2c | a long table top with cut-off corners and a thin sunk cyan line just inside its edge, on one dark tapered foot, the top bare | the top |
| DiningChair | a chair that is one swept blade: a thin curved seat and back in a single line with pale edges, on one dark tapered foot with a small cyan line | the seat and the back |
| Armchair | a low racing-style chair: a graphite shell with sharp swept arms and pale ceramic edges, tight ribbed cushions inside, one cyan line along the shell | the ribbed cushions |
| Shelf | a low open rack: a slim graphite frame with cut-off corners and pale edges, two wide empty bays, one cyan line along the front edge | the floor of the bays |
| ElectricSmithy | a plasma forge: a dark satin bench with pale ceramic edges, in its middle a sharp black-glass chamber with a white-orange slit of heat, over it a slim swept hood, at one end a tilted black glass panel with a few cyan lines, at the other end three titanium bars in a cradle | nothing |
| ElectricStove | a cooking console: one sheet of black glass with four thin glowing rings, an oven that is a tapered graphite block with a cyan-edged glass door at one end, a pale ceramic cutting plate at the other | nothing |
| ToolCabinet | an armoured tool case: a dark satin chest with cut-off corners and pale ceramic edges, six flush drawers in its front with one cyan line between the rows, a black glass top | nothing |
| PlantPot | a tapered six-sided planter with pale ceramic edges and one thin cyan ring under its rim, filled with dark earth, no plant | the six faces |

## The reference pictures

`D:\ClaudeWork\rimmandrake\art\baroque-looks-references-2026-12-31\`: one folder for each look, and `sources.md`, which names for each
picture its page, its author and its licence. The references are for a person or a judge to look at. They are not sent to the painter and
never ship in a mod. The painter gets our own finished pictures of the look on the lower strip of each guide sheet.
