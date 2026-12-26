#!/usr/bin/env python3
"""species_heads_own.py — the species that wore a plain human head with another author's parts stuck on it, and now get a
painted head of their own (RIMMANDRAKE_REGENERATE_THE_ART_OF_FACIAL_ANIMATION_AND_THE). Data for species_heads_redraw.py,
which draws, fits, judges and installs them with the donor heads it already handles; and the defs that put them in play.

    python3 src/RimMandrake/Utils/art/species_heads_own.py wire [--dry-run]    write the head and gene defs of every species
                                                    whose pictures are all installed, and give its xenotypes the head

One entry: `heads` {variant: gender} (one picture set each), `xenotypes` that get the head gene, `drops` the genes whose part
the painted head now shows (a part drawn twice is the "four eyes" fault), `adds` the plain-slot genes it needs instead.
His ruling (2026-10-20, "I agree to all your proposed head efforts."): ears, horns, crests, snouts, trunks, stalks and brows are
painted in the head; only a part that comes off or changes colour by itself is a separate layer."""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
MOD = "src/RimStarWars/StarWarsRaces"
TEX = REPO / MOD / "Textures"
OWN_DIR = "RimMandrakeSW/Heads"
ICONS = "RimMandrakeSW/Icons/Genes"
HEAD_DEFS = REPO / MOD / "Defs/HeadTypeDefs/RSW_OwnHeads.xml"
GENE_DEFS = REPO / MOD / "Defs/GeneDefs/RSW_OwnHeads.xml"
FACINGS = ("south", "east", "north")
X = "RSW_RimMandrake"
MF = {"Male": "Male", "Female": "Female"}
# The first Rodian came back as a toy with every scale drawn (STYLE_CARTOON, STYLE_OFF): said in every prompt since.
LOOK = (" A weathered, serious, lifelike adult creature, never a toy, a doll or a baby. It is a brushed gouache painting made of broad, flat, visible "
        "planes of paint, the face painted as loosely as the back of the skull: pebbles, wrinkles, scales and fur are a few loosely dabbed marks of varied size, "
        "gathered on the crown and the brow, with wide areas of quiet brushed paint between them. Every horn, stalk, ear, crest and spine is rooted at the same "
        "place on the skull, at the same size and the same spacing, in the front, the side and the back view.")
# Genes that draw eyes on a head. Our heads have their eyes painted in, and a gene's pair lands on the cheeks: two pairs (live, 2026-12-25).
GENE_EYES = ("Eyes_Red", "Eyes_Gray", "Outland_Eye_Yellow", "Outland_Eye_Orange", "Outland_Eye_Green", "Outland_Eye_LightBlue", "Outland_Eye_Cyan",
             "Outland_Eye_White", "Outland_EyeVisual_Recessed", "RSW_Eyes_Big")
# The big red eyes of a Duros lie exactly over its painted ones; the size and kind of a Hutt's gene eyes are the user's own (HuttEyes_DrawSize.xml).
KEEPS_GENE_EYES = {"RSW_RimMandrakeDuros", "RSW_RimMandrakeNeimoidian", "RSW_RimMandrakeHutt"}
# Human faces of the game with no eye gene of their own: the eye-colour mod may give them a human eye colour, as it gives every human.
RANDOM_EYES = {"RSW_RimMandrakeAnzati", "RSW_RimMandrakeZeltron"}
SCALES = "RSW_ScaleSkinOwnHead"     # Outland's scaleskin without its head, for the same reason as FUR
FUR = "RSW_FurOwnHead"      # vanilla Furskin without its heads: two genes that force a head are drawn by lot, pawn by pawn

