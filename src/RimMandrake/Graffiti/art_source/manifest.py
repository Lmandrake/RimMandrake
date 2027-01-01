"""Every mark's art: what to generate and how to bake it. `python3 manifest.py gen [--workers N]` generates what's missing into GEN;
bake.py turns GEN into Textures/. Sizes are world cells on the wall's plane (see RM_GraffitiKernel.WallWorldHeight)."""
import os, subprocess, sys, threading, queue, json
from pathlib import Path
IMAGE_SKILLS = Path(os.environ.get("RM_IMAGE_SKILLS_ROOT") or os.path.expanduser("~/dev/MandrakeWorkflows/skills"))  # image skills moved to MandrakeWorkflows 2026-11-19

GEN = "/mnt/d/ClaudeWork/rimmandrake/ralph_graffiti/gen3"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import art_job_name  # noqa: E402

BASE = ("Fully transparent background, real alpha. Seen straight on, flat. Real paint on a wall, photographed and cut out, with no wall in the picture. "
        "It will be seen very small, about 60 pixels across, so the shape is simple and bold and every stroke is very thick, at least a tenth of the image's height. "
        "No outline around the shape, no shading, no gradient, no clean edge, no drop shadow, no letters, numbers or words of any alphabet, no logo, no real-world sign, no wall texture. ")
PIG = "Muted weathered pigment only: {c}. Never bright, never neon. "
BRUSH = "Made fast by one hand with a wide dry bristle brush: thick uneven strokes, bristle streaks where the brush runs dry, patchy coverage with gaps, ragged stroke ends, a few thin runs of paint falling straight down. "
RAG = "Smeared on with a rag or a bare hand: broad wiped smears, finger drags, thin and thick pressure, grimy, a few thin runs falling straight down. "
SPRAY = "Sprayed from a can held too close: soft fuzzy edges with fine overspray speckle, uneven pressure, the line fattening where the hand slowed, thin runs falling straight down from the heaviest spots. "
ROLLER = "Filled fast with a nearly dry paint roller then lined with a loaded brush: streaky horizontal roller bands, missed patches, thin runs falling straight down. "
CHALK = "Dragged on with a lump of charcoal and burnt lime, gritty and broken, the wall's tooth skipping through every stroke, no runs. "
STENCIL = "Sprayed through a crude hand-cut cardboard stencil, so the shape has blunt bridges, soft misted edges where the card lifted, and speckled overspray outside it, patchy, unevenly loaded, a couple of thin runs. "
PASTE = ("A wheat-pasted poster: one sheet of rough cheap paper, hand block-printed in two inks with a crude carved woodcut, torn at the edges with a chunk ripped away, wrinkled, "
         "paste stains at the edge, faded. Any writing on it is only meaningless carved marks. It fills the picture. ")
L2, L3 = "Wide format, twice as wide as it is tall, filling the width. ", "Very wide format, about three to one, filling the width. "
SQ = "Landscape format about four to three, filling the picture. "
PALE = "One colour only: pale off-white paint, so it can be tinted later. "

M = {}
def add(name, folder, width, mode, wear, prompt, pigmented=False, height=1.0, floor=0.0):
    """floor: raw alpha below it is dropped before bake strengthens the paint (generator haze would become a pale film)."""
    M[name] = dict(folder=folder, width=width, mode=mode, wear=wear, prompt=BASE + prompt, pigmented=pigmented, height=height, floor=floor)

F = "RM_Graffiti_"
# ------ tags: a pale hand, each mark writes it in its own pigment. Three hands per tag def.
TAGK = "A graffiti tag: one fast flowing signature that looks like wild handwriting but is no letters of any alphabet. "
for i, (d, t) in enumerate([("A", "looped, leaning hard to the right, an underline flick"), ("A", "two jagged peaks and a long slash through them"), ("A", "a tight knot of loops with a star-shaped flick"),
                            ("B", "tall thin spikes joined low like a crown of sticks, sprayed"), ("B", "fat lazy loops, one line never lifted"), ("B", "a broken zigzag with an arrow-shaped end"),
                            ("C", "squared blocky hooks, stiff and angry"), ("C", "a whip of a single line with a big bubble at the start"), ("C", "three strokes crossed and a halo ring flicked over them")]):
    add(f"tag_{d.lower()}_{i % 3}", F + "Tag_" + d, 1.25, "spray", 0.2 + 0.1 * (i % 3), TAGK + t.capitalize() + ". " + SPRAY + PALE + SQ, True)
for i, t in enumerate(["three different hands stacked, each a fast scribble", "a long row of small crowded scrawled signatures, some crossed out", "four fat scrawls side by side, each by another hand"]):
    add(f"rollcall_{i}", F + "Tag_RollCall", 2, "spray", 0.3, "A roll call of graffiti tags that spell no letters of any alphabet: " + t + ". " + SPRAY + PIG.format(c="chalk white, soot black, rust red, ochre") + L2)
