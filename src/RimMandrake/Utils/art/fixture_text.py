"""fixture_text.py - what each picture that fixture_redraw.py owes is, in words for the painter. One row per thing:

    key: dict(mod, tex, defs, kind, what, [size cells w,h], [px], [facings], [group], [fill], [pile], [tint], [canon])

kind  single  one picture of a thing that stands on the ground, building camera
      multi   one drawing for each side of a building (east is the master; west mirrors east)
      item    a thing that lies on the ground; `pile` n makes n pictures (1..n of it) in the folder `tex`
      worn    apparel item icon
      glow    light on pure black, turned into alpha (`beam`: kept on black, for a shader that adds light)
      ground  a floor that repeats edge to edge
      icon    a button picture
      shot    one object in the air, or seen from straight above; flat: a cloth lying on the ground
      tank    a building whose glass is drawn flat magenta and cut out, so the person inside shows
like: the shipped picture stands at `tex` already, and the drawing goes into the box that it filled.
`tex` is the path the game reads under the mod's Textures folder, without .png or the facing."""

CS, SS, BA = "src/RimStarWars/ColdStorage", "src/RimUtinni/ShipShields", "src/RimUtinni/BeskarArmorer"
UP, AN, SL = "src/RimUtinni/UtinniPatches", "src/RimUtinni/Antiquities", "src/RimStarWars/SithLine"
AR, DW, JW = "src/RimStarWars/Armoury", "src/RimStarWars/Droidworks", "src/RimStarWars/JawaIonWeapons"
WARREN = "design/pre_design_concepts/pictures/jawa_warren_drawn"      # no mod exists yet; the design's own folder
JAWA = "design/RimStarWars/canon_references/jawa/wookieepedia_four_jawas_reference.jpg"


def _food(tex, what, pile=3):
    return dict(mod=CS, tex=f"RimStarWars/ColdStorage/Food/{tex}", defs=[tex], kind="item", what=what, pile=pile, group="keeping")