OWN = {
    "Rodian": dict(canon="rodian", ref="wookieepedia_officer_mando.jpg", heads={"Head": "None"}, xenotypes=(X + "Rodian",),
        drops=("RSW_Headbone_rodian", "RSW_Eyes_Big", "Outland_BaldMale", "Outland_DistinctCheekbones", "Outland_LongMouth",
               "Outland_Ears_Curved", "Outland_ScaleSkin"), adds=("Hair_BaldOnly", "Ears_Human", SCALES), text=(
        "The head of a Rodian: a long domed skull, taller than wide, with lean cheeks, that tapers forward into a heavy, creased, conical snout ending in a small puckered, "
        "pursed mouth; two very large, glossy, solid black, domed eyes that bulge past the outline of the skull, by far the "
        "darkest part of the head, each with one soft highlight, set so wide that in the front view they are the widest part of the face; two short stalks on top of the head, each ending in a "
        "cupped saucer-like dish; a low crest of small fleshy spines between and behind the stalks; pointed ears swept back "
        "at the sides, below the stalks; the skin densely pebbled and ridged over the skull, smoother on the snout. No hair.")),
    "Gamorrean": dict(canon="gamorrean", ref="wookieepedia_guard_fullbody.jpg", heads={"Head": "None"},
        xenotypes=(X + "Gamorrean", "RSW_Jawa_Xeno_Gamorrean"),
        drops=("RSW_Face_jowls", "RSW_Face_tusks", "Brow_Heavy", "Nose_Pig", "Jaw_Heavy", "Headbone_MiniHorns",
               "Outland_BaldMale"), adds=("Hair_BaldOnly", "Ears_Human"), text=(
        "The bare head of a Gamorrean, without a helmet: a massive, broad, heavy-jowled boar-like head on which the snout "
        "rules the face: large, blunt, upturned, stubby, with two big nostrils facing forward; two pale tusks that curve up "
        "from the lower jaw past the sides of the snout; small, deep-set dark eyes under a heavy overhanging brow; two very "
        "short blunt horns on a broad flat crown with a leathery ridge; short ears that stand out at the sides; warty, "
        "hairless, matte leathery skin, clearly paler round the snout and under the jaw than on the crown and cheeks.")),
    "Nautolan": dict(canon="nautolan", ref="wookieepedia_kitfisto_closeup_aotc.jpg", heads=MF, xenotypes=(X + "Nautolan",),
        drops=("RSW_Headbone_nautolan", "RSW_Eyes_Big", "Outland_SvelteHead"), adds=("Ears_Human",), text=(
        "The head of a Nautolan: a smooth, slightly bulbous, hairless skull from whose crown and back about a dozen thick, "
        "tapering tendrils hang straight DOWN at the sides and back like a heavy mane, close to the head, ending a little below the "
        "jaw line; rows of darker spots along each tendril; two enormous oval eyes, glossy and solid black, the darkest part of "
        "the head; a smooth face with no nose and no nostrils, down to a small, wide, thin-lipped mouth; faint darker "
        "mottling on the skull. No ears.")),
    "KelDor": dict(canon="kel_dor", ref="wookieepedia_infobox_masked_plo_koon.jpg", heads={"Head": "None"}, xenotypes=(X + "KelDor",),
        drops=("RSW_Ears_weirdflap", "RSW_FacialRidges_bumpy", "RSW_Mouth_sus", "Head_Gaunt"), adds=("Ears_Human",), text=(
        "The head of a Kel Dor, who always wears a breathing mask: a bald, bulbous, high-domed skull with deep furrows engraved "
        "across the crown and cheeks; round dark metal goggles set in short cups over both eyes; a ribbed metal breathing mask over "
        "the nose and mouth, joined to the goggles, with a short pointed tusk on each side of it; on each side of the head, "
        "where ears would be, a cluster of fleshy, pebbled, irregular lobes. The mask is lighter than the skin and its slots "
        "and lenses are the darkest parts.")),
    "Weequay": dict(canon="weequay", ref="wookieepedia_infobox_fullbody.jpg", heads={"Head": "None"}, xenotypes=(X + "Weequay",),
        drops=("RSW_FacialRidges_bumpy", "RSW_Beard_chinspines", "Head_Gaunt"), adds=("Ears_Human",), text=(
        "The head of a Weequay: human in build, with a bald, high, domed skull and one thick, coarse, dark topknot that grows from "
        "the back of the skull and hangs down beside the jaw; the whole face and skull covered with deep vertical and radial "
        "furrows like cracked dry mud; small, dark, deep-set eyes under a heavy creased brow; a short, broad, flattened nose; a "
        "wide, thin, downturned mouth; small blunt nodules along the jaw.")),
    "Klatoonian": dict(canon="klatooinian", ref="wookieepedia_infobox_barada.jpg", heads={"Head": "None"}, xenotypes=(X + "Klatoonian",),
        drops=("RSW_FacialRidges_bumpy", "RSW_Face_jowls", "RSW_Nose_Dog", "Brow_Heavy", "Jaw_Heavy"), adds=("Ears_Human",), text=(
        "The head of a Klatooinian: a bald, jowly, heavily wrinkled head like a pug or mastiff, with a short, broad, slightly "
        "upturned muzzle and a dark nose; a heavy bony brow shelf that runs straight across and throws the small, dark, "
        "deep-set eyes into shadow; a lower jaw that juts forward past the upper one, with two small blunt teeth pointing up at "
        "the corners of the mouth; deep jowl folds from below the ear to the chin; darker mottling in the creases.")),
    "Devaronian": dict(canon="devaronian", ref="wookieepedia_infobox_male_female_pair.jpg", heads=MF, xenotypes=(X + "Devaronian",),
        drops=("RSW_DevaronianHorns",), adds=("Ears_Human",), text=(
        "The head of a Devaronian: a lean, sharp, near-human face with narrow arched brows, high cheekbones, and tall pointed "
        "ears that stand out from the skull.")),
    "Chagrian": dict(canon="chagrian", ref="wookieepedia_male_closeup.jpg", heads=MF, xenotypes=(X + "Chagrian",),
        drops=("RSW_ChagrianHorns",), adds=("Ears_Human",), text=(
        "The head of a Chagrian: an elongated, smooth, hairless, domed skull; a near-human face with a flat nose and a wide mouth; "
        "from each side of the head over the ear a thick, fleshy lobe of the same skin hangs down, mottled with paler patches.")),
    "Ugnaught": dict(canon="ugnaught", ref="wookieepedia_kuiil_infobox.jpg", heads={"Head": "None"}, xenotypes=(X + "Ugnaught",),
        drops=("RSW_Face_jowls", "RSW_Nose_SmallPig", "Jaw_Heavy"), adds=("Ears_Human",), text=(
        "The head of an Ugnaught: a broad, deeply wrinkled, leathery, bald head; a wide, flat, upturned pig snout that fills the "
        "middle third of the face and runs into the brow with no bridge; a heavy overhanging brow with a deep vertical furrow; "
        "small deep-set eyes; a wide downturned mouth with a thick lower lip and two small blunt lower tusks; thick jowl folds; "
        "large pointed ears that stand out from the head. The face is clean-shaven, because the white whiskers are a separate layer.")),
    "Ewok": dict(canon="ewok", ref="wookieepedia_wicket_with_leia.jpg", heads={"Head": "None"}, xenotypes=(X + "Ewok",),
        drops=("Furskin", "RSW_Eyes_Big", "Outland_Nose_Leathery", "Outland_Ears_Teddy"), adds=(FUR, "Ears_Human"), text=(
        "The head of an adult Ewok: a wide, round, thickly furred head with small round ears set high and wide; dense shaggy fur "
        "with visible direction; a clearly paler, short-furred patch round a very short blunt muzzle; a small dark button nose; a "
        "small closed mouth; small, round, dark, wet eyes with pale fur round them. No hood and no ornament.")),
    "ChadraFan": dict(canon="chadra_fan", ref="wookieepedia_kabe_anh.jpg", heads={"Head": "None"}, xenotypes=(X + "ChadraFan",),
        drops=("Furskin", "RSW_Nose_SmallPig", "Outland_Ears_Fleef"), adds=(FUR, "Ears_Human"), text=(
        "The head of a Chadra-Fan: a small furred head with two enormous, thin, upright, bat-like ears, each about as tall as the skull, "
        "standing up and outward, their bare inner skin paler, with darker veins; a short, flat, forward-facing snout with a broad "
        "pig-like nose pad; two pointed upper front teeth over the lower lip; small dark eyes set in the fur; the fur longest "
        "in a ruff round the jaw.")),
    "Defel": dict(canon="defel", ref="wookieepedia_infobox_arleil_schous.jpg", heads={"Head": "None"}, xenotypes=(X + "Defel",),
        drops=("Furskin", "RSW_Face_pointyteeth", "RSW_Nose_Dog", "Ears_Pointed", "Eyes_Red"), adds=(FUR, "Ears_Human"), text=(
        "The head of a Defel, seen in good light: a broad, gaunt, shaggy head between a wolf and a bat; two tall, pointed, erect "
        "ears with tufted tips; coarse, long, lank fur that hangs round the face and below the jaw; a bare, wrinkled, fleshy "
        "snout; a mouth of crooked pale fangs; two small, bright, near-white eyes sunk deep in the fur. The fur is mid grey "
        "to dark grey, and the eyes and the fangs are the brightest parts.")),
    "Snivvian": dict(canon="snivvian", ref="wookieepedia_databank_mask_photo.jpg", heads={"Head": "None"}, xenotypes=(X + "Snivvian",),
        drops=("RSW_Face_tusks", "Nose_Pig", "Jaw_Heavy"), adds=("Ears_Human",), text=(
        "The head of a Snivvian: a large, blunt, leathery, wrinkled head with a broad, flat muzzle that juts forward; two enormous "
        "round nostrils on its flat front, larger than the eyes; a heavy lower jaw that sticks out, with a thick lower lip and a "
        "mouth line that curls up at the corners in a lopsided grin; small deep-set eyes, high and wide under a wrinkled, "
        "shelf-like brow; small, rounded, low ears close to the skull. The scalp is bare, because hair is a separate layer.")),
    "Kaleesh": dict(canon="kaleesh", ref="wookieepedia_unmasked_face.jpg", heads={"Head": "None"}, xenotypes=(X + "Kaleesh",),
        drops=("Outland_ChinHorns", "Outland_JawTusks", "Outland_EyeVisual_Recessed", "Outland_Nose_NoseSlits",
               "Outland_Ears_Akhkharu", "Outland_Eye_Yellow", "Outland_BaldMale", "Hair_LongOnly"),
        adds=("Hair_BaldOnly", "Ears_Human"), text=(
        "The unmasked head of a Kaleesh: a long wedge of a reptile face with a long muzzle that tapers forward; no nose, but a broad, flat, "
        "faceted plate between and below the eyes with two slits for nostrils; two large, wide-set, very light eyes with "
        "vertical slit pupils under a heavy arched brow, the brightest part of the face; two long pale tusks that curve up "
        "and outward from the lower jaw and frame the mouth; long, pointed, triangular, bat-like ear flaps at the sides; "
        "matte skin with darker channels over the brow, temples and cheeks. No hair.")),
    "Iridonian": dict(canon="zabrak", ref="wookieepedia_iridonian_eeth_koth.jpg", heads=MF, xenotypes=(X + "Iridonian",),
        drops=("RSW_FacialRidges_iridonian", "RSW_Headbone_zabrak", "Hair_LongOnly", "Outland_BaldMale"),       # hair hid the painted crown of horns
        adds=("Hair_BaldOnly", "Ears_Human"), text=(
        "The head of an Iridonian Zabrak: an entirely human face with human eyes, nose, ears and mouth, and a bare scalp; a crown of about "
        "eight short, blunt, pale horns, stumpy cones rooted in the skull, in an arc across the top of the brow and round the "
        "sides of the head, clearly lighter than the skin; fine, thin, symmetrical dark tattoo lines on the chin and lower cheeks.")),
    "Feeorin": dict(canon="feeorin", ref="wookieepedia_feeorin_kotorcg_legends.jpg", heads={"Head": "None"}, xenotypes=(X + "Feeorin",),
        drops=("RSW_FacialRidges_bumpy", "RSW_Headbone_nautolan", "RSW_Beard_chintendril", "Jaw_Heavy", "Eyes_Red",
               "Outland_Eye_Orange", "Outland_Eye_Yellow"), adds=("Ears_Human",), text=(
        "The head of a Feeorin: a big, craggy, bald, ridged head; four or five thick, blunt head-tails that sweep back from the crown and "
        "hang down behind the jaw, a little below it; a heavy furrowed brow, small deep-set light eyes, a broad flat nose ridge, "
        "deep creases in the cheeks, a wide downturned mouth and a heavy jaw; short thick fleshy barbels hanging from the chin "
        "and the jaw; leathery, wrinkled skin. No ears and no hair.")),
    "Yoda": dict(canon="yoda_species", ref="wookieepedia_yoda_infobox.jpg", heads=MF, xenotypes=(X + "YoderForceGremlin",),
        drops=("RSW_Eyes_Big", "Outland_Ears_BigEars"),        # bald: the game's hair is made for a human skull and covered the low eyes
        adds=("Hair_BaldOnly", "Beard_NoBeardOnly", "Ears_Human"), text=(
        "The head of an adult of Yoda's species, an invented individual who is not Yoda: a broad, flat, old face on a round skull; two "
        "enormous, broad-based ears held almost level, sweeping out and slightly back to a fine point, each longer than the face "
        "is wide; a dense net of fine wrinkles and low ridges over the scalp and forehead; modest, heavily hooded eyes with a "
        "clear iris, pupil and white; a small flat nose and a wide thin mouth. The scalp is bare, because hair is a separate layer.")),
    "Falleen": dict(canon="falleen", ref="wookieepedia_kenobi_part2_live_action.png", heads=MF, xenotypes=(X + "Falleen",),
        drops=("RSW_FacialRidges_bumpy",), adds=("Ears_Human",), text=(
        "The head of a Falleen: a sleek, symmetrical, narrow, angular, near-human face with a straight nose, thin lips and high "
        "cheekbones; raised, overlapping, scaled plates that run from the brow up over the crown to the back of the skull in a low "
        "crest, darker than the smooth skin; small ears close to the head. The scalp beside the crest is bare, because hair is a "
        "separate layer.")),
    "Togorian": dict(canon="togorian", ref=None, heads={"Head": "None"}, xenotypes=(X + "Togorian",),
        drops=("RSW_Furskin_shortfur", "Ears_Cat"), adds=(FUR, "Ears_Human"), text=(
        "The head of a Togorian: a large, powerful cat's head covered in short dense fur with visible direction; a long, strong feline "
        "muzzle with a dark nose, whisker pads and the tips of fangs; upright pointed ears high on the skull; slanted eyes with a "
        "light iris and a slit pupil; longer fur at the cheeks and the back of the neck.")),
}
VARIANT = {
    "Devaronian": {"Male": "This male is completely bald, and two LARGE, smooth, tapering horns rise from the top of his skull, up and a little "
                           "outward, paler toward their tips; his mouth is closed and the tips of two sharp teeth show.",
                   "Female": "This female has no horns: six small, smooth, round, dark raised discs lie flush on her forehead above the brows; "
                             "light freckles on the cheeks. Her scalp is bare, because hair is a separate layer."},
    "Chagrian": {"Male": "This male has two tall, upright, dark, slightly curved horns that rise from the top of the skull, the tallest part of "
                         "the outline; each side lobe narrows into a long hanging pointed tip, dark at its root and pale at the point.",
                 "Female": "This female has no horns: her side lobes are shorter and blunter, curving forward to rounded tips near the chin."},
}


