"""Boards (the machine beside its family) and queue rows for the FlowWorks pictures. python3 rows.py -> rows_def.json, rows_nodef.json"""
import json, os
from PIL import Image
W = os.path.dirname(os.path.abspath(__file__))
T = os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/')
ITEM = 'RIMMANDRAKE_GET_THE_MISSING_FLOWWORKS_PICTURES_DRAWN_JUDGED'
LOOKS = ['Scrapper', 'Industrial', 'Modern', 'Futuristic']
M, R = 'Things/Building/FlowWorks/Machinery/', 'RimMandrake/FlowWorks/'
FAMILY = {l: [M + 'RM_LiquidPump' if l == 'Scrapper' else f'{R}Pump/{l}/RM_LiquidPump', f'{R}Tank/{l}/RM_LiquidTank',
              R + 'Machinery/RM_Outlet_south' if l == 'Scrapper' else f'{R}Outlet/{l}/RM_Outlet_south',
              f'{R}Tank/{l}/RM_LiquidTankTall' if l != 'Modern' else f'{R}Intake/{l}/RM_PoolIntake'] for l in LOOKS}
LOOK = {
 'Scrapper': "patched together from salvage: rust-brown and copper plates riveted over each other, one faded green and one faded red patch panel, copper flanges with round bolts, rope lashings and rough timber props",
 'Industrial': "heavy factory make: dark gunmetal steel with cast fittings and thick bolted flanges, one narrow band of yellow and black hazard stripes, one red hand wheel, one small brass-rimmed dial; sound and in daily use, light grime",
 'Modern': "the make of a present-day waterworks: sky-blue painted steel with brushed stainless steel rings and bolts and off-white parts, a little dust, small smudges and chips of paint so that it reads as real painted metal, one plain dial",
 'Futuristic': "sleek and elegant: smooth white composite shells with brushed silver rings, a few thin cyan lines, flush access ports, and one small dark computer readout in place of any dial",
}
CAM = ("Seen by the same raised game camera as the pictures on the board: from the front and from above, about 35 degrees over the "
       "horizontal, straight on, so that every round top is an ellipse a little more than half as tall as it is wide and the front faces show. "
       "Soft light from above. The object stands alone, whole, centred, filling the picture nearly to the edges, on a fully transparent background, "
       "its base ending cleanly at its own feet. Bold chunky shapes that stay readable at 64 pixels across. ")
BOARD = "The attached image is a board. On its LEFT stands the machine as it looks now, in another style; on its RIGHT stand four finished machines of the wanted style. "
BOARD_F = "The attached image is a board of four finished machines of one maker. "

def load(p):
    p = p if p.startswith('/') else T + p
    return Image.open(p if p.endswith('.png') else p + '.png').convert('RGBA')