TEXT = {
    # ------------------------------------------------------------------ Jawa: the warren his answers settle
    "warren_heap": dict(mod=WARREN, tex="Heap", defs=[], kind="single", cells=(4, 4), group="jawa", what=(
        "the Heap, the one big bed that a whole Jawa clan sleeps in: a wide low soft mound of rags, old brown hooded robes, blankets "
        "and matted furs, thrown over each other in thick folds, twice as wide as it is high, with many small nest hollows pressed into "
        "it by sleeping bodies, deepest and thickest in the middle and thinning to loose rags at its edge. Cloth and fur only, in dull "
        "browns, ochre and grey, nobody in it")),
    "warren_round_table": dict(mod=WARREN, tex="RoundTable", defs=[], kind="single", cells=(3, 3), group="jawa", what=(
        "a very low round Jawa worktable, like a tea table for people who sit on the floor: one big round rusted metal hatch lying flat, its "
        "rim only a hand's height above the ground on a squat ring of scrap plate, so that the side wall seen under the top is a thin band, "
        "one eighth as high as the top is wide. The top is scratched, oil-stained and dished by use, with small hand tools, screws and a "
        "half-opened droid part left around its rim")),
    "warren_tin_lamp": dict(mod=WARREN, tex="TinLamp", defs=[], kind="single", cells=(1, 1), group="jawa", what=(
        "a hanging Jawa tin lamp: a small battered food tin punched full of round holes, hung by a bent wire hook from a short length "
        "of cable, unlit, brown patina with bright worn edges")),
    "warren_trading_cloth": dict(mod=WARREN, tex="TradingCloth", defs=[], kind="single", cells=(2, 1), group="jawa", what=(
        "a Jawa trading cloth spread flat on the ground: a wide low rectangle, twice as wide from left to right as it is deep, of coarse brown handwoven cloth, patched and frayed at its edges, "
        "a faded ochre stripe along each end, with nothing lying on it")),
    "warren_floor_plank": dict(mod=WARREN, tex="Floor_PlankAndPlate", defs=[], kind="ground", group="jawa", what=(
        "a floor patched together from grey weathered boards and riveted plates of rusted brown perforated metal, screwed down over one another")),
    "warren_floor_grate": dict(mod=WARREN, tex="Floor_SlattedGrate", defs=[], kind="ground", group="jawa", rows_kept=975 / 1024, what=(
        "a floor of narrow rusted metal slats side by side with dark gaps between them, crossed at even steps by flat riveted bars")),
    "warren_floor_rugs": dict(mod=WARREN, tex="Floor_OverlappingRugs", defs=[], kind="ground", group="jawa", what=(
        "a floor wholly covered with small worn handwoven rugs that overlap at slightly different angles, in dull rust, ochre, brown and "
        "faded blue-grey, sand rubbed into the weave")),
    "warren_cables": dict(mod=WARREN, tex="HangingCables", defs=[], kind="single", cells=(2, 1), group="jawa", what=(
        "a long low drooping bundle of old cables hung between two rusted hooks far apart at the left and the right, twice as wide as it is tall, five or six cords of different "
        "thickness sagging to different depths, patched with cloth tape, three small dead glass indicator lamps tied in")),
    "warren_blade": dict(mod=WARREN, tex="JawaBlade", defs=[], kind="item", pile=1, group="jawa", canon=JAWA, what=(
        "a Jawa's broad curved knife: a short wide leaf-shaped blade of dull grey steel, its belly swelling toward the point, on a plain dark "
        "cloth-wrapped grip, worn and nicked, as it hangs across the Jawa's front in the reference picture")),
    "warren_neck_cord": dict(mod=WARREN, tex="JawaNeckCord", defs=[], kind="item", pile=1, group="jawa", canon=JAWA, what=(
        "a Jawa's neck cord of tools laid out in a loop: a dark leather cord carrying a small square tool of grey metal with two round lenses, a "
        "short ribbed red-brown metal block and a slim probe, as worn on the chest in the reference picture")),
    "warren_cross_strap": dict(mod=WARREN, tex="JawaCrossStrap", defs=[], kind="item", pile=1, group="jawa", canon=JAWA, what=(
        "a Jawa's cross strap laid out flat: a wide worn brown leather bandolier carrying a double pouch of scuffed tan leather with two "
        "flaps, as worn at the hip in the reference picture")),
    # ------------------------------------------------------------------ Jawa: weapon light, ship things, what the campaign adds
    "jawa_ion_bolt": dict(mod=JW, tex="JawaIon/Bullet_JawaIon", kind="glow", defs=[], group="jawa", colour=(90, 235, 225), shape="ion"),
    "ship_shield_generator": dict(mod=SS, tex="RimUtinni/ShipShields/RUT_ShieldGenerator", defs=["RUT_ShieldGenerator"], kind="single", cells=(3, 3),
        group="jawa", what=(
            "a big shield projector rebuilt from salvage: a squat round drum of rusted brown and patina metal bolted to a square deck frame, a ring of "
            "six stubby field emitters around a dished copper coil in its middle, thick cables, mismatched patch plates and three empty square "
            "sockets in its front for modules, dark and switched off")),
    "ship_module_cryo": dict(mod=SS, tex="RimUtinni/ShipShields/RUT_ShieldModule_Cryo", defs=["RUT_ShieldModule_Cryo"], kind="item", pile=2, group="jawa",
        what="a square metal plug-in core the size of a loaf, a brown salvaged casing with corner bolts around a pale frosted blue crystal coil, a row of brass contacts at one end"),
    "ship_module_particulate": dict(mod=SS, tex="RimUtinni/ShipShields/RUT_ShieldModule_Particulate", defs=["RUT_ShieldModule_Particulate"], kind="item", pile=2, group="jawa",
        what="a square metal plug-in core the size of a loaf, a brown salvaged casing with corner bolts around a fine sand-yellow metal mesh folded in tight pleats, a row of brass contacts at one end"),
    "ship_module_thermal": dict(mod=SS, tex="RimUtinni/ShipShields/RUT_ShieldModule_Thermal", defs=["RUT_ShieldModule_Thermal"], kind="item", pile=2, group="jawa",
        what="a square metal plug-in core the size of a loaf, a brown salvaged casing with corner bolts around stacked mirror-bright copper fins, a row of brass contacts at one end"),
    "urn_reading_station": dict(mod=AN, tex="RimUtinni/Antiquities/RUT_AntiquityReadingStation", defs=["RUT_AntiquityReadingStation"], kind="single", cells=(1, 1), group="jawa",
        what="an urn reading station: a low padded cradle on a sturdy base of patched brown salvage metal, an old clay urn covered with fine scratched signs lying on its side in the cradle, a small jointed arm with a round lens bent over it"),
    "dry_hood": dict(mod=UP, tex="RimUtinni/UtinniPatches/Apparel/RUT_DryHood", defs=["RUT_DryHood"], kind="worn", tint=True, group="jawa",
        what="a close-drawn hood of pale tan wicking cloth with a snug padded collar and a drawcord, a ribbed grey lining showing inside the face opening, empty"),
    "wicking_wrap": dict(mod=UP, tex="RimUtinni/UtinniPatches/Apparel/RUT_WickingWrap", defs=["RUT_WickingWrap"], kind="worn", tint=True, group="jawa",
        what="a loose garment of layered pale sand-coloured cloth bands wound about a torso shape and tied at the waist, long loose ends hanging, thin and airy, empty"),
    "sealed_suit": dict(mod=UP, tex="RimUtinni/UtinniPatches/Apparel/RUT_SealedSuit", defs=["RUT_SealedSuit"], kind="worn", tint=True, group="jawa",
        what="a full-body suit of dull ochre rubberized cloth laid out empty, cinched with straps at wrists, ankles and neck, a round neck ring, patched knees and a small brass breather valve on the chest"),
    "grave_ward": dict(mod=UP, tex="RimUtinni/UtinniPatches/Buildings/RUT_SentinelGraveWard", defs=["RUT_SentinelGraveWard"], kind="single", cells=(2, 2), group="jawa",
        what="a squat ancient monument half sunk in the ground: a wide blunt four-sided block of warm grey-brown stone-like alloy, its sloping faces covered with a deep regular pattern of interlocking angular grooves, sand packed into the lowest grooves, corners worn round, no writing"),
    "hutt_pit_shaft": dict(mod=UP, tex="RimUtinni/UtinniPatches/Buildings/RUT_HuttSlavePitShaft", defs=["RUT_HuttSlavePitShaft"], kind="single", cells=(3, 3), group="jawa",
        what="a Hutt dungeon shaft: a wide round well mouth with a low ring wall of heavy sand-coloured stone blocks bound with a dark bronze band, closed by a thick round grate of rusted bars over black depth, a winch frame with a chain and an empty iron hook at its back"),
    "armorers_forge": dict(mod=BA, tex="RimUtinni/BeskarArmorer/RUT_ArmorerForge", defs=["RUT_ArmorerForge"], kind="multi", cells=(3, 1), draw=(3.5, 1.5), group="jawa",
        what="the Armorer's forge of the Mandalorian covert: a long low bench of dark bronze-grey metal carrying a round deep forge well with a ring of small nozzles in its middle, an anvil block at its left end and a rack of tongs and hammers at its right end, cold and unlit", work=True),
    # ------------------------------------------------------------------ the food-keeping stations and what they make
    "stasis_locker_wreck": dict(mod=CS, tex="RimStarWars/ColdStorage/Buildings/RSW_AncientStasisLocker_Wrecked", defs=["RSW_AncientStasisLocker_Wrecked"], kind="multi", cells=(1, 1), draw=(1.25, 1.25), group="keeping", drop_colour=True,
        what="a wrecked waist-high ancient storage locker of pitted grey alloy, squarer and heavier than a fridge, its thick door hanging ajar on cracked seals, scorched coils showing in the dark inside, dust and rust streaks"),
    "sand_drying_box": dict(mod=CS, tex="RimStarWars/ColdStorage/Buildings/RSW_SandDryingBox", defs=["RSW_SandDryingBox"], kind="single", cells=(2, 2), group="keeping", square={"": (63 / 256, 189 / 256, 234 / 245)},
        what="a wide low open box of weathered boards full of pale hot sand, strips of meat and slices of fruit half buried in rows in the sand, a small wooden rake resting on one edge"),
    "resin_jar_shelf": dict(mod=CS, tex="RimStarWars/ColdStorage/Buildings/RSW_ResinSealingJarShelf", defs=["RSW_ResinSealingJarShelf"], kind="multi", cells=(2, 1), group="keeping",
        what="a long low shelf bench of scrap boards and metal brackets, lined with squat clay jars, several capped with glossy amber resin, a small pot of resin with a brush at one end"),
    "brine_crock": dict(mod=CS, tex="RimStarWars/ColdStorage/Buildings/RSW_BrineCrock", defs=["RSW_BrineCrock"], kind="multi", cells=(1, 1), group="keeping",
        what="a heavy waist-high glazed stoneware crock in dull brown and grey, closed with a wooden lid weighted by a flat stone, white salt crust around its rim, a ladle hung on its right side"),
    "resin_tap": dict(mod=CS, tex="RimStarWars/ColdStorage/Buildings/RSW_ResinTap", defs=["RSW_ResinTap"], kind="multi", cells=(1, 1), group="keeping", square={"east": (0.04, 0.48, 0.87, 0.55), "south": (21 / 256, 72 / 256, 176 / 210), "north": (21 / 256, 72 / 256, 179 / 208)},
        what="a small wooden stand holding a carved wooden spout that points forward over a clay cup half full of slow golden resin, amber drips dried down the spout"),
    "SealingResin": _food("RSW_SealingResin", "two or three rough lumps of hardened amber-gold tree resin, translucent at the edges, a little bark grit stuck in one", 1),
    "ResinSealedFruit": _food("RSW_ResinSealedFruit", "one small squat clay jar, its mouth sealed under a thick glossy cap of amber resin that dribbles down the neck, a red-orange fruit painted on its side as a simple dab"),
    "ResinSealedMeat": _food("RSW_ResinSealedMeat", "one small squat dark clay jar, its mouth sealed under a thick glossy cap of amber resin that dribbles down the neck, the end of a dried strip of red meat caught in the resin"),
    "ResinSealedSweet": _food("RSW_ResinSealedSweet", "one small squat pale clay jar, its mouth sealed under a thick glossy cap of amber resin that dribbles down the neck, a twist of cream cloth tied round it"),
    "AmberAgedFruit": _food("RSW_AmberAgedFruit", "one piece of fruit aged under resin until it is a deep translucent amber-orange, wrinkled and glistening"),
    "AmberAgedMeat": _food("RSW_AmberAgedMeat", "one thick strip of meat aged under resin until it is a deep translucent red-amber, glossy, with a fleck of golden resin on it"),
    "AmberAgedSweet": _food("RSW_AmberAgedSweet", "one square honey-coloured sweet aged under resin, translucent gold, soft rounded corners, glistening"),
    "FrostAgedMeat": _food("RSW_FrostAgedMeat", "one firm dark red slab of cold-cured meat, cut face marbled, a thin bloom of white frost along its rind"),
    "FrostCuringMeat": _food("RSW_FrostCuringMeat", "one slab of raw meat wrapped in salted white cloth and tied with cord, frost crystals on the cloth, the pink meat showing at one end"),
    "FrostAgedRoe": _food("RSW_FrostAgedRoe", "one small shallow clay dish heaped with firm bright orange fish roe, each grain clear and glossy"),
    "FrostCuringRoe": _food("RSW_FrostCuringRoe", "one small shallow clay dish of pale orange fish roe under a crust of white salt and frost"),
    "SandDriedFruit": _food("RSW_SandDriedFruit", "a small heap of shrivelled dried fruit slices, wrinkled, dark orange and brown, a few grains of sand on them", 1),
    "SandDriedFungus": _food("RSW_SandDriedFungus", "a small heap of pale curled dried fungus caps, cream and grey, a few grains of sand on them", 1),
    "SandDriedMeat": _food("RSW_SandDriedMeat", "a small heap of dark leathery strips of dried jerky, a few grains of sand on them", 1),
    "SaltCrustedFish": _food("RSW_SaltCrustedFish", "one whole fish packed in a thick white salt crust, the head and tail showing, the crust cracked in one place over cured flesh"),
    "SaltCrustedMeat": _food("RSW_SaltCrustedMeat", "one block of meat packed in a thick white salt crust, cracked open at one corner over dark red cured flesh"),
    "PickledEgg": _food("RSW_PickledEgg", "one short wide glass jar of whole pickled eggs in cloudy brine with a wooden stopper"),
    "PickledFish": _food("RSW_PickledFish", "one short wide glass jar of small silver pickled fish in cloudy brine with a wooden stopper"),
    "PickledMeat": _food("RSW_PickledMeat", "one short wide glass jar of chunks of pink-brown pickled meat in cloudy brine with a wooden stopper"),
    "PickledRoe": _food("RSW_PickledRoe", "one short wide glass jar of glossy orange pickled roe in cloudy brine with a wooden stopper"),
    "PickledVeg": _food("RSW_PickledVeg", "one short wide glass jar of green and yellow pickled vegetable pieces in cloudy brine with a wooden stopper"),
}

