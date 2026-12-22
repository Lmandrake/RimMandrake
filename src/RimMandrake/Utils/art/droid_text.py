"""droid_text.py — what each droid looks like, for the painter: droid_redraw.py's words per body picture.

{body texture path: (canon folder under design/RimStarWars/canon_references/ or None, the droid's form, its colours)}. The form
never names a colour, except lights that glow; the colours are used only where the game draws the picture untinted
(droid_redraw.painted_colour). Source of the forms: the canon folder's description.md where there is one, else the donor
picture and the game the droid comes from."""

# The image service's safety system refused to draw these (2026-12-22: the B1 battle droid and the R2 astromech). The refusal
# stands: no prompt is reworded to get past it, and they keep the pictures they have until the user picks another way.
REFUSED = {"JDS/Things/B1_Battle_Droids", "JDS/Things/B1_Security_Droids", "JDS/Things/B1_Commander_Droids",
           "OuterRim/Droid/B1/Body/Naked_Male", "OuterRim/Droid/Astromech/R2"}

_B1 = ("a B1 battle droid: a thin, spindly humanoid robot with a long narrow snouted skull-like head on a thin neck, leaning "
       "forward and tilted down, small dark eye sockets, a narrow boxy chest, a thin pinched waist, thin tube arms held close to the "
       "body and long thin legs with round hinge joints and flat feet, a slim comms pack with a short antenna on its back")
_B1_COLOUR = "tan bone-khaki plating, scuffed to grey metal at the edges, with dark joints"
_B2 = ("a B2 super battle droid: a hulking upright robot with enormous rounded armoured shoulders about twice as wide as its waist, a "
       "smooth broad chest shell, a tiny smooth dome of a head sunk between the shoulders with no neck, arms as thick as "
       "tree trunks ending in blunt wrist blasters, a dark ribbed midriff, and slimmer jointed legs")
_DROIDEKA = ("a droideka destroyer droid standing deployed: a big smooth arched back shell curving forward over a small insect-like "
             "head, a segmented spine, a round ball of a lower body, two thin double-jointed arms held out to the sides that end in "
             "paired cannon barrels, and three thin splayed claw-footed legs")
_MAGNA = ("an IG-100 MagnaGuard: a tall lean humanoid bodyguard robot with a domed helmet-like head, two large round glowing "
          "red eyes, a ribbed vertical grille for a mouth, rounded shoulder pads, a narrow waist with exposed cables, splayed "
          "hoof-like feet, and a heavy tattered cloak with a half hood that hangs from its shoulders to its knees")
_TACTICAL = ("a T-series tactical droid: a gaunt boxy humanoid robot with a wide flat helmet-like head, two glowing horizontal slit "
             "eyes behind a visor, a short piston neck, square shoulder plates with round joint hubs, a dark ribbed grille filling its "
             "belly, a skirt of hip plates, and thin legs that flare at the shin")
_SUPER = ("a super tactical droid: a tall athletic armoured humanoid robot with a small rounded head sitting low between high "
          "shoulder plates, a brow hood over a narrow faceted face, three small glowing amber eyes in a triangle, big domed shoulder "
          "joints, a broad flat chest plate with a ribbed breastbone, a narrow waist, and long thin jointed limbs with flat feet")
_BX = ("a BX commando droid: a slim athletic humanoid robot with a smooth compact rounded head on a short neck, two small round "
       "glowing white eyes, a flat armoured chest plate, a ribbed segmented belly, thin skeletal forearms with three-fingered claws, "
       "and long straight legs")
_HK = ("an HK-series assassin droid: a lanky skeletal humanoid robot with a narrow tall faceted wedge of a head, a heavy brow ridge, "
       "two close-set glowing amber eyes, a flat mesh-grilled faceplate, a heavier plated chest over a narrow waist of exposed "
       "pistons and cables, long thin forearms with clawed hands, and jointed legs with splayed feet")
_B1A = ("a B1-A air battle droid: a spindly humanoid robot whose small elongated oval head with two dark eye slits sits recessed "
        "under a wide flared shoulder yoke, with two long swept blade-like wings rising from the yoke past its shoulders, small "
        "glowing blue-white thruster nozzles at the wing roots, a thin waist and thin double-jointed legs")