def put(b, im, box):
    x, y, w, h = box; im = im.crop(im.getbbox()); k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    b.alpha_composite(im, (x + (w - im.width) // 2, y + (h - im.height) // 2))
def board(name, form, look, fam=None):
    b = Image.new('RGBA', (1536, 1024) if form else (1024, 1024), (150, 146, 138, 255))
    off = 0
    if form:
        put(b, load(form), (40, 40, 680, 944)); off = 780
        b.paste((95, 92, 86, 255), (755, 0, 763, 1024))
    s = (1536 - off - 40) // 2 if form else 500
    if fam and len(fam) == 1:
        put(b, load(fam[0]), (40, 40, 944, 944)); fam = []
    for i, p in enumerate(FAMILY[look] if fam is None else fam):
        put(b, load(p), (off + 10 + (i % 2) * s, 20 + (i // 2) * 500, s - 30, 460))
    f = f'{W}/boards/{name}.png'; b.convert('RGB').save(f); return f

rows, nodef = [], []
def row(id, prompt, size, ds, prio, ref=None, target=None, why=None, oversize=None, style=''):
    w, h = size if isinstance(size, tuple) else (size, size)
    r = dict(id='fwpic_' + id, rimflow_item_id=ITEM, prompt=prompt, canvas_w=w, canvas_h=h, drawsize=ds, priority=prio, biome_neutral=True, style_notes=style)
    if ref: r['canon_reference'] = [ref]
    if oversize: r['oversize_reason'] = oversize
    if target: r['target_def'] = target; rows.append(r)
    else: nodef.append(r)
O2 = 'the family (tanks, pump, stills) ships 512 pixels for a two-cell machine; one sharpness for the whole family'
O1 = 'the pump, one cell like this, ships 512 pixels; he zooms close'

def machine(id, target, form, what, looks, size, ds, prio, over=None, same='Draw that SAME machine, with the same parts in the same places, newly made in the wanted style. '):
    for l in looks:
        f = form.get(l) if isinstance(form, dict) else form
        ref = board(f'{id}_{l}', f, l)
        lead = (BOARD + same) if f else (BOARD_F + 'Draw a NEW machine by the same maker, in the same materials, paint and finish. ')
        row(f'{id}_{l}', lead + f'The machine: {what} The wanted style: {LOOK[l]}. ' + CAM + 'Draw only this one machine.', size, ds, prio, ref, target, oversize=over)

NEW = LOOKS[1:]
# the stills
machine('FueledStill', 'RM_FueledStill', M + 'RM_FueledStill', "a wood-fired still: a round pot boiler on a firebox, a thick pipe that arches from the boiler's top over to a coil, and the coil going down into an open catch keg. The firebox grate is dark and cold, with grey ash behind the bars.", NEW, 512, 2, 12, O2)
FIELD = {'Scrapper': 'three round field stones with charred, unlit logs between them', 'Industrial': 'a low black iron grate on three legs with unlit logs in it',
         'Modern': 'a low steel camp-stove frame with unlit logs in its tray', 'Futuristic': 'a low white three-legged cradle with a dark bowl that holds unlit logs'}
for l in LOOKS:
    row(f'FieldStill_{l}', BOARD_F + "Draw a NEW small thing by the same maker, in the same materials, paint and finish. It is a field still that one person can carry: one squat round lidded cooking pot, "
        f"standing on {FIELD[l]}; from the middle of the lid a thin pipe rises, bends to the right and winds down in three wide coils into the mouth of one big clear glass jar that stands on the ground beside the pot. "
        "Pot on the left taking two thirds of the width, coil and jar on the right. " + f'The style: {LOOK[l]}. The pot is metal. ' + CAM + 'Draw only this one still.', 256, 1.3, 11, board(f'FieldStill_{l}', None, l), 'RM_FieldStill')
machine('PoweredStill', 'RM_PoweredStill', None, "an electric still, square in plan: one big closed upright boiler with a domed bolted lid; round its foot a thick band of dark electric heating coil under a guard, with one heavy black cable box at the front; on top of the lid a finned condenser drum; "
        "and four short pipe stubs with bolted flanges low on the boiler, one to the left, one to the right, one to the back and one to the front, like the stubs of the pump on the board.", LOOKS, 512, 2, 11, O2)
machine('SunPanStill', 'RM_SunPanStill', M + 'RM_SunPanStill', "a sun-pan still: a wide shallow water pan under one big sloped sheet of clear glass in a frame, with a gutter along the front that catches the drops.", NEW, 512, 2, 14, O2)
machine('DripFilter', 'RM_DripFilter', M + 'RM_DripFilter', "a drip filter: a tall open drum packed with black charcoal and cloth, standing on four legs, with a tap under it over a wide shallow pan on the ground.", NEW, 256, 1, 14)
machine('ReactionVat', 'RM_ReactionVat', M + 'RM_ReactionVat', "a reaction vat: a fat round acid-proof crock with a clamped domed lid, two feed pipes that enter the lid from the left and from the right, and a short bent vent pipe on top.", NEW, 256, 1, 15)
# drills and wells
machine('LiquidDrill', 'RM_LiquidDrill', None, "a liquid drill rig, square in plan: a low heavy square steel skid, a short stout four-legged derrick on it no taller than one and a half times the skid's width, a big round drum motor at the derrick's middle that turns one thick drill pipe, the pipe going down through a round bolted collar in the middle of the skid, and at the front of the skid a wide open spout.", LOOKS, 512, 2, 13, O2)
machine('LiquidTap', 'RM_LiquidTap', None, "a hand-bled well head: one round bolted flange plate on the ground, a short thick upright pipe standing on it, a big hand wheel on top seen from above as an ellipse, and one short open spout that points to the front and down. Short and stout, wider than tall in feeling. No pump body.", LOOKS, 256, 1, 13)
# gas
GI = "a gas intake: a round fan hood that lies open to the sky, dark fan blades under a wire guard, on a stout round housing that sits on a pipe saddle, with a small motor box on its right side."
GV = "a gas vent: a round mushroom cap with dark open slots all round under it, on a short thick neck that sits on a pipe saddle, with one small hand wheel on its right side."
ORIG = 'Draw that SAME machine, with the same parts in the same places, newly made in the wanted style. '
machine('GasIntake', 'RM_GasIntake', R + 'GasPipes/RM_GasIntake', GI, ['Scrapper', 'Modern', 'Futuristic'], 256, 1, 15)
machine('GasVent', 'RM_GasVent', R + 'GasPipes/RM_GasVent', GV, ['Scrapper', 'Modern', 'Futuristic'], 256, 1, 15)
# adapters
for k, mark in (('Chemfuel', 'a broad band of plain orange paint round its middle'), ('Propane', 'a broad band of white and light blue paint round its middle with one simple blue flame sign on it')):
    machine(f'PipeAdapter_{k}', f'RM_PipeAdapter_{k}', None, f"a pipe adapter, a thing that joins two kinds of pipe: one stout round valve body in the middle with a domed bolted top and one hand wheel lying on it, {mark}; one thick pipe stub with a bolted flange to the left, in the maker's own metal; one thinner pipe stub with a ring coupling to the right, in plain yellow brass.", LOOKS, 256, 1, 16)
# ice melter, south
machine('IceMelter', 'RM_IceMelter', M + 'RM_IceMelter_south', "an ice melter bench, long and low, three times as wide as deep, seen from its front: one long open steel bath along the top with dark, cold heating bars on its floor and a few clear blocks of ice lying in it; a square ice hopper at its left end; a hand wheel at its right end; plain panels along the front. Everything is switched off, dry and still.", LOOKS, (448, 192), 3.5, 14)
# pumping station: one machine, three grades, from the wreck he picked
for g, how in (('Kludged', "It has been made to run again by a poor and clever crew: every hole is covered by a bolted scrap plate, the broken pipe is joined with clamps and wound cloth, the fallen sheet metal is gone, the timber props are lashed tight, the motor turns under a dented cover. Still rusty and worn, but whole."),
               ('Repaired', "It has been refurbished with care: all pipes whole and clean with cream-white and red paint, new bolts, the motor in clean dark grey with a whole cover, a red hand wheel, a straight sound timber and steel bed. Light wear only.")):
    row(f'PumpingStation_{g}', "The attached picture shows a big wrecked pumping station. Draw the SAME machine, with every pipe, wheel, valve, motor and beam in the same place, at the same size and from the same camera, in a later state. " + how +
        " The object stands alone, whole, centred, on a fully transparent background. Bold chunky shapes. Draw only this one machine.", 768, 3, 12, board(f'PumpingStation_{g}', None, 'Scrapper', [M + 'RM_PumpingStation_Wrecked']*1), f'RM_PumpingStation_{g}', oversize='the other grades of the same machine ship 768')
# bank stake, modern (his word: modern is never bright red)
row('BankStake_Modern', "The attached board shows four posts of one kind in four styles. Draw the third post anew, in a present-day style: a smooth round post of galvanised grey steel with one sky-blue painted band and clamp, a plain square lamp head on top with a grey-blue metal cap and pale cream glass, standing in the same small mound of brown earth. Same height, same width, same place of the lamp as on the board. "
    + CAM + 'Draw only one post.', 256, 0.8, 16, board('BankStake_Modern', None, 'Modern', [f'{R}Rivers/{l}/RM_BankStake' for l in LOOKS]), 'RM_BankStake')
# items
row('StrandedFish', "One stranded river fish lying on its side on dry ground, seen from above: a plump silver-grey fish with an olive back, wet scales with a few soft lights, one round eye, open gasping mouth, tail bent up a little, fins spread. Head to the left. The fish alone, whole, centred, filling the picture nearly to the edges, on a fully transparent background.", 256, 0.75, 16, None, 'RM_FloppingFish')
for l in LOOKS:
    f = f'Things/Item/Resource/FlowWorks/{l}/RM_Bucket_Metal_Full'
    row(f'BucketSnow_{l}', "The attached picture shows a full bucket. Draw the SAME bucket, the same size and from the same camera, heaped with fresh white snow: a rounded, loose, slightly blue-shadowed heap that stands well above the rim, with a few crumbs on the rim. The bucket alone, on a fully transparent background.", 256, 1, 18, board(f'BucketSnow_{l}', None, l, [f]), 'RM_BucketSnow')
# filth: light grey, so the game's tint colours it
F = " Seen from straight overhead, lying flat. Neutral light grey only, in soft light and dark, so that it can be tinted any colour later. Alone, centred, on a fully transparent background, with loose bits round its uneven rim."
for i, s in enumerate(("round", "long and thin", "in two joined patches")):
    n = 'abc'[i]
    row(f'ResidueCrust_{n}', f"A thin dried mineral crust on a floor, {s}: cracked into many flat flakes like old limescale or salt, the flakes lifted a little at their rims, gaps between them." + F, 256, 1, 20)
    row(f'ResidueSkin_{n}', f"A dried skin of boiled slime on a floor, {s}: one thin wrinkled sheet, torn and curled up at its rims into rolls like old paint or dry leather, a few small holes." + F, 256, 1, 20)
    row(f'FloodMud_{n}', f"A flat smear of river mud left on a floor by a flood, {s}: smooth silt with drying cracks in the middle, soft wet lobes at the rim, a few grains of grit." + F, 256, 1, 20)
    row(f'FilthTar_{n}', f"A thick glossy splash of black tar tracked over a floor, {('with drag marks to one side', 'with two blurred boot prints in it', 'of small drops and strings round one blob')[i]}: near-black brown, sticky, with a few soft highlights. Seen from straight overhead, lying flat. Alone, centred, on a fully transparent background.", 256, 1, 20, None, 'RM_Filth_Tar')
row('SunLens', "One big hand-made burning lens: a thick round disc of slightly green, slightly uneven clear glass with a few small bubbles, bright at one rim, held in a rough ring of beaten copper and scrap iron with four clamps and a short stub handle. Lying at a small angle, seen from above and the front. Alone, whole, centred, on a fully transparent background.", 256, 1, 15)
# command pictures
I = " A simple bold game command picture, readable at 32 pixels: few big shapes, strong light and dark, painted, one idea only, centred, on a fully transparent background."
for k, p in {
 'TankTakes': "A short upright steel tank with a round glass window in its front half filled with blue, and three coloured drops, blue, black and green, falling in a row into its open top.",
 'TankValveOpen': "A round red hand wheel on a pipe, and out of the pipe's open mouth on the right a thick stream of blue water.",
 'TankValveShut': "A round red hand wheel on a pipe whose open mouth on the right is closed by a dark steel plate, with one last blue drop hanging from it.",
 'TankEmpty': "An upright steel tank with an open tap at its foot, a big blue puddle running out in front of it, and a thick downward arrow on the tank's side.",
 'FountainOverflow': "A round stone fountain bowl seen from the front, full to the brim, with thick blue sheets of water running over its rim to both sides.",
 'CoatPitWalls': "The corner of a square pit in brown earth seen from above and the front, its back wall half covered with neat stone slabs, one more slab held by a trowel.",
 'StripPitWalls': "The corner of a square pit in brown earth seen from above and the front, its back wall covered with neat stone slabs, one slab being levered off by an iron crowbar.",
 'TossFlame': "A burning torch turning in the air above a black pool of oil, a curved dotted trail behind it.",
}.items():
    row(f'Icon_{k}', p + I, 256, 1, 22)
for n, r in (('rows_def', rows), ('rows_nodef', nodef)): json.dump(r, open(f'{W}/{n}.json', 'w'), indent=1); print(n, len(r))
