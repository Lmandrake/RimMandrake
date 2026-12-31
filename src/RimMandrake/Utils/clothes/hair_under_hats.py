"""hair_under_hats.py: hair under every hat, made by the very program of the game (PaintedClothes/Source/RM_HairPress.cs), to look at and to measure.
    python3 hair_under_hats.py <out.png> [hats: a word in their paths] [hairs: Long,Cloud,...]     each hairstyle under each hat from the front, the side and behind
The test is selftest_hair_under_hats.py. The hairstyles: those of the mod Faces where a copy is on this machine, and the game's own (art/vanilla_art.py extract)."""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
MOD = SRC / "RimMandrake/PaintedClothes"
VIEWS, S = ("south", "east", "north"), 512
SETS = "RM_PaintedClothes/OnManChins/OnPaintedBodies/", "RM_PaintedClothes/OnManChins/", "RM_PaintedClothes/OnPaintedBodies/", "RM_PaintedClothes/", ""
FACES = [Path.home() / "hansolo/runs/Faces-20261223T230420Z/mod/Faces/Textures/RM_Faces/Hair"]
GAME = Path("/mnt/d/ClaudeWork/rimmandrake/scratch/vanilla_tex/ludeon.rimworld.core")
GAMES = "Afro", "Bob", "Bowlcut", "Bravo", "Burgundy", "Cleopatra", "Curly", "Cute", "Decent", "Flowy", "Princess", "Long", "Elder", "Braidbun", "Wavy", "Shaved", "Mop", "Topdog"
CLOSED, MADE = "RimMandrake.PaintedClothes.ClosedHelmet", "RimMandrake.PaintedClothes.MadeForHeads"
PROGRAM = """using System; using System.IO; using System.Linq; using RimMandrake.PaintedClothes;
static class P {
 static Picture L(string f) { using var r = new BinaryReader(File.OpenRead(f)); int w = r.ReadInt32(), h = r.ReadInt32(); return new Picture(w, h, r.ReadBytes(w * h * 4)); }
 static void Main(string[] a) {
  var t = new System.Diagnostics.Stopwatch(); int n = 0;
  foreach (var line in File.ReadAllLines(a[0])) {
   var q = line.Split('|'); var hair = L(q[0]); var hats = q[1].Split(',').Select(f => new HairPress.Hat(L(f))).ToArray();
   t.Start(); var o = q[3][0] >= '4' ? HairPress.Tucked(hair, hats.Select(h => new HairPress.Cloth(h.Image, q[2] == "1" ? 1.3f : 1.35f, q[2] == "1" ? 31f : 0f, 116f, q[3][0] == '5')).ToArray()) : HairPress.Run(hair, hats, int.Parse(q[2]), (q[3][0] - 48 & 1) == 1, 1f, 1f, (q[3][0] - 48 & 2) == 2); t.Stop(); n++;
   using var w = new BinaryWriter(File.Create(q[4])); if (o == null) { w.Write(0); w.Write(0); } else { w.Write(o.W); w.Write(o.H); w.Write(o.Rgba); } }
  Console.WriteLine(n + " pictures, " + t.ElapsedMilliseconds + " ms"); } }"""


def hairs():
    """{name: folder/name}: the styles that are on this machine."""
    out = {}
    for root in FACES: out |= {f.stem[:-6]: str(f)[:-10] for f in sorted(root.glob("*_south.png"))}
    return out | {f"game {n}": str(GAME / n) for n in GAMES if all((GAME / f"{n}_{v}.png").exists() for v in VIEWS)}


def hides_hair(d):
    """What PawnRenderTree.AdjustParms asks of a garment: (it hides the hair, and the face with it)."""
    ap = d.find("apparel"); groups = {x.text for x in ap.findall("bodyPartGroups/li")}; flags = ap.find("renderSkipFlags")
    if flags is not None: said = {x.text for x in flags}; return "Hair" in said, "Eyes" in said
    return bool(groups & {"UpperHead", "FullHead"}), "FullHead" in groups


@lru_cache(maxsize=None)
def hats(own=False):
    """{path of the worn picture: ({view: file}, closed)}: every painted garment, ours and of the game, that hides the hair, as a painted person with a man's chin wears it.
    own: those made for one head of another shape instead."""
    import census
    from selftest_every_garment_picture import HEAD, garments
    roots = [t for t in list(SRC.glob("Rim*/*/Textures")) + list(SRC.glob("Rim*/*/*/Textures"))]; out = {}
    worn = [(d, paths) for _, d, paths in garments(SRC)] + [(d, [x.text for x in [d.find("apparel/wornGraphicPath")] + d.findall("apparel/wornGraphicPaths/li") if x is not None and x.text]) for _, d in census.load_defs({"ThingDef"}) if d.find("apparel") is not None]
    for d, paths in worn:
        if d.tag != "ThingDef" or not HEAD & {x.text for x in d.findall("apparel/layers/li")}: continue
        hair, face = hides_hair(d)
        if not hair or own != any(e.get("Class") == MADE for e in d.findall("modExtensions/li")): continue
        for path in paths:
            pick = next((r / (s + path) for s in SETS for r in roots if (r / f"{s}{path}_south.png").exists()), None)
            if pick is not None and all(Path(f"{pick}_{v}.png").exists() for v in VIEWS): out[path] = {v: f"{pick}_{v}.png" for v in VIEWS}, face or any(e.get("Class") == CLOSED for e in d.findall("modExtensions/li"))
    return out


