#!/usr/bin/env python3
"""draw.py: draw the Tusken Raider sheets with Codex (one three-view sheet a job; the art model comes from the control store).

    python3 draw.py <work dir> <job>...      draws the named jobs side by side, 6 at a time; an existing sheet is kept
    python3 draw.py <work dir> --list

The work dir holds ref/ (made by --refs) and gen/ (the raw sheets). cut.py makes the game textures from gen/.
Look: film canon (design/RimStarWars/canon_references/tusken_raider), painted like our beasts, no drawn outline."""
import argparse, concurrent.futures as cf, os, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT / "src/RimMandrake/rimflow"), str(ROOT / "src/RimMandrake/Utils/artpipe")]
import codex_art_model, common  # noqa: E402

DOOR = Path.home() / "dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py"
CANON = ROOT / "design/RimStarWars/canon_references/tusken_raider"
STYLE = ("STYLE: " + common.HOUSE_ART_REGISTER + " Rich painted cloth folds, stitched leather and worn metal, strong light from above, "
         "deep value contrast, so that the few big shapes still read when the picture is 64 pixels tall. Copy the painting style "
         "of the beast paintings in the reference, not their subject. ")
RULES = ("RULES: a transparent background with real alpha; no ground, no cast shadow, no text, no grid lines, no border. Nothing "
         "touches the picture edge and no cell touches another. No skin, face, eye or hair shows anywhere: cloth, leather and metal only. ")
VIEW3 = ("LAYOUT: one wide 1536x1024 picture with exactly THREE sprites in one row, all the same scale and height, evenly spaced: "
         "LEFT the front (facing the viewer), MIDDLE the side view facing RIGHT, RIGHT the back seen from behind. "
         "Game sprite camera: nearly level, looking slightly down. ")
BODY = ("Each sprite is ONE HEADLESS CLOTHED BODY for a chibi game pawn: neck-top to hem, NO head, NO hood, NO legs or feet, NO weapon. "
        "The neckline is closed by a bunched cloth scarf (never an open dark hole). Arms hang close to the body inside loose "
        "sleeves, with wrapped gloves barely showing, so the outline stays one compact shape. The LAST reference picture shows the "
        "plain game silhouette for this build in the same three views: keep its proportions and its lean, view by view. ")
HEAD = ("Each sprite is ONE HEAD ONLY for a chibi game pawn, about as wide as tall, cut off cleanly under the chin with a short tuck "
        "of scarf cloth, NO shoulders, NO body. ")
WAR = ("a Tusken Raider male warrior of the film: rough sand-tan burlap robe over wound cloth strips, one wide saddle-brown leather "
       "bandolier of stitched pouches from his shoulder across the chest, a leather belt with square pouches over a sash. ")
SHR = ("a Tusken woman of the film: a pale cream-ivory sand-shroud that falls in one sheet of cloth from the shoulders to the floor "
       "with rows of frayed rope-like seams across it, a narrow brass-bronze plate with two rows of domed studs hanging down the middle of the "
       "chest on the front view, and one red-brown leather pouch with a gold ring at the hip. The back view is plain cloth with the seams. ")
ROBE = ("a thick rugged desert robe any nomad might wear: heavy coarse tan wool, a deep folded cowl collar bunched at the neck, wide "
        "sleeves, a plain rope-and-leather belt, a split hem, patched and sun-faded. No bandolier, no metal. ")
MASK = ("the head of a Tusken Raider: the skull wound tightly in rough tan bandage strips with four short dull metal pegs standing out of the "
        "crown, two round tubular metal eye lenses with black glass, a dark red-brown leather lower face with a ribbed snout-like mouth "
        "grille with metal teeth, and a small metal breathing tube at each cheek. From the side, the eye tube and the grille stick out "
        "forward to the RIGHT. From behind: wound cloth and pegs only, no lens, no grille. ")
B = {"Male": "average man's build", "Thin": "very thin, narrow build", "Fat": "very fat, wide round build",
     "Hulk": "huge build, massive shoulders and a narrower base", "Female": "slim woman's build"}