# Species whose painted head is installed already, and the genes that drew over it or kept it off: {xenotype: (drop, add)}.
SWAPS = {
    X + "Wookiee": (("Furskin",), (FUR,)),
    # his picked Lasat has its own ridges, ears and whiskers; without a beard gene the game would draw a random human beard
    X + "Lasat": (("RSW_FacialRidges_bumpy", "RSW_Beard_Chops"), ("Beard_NoBeardOnly",)),
    # the third Sith caste wore a gaunt human head with parts; the painted Sith head of the other two has them painted in
    X + "SithZ": (("RSW_FacialRidges_bumpy", "RSW_Beard_chintendril", "Head_Gaunt", *GENE_EYES), ("RSW_Head_Bone",)),
    **{X + x: (GENE_EYES, ()) for x in ("SithKissai", "SithMassassi", "Cathar", "Zygerrian", "Quarren", "Kubaz")},
}


def subject(sp: str, var: str) -> str:
    return f"RSW_{sp}__{var}"


def head_def(sp: str, var: str) -> str:
    return f"RSW_{sp}_OwnHead" + ("" if var == "Head" else f"_{var}")


def tex(sp: str, var: str) -> str:
    return f"{OWN_DIR}/{sp}/{sp}_{var}"


def sets() -> list[dict]:
    return [dict(subject=subject(sp, v), target_def=head_def(sp, v), tex=tex(sp, v), module="head", species=sp, gender=g, variant=v, own=True)
            for sp, o in OWN.items() for v, g in o["heads"].items()]