# ---------------------------------------------------------------------- the Armoury and Droidworks pictures that replace a donor's.
# These keep their path, so no def changes; the finished picture goes into the box that the shipped picture filled.
RED, BLUE, CYAN, GREEN, ORANGE = (255, 34, 24), (40, 130, 255), (30, 235, 240), (40, 235, 50), (255, 130, 20)
YELLOW, PURPLE, JADE, WHITE = (255, 222, 30), (235, 50, 245), (125, 240, 60), (225, 232, 240)
SHOTS = "Weapons/Projectiles"


def _own(tex, kind, what="", group="building", mod=AR, **more):
    return dict(mod=mod, tex=tex, defs=[], kind=kind, what=what, group=group, like=True, **more)


def _light(tex, shape, colour, **more):
    return _own(tex, "glow", group="weapon", shape=shape, colour=colour, **more)


for _fam, _shape, _cols in (
        ("blaster", "lance", dict(blue=BLUE, cyan=CYAN, green=GREEN, orange=ORANGE, purple=PURPLE, red=RED, yellow=YELLOW)),
        ("sniper", "lance", dict(blue=BLUE, orange=ORANGE, plasma=(255, 190, 50), red=RED, yellow=YELLOW)),
        ("heavyblaster", "bolt", dict(blue=BLUE, cyan=CYAN, orange=ORANGE, red=RED, yellow=YELLOW)),
        ("advheavyblaster", "bolt", dict(blue=BLUE, green=GREEN, orange=ORANGE, red=RED, yellow=YELLOW)),
        ("mstheavyblaster", "bolt", dict(blue=BLUE, orange=ORANGE, red=RED, yellow=YELLOW)),
        ("beam", "lance", dict(blue=BLUE, jade=JADE, orange=ORANGE, red=RED, yellow=YELLOW))):
    for _c, _rgb in _cols.items():
        TEXT[f"shot_{_fam}_{_c}"] = _light(f"{SHOTS}/{_fam}_{_c}", _shape, _rgb, beam=_fam == "beam")
for _n, _shape, _rgb, _more in (
        ("doubleblaster_red", "lance", RED, dict(double=True)), ("IonDisruptor", "bolt", (30, 240, 170), {}), ("gauss", "lance", (165, 215, 255), {}),
        ("metalbolt", "bolt", (255, 240, 190), {}), ("slug", "lance", (255, 240, 200), {}), ("nadd", "lance", (255, 150, 30), {}),
        ("plasma", "bolt", (255, 170, 40), {}), ("pulse", "ball", PURPLE, {}), ("pulse_yellow", "ball", (255, 225, 120), {}),
        ("setforSTUN", "ring", (30, 200, 250), {}), ("sonic", "ring", WHITE, dict(rings=4, thick=0.022)), ("sonic_heavy", "ring", WHITE, dict(rings=4, thick=0.018)),
        ("zap", "arc", (120, 130, 255), {}), ("zapbeam_blue", "arc", (70, 120, 255), dict(beam=True))):
    TEXT[f"shot_{_n}"] = _light(f"{SHOTS}/{_n}", _shape, _rgb, **_more)
for _n, _tex, _shape, _rgb in (
        ("blue_laser", "Things/Projectile/Blue_Laser", "lance", (60, 190, 245)), ("red_laser", "Things/Projectile/Red_Laser", "lance", RED),
        ("yellow_laser", "Things/Projectile/Yellow_Laser", "lance", (230, 235, 70)), ("red_cannon", "Things/Projectile/Red_Bullet_cannon", "bolt", RED),
        ("red_laser_thin", "Things/Red_Laser", "bolt", RED), ("op_turret_charge", "OPArchotechTurret/OPArchotechTurretCharge", "bolt", (190, 205, 50))):
    TEXT[f"shot_{_n}"] = _light(_tex, _shape, _rgb)

_UP = "pointing straight up"
TEXT.update({
    "shot_rocket_orange": _own(f"{SHOTS}/rocket_orange", "shot", f"a small slim grey rocket {_UP}, with a short bright orange flame trailing straight down from its tail", "weapon"),
    "shot_e60r": _own("Things/Projectile/E-60R_Missile", "shot", f"a dark grey rocket with a rust-red nose and small folded silver tail fins, {_UP}, with a short red flame trailing straight down from its tail", "weapon"),
    "shot_flechette": _own(f"{SHOTS}/flechette", "shot", f"a needle-thin steel dart {_UP}, its tail glowing hot orange and fading downward", "weapon"),
    "shot_needle": _own("Things/Projectile/Needle", "shot", f"one stout needle dart of very bright near-white steel {_UP}, a long thin spike about one fifteenth as wide as it is long, with a small flared tail, almost as tall as the picture", "weapon"),
    "shot_throwing_knife": _own(f"{SHOTS}/throwingknife", "shot", f"a plain steel throwing knife, blade {_UP}, dark wrapped grip below", "weapon"),
    "op_turret_base": _own("OPArchotechTurret/OPArchotechTurretBase", "shot", "the square base of an ancient alien gun mount seen from straight above: a chamfered block of dark green-black metal with a round socket in its middle, "
                           "raised corner blocks and fine worn gold-green channels between them", "weapon"),
    "op_turret_gun": _own("OPArchotechTurret/OPArchotechTurretGun", "shot", "the gun of an ancient alien turret seen from straight above, its barrel pointing to the right: a blunt dark green-black housing with a dull gold round core and a "
                          "forked two-pronged muzzle", "weapon"),
})
_G = "a palm-sized round thrown charge, a sphere of overlapping curved shell plates with one small round steel button on its left side, "
for _n, _what in (("frag", "olive brown metal, scuffed"), ("ion", "steel blue metal with a thin yellow wire coil over the seam"), ("plasma", "dark red metal with bright worn edges"),
                  ("poison", "dull green metal with a small red warning band"), ("sonic", "dark violet metal with a ring of fine grille slots"),
                  ("stun", "near-black metal with one thin red band"), ("thermaldet", "plain bare silver-grey metal, smooth and polished by handling")):
    TEXT[f"grenade_{_n}"] = _own(f"{SHOTS}/Grenades/grenade_{_n}", "shot", _G + _what, "weapon")
TEXT.update({
    "grenade_launcher_frag": _own(f"{SHOTS}/Grenades/grenade_flechettelauncher", "shot", _G + "olive brown metal, with a soft white haze of light close around it", "weapon", halo=True),
    "grenade_proton": _own(f"{SHOTS}/Grenades/grenade_mortarlauncher_proton", "shot", _G + "dark plum metal, wrapped in a ragged halo of hot pink light", "weapon"),
    "grenade_ecd": _own("Things/Projectile/ECD_Grenade_Thowable", "shot", "a palm-sized round thrown charge, an olive brass sphere with ribs from top to bottom, a flat band around its middle with three small yellow lights and a red "
                        "button at the top", "weapon"),
    "grenade_thermal_jds": _own("Things/Projectile/Thermal_Detonator_Thowable", "shot", "a thermal detonator, a palm-sized silver sphere with a flat band around its middle, a row of three small yellow lights on the band and a red "
                                "thumb switch at the top", "weapon"),
    "kolto_splash_a": _own("Filth/kolto/kolto_a", "shot", "one flat splash of thin clear teal healing gel on the ground seen from straight above, a ragged puddle with a few loose drops, partly see-through", "weapon", px=(256, 256)),
    "kolto_splash_b": _own("Filth/kolto/kolto_b", "shot", "one flat long smear of thin clear teal healing gel on the ground seen from straight above, broken in two parts with loose drops, partly see-through", "weapon", px=(256, 256)),
    "kolto_drop_a": _own("Projectiles/kolto/kolto_a", "shot", "a flying cluster of thin teal gel drops, partly see-through, seen in the air, five or six drops of different size", "weapon", px=(256, 256)),
    "kolto_drop_b": _own("Projectiles/kolto/kolto_b", "shot", "one flying stretched blob of thin teal gel breaking up into drops, partly see-through", "weapon", px=(256, 256)),
    "kolto_drop_c": _own("Projectiles/kolto/kolto_c", "shot", "a flying spray of fine teal gel droplets, partly see-through, thinning to one side", "weapon", px=(256, 256)),
})

