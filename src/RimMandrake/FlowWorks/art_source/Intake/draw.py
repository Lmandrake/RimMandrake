"""draw.py <Look> <raw.png>: one Codex picture of the intake in that look. Image 1 is <Look>/guide.png, image 2 the approved
brass intake (Scrapper/RM_PoolIntake.png). The prompt that was sent is kept in <Look>/prompt.txt."""
import argparse
import os
import subprocess
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.expanduser("~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py")
LOOK = {
    "Industrial": "dark worn cast iron and gunmetal, exactly the metal of the drum and arms of image 1. The rim is a heavy cast-iron ring "
                  "with worn bright edges; the eight lugs are rubbed bronze, each with one bolt; the plate is thick steel, lighter than the "
                  "rim, scuffed, with a little rust at the holes",
    "Modern": "clean factory blue enamel, exactly the blue of the drum and arms of image 1. The rim is a polished steel ring with soft "
              "highlights; the eight lugs are steel, each with one bolt; the plate is smooth pressed sheet in the same blue enamel, a shade "
              "darker than the arms",
    "Futuristic": "glossy white ceramic with satin grey steel, exactly the materials of the drum and arms of image 1. The rim is a satin "
                  "steel ring with one thin cyan inlay line on its inner edge; the eight lugs are low white ceramic clips, each with one "
                  "flush bolt; the plate is white ceramic",
}


def prompt(look):
    return f"""Square game sprite, 1024x1024, fully transparent background (real alpha). Image 1 is the exact geometry: keep its canvas, camera, outline, drum, four pipe arms, flanges, bolts and colours exactly as they are. Repaint only the flat top of the drum, which image 1 shows as plain shapes.
The object is a water intake that stands in a pond: a drum whose open top is covered by a perforated strainer plate inside a bolted rim. Image 2 is the finished painting of the same object in brass: take from it how the rim, the eight clamping lugs, the sunken plate and its nineteen big round holes are painted, their depth and their detail.
Material of the top in this version: {LOOK[look]}.
The plate lies a little lower than the rim, with a soft shadow of the rim along its back edge. Each hole is a clean ellipse, deep and black inside, with a thin lit lower edge. Two small strands of green pond weed hang over the rim at the lower right, as in image 2, and a little green algae sits at the foot of the drum.
Hand-painted RimWorld building style of image 1, light from above, crisp outer edges, empty transparent space all around, dry."""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("look", choices=LOOK); ap.add_argument("out"); ap.add_argument("--dry-run", action="store_true", help="draw nothing")
    a = ap.parse_args(); look, out = a.look, a.out
    p = prompt(look)
    result = subprocess.run([
        sys.executable, TOOL, "edit",
        "--image", os.path.join(HERE, look, "guide.png"),
        "--image", os.path.join(HERE, "Scrapper/RM_PoolIntake.png"),
        "--prompt", p, "--out", out, "--force",
        "--job-name", f"Art: water intake, {look}",
    ] + (["--dry-run"] if a.dry_run else []))
    if result.returncode == 0 and not a.dry_run:
        with open(os.path.join(HERE, look, "prompt.txt"), "w", encoding="utf-8") as record:
            record.write(p + "\n")
    sys.exit(result.returncode)