def installed(sp: str) -> bool:
    """True when every picture of every head of the species stands in the mod."""
    return all((TEX / f"{tex(sp, v)}_{f}.png").is_file() for v in OWN[sp]["heads"] for f in FACINGS)


# ------------------------------------------------------------------------------------------------------- the defs
MASK_PATCH = REPO / MOD / "Patches/RSW_KelDorPaintedMask.xml"
MASK_PATCH_XML = """<?xml version="1.0" encoding="utf-8"?>
<Patch>
  <!-- WRITTEN BY src/RimMandrake/Utils/art/species_heads_own.py wire. The painted Kel Dor head wears its mask, so the mask of the
       mask hediff is not drawn a second time over it. The hediff keeps its protection, its item and its surgery. -->
  <Operation Class="PatchOperationRemove">
    <xpath>/Defs/HediffDef[defName="RSW_GeneHediff_keldormask"]/renderNodeProperties</xpath>
  </Operation>
</Patch>
"""
HEADER = ('<?xml version="1.0" encoding="utf-8"?>\n<Defs>\n  <!-- WRITTEN BY src/RimMandrake/Utils/art/species_heads_own.py '
          'wire: change the table there, not this file. -->\n')


def gene_name(sp: str) -> str:
    return f"RSW_{sp}Head"