# ------ throw-ups
for i, (d, t, c) in enumerate([("A", "fat round overlapping bubble shapes", "dusty lilac fill, soot black line, a few chalk white shine flicks"), ("A", "lumpy melting bubble shapes", "rust red fill, soot line"),
                               ("B", "squat rounded blocks shouldering each other", "ochre fill, soot line"), ("B", "cloud-like puffed shapes with a hasty second line", "dull blue fill, chalk line")]):
    add(f"throwup_{d.lower()}_{i % 2}", F + "ThrowUp_" + d, 1.3, "brush", 0.2 + 0.12 * (i % 2), f"A graffiti throw-up: {t} that look like letters but spell nothing. " + ROLLER + PIG.format(c=c) + SQ)
for i, (t, c) in enumerate([("fat round bubble shapes in a row", "chalk fill, soot line"), ("bulging squared bubble shapes", "rust red fill, soot line"), ("drooping melted bubble shapes", "dull violet fill, chalk line"), ("tall crowded bubble shapes shouldering each other", "oxide green fill, chalk line")]):
    add(f"wide_{i}", F + "ThrowUp_Wide", 2, "brush", 0.2 + 0.08 * i, f"A wide graffiti throw-up: {t} that look like letters but spell nothing. " + ROLLER + PIG.format(c=c) + L2)
M["throwup_a_0"]["fill"] = (0.86, 0.45, 0.64)   # pass 16: lilac went grey in a dim storeroom and still read as rock chunks
# Pass 17: half weathered, the chalk-filled wide throw-up read as "chalk dust or a scrubbed stain", the rust-red one "could pass for rust" (blind judge).
M["wide_0"]["fill"] = (0.55, 0.74, 0.92)
M["throwup_a_1"]["hue"] = (0.82, 0.20, 0.30)
# ------ pieces
for i, (t, c) in enumerate([("sharp interlocking angular shapes like shattered letters, arrows thrown off them", "rust red, burnt orange, soot black, chalk"), ("huge rounded interlocked shapes with a hard second colour fading through them", "dull blue, lime white, soot black"),
                            ("tall spiky shapes leaning into each other, a crude sun behind", "ochre, oxblood, soot black"), ("flowing ribbon shapes knotting through each other", "oxide green, chalk, dull violet")]):
    add(f"piece_{'abcd'[i]}", F + "Piece", 3, "brush", 0.16, f"A full graffiti piece by someone good, a long wall-burner: {t}, that look like letters but spell nothing. Careful hand, rough materials. Painted with brush and can together: dense coverage, streaky fills, a soft misted glow behind, thin runs falling straight down. " + PIG.format(c=c) + L3)
# ------ vandal: the ugliest, crudest thing on any wall, and plainly paint someone put there on purpose, never filth. Pass 9: the pass-7 set came out
# as bold, confident, saturated loops with tidy drips (louder than a tally, not uglier: owner "not sure", GPT "louder, not uglier"). This set is
# clumsy rather than bold: blotched, starved and over-loaded paint, a hand dragged through it, a grubby fog of overspray, sickly clashing colour.
VANDAL = ("The ugliest, crudest graffiti on any wall: no skill at all, done in a hurry by someone who wanted to spoil the wall, and it does. It is plainly paint "
          "put there on purpose, never dirt, never a stain, never scorch, never brown. It is clumsy, not bold: the paint goes on in blotches and splats, far too thick "
          "in some places and starved and broken in others; the lines wobble, stall into fat blobs where the hand stopped, and double back over themselves; a hand "
          "was dragged through the wet paint and smeared part of it sideways into a grubby streak; and a dirty fog of fine overspray hangs around all of it. "
          "The colours fight each other: cheap loud paint straight from the can in colours that clash and hurt the eye, never clean, never pretty, never neat, and "
          "nothing that could be moss, mould, soot, rust, mud or blood: no green, no olive, no brown, no black, no grey. ")
