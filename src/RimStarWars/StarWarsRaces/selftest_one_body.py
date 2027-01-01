#!/usr/bin/env python3
"""The Hutt is one picture from head to tail, and everything that hangs on a human stays off it.
The harm (seen live 2027-01-01): the Hutt was a round head, a fat body and a tail of three pictures with outlines of their own: "You have it three body segments and a chin"."""
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

MOD = Path(__file__).resolve().parent
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))
    if not ok:
        fails.append(name)


src = (MOD / "Source/RSW_OneBody.cs").read_text(encoding="utf-8")
heads = {h.findtext("defName"): h for h in ET.parse(MOD / "Defs/HeadTypeDefs/SW_HeadTypes.xml").getroot().findall("HeadTypeDef")}
gene = next(g for g in ET.parse(MOD / "Defs/GeneDefs/SW_Genes.xml").getroot().findall("GeneDef") if g.findtext("defName") == "RSW_Head_hutt")
mine = [heads[li.text] for li in gene.findall("forcedHeadTypes/li")]
ext = [next((m for m in h.findall("modExtensions/li") if m.get("Class", "").endswith("RSW_OneBody")), None) for h in mine]
check("each head type of a Hutt says that it is the whole body", len(mine) == 2 and all(e is not None for e in ext), [h.findtext("defName") for h in mine])
if fails:
    sys.exit("1 fault: the Hutt is still put together from pieces")
check("a man and a woman have the same one body", len({ET.tostring(e) for e in ext}) == 1 and len({h.findtext("graphicPath") for h in mine}) == 1)
check("the C# is compiled into the mod", "RSW_OneBody.cs" in (MOD / "Source/RSW_StarWarsRaces.csproj").read_text(encoding="utf-8"))
e = ext[0]
for f in {c.tag for c in e}:
    check(f"the C# has the field {f}", re.search(rf"public [^;{{}}]*\b{f}\b\s*(=|;|,)", src), f)
canvas = float(e.findtext("canvas"))
for side in ("South", "East", "North"):
    off = [float(x) for x in e.findtext(side.lower()).strip("()").split(",")]
    rects = [[float(x) for x in li.text.strip("()").split(",")] for li in e.findall(f"hold{side}/li")]
    check(f"{side}: a click area is given", len(rects) >= 4, len(rects))
    for path in [mine[0].findtext("graphicPath"), e.findtext("asleep"), e.findtext("dead"), e.findtext("dried")]:
        p = MOD / "Textures" / f"{path}_{side.lower()}.png"
        if not p.exists():
            # a slim clone holds no media: git still lists the file, and ./publish checks a full checkout
            listed = subprocess.run(["git", "-C", str(MOD), "ls-files", "--", str(p)], capture_output=True, text=True).stdout.strip()
            check(f"{p.name} is there", bool(listed), p)
            continue
        from PIL import Image
        import numpy as np
        from collections import deque
        im = Image.open(p).convert("RGBA")
        a = np.asarray(im)[..., 3] > 127
        check(f"{p.name}: fine enough for a body of {canvas:g} squares", im.size[0] / canvas >= 256, im.size)
        check(f"{p.name}: not cut off at the edge of the picture", not (a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any()))
        s = np.asarray(im.resize((128, 128)))[..., 3] > 127     # one piece: flood it from one place and nothing is left over
        todo, seen = deque([tuple(np.argwhere(s)[0])]), np.zeros_like(s)
        while todo:
            y, x = todo.popleft()
            if 0 <= y < 128 and 0 <= x < 128 and s[y, x] and not seen[y, x]:
                seen[y, x] = True
                todo.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
        check(f"{p.name}: one body, no piece beside it", (s & ~seen).sum() == 0, int((s & ~seen).sum()))
        if path == mine[0].findtext("graphicPath"):
            n = a.shape[0]
            yy, xx = np.mgrid[0:n, 0:n]
            wx, wz = ((xx + .5) / n - .5) * canvas + off[0], (.5 - (yy + .5) / n) * canvas + off[2]
            held = np.zeros_like(a)
            for r in rects:
                held |= (wx >= r[0]) & (wx < r[0] + r[2]) & (wz >= r[1]) & (wz < r[1] + r[3])
            check(f"{side}: the click area lies on the drawn body", (held & a).sum() / a.sum() > .88 and (held & a).sum() / held.sum() > .78, ((held & a).sum() / a.sum(), (held & a).sum() / held.sum()))
    eyes_path = e.findtext("eyes")
    ep = MOD / "Textures" / f"{eyes_path}_{side.lower()}.png" if eyes_path else None
    if ep is None or not ep.exists():
        listed = ep is not None and bool(subprocess.run(["git", "-C", str(MOD), "ls-files", "--", str(ep)], capture_output=True, text=True, timeout=60).stdout.strip())
        check(f"{ep.name if ep else 'eyes'} is there", listed, ep or eyes_path)
    elif side != "North":
        from PIL import Image
        import numpy as np
        im = Image.open(ep).convert("RGBA")
        a = np.asarray(im)[..., 3] > 127
        check(f"{ep.name}: the eyes are painted", a.any())
        check(f"{ep.name}: fine enough for a body of {canvas:g} squares", im.size[0] / canvas >= 256, im.size)
        check(f"{ep.name}: not cut off at the edge of the picture", not (a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any()))
    else:
        check(f"{ep.name} is there", True)