def head_xml(sp: str) -> str:
    out = ""
    for v, g in OWN[sp]["heads"].items():
        gender = "" if g == "None" else f"    <gender>{g}</gender>\n"
        out += (f'  <HeadTypeDef ParentName="AverageBase">\n    <defName>{head_def(sp, v)}</defName>\n'
                f"    <graphicPath>{tex(sp, v)}</graphicPath>\n{gender}    <requiredGenes>\n      <li>{gene_name(sp)}</li>\n"
                "    </requiredGenes>\n  </HeadTypeDef>\n")
    return out


def gene_xml(sp: str, label: str) -> str:
    heads = "".join(f"      <li>{head_def(sp, v)}</li>\n" for v in OWN[sp]["heads"])
    return (f'  <GeneDef ParentName="RimMandrake_GeneHeadBase">\n    <defName>{gene_name(sp)}</defName>\n'
            f"    <label>{label.lower()} head</label>\n    <description>Carriers of this gene have the {label} racial head type.</description>\n"
            f"    <iconPath>{ICONS}/Gene_{sp}Head</iconPath>\n    <biostatCpx>1</biostatCpx>\n"
            f"    <biostatMet>0</biostatMet>\n    <forcedHeadTypes>\n{heads}    </forcedHeadTypes>\n"
            f"    <displayOrderInCategory>9200</displayOrderInCategory>\n    <symbolPack>\n      <wholeNameSymbols>\n        <li>\n"
            f"          <symbol>{label.lower()}</symbol>\n        </li>\n      </wholeNameSymbols>\n    </symbolPack>\n  </GeneDef>\n")


