#!/usr/bin/env python3
"""place.py <work dir> stage | install <verdict file> | cast <CastTusken dir>: put the cut textures at their game paths.

stage: into Races and Armoury Textures of this clone directly (for a live look); install: the committed picture is put back
first, then the same files go in through the art ledger, so it records what each one replaced; cast: the copies that the Deep
Desert Tribes mod carries."""
import argparse, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]; V = ("south", "east", "north"); B = ("Male", "Female", "Thin", "Fat", "Hulk")
LOOK = ["Head_MaleA", "Head_MaleB", "Head_Female", "Head_Child", "Body_Child", "Body_Baby"] + ["Wraps_" + b for b in B] + ["Shroud_" + b for b in B[1:]]


def look(d): return {f"{d}{n}_{v}{m}.png": f"{n}_{v}{m}" for n in LOOK for v in V for m in ("", "m")}


def worn(d, src, body=True):
    return {f"{d}_{b + '_' if body else ''}{v}{m}.png": f"{src}{b if body else ''}_{v}{m}" for b in (B if body else ("",)) for v in V for m in ("", "m")}


RACES = look("RimMandrakeSW/Tusken/") | {f"RimMandrakeSW/SWX/Pawn/HeadType/Sov_tusken/HeadSand{s}_{v}.png": f"Head_Wrapped_{v}" for s in "MF" for v in V} | {
    "RimMandrakeSW/OR/OuterRim/XenotypeIcons/Xenotype_Tusken.png": "Icon"}
S, R = "SWApparel/Sovereign_Tuskens/", "SWApparel/Robes/tusken/"
ARMOURY = worn(S + "SandHead", "Head_MaleA", False) | worn(S + "Wraps", "Wraps_") | worn(R + "Apparel", "Robe_") | worn(R + "mask", "Head_MaleB", False) | {
    S + "SandHead.png": "ItemMaskA", S + "SandHead_m.png": "ItemMaskA_m", S + "Wraps.png": "ItemWraps", S + "Wraps_m.png": "ItemWraps_m",
    R + "Apparel.png": "ItemRobe", R + "Apparel_m.png": "ItemRobe_m", R + "mask.png": "ItemMaskB", R + "mask_m.png": "ItemMaskB_m",
    "Weapons/Melee_Sovereign/Stick.png": "Gaffi", "Weapons/Melee_Sovereign/Stick_m.png": "Gaffi_m", "Sovereign_TuskenCycler.png": "Cycler_diag", "kotorslugrifle_tusken.png": "SlugRifle_diag"}
C = "RUT/Tusken/"
CAST = look(C + "Look/") | {f"{C}Head/SandHead_{v}.png": f"Head_Wrapped_{v}" for v in V} | {
    C + "Weapons/Gaffi.png": "Gaffi", C + "Weapons/Gaffi_m.png": "Gaffi_m", C + "Weapons/Cycler.png": "Cycler_flat", C + "Weapons/kotorpistol.png": "ScavPistol", C + "Weapons/kotorionpistol.png": "ScavIonPistol",
    C + "Projectiles/slug.png": "Slug", C + "Projectiles/blaster_red.png": "BoltRed", C + "Projectiles/blaster_blue.png": "BoltBlue", C + "UI/TuskenIcon.png": "Icon"}


def copy(m, tex, dst):
    for rel, n in m.items():
        p = dst / rel; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(tex / f"{n}.png", p)
    print(len(m), "files ->", dst)


def install(m, tex, mod, why):
    sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils/art")); import artledger as L
    L.validate_standalone_install_why(why); base = f"src/RimStarWars/{mod}"; done = {}
    for rel, n in m.items():
        p = ROOT / base / "Textures" / rel; new = (tex / f"{n}.png").read_bytes()
        old = subprocess.run(["git", "show", f"HEAD:{base}/Textures/{rel}"], cwd=ROOT, capture_output=True)
        if old.returncode == 0: p.write_bytes(old.stdout)
        else: p.unlink(missing_ok=True)
        r = L.install(base, rel, L.store_put_bytes(new), why=why); done[r["status"]] = done.get(r["status"], 0) + 1
        assert p.read_bytes() == new, p
    print(mod, done)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work", type=Path); ap.add_argument("act", choices=("stage", "install", "cast")); ap.add_argument("target", nargs="?", help="the verdict file, or the CastTusken dir")
    a = ap.parse_args(); tex = a.work / "tex"
    if a.act != "stage" and not a.target: ap.error(f"{a.act} needs its target")
    if a.act == "cast":
        copy(CAST, tex, Path(a.target) / "Textures")
    for m, mod in ((RACES, "StarWarsRaces"), (ARMOURY, "Armoury")):
        if a.act == "stage": copy(m, tex, ROOT / "src/RimStarWars" / mod / "Textures")
        elif a.act == "install": install(m, tex, mod, "delegated: art " + a.target)