# Pass 16: a blind judge read the bile-green, olive and liver-purple set as moss and mould at play zoom. Ugly is clumsy and garish, not the colours of growth.
HEAVY = "Far too much paint in the blobs: uneven runs falling straight down from them, some long, some short, none tidy. "
for i, (t, tool, c) in enumerate([
        ("a clotted scribble scrawled over and over on the same spot until it is one shapeless knot, with a second scribble in another colour dragged through it and "
         "a smeared handprint wiped across one end", SPRAY, "loud cheap pink over a harsh cyan underlayer"),
        ("an attempt at a tag that went wrong: four wobbly shapes that were meant to be letters of no alphabet, the last ones cramped and sliding downhill, then the "
         "whole thing angrily scribbled over", SPRAY, "salmon pink, the scribble over it in harsh mustard yellow"),
        ("three scrawled tags that spell nothing, sprayed right over each other in three clashing colours until they knot into one ugly tangle, splattered where a can spat",
         SPRAY, "sour mustard yellow, harsh violet and loud cheap pink"),
        ("a careless fat zigzag dragged the whole width in thick opaque paint, blotted into fat blobs where the can stuck, with a second clumsy zigzag in another colour "
         "sprayed crookedly over it and a burst of spatter where the can was shaken against the wall", SPRAY, "harsh cyan, the second zigzag in loud cheap pink"),
        ("a loaded brush flicked at the wall again and again, then a lopsided scrawl hacked through the splats and a wet smear wiped half of it away", BRUSH,
         "harsh violet splats, the scrawl in sour mustard yellow"),
        ("one furious scribble hacked back and forth with an over-loaded brush, peaks of wildly different heights crossing over themselves into a dense tangle, never "
         "forming letters, a second messier scribble smeared over it with a hand", BRUSH, "harsh cyan over salmon pink"),
]):
    add(f"vandal_{i}", F + "Vandal", 2, "brush" if tool is BRUSH else "spray", 0.08, VANDAL + "It is " + t + ". " + tool + HEAVY + "Colours only: " + c + ", cheap paint that clashes, not neon. " + L2, floor=0.04)
    M[f"vandal_{i}"].update(mute=0.85 if i in (1, 2, 4) else 0.6, drop_grey=True)   # their mustard went olive (moss) at 0.6
# ------ small glyphs: scratches gouged, tallies, warnings, cross-outs
# Pass 18: claw gouges and crossed knife cuts read as "animal gouges, damage" (blind judge, pass 17). Scratchiti: only a person scratches a name, a face, a heart.
for i, t in enumerate(["a fast scratched tag, one big looping signature that spells no letters of any alphabet, underlined twice with a hard slash",
                       "a crude scratched face, a lopsided round head with two X eyes and a wide grin of jagged teeth, the outline gone over twice",
                       "a lopsided heart scratched hard with an arrow stabbed through it and a little scrawl that spells nothing on either side",
                       # Pass 19: four identical X-faces on one save read as "a stamp" (blind judge, pass 18). More hands, more drawings.
                       "a crude scratched stick man with a huge round head and spiky hair, both arms up, standing on a wobbly scratched line",
                       "a scratched lopsided five-pointed star gone over three times, with a fast spiral scratched beside it"]):
    add(f"scratches_{i}", F + "Scratches", 1, "scratch", 0.1, "Scratchiti: a mark scratched into a painted wall with a nail or a key by a bored person, no paint at all: " + t + ". Every line is a deep thick scratch of pale bare exposed material with a darker lip along one side, jagged, each line at least a tenth of the image's height. Plainly drawn by a hand, never claw marks, never cracks, never damage. " + SQ)
for i, t in enumerate(["two neat bundles of tally strokes", "one bundle of tally strokes and three spare strokes", "three bundles of short tally strokes, the last unfinished"]):
    add(f"tally_{i}", F + "TallyMarks", 1, "chalk", 0.12, "Prisoner's tally marks counting days: " + t + ", careful, patient, small. " + CHALK + PALE + SQ, True, height=0.75)
for i, (t, c) in enumerate([("a jagged eye with a slash through it, meaning keep out", "rust red"), ("a crude stick man running away to one side, arms flailing, from a ragged blot with jagged teeth, meaning danger here", "ochre"), ("a skull-like blot with two gouged eyes and no teeth, meaning death", "chalk and soot"), ("a crude open maw of teeth, meaning something bites", "rust red and soot")]):
    add(f"warn_{i}", F + "WarningGlyph", 1.2, "brush", 0.25, "A settler's warning daubed on a wall, not any real-world sign: " + t + ". " + BRUSH + PIG.format(c=c) + SQ)
for i, t in enumerate(["two great angry slashes crossed over a scribble", "a big scrubbing back and forth scribble blotting something out"]):
    add(f"crossout_{i}", F + "CrossOut", 1.3, "brush", 0.15, "Someone's mark furiously crossed out: " + t + ". " + BRUSH + PIG.format(c="oxblood over soot") + SQ)
# Pass 19: a red scrawl struck through a mark, in oxblood, read as "a blood splash" (blind judge, pass 18, corridor_west). A can's crimson.
for n in ("crossout_0", "crossout_1"):
    M[n].update(hue=(0.80, 0.17, 0.27), hue_lift=2.0)
# ------ stencils
add("stencil_crown_0", F + "Stencil_Crown", 1.25, "spray", 0.3, "A crude crown of five blunt uneven spikes, an insult to nobility, sprayed badly through a torn cardboard stencil: one spike broken short where the card tore, ragged gaps, "
    "a misted double edge along one side where the card slipped, and a thick sloppy slash of paint sprayed right through it on the diagonal. Not tidy, not symmetrical, not an icon. " + STENCIL + PIG.format(c="pale lime white crown, the slash in rust red") + SQ, floor=0.04)
