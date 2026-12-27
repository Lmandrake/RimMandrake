#!/usr/bin/env python3
"""live_looks.py: the painted clothes on people in a running game, look by look, front, side and back.

    live_looks.py wear OUT.json                     what each look wears (def, stuff, dye, style); here, with the garment list
    live_looks.py film WEAR.json TOOLS OUT PASS...  in the game that TOOLS (a HanSolo run's tools/ folder) holds; the pictures go to OUT

A PASS is <set>:<paint>[:close]. set: first | rest | all | kids | other, or looks with a comma between. paint: painted (the mod as it ships),
own (both parts off: the pictures as their mods and the game draw them), program (the program on for every other mod: set `other`), plain (painted clothes on people of the
game: the Faces mod off). A third part `:close` takes one person at a time, very near.
The set `walk` is a film: fifteen people in the clothes of TOWN walk about on a field; the frames go to OUT/film_walk_<paint>_{near,play}/.
The people are RM_FaceDebug.Three of the Faces mod: one person three times, facing south, east and north. Five persons stand in a
row, one of each body: Male, Female, Hulk, Fat, Thin. For a look the camera takes the whole row at play zoom (48 pixels a cell),
then two persons at a time, near. A garment that the game refuses to put on is written to OUT/said.txt."""
from __future__ import annotations
import argparse, json, os, re, shutil, sys, time
from pathlib import Path

FIRST = ["shirt", "collarshirt", "duster", "parka", "flakvest", "tribal", "robe", "cape", "marine", "cowboyhat", "marinehelmet", "simplehelmet"]
DYES = ["150,120,90", "120,130,110", "170,150,120", "140,90,70", "110,120,140"]
BASE = {"SimpleHelmet": "Apparel_SimpleHelmet", "AdvancedHelmet": "Apparel_AdvancedHelmet", "ReconHelmet": "Apparel_ArmorHelmetRecon",
        "PowerArmorHelmet": "Apparel_PowerArmorHelmet", "CataphractHelmet": "Apparel_ArmorHelmetCataphract", "FlakJacket": "Apparel_FlakJacket",
        "Duster": "Apparel_Duster", "Jacket": "Apparel_Jacket", "Parka": "Apparel_Parka", "WarMask": "Apparel_WarMask"}
OTHER = {"vae_suit": "VAE_Apparel_SuitJacket", "vae_poncho": "VAE_Apparel_TribalPoncho", "vae_overalls": "VAE_Apparel_Overalls", "vae_military": "VAE_Apparel_MilitaryJacket",
         "vae_tunic": "VAE_Apparel_Tunic", "app_poncho": "Apparello_PonPon", "app_longcoat": "Apparello_Longlylonglong", "app_raider": "Apparello_Skull",
         "app_brocade": "Apparello_Brocade", "app_steamhull": "Apparello_Steamhull"}
PALE, DARK = "0.93;0.76;0.62", "0.42;0.28;0.20"
PEOPLE = [("Male", "RM_Head_ManB", "RM_Hair_Swept;0.36;0.23;0.14", "RM_Beard_Boxed", "Male", PALE), ("Female", "RM_Head_WomanB", "RM_Hair_Loose;0.52;0.27;0.13", "NoBeard", "Female", PALE),
          ("Male", "RM_Head_ManB", "RM_Hair_Swept;0.13;0.11;0.10", "RM_Beard_Full", "Hulk", DARK), ("Male", "RM_Head_ManE", "RM_Hair_Tousled;0.72;0.56;0.33", "NoBeard", "Fat", PALE),
          ("Female", "RM_Head_WomanF", "RM_Hair_Long;0.12;0.10;0.09", "NoBeard", "Thin", "0.86;0.68;0.53")]