# ------------------------------------------------------------------ buildings and what stands about in the world
_C = "Buildings/Crystal_Formations/colored"
_T = "Buildings/DecorativeTerminals"
_R, _P = "ResourceSys_Rhydonium", "ResourceSys_Plasma"
_ALIEN = "ancient natural kyber crystals growing from one rough grey rock foot, clear facets with depth inside"
TEXT.update({
    "crystal_large_cool": _own(f"{_C}/large_cool", "single", f"a tall cluster of five {_ALIEN}, deep blue at the tips running to sea green at the foot", cells=(4, 4)),
    "crystal_large_warm": _own(f"{_C}/large_warm", "single", f"a tall cluster of five {_ALIEN}, amber yellow at the tips running to deep crimson at the foot", cells=(4, 4)),
    "crystal_medium_cool": _own(f"{_C}/medium_cool", "single", f"a leaning pair of {_ALIEN}, violet at the tips running to deep blue at the foot", cells=(2, 2)),
    "crystal_medium_soft": _own(f"{_C}/medium_soft", "single", f"a leaning pair of {_ALIEN}, leaf green at the tips running to soft yellow at the foot", cells=(2, 2)),
    "crystal_medium_warm": _own(f"{_C}/medium_warm", "single", f"a leaning pair of {_ALIEN}, copper orange at the tips running to red at the foot", cells=(2, 2)),
    "crystal_stygium": _own(f"{_C}/medium_stygium", "single", "a leaning pair of ancient natural stygium crystals growing from one rough rock foot, smoky black glass with pale grey edges and light bending inside", cells=(2, 2)),
    "crystal_kyber_a": _own("Things/Building/CrystalFormation/KyberCrystalFormation", "single", f"a cluster of four {_ALIEN}, colourless and milky white", cells=(1.5, 1.5)),
    "crystal_kyber_b": _own("Things/Building/CrystalFormation/KyberCrystalFormation2", "single", f"one tall crystal with three small ones at its side, {_ALIEN}, colourless and milky white", cells=(1.5, 1.5)),
    "drugs_bench": _own("Buildings/Czerkatech_DrugsBench/Czerkatech_DrugsBench", "multi", "a long clean laboratory bench of pale brushed metal on a dark base, a rack of small coloured vials and two glass flasks at one end, a flat blue "
                        "screen and a covered centrifuge at the other", cells=(3, 1), draw=(3, 3), work=True),
    "console_tower": _own(f"{_T}/JKtowerconsole", "multi", "a tall upright dark grey computer cabinet, the height of a grown person and almost twice as tall as it is wide, with a slanted desk of keys at waist height, small green and red screens above it and a deep hood", cells=(1, 1), draw=(2, 2)),
    "screen_green": _own(f"{_T}/bigrebelscreen_green", "multi", "a large upright flat pane of green glass, clear enough to see through, showing thin pale tactical rings and lines, held in a heavy grey metal foot", cells=(2, 1), draw=(2, 2)),
    "console_standing": _own(f"{_T}/detentionconsole", "multi", "a waist-high grey metal pedestal that widens to a slanted control face with a dark panel of small red and blue keys", cells=(1, 1), draw=(2, 2)),
    "moisture_vaporator": _own("Buildings/MoistureVaporators/moisturevaporator_1", "single", "a tall slim moisture vaporator of the Tatooine farms: a banded pale metal mast on a round ribbed foot, four thin upright condenser rods "
                               "around it, a small vane at the top, sand-worn pale metal", cells=(3, 3)),
    "water_tank": _own("Buildings/MoistureVaporators/watertank", "single", "a stout upright pressed-metal water tank with ribbed bands, a round lid with a small bent vent pipe, pale sand-worn metal with rust at the seams", cells=(2, 2)),
    "gonk": _own("Buildings/gonk/gonk", "multi", "a GNK gonk power droid as in the attached photograph: a walking battery of stacked weathered grey-tan metal blocks, widest at a ledge round its middle, with a dull yellow stripe under that ledge, rows of bolts and a few knobs on the upper block, a small recessed panel high on the front with one red and one green lamp, no head and no arms, standing on two short thick black ribbed bellows legs with flat angular grey feet", cells=(1, 1), draw=(2, 2), tall=True, canon="design/RimStarWars/canon_references/droid_gnk/wookieepedia_canon_databank.png"),
    "ship_chunk_0": _own("Buildings/shipchunk_blank/shipchunk_blank_0", "single", "two torn curved plates of starship hull lying over a few snapped frame ribs", cells=(2, 2), tint=True),
    "ship_chunk_1": _own("Buildings/shipchunk_blank/shipchunk_blank_1", "single", "one large torn curved hull plate lying across a grid of bent frame ribs", cells=(2, 2), tint=True),
    "ship_chunk_2": _own("Buildings/shipchunk_blank/shipchunk_blank_2", "single", "a broken corner of starship hull, crossed frame ribs with one jagged plate still fixed on top", cells=(2, 2), tint=True),
    "slag_0": _own("raw_resources/slag_blank/slag_blank_0", "single", "two crumpled strips of scrap plate lying crossed", cells=(1, 1), tint=True),
    "slag_1": _own("raw_resources/slag_blank/slag_blank_1", "single", "one square buckled scrap plate with torn rivet edges", cells=(1, 1), tint=True),
    "slag_2": _own("raw_resources/slag_blank/slag_blank_2", "single", "a small torn scrap plate beside a long bent strip of metal", cells=(1, 1), tint=True),
    "holo_dancer_f": _own("recreation/holo_entertainment/dancerF", "multi", "a small round grey projector plate with a see-through cyan hologram of a slender Twi'lek dancer in a long wrapped gown above it, two long smooth head-tails of one plain even tone from root to tip, thin scan lines", cells=(1, 1), draw=(2.5, 2.5), lit=True, tall=True),
    "holo_dancer_m": _own("recreation/holo_entertainment/dancerM", "multi", "a small round grey projector plate with a see-through cyan hologram of a broad-shouldered Twi'lek dancer in a sleeved coat floating above it with his feet close together inside the light of the plate, the plate as wide as his shoulders, two long smooth head-tails of one plain even tone from root to tip, thin scan lines", cells=(1, 1), draw=(2.5, 2.5), lit=True, tall=True),
    "holo_bith": _own("recreation/holo_entertainment/holo_bith", "multi", "a small round grey projector plate with a see-through cyan hologram of a Bith musician above it, a tall bald domed head with one clear furrow running down the middle of its crown and a soft lobe at each side of it, large round eyes, playing a straight pipe, thin scan lines", cells=(1, 1), draw=(2.5, 2.5), lit=True, tall=True),
    "nalargon": _own("recreation/instruments/Nalargon", "single", "a nalargon, a ring-shaped keyboard instrument the size of a cart: a round console with keys along its inner rim, orange trim and a thick curved horn pipe rising at its back", cells=(3, 3)),
    "bandfill": _own("recreation/instruments/bandfill", "single", "a bandfill, an upright horn instrument: a brown lacquered body with one small silver horn bell and short pipes, on a slim metal stand", cells=(1.5, 1.5)),
    "ommni_box": _own("recreation/instruments/ommnibox", "single", "an ommni box, an instrument played standing: a grey box with a sloped front, a round gauge and a ribbed bellows, on a post with a round pedal plate", cells=(1.5, 1.5)),
    "slitherhorn": _own("recreation/instruments/slitherhorn", "single", "a slitherhorn, a long straight dark metal wind instrument with silver bands and finger keys, standing upright", cells=(1, 1)),
    "pazaak_table": _own("recreation/pazaaktable", "multi", "a low oblong card table, half as long again as it is wide, with a grey metal rim and a flat pale blue glass top, two hands of small coloured playing cards laid out in rows at its two long sides", cells=(3, 2), draw=(3, 3)),
    "banner_cult": _own("Furniture/Sovereign_ImperialDecor/Banner/BannerCult", "single", "a long narrow pale cloth wall banner, twice as long as it is wide, hung from a dark metal bar, pointed at its lower end, woven with a faint sign of one open eye with three long straight rays below it", cells=(2.5, 2.5), tint=True),
    "banner_forge": _own("Furniture/Sovereign_ImperialDecor/Banner/BannerForge", "single", "a long narrow pale cloth wall banner, twice as long as it is wide, hung from a dark metal bar, pointed at its lower end, woven with a faint sign of a winged hammer", cells=(2.5, 2.5), tint=True),
    "banner_star": _own("Furniture/Sovereign_ImperialDecor/Banner/BannerStar", "single", "a long narrow pale cloth wall banner, twice as long as it is wide, hung from a dark metal bar, pointed at its lower end, woven with a faint sign of a tall eight-pointed star", cells=(2.5, 2.5), tint=True),
    "carpet_cult": _own("Furniture/Sovereign_ImperialDecor/Carpet/CarpetCult", "flat", "a tall rectangular pale carpet with a thin border, woven with one large faint sign of one open eye with three long straight rays below it", cells=(4, 4), tint=True),
    "carpet_forge": _own("Furniture/Sovereign_ImperialDecor/Carpet/CarpetForge", "flat", "a tall rectangular pale carpet with two long side stripes, woven with one large faint sign of a winged hammer", cells=(4, 4), tint=True),
    "carpet_star": _own("Furniture/Sovereign_ImperialDecor/Carpet/CarpetStar", "flat", "a tall rectangular pale carpet with small corner ornaments, woven with one large faint tall eight-pointed star", cells=(4, 4), tint=True),
    "lamp_post": _own("Furniture/Sovereign_ImperialDecor/Light/LightPost", "single", "a tall Imperial street lamp: a slim dark post on a heavy foot, a hexagonal hub at its top with two swept-back angular lamp panels like wings", cells=(2.5, 2.5), tint=True),
    "throne": _own("Furniture/Sovereign_ImperialDecor/Palp", "multi", "a high-backed Imperial throne facing the viewer: a round-backed shell of black polished metal around a deep plain seat, on a low round foot", cells=(3, 3), facings=("south",)),
    "kolto_tank": _own("ResourceSys_Kolto/KoltoTank_Round_south", "tank", "an upright round healing tank big enough for a person: a heavy round grey metal foot with a small control panel at its front, a wide clear empty glass cylinder, a round metal cap with a "
                       "lamp ring on top", cells=(3, 3)),
    "kolto_tank_floor": _own("ResourceSys_Kolto/KoltoTank_Round_south_floor", "single", "a plain round steel floor plate with a ring of drain slots, wet and faintly teal", cells=(3, 3)),
    "ammo_bank": _own(f"{_P}/AmmoBank", "single", "a waist-high dark steel dispenser cabinet with a rounded top, a brass intake, one amber glass strip across its front, a dial and a slotted drawer below", cells=(1, 1)),
    "shield_bank": _own(f"{_P}/ShieldBank", "single", "a waist-high pale and dark steel charging cabinet with sloped shoulders, one oval green glass window, a dial and a panel of green sockets below", cells=(1, 1)),
    "plasma_catalyst": _own(f"{_P}/Plasma_Catalyst", "single", "a wide low eight-sided grey metal reactor, sloping vented sides, an eight-sided window of magenta glass in the middle of its top", cells=(4, 4)),
    "plasma_furnace": _own(f"{_P}/Plasma_Furnace", "single", "a wide horizontal drum furnace, a thick glass barrel with violet plasma threads inside, held between two copper-banded grey metal ends, a short vent on top", cells=(3, 3)),
    "tibanna_hopper_in": _own(f"{_P}/TibannaHopper_In", "single", "an eight-sided open metal funnel basin of pale grey plate, sloping dark inside with a drain hole, a small blue display on its front edge", cells=(1, 1)),
    "tibanna_hopper_out": _own(f"{_P}/TibannaHopper_Out", "single", "an eight-sided open metal funnel basin of pale grey plate, sloping dark inside with a drain hole, a small red display on its front edge", cells=(1, 1)),
    "rhydonium_hopper_in": _own(f"{_R}/RhydoniumHopper_In", "single", "an eight-sided open metal funnel basin of dark red plate, sloping dark inside with a drain hole, a small blue display on its front edge", cells=(1, 1)),
    "rhydonium_hopper_out": _own(f"{_R}/RhydoniumHopper_Out", "single", "an eight-sided open metal funnel basin of dark red plate, sloping dark inside with a drain hole, a small red-orange display on its front edge", cells=(1, 1)),
    "tibanna_tank": _own(f"{_P}/Tibanna_Tank", "single", "a tall eight-sided armoured gas tank of pale grey plate on a round foot, one narrow upright gauge window of yellow gas in its front", cells=(3.5, 3.5)),
    "rhydonium_tank": _own(f"{_R}/Rhydonium_Tank", "single", "a tall eight-sided armoured fuel tank of dark red plate with a grey cap on a round foot, one narrow upright gauge window of silver-white fuel in its front", cells=(3.5, 3.5)),
    "tibanna_valve": _own(f"{_P}/TibannaValve", "shot", "a four-way pipe crossing seen from straight above, pale grey pipe with yellow stripes and a round black hand wheel in its middle", cells=(1, 1)),
    "rhydonium_valve": _own(f"{_R}/RhydoniumValve", "shot", "a four-way pipe crossing seen from straight above, dark red pipe with silver stripes and a round black hand wheel in its middle", cells=(1, 1)),
    "fuel_drum": _own(f"{_R}/NewRhydoniumReactor/Fuel", "multi", "a stout upright armoured fuel drum of dark red metal with a grey band around its middle, clamps at its rim and a round grey lid", cells=(1, 1), draw=(3, 3)),
    "reactor_medium": _own(f"{_R}/NewRhydoniumReactor/NewRhydoniumReactor", "multi", "a large squat machine block with cut corners in weathered brown-grey metal, nine short orange-capped fuel rods standing in three rows on its top, grilles, dials "
                           "and a teal service hatch on its sides", cells=(3, 3), draw=(4, 4)),
    "reactor_small": _own(f"{_R}/RhydoniumReactor_small", "single", "a squat eight-sided white-plated reactor with a recessed grey hatch on top and three narrow upright red glass windows around its front", cells=(3, 3)),
    "fuel_refinery": _own(f"{_R}/Fuel_Refinery/FuelRefinery", "multi", "a compact fuel refinery: two huge eight-sided grey metal processing towers with round hatches on top, joined by thick black hoses, three small pressure tanks with red gauge glasses beside "
                          "them on one deck", cells=(7, 7), draw=(8, 8), work=True),
    "eweb_display": _own("Things/Building/Security/eWeb/eWeb_Display", "shot", "a heavy repeating blaster cannon on its folded tripod seen from straight above, the long ribbed barrel pointing straight up, dark gunmetal", cells=(2, 2)),
    "eweb_tripod": _own("Things/Building/Security/eWeb/eWeb_Tripod", "shot", "an empty heavy gun tripod seen from straight above, three spread dark steel legs with flat feet and a small round pivot head in the middle", cells=(2, 2)),
    "eweb_ammo": _own("UI/eWebAmmoCan", "item", "a dark olive metal ammunition can with a hinged lid, a folding handle and a side latch, scuffed paint", pile=1),
    "freighter_dynamic": _own("Gravships/Dynamic/Dynamic", "shot", "a bulky old round-bodied light space freighter seen from straight above, nose pointing up: a broad half-disc hull of many plates, two square cargo prongs and a long "
                              "offset cockpit spine at the front, engines along the round rear edge", cells=(32, 32), tint=True),
    "freighter_kt400": _own("Gravships/KT400/KT400", "shot", "a lean military light space freighter seen from straight above, nose pointing up: a long central spine with a narrow cockpit, two swept shoulder wings with forward gun pods and two "
                            "tail fins, engines at the rear", cells=(32, 32), tint=True),
    "secret_locker": _own("Things/Pawn/Animal/Iguana/Dessicated_Iguana", "shot", "the bare dry skeleton of a small long-tailed lizard lying on its belly seen from its side, skull to the right, curved ribs, long thin tail", cells=(1, 1), suffix="_east"),
    "charge_dock": _own("OuterRim/Building/DroidBay/DroidBay", "multi", "a droid charging bay: a deep upright booth of pale grey and tan metal with a rounded floor plate in front, two rust-red padded clamps inside and a cable arm, open to the front", mod=DW, cells=(1, 2), draw=(1, 2), px=(256, 512)),
    "charge_plate": _own("OuterRim/Building/DroidChargePlatform", "single", "a round low charging plate set on the floor: a ring of dark grey metal, a dull brass contact disc in its middle and a row of small unlit lamps along the front rim", mod=DW, cells=(1, 1)),
    "reassembly_harness": _own("OuterRim/Building/DroidBay/DroidAssembly_HK47", "multi", "a droid rebuilding rig: an open steel frame with a padded cradle, chain hoists and jointed clamp arms, holding an unfinished rust-brown droid torso with no head, "
                               "loose limbs hung on hooks at the sides", mod=DW, cells=(3, 3), draw=(3, 3), work=True),
})
TEXT["ysalamir_bones"] = TEXT.pop("secret_locker")

