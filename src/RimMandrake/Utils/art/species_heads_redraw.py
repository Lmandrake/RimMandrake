#!/usr/bin/env python3
"""species_heads_redraw.py — redraw the donor species heads of StarWarsRaces as our own greyscale, skin-tinted art,
judge each set with the art-eval `head` template, install the accepted ones and draw them with the skin shader
(SPECIES_HEADS_REDRAW_GREY_FOR_TINT; provenance: species_heads_provenance.py).

Scope: the species that wore a human head with donor parts (species_heads_own.py), and every HeadTypeDef that a xenotype of ours can draw from a donor head folder: the folders named by SPECIES (key or
`folder`) under Textures/RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/ and Textures/RimMandrakeSW/SWX/Pawn/HeadType/,
and the Togruta montrals (gene RSW_TogrutaMontrals). A head folder that a xenotype draws and SPECIES does not name is
reported by `unscoped()`, so the art feeder never reads it as "nothing owed". One SET is one picture slot with its
three facings (south, east, north); its judge subject is RSW_<Species>__<Variant>.

    species_heads_redraw.py list                       the sets
    species_heads_redraw.py check [--json]             the item's outcome check: exit 0 met, 1 unmet, 2 could not look
    species_heads_redraw.py file  --round N [--from-run RUN] [--canon-height] [--dry-run] [SUBJECT...]
                                                       file the sets' jobs in the art queue on Archmagi (fill_queue)
    species_heads_redraw.py status --round N           each job: pending | active | done | failed | absent
    species_heads_redraw.py fetch --round N            copy the finished renders here (DATA/renders/)
    species_heads_redraw.py spec  --round N [SUBJECT...]   greyscale + envelope fit + panels -> DATA/specs/<subject>.spec.json
    species_heads_redraw.py judge --run-id RUN SUBJECT...  art_eval runner.py run --record over those specs
    species_heads_redraw.py install --run-id RUN [--dry-run]  art.py install of every facing of each ACCEPT
    species_heads_redraw.py install --ruled SUBJECT=JOB... --ruling REF   install a set a judge ruled (escalation)
    species_heads_redraw.py wire [--dry-run]           the skin-shader def edits and the mask removal (independent of the redraws)

The art queue lives on Archmagi only (artpipe/state_dir.py); this machine reaches it over ssh, as xart_wired.py does.
Montrals are filed with the donor picture as `reference` (a repaint on the same silhouette), so the attachment stays
registered to the head mesh; heads are drawn fresh (east master, south/north derived) and fitted to the vanilla head
envelope (fit_head_canvas.py). `spec` registers a montral render onto the CANON footprint: the donor's width and base,
the tips CANON_RISE head heights above the installed Togruta crown (the rows above the crown resized in height only;
RIMMANDRAKE_REDRAW_MONTRALS_TALLER_CANON_HEIGHT); `file --canon-height` repaints a guide already on that footprint
(fill_queue refuses it for art of ours without an exemption marker: REFUSED_REGEN). Every set is then flattened to
greyscale BEFORE the judge sees it: the judged bytes are the installed bytes. State lives in the queue, DATA, the
runner's decision logs and the art ledger; this driver keeps none.
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import glob
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import species_heads_own as OWN  # noqa: E402  (the species that wore a human head)

ART_EVAL = HERE.parent / "art_eval"
MOD = "src/RimStarWars/StarWarsRaces"
TEX = REPO / MOD / "Textures"
HEADS_XML = REPO / MOD / "Defs/HeadTypeDefs/SW_HeadTypes.xml"
GENES_XML = REPO / MOD / "Defs/GeneDefs/SW_Genes.xml"
HEAD_DIR = "RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads"
HEAD_DIR_SWX = "RimMandrakeSW/SWX/Pawn/HeadType"
XENOTYPES = REPO / MOD / "Defs/XenotypeDefs"
MONTRALS = "RimMandrakeSW/OR/OuterRim/Genes/Headbone/Montrals"
PROVENANCE = HERE / "species_heads_provenance.json"
DELEGATED = REPO / "infrastructure/state/delegated"
ART_EVENTS = REPO / "infrastructure/state/art/events"     # the art ledger's event shards (one per seat)
DELEGATED_ART = "delegated: art "     # artledger.DELEGATED_ART: art_guard admits a delegated install by its verdict file
RULED_DECISION = "RULED"              # the decision of the verdict file install --ruled writes for a judge's ruling
RUNS = REPO / "infrastructure/state/art_eval/runs"
ITEM = "SPECIES_HEADS_REDRAW_GREY_FOR_TINT"
FACINGS = ("south", "east", "north")
# the montral tips rise this many head heights above the crown: the canon card's lower bound (live-action Ahsoka, "about
# two-thirds head height"; Shaak Ti's 1x does not fit the head canvas). RIMMANDRAKE_REDRAW_MONTRALS_TALLER_CANON_HEIGHT
CANON_RISE = 0.67
# the outcome check admits a rise within this of CANON_RISE: the register lands the tips within 2 px (0.01), and a
# judge-ruled repaint may land near the line, not on it; 0.40 (the r7 this replaced) stays well outside
CANON_RISE_TOL = 0.07
CANVAS = 512


def queue_shell(host: str | None = None) -> list[str]:
    """The command prefix that runs one shell line on Archmagi, where the art queue is: a plain shell when this is Archmagi."""
    if (host or socket.gethostname()).split(".")[0].lower() == "archmagi":
        return ["bash", "-c"]
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "mandrake@archmagi-wsl"]


ARCHMAGI = queue_shell()
REMOTE_CLONE = "~/rm/bench"
REMOTE_QUEUE = "/mnt/d/ClaudeWork/rimmandrake/artpipe"
REMOTE_ROWS = "/mnt/d/ClaudeWork/rimmandrake/scratch/species_heads"
# base classes whose skin-shader override goes when their species is redrawn (the head then takes the body's skin)
SKIN_BASES = ("RimMandrake_TogrutaHeadBase", "RimMandrake_DathomirianHeadBase")

COMMON = ("A RimWorld humanlike HEAD texture for the game's head layer: a bare head of bare skin, complete at its lower "
          "edge, which is the jawline and the rounded base of the skull with a soft rounded underside; below that edge "
          "is empty transparent background (the game draws the neck, body, hair, hats and clothing). Painted in "
          "neutral greyscale values only, light skin as near-white and shading as soft mid greys, every surface free "
          "of hue, because the game multiplies the picture by the pawn's skin colour. The head is centred in the "
          "square canvas and fills about the middle half of it, like a vanilla RimWorld head; soft light from the "
          "upper left. A hand-painted oil illustration in the manner of vanilla RimWorld pawn art: the skin is built "
          "from broad matte painted value planes with soft, visible brushstrokes that follow the forms of the skull, "
          "cheeks and jaw, simplified detail and softly blended painted edges, an even matte finish with no sheen. The "
          "eyes, lids, nose and lips are painted with the same broad brushstrokes as the skull, as a few simplified "
          "shapes each, never finer or smoother than the rest of the head.")
SPECIES = {
    "Togruta": dict(canon="togruta", ref="wookieepedia_infobox_shaakti.jpg", text=(
        "The head of a Togruta, as in the live-action references: a near-human face with human eyes and mouth, "
        "greyish lips and a small near-human nose with a low, soft bridge; no external ear; the skull is a smooth, "
        "bare, rounded dome, because the montrals and lekku are a separate layer drawn over it. White facial pigment "
        "patterns show as near-white value shapes on a light grey face.")),
    "Twilek": dict(canon="twilek", ref="wookieepedia_oola.jpg", text=(
        "The head of a Twi'lek: a near-human face with human eyes with visible whites, a human nose, mouth and lips; "
        "two smooth lekku (thick head-tails) grow from the back of the skull, thick as a forearm at the base, and "
        "taper steadily to blunt points that end a little below the jaw line, framing the face; the lekku are the "
        "same value as the face skin. A smooth hairless skull and no horns.")),
    "Duros": dict(canon="duros", ref=None, text=(
        "The head of a Duros: a tall smooth bald cranium that swells upward and backward well past a human skull and "
        "narrows to a small pinched chin, an inverted-teardrop head; large almond eyes set wide and angled under "
        "heavy hooded lids, each with a lighter mid-grey iris filling most of the almond, a thin dark horizontal slit "
        "pupil and a small bright catch-light; a flat, nearly featureless mid-face with only a faint low vertical "
        "ridge between the eyes and a shallow hollow under each eye, with no nose tip and no nostrils; a lipless "
        "narrow downturned slit mouth; smooth skin.")),
    "Bothan": dict(canon="bothan", ref=None, text=(
        "The head of a Bothan: fully furred, with a forward-projecting canine muzzle ending in a dark nose; tall, "
        "narrow, sharply pointed ears standing up and outward from the top of the skull, about a third of the head's "
        "height; small dark eyes; a long mane growing from the crown and flowing in locks down both sides and the back of "
        "the head to below the jawline, a separate mass from the beard, which is a tuft of facial fur on the jaw and "
        "chin; fur with visible direction and length, lighter on the muzzle and throat.")),
    "Gungan": dict(canon="gungan", ref=None, text=(
        "The head of a Gungan: a broad, flattened duckbill muzzle projecting forward of the skull by about half the "
        "skull's depth; two eye pods on short stalks rising from the top of the skull, above and behind the bill; "
        "leathery strap-like ear-flaps (haillu) hanging straight down close against the sides of the head, no wider "
        "than the skull; matte leathery mottled skin with darker blotches; no "
        "hair anywhere.")),
    "Herglic": dict(canon="herglic", ref=None, text=(
        "The head of a Herglic: a whale's head worn as a face, one smooth bulbous dome sweeping forward into a blunt "
        "rounded rostrum, with no neck and no chin and no external ears; a wide lipless mouth-line spanning most of "
        "the head's width over a heavy rounded lower-lip pouch; small eyes set low and wide under heavy brows near "
        "the corners of the mouth; smooth wet-looking skin with soft specular highlights.")),
    "Dathomirian": dict(canon="dathomirian", ref="wookieepedia_nightbrother_archer.jpg", text=(
        "The head of a Dathomirian Zabrak: an ordinary near-human face and a bald, smooth scalp (horns, where the "
        "pawn has them, are a separate layer drawn over it).")),
    # ------ the species the first redraw did not name (RIMMANDRAKE_FEED_ART_QUEUE_WITH_WEAK_PEOPLE_AND_GEAR)
    "Rakatan": dict(canon="rakata", ref="owner_side_view_sculpt.png", text=(
        "The head of a Rakata: a narrow face under a long smooth cone of a skull that leans straight back in one line "
        "from the brow and is blunt at the top, with a thick fold of flesh round the back of the skull; two short thick stalks stand out sideways from the skull just above the cheeks, each ending "
        "in a forward-facing eye with a visible iris and lid; small nostril slits, a small low downturned mouth; "
        "hairless moist amphibian skin with fine darker speckling.")),
    "Geonosian": dict(canon="geonosian", ref="wookieepedia_sunfac_swctp.png", text=(
        "The head of a Geonosian warrior: a gaunt, skeletal, elongated head of hard chitin jutting forward into a long "
        "down-curved snout; small dark narrow eyes set deep under hooded brow folds; paired outer and inner mandibles "
        "at the mouth; ridged, plated cheeks and a bony swept-back crown; mottled chitin with darker seams.")),
    "Wookiee": dict(canon="wookiee", ref="wookieepedia_infobox_fullbody.jpg", text=(
        "The head of a Wookiee: long shaggy hair falling down and outward from a crown parting over the brow and the "
        "sides of the head, ending at about the jaw line; a lighter, shorter-haired face mask; small dark close-set "
        "eyes under a heavy brow, a broad flat dark nose pad, a short muzzle with a closed mouth; strands with visible "
        "direction, darker at the roots and lighter at the tips. The head is no taller than a human head and its hair.")),
    "MonCalamari": dict(canon="mon_calamari", ref="wookieepedia_ackbar_closeup_rotj.jpg", text=(
        "The head of a Mon Calamari: a tall smooth rounded dome swept back above the eye line; two large round "
        "goggle-like eyes on bulges at the sides of the head, each with a mid-grey iris, a big dark pupil and a pale "
        "rim; two small nostril slits on a short ridge; a very wide thin downturned mouth above a pale, wrinkled "
        "pendulous chin sac with short barbels; wet wrinkled hide with darker mottling over the dome.")),
    "Quarren": dict(canon="quarren", ref="wookieepedia_infobox_three_quarren.jpg", text=(
        "The head of a Quarren: a smooth bald cranium rising to a rounded peak; two wide leaf-shaped fins standing out "
        "sideways from the head; small close-set eyes high on the face; four thick fleshy tentacles hanging from under "
        "the mouth like a curling beard, ending a short way below the jaw; moist mottled skin, darker in the creases.")),
    "Nikto": dict(canon="nikto", ref="wookieepedia_nikto_profile_liveaction.jpg", text=(
        "The head of a Nikto: a bald crown covered in large hard overlapping plates like a close-fitting segmented "
        "helmet; two prominent pale tusk-like horns curving up and inward from the cheeks past eye level; a flat, "
        "deeply creased face with furrows radiating from the eyes and mouth; small dark deep-set eyes, two slit "
        "nostrils, a wide downturned mouth with a heavy lower lip.")),
    "Hutt": dict(folder="hutt", canon="hutt", ref="wookieepedia_jabba_puppet_face.png", text=(
        "The head of an adult Hutt: a broad, flat, neckless head, wider than tall, with heavy jowl and chin folds "
        "stacked under the jaw; an enormous thin-lipped downturned mouth spanning the whole width of the head; a broad "
        "flat nose with two slit nostrils; two eyes with horizontal slit pupils set high and wide under heavy shelf-like "
        "brows; thick wet hide with deep horizontal furrows, darker on the crown and paler on the jaw.")),
    "Gand": dict(folder="gand", canon="gand", ref="wookieepedia_gand_fdev.png", text=(
        "The bare head of a Gand: a smooth chitinous insect skull sweeping backward, with heavy folded plating; two "
        "enormous domed compound eyes on the sides of the head, standing proud of the skull, pale and glassy; a small "
        "faceted central face with mandible-like structures and no lips; hard wrinkled chitin with seams.")),
    "Muun": dict(folder="quarren", canon="muun", ref="wookieepedia_san_hill_aotc.jpg", text=(
        "The head of a Muun: a tall, narrow, smooth hairless cranium sweeping up and back, with the long gaunt face in "
        "the lower half; small dark deep-set eyes under heavy hooded lids; a long shallow nose with almost no bridge; a "
        "small thin-lipped downturned mouth; a small flat ear disc low and far back on each side; fine vertical creases "
        "in the cheeks, long horizontal creases across the brow, irregular darker freckles over the cranium.")),
    "Aqualish": dict(canon="aqualish", ref="wookieepedia_crime_family_bobf.jpg", text=(
        "The head of an Aqualish: a bald, smooth, domed crown; very large round glossy domed black eyes set wide and "
        "low, each with a bright highlight; slit nostrils and no nose; two thick blunt pale tusks joined at the top and "
        "curving down over the mouth, the lightest part of the face; finely wrinkled skin; short dark fur at the sides "
        "of the jaw.")),
    "Kaminoan": dict(canon="kaminoan", ref="wookieepedia_lama_su_male.jpg", text=(
        "The head of a Kaminoan: an oblong hairless head, bulbous behind and tapering down to a narrow rounded chin; "
        "enormous almond eyes, upswept at the outer corner, glossy black with a large pale disc in each; a small keeled "
        "nose with two nostrils; a small closed mouth with full lips a little darker than the skin; no ears; pale, "
        "finely wrinkled skin, brightest on the crown.")),
    "Cathar": dict(canon="cathar", ref="wookieepedia_legends_infobox.jpg", text=(
        "The head of a Cathar, a lion-like people: short dense fur with visible direction, a true feline muzzle with a "
        "dark nose pad, whisker pads and the tips of fangs, eyes with round pupils under a shelf brow, and tufted, "
        "pointed, backswept ears on the upper sides of the head.")),
    "Zygerrian": dict(canon="zygerrian", ref="wookieepedia_zygerrian_slaver_painting.jpg", text=(
        "The head of a Zygerrian, a lean feline people unlike the lion-like Cathar: an angular, near-human face with "
        "hollow cheeks, a heavy furrowed brow, a short flat feline nose and long fangs that show at the lips; two "
        "enormous broad upright cupped ears, each about as tall as the face, with ridged cartilage inside the cup and a "
        "dark horn spur on the leading edge; pale bare skin on the face with short darker fur at the temples and the "
        "back of the skull.")),
    "Taung": dict(folder="taung", canon="taung", ref="wookieepedia_martial_arts_master.jpg", text=(
        "The head of a Taung: a broad, angular, plated skull with heavy bony ridges over the brow and crown sweeping "
        "back into pointed flanges at the temples; a wedge-shaped face narrowing to a pointed, downturned, beak-like "
        "chin; no outer nose; small deep-set eyes, pale and bright in dark sockets under the brow shelf.")),
    "Kubaz": dict(folder="kubaz", canon="kubaz", ref="wookieepedia_infobox.jpg", text=(
        "The head of a Kubaz: a long, stiff, tapering tubular snout angling down from the middle of the face to a blunt "
        "open tip a short way below the jaw, with a regular pattern of dark pits along its flanks; round strapped "
        "goggles with dark lenses covering the eyes; a crest of stiff, spiky, near-white bristles running from the brow "
        "back over the crown; dark mottled skin on the cranium and a lighter snout.")),
    "Sith": dict(folder="Sov_sith", canon="sith_species", ref="wookieepedia_massassi_and_kissai_jmgd.jpg", text=(
        "The head of a Sith of the ancient species: a bald, high-domed cranium with heavy vertical bony ridges on the "
        "forehead and cheeks, a heavy brow, small bright eyes, a broad flat nose, a long bony chin, and a pair of short "
        "fleshy tendrils hanging from the cheekbones to the jaw line.")),
    "Selkath": dict(folder="selkath", canon="selkath", ref="wookieepedia_peex_curando_acolyte.jpg", text=(
        "The head of a Selkath: a large smooth-domed manta-like head, wider than tall, sloping forward into a broad "
        "blunt snout with two nostril pits; small eyes far back on the sides of the head; two thick fleshy lobes hanging "
        "from the corners of the mouth to just below the chin; skin divided into irregular polygonal plates by pale "
        "cracks over the cranium and snout, with a paler wrinkled throat.")),
    "Ithorian": dict(canon="ithorian", ref="wookieepedia_mokshaiz_head_closeup.png", text=(
        "The head of an Ithorian: a wide T-shaped hammer crossbar with a large glossy dark eye on a rounded pod at each "
        "outer end; below the crossbar's middle a broad smooth fleshy column curves down and forward, with no mouth on "
        "the face; leathery, deeply creased hide, the creases heaviest along the crossbar.")),
    "Abednedo": dict(canon="abednedo", ref="wookieepedia_caithrenalli_cgswg.png", text=(
        "The head of an Abednedo: a smooth, bald, elongated dome; two separate raised bulges near the top of the head, "
        "each with a small dark eye on its outer side; a long downward-tapering snout that hangs a little below the jaw "
        "line and ends in a blunt fleshy tip; two long thin tendrils hanging from the underside of the snout; no ears; "
        "skin mottled with fine darker speckles, wrinkled round the eyes and the snout's base.")),
    "Mirialan": dict(canon="mirialan", ref="wookieepedia_luminara_closeup_aotc.jpg", text=(
        "The head of a Mirialan: a fully human face with human eyes, nose, ears and mouth, the lips darkened, and a "
        "bare scalp (hair is a separate layer); near-black facial tattoos made only of small geometric diamonds.")),
    "Bith": dict(canon="bith", ref="wookieepedia_doikk_nats_musician.jpg", text=(
        "The head of a Bith: a huge, hairless, bulbous cranium swelling up and backward past the face, with a vertical "
        "furrow down the middle of the crown and a soft lobe on each side; two very large round glossy lidless black "
        "eyes set low and wide, each with a highlight; no nose and no ears; two vertical wrinkled fleshy folds from "
        "between the eyes down to a small thin-lipped closed mouth; pale waxy skin.")),
    "Trandoshan": dict(canon="trandoshan", ref="wookieepedia_dokk_strassi_liveaction.jpg", text=(
        "The head of a Trandoshan: a broad, heavy reptile skull with a wide flat muzzle and a low ridged crown; no outer "
        "ears; coarse raised overlapping plate-scales; small pointed teeth showing along the closed mouth; small "
        "deep-set eyes with slit pupils; darker mottling on the crown and the ridges.")),
    "Cerean": dict(canon="cerean", ref="wookieepedia_kiadimundi_rots_closeup.png", text=(
        "The head of a Cerean: an ordinary human face with human eyes, nose, ears and mouth under a tall, narrow, bald "
        "cone of a skull that rises straight up from the temples, about as tall again as the face, side-pinched and "
        "tapering to a blunt rounded top, with soft horizontal creases across it.")),
    "Pyke": dict(canon="pyke", ref="wookieepedia_boss_bobf.jpg", text=(
        "The head of a Pyke: a compact rounded skull; large, glossy, solid black, slanted almond eyes set wide on a "
        "broad flat brow; a broad, bulbous, drooping fish-like snout with flat nostril folds above a small downturned "
        "mouth; two fleshy barbels hanging from the upper lip to about the chin; pale wrinkled skin.")),
    "Iktotchi": dict(canon="iktotchi", ref="bloggathehutt_iktotchi_live_action.png", text=(
        "The head of an Iktotchi: a broad, smooth, domed, hairless cranium, wider than a human skull at the temples; two "
        "long, thick, tapering horns growing from the temples and curving forward and down past the jaw, paler than the "
        "skin and faintly streaked; heavy horizontal creases across the brow and long vertical folds in the cheeks; "
        "human-like eyes, nose and mouth, and no eyebrows.")),
    "Sullustan": dict(canon="sullustan", ref="wookieepedia_infobox_niennunb.jpg", text=(
        "The head of a Sullustan: a broad, high, domed bald cranium; the head is widest low down, at two enormous "
        "hanging jowl lobes that run from below the eyes past the jaw line and frame a small pursed mouth; large round "
        "glossy solid-black eyes; large round ears set low, at mouth level, standing out sideways; no nose.")),
    "Pantoran": dict(canon="pantoran", ref="wookieepedia_papanoida_body_shot.png", text=(
        "The head of a Pantoran: a fully human face with human eyes with light irises, a human nose, ears and mouth, "
        "and a bare scalp (hair is a separate layer); a few simple, sparse, near-white facial tattoo marks that read "
        "clearly lighter than the light grey skin.")),
}
VARIANT = {
    "Aqualish": {"Duo": "This individual has two eyes.",
                 "Quad": "This individual has four eyes: a large upper pair and a smaller lower pair directly beneath."},
    "Cathar": {"Male_Head": "A heavy, darker mane worn as thick ropes frames the face and falls to the jaw line.",
               "Female_Head": "A flatter, more human face with a short muzzle and no mane; the scalp fur is short (hair is "
                              "a separate layer)."},
    "Zygerrian": {"Male_Head": "Three short bony spurs hang from the chin.",
                  "Female_Head": "The chin and cheeks are smooth, without spurs."},
    "Kaminoan": {"MaleNormal": "A low fin crest runs front to back along the crown.",
                 "FemaleNormal": "The crown is smooth, without a crest."},
    "Mirialan": {"0": "A lattice of small diamonds on the chin below the lower lip, and one diamond on the forehead.",
                 "1": "A row of small diamonds across each cheekbone, and a short column of diamonds on the chin.",
                 "2": "Small diamonds at the outer corners of the eyes, a cluster on the forehead and a diamond block on "
                      "the chin."},
    "Pantoran": {"0": "Two slanted bars above the brows and one small mark between them.",
                 "1": "One small round mark high on each cheekbone.",
                 "2": "One thin vertical line down from each eye.",
                 "3": "Three short vertical bars on the forehead.",
                 "4": "A small arc over a dot in the middle of the forehead, and a short bar on the chin.",
                 "5": "A curved stripe along each lower cheek.",
                 "6": "A small round mark on the forehead with a short stem to the bridge of the nose, and a dot on each "
                      "cheek.",
                 "7": "A swept bar at each temple and a curved line under each eye.",
                 "8": "One thin wavy line across both cheeks and the bridge of the nose."},
    "Togruta": {"0": "Large near-white patches enclose both eyes and the forehead around a slightly darker central "
                     "face-mask, with two small dark brow bars.",
                "1": "Near-white brow markings, near-white cheek chevrons and a small dark diamond on the forehead.",
                "2": "A swirling near-white pattern sweeps over the cheekbones and up across the brow.",
                "3": "Near-white bars run down the chin and across the brow, with pale crescents under the eyes."},
    "Dathomirian": {
        "Male0": "Bold black tattoo stripes radiate over the whole face and up across the scalp, in a pattern of "
                 "jagged spikes around the eyes and mouth.",
        "Male1": "Black tattoo bands run vertically down the forehead and cheeks and curve back over the scalp.",
        "Male2": "A broad black tattoo mask covers the upper face and scalp, leaving light skin around the eyes and "
                 "a light central stripe down the nose and chin.",
        "Male3": "Thin black tattoo lines fan from the brow over the scalp, with black bars beneath the eyes and on "
                 "the chin.",
        "Female0": "Pale skin with soft smudged dark tattoo shading around the eyes and a few lines on the chin.",
        "Female1": "Pale skin with dark tattoo lines arching over the brows and two vertical lines on the chin.",
        "Female2": "Pale skin with soft dark tattoo shading in sharp wedges below the eyes and a dark lower lip line.",
        "Female3": "Pale skin with a dark tattoo line down the forehead and dark marks fanning from the mouth corners."},
    "Twilek": {"Normal": "The lekku are smooth and evenly toned.",
               "Striped": "The lekku carry soft, irregular, darker mottled blotches (never regular bands)."},
}
SPECIES.update({k: dict(canon=o["canon"], ref=o["ref"], text=o["text"] + OWN.LOOK) for k, o in OWN.OWN.items()})
VARIANT.update(OWN.VARIANT)
# a montral facing drawn fresh: the donor's outlined silhouette is guidance only; `spec` registers the render onto the
# donor's footprint (the reskin validator measures the donor's black outline as part of its width, so an outline-free
# repaint is always about 6% narrower and refused, three times on the north facing)
_MONTRAL_PAINT = ("Painted in neutral greyscale values only: a pale near-white base carrying bold dark grey transverse "
                  "chevron bands across the montrals and the lekku, with soft matte painted shading and soft visible "
                  "brushwork, because the game tints the picture with the pawn's skin colour. Transparent background; "
                  "the head itself is absent, the space where it sits is empty canvas. The attached picture shows the "
                  "shape and placement to follow.")
FRESH_ATTACHMENT = {
    "north": ("Togruta montrals and lekku seen from directly behind, drawn alone as a RimWorld head attachment: two "
              "thick hollow montral cones rising up and outward from the top of the skull, joined across the crown, "
              "and the thick third lek hanging straight down from the back of the skull to a rounded point, with the "
              "two forward lekku showing at the sides. " + _MONTRAL_PAINT),
    "south": ("Togruta montrals and lekku seen from the front, drawn alone as a RimWorld head attachment: two thick "
              "hollow montral cones rising up and outward from the top of the skull, joined across the brow line, and "
              "two lekku hanging down at the sides of the face. " + _MONTRAL_PAINT),
    "east": ("Togruta montrals and lekku seen in right-facing side profile, drawn alone as a RimWorld head attachment: "
             "the montral sweeping up and back from the top of the skull, and the lekku hanging down behind the jaw. "
             + _MONTRAL_PAINT),
}
# Genes that draw a part the redrawn head paints itself. cmd_wire takes them off the xenotype once every head of the
# species is redrawn: before that the donor head still needs them, after it the part shows twice.
# A gene that draws a part the new heads leave out (Dathomirian horns, Gungan ears, Togruta montrals) is not listed.
PAINTED_PARTS = {
    "Bothan": {"RSW_RimMandrakeBothan": ("Outland_ElvenEars",)},
    "Cathar": {"RSW_RimMandrakeCathar": ("Ears_Pointed",)},
    "Gungan": {"RSW_RimMandrakeGungan": ("RSW_GunganEars",)},
    "Selkath": {"RSW_RimMandrakeSelkath": ("RSW_Beard_fishmouth",)},
    "Sith": {"RSW_RimMandrakeSithKissai": ("RSW_Beard_chintendril",),
             "RSW_RimMandrakeSithMassassi": ("Outland_FaceTendrils",)},
    "Sullustan": {"RSW_RimMandrakeSullustan": ("RSW_Eyes_Big", "Outland_Ears_Large")},
    "Taung": {"RSW_RimMandrakeTaung": ("RSW_FacialRidges_bumpy", "RSW_Brow_pointy", "RSW_Headbone_taung",
                                       "RSW_Ears_smallwebbed", "RSW_Eyes_BigYellow")},
    "Zygerrian": {"RSW_RimMandrakeZygerrian": ("RSW_Ears_BigCat", "RSW_Beard_chinspines")},
}
GENDER_TEXT = {"Male": "A male: a broader jaw and heavier brow.", "Female": "A female: finer, narrower features.",
               "None": ""}


# ---------------------------------------------------------------------------------------------------------- sets
def sets() -> list[dict]:
    """Every slot in scope, read from the defs (never a hand list): subject, def, texPath, module, species."""
    out = []
    folders = {v.get("folder") or k: k for k, v in SPECIES.items()}
    drawn = None
    for h in ET.parse(HEADS_XML).getroot().findall("HeadTypeDef"):
        gp = h.findtext("graphicPath") or ""
        m = HEAD_SLOT.match(gp)
        sp = folders.get(m.group(2)) if m else None
        if not sp or (m.group(1) == HEAD_DIR_SWX) != ("folder" in SPECIES[sp]):
            continue
        if "folder" in SPECIES[sp]:      # the SWX tree also holds heads no xenotype draws
            drawn = drawn_heads() if drawn is None else drawn
            if h.findtext("defName") not in drawn:
                continue
        stem = m.group(3)
        gender = h.findtext("gender") or "None"
        if "folder" in SPECIES[sp]:
            variant = gender if gender != "None" else "Head"
        else:
            variant = re.sub(r"^(Male|Female)_", r"\1", stem).replace(sp, "").replace("_", "") or "Head"
        out.append(dict(subject=f"RSW_{sp}__{variant}", target_def=h.findtext("defName"), tex=gp, module="head",
                        species=sp, gender=gender, variant=variant))
    out.append(dict(subject="RSW_Togruta__Montrals", target_def="RSW_TogrutaMontrals", tex=MONTRALS,
                    module="attachment", species="Togruta", gender="None", variant="Montrals"))
    return out + OWN.sets()


HEAD_SLOT = re.compile(f"({re.escape(HEAD_DIR)}|{re.escape(HEAD_DIR_SWX)})" + r"/(\w+)/(\w+)$")


def drawn_heads() -> set:
    """defNames of the HeadTypeDefs that a gene of some xenotype of ours forces."""
    genes = {g.findtext("defName"): g for g in ET.parse(GENES_XML).getroot().findall("GeneDef")}
    used = {li.text.strip() for x in sorted(XENOTYPES.glob("*.xml")) for li in ET.parse(x).getroot().iterfind(
        "XenotypeDef/genes/li") if li.text}
    return {li.text.strip() for g in used if g in genes for li in genes[g].iterfind("forcedHeadTypes/li") if li.text}


def unscoped() -> list[str]:
    """Donor head slots a xenotype of ours draws that sets() does not hold: owed work nobody described yet."""
    have, drawn = {s["target_def"] for s in sets()}, drawn_heads()
    return sorted(h.findtext("defName") for h in ET.parse(HEADS_XML).getroot().findall("HeadTypeDef")
                  if HEAD_SLOT.match(h.findtext("graphicPath") or "") and h.findtext("defName") in drawn - have)


def redrawn_sets() -> list[dict]:
    """The sets whose installed pictures are all ours: none is a donor's bytes."""
    donor = donor_shas()
    return [s for s in sets() if all((p := TEX / f"{s['tex']}_{f}.png").is_file() and sha(p) not in donor for f in FACINGS)]