# Pass 16: the blue-and-red cog read as a gear icon (blind judge). One can, a hammer slammed across a hacked-out cog, sprayed through card.
add("stencil_gear_0", F + "Stencil_Gear", 1.25, "spray", 0.3, "A work gang's mark: a crude lopsided cog hacked out of cardboard with a knife, blunt uneven teeth, a ragged hole in the middle, "
    "with a heavy hammer laid slanting across it, the two sprayed through the card in one colour; one side sprayed heavy and running, the other starved and broken. "
    "Not clean, not symmetrical, not clip-art, not a logo. " + STENCIL + PALE + SQ, True, floor=0.04)
# Pass 14: the old fist (four knuckle lumps in oxblood) read at play zoom as a blood smear on the wall. A raised fist and forearm is a silhouette.
# Pass 16: the ochre disc behind it read as a logo or badge (blind judge). A street stencil is the shape alone on bare wall, in whatever can was to hand.
# Pass 17: still "emoji-style clip-art more than stencil" (blind judge), five of them the commonest badge. A street fist is sprayed freehand, fast.
# Pass 18: the freehand fist, tinted orange, closed up at play zoom into "a mud or rust splat" (blind judge). A street stencil cut from a photograph:
# two values, the light paint and the shadows left as bare wall, so the fingers read as cuts at any size and nothing about it is an outline.
add("stencil_fist_0", F + "Stencil_Fist", 1.25, "spray", 0.3, "A street stencil of a raised fist and forearm, cut from a photograph into two values: the lit side of the fist and arm is solid paint, "
    "and every shadow is a gap of bare wall left fully transparent: deep gaps between each finger, a gap under the thumb, the knuckles' shadows, the forearm's shaded side. "
    "Blunt stencil bridges, crisp cut edges softened by a little overspray mist where the card lifted, sprayed a little crooked, patchy where the can ran low, two thin runs. "
    "No outline drawn round it, no disc, no circle, nothing behind it. Not clip-art, not an icon, not an emoji. " + SPRAY + PALE + SQ, True, floor=0.04)
# ------ stencil portraits (the defs keep their Paste_ names): sprayed straight onto the wall, no paper, the wall between every part.
PORTRAIT = ("A big street stencil portrait sprayed straight onto a bare wall. No paper, no sheet, no poster, no rectangle, no backing, no border, no frame, no background panel. "
            "First a few loose patchy clouds of the second colour were misted on with a can, thin, uneven, fading out at their edges, never a block. "
            "Then the subject was sprayed over them in soot black through a crude hand-cut cardboard stencil: separate islands of black paint with blunt bridges, "
            "soft misted edges where the card lifted, speckled overspray. Bare wall, left fully transparent, shows between every part: in the face's highlights, "
            "between the black shapes, through the mist and all around the outside. Only the sprayed paint. ")
SQP = "About as wide as it is tall, the subject filling the picture. "
for i, (t, c) in enumerate([("a howling head with wild flying hair, mouth wide open, hair thrown out in jagged spikes", "ochre"),
                            ("a hunched crouching beast with far too many eyes, claws hanging down", "rust red")]):
    add(f"paste_flyer_{i}", F + "Paste_Flyer", 1.1, "spray", 0.3, PORTRAIT + "The subject: " + t + ". " + SPRAY + PIG.format(c="soot black over misted " + c) + SQP, floor=0.04)
for i, (t, c) in enumerate([("a blunt masked face looking straight out, a cloth mask over the lower face, hard flat eyes", "soot black over a heavy patchy mist of rust red, wider than the head"),
                            ("a crude figure seen from the chest up, its head crossed out by a big fat X sprayed over it in the second colour", "soot black over misted ochre, the X in heavy ochre")]):
    add(f"paste_wanted_{i}", F + "Paste_Wanted", 1.1, "spray", 0.35, PORTRAIT + "The subject: " + t + ". " + SPRAY + PIG.format(c=c) + SQP, floor=0.04)
add("gig_0", F + "Paste_Gig", 2, "spray", 0.28, PORTRAIT + "The subject, for a fight night: two big heads side by side, on the left a screaming wild-haired head, on the right a snarling beast's head, "
    "and behind both a jagged sunburst of sprayed rays in the second colour, separate spikes with bare wall between them. " + SPRAY + PIG.format(c="soot black over misted rust red") + L2, floor=0.04)
# ------ sigil frames (ideoligion icon goes in the middle, leave it empty)
# Pass 16: the ring of radiating stabs read as a clip-art burst (blind judge). Pass 17: the loop round the icon still read as a badge, a sign in a ring.
# A saint's halo hangs over the head, it does not enclose it: a tilted loop sprayed above the sign, and an underline swipe under it.
add("halo_0", F + "SigilFrame_Halo", 1.3, "spray", 0.2, "A saint's halo sprayed fast by a believer: one loose tilted ellipse of a spray can hovering in the top quarter of the picture, leaning to one side, "
    "the loop not quite closing, thick and thin where the hand sped and slowed, two or three short flicks thrown off its upper edge; under it the middle of the picture left completely "
    "empty and transparent, about half the picture's width, because a sign is painted there later; and at the bottom one fast underline swipe, heavier at one end, with runs falling straight down. "
    "Nothing around the sides of the middle. Not a ring round the middle, not a burst, not rays, not a badge. " + SPRAY + PIG.format(c="chalk white") + SQ)