# ------------------------------------------------------------------ materials: `part` rows are drawn and installed nowhere;
# `made` rows are put together from them by fixture_made.py (`make` names the function, `files` what it writes)
_W, _F, _D = "Buildings/Walls", "Buildings/Floors", "Buildings/Doors"


def _part(what, look, **more):
    return dict(mod=AR, tex="", defs=[], kind="part", what=what, look=look, group="part", **more)


def _made(make, parts, files, mod=AR, **more):
    return dict(mod=mod, tex=files[0], defs=[], kind="made", make=make, parts=parts, files=files, group="made", what="", **more)


for _n, _tex, _top, _face, _icons in (
        ("hull", "CrustySandcrawlerHull", "plain big rusted hull plates with thin seams, pitted by sand", "overlapping horizontal plates of a sandcrawler's outer hull, crusted, pitted and streaked, a few rivets", {"": (95, 70, 50)}),
        ("crawler_inside", "SandcrawlerInteriorWallB", "plain dull metal plates with thin seams, scuffed", "the inner wall of a sandcrawler: ribbed metal panels, two thin pipes running level along the top, a grille here and there", {"": (100, 100, 95)}),
        ("stucco", "TatooineStuccoWallA", "smooth hand-spread desert stucco, faint trowel marks", "smooth hand-spread desert stucco, soft uneven swells, a rounded sand-worn foot", {"": (225, 215, 205)}),
        ("stucco_banded", "TatooineStuccoWallB", "smooth hand-spread desert stucco, faint trowel marks", "hand-spread desert stucco with one level band of small pressed vertical notches along its middle", {"": (160, 155, 135)}),
        ("doomgiver", "DoomgiverWallA", "plain smooth military metal plates with thin seams", "clean Imperial ship wall panels: tall smooth plates, narrow level slots, one small recessed control plate", {"": (100, 100, 105)}),
        ("dreadnaught", "DreadnaughtWallA", "plain smooth military metal plates with thin seams", "old warship wall panels: two level stepped ledges under a row of tall narrow plates", {"": (140, 65, 65)}),
        ("cantina", "NarShaddaaCantinaWallA", "plain worn poured concrete with thin joints", "a worn city wall of poured concrete slabs with a few level grooves and one small metal vent", {"": (105, 110, 105)})):
    TEXT[f"part_{_n}_top"] = _part(_top, "ground", tint=True)
    TEXT[f"part_{_n}_face"] = _part(_face, "strip", tint=True)
    _more = {"doomgiver": [f"{_W}/ImpBaseWallA_icon.png"], "stucco": [f"{_W}/TatooineStuccoWallC_icon.png"]}.get(_n, [])
    TEXT[f"wall_{_n}"] = _made("wall", [f"part_{_n}_top", f"part_{_n}_face"], [f"{_W}/{_tex}.png", f"{_W}/{_tex}_icon.png", *_more],
                              colours=[_icons[""], *{"doomgiver": [(75, 75, 80)], "stucco": [(175, 110, 15)]}.get(_n, [])])