TEXT = {
    "JDS/Things/Pistoeka_Sotage_Droid": ("droid_pistoeka", (
        "a pistoeka sabotage buzz droid: a small insect-like spider robot with two round shell halves opened wide and held high at each "
        "side like beetle wing cases, a compact narrow central body with a small domed cap and a thin whip antenna, a cluster of "
        "glowing red lenses with one large one in the middle, and six long thin jointed limbs that end in a saw disc, a drill and "
        "pincers"), "mottled cream-khaki shells with dark grey ribs, a weathered grey metal body, black limbs with silver joints"),
    "JDS/Things/B1_Battle_Droids": ("droid_b1", _B1, _B1_COLOUR),
    "JDS/Things/B1_Security_Droids": ("droid_b1", _B1, _B1_COLOUR + ", and dark red security markings painted on the shoulders and chest"),
    "JDS/Things/B1_Commander_Droids": ("droid_b1", _B1, _B1_COLOUR + ", and yellow command markings painted on the head, shoulders and chest"),
    "JDS/Things/BX_Commando_Droids": ("droid_bx_commando", _BX, "near-black plating, worn copper-orange bands at the shoulder, "
                                      "elbow and knee joints, one small red dot on the chest"),
    "JDS/Things/IG-100_MagnaGuards": ("droid_magnaguard", _MAGNA, "dark blue-grey plates over a pale alabaster frame, a small red "
                                      "light in the middle of the chest, a dusty pale grey cloak"),
    "JDS/Things/T1_Tactical_Droid": ("droid_t1_tactical", _TACTICAL, "weathered tan-bone face plate, shoulders and hip skirt over a "
                                     "dark blue-grey body, pale glowing eyes"),
    "JDS/Things/ST_Super_Tactical_Droid": ("droid_super_tactical", _SUPER, "blue-grey armour plates over pale grey joints, with a thin "
                                           "worn gold trim"),
    "JDS/Things/B2_Super_Battle_Droid": ("droid_b2", _B2, "dull silver-grey plating, a darker ribbed midriff, one red sensor dot on "
                                         "the shoulder"),
    "JDS/Things/B2_HA_Super_Battle_Droid": ("droid_b2", _B2 + "; its right forearm is a big blocky rocket launcher",
                                            "dark gunmetal plating, a darker ribbed midriff, one red sensor dot on the shoulder"),
    "JDS/Things/AQ_Battle_Droid": ("droid_aq", (
        "an AQ-series aquatic battle droid: a tall lean two-legged robot with a wide swept shoulder yoke like a manta's fins "
        "reaching well past its body on both sides, a small angular head recessed between the shoulders with a glowing red visor "
        "slit, a narrow tapering segmented torso, thin arms with a small wrist cannon, and long legs with large splayed fin feet"),
        "pale grey-white plating with teal blue-green accent panels and trim, dark gunmetal joints"),
    "JDS/Things/Droideka_Droid": ("droid_droideka", _DROIDEKA + "; three small glowing red eyes",
                                  "grimy blackened-steel limbs, spine and back shell, an oxblood-bronze belly ball, maroon plate edges"),
    "JDS/Things/Droideka_Sharpshooter_Droid": ("droid_droideka", (
        "a sharpshooter droideka standing deployed: a flat crescent-shaped back shield, a small head that is a horizontal bar "
        "with two large glowing red eyes, a segmented spine, a round ball of a lower body, one long thin sniper cannon held forward, "
        "and three thin splayed claw-footed legs"), "pale green-grey plating with worn yellow trim and dark steel joints"),
    "JDS/Things/Demolition_Droid": (None, (
        "a heavy demolition droid: a squat robot like an armoured beetle, a thick barrel body with a low visor head and one glowing "
        "red eye, two huge curved armour shields held out at its sides like wing cases, a fat round charge launcher standing up "
        "from its back, and short stout legs"), "rust-orange shields with pale worn edges over a dark gunmetal body"),
    "JDS/Things/DSD1_Dwarf_Spider_Droid": ("droid_dsd1", (
        "a DSD1 dwarf spider droid: a small round domed ball of a body slung between four long wide-splayed jointed legs, two large "
        "glowing red eyes in raised rings set wide on the dome with three tiny red lamps between them, one short blunt cannon barrel "
        "pointing forward from its face, and a needle antenna rising straight up"), "scuffed grey steel plating with darker joints"),
    "JDS/Things/LR-57_Combat_Droid": ("droid_lr57", (
        "an LR-57 combat droid: a huge ribbed cylinder lying on its side, whose flat round front end is the face, with one large "
        "teardrop-shaped glowing red eye and one small round one below it, two whip-thin antennae rising from the top, two long thin cannon "
        "arms at its sides that point forward, and a small drum of a pelvis below on two thin backward-jointed bird legs with "
        "clawed feet"), "warm bronze-brown cast metal with darker shadows and rust-orange bands"),

    "KotOR/Droid/HK/HK_body": ("droid_hk_series", _HK, None),
    "KotOR/Droid/GE3/GE3_body": ("droid_ge3", (
        "a GE3-series protocol droid: a tall lean humanoid robot with narrow shoulders, a keeled chest plate with a "
        "vertical seam, a narrow faceted head with a large round disc on the crown, two wide-set round glowing eyes and a ribbed "
        "grille for a mouth, dark ribbed rubber bellows at the upper arms, waist and knees, and broad flat feet"), None),
    "KotOR/Droid/GOTO/GOTO": ("droid_g0t0", (
        "the G0-T0 droid: a floating metal sphere as big as a person's torso with a fine ribbed band round its middle, one round "
        "glowing red lens in a recessed dish at the front, a thin hooked whip antenna, a small boxy sensor pod on a "
        "stalk near the top, and two small folded blaster arms at its sides"), "satin black plating with thin dark steel edges"),
    "KotOR/Droid/KM1MD/KM1MD": (None, (
        "a mining droid: a low wide crab-like robot on four thick angular jointed legs, a small flat wedge of a body slung between "
        "them with one round glowing lens at the front, and a stubby mining laser under it"), None),
    "KotOR/Droid/KX12/KX12": ("droid_kx12_probe", (
        "a K-X12 probe droid: a hovering legless robot with a slim tapered cone of a body, widest at the top and narrowing to a "
        "short barrel at the bottom tip, a cluster of small glowing red lenses low on the body, and four long thin jointed arms that "
        "rise from its top rim, sweep outward and hang down to pointed graspers"), None),
    "KotOR/Droid/MPDMk1/MPDMk1": (None, (
        "a municipal patrol droid: a robot on three splayed thin jointed legs, a slim upright pillar of a body, a long flat hooded head "
        "with one narrow glowing blue visor, and two short stun blasters low at the front"),
        "pale grey-green plating with dark steel legs and joints"),
    "KotOR/Droid/R8009/R8009": ("droid_r8_009", (
        "an R-8009 utility droid: a squat tapered barrel of a robot under a low domed lid, two thin whip antennae rising from the lid, "
        "one large dark barrel-shaped lens at the front rim with a small round light beside it, a chunky lower block, and two "
        "wide cone-shaped feet splayed to the sides"),
        "warm ochre rust-orange barrel and feet, slate blue-grey lid, lower block and foot caps, a black lens"),
    "KotOR/Droid/T3/T3": ("droid_t3", (
        "a T3-series utility droid: a knee-high robot with a wide low round disc of a head, one large glowing blue lens at its front "
        "and two smaller lamps, a thin hooked antenna at the back, a small blocky body of exposed struts, and four splayed stout "
        "legs that end in heavy wedge feet with wheels"), None),
    "KotOR/Droid/DevWD/DevWD_body": (None, (
        "a devastator-class war droid: a heavy broad humanoid robot with a wide low domed helmet of a head, a dark visor band with two "
        "small glowing eyes, thick layered chest armour, heavy arms, a dark vented midriff and thick pillar legs with big square feet"), None),
    "KotOR/Droid/SentWD/SentWD_body": (None, (
        "a sentinel-class war droid: an angular armoured humanoid robot with a crested wedge-shaped helmet head, a narrow glowing "
        "amber visor, stacked pointed chest plates, plated arms, a segmented waist and stout legs with split-toed feet"),
        "worn ivory-grey armour over dark bronze joints"),
    "KotOR/Droid/AssaultMk1/AssaultMk1": (None, (
        "a Mark I assault droid: a tall hunched war robot with a small narrow head with one round glowing lens thrust forward "
        "between high shoulders, long heavy arms hanging to its knees that end in blaster barrels, a long tapering armoured "
        "body, and strong backward-bent legs"), None),
    "KotOR/Droid/AssaultMk4/AssaultMk4": (None, (
        "a Mark IV assault droid: a low heavy walker robot with a flat armoured turret body, a narrow glowing blue visor at its "
        "front, twin blaster cannons on top pointing forward, and four long angular jointed legs with block feet"), None),

    "OuterRim/Droid/B1/Body/Naked_Male": ("droid_b1", _B1, _B1_COLOUR),
    "OuterRim/Droid/B1A/Body/Naked_Male": ("droid_b1a", _B1A, "tan-beige plating with rust-orange accent panels on the shoulder yoke and "
                                           "the leading edges of the wings"),
    "OuterRim/Droid/BX/Body/Naked_Male": ("droid_bx_commando", _BX, "charcoal-grey plating, worn copper-orange bands at the "
                                          "shoulder, elbow and knee joints, one small red dot on the chest"),
    "OuterRim/Droid/HK/Body/Naked_Male": ("droid_hk_series", _HK + ", with one thin antenna beside its head", None),
    "OuterRim/Droid/ImperialLabor/Body/Naked_Male": (None, (
        "an Imperial labour droid: a bulky humanoid worker robot with a tall narrow box of a head, one small red glowing "
        "camera eye in a dark vertical slot, a short antenna on the head, wide square padded shoulders, thick arms with "
        "heavy gripper hands, a ribbed waist and short stout legs"), "charcoal plating with worn brass-yellow stripes on the shoulders"),
    "OuterRim/Droid/KX/Body/Naked_Male": ("droid_kx_series", (
        "a KX-series security droid: a very tall lanky humanoid robot with a big smooth domed shoulder shell over a narrow "
        "skeletal torso, a small smooth egg-shaped head on a thin neck, two small round pale eyes set wide, a narrow slotted "
        "mouth grille, arms that hang past its knees with long thin fingers, and long thin legs with ringed joints and flat feet"),
        "matte charcoal-black plating with grey scuffs, a thin gold arc and a small pale round crest on the shoulder shell"),
    "OuterRim/Droid/Magnaguard/Body/Naked_Male": ("droid_magnaguard", _MAGNA, "pale alabaster-grey plates over dark blue-grey "
                                                  "joints, a small red light in the middle of the chest, a dusty brown-grey cloak"),
    "OuterRim/Droid/Protocol/Body/Naked_Male": (None, (
        "a protocol droid: a slim human-shaped robot with a smooth rounded head, two round glowing yellow eyes, a small slot of a mouth, "
        "round ear discs, a smooth polished chest with a round disc in the middle, a bare midriff of bundled dark wires, "
        "stiff arms bent at the elbow, and smooth plated legs"), None),
    "OuterRim/Droid/SuperTactical/Body/Naked_Male": ("droid_super_tactical", _SUPER, None),
    "OuterRim/Droid/Tactical/Body/Naked_Male": ("droid_t1_tactical", _TACTICAL, None),
    "OuterRim/Droid/B2/Body/Naked_Male": ("droid_b2", _B2, "dull blue-grey steel plating, a darker ribbed midriff, one red sensor dot "
                                          "on the shoulder"),
    "OuterRim/Droid/Astromech/R2": (None, (
        "an R2 astromech droid: a short upright cylinder of a robot with a smooth half-dome head, one round dark lens at the front "
        "of the dome, small square panels round the dome and down the front of the barrel body, and two sturdy side legs from the "
        "shoulders to wide wedge feet"), "dusty off-white body, silver dome, cobalt-blue panels, worn and sand-stained"),
    "OuterRim/Droid/Muckraker/CrabDroid": (None, (
        "a muckraker crab droid: a big round armoured ball of a robot slung low between four huge thick curved armoured legs like a "
        "crab's, a small sensor face low on its front with three small glowing red eyes and two thin feelers, and twin "
        "short blasters under the face"), "rust-brown armour with darker bronze edges and grimy steel joints"),
    "OuterRim/Droid/Droideka/Droideka": ("droid_droideka", _DROIDEKA + "; three small glowing red eyes",
                                         "grimy gunmetal limbs, spine and back shell, a rusty bronze belly ball, dark maroon plate edges"),
    "OuterRim/Droid/DUM": ("droid_dum_pit", (
        "a DUM pit droid: a spindly little two-legged robot whose head is a wide flat flared cone like a conical hat, much wider than "
        "its body, one large round black lens under the front of the brim, two thin whip antennae rising from the crown, a "
        "small boxy chest, long thin arms with three-fingered claws, and long legs with ball knees and broad flat feet"),
        "chipped oxide-red and copper paint worn to bare metal at the edges"),
    "OuterRim/Droid/FX7": ("droid_fx7", (
        "an FX-7 medical droid: a legless upright cylinder of a robot standing on a wide flared round base, dense vertical ribs of folded "
        "arms round its lower body, banded rings near the top, a small domed sensor cap, and one long jointed instrument arm "
        "with a claw reaching out at its side"), "steel blue-grey plating with darker ribs"),
    "OuterRim/Droid/GNK": ("droid_gnk", (
        "a GNK power droid: a walking crate of a robot, a boxy body of stacked rectangular blocks, wider at the bottom, covered in knobs, "
        "dials and bolt rows, one small panel with tiny red and green lamps high on its front, standing on two short ribbed "
        "bellows legs with big flat angular feet, with no head and no arms"),
        "weathered sun-bleached grey-tan plating, darker grey feet, one worn yellow stripe across the middle"),
    "OuterRim/Droid/MSE": ("droid_mse", (
        "an MSE-6 mouse droid: a tiny low box of a robot, longer than it is tall, with a sloped front, a wider flat skirt at the bottom, "
        "small dark wheels half hidden under it, and two short comb-like rows of black sensor stalks on its rear roof, "
        "with no face, no eyes and no arms"), "matte dark charcoal plating, a thin silver-grey trim strip along the lower edge"),
    "OuterRim/Droid/SalvageAssist": (None, (
        "a salvage assist droid: a chunky tracked robot, a tall angular armoured box of a body with a sloped front, one round glowing "
        "amber lens low at its front, two pairs of thick round roller pods at its sides, and small folded tool arms"), None),
}