def xenotype_block(text: str, name: str):
    return re.search(rf"<XenotypeDef>(?:(?!</XenotypeDef>).)*?<defName>{name}</defName>.*?</XenotypeDef>", text, re.S)


def swap(text: str, x: str, drops, adds) -> tuple[str, list[str]]:
    """Xenotype `x` without the genes `drops` and with the genes `adds`. Idempotent."""
    m = xenotype_block(text, x)
    b, notes = m.group(0), []
    for g in drops:
        n = re.sub(rf"\n[ \t]*<li(?: [^>]*)?>{g}</li>", "", b)
        if n != b:
            notes.append(f"{x}: {g} dropped")
        b = n
    for g in adds:
        if f">{g}</li>" not in b:
            b = b.replace("<genes>", f"<genes>\n      <li>{g}</li>", 1)
            notes.append(f"{x}: {g} added")
    return text[:m.start()] + b + text[m.end():], notes


def wire_xenotypes(text: str, sp: str, x: str) -> tuple[str, list[str]]:
    """Xenotype `x` with the painted head's gene of `sp` and without the genes whose part it paints."""
    return swap(text, x, (*OWN[sp]["drops"], *GENE_EYES), (gene_name(sp), *OWN[sp]["adds"]))


def label_of(text: str, sp: str) -> str:
    m = xenotype_block(text, OWN[sp]["xenotypes"][0])
    return re.search(r"<label>([^<]+)</label>", m.group(0)).group(1).strip() if m else sp