TEXT.update({
    "part_junk": _part("tightly packed scrap: crushed panels, gears, pipe ends and wire pressed together, rust brown and dark grey", "ground"),
    "part_compacted_metal": _part("solid blocks of crushed bare scrap metal pressed flat together, folded edges and dents, pale and mid grey", "ground", tint=True),
    "wall_junk": _made("rough", ["part_junk"], ["raw_resources/junk.png"]),
    "wall_compacted_metal": _made("rough", ["part_compacted_metal"], ["raw_resources/compacted_metal.png"]),
    "part_tibanna_pipe": _part("one straight round pale grey metal pipe with a thin yellow stripe along its middle, seen from straight above", "strip"),
    "part_rhydonium_pipe": _part("one straight round dark red metal pipe with a thin silver stripe along its middle, seen from straight above", "strip"),
    "part_tibanna_joint": _part("one round pale grey metal pipe coupling with a flat bolted lid, seen from straight above, a plain disc", "object"),
    "part_rhydonium_joint": _part("one round dark red metal pipe coupling with a flat dark grey bolted lid, seen from straight above, a plain disc", "object"),
    "part_crowbar": _part("a worn steel crowbar lying on the diagonal", "object"),
    "pipes_tibanna": _made("pipes", ["part_tibanna_pipe", "part_tibanna_joint", "part_crowbar"], [
        f"{_P}/TibannaPipes_Atlas.png", f"{_P}/TibannaPipes_MenuIcon.png", f"{_P}/BuriedTibannaPipes_MenuIcon.png", f"{_P}/TibannaPipes_Deconstruct.png", "Buildings/KotORPipes_Blueprint_Atlas.png"]),
    "pipes_rhydonium": _made("pipes", ["part_rhydonium_pipe", "part_rhydonium_joint", "part_crowbar"], [
        f"{_R}/RhydoniumPipes_Atlas.png", f"{_R}/RhydoniumPipes_MenuIcon.png", f"{_R}/BuriedRhydoniumPipes_MenuIcon.png", f"{_R}/RhydoniumPipes_Deconstruct.png"]),
    "part_door_narshaddaa": _part("one leaf of a heavy worn sliding door seen straight on: three wide level panels, the middle one cut by a slanting brace, scratched metal", "full", tint=True),
    "part_door_vjun": _part("one leaf of a heavy military sliding door seen straight on: a big stepped armour plate over a smooth back plate, a tall narrow window slot near its left edge", "full", tint=True),
    "door_frame_south": _own(f"{_D}/DoubleDoorFrame_Square", "shot", "an empty doorway frame of heavy dark grey metal seen from its front, a wide straight lintel beam across the top and two square posts hanging from its ends, open below", suffix="_south", span="ends"),
    "door_frame_east": _own(f"{_D}/DoubleDoorFrame_Square", "shot", "a heavy dark grey metal beam with a square cap at each end, seen from straight above, running straight from the top to the bottom, narrow", suffix="_east", span="all"),
    "door_narshaddaa": _made("door", ["part_door_narshaddaa", "door_frame_south"], [f"{_D}/NarShaddaaDoorDouble.png", f"{_D}/NarShaddaaDoorDouble_icon_south.png", f"{_D}/NarShaddaaDoorDoubleColorable_icon_south.png"],
                             colours=[(65, 65, 80), (225, 110, 30)]),
    "door_vjun": _made("door", ["part_door_vjun", "door_frame_south"], [f"{_D}/VjunDoorDouble.png", f"{_D}/VjunDoorDouble_icon_south.png"], colours=[(175, 175, 170)]),
    "part_floor_doomgiver": _part("smooth square metal deck plates in a plain grid, a small round fixing at each corner and short thin slots between them", "ground", tint=True),
    "part_floor_dreadnaught": _part("metal deck of rectangular plates of three sizes laid like a brick pattern, each a slightly different grey", "ground", tint=True),
    "part_floor_hangar": _part("dark hangar deck of long rectangular plates laid like bricks, thin pale worn joints, faint scuffs", "ground"),
    "part_floor_metal": _part("an old worn metal deck of large flat plates with small raised square hatches and shallow dents", "ground", tint=True),
    "part_floor_divoted": _part("metal deck pressed all over with tiny even round dimples", "ground", tint=True),
    "part_floor_grate": _part("a floor grate of thin crossed metal bars, square mesh with a diagonal bar in each square, dark below", "ground", tint=True),
    "floor_doomgiver": _made("floor_pair", ["part_floor_doomgiver"], [f"{_F}/DoomgiverTile_H.png", f"{_F}/DoomgiverTile_V.png"]),
    "floor_dreadnaught": _made("floor_pair", ["part_floor_dreadnaught"], [f"{_F}/DreadnaughtCabinTile_H.png", f"{_F}/DreadnaughtCabinTile_V.png"]),
    "floor_hangar": _made("floor_pair", ["part_floor_hangar"], [f"{_F}/ImpHangarTileSmaller_H.png", f"{_F}/ImpHangarTileSmaller_V.png"]),
    "floor_metal": _made("floor_soft", ["part_floor_metal"], [f"{_F}/FoorMetal2.png", f"{_F}/FoorMetal2_LowContrast.png"], plates=True),
    "floor_divoted": _made("floor_soft", ["part_floor_divoted"], [f"{_F}/DivotedTile.png"]),
    "floor_grate": _made("floor_soft", ["part_floor_grate"], [f"{_F}/XGrate.png"]),
    "floor_hutt": _own(f"{_F}/HuttOfficeTile", "ground", "plain square dull olive green stone tiles in a grid with thin paler joints, slightly worn"),
    "ground_trash": _own("BiomeTerrain/trash", "ground", "dry brown soil thickly littered with small old trash: crushed cans, scraps of plate, wire, rags, shards, all half buried"),
    "ground_trash_polluted": _own("BiomeTerrain/trash_polluted", "ground", "wet dark sickly yellow-green sediment thickly littered with small rotted trash, scraps of plate, wire and shards, oily patches"),
    "floor_panels": _made("panels", ["part_floor_doomgiver", "part_floor_dreadnaught", "part_floor_hangar"], [f"{_F}/SecretFloorPanels/{n}.png" for n in (
        "DoomgiverTile", "DreadnaughtCabinTile_black", "DreadnaughtCabinTile_blue", "ImpHangarTile")], colours=[(45, 45, 50), (50, 50, 50), (65, 65, 80), None]),
    "part_medal": _part("one Imperial officer's medal, a plain round brass star badge hanging from a short pale grey ribbon", "object"),
    "part_hood": _part("a dark grey hooded cloak seen from the front, empty and in shadow", "object"),
    "icons_command": _made("medals", ["part_medal"], [f"UI/CommandTier{n}.png" for n in ("_I", "_II", "_III", "_IV", "_V", "Off")]),
    "icon_stealth_off": _made("struck", ["part_hood"], ["UI/KotOR_Icon_Stealth_off.png"]),
    "icons_shots": _made("shot_icons", ["shot_blaster_red", "shot_heavyblaster_red", "shot_setforSTUN"], [f"UI/{n}.png" for n in (
        "Improved_Rapid_Shot", "Master_Rapid_Shot", "Spread_Shot", "Power_Blast", "Bowcaster_Power_Blast", "ship_movement_waypoint")]),
    "icon_sniper": _own("UI/Sniper_Shot", "icon", "a plain round red gun sight: one thick ring with a thin cross through it", px=(128, 128)),
    "icon_sniper_improved": _own("UI/Improved_Sniper_Shot", "icon", "a round red gun sight: two rings, one inside the other, with a thin cross through them", px=(128, 128)),
    "icon_sniper_master": _own("UI/Master_Sniper_Shot", "icon", "a round red gun sight: three rings, one inside the other, a thin cross through them and a bright red dot in the middle", px=(128, 128)),
    "icon_heal": _own("UI/medicbelt_heal_icon", "icon", "a small hand-held healing injector with a clear blue vial and a round red medical badge beside it", px=(256, 256)),
    "icon_tibanna_extract": _own(f"{_P}/Tibanna_ExtractIcon", "icon", "a small metal gas canister with a yellow glass window, and in front of it one bold pale blue arrow pointing down", px=(256, 256)),
    "icon_rhydonium_extract": _own(f"{_R}/Rhydonium_ExtractIcon", "icon", "a small dark red metal fuel canister with a silver glass window, and in front of it one bold pale blue arrow pointing down", px=(256, 256)),
})