SKIN_OFF = re.compile(r"\s*<(useSkinShader)>false</\1>|\s*<(shaderType)>CutoutComplex</\2>")
HEAD_BLOCK = re.compile(r"<HeadTypeDef\b[^>]*>.*?</HeadTypeDef>", re.S)


def head_names(block: str) -> list[str]:
    """The defName and the Name of one HeadTypeDef block."""
    return re.findall(r"<defName>\s*(\w+)", block) + re.findall(r'^<HeadTypeDef[^>]*?\bName="(\w+)"', block)


def skin_defs(heads: str, redrawn: set | None = None) -> set:
    """Names of the head defs that must draw with the skin shader: every redrawn head (it is greyscale and has no colour
    mask), and an abstract base when every head built on it is redrawn. SKIN_BASES are always in."""
    redrawn = {s["target_def"] for s in redrawn_sets() if s["module"] == "head" and not s.get("own")} if redrawn is None else redrawn
    children = {}
    for b in HEAD_BLOCK.findall(heads):
        parent = re.match(r'<HeadTypeDef[^>]*ParentName="(\w+)"', b)
        for n in re.findall(r"<defName>\s*(\w+)", b):
            children.setdefault(parent.group(1) if parent else "", set()).add(n)
    return set(SKIN_BASES) | redrawn | {p for p, c in children.items() if p and c <= redrawn}