# Pass 17: the soot box read as "a sticker decal" round its icon (blind judge, pass 16). A street shrine's sign is ringed by what its believers added.
add("stencilbox_0", F + "SigilFrame_StencilBox", 1.3, "spray", 0.25, "Around an empty middle, the marks a crowd of believers left at a street shrine over many nights: a loose uneven ring of small fast strokes by many "
    "different hands, short slashes, dots pressed with a thumb, tiny tally strokes, little three-stroke stars and a few flicked arcs, no crosses and no plus signs, some crowded "
    "together and some far apart, thick and thin, a couple of thin runs falling straight down. The middle left completely empty and transparent, about half the picture's width. "
    "Not a box, not a frame, not a clean ring, not a badge. " + SPRAY + PIG.format(c="chalk white, ochre and rust red") + SQ)
# Pass 19: the oxblood ring round the sign read as "an emblem", and a red ring with runs is a blood ring. No ring: one fat sprayed swipe across the
# middle that the sign is sprayed onto, in the writer's own can (pigmented), heavy runs off its lower edge.
add("dripframe_0", F + "SigilFrame_DripFrame", 1.3, "spray", 0.2, "One fat rough swipe of spray paint dragged across the middle of the picture from left to right, a little tilted, "
    "about two fifths of the picture's height, its two ends ragged and uneven, one end thicker where the hand slowed, misted and speckled along its edges, "
    "heavy runs falling straight down from its lower edge to the bottom of the picture, the top quarter of the picture empty. Not a ring, not a circle, not a box, not a badge, not a banner. " + SPRAY + PALE + SQ, True)
# ------ meme glyphs: each its own tool, none a centred pictogram
G = [
 ("Cannibal", "a gnawed long bone with a bite-mark ring of teeth around its end", BRUSH, "oxblood and lime white"),
 ("MaleSupremacy", "a great jutting horned head in profile above a row of little bowed figures", BRUSH, "rust red and soot"),
 ("FemaleSupremacy", "a tall crowned woman's head with flying hair over a row of little bowed figures", SPRAY, "dull violet and soot"),
 ("Nudism", "a naked running stick figure of four fast strokes, arms flung wide", CHALK, "lime white"),
 ("Inhuman", "a head that is only a jagged starburst with too many eyes", SPRAY, "dull violet and soot"),
 ("PainIsVirtue", "a wreath of long thorns dragged in one go, a blot of blood falling from it", BRUSH, "oxblood"),
 ("Raider", "a boot stamping down on a heap, smeared by the heel", RAG, "rust red and soot"),
 ("Supremacist", "a sword thrust straight down into a heap of little heads", BRUSH, "soot and oxblood"),
 ("Loyalist", "a blunt three-spiked banner on a pole, hung and dripping", BRUSH, "ochre"),
 ("Individualist", "a single big open eye with a line slashed under it, alone", SPRAY, "dull blue"),
 ("Collectivist", "a mob of a dozen thumb-print heads pressed close, one blot", RAG, "ochre and soot"),
 ("Guilty", "a head bowed to the ground with long dragging lines of weeping", CHALK, "ash grey and soot"),
 ("Darkness", "a huge wiped blot of black with a ragged pale ring left around it", RAG, "soot black and lime white"),
 ("Blindsight", "an eye gouged out with two heavy scratches across it", BRUSH, "soot and lime white"),
 ("Bloodfeeding", "two long fangs and a wiped smear of blood running from them", RAG, "oxblood"),
 ("Transhumanist", "half a human head joined to a blocky machine half, seen from the side, stencil-hard on one side, brush-loose on the other", SPRAY, "ash grey and dull blue"),
 ("FleshPurity", "a heart wrapped in a dragged scrawl, wet and heavy", BRUSH, "oxblood"),
 ("HumanPrimacy", "a big open human hand print, pressed and dragged downward", RAG, "lime white"),
 ("NaturePrimacy", "a thick twisted root system clawing down, dragged in three strokes", BRUSH, "oxide green and soot"),
 ("AnimalPersonhood", "the head of a wolf in five thick strokes, its eye the same size as a person's", BRUSH, "soot and ochre"),
 ("Rancher", "the wide horns and long face of a muskox, daubed fast", RAG, "burnt orange and soot"),
 ("Tunneler", "a ragged hole rammed into a heaped mound: the mound three or four rough dry strokes, the hole a jagged flat black gouge in it, not round, and short rays scratched and brushed out of the hole like pick strikes. Flat paint only: no sphere, no dome, no ball, no highlight, no shading", BRUSH, "soot and ochre"),
 ("TreeConnection", "a huge gnarled tree trunk dragged with a filthy rag, branches like arms, its crown wiped out", RAG, "oxide green and soot"),
 ("HighLife", "a grinning lopsided face with two big spiral eyes, its open mouth breathing out a thick ring. Pass 14: the old smoke plume read as a smudge on the wall; a staring spiral eye was tried beside this and was tidier", BRUSH, "oxide green and soot"),
 ("Proselytizer", "a screaming open mouth in profile with three thick lines of shout flying out of it", BRUSH, "ochre and soot"),
 ("Ritualist", "a ring of squat figures dancing around a blot of fire, thumbed on", RAG, "burnt orange and soot"),
 ("Shipborn", "a blunt star-tailed ship shape rising over a wiped curve of a planet", SPRAY, "dull blue and lime white"),
]
for name, t, tool, c in G:
    add(name.lower() + "_0", F + "Glyph_" + name, 1.25, "brush" if tool is not CHALK else "chalk", 0.22, f"A crude emblem by a believer, not a centred icon, lopsided and fast, filling the frame: {t}. " + tool + PIG.format(c=c) + SQ, name in ("Nudism", "Loyalist"),
        floor=0.04 if name == "Tunneler" else 0.0)