JOBS = {
    "head_male": (HEAD, "SUBJECT: " + MASK, None),
    "head_male2": (HEAD, "SUBJECT: " + MASK + "This one belongs to another, older raider: darker weathered cloth with torn black patches, "
                   "only three pegs, one lens rim dented, a wider grille and a fatter breathing canister at the chin. ", None),
    "head_female": (HEAD, "SUBJECT: the head of a Tusken woman: a tall rigid domed brass-bronze mask PLATE like a riveted helmet, a center ridge with a round boss, one "
                    "narrow black horizontal eye slit, a hammered lower plate with small square vents, set inside a pale cream frayed hood "
                    "that drapes over the crown and down both sides. It is a plate, not a face. From behind: only the hood. ", None),
    "head_child": (HEAD, "SUBJECT: the head of a Tusken child (Uli-ah): a smooth plain khaki-olive leather hood-mask with one dark wide eye slot, "
                   "a small pleated cloth muzzle under it, soft stitched seams, no pegs, no tubes. From behind: only the hood. ", None),
    "head_wrapped": (HEAD, "SUBJECT: a head wound completely in tight pale bandage strips, no mask and no metal at all, with two small deep black "
                     "shadowed eye slits between the strips and a slight brow and jaw under the cloth. From behind: only the strips. ", None),
    "body_child": (BODY, "SUBJECT: a small Tusken child: a plain thick olive-sage wool tunic with a khaki leather yoke at the shoulders and a "
                   "rust-orange satchel at the belt on the front view. ", "Child"),
    "body_baby": (HEAD.replace("HEAD ONLY", "SWADDLED BUNDLE BODY ONLY").replace("cut off cleanly under the chin with a short tuck of scarf cloth, NO shoulders, NO body",
                  "a rounded cocoon, NO head"), "SUBJECT: the body of a Tusken baby: a small cocoon wound in olive-tan cloth strips with one leather cord. ", None),
}
for b, w in B.items():
    JOBS["war_" + b] = (BODY, "SUBJECT: " + WAR + "Build: " + w + ". ", b)
    JOBS["robe_" + b] = (BODY, "SUBJECT: " + ROBE + "Build: " + w + ". ", b)
    if b != "Male":
        JOBS["shroud_" + b] = (BODY, "SUBJECT: " + SHR + "Build: " + w + ". ", b)
JOBS["shroud_Hulk"] = (BODY.split("The LAST reference")[0], "SUBJECT: " + SHR + "Build: a very tall, broad-shouldered powerful woman; the cloth falls STRAIGHT DOWN from the "
                       "wide shoulders to an even wider flat hem at the floor, like a tall bell; it never curves in again at the bottom. ", None)
ITEM = "LAYOUT: one wide 1536x1024 picture, {}. Flat side view of the object, no hands. "
W = {
    "weap_gaffi": ("exactly ONE object lying perfectly HORIZONTAL, spanning most of the width",
                   "a Tusken gaderffii (gaffi stick) as in the canon pictures: a long dark wood and iron shaft with two wrapped cloth grips; at the RIGHT end a "
                   "four-vaned iron mace head that ends in a sharp spear point; at the LEFT end the shaft bends DOWN at an angle into a heavy round bronze club "
                   "head with a short conical spike. No curled hook. "),
    "weap_cycler": ("exactly ONE object lying perfectly HORIZONTAL, spanning most of the width, muzzle at the RIGHT",
                    "a Tusken cycler rifle as in the canon illustration: a very long slim steel barrel with a flared muzzle, a long brown wood fore-stock with "
                    "metal bands, a bolt and trigger guard, a cloth-wound grip, and the flared crescent fishtail wooden butt at the LEFT. "),
    "weap_slug": ("exactly ONE object lying perfectly HORIZONTAL, spanning most of the width, muzzle at the RIGHT",
                  "a second, heavier hand-made Tusken slug rifle: a thick dark iron barrel with a perforated heat shroud near the muzzle, a big square "
                  "receiver bound with leather straps, a patched angular wooden stock at the LEFT, a scavenged scope tube. "),
    "weap_pistols": ("exactly TWO objects, one above the other, each lying HORIZONTAL, muzzle at the RIGHT",
                     "two scavenged pistols patched by desert raiders. TOP: a compact blaster pistol, worn dark metal, cloth-wound grip, slim vented barrel. "
                     "BOTTOM: a bulkier ion pistol with a fat square barrel, a copper coil and a leather-bound grip. "),
    "weap_shots": ("exactly THREE objects in one row, each a slim VERTICAL streak with its tip pointing UP, well apart",
                   "three projectiles in flight. LEFT: a solid copper-lead rifle slug with a short pale-hot smoky tail below it. MIDDLE: a red blaster bolt, white-hot "
                   "core and soft red glow. RIGHT: a blue ion bolt, white core and soft crackling blue glow. "),
    "items": ("exactly FOUR objects in a 2 by 2 grid, all about the same size, well apart",
              "folded Tusken clothing lying on a surface. TOP LEFT: a folded tan burlap warrior robe with its brown leather bandolier on top. TOP RIGHT: a folded thick "
              "plain tan wool robe tied with rope. BOTTOM LEFT: an empty Tusken Raider mask seen from the front: tan bandage wrap, metal pegs, two round metal "
              "lenses, dark ribbed mouth grille. BOTTOM RIGHT: the same kind of mask, older and darker, with a fat chin canister. "),
    "item_mask2": ("exactly ONE object in the middle, filling about two thirds of the height",
                   "the very mask of the LAST reference picture, taken off and lying empty on the ground, seen from the front and tilted a little: the same dark "
                   "bandage wrap with its metal pegs, the same two round metal lenses, the same ribbed mouth grille with its small round filter below. The wrap sags "
                   "a little because no head fills it. Same parts, same number, same colours as that picture. "),
}
SIL = ROOT / "src/RimStarWars/Armoury/Textures/SWApparel/Robes/tusken"