def by_subject(names) -> list[dict]:
    allv = sets()
    if not names:
        return allv
    known = {s["subject"]: s for s in allv}
    bad = [n for n in names if n not in known]
    if bad:
        raise SystemExit(f"unknown subject(s): {bad}; `list` names them")
    return [known[n] for n in names]


@functools.lru_cache(maxsize=1)         # one lookup per run: the feeder asks for the folder 300 times
def data() -> Path:
    r = subprocess.run([sys.executable, str(Path.home() / "dev/Lodestar/bin/lib/agent_storage.py")],
                       capture_output=True, text=True, timeout=30)   # hang guard: the helper prints one line
    if r.returncode or not r.stdout.strip():
        raise SystemExit("agent storage root unknown (agent_storage.py failed)")
    d = Path(r.stdout.strip()) / "rimmandrake" / "species_heads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def job_base(s: dict, rnd: int) -> str:
    return f"sphead_{s['species']}_{s['variant']}_v{rnd}"


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------------------------------------- check
def donor_shas() -> set:
    return {r["sha"] for r in json.loads(PROVENANCE.read_text())["rows"]}


def verdict_for(subject: str) -> dict | None:
    """The newest delegated verdict file of a subject, read (None when there is none)."""
    hits = sorted(glob.glob(str(DELEGATED / "*" / f"{subject}__*.json")), key=os.path.getmtime)
    return json.loads(Path(hits[-1]).read_text()) if hits else None