M["highlife_0"]["rim"] = False   # its black grin lies at the face's edge and break_rim took it for an outline (pass 14)
# Pass 17: a blind judge read HighLife's oxide green as "mould or moss first" and the wolf's black as "a scorch or soot mark"; greens that a wall
# grows go to other paint, and black blotted beside one colour (the warning's blot, the wolf, the mockery's pointing hands) to a deep blue.
M["highlife_0"].update(hue=(0.86, 0.42, 0.66))
M["natureprimacy_0"].update(hue=(0.80, 0.48, 0.22))
M["treeconnection_0"].update(hue=(0.42, 0.52, 0.78))
# Pass 19: warn_1's symmetric arrows closing on a navy blot read as "a logo", the blot as "soot" (blind judge, pass 18). A fleeing stick man, one colour.
for n in ("animalpersonhood_0",):
    M[n].update(dark_to=(0.22, 0.27, 0.62))


# ------ marks about somebody: the subject's own head goes in the gap, painted at runtime (WallPlane.PaintedPortrait).
GAP = "The top centre of the picture is left completely empty, a clear round gap about a third of the picture's width, because a head is painted there later. "
# Pass 17: the horns-and-beard read as "a red winged skull, biker-patch badge", the dunce cap with pointing hands as "a red-hat gnome, sticker"
# (blind judge). Symmetry round a head is a badge; a crude body seen from the side, its neck ending in the head, is a cartoon (the donkey was never one).
for i, t in enumerate(["a fat crude donkey's body on stumpy legs seen from the side, a flicking tail, its neck ending in the empty gap where its head should be",
                       "a crude scrawny rat's body reared up on its hind legs like a man, seen from the side, little clawed hands clutching a stolen scrap to its chest, a long bald tail curling along the ground, its neck rising straight up into the empty gap at the top centre where its head should be",
                       "a scrawny plucked chicken's body seen from the side, knock-kneed on spindly legs, a few feathers falling off it, flapping one stubby bald wing in a panic, its neck ending in the empty gap where its head should be",
                       "a crude gallows and a headless stick body hanging from it, the rope going into the gap"]):
    add(f"mock_{i}", F + "Mockery", 1.25, "brush", 0.15, "A cruel joke about someone, drawn on a wall by somebody who hates them: " + t + ". Lopsided, not symmetrical, not a badge. " + GAP + BRUSH + PIG.format(c="oxblood and soot black") + SQ)
# Pass 15: a blind judge read the laurel ring and the winged sun as badges or clip-art, careful and symmetrical. A street tribute is sprayed loud
# and fast by a friend: a crown thrown on their head, roses and a sprayed ring, stars and shine flicks. The heart already read as paint.
TRIB = ("A street tribute to someone, sprayed fast and loud on a wall at night by a friend who rates them: {t}. Proud and rough, lopsided, not careful, "
        "not symmetrical, not a badge, not an emblem, not clip-art. ")
M["mock_1"]["pad"] = (0, 0, 0.42, 0)   # the reared rat's neck is right of its middle (its tail runs off left); the head is painted at the centre
# Pass 17: the crown in a ring with stars and shine flicks read as "an orange sunburst with a white star, clip-art", the roses with sparkles as
# "a shrine sticker" (blind judge). Off-centre, one gesture, no ring and no sparkles.
for i, (t, tool) in enumerate([("a fat crude three-pointed crown sprayed tilted on top of the gap as if on the person's head, slipping off to one side, and under the gap one big "
                                "fat underline swoosh that curls up at one end into an arrow pointing at the gap. No ring, no stars, no sparkles, no rays", SPRAY),
                               ("a big lopsided heart outline around the gap with little flicks of love around it", BRUSH),
                               ("a crowd of five or six crude raised arms reaching up from the bottom edge, some open hands and some fists, lifting the gap up high as if carrying "
                                "the person, more arms on the left than the right, and a few fast cheering flicks off to one side. No ring, no stars, no sparkles, no flowers", SPRAY)]):
    add(f"tribute_{i}", F + "Tribute", 1.25, "brush", 0.15, (TRIB.format(t=t) if tool is SPRAY else "A loving tribute to someone, painted carefully on a wall by a friend: " + t + ". ")
        + GAP.replace("top centre", "centre") + tool + PIG.format(c="ochre and chalk white") + SQ)
