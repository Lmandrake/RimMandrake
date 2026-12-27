"""draw.py <Look> <raw.png>: one Codex picture of the outlet in that look: a 2 x 2 sheet as <Look>/guide.png (image 1). Image 2 is
the approved brass outlet, south and east side by side.
draw.py --north <Look> <raw.png>: north alone, as <Look>/guide_north.png; image 2 is that look's own finished south and east.
The prompt that was sent is kept in <Look>/prompt.txt or <Look>/prompt_north.txt."""
import argparse
import os
import subprocess
import sys
import tempfile
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.expanduser("~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py")
LOOK = {
    "Industrial": "dark worn gunmetal and cast iron with rubbed bright edges, scratches and faint brown rust, exactly the metal of the pump. The big "
                  "flange, its bell and the collars are heavy cast iron; the rolled lip round the opening is rubbed bronze, so that it stands "
                  "out bright; the round valve body is dark riveted iron with one short yellow and black hazard stripe band; the hand wheel "
                  "is worn red; the bolts are pale steel",
    "Modern": "clean factory blue enamel with soft highlights, exactly the two blues of the pump: light blue pipes and valve body, deeper blue "
              "flanges, collars and bell. The rolled lip round the opening is polished steel, so that it stands out bright; the hand wheel, the "
              "stem and the bolts are steel",
    "Futuristic": "glossy white ceramic and satin grey steel, exactly the materials of the pump: white pipes and valve body with fine panel "
                  "lines, satin steel flanges, collars and bell. One thin cyan inlay line runs round the valve body and one round the neck of the "
                  "bell, as on the pump. The rolled lip round the opening is bright white ceramic; the hand wheel and the bolts are satin steel",
}


def prompt(look):
    return f"""Square sheet, 2 by 2 panels, fully transparent background (real alpha). Image 1 is the exact layout and geometry guide: keep every shape, size, position and camera angle of it. Its bottom right panel is a finished RimWorld game sprite of a liquid pump: keep that panel as it is, and paint the other three panels in exactly its hand-painted style, line quality, light, detail and materials. The camera is orthographic, about 35 degrees above the ground, looking north.
The three plain-model panels show ONE object from three sides: an open pipe mouth with a valve. Paint the model as finished art:
- Top left: the open mouth points at the viewer. We look into a big round, black, empty hole inside a heavy bolted flange with a rolled lip.
- Top right: the same object pointing away. Behind the hand wheel the bell rises and widens to its bolted flange, which we see from below its edge; over the flange we look a little way into the open mouth: a flat black ellipse inside the bright rolled lip, the far lip standing highest. In front, the pipe ends in the same capped, bolted flange as the pump's front pipe.
- Bottom left: side view, the mouth points right; the big flange and its rolled lip are seen edge-on.
Materials: {LOOK[look]}. The black of the opening is deep and even, and the lip round it is bright.
Image 2 is a finished painting of the same object in brass: take from it the richness of detail, the rivets and the flange bolts; take all colours from the pump in image 1.
Every panel's object stays inside its own panel, dry and clean, with crisp outer edges and empty transparent space around it."""


LIP = {"Industrial": "rubbed bronze", "Modern": "polished steel", "Futuristic": "bright white ceramic"}


def prompt_north(look):
    return f"""Square game sprite, 1024x1024, fully transparent background (real alpha). Image 1 is the exact geometry guide: keep every shape, size, position and the camera of it. Image 2 is the finished painting of the same object from two other sides: take its hand-painted style, line quality, light, colours and wear exactly.
The object is a pipe with a valve and a wide mouth, seen from behind, from about 35 degrees above the ground: the pipe runs away from the viewer and its mouth faces away. We see the outside only. Above the hand wheel the pipe runs into a narrow collar; from this collar a solid cone widens away from the viewer to the flat back of the big bolted flange. The cone bulges toward the viewer: bright along its top, darker at both flanks, with a soft dark contact line where it meets the flange. Round bolts sit on the back of the flange round the cone. Past the top edge of the flange the rolled lip of the mouth stands out as a bright, thin crescent of {LIP[look]}, set off from the flange by a fine dark line.
Below the wheel: bonnet, round valve body, collar, pipe, and the capped flange with six bolts, as in image 1.
Materials: {LOOK[look]}.
Dry and clean, crisp outer edges, empty transparent space all around."""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("look", choices=LOOK); ap.add_argument("out"); ap.add_argument("--north", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="draw nothing"); a = ap.parse_args(); north, look, out = a.north, a.look, a.out
    p = (prompt_north if north else prompt)(look); tail = "_north" if north else ""
    reference_dir = os.path.join(HERE, look if north else "Scrapper")
    references = [os.path.join(reference_dir, f"RM_Outlet_{face}.png") for face in ("south", "east")]
    if north and not all(os.path.isfile(path) for path in references):
        result = subprocess.run([sys.executable, os.path.join(HERE, "cutout.py"), "--references-only", look])
        if result.returncode:
            sys.exit(result.returncode)
    with tempfile.TemporaryDirectory() as t:
        two = Image.new("RGBA", (1536, 768))
        for i, path in enumerate(references):
            two.paste(Image.open(path).convert("RGBA").resize((768, 768), Image.LANCZOS), (i * 768, 0))
        ref = os.path.join(t, "finished_outlet.png"); two.save(ref)
        result = subprocess.run([sys.executable, TOOL, "edit", "--image", os.path.join(HERE, look, f"guide{tail}.png"), "--image", ref,
                                 "--prompt", p, "--out", out, "--force", "--job-name", f"Art: pipe outlet {tail[1:]}, {look}"] + ["--dry-run"] * a.dry_run)
    if result.returncode == 0 and not a.dry_run:                 # the record is the prompt of a picture that was drawn
        with open(os.path.join(HERE, look, f"prompt{tail}.txt"), "w", encoding="utf-8") as record:
            record.write(p + "\n")
    sys.exit(result.returncode)