def accepted_shas(subject: str) -> dict:
    """{facing: sha256} of the pictures an ACCEPT judged for this subject, over every run's decision log."""
    out = {}
    for f in sorted(RUNS.glob("*/decisions.jsonl"), key=os.path.getmtime):
        for line in f.read_text().splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("subject") == subject and d.get("decision") == "ACCEPT":
                out = dict(d.get("source_sha256") or {})
    return out


def ruled_shas(tex: str) -> dict:
    """{facing: sha256} of the pictures `install --ruled` put in place for this slot (a judge's ruling on an escalated
    set): the latest live event of each facing in the art ledger, when its --why names a verdict file of decision RULED
    whose source_sha256 is that very picture."""
    last = {}
    for shard in sorted(ART_EVENTS.glob("*.jsonl")):
        for line in shard.read_text().splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            for f in FACINGS:
                if e.get("type") == "live" and e.get("rel") == f"{tex}_{f}.png":
                    last[f] = (e.get("ts") or "", e)
    out = {}
    for f, (_, e) in last.items():
        why = e.get("why") or ""
        tok = why[len(DELEGATED_ART):].split() if why.startswith(DELEGATED_ART) else []
        vf = REPO / tok[0] if tok else None
        try:
            v = json.loads(vf.read_text()) if vf and vf.is_file() else {}
        except ValueError:
            v = {}
        if v.get("decision") == RULED_DECISION and (v.get("source_sha256") or {}).get(f) == e.get("sha"):
            out[f] = e.get("sha")
    return out


def check_rows() -> list[dict]:
    """One row per set: what holds and what does not. Every reading is from disk; a file that cannot be read is
    UNMEASURED, never a pass."""
    sys.path.insert(0, str(ART_EVAL))
    import head_truth as HT
    import policy as P
    limits = P.load_template("head")["gate"]
    donors = donor_shas()
    rows = []
    for s in sets():
        files = {f: TEX / f"{s['tex']}_{f}.png" for f in FACINGS}
        miss = [f for f, p in files.items() if not p.is_file()]
        if miss:
            rows.append(dict(subject=s["subject"], state="UNMEASURED", why=f"missing {miss}"))
            continue
        why = []
        if any(sha(p) in donors for p in files.values()):
            why.append("donor bytes")
        acc, ruled = accepted_shas(s["subject"]), ruled_shas(s["tex"])
        unjudged = [f for f, p in files.items() if sha(p) not in (acc.get(f), ruled.get(f))]
        if unjudged:
            why.append(f"no ACCEPT or ruling judged the installed {'/'.join(unjudged)}")
        t = HT.truth({"template": "head", "module": "attachment" if s["module"] == "attachment" else "head",
                      "skin_tint": True, "species": s["species"], "images": {f: str(p) for f, p in files.items()}},
                     limits)
        grey = (t or {}).get("measured", {})
        if t is None or t["verdict"] == "UNMEASURED":
            rows.append(dict(subject=s["subject"], state="UNMEASURED", why="head_truth could not read it"))
            continue
        if any(fl.get("code") == "SKIN_NOT_GREY" for fl in t.get("flags", [])):
            why.append("not greyscale")
        masks = [m for f in FACINGS if (m := TEX / f"{s['tex']}_{f}m.png").is_file()]
        if masks:
            why.append(f"{len(masks)} colour mask(s) still beside it")
        rows.append(dict(subject=s["subject"], state="MET" if not why else "UNMET", why="; ".join(why),
                         measured=grey))
    # the shader: a redrawn Togruta/Dathomirian head and the montrals take the body's skin colour
    heads = HEADS_XML.read_text()
    blocks = {n: b for b in HEAD_BLOCK.findall(heads) for n in head_names(b)}
    wanted = skin_defs(heads)
    for base in [*SKIN_BASES, *sorted(n for n in wanted - set(SKIN_BASES) if SKIN_OFF.search(blocks.get(n, "")))]:
        bad = base not in blocks or bool(SKIN_OFF.search(blocks[base]))
        rows.append(dict(subject=base, state="UNMET" if bad else "MET",
                         why="skin shader still overridden (useSkinShader false / CutoutComplex)" if bad else ""))
    genes = GENES_XML.read_text()
    m = re.search(r"<defName>RSW_TogrutaMontrals</defName>.*?</GeneDef>", genes, re.S)
    ok = m is not None and "<colorType>Skin</colorType>" in m.group(0) and "<useSkinShader>true</useSkinShader>" in m.group(0)
    rows.append(dict(subject="RSW_TogrutaMontrals (gene)", state="MET" if ok else "UNMET",
                     why="" if ok else "montrals not drawn in the skin colour with the skin shader"))
    rows.append(montral_height_row())
    return rows


def montral_height_row() -> dict:
    """The outcome check of RIMMANDRAKE_REDRAW_MONTRALS_TALLER_CANON_HEIGHT: the installed montral tips stand about
    CANON_RISE head heights above the installed Togruta crown on every facing. UNMEASURED when a picture is missing."""
    from PIL import Image
    tex = next(x["tex"] for x in sets() if x["module"] == "attachment")
    rise = {}
    for f in FACINGS:
        p = TEX / f"{tex}_{f}.png"
        try:
            crown, hh = togruta_crown(f)
            box = alpha_box(Image.open(p).convert("RGBA").resize((CANVAS, CANVAS)))
        except (SystemExit, OSError) as e:
            return dict(subject="RSW_TogrutaMontrals (canon height)", state="UNMEASURED", why=f"{f}: {e}")
        if not box:
            return dict(subject="RSW_TogrutaMontrals (canon height)", state="UNMEASURED", why=f"{f}: blank picture")
        rise[f] = (crown - box[1]) / hh
    low = {f: r for f, r in rise.items() if r < CANON_RISE - CANON_RISE_TOL}
    return dict(subject="RSW_TogrutaMontrals (canon height)", state="UNMET" if low else "MET",
                why="; ".join(f"{f} tips {r:.2f} head heights above the crown (canon {CANON_RISE})"
                              for f, r in low.items()), measured={f: round(r, 3) for f, r in rise.items()})


def cmd_check(a) -> int:
    try:
        rows = check_rows()
    except Exception as e:                 # noqa: BLE001 — a check that cannot read says so, exit 2
        print(f"COULD NOT LOOK: {type(e).__name__}: {e}")
        return 2
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        for r in rows:
            print(f"{r['state']:10s} {r['subject']:34s} {r['why']}")
    n = {k: sum(r["state"] == k for r in rows) for k in ("MET", "UNMET", "UNMEASURED")}
    print(f"{n['MET']} met, {n['UNMET']} unmet, {n['UNMEASURED']} unmeasured of {len(rows)}")
    return 2 if n["UNMEASURED"] else (1 if n["UNMET"] else 0)