TOWN = [
    "Apparel_CollarShirt::190,180,160:+Apparel_Duster::120,85,60:+Apparel_CowboyHat::120,85,55:", "Apparel_BasicShirt::130,125,110:+Apparel_FlakVest::190,190,150:", "Apparel_Parka::90,105,120:+Apparel_Tuque::140,60,50:",
    "Apparel_CollarShirt::200,190,170:+Apparel_Cape::140,50,50:", "Apparel_TribalA::130,100,70:", "Apparel_Robe::165,145,110:", "Apparel_BasicShirt::90,100,120:+Apparel_FlakVest:::+Apparel_SimpleHelmet:::",
    "Apparel_PowerArmor::200,200,205:+Apparel_PowerArmorHelmet::200,200,205:", "Apparel_CollarShirt::90,110,140:+Apparel_LabCoat::220,220,215:", "Apparel_PlateArmor:::", "Apparel_Jacket::120,110,80:+Apparel_BasicShirt::200,195,180:",
    "Apparel_BasicShirt::120,60,50:+Apparel_BowlerHat::60,55,50:", "Apparel_CollarShirt::150,160,150:", "Apparel_TribalA::95,110,80:+Apparel_WarVeil::120,70,50:", "Apparel_ArmorRecon::120,140,110:"]
GAMES = [("Male", "Male_AverageNormal", "Shaved", "NoBeard", "Male", PALE), ("Female", "Female_AverageNormal", "Shaved", "NoBeard", "Female", PALE)]      # with the game's own heads


def wear(out):
    from looks import LOOKS
    from orders import garments
    g, rows = garments(), {}
    for i, s in enumerate(LOOKS):
        if s == "shirt_bare": continue
        r = g[LOOKS[s]["name"]]; name, style = r["name"], ""
        if r["kind"] == "style":
            style = name; item = r.get("item", "").split("/")[-1]
            name = "Apparel_CeremonialCultistMask" if style.startswith("Ceremonial") else "Apparel_CultistMask" if style.startswith("Cultist") else BASE.get(item, "Apparel_ArmorMarineHelmetPrestige")
        cloth = bool({"Fabric", "Leathery"} & set(r.get("stuff") or []))
        spec = f"{name}::{DYES[i % 5] if cloth else ''}:{style}"
        kid = r.get("stages") == "Child"; under = not kid and (LOOKS[s].get("head") or r["kind"] == "style" and "Shell" not in (r.get("layers") or []) or "" in r["pictures"])
        rows[s] = dict(wear=("Apparel_BasicShirt::130,120,105+" if under else "") + spec, set="kids" if kid else "first" if s in FIRST else "rest")
    for s, d in OTHER.items(): rows[s] = dict(wear=f"{d}::{DYES[len(rows) % 5]}", set="other")
    Path(out).write_text(json.dumps(rows, indent=1)); print(len(rows), "looks")