for i, t in enumerate(["three melting candles in a row along the bottom, long runs of wax falling, a thin ring around the gap", "a wreath of crude flowers under the gap and long weeping lines falling from it", "two crude wings sprayed freehand either side of the gap, the left one bigger and lifted higher, feathers as fast slashes, drips falling, nothing around the gap, no ring, no dots, no halo"]):
    add(f"memorial_{i}", F + "Memorial", 1.25, "brush", 0.25, "A memorial for someone who has died, painted on a wall by someone who misses them: " + t + ". " + GAP.replace("top centre", "centre") + BRUSH
        + PIG.format(c="deep dull cobalt blue" if i == 2 else "chalk white and ash grey") + SQ)
# Pass 18: the wings in chalk and ash grey read as "ash or mould" (blind judge, pass 17). One clear colour.
for i, t in enumerate(["a stupid little stick man bending over and showing his bare backside, looking back over his shoulder with a huge grin", "a potato-shaped little man with a huge nose peering over a line, both hands up waggling his fingers",
                       "a tiny naked-looking blob of a man with a huge head, dancing badly, arms waving, big dumb smile", "a grinning little man thumbing his nose with one hand and waggling the fingers, his tongue stuck out, on wobbly legs"]):
    add(f"rude_{i}", F + "RudeLittleMan", 1, "brush", 0.2, "A silly rude doodle, the kind bored people draw on any wall anywhere: " + t + ". Childish, funny, thick wobbly lines. " + BRUSH + PALE + SQ, True)
M["rude_3"]["floor"] = 0.3   # pass 16: the generator washed a pale haze behind him, and baked it read on the wall as a faint ochre blob
for i, t in enumerate(["two heavy slashes crossed over the gap, a wet gob of spit falling through it, a row of sneering teeth under it", "a ring of jagged angry scrawl around the gap and one long strike diagonally across it"]):
    add(f"insult_{i}", F + "FactionInsult", 1.3, "brush", 0.15, "An insult to a hated faction, defacing their emblem: " + t + ". " + GAP.replace("top centre", "centre") + BRUSH + PIG.format(c="soot black and rust red") + SQ)

# ------ 0.3.11: the four weak pictures, drawn again (a cold reader of the live pictures, 2026-12-31: the awful piece "looks nearly as good as a masterwork",
# the insult "does not read as an insult", of the rat "only the tail says rat", the darkness sign "reads as a black smear"). Each now says its one thing
# in a shape a child would know. wear 0: the patches weather took out were see-through holes in the black disc and in the X. floor 0.3: the generator's
# thin alpha edge, strengthened, was a pale line round every shape. Drawn by the artpipe jobs graffiti4_*; the raw of each is in GEN under its own name.
CLEAN = dict(wear=0.0, floor=0.3, rim=False)
add("mock_1", F + "Mockery", 1.25, "brush", 0.0, "A cruel joke about someone, painted on a wall by somebody who hates them: the person as a rat. Two huge round pink rat ears stand up just above the hole, "
    "left and right of it, one of them torn with a bite out of it; three long straight whisker strokes fan out to each side of the hole. Under the hole sits a fat hunched hairy rat body, broad at the "
    "bottom, two small clawed pink hands held up greedily in front of its chest, big flat clawed feet, and one very long thick bald pink tail that sweeps out to the right along the bottom and curls up "
    "high in an S at the right edge. Anyone who sees it for one second says: a rat. Childish and mean, lopsided, never a badge. One place is left completely empty, showing only transparent background: "
    "a clear round hole, a quarter of the picture's height across, exactly half way from left to right, its middle a third of the way down from the top edge. A person's head is painted into that hole later. "
    + BRUSH + PIG.format(c="oxblood red for the body, soot black for a few fur strokes, and a paler dusty flesh pink for the ears, paws and tail") + SQ)
# The raw was mirrored (the writer's signature lies at the lower right, over no tail) and its whiskers thinned by half (as thick as the paws they read as
# spider legs). The pad puts the hole at the middle, where the head is painted.
M["mock_1"].update(CLEAN, rim=True, pad=(0, 0, 0.1, 0.06))
EMBLEM = ("The middle of the picture, a round area half the picture's height across, is where a faction's emblem was already painted; it is left empty and transparent except for the strokes named here that "
          "cross it, because the emblem is added underneath later. ")