def cmd_list(a) -> int:
    for s in sets():
        print(f"{s['subject']:30s} {s['module']:10s} {s['target_def']:28s} {s['tex']}")
    return 0


# ---------------------------------------------------------------------------------------------------------- file
def prompt_for(s: dict) -> str:
    if s["module"] == "attachment":
        return ("Repaint this Togruta montrals-and-lekku head attachment as realistic painted art on exactly the same "
                "silhouette, position and size as the reference picture: two thick hollow montral cones sweeping up "
                "and outward from the top of the skull, and the lekku hanging at the sides. Paint them in neutral "
                "greyscale values only: a pale near-white base carrying bold dark grey transverse chevron bands that "
                "point up the montrals and run across the lekku, with soft matte shading, because the game tints the "
                "picture with the pawn's skin colour. The painted shape spans the full width and height of the reference "
                "silhouette, its outer edges exactly where the reference's edges are. The head itself stays empty, "
                "transparent canvas.")
    sp = SPECIES[s["species"]]
    var = VARIANT.get(s["species"], {})
    vt = var.get(s["variant"]) or var.get(s["variant"][-1:]) or var.get(re.sub(r"^(Male|Female)", "", s["variant"]), "")
    return " ".join(x for x in (COMMON, sp["text"], GENDER_TEXT.get(s["gender"], ""), vt) if x)


def judge_fix(run: str, subject: str) -> str:
    """The regen request the judge wrote for a subject in a run ('' when it wrote none)."""
    p = RUNS / run / "decisions.jsonl"
    req = ""
    if p.is_file():
        for line in p.read_text().splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("subject") == subject and d.get("regen"):
                r = d["regen"].get("request") or ""
                # the runner's request is a structured edit list (rm-art-eval/regen@v1) or, from the code gate, text
                req = (" ".join(e.get("change", "") for e in r.get("edits", []) if e.get("change"))
                       if isinstance(r, dict) else str(r))
    # a job draws one facing: fill_queue refuses a prompt that asks for a set ("three facings"), and a judge writes
    # its request about the whole set
    req = re.sub(r"\b(all |the |its )*(three|four|3|4) (facings|views)\b|\ball facings\b", "every view", req, flags=re.I)
    # filing reads "top down" and "overhead" as a camera above the subject
    req = re.sub(r"\btop-down\b", "from above", req, flags=re.I)
    return re.sub(r"\boverhead\b", "above the head", re.sub(r"\btop down\b", "top, down", req, flags=re.I), flags=re.I)


def row_for(s: dict, rnd: int, from_run: str | None, fix: str = "") -> dict:
    sp = SPECIES[s["species"]]
    row = dict(id=job_base(s, rnd), rimflow_item_id=ITEM, prompt=prompt_for(s), canvas_w=CANVAS, canvas_h=CANVAS,
               facings=list(FACINGS), priority=20, background="transparent", target_def=s["target_def"],
               target_texpath=s["tex"], install_to=f"{MOD}/Textures/{s['tex']}_{{facing}}.png",
               biome_neutral=True, drawsize=1.0,
               oversize_reason="a head texture draws on the 1.5-cell head mesh; the shipped species heads are 512 px",
               style_notes=("Greyscale only (the skin shader tints it). Realistic painted natural-history rendering, "
                            "soft painted edges, never cartoonish, never cute, no outlines."))
    if s.get("own"):        # its HeadTypeDef is written when the pictures stand (species_heads_own.py wire)
        row["no_subject"] = f"the first head of the {s['species']} of our own; {row.pop('target_def')} is written with it"
        row["drawsize"] = 1.5
    if s["module"] == "attachment":
        row["reference"] = f"{REMOTE_CLONE}/{MOD}/Textures/{s['tex']}_{{facing}}.png"
    elif sp.get("ref"):
        row["canon_reference"] = f"{REMOTE_CLONE}/design/RimStarWars/canon_references/{sp['canon']}/{sp['ref']}"
    if from_run:
        fix = " ".join(x for x in (judge_fix(from_run, s["subject"]), fix) if x)
        row["source_run"] = from_run
    if fix:     # a code-gate FLAG never reaches a judge, so it writes no regen request: the refile names the fault
        row["prompt"] += " " + fix
    return row