def gene_changes() -> dict:
    """{xenotype: (genes to drop, genes to add)} of every species whose painted head is installed, for gen_races_mod.py: a
    re-run of the generator keeps what `wire` did."""
    return {**SWAPS, **{x: ((*OWN[sp]["drops"], *GENE_EYES), (gene_name(sp), *OWN[sp]["adds"])) for sp in OWN if installed(sp) for x in OWN[sp]["xenotypes"]}}


QUIET_EYES = REPO / MOD / "Defs/Misc/RSW_NoRandomEyes.xml"


def no_random_eyes_xml() -> str:
    """The defs that keep the random eye colours of [LFS] Genes Expanded - Eyes off our races. That mod gives every pawn whose
    xenotype it does not know an eye gene; a group list of the xenotype's own name takes its place, and ours is empty."""
    names = sorted({x.findtext("defName") for f in REPO.glob("src/RimStarWars/*/Defs/**/*.xml") for x in ET.parse(f).getroot().iter("XenotypeDef")
                    if x.findtext("defName")} - RANDOM_EYES)
    rows = "\n".join(f'  <LFS_GenesExpandedEyes.GeneGroups MayRequire="lazyfridaystudio.genesexpandedeyes">\n    <defName>{n}</defName>\n'
                     "    <geneGroups />\n  </LFS_GenesExpandedEyes.GeneGroups>" for n in names)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- Written by src/RimMandrake/Utils/art/species_heads_own.py wire. No random eye colour for these races.
     The mod [LFS] Genes Expanded - Eyes gives every pawn whose people it does not know one random eye-colour gene. On a head with painted
     eyes that is a second pair, on the cheeks; on a Duros it switches the red eyes of its own gene off. An empty list under the name of the
     xenotype takes the place of that mod's own default list. -->
<Defs>
{rows}
</Defs>
"""


def cmd_wire(a) -> int:
    ready = [sp for sp in OWN if installed(sp)]
    texts = {f: f.read_text(encoding="utf-8") for f in sorted(REPO.glob("src/RimStarWars/*/Defs/XenotypeDefs/*.xml"))}
    new, notes, labels = dict(texts), [], {}
    for x, (drops, adds) in SWAPS.items():
        f = next(f for f, t in texts.items() if xenotype_block(t, x))
        new[f], n = swap(new[f], x, drops, adds)
        notes += n
    for sp in ready:
        for x in OWN[sp]["xenotypes"]:
            f = next((f for f, t in texts.items() if xenotype_block(t, x)), None)
            if f is None:
                raise SystemExit(f"xenotype {x} not found: nothing wired")
            labels.setdefault(sp, label_of(texts[f], sp))
            new[f], n = wire_xenotypes(new[f], sp, x)
            notes += n
    if ready:
        new[HEAD_DEFS] = HEADER + "".join(head_xml(sp) for sp in ready) + "</Defs>\n"
        new[GENE_DEFS] = HEADER + "".join(gene_xml(sp, labels[sp]) for sp in ready) + "</Defs>\n"
    if "KelDor" in ready:
        new[MASK_PATCH] = MASK_PATCH_XML
    new[QUIET_EYES] = no_random_eyes_xml()
    print("\n".join(notes) or "every ready species already wears its own head")
    print(f"ready: {ready}\nwaiting for pictures: {[sp for sp in OWN if sp not in ready]}")
    if no_icon := [sp for sp in ready if not (TEX / f"{ICONS}/Gene_{sp}Head.png").is_file()]:
        raise SystemExit(f"no gene icon for {no_icon}: nothing wired")
    if not a.dry_run:
        for f, t in new.items():
            if t != texts.get(f):
                f.write_text(t, encoding="utf-8")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("wire")
    w.add_argument("--dry-run", action="store_true")
    w.set_defaults(fn=cmd_wire)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