HANGS = 3600                                                                # seconds: a compiler that hangs would hold the caller for ever


def pressed(jobs):
    """jobs: [(hair base, [hat pictures], view, closed: 1, and 2 more for a head of another shape; 4: a collar or a cowl on the body of a Rakatan, 5: the same, drawn over the hair)] -> [RGBA array at 512, or None when the hair is drawn whole]"""
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet"); env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); (tmp / "Program.cs").write_text(PROGRAM); seen = {}
        for name in ("RM_HairPress.cs", "RM_Unline.cs"): shutil.copy(MOD / "Source" / name, tmp)
        version = subprocess.check_output([dotnet, "--version"], text=True, env=env, timeout=HANGS).split(".")[0]
        (tmp / "t.csproj").write_text(f'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net{version}.0</TargetFramework></PropertyGroup></Project>')

        def raw(f):
            if f not in seen:
                im = Image.open(f).convert("RGBA"); seen[f] = tmp / f"{len(seen)}.raw"; seen[f].write_bytes(struct.pack("<ii", *im.size) + im.tobytes())
            return str(seen[f])
        (tmp / "jobs.txt").write_text("\n".join("|".join((raw(f"{h}_{v}.png"), ",".join(raw(f) for f in on), str(VIEWS.index(v)), str(int(closed)), str(tmp / f"{i}.out"))) for i, (h, on, v, closed) in enumerate(jobs)))
        run = subprocess.run([dotnet, "run", "-c", "Release", "--project", str(tmp), str(tmp / "jobs.txt")], capture_output=True, text=True, env=env, timeout=HANGS)
        if run.returncode: raise SystemExit(run.stdout + run.stderr)
        print(run.stdout.strip()); out = []
        for i in range(len(jobs)):
            b = (tmp / f"{i}.out").read_bytes(); w, h = struct.unpack("<ii", b[:8])
            out.append(np.asarray(Image.frombytes("RGBA", (w, h), b[8:]).resize((S, S), Image.LANCZOS)) if w else None)
        return out


@lru_cache(maxsize=None)
def person(v, bare=False):
    """The bald painted woman in a shirt, on a canvas that goes on 128 below her head."""
    o = Image.new("RGBA", (S, S + 128)); tint = lambda im, c: Image.fromarray((np.asarray(im) * (np.r_[c, 255] / 255)).astype(np.uint8), "RGBA"); big = lambda f: Image.open(f).convert("RGBA").resize((S, S), Image.LANCZOS)
    shirt = MOD / f"Textures/RM_PaintedClothes/Things/Pawn/Humanlike/Apparel/ShirtBasic/ShirtBasic_Female_{v}.png"; o.alpha_composite(tint(big(HERE / f"people/bodies/Female_{v}.png"), (225, 180, 146)), (0, 116)); o.alpha_composite(tint(big(shirt), (120, 130, 118)), (0, 116))
    o.alpha_composite(big(HERE / f"people/woman_bald_{v}.png"), (51 if v == "east" else 0, 0)); return o


def dressed(hair, hat, v, colour=(70, 52, 44)):
    """One picture: the woman, her hair as the program left it (an array), the hat."""
    o = person(v).copy(); dx = 51 if v == "east" else 0; over = Image.new("RGBA", (S, S))
    if hair is not None: over.alpha_composite(Image.fromarray((hair * (np.r_[np.array(colour) * 1.6, 255] / 255)).clip(0, 255).astype(np.uint8), "RGBA"))
    if hat: over.alpha_composite(Image.open(hat).convert("RGBA").resize((S, S), Image.LANCZOS))
    o.alpha_composite(over, (dx, 0)); return o


def sheet(out, hat="", hair="", size=150):
    H = {n: b for n, b in hairs().items() if not hair or n in hair.split(",")}; T = {p: q for p, q in hats().items() if any(w in p for w in hat.split(","))}
    jobs = [(n, p, v) for p in T for n in H for v in VIEWS]; made = pressed([(H[n], [T[p][0][v]], v, T[p][1]) for n, p, v in jobs]); box = 100, 60, 460, 540; h = round(size * 4 / 3)
    W = Image.new("RGB", (len(H) * 3 * size, len(T) * h), (118, 105, 84)); d = ImageDraw.Draw(W)
    for i, ((n, p, v), im) in enumerate(zip(jobs, made)):
        if im is None: im = np.asarray(Image.open(f"{H[n]}_{v}.png").convert("RGBA").resize((S, S), Image.LANCZOS))
        x, y = i % (len(H) * 3) * size, i // (len(H) * 3) * h; c = dressed(im, T[p][0][v], v).crop(box).resize((size, h), Image.LANCZOS); W.paste(c, (x, y), c)
        if v == "south": d.text((x + 3, y + 2), f"{n}" + ("  " + p.split("/")[-2] + "/" + p.split("/")[-1] if i % (len(H) * 3) == 0 else ""), fill="white")
    W.save(out); print(len(T), "hats", len(H), "hairs", W.size)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description="a sheet: hairstyles under hats, as the program of the game leaves them"); a.add_argument("out")
    a.add_argument("hat", nargs="?", default="", help="words of the paths of the hats, with commas"); a.add_argument("hair", nargs="?", default="", help="names of hairstyles, with commas"); a.add_argument("size", nargs="?", type=int, default=150)
    a = a.parse_args(); sheet(a.out, a.hat, a.hair, a.size)