def remote(cmd: str, stdin: str | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    # hang guard: filing 28 rows on Archmagi takes about a minute; a dead ssh must not hold the run for ever
    return subprocess.run(ARCHMAGI + [cmd], input=stdin, capture_output=True, text=True, timeout=timeout)


CANON_HEIGHT_TEXT = ("The montral cones are tall, as the reference picture shows them: they rise high above the skull, "
                     "about two-thirds of a head height above the crown, tapering to points; keep that full height.")


def canon_guide(s: dict, out: Path) -> dict:
    """{facing: path}: the installed montrals registered onto the canon footprint (register with the canon tip line),
    the silhouette a --canon-height round repaints."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for f in FACINGS:
        im = register(Image.open(TEX / f"{s['tex']}_{f}.png").convert("RGBA"), donor_box(s, f), tip=canon_tip(f),
                      crown=togruta_crown(f)[0])
        res[f] = out / f"{s['subject']}_guide_{f}.png"
        im.save(res[f])
    return res


def send_file(local: Path, dest: str) -> bool:
    """Copy one file to `dest` on Archmagi; False when it did not arrive."""
    r = subprocess.run(ARCHMAGI + [f"mkdir -p {os.path.dirname(dest)} && cat > {dest}"],
                       input=Path(local).read_bytes(), capture_output=True, timeout=300)   # hang guard: a 512 px png
    if r.returncode:
        print("COULD NOT SEND", local, "to Archmagi:", r.stderr.decode(errors="replace").strip()[-300:])
    return r.returncode == 0


def cmd_file(a) -> int:
    todo = by_subject(a.subjects)
    rows = [row_for(s, a.round, a.from_run, a.fix or "") for s in todo]
    guides = {}
    if a.canon_height:      # the montrals repaint a guide already at canon height (the donor footprint is 0.40)
        if any(s["module"] != "attachment" for s in todo):
            raise SystemExit("--canon-height reshapes the montrals attachment only; name RSW_Togruta__Montrals")
        for s in todo:
            for f, g in canon_guide(s, data() / "guides" / f"v{a.round}").items():
                dest = f"{REMOTE_ROWS}/guides_v{a.round}/{Path(g).name}"
                if not send_file(g, dest):
                    return 2
                guides[(s["subject"], f)] = dest
        for r in rows:
            r["prompt"] += " " + CANON_HEIGHT_TEXT
    # a reference row repaints each facing from its own donor facing: expand {facing} per row (fill_queue takes one
    # reference per row), so the attachment files one row per facing
    want = tuple(a.facings.split(",")) if a.facings else FACINGS
    flat = []
    for r, s in zip(rows, todo):
        if "{facing}" in r.get("reference", ""):
            for f in want:
                one = dict(r, id=f"{r['id']}_{f}", facings=[], reference=r["reference"].format(facing=f),
                           install_to=r["install_to"].format(facing=f))
                if a.canon_height:
                    one["reference"] = guides[(s["subject"], f)]
                if a.fresh:      # the donor facing as anatomy guidance, not a reskin target (no outline to span)
                    one["canon_reference"] = one.pop("reference")
                    one["prompt"] = FRESH_ATTACHMENT[f]
                flat.append(one)
        else:
            if want != FACINGS:      # a fresh head is one east master + derived views: refile the whole set
                raise SystemExit("--facings applies to a repainted attachment only; a head refiles every facing")
            flat.append(r)
    name = f"rows_v{a.round}_{len(flat)}.json"
    local = data() / name
    local.write_text(json.dumps(flat, indent=1))
    print(f"{len(flat)} rows -> {local}")
    r = remote(f"mkdir -p {REMOTE_ROWS} && cat > {REMOTE_ROWS}/{name}", json.dumps(flat))
    if r.returncode:
        print("COULD NOT SEND rows to Archmagi:", r.stderr.strip()[-300:])
        return 2
    cmd = (f"cd {REMOTE_CLONE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input {REMOTE_ROWS}/{name}"
           + (" --dry-run" if a.dry_run else ""))
    r = remote(cmd)
    print((r.stdout + r.stderr).strip()[-6000:])
    return r.returncode


# ---------------------------------------------------------------------------------------------------------- status/fetch
def job_ids(s: dict, rnd: int) -> dict:
    b = job_base(s, rnd)
    return {f: f"{b}_{f}" for f in FACINGS}


def queue_states(ids: list[str]) -> dict:
    script = ("import os,sys,json\nq=sys.argv[1]\nout={}\nfor i in sys.argv[2:]:\n"
              "  st='absent'\n  for d in ('done','failed','active','pending'):\n"
              "    if os.path.isfile(os.path.join(q,d,i+'.json')) or os.path.isfile(os.path.join(q,d,i+'.manifest.json')):\n"
              "      st=d;break\n  if st=='done' and not os.path.isfile(os.path.join(q,'_artsrc',i,i+'.png')): st='done-no-png'\n"
              "  out[i]=st\nprint(json.dumps(out))\n")
    r = remote("python3 - " + REMOTE_QUEUE + " " + " ".join(ids), script, timeout=300)
    if r.returncode:
        raise SystemExit(f"COULD NOT LOOK at the queue on Archmagi: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def cmd_status(a) -> int:
    todo = by_subject(a.subjects)
    ids = [j for s in todo for j in job_ids(s, a.round).values()]
    st = queue_states(ids)
    from collections import Counter
    print(dict(Counter(st.values())))
    for s in todo:
        print(f"{s['subject']:30s} " + " ".join(f"{f}={st[j]}" for f, j in job_ids(s, a.round).items()))
    return 0 if all(v in ("done", "failed") for v in st.values()) else 1


def cmd_fetch(a) -> int:
    todo = by_subject(a.subjects)
    ids = [j for s in todo for j in job_ids(s, a.round).values()]
    st = queue_states(ids)
    out = data() / "renders"
    out.mkdir(exist_ok=True)
    got = [i for i in ids if st[i] == "done" and not (out / f"{i}.png").is_file()]
    for i in got:
        r = subprocess.run(ARCHMAGI + [f"cat {REMOTE_QUEUE}/_artsrc/{i}/{i}.png"], capture_output=True, timeout=300)
        if r.returncode or not r.stdout:
            print(i, "COULD NOT FETCH")
            continue
        (out / f"{i}.png").write_bytes(r.stdout)
    print(f"fetched {len(got)}; {sum((out / f'{i}.png').is_file() for i in ids)} of {len(ids)} here")
    return 0


# ---------------------------------------------------------------------------------------------------------- spec
SKIN_WHITE = 245        # the 97th percentile of the vanilla Core heads and bodies (MEASURED 2026-12-21)
SCALE_FACING = 1.2      # a side or back view may be scaled this much to stand level with the front
HAZE = 10               # alpha at or below it is what background removal left behind, invisible in play


def peak(paths) -> float:
    """The lit tone of a set: the 97th percentile of luminance over its opaque pixels, all views together."""
    from PIL import Image
    hist = [0] * 256
    for p in paths:
        im = Image.open(p).convert("RGBA")
        solid = im.getchannel("A").point(lambda a: 255 if a > 200 else 0)
        hist = [a + b for a, b in zip(hist, im.convert("L").histogram(solid))]
    need, seen = 0.97 * sum(hist), 0
    for v, n in enumerate(hist):
        seen += n
        if n and seen >= need:
            return float(v)
    raise ValueError("a set with no opaque pixel has no tone")


def level_gain(paths, white: float = SKIN_WHITE) -> float:
    """One gain for a whole set, so its views keep their tone to each other. A head painted darker than the vanilla
    near-white takes the skin colour darker than the body under it."""
    return min(max(white / max(peak(paths), 1.0), 0.6), 1.6)


def grey(src: Path, dst: Path, gain: float = 1.0) -> None:
    """Flatten to neutral grey (luminance) times `gain`: the skin shader multiplies hue into every skin tone. Alpha is
    kept, except the haze."""
    from PIL import Image
    im = Image.open(src).convert("RGBA")
    l = im.convert("L").point(lambda v: min(255, round(v * gain)))
    out = Image.merge("RGBA", (l, l, l, im.getchannel("A").point(lambda a: 0 if a <= HAZE else a)))
    out.save(dst)


def opaque_corners(p: Path) -> bool:
    """True when a corner of the picture is opaque: a transparent job came back on a backdrop."""
    from PIL import Image
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    return any(im.getpixel(xy)[3] > 16 for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)))


def alpha_box(im, thr: int = 32):
    """(l, t, r, b) in px of the pixels at alpha >= thr, or None for a blank picture."""
    return im.getchannel("A").point(lambda v: 255 if v >= thr else 0).getbbox()


def donor_box(s: dict, facing: str):
    """The donor picture's footprint for a facing: the box an attachment must fill to sit on the head mesh as before.
    Read from the store copy of the donor bytes recorded by species_heads_provenance.json (the file in src/ may be ours
    by now)."""
    from PIL import Image
    rel = f"OR/{s['tex'].split('RimMandrakeSW/OR/', 1)[1]}_{facing}.png"
    row = next((r for r in json.loads(PROVENANCE.read_text())["rows"] if r["ours"] == rel), None)
    if row is None:
        raise SystemExit(f"no donor record for {rel}")
    return alpha_box(Image.open(io.BytesIO(donor_bytes(f"{MOD}/Textures/{s['tex']}_{facing}.png", row["sha"])))
                     .convert("RGBA"))


def donor_bytes(path: str, want: str) -> bytes:
    """The donor picture's bytes: the art store's copy, else the file in src/ while it is still the donor, else the
    newest commit that held those bytes at that path. Raises when none of the three holds them."""
    sys.path.insert(0, str(HERE))
    import artledger as L
    try:
        b = L.store_path(want).read_bytes()
        if hashlib.sha256(b).hexdigest() == want:
            return b
    except OSError:
        pass
    p = REPO / path
    if p.is_file() and sha(p) == want:
        return p.read_bytes()
    revs = subprocess.run(["git", "log", "--format=%H", "--", path], cwd=REPO, capture_output=True, text=True,
                          timeout=120).stdout.split()        # hang guard: a path's log is a few commits
    for c in revs:
        r = subprocess.run(["git", "show", f"{c}^:{path}"], cwd=REPO, capture_output=True, timeout=120)
        if r.returncode == 0 and hashlib.sha256(r.stdout).hexdigest() == want:
            return r.stdout
    raise SystemExit(f"donor bytes {want[:12]} of {path} not found (art store, src, git)")


def togruta_crown(facing: str) -> tuple[int, int]:
    """(crown y, head height) in px of the installed Togruta heads for a facing: the median alpha box over every head of
    the Togruta folder, the line the montrals rise from. SystemExit 'could not look' when no head is there to read."""
    from PIL import Image
    import statistics
    boxes = [alpha_box(Image.open(p).convert("RGBA").resize((CANVAS, CANVAS)))
             for p in sorted((TEX / HEAD_DIR / "Togruta").glob(f"*_{facing}.png"))]
    boxes = [b for b in boxes if b]
    if not boxes:
        raise SystemExit(f"could not look: no installed Togruta head ({facing}) under {TEX / HEAD_DIR / 'Togruta'} "
                         "(a slim clone holds no media: scratch_clone.py shape . --full)")
    return (round(statistics.median(b[1] for b in boxes)), round(statistics.median(b[3] - b[1] for b in boxes)))


def canon_tip(facing: str) -> int:
    """The y the montral tips reach at canon height: CANON_RISE head heights above the installed Togruta crown."""
    crown, hh = togruta_crown(facing)
    return round(crown - CANON_RISE * hh)


def register(im, box, tip: int | None = None, crown: int | None = None):
    """Scale and move the picture so its footprint matches `box` (the donor's) in width and base: the same width, the
    bottom edge on the box's bottom, centred across it, the height the picture's own, clamped only to the canvas.
    With `tip` and `crown` (the canon footprint), the rows above the crown line are then resized in height only so the
    tips land on `tip`: the montrals rise to canon height while the lekku, the face opening and the cones' widths stay
    where the donor registration put them (the plain registration left the r7 tips 0.40 head heights above the crown)."""
    from PIL import Image
    if im.size != (CANVAS, CANVAS):
        im = im.resize((CANVAS, CANVAS), Image.LANCZOS)
    have = alpha_box(im)
    if not have or not box:
        return im
    hw, hh = have[2] - have[0], have[3] - have[1]
    bw = box[2] - box[0]
    k = min(bw / hw, box[3] / hh)       # never taller than the room above the donor's base
    part = im.crop(have).resize((max(1, round(hw * k)), max(1, round(hh * k))), Image.LANCZOS)
    out = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    out.alpha_composite(part, (round((box[0] + box[2] - part.width) / 2), box[3] - part.height))
    if tip is None or crown is None:
        return out
    top = alpha_box(out)[1]
    if top >= crown or not 0 <= tip < crown:
        return out
    upper = out.crop((0, top, CANVAS, crown)).resize((CANVAS, crown - tip), Image.LANCZOS)
    canon = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    canon.paste(out.crop((0, crown, CANVAS, CANVAS)), (0, crown))
    canon.paste(upper, (0, tip))
    return canon


def refit_args(viol: list[str], given: list[str]) -> list[str] | None:
    """The arguments that answer the fit's violations, or None when it has none it can answer: each view is its own
    drawing, so a side or back skull a little smaller or bigger than the front is scaled level (up to SCALE_FACING), and a
    profile a little wider than the front is squeezed (down to fit_head_canvas.SQUEEZE_MIN). Beyond that: repaint."""
    out, answered = list(given), False
    for v in viol:
        if m := re.fullmatch(r"(east|north) skull height vs south: ([\d.]+) \(limit ([\d.]+)\)", v):
            f, got, lim = m.group(1), float(m.group(2)), float(m.group(3))
            k = round(lim / got * (1.03 if got < 1 else 0.97), 3)     # past the limit: the skull is measured again after
            if f"{f}=" in " ".join(given) or not 1 / SCALE_FACING <= k <= SCALE_FACING:
                return None
            out += ["--facing-scale", f"{f}={k}"]
            answered = True
        elif m := re.fullmatch(r"east side skull wider than front: ([\d.]+) \(limit ([\d.]+)\)", v):
            k = round(float(m.group(2)) * 0.99 / float(m.group(1)), 3)
            if "--squeeze-x" in given or k < 0.93:
                return None
            if not any("skull height" in x for x in viol):      # level first: the scale changes this width
                out += ["--squeeze-x", f"east={k}"]
                answered = True
        elif not re.match(r"north (skull width vs south|too narrow)|(east|north) skull too short", v):       # these follow the scale; any other cannot
            return None
    return out if answered else None


def fit_set(s: dict, files: dict, out: Path) -> dict:
    """The fitted (or, for an attachment, the canvas-checked) facings."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    stem = s["subject"]
    if s["module"] == "attachment":
        res = {}
        for f, p in files.items():
            crown = togruta_crown(f)[0]
            im = register(Image.open(p).convert("RGBA"), donor_box(s, f), tip=canon_tip(f), crown=crown)
            print(f"  fit {stem} {f}: tips on y={alpha_box(im)[1]} (canon {canon_tip(f)}, crown {crown})")
            q = out / f"{stem}_{f}.png"
            im.save(q)
            res[f] = str(q)
        return res
    cmd = [sys.executable, str(HERE / "fit_head_canvas.py"), "fit", "--stem", stem, "--species", s["species"], "--out", str(out),
           str(files["south"]), str(files["east"]), str(files["north"])]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)   # hang guard: a fit is ~2 s
    given = []
    for _ in range(3):          # a facing scaled level can need the squeeze after it
        more = refit_args(re.findall(r"^\s*! (.+)$", r.stdout, re.M), given)
        if more is None:
            break
        given = more
        r = subprocess.run(cmd + given, capture_output=True, text=True, timeout=300)
        print(f"  fit {stem}: again with {' '.join(given)}")
    print(f"  fit {stem}: rc {r.returncode} " + " | ".join(r.stdout.strip().splitlines()[-4:]))
    res = {f: str(out / f"{stem}_{f}.png") for f in FACINGS}
    if not all(Path(p).is_file() for p in res.values()):
        raise SystemExit(f"{stem}: the fit wrote nothing ({r.stdout[-300:]} {r.stderr[-300:]})")
    return res


def canon_card(s: dict) -> dict | None:
    """The canon lines a head card answers. The species entry is written for the whole pawn: lines about the body,
    or about what another layer draws (Togruta montrals/lekku on the head card; the face on the montrals card), move to
    Engine limits with the reason, never silently dropped."""
    sys.path.insert(0, str(ART_EVAL))
    import cards as C
    c = C.canon_for(f"RSW_{SPECIES[s['species']]['canon']}")
    if not c:
        return None
    must, lim = [], list(c.get("engine_limits") or [])
    for line in c["must_show"]:
        low = line.lower()
        other_layer = (s["species"] == "Togruta" and s["module"] == "head" and ("montral" in low or "lek" in low)
                       and not low.startswith("negative"))
        body = any(w in low for w in ("toes", "per foot", "fingers", "body plan: tall humanoid", "barrel-chested",
                                      "no tail", "cloth", "1.4–1.6"))
        colour = low.startswith("colour layout")
        if s["module"] == "attachment":
            if "montral" in low or "lek" in low or low.startswith("realistic") or low.startswith("negative"):
                must.append(line)
            else:
                lim.append(f"(the face and body are drawn by other layers, not this attachment) {line}")
        elif other_layer:
            lim.append(f"(drawn on the montrals attachment RSW_TogrutaMontrals, judged on its own card) {line}")
        elif body:
            lim.append(f"(a body trait: the head card cannot show it) {line}")
        elif colour:
            lim.append(f"(skin hue comes from the pawn's skin colour through the skin shader; the head is painted in "
                       f"values, template head item 4) {line}")
        else:
            must.append(line)
    if s["module"] == "head":
        lim.append("(head canvas) the picture is a head alone, painted in greyscale: a claim about the neck, body, limbs, "
                   "hands, wings, height or clothing is outside it, and a named hue comes from the pawn's skin colour")
    if s["species"] in ("Twilek", "Gungan") and s["module"] == "head":
        lim.append("(head canvas) an appendage may hang only about a quarter of a head below the chin "
                   "(src/RimMandrake/Utils/art/head_envelope.json appendage_below_chin_max): lekku or haillu longer than "
                   "that cannot be drawn on the head layer, so their canon length down the back or chest is not shown")
    if s["module"] == "attachment":
        lim.append("(head canvas) the montrals and lekku are one picture on the head's 512 px canvas, which ends a short "
                   "way below the chin: the lekku end at the bottom of that canvas, where the shipped attachment's end, "
                   "so their canon length past the shoulders and down the chest is not shown")
    return dict(c, must_show=must, engine_limits=lim)


def head_reference(montral_files: dict, out: Path) -> dict:
    """The montrals drawn over the redrawn Togruta head (the fitted Female0 when it exists, else the shipped head), one
    picture per facing: the {label: file} composite an attachment card strips into its head_reference panel (a single
    path string is read as a list of characters by the card builder)."""
    from PIL import Image
    head = {f: TEX / f"{HEAD_DIR}/Togruta/Female_Togruta0_{f}.png" for f in FACINGS}
    fitted = data() / "specs" / "fitted" / "RSW_Togruta__Female0"
    if (fitted / "RSW_Togruta__Female0_south.png").is_file():
        head = {f: fitted / f"RSW_Togruta__Female0_{f}.png" for f in FACINGS}
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for f in FACINGS:
        im = Image.new("RGBA", (CANVAS, CANVAS), (110, 110, 110, 255))
        im.alpha_composite(Image.open(head[f]).convert("RGBA").resize((CANVAS, CANVAS)))
        im.alpha_composite(Image.open(montral_files[f]).convert("RGBA").resize((CANVAS, CANVAS)))
        p = out / f"RSW_Togruta__Montrals_on_head_{f}.png"
        im.save(p)
        files[f"on head, {f}"] = str(p)
    return files


def pick_renders(s: dict, rnd: int, rend: Path) -> tuple[dict, dict]:
    """The render files a spec judges: ({facing: job id}, {facing: path}). A head's facings all come from one job (the
    east master and the facings derived from it), the newest round at or below `rnd` that has any facing; a facing
    still missing there stays missing (NOT READY), never filled from an older round. An attachment refiles single
    facings, so each facing is the newest render of that facing at or below `rnd`."""
    if s["module"] != "attachment":
        for r in range(rnd, 0, -1):
            ids = job_ids(s, r)
            if any((rend / f"{ids[f]}.png").is_file() for f in FACINGS):
                return dict(ids), {f: rend / f"{ids[f]}.png" for f in FACINGS}
        ids = job_ids(s, rnd)
        return dict(ids), {f: rend / f"{ids[f]}.png" for f in FACINGS}
    ids, raw = {}, {}
    for f in FACINGS:
        for r in range(rnd, 0, -1):
            j = job_ids(s, r)[f]
            if (rend / f"{j}.png").is_file():
                ids[f], raw[f] = j, rend / f"{j}.png"
                break
        else:
            ids[f], raw[f] = job_ids(s, rnd)[f], rend / f"{job_ids(s, rnd)[f]}.png"
    return ids, raw


def cmd_spec(a) -> int:
    d = data()
    rend, specs = d / "renders", d / "specs"
    specs.mkdir(exist_ok=True)
    bad = 0
    vanilla = d / "vanilla"
    for s in by_subject(a.subjects):
        spec_path = specs / f"{s['subject']}.spec.json"
        # A failed rebuild must not leave an older candidate available to judge.
        spec_path.unlink(missing_ok=True)
        ids, raw = pick_renders(s, a.round, rend)
        if not all(p.is_file() for p in raw.values()):
            print(s["subject"], "NOT READY: renders missing", [f for f, p in raw.items() if not p.is_file()])
            bad += 1
            continue
        opaque = [f for f, p in raw.items() if opaque_corners(p)]
        if opaque:      # the queue checks alpha only on a job with a reference (ARTPIPE_FACTS_GATE is off by design)
            print(s["subject"], "OPAQUE BACKGROUND on", opaque, "- refile the set; not judged")
            bad += 1
            continue
        g = d / "grey" / s["subject"] / f"r{a.round}"
        g.mkdir(parents=True, exist_ok=True)
        gf, gain = {}, level_gain(raw.values())
        for f, p in raw.items():
            gf[f] = g / f"{s['subject']}_{f}.png"
            grey(p, gf[f], gain)
        try:
            imgs = fit_set(s, gf, specs / "fitted" / s["subject"])
        except SystemExit as e:
            print(s["subject"], "NO SPEC:", e)
            bad += 1
            continue
        if s["module"] == "head":
            pan = specs / "panels"
            pan.mkdir(exist_ok=True)
            sc = pan / f"{s['subject']}_scale.png"
            r = subprocess.run([sys.executable, str(HERE / "fit_head_canvas.py"), "lineup",
                                str(specs / "fitted" / s["subject"]), "--vanilla-dir", str(vanilla),
                                "--vanilla-stem", "Male_Average_Normal", "--out", str(sc)],
                               capture_output=True, text=True, timeout=300)   # hang guard: a lineup is ~2 s
            if r.returncode or not sc.is_file():
                print(s["subject"], "NO SCALE PANEL:", r.stderr[-300:])
                bad += 1
                continue
            imgs["scale"] = str(sc)
        else:
            imgs["head_reference"] = head_reference(imgs, specs / "panels")
        label = f"{s['species']} {'montrals and lekku' if s['module'] == 'attachment' else 'head'} ({s['variant']})"
        spec = dict(template="head", module=s["module"], subject=s["subject"], candidate=f"r{a.round}{a.tag or ''}",
                    label=label, description=prompt_for(s), owner_kept=False, kept_install=[], skin_tint=True,
                    species=s["species"], images=imgs, artpipe_job=job_base(s, a.round),
                    target_texpath=s["tex"], previous_prompt=prompt_for(s),
                    provenance=((f"{ITEM}: our first own head of a species that wore a human head with donor parts; " if s.get("own") else
                                 f"{ITEM}: our redraw of a donor head (Outer Rim - Galactic Diversity, recorded DONOR by "
                                 f"species_heads_provenance.py); ") + f"artpipe jobs {', '.join(ids.values())}; flattened to "
                                f"greyscale and fitted by species_heads_redraw.py"))
        c = canon_card(s)
        if c:
            spec["canon"] = c
        # the runner's code gate, run here first: a set it would refuse costs a regen round and no reviewer reads it
        sys.path.insert(0, str(ART_EVAL))
        import head_truth as HT
        t = HT.truth(spec)
        if t and t["verdict"] == "FLAG":
            print(s["subject"], "GATE FLAG (not judged; refile):", "; ".join(
                f"{fl.get('code')} {fl.get('facing', '')} {fl.get('seen', '')}" for fl in t["flags"])[:300])
            bad += 1
            continue
        spec_path.write_text(json.dumps(spec, indent=1))
        print(s["subject"], "->", spec_path)
    return 1 if bad else 0


def cmd_judge(a) -> int:
    specs = [str(data() / "specs" / f"{s}.spec.json") for s in a.subjects]
    miss = [s for s in specs if not Path(s).is_file()]
    if miss:
        print("no spec:", miss)
        return 2
    # hang guard: one subject takes 1-3 min (Opus, then GPT); 28 subjects stay far under the 6 h guard
    r = subprocess.run([sys.executable, "runner.py", "run", "--spec", *specs, "--run-id", a.run_id, "--record"],
                       cwd=ART_EVAL, timeout=6 * 3600)
    return r.returncode


# ---------------------------------------------------------------------------------------------------------- install
def _install_facings(subj: str, sp: dict, why: str, dry_run: bool) -> int:
    """art.py install of each facing of a spec; the number of facings that failed."""
    bad = 0
    for f in FACINGS:
        stage = REPO / "Transient" / "sphead_stage" / f"{subj}_{f}.png"
        stage.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sp["images"][f], stage)
        cmd = [sys.executable, "src/RimMandrake/Utils/art/art.py", "install", "StarWarsRaces",
               f"{sp['target_texpath']}_{f}.png", "--file", str(stage), "--why", why]
        if dry_run:
            cmd.append("--dry-run")
        r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=600)  # hang guard: ~5 s each
        stage.unlink(missing_ok=True)
        tail = (r.stdout + r.stderr).strip().splitlines()
        print(subj, f, "rc", r.returncode, tail[-1][:160] if tail else "")
        bad += r.returncode != 0
    return bad