# where the living faces lie beside this mod (their own mod, not on main yet): a mouth moved in the profile drew a black beak before the lips (seen live 2027-01-01)
for p in sorted((MOD.parent / "Faces/Textures/RM_Faces/People/Hutt").glob("jaw_*_east.png")):
    from PIL import Image
    import numpy as np
    im = np.asarray(Image.open(p).convert("RGBA")).astype(int)
    solid = [(y, np.nonzero(im[y, :, 3] > 250)[0]) for y in range(im.shape[0])]
    black = sum(1 for y, x in solid if len(x) and im[y, x[-1], :3].max() < 24)
    check(f"{p.name}: no black before the lips", black == 0, f"{black} rows of black")
tree = ET.parse(MOD / "Patches/RSW_OneBody.xml").getroot()
named = {el.text.split(".")[-1] for el in tree.iter() if (el.text or "").startswith("RimMandrake.StarWars.Races.")}
check("every worker that the patch hangs on the tree is in the C#", named and all(re.search(rf"class {n}\b", src) for n in named), named)
full_py = MOD / "_artsrc/hutt_one_body/full.py"
with tempfile.TemporaryDirectory() as td:
    td_path = Path(td)
    (td_path / "hutt_mesh.py").write_text("import pathlib, sys\npathlib.Path(sys.argv[2]).write_bytes(b'ok')\n", encoding="utf-8")
    r_mesh = subprocess.run([sys.executable, str(full_py), "mesh", "rest"], cwd=td_path, capture_output=True, text=True, timeout=60)
    check("full.py mesh creates m/ in a clean directory", r_mesh.returncode == 0 and (td_path / "m/rest_e.npz").is_file(), (r_mesh.returncode, r_mesh.stderr.strip()))
    r_eyes = subprocess.run([sys.executable, str(full_py), "jobs", "eyes"], cwd=td_path, capture_output=True, text=True, timeout=60)
    jobs = json.loads((td_path / "jf.json").read_text(encoding="utf-8")) if r_eyes.returncode == 0 and (td_path / "jf.json").is_file() else []
    bad_jobs = [j for j in jobs if j.get("only") != "eyes" or "m/eyes_" in j.get("mesh", "")]
    check("full.py jobs eyes emits only eye jobs and no bogus m/eyes_* mesh", r_eyes.returncode == 0 and bool(jobs) and not bad_jobs, (r_eyes.returncode, bad_jobs[:3]))
print("%d fault(s)" % len(fails))
sys.exit(1 if fails else 0)