for i, (t, c) in enumerate([
        ("two unbroken bright red brush strokes make one big X from corner to corner, crossing right over the middle; long red runs drip from it. On the left, over the X, one big crude fist in chalk white, seen "
         "flat from the side like a thumbs-down sign: a round lumpy fist with four short curled fingers marked by three short soot-black lines, and one very long, very fat thumb sticking out of its bottom and "
         "pointing straight down to the bottom edge, as long as the fist is tall. Anyone who sees it for one second says: thumbs down", "bright rust red for the X, chalk white for the fist with soot black finger lines"),
        ("Two huge rust-red brush strokes make one big X from corner to corner, each stroke unbroken and crossing right over the middle; long red runs drip from it. Under it sits a big crude steaming heap of dung, "
         "three fat coils, with three wavy stink lines rising on each side and a few fat flies. Anyone who sees it for one second says: that is an insult",
         "bright rust red for the X, dull ochre brown dung with a chalk white edge, chalk white stink lines")]):
    add(f"insult_{i}", F + "FactionInsult", 1.3, "brush", 0.0, "A rude insult to a hated faction, painted over their emblem on a wall: " + t + ". Crude, angry and funny, lopsided, never a badge. " + EMBLEM + BRUSH + PIG.format(c=c) + SQ)
    M[f"insult_{i}"].update(CLEAN)
for i, t in enumerate(["A total eclipse, the holy sign of people who love the dark: one big solid round disc of thick black paint, perfectly readable as a black sun, and bursting out from behind it all the way round a ragged "
                       "ring of pale bone-white paint, wide and bright against the disc, its outer edge torn into long uneven flames like a corona, longest at the top left",
                       "A black sun going down: one big solid round disc of thick wet black paint with a thick ragged pale ring of daylight round it, a dozen short fat pale rays flicked outward from the ring, and five or six "
                       "long heavy runs of black paint pouring straight down from the disc across the ring, as if the dark were melting out of it"]):
    add(f"darkness_{i}", F + "Glyph_Darkness", 1.25, "brush", 0.0, t + ". The disc is round, in the middle, and fills most of the height. Painted by a believer with care but a rough hand. " + RAG + PIG.format(c="soot black, warm bone white") + SQ)
    M[f"darkness_{i}"].update(CLEAN)
# A piece by an awful hand is its own drawing (ModExtension_Graffiti.awfulTexPath), one for each of the four pieces, in that piece's colours and in their order.
for i, (t, c) in enumerate([("lumpy crooked shapes with one limp bent arrow that droops", "dull rust red, burnt orange, soot black lines, a little chalk"), ("round shapes like squashed potatoes", "dull blue, lime white, soot black lines"),
                            ("shaky leaning spikes like broken teeth, and a lopsided sun with a stupid face behind them", "ochre, oxblood, soot black lines"), ("limp tangled ribbons like dropped noodles", "oxide green, chalk, dull violet")]):
    add(f"awful_{'abcd'[i]}", F + "Piece_Awful", 3, "spray", 0.0, f"A very bad attempt at a big graffiti piece, by somebody with no talent at all who thinks it is good: {t}. They meant to copy a cool wall piece of fat letters, but it spells "
        "nothing and went wrong: wobbly lumpy shapes like a small child's, each another size, the first huge, the last few crammed in tiny because the space ran out, the whole row sagging downhill to the right; crooked shaky outlines that miss "
        "the colour inside them, the colour scribbled in with big bare gaps and slopped far outside the lines, one shape half scribbled out and started again, fat drips and blobs everywhere. Ugly, clumsy, embarrassing, and plainly paint. "
        "Nothing sharp, nothing stylish, nothing skilful, no good lettering, no symmetry. " + SPRAY + PIG.format(c=c) + L3)

def gen(workers):
    q = queue.Queue()
    for n, m in M.items():
        if not os.path.exists(f"{GEN}/{n}.png"):
            q.put((n, m))
    total = q.qsize()
    print("generating", total, flush=True)

    def work(w):
        while True:
            try:
                n, m = q.get_nowait()
            except queue.Empty:
                return
            job_name = art_job_name.art_job_name(
                f"graffiti {art_job_name.plain_thing_name(n) or n}",
                size_or_view=m.get("folder"),
                job_id=n,
            )
            art_job_name.write_item_txt(GEN, job_name)
            env = dict(os.environ, RM_ART_JOB_NAME=job_name)
            for attempt in range(2):
                r = subprocess.run([sys.executable, f"{IMAGE_SKILLS}/generating-images/scripts/codex_image.py", "generate", "--out", f"{GEN}/{n}.png",
                                    "--timeout", "900", "--job-name", job_name, "--prompt", m["prompt"]],
                                   capture_output=True, text=True, cwd=REPO, env=env)
                if r.returncode == 0:
                    break
            print(n, "rc", r.returncode, (r.stderr or "")[-200:] if r.returncode else "", flush=True)

    ts = [threading.Thread(target=work, args=(w,)) for w in range(workers)]
    [t.start() for t in ts]
    [t.join() for t in ts]


if __name__ == "__main__":
    if sys.argv[1:2] == ["gen"]:
        gen(int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 8)
    else:
        print(len(M), "marks")
        for n, m in M.items():
            print(n, m["folder"], m["width"], m["mode"])