def cmd_install_ruled(a) -> int:
    """Install the sets a judge RULED (an escalation's ruling names the artpipe job of the round to install). The judge
    ruled on that job's renders, so the guard is job identity: the spec must have been fitted from the ruled job."""
    if not a.ruling:
        print("install --ruled needs --ruling: where the judge's ruling is recorded; nothing installed")
        return 2
    specs = data() / "specs"
    bad = 0
    for item in a.ruled:
        subj, _, job = item.partition("=")
        sf = specs / f"{subj}.spec.json"
        if not job or not sf.is_file():
            print(subj, "NOT INSTALLED:", "no job named (SUBJECT=JOB)" if not job else f"no spec {sf}")
            bad += 1
            continue
        sp = json.loads(sf.read_text())
        if sp.get("artpipe_job") != job:   # never install a round the judge did not rule
            print(subj, "NOT INSTALLED: the spec was fitted from", sp.get("artpipe_job"), "not the ruled", job,
                  f"(re-spec that round first: spec --round N {subj})")
            bad += 1
            continue
        verdict = dict(subject=subj, decision=RULED_DECISION, ruling=a.ruling, artpipe_job=job,
                       source_sha256={f: sha(sp["images"][f]) for f in FACINGS},
                       brief="design/RimMandrake/art_judge_brief.md (a judge that did not make the art)")
        vf = DELEGATED / dt.date.today().isoformat() / f"{subj}__ruled_{job}.json"
        if not a.dry_run:
            vf.parent.mkdir(parents=True, exist_ok=True)
            vf.write_text(json.dumps(verdict, indent=1) + "\n")
        bad += _install_facings(subj, sp, f"{DELEGATED_ART}{vf.relative_to(REPO)}", a.dry_run)
    return 1 if bad else 0