# ------------------------------------------------------------------ what is drawn over a person's head: one row for each side
_H = "SWApparel/CharacterOutfits"
_NOBODY = ", alone, with no head and no face, only the thing itself"
for _n, _tex, _sides in (
        ("dock_small", "Items/Bionics/Dock1", dict(north="a small round steel skull port with a ring of tiny sockets, seen flat from behind")),
        ("dock_medium", "Items/Bionics/Dock2", dict(north="a small wide steel implant plate with three sockets in a row, seen flat from behind", east="a small wedge-shaped steel implant plate with one socket, seen from its side")),
        ("dock_large", "Items/Bionics/Lobot", dict(
            north="the same dark blue-grey metal head computer as in the attached picture, seen from straight behind: one wide solid closed band, flat towards the viewer, about three times as wide as tall, a long pale key panel with four tiny copper lamps in its middle, its rounded ends bending forward; no studs, no strap, no opening",
            east="a dark blue-grey metal box as worn over an ear, a pale key panel and two tiny red lamps on it, seen from the side",
            south="the same dark blue-grey metal head computer as in the attached picture, seen from straight in front: only the front edges of its two ear boxes show, two slim upright rounded pads standing far apart, one at the left and one at the right, each with one pale key strip and one tiny red lamp, and nothing between them")),
        ("malak_jaw", f"{_H}/Immortalus_SithLords/Malak/denture", dict(
            south="a heavy smooth steel lower jaw prosthesis seen from the front, a wide U shape with two tall side arms, open at the top",
            east="the same steel jaw brace as in the attached picture, turned a quarter so that its chin points to the right: one long low smooth solid shell plate that runs from the chin at the right to the nape at the left, and one broad upright arm that rises from the middle of its length, at the ear, so that as much of the plate lies behind the arm as before it; plain metal, with no teeth, no bone and no hinge",
            north="the same steel jaw brace as in the attached picture, seen from straight behind: one wide smooth solid plate that covers the whole nape from side to side, about twice as wide as tall, with a short arm rising at each end; its inside is not seen, no ring, no collar")),
        ("traya_hair", f"{_H}/Immortalus_SithLords/Traya/Hair/Traya", dict(
            south="an old woman's long white hair in two thick braids banded with dark cloth, hanging at the left and the right of an empty face opening, a dark wine-red banded hood cap above",
            east="the same dark wine-red banded hood cap and white hair as in the attached picture, turned a quarter so that the empty face opening is at the right: the hood with the same brown metal-studded bands covers the whole crown and the whole back of the head down to the nape like a close helmet, long white hair falls from under its back edge, and one banded braid hangs before the ear",
            north="the same dark wine-red banded hood cap and white hair as in the attached picture, seen from straight behind: the hood, with the same brown bands, is as broad as the mass of hair under it and covers the whole back of the head from the crown to the nape, and long loose white hair hangs straight down from under its lower edge")),
        ("juhani_hair", f"{_H}/Juhani/ponytail", dict(
            south="the short top of a tied black ponytail with a brass ring, seen from the front, a small black dome of hair", east="the same tied black hair as in the attached picture, seen from its side: a small mound of black hair drawn up to a knot that stands upright, held by a brass ring lying level on top of the mound, and from the ring a long black ponytail that arches back and falls to the left, grey tips",
            north="a long tied black ponytail with a brass ring at its root, hanging straight down, grey tips"))):
    for _f, _what in _sides.items():
        TEXT[f"head_{_n}_{_f}"] = _own(_tex, "shot", _what + _NOBODY, "head", suffix=f"_{_f}")
for _k, _after in dict(dock_large_north="dock_large_east", dock_large_south="dock_large_east", malak_jaw_east="malak_jaw_south", malak_jaw_north="malak_jaw_south", traya_hair_east="traya_hair_south", traya_hair_north="traya_hair_south", juhani_hair_east="juhani_hair_south").items():
    TEXT[f"head_{_k}"].update(after=f"head_{_after}", **({} if "juhani" in _k else dict(span="all")))
for _k in ("malak_jaw_south", "traya_hair_south", "traya_hair_east", "traya_hair_north"):
    TEXT[f"head_{_k}"]["span"] = "all"
for _k in ("south", "east", "north"):
    TEXT[f"head_traya_hair_{_k}"]["broad"] = 1.14       # the shipped hood carried its own black outline; ours has to cover the skull's
TEXT["head_juhani_hair_east"]["box"] = (62 / 256, 22 / 256, 144 / 256, 108 / 256)       # its mound sits on the crown, as from the front
TEXT["head_malak_jaw_east"]["box"] = (0.3027, 0.4419, 0.6818, 0.6934)       # its upper edge stays below the eye
# from the side the brace covers the nape as high as from behind, and the tail hangs to the nape as from behind
TEXT["head_malak_jaw_east"]["mend"] = dict(how="raised_nape", back=155, arm=240, top=250, low=297, fold=329, foot=355)
TEXT["head_juhani_hair_east"]["mend"] = dict(how="hanging_tail", part=(1, (48 / 512, 138 / 512, 232 / 512, 331 / 512)), turn=20, size=1.22, root=(199, 150), at=(206, 100))
# Darth Malak's painted skull: two bands from the brows over the crown, one mark at the nape. Flat paint in an exact place: made by code
TEXT["head_malak_tattoo"] = _made("skull_paint", [], [f"{_H}/Immortalus_SithLords/Malak/Face_Malak_{_f}.png" for _f in ("south", "east", "north")])