def refs(w):
    r = w / "ref"; r.mkdir(parents=True, exist_ok=True)
    fam = Image.open(CANON / "wookieepedia_family_male_female_child.jpg").convert("RGB"); fam.thumbnail((1100, 1100))
    ill = Image.open(CANON / "wookieepedia_warriors_illustration.jpg").convert("RGB"); ill.thumbnail((900, 1100))
    c = Image.new("RGB", (fam.width + ill.width, max(fam.height, ill.height)), "white"); c.paste(fam, (0, 0)); c.paste(ill, (fam.width, 0)); c.save(r / "canon.png")
    beasts = ["Miasma/Textures/Things/Pawn/Animal/RM_Siezer/RM_Siezer", "Pyrelands/Textures/Things/Pawn/Animal/Pyrelands/Ashwallow/Ashwallow",
              "CrackedLands/Textures/Things/Pawn/Animal/Rat/RM_Irqit/RM_Irqit", "Wastes/Textures/Things/Pawn/Animal/RM_Sloghog/RM_SloghogVariant"]
    s = Image.new("RGBA", (1200, 1200), (150, 125, 90, 255))
    for i, b in enumerate(beasts):
        a = Image.open(ROOT / "src/RimMandrake" / (b + "_south.png")).convert("RGBA"); a = a.crop(a.getbbox()); a.thumbnail((560, 560))
        s.alpha_composite(a, (20 + 600 * (i % 2), 20 + 600 * (i // 2)))
    s.save(r / "beasts.png")
    for b in list(B) + ["Child"]:
        im = Image.new("RGB", (1536, 640), "white"); k = 0.72 if b == "Child" else 1
        for i, v in enumerate(("south", "east", "north")):
            a = Image.open(SIL / f"Apparel_{'Male' if b == 'Child' else b}_{v}.png").convert("RGBA"); a = a.resize((int(512 * k), int(512 * k)))
            g = Image.new("RGBA", a.size, (110, 110, 110, 255)); im.paste(g, (i * 512 + (512 - a.width) // 2, 64), a.getchannel("A"))
        im.save(r / f"sil_{b}.png")


def draw(w, job, tries=3):
    out = w / "gen" / f"{job}.png"
    if out.exists():
        return job, "kept"
    out.parent.mkdir(exist_ok=True); r = w / "ref"; imgs = [r / "canon.png", r / "beasts.png"]
    note = "REFERENCES: picture 1 is the canon to follow for the design; picture 2 shows beast paintings for the painting style only. "
    if (r / "anchor.png").exists():
        imgs.append(r / "anchor.png"); note += "Picture 3 is a finished sprite of this same set: match its painting, light, colour and level of detail. "
    if job in W:
        lay, sub = W[job]; p = ITEM.format(lay) + "SUBJECT: " + sub
        if job == "item_mask2": imgs.append(r / "mask2.png")      # the front of gen/head_male2.png on white
    else:
        kind, sub, sil = JOBS[job]; p = VIEW3 + kind + sub
        if sil: imgs.append(r / f"sil_{sil}.png")
    p = "Call the image tool first; send no text before it. " + p + note + STYLE + RULES
    cmd = [sys.executable, str(DOOR), "edit", "--out", str(out), "--prompt", p, "--model", codex_art_model.art_model(),
           "--reasoning-effort", "medium", "--force", "--job-name", f"Art: Tusken {job}"]
    for i in imgs: cmd += ["--image", str(i)]
    env = dict(os.environ, RM_CODEX_KIND="art"); last = ""
    for _ in range(tries):
        q = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if out.exists(): return job, f"drawn {Image.open(out).size} {Image.open(out).mode}"
        last = (q.stdout + q.stderr)[-500:]
    return job, "FAILED " + last


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Draw the Tusken sheets that cut.py cuts; a sheet that exists is kept.")
    ap.add_argument("work", type=Path); ap.add_argument("jobs", nargs="*", metavar="job", help="see --list")
    ap.add_argument("--list", action="store_true", help="print the job names"); ap.add_argument("--refs", action="store_true", help="make the reference pictures in <work>/ref")
    a = ap.parse_args()
    if a.list: print(*JOBS, *W); sys.exit()
    if a.refs: refs(a.work); sys.exit()
    with cf.ThreadPoolExecutor(6) as ex:
        for j, s in ex.map(lambda j: draw(a.work, j), a.jobs): print(j, s, flush=True)