def cmd_install(a) -> int:
    if a.ruled:
        return cmd_install_ruled(a)
    if not a.run_id:
        print("install needs --run-id RUN (its ACCEPTs) or --ruled SUBJECT=JOB --ruling REF")
        return 2
    p = RUNS / a.run_id / "decisions.jsonl"
    if not p.is_file():
        print("no decision log", p)
        return 2
    last = {}
    for line in p.read_text().splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        last[d.get("subject")] = d
    specs = data() / "specs"
    bad = 0
    for subj, d in sorted(last.items()):
        if d.get("decision") != "ACCEPT":
            print(subj, "not ACCEPT:", d.get("decision"))
            continue
        hits = sorted(glob.glob(str(DELEGATED / "*" / f"{subj}__{d.get('candidate')}.json")))
        if not hits:
            print(subj, "ACCEPT but no delegated verdict file; not installed")
            bad += 1
            continue
        vf = str(Path(hits[-1]).relative_to(REPO))
        sp = json.loads((specs / f"{subj}.spec.json").read_text())
        judged = d.get("source_sha256") or {}
        files = {f: sp["images"][f] for f in FACINGS}
        moved = [f for f, q in files.items() if judged.get(f) != sha(q)]
        if moved:          # never install what this ACCEPT did not judge
            print(subj, "NOT INSTALLED: the spec's pictures are not the ones this ACCEPT judged", moved)
            bad += 1
            continue
        bad += _install_facings(subj, sp, f"delegated: art {vf}", a.dry_run)
    return 1 if bad else 0


# ---------------------------------------------------------------------------------------------------------- wire
BS_HEAD = re.compile(r"\s*<modExtensions>\s*<li Class=\"BigAndSmall\.PawnExtension\">\s*<headPaths>(?:(?!</headPaths>).)*</headPaths>\s*"
                     r"<headMaterial>(?:(?!</headMaterial>).)*CutoutComplex(?:(?!</headMaterial>).)*</headMaterial>\s*</li>\s*</modExtensions>", re.S)


def plain_heads(genes: str) -> tuple[str, list]:
    """(gene def text, genes changed): Big and Small paints a head through a colour mask of its own. Our heads have none, so the head stayed grey on
    a coloured body (the Gand and the Selkath, live, 2026-12-25). The forced head type alone draws the same picture with the skin shader."""
    names = []
    for b in re.findall(r"<GeneDef(?: [^>]*)?>(?:(?!</GeneDef>).)*?</GeneDef>", genes, re.S):
        if "<forcedHeadTypes>" in b and (plain := BS_HEAD.sub("", b)) != b:
            genes = genes.replace(b, plain)
            names.append(re.search("<defName>(.*?)<", b).group(1))
    return genes, names


def wire_defs(heads: str, genes: str, redrawn: set | None = None) -> tuple[str, str, list]:
    """(heads, genes, notes): every redrawn head (skin_defs) without its skin-shader override, and the montrals drawn in
    the skin colour with the skin shader. Idempotent. Raises when a def is not found."""
    notes, want = [], skin_defs(heads, redrawn)
    known = {n for b in HEAD_BLOCK.findall(heads) for n in head_names(b)}
    if missing := sorted(want - known - {"AverageBase", "NarrowBase"}):
        raise SystemExit(f"head def(s) not found: {missing}: nothing wired")

    def one(m):
        names = [n for n in head_names(m.group(0)) if n in want]
        if not names:
            return m.group(0)
        new = SKIN_OFF.sub("", m.group(0))
        notes.append(f"{names[0]}: " + ("skin shader" if new != m.group(0) else "already on the skin shader"))
        return new
    heads = HEAD_BLOCK.sub(one, heads)
    m = re.search(r"(<defName>RSW_TogrutaMontrals</defName>.*?</GeneDef>)", genes, re.S)
    if m is None:
        raise SystemExit("RSW_TogrutaMontrals not found: nothing wired")
    new = m.group(1).replace("<colorType>Hair</colorType>", "<colorType>Skin</colorType>")
    new = re.sub(r"(\s*)<shaderTypeDef>CutoutComplex</shaderTypeDef>",
                 r"\1<useSkinShader>true</useSkinShader>\1<useRottenColor>true</useRottenColor>", new)
    genes = genes.replace(m.group(1), new)
    genes, plain = plain_heads(genes)
    notes += [f"{n}: skin shader, no colour mask of Big and Small" for n in plain]
    notes.append("RSW_TogrutaMontrals: " + ("skin colour, skin shader" if new != m.group(1) else "already skin-coloured"))
    return heads, genes, notes


def redrawn_species() -> set:
    """Species whose every head set is redrawn."""
    mine = {s["subject"] for s in redrawn_sets()}
    heads = [s for s in sets() if s["module"] == "head"]
    return {s["species"] for s in heads} - {s["species"] for s in heads if s["subject"] not in mine}


def wire_parts(xenotypes: str, species: set) -> tuple[str, list]:
    """(xenotypes, notes): the xenotype file's text without the genes that redraw a part which the redrawn heads of
    `species` paint (PAINTED_PARTS). Idempotent. Raises when a xenotype is not in the text."""
    notes = []
    for sp in sorted(species & set(PAINTED_PARTS)):
        for xeno, genes in PAINTED_PARTS[sp].items():
            m = re.search(rf"<XenotypeDef>(?:(?!</XenotypeDef>).)*?<defName>{xeno}</defName>.*?</XenotypeDef>", xenotypes, re.S)
            if m is None:
                raise SystemExit(f"xenotype {xeno} not found: nothing wired")
            new = re.sub(r"\n[ \t]*<li>(" + "|".join(genes) + r")</li>",
                         lambda g: notes.append(f"{xeno}: {g.group(1)} dropped, the head paints it") or "", m.group(0))
            xenotypes = xenotypes[:m.start()] + new + xenotypes[m.end():]
    return xenotypes, notes


def cmd_wire(a) -> int:
    """Draw every redrawn head and the montrals with the skin shader and retire their colour masks.
    Independent of the redraws: donor and redrawn pictures are both greyscale, and the masks serve only CutoutComplex."""
    heads, genes, notes = wire_defs(HEADS_XML.read_text(), GENES_XML.read_text())
    xeno_xml = XENOTYPES / "RimMandrakeXenotypes.xml"
    xenos, dropped = wire_parts(xeno_xml.read_text(), redrawn_species())
    notes += dropped
    print("\n".join(n for n in notes if "already" not in n) or "every redrawn head already draws with the skin shader")
    masks = [p for s in redrawn_sets()
             for f in FACINGS if (p := TEX / f"{s['tex']}_{f}m.png").is_file()]
    if a.dry_run:
        print("dry run; would retire", len(masks), "colour masks")
        return 0
    HEADS_XML.write_text(heads)
    GENES_XML.write_text(genes)
    xeno_xml.write_text(xenos)
    sys.path.insert(0, str(HERE))
    import artledger as L
    for p in masks:          # through the art ledger: archived in the store, then removed, with a `live` sha-None event
        L.retire(p, reason="script:src/RimMandrake/Utils/art/species_heads_redraw.py")
    print("retired", len(masks), "colour masks (art ledger)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    c = sub.add_parser("check")
    c.add_argument("--json", action="store_true")
    c.set_defaults(fn=cmd_check)
    for name, fn in (("file", cmd_file), ("status", cmd_status), ("fetch", cmd_fetch), ("spec", cmd_spec)):
        p = sub.add_parser(name)
        p.add_argument("--round", type=int, required=True)
        p.add_argument("subjects", nargs="*")
        if name == "spec":
            p.add_argument("--tag", help="appended to the candidate (a re-fit of the same render judged again)")
        if name == "file":
            p.add_argument("--from-run")
            p.add_argument("--fix", help="prompt text that answers a code-gate FLAG (the gate writes no regen request)")
            p.add_argument("--facings", help="comma list: refile these facings only (an attachment)")
            p.add_argument("--fresh", action="store_true",
                           help="an attachment facing drawn fresh with the donor as guidance (registered by spec)")
            p.add_argument("--canon-height", action="store_true",
                           help="the montrals repaint a guide registered onto the canon footprint (tips CANON_RISE head "
                                "heights above the crown), sent to Archmagi")
            p.add_argument("--dry-run", action="store_true")
        p.set_defaults(fn=fn)
    j = sub.add_parser("judge")
    j.add_argument("--run-id", required=True)
    j.add_argument("subjects", nargs="+")
    j.set_defaults(fn=cmd_judge)
    i = sub.add_parser("install")
    i.add_argument("--run-id", help="install the ACCEPTs of this judge run")
    i.add_argument("--ruled", action="append", default=[], metavar="SUBJECT=JOB",
                   help="install SUBJECT's current spec, which must be fitted from artpipe job JOB (a judge's ruling)")
    i.add_argument("--ruling", help="with --ruled: where the ruling is recorded (cited in the art ledger)")
    i.add_argument("--dry-run", action="store_true")
    i.set_defaults(fn=cmd_install)
    w = sub.add_parser("wire")
    w.add_argument("--dry-run", action="store_true")
    w.set_defaults(fn=cmd_wire)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