def film(wearfile, tools, out, passes):
    sys.path.insert(0, tools)
    from rbpy import call, sc
    rows = json.loads(Path(wearfile).read_text()); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    wg, gd = os.environ["WG"], os.environ["GD"]; said = open(out / "said.txt", "a")
    def say(*a): t = time.strftime("%H:%M:%S ") + " ".join(str(x)[:400] for x in a); print(t, flush=True); said.write(t + "\n"); said.flush()
    def face(m, a=" "): return str(sc("RM_Faces.RM_FaceDebug", m, a))
    def mine(c, m, a): return str(sc("RimMandrake.PaintedClothes." + c, m, a))
    def frames(name, n):
        src, to = Path(gd) / "Mods/Faces/_cap" / name, out / f"film_{name}"; shutil.rmtree(src, ignore_errors=True); shutil.rmtree(to, ignore_errors=True); t = time.time()
        call("jawa/frame_burst", frames=n, w=1920, h=1080, folder=f"{wg}\\Mods\\Faces\\_cap\\{name}", timeoutMs=150000)
        say("film", name, f"{time.time() - t:.1f} s"); shutil.move(src, to)
    def shot(name):
        src = Path(gd) / "Mods/Faces/_cap" / name; shutil.rmtree(src, ignore_errors=True)
        call("jawa/frame_burst", frames=1, w=1920, h=1080, folder=f"{wg}\\Mods\\Faces\\_cap\\{name}", timeoutMs=60000)
        got = sorted(src.glob("*.png"))
        if got: shutil.move(got[0], out / f"{name}.png"); shutil.rmtree(src, ignore_errors=True)
        else: say("NO PICTURE", name)
    call("jawa/calm_profile", action="arm", driver="hansolo")
    for sw in ("showStyles", "showLanguages", "lampShow"): sc("RM_Faces.RM_FacesMod", "Set", sw + "|false")
    call("jawa/set_fog", action="unfogAll"); call("jawa/fixed_sun", action="mode", mode="all")
    def stage(row, z):
        result = []
        for w, (sex, head, hair, beard, body, skin) in enumerate(row):
            t = face("Three", "|".join(("Colonist", sex, head, hair, beard, body, skin, "-", str(12 + 8 * w), str(z))))
            say("three", body, t)
            result.append(re.search(r"ids=(\S+)", t)[1])
        return result

    people = out / "people.json"
    if people.exists():
        ids = json.loads(people.read_text())
    else:
        face("Clear", "4|4|72|72")
        ids = stage(PEOPLE, 10) + stage(PEOPLE[:2], 24) + stage(GAMES, 38)
        say(mine("ClothesStage", "Child", ",".join(ids[5:7])))
        people.write_text(json.dumps(ids))
    say(face("Clean", "film")); face("Noon", "27|10|11.25"); face("Go"); time.sleep(3)      # the camera is slow the first time
    for p in passes:
        which, paint, close = (p.split(":") + [""])[:3]; sc("RM_Faces.RM_FacesMod", "Set", "enabled|" + ("false" if paint == "plain" else "true"))
        say("pass", p, mine("Wardrobe", "Switch", {"painted": "true|false", "plain": "true|false", "own": "false|false", "program": "true|true"}[paint]))
        if which == "walk":
            for i, w in zip(ids[:5], range(0, 15, 3)):
                for one, wear in zip(i.split(","), TOWN[w:w + 3]): say(mine("ClothesStage", "Dress", f"{one}|{wear}"))
            say(face("Floor", "Soil"), face("Clear", "8|50|44|24")); time.sleep(4)
            for tag, size, field in (("near", 4.6, "21|57|14|8"), ("play", 11.25, "14|52|28|18")):
                face("Noon", f"28|61|{size}"); face("Go"); say(mine("ClothesStage", "Walk", ",".join(ids[:5]) + "|" + field)); time.sleep(1.5); frames(f"walk_{paint}_{tag}", 200)
            for i in ids[:5]:
                for one, side in zip(i.split(","), (2, 1, 0)): face("Turn", f"{one}|{side}")      # back to front, side, back for the next pass
            continue
        names = [s for s in rows if rows[s]["set"] == which or which == "all" and rows[s]["set"] in ("first", "rest")] or which.split(",")
        for s in names:
            kid = rows[s]["set"] == "kids"
            if kid and paint == "plain" and len(ids) == 9:
                ids.extend(stage(GAMES, 46))
                say(mine("ClothesStage", "Child", ",".join(ids[9:11])))
                people.write_text(json.dumps(ids))
            if paint == "plain":
                group, z = (ids[9:11], 46) if kid else (ids[7:9], 38)
            else:
                group, z = (ids[5:7], 24) if kid else (ids[:5], 10)
            t = mine("ClothesStage", "Dress", ",".join(group) + "|" + rows[s]["wear"])
            if t.strip() != "dressed;": say(s, t)
            if paint != "own": time.sleep(.5)
            if paint == "program":      # the program works on a second thread, for some seconds on a busy machine
                face("Noon", f"27|{z}|11.25"); face("Go"); time.sleep(1)      # it starts on a garment when the camera sees it
                for _ in range(120):
                    if mine("Wardrobe", "Looks", "no garment").startswith("0 in work"): break
                    time.sleep(.5)
                else: say(s, "the program still works after 60 s: the pictures show a garment as drawn")
                time.sleep(.5)
            views = [("play", 27, 11.25), ("near0", 18, 4.6), ("near1", 34, 4.6)] if len(group) == 5 else [("near0", 18, 4.6)]
            if close: views = [("play", 27, 11.25)] + [(f"close{i}", 14 + 8 * i, 2.1) for i in range(len(group))]
            for tag, x, size in views:
                face("Noon", f"{x}|{z}|{size}"); face("Go"); time.sleep(.25); shot(f"{s}_{paint}_{tag}")
        say(mine("Wardrobe", "Looks", " "))
    say("END")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="do", required=True)
    w = sub.add_parser("wear"); w.add_argument("out")
    f = sub.add_parser("film"); f.add_argument("wear"); f.add_argument("tools"); f.add_argument("out"); f.add_argument("passes", nargs="+")
    a = ap.parse_args(); wear(a.out) if a.do == "wear" else film(a.wear, a.tools, a.out, a.passes)