# ------------------------------------------------------------------ things of ours that still show a picture of the game
_BARS = "a short stack of three rough-cast metal ingots with bevelled sides, "
for _n, _pile, _what in (
        ("Doonium", 3, _BARS + "thick and heavy, of doonium: dull olive bronze with a slightly rough grain and a few casting pits"),
        ("DooniumOre", 3, "a few heavy broken lumps of dull brown-olive rock with dense dark bronze metal showing in the breaks, raw doonium ore"),
        ("Duranium", 3, _BARS + "of duranium: very dark gunmetal grey with a faint blue-black sheen, crisp edges"),
        ("Durasteel", 3, _BARS + "of durasteel: mid grey-green steel with a brushed face and sharp square edges, broader and flatter than the others"),
        ("Phrik", 3, _BARS + "of phrik: cool pale silver grey with a soft polished sheen, slender"),
        ("Phrikite", 3, "a few angular lumps of dull pale grey ore with a faint pearly lustre on the broken faces, raw phrikite"),
        ("Zersium", 3, "a few dense angular lumps of dull grey-green mineral ore with flat cleaved faces, raw zersium"),
        ("Coaxium", 1, "a frosted metal carrying frame that holds three sealed glass vials of blue-white shining fuel, thick caps with small gauges, frost on the metal")):
    TEXT[f"metal_{_n.lower()}"] = dict(mod=AR, tex=f"RimStarWars/Armoury/Resources/RSW_{_n}", defs=[f"RSW_{_n}"], kind="item", what=_what, pile=_pile, group="metal")
TEXT["mindstone_head"] = dict(mod=DW, tex="RimStarWars/Droidworks/RSW_DW_Head_Mindstone", defs=["RSW_DW_Head_Mindstone"], kind="item", group="metal", what=(
    "an old droid's head casing of scuffed brown-grey metal lying on its neck ring, its faceplate opened, and where the works should be a rough fist-sized "
    "stone of dark violet crystal held by hand-bent copper claws, a very faint inner light in it"))
TEXT["sith_holocron"] = dict(mod=SL, tex="RimStarWars/SithLine/RSW_SithHolocron", defs=["RSW_SithHolocron"], kind="item", group="metal", what=(
    "a Sith holocron: a small four-sided pyramid of black crystal in thin dark bronze edge frames, angular engraved lines on its faces with a dim deep red light inside them"))
TEXT["anzati_casket"] = dict(mod=SL, tex="RimStarWars/SithLine/RSW_AnzatiDeathrestCasket", defs=["RSW_AnzatiDeathrestCasket"], kind="multi", cells=(1, 2), draw=(1.3, 2.3), group="metal", what=(
    "an Anzati deathrest casket: a long closed one-person med-casket of dark plum-black lacquered metal with worn brass edging, a curved lid with one narrow dark "
    "smoked window over the face end, thin tubes along its side to a small brass connector at the foot end"))
TEXT["anzati_casket"]["square"] = {"south": (0.10, 0.93, 162 / 187), "north": (0.10, 0.93, 159 / 182)}
TEXT["eweb_tripod"].update(px=(512, 512), box=(0.125, 0.072, 0.875, 0.822))       # one and a half cells, its pivot in the middle, where the gun turns


def _both(*shapes):
    """Outlines on the left side of a ship, and the same on the right."""
    return [*shapes, *([(100 - x, y) for x, y in s] for s in shapes)]


# Which plates of a freighter take the ship's second colour, and what takes none: outlines on the fitted picture, in hundredths
TEXT["freighter_dynamic"]["mask"] = dict(
    second=[[(26.3, 37.5), (15.5, 44.3), (11.5, 45.6), (10.6, 55.2), (22, 49.5), (26.3, 47)], [(67.4, 38), (82.5, 45.2), (87.6, 46), (89.2, 55.4), (75, 48.8), (67.4, 43.6)],
            [(36, 26.6), (44.8, 26.6), (44.8, 32.6), (42.4, 32.8), (41.8, 33.8), (36, 33.8)], [(55.6, 26.6), (67, 26.6), (67, 33.8), (58, 33.8), (57.2, 32.8), (55.6, 32.6)],
            [(28.3, 30), (34.6, 30), (34.6, 43.7), (26.6, 43.7), (26.6, 33.6)]],
    bare=[[(29.6, 12), (33.2, 12), (35.7, 17), (35.4, 21.2), (33.8, 20), (28.8, 20), (27.2, 21), (26.6, 17.4)], [(23, 79.8), (30.6, 80.8), (29.6, 85), (23.4, 84)],
          [(32.8, 84.8), (41.6, 85.4), (40.6, 89.6), (33.4, 89)], [(45, 84), (55, 84), (54, 90.6), (46, 90.6)], [(58.4, 85.4), (66.8, 84.8), (66.2, 89), (59, 89.6)],
          [(69.2, 80.8), (77, 79.8), (76.4, 84), (70.2, 85)]])
TEXT["freighter_kt400"]["mask"] = dict(
    second=[[(48.6, 15), (51.4, 15), (52.2, 21.5), (47.8, 21.5)], [(47.6, 32), (52.4, 32), (53, 41.5), (47, 41.5)], [(47.2, 52.4), (52.8, 52.4), (54.3, 54), (54.3, 64.6), (53.4, 65.6), (46.6, 65.6), (45.7, 64.6), (45.7, 54)],
            *_both([(16, 62), (24, 55.3), (24, 66), (16, 68.4)], [(34.6, 43.6), (39.2, 43.6), (39.4, 49.6), (37.8, 50.9), (35.6, 50.9), (34.3, 49)])],
    bare=[[(48.4, 21.8), (51.6, 21.8), (53.2, 26.6), (52.2, 29.4), (47.8, 29.4), (46.8, 26.6)], *_both([(41.8, 54), (44.7, 52.4), (44.7, 58.4), (41.8, 59)], [(42.2, 75.2), (49.4, 75.2), (49.4, 81), (43, 81)])])
# As long as the old ship, 30 cells: it lies over the ship that the player built. Its plates above were read at 72.5 % of that size.
TEXT["freighter_kt400"].update(box=(0.03, 0.03, 0.97, 0.97), mask={n: [[(50 + (x - 49.95) * 1.379, 50 + (y - 49.8) * 1.379) for x, y in q] for q in v] for n, v in TEXT["freighter_kt400"]["mask"].items()})
TEXT["charge_dock"]["like"] = False     # the old pictures were square and the def squeezed them; ours have the shape of its two cells
for _k, _sq in dict(    # boxes drawn with a vanishing point: (far edge, near edge, far width over near width), measured on the fitted pictures
        pazaak_table=dict(east=(0.08, 0.82, 270 / 293), south=(0.15, 0.68, 437 / 461), north=(0.15, 0.68, 437 / 462)),
        armorers_forge=dict(east=(0.10, 0.81, 122 / 150)),
        resin_jar_shelf=dict(east=(0.18, 0.80, 153 / 185), south=(0.23, 0.61, 428 / 491), north=(0.24, 0.61, 427 / 490)),
        screen_green=dict(east=(0.29, 0.76, 51 / 77))).items():
    TEXT[_k]["square"] = _sq
TEXT["shot_needle"].update(like=False, wider=2, px=(256, 256))       # at half a cell a true needle is a third of a pixel wide
for _k, _d, _see in (("holo_dancer_f", "kotor_holo_dancerF", dict(part=0.62, scan=True)), ("holo_dancer_m", "kotor_holo_dancerM", dict(part=0.62, scan=True)),
                     ("holo_bith", "kotor_holo_bith", dict(part=0.62, scan=True)), ("screen_green", "guy762_decor_BigRebelScreen", dict(part=0.6))):
    TEXT[_k].update(defs=[_d], see=_see)
TEXT["armorers_forge"]["press"] = dict(east=(195 / 597, 343 / 597, 0.74))     # its well was drawn from higher up than the bench
TEXT["reassembly_harness"]["like"] = False     # the old set was one small droid with a blank front; ours is the whole rig on its nine cells
TEXT["water_tank"]["stand"] = True
TEXT["slitherhorn"]["like"] = False      # it floated small in its cell
