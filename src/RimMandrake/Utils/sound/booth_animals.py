#!/usr/bin/env python3
"""booth_animals.py: the animals of the voice booth: which of ours need a voice, in what order, with a picture beside a person.

    booth_animals.py list            one line per animal, in the order of the page, then the counts
    booth_animals.py build DEST      write DEST/animals.json and DEST/pictures/<id>.png

Read from our own source (src/**/Defs, ParentName followed) and booth_animals.txt (kinds, hints, lines, shared voices).
An animal needs a voice when the game would play nothing for it, a sound of the base game (Pawn_<Animal>_Call), or a
stand-in of the sound roster (infrastructure/sound/needs/).
Design: design/specs/2026-12-31-voice-booth/boundary.md. Checks: selftest_voice_booth.py.
Exit 0 done; 1 an animal has no kind in booth_animals.txt, or a name there is no animal of ours; 2 a bad call.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
from voices import STANDIN  # noqa: E402  (the mark that voices.py puts on the lock of a stand-in)

REPO = Path(os.environ.get("SOUND_REPO") or HERE.parents[3])
DATA = HERE / "booth_animals.txt"
# budget: danger=a hung git holds the build for good; longest=1 s
CALL_S = 600
CALLS = (("call", "Call", "It says this by itself, every minute or so."),
         ("angry", "Angry", "It says this when it attacks."),
         ("hurt", "Hurt", "It says this when it is hit."),
         ("death", "Death", "It says this once, when it dies."))
SOUNDS = ("soundCall", "soundAngry", "soundWounded", "soundDeath")
SKIP = {"bin", "obj", "Textures", "Sounds", "Source", "Assemblies", "About", "Languages", "Utils", "rimflow", "bridgetools",
        "HugeThingsTestRaces"}
BASES = {"AnimalThingBase", "BaseInsect", "ThingBaseWolf", "BaseHare", "BaseMechanoidWalker"}
# How much of a game is spent in a land: the seven lands that the first flight reaches count double (design/truestore/
# the_game.md, The premise), the lands under a sea and the frozen dark far from it count a third.
LAND = {"Stillsand": 2, "CrackedLands": 2, "LeaningScrub": 2, "Contagion": 2, "Warscar": 2, "Greentide": 2, "Miasma": 2,
        "TheScald": .35, "TwilightSea": .35, "GreySea": .35, "TheChill": .35, "Umbra": .1, "SleepingIce": .35}


# `heard`: the share of the animals of a land that are this one, over all lands, times the land's weight; a bigger body is noticed
# from farther off (size to the power .35). An animal that no land's list names (a herd beast, vermin of a ship) counts .01.


def full(name):
    return name if re.match(r"(RSW|RUT|JOE|VAEWaste|SWPotF)_", name) else "RM_" + name


def read_data(path=DATA):
    """booth_animals.txt -> dict of its facts."""
    d = {"kind": {}, "also": {}, "mute": [], "first": [], "line": {}, "hint": {}, "kindhint": {}, "extra": {}}
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        ln = raw.strip()
        if not ln or ln.startswith("#"):
            continue
        head, sep, rest = ln.partition(":")
        what, _, name = head.partition(" ")
        rest = rest.strip()
        if not sep or not rest:
            raise ValueError(f"{Path(path).name} line {n}: no fact in {ln[:60]!r}")
        if what == "kind":
            d["kind"].update({full(a): name for a in rest.split()})
        elif what == "also":
            d["also"].update({full(a): full(name) for a in rest.split()})
        elif what in ("mute", "first"):
            d[what] += [full(a) for a in rest.split()]
        elif what == "line":
            d["line"][full(name)] = rest
        elif what in ("hint", "kindhint", "extra"):
            who, _, call = name.partition(".")
            who = who if what == "kindhint" else full(who)
            d[what].setdefault(who, {})[call] = rest
        else:
            raise ValueError(f"{Path(path).name} line {n}: unknown fact {what!r}")
    return d


def stand_in(repo, need):
    """True when the sound roster plays a stand-in for this sound: it plays until the user records or picks another."""
    path = repo / "infrastructure" / "sound" / "needs" / f"{need}.json"
    if not need or not path.is_file():
        return False
    return json.loads(path.read_text(encoding="utf-8")).get("lock_by", {}).get("why", "").startswith(STANDIN)


def read_source(repo=REPO):
    """-> {defName: facts} of each animal race that our source defines."""
    named, races, kinds, wild = {}, {}, {}, collections.defaultdict(dict)
    for root, dirs, files in os.walk(repo / "src"):
        dirs[:] = sorted(x for x in dirs if x not in SKIP)
        for f in sorted(files):
            if not f.endswith(".xml"):
                continue
            try:
                t = ET.parse(os.path.join(root, f)).getroot()
            except ET.ParseError:
                continue
            land = re.sub(r"^(RM|RUT)_|_Biome$|^WildAnimals_|\.xml$", "", re.sub(r"\.xml$", "", f))
            for e in t.iter("wildAnimals"):
                for c in e:
                    a, v = (c.findtext("animal"), c.findtext("commonality")) if c.tag == "li" else (c.tag, c.text)
                    try:
                        wild[land][a] = max(float(v), wild[land].get(a, 0))
                    except (TypeError, ValueError):
                        pass
            if t.tag != "Defs":
                continue
            for e in t:
                if e.get("Name"):
                    named[e.get("Name")] = e
                dn = e.findtext("defName")
                if dn and e.tag == "PawnKindDef":
                    kinds.setdefault(e.findtext("race") or dn, e)
                elif dn and e.tag.endswith(("ThingDef", "AlienRace")):
                    races[dn] = (e, os.path.relpath(os.path.join(root, f), repo))

    def chain(e):
        out = [e]
        while e.get("ParentName") in named and len(out) < 12:
            e = named[e.get("ParentName")]
            out.append(e)
        return out, e.get("ParentName")

    def text(ch, path):
        return next((e.findtext(path) for e in ch if e.find(path) is not None), None)

    out = {}
    for dn, (e, path) in races.items():
        ch, base = chain(e)
        if base not in BASES or not any(c.find("race") is not None for c in ch) or text(ch, "race/intelligence") not in (None, "Animal"):
            continue
        sounds = {}
        for c in reversed(ch):
            for li in c.findall("race/lifeStageAges/li"):
                sounds.update({k: li.findtext(k) for k in SOUNDS if li.findtext(k)})
        k = kinds.get(dn)
        kch = chain(k)[0] if k is not None else []
        adult = next((c.findall("lifeStages/li")[-1] for c in kch if c.findall("lifeStages/li")), None)
        group = [float(v) for e2 in kch[:1] for x in [e2.find("wildGroupSize")] if x is not None
                 for v in re.findall(r"[\d.]+", " ".join(x.itertext()))] or [1.0]       # "3~8", or min and max as two tags
        out[dn] = dict(stand_in=stand_in(repo, sounds.get("soundCall")), name=text(ch, "label") or dn, desc=re.sub(r"\\n|\s+", " ", text(ch, "description") or "").strip(),
                       size=float(text(ch, "race/baseBodySize") or 1), sounds=sounds, file=path, group=sum(group) / len(group),
                       tex=adult.findtext("bodyGraphicData/texPath") if adult is not None else None,
                       draw=adult.findtext("bodyGraphicData/drawSize") if adult is not None else None)
    for land, cast in wild.items():
        total = sum(v * out[a]["group"] if a in out else v for a, v in cast.items()) or 1
        for a, v in cast.items():
            if a in out:
                out[a]["heard"] = out[a].get("heard", 0) + LAND.get(land, 1) * v * out[a]["group"] / total
    return out


def needs_voice(dn, r, all_of_them):
    """True when the game plays nothing, a sound of the base game, or a stand-in, for this animal."""
    call = r["sounds"].get("soundCall")
    if call and not call.startswith(("Pawn_", "Mech_")) and not r.get("stand_in"):
        return False
    twin = dn.startswith("RSW_") and "RM_" + dn[4:] in all_of_them       # the sea beasts stand twice in the source
    return not twin and not re.search(r"Juv$|Placeholder", dn)


def short(desc, most=230):
    """The first sentences of a description, as many as fit."""
    out = ""
    for s in re.findall(r".+?[.!?](?=\s|$)|.+$", desc):
        if out and len(out) + len(s) > most:
            break
        out += s
        if len(out) > most:
            return out[:out.rfind(" ", 0, most)].rstrip(",;:— -") + " ..."
    return out.strip()


def animals(source=None, data=None):
    """-> (the animals of the page in their order, the faults of booth_animals.txt)."""
    src, d = source or read_source(), data or read_data()
    need = {dn for dn, r in src.items() if needs_voice(dn, r, src)}
    quiet = set(d["mute"])
    faults = [f"{dn}: needs a voice and has no kind" for dn in sorted(need - set(d["kind"]) - set(d["also"]) - quiet)]
    named = set(d["kind"]) | set(d["also"]) | set(d["also"].values()) | quiet | set(d["first"]) | set(d["line"]) | set(d["hint"]) | set(d["extra"])
    faults += [f"{dn}: named in booth_animals.txt, and no animal of ours has that name" for dn in sorted(named - set(src))]
    faults += [f"{k}.{c}: no hint for this kind" for k in sorted(set(d["kind"].values())) for c, _, _ in CALLS if c not in d["kindhint"].get(k, {})]
    listed = need - set(d["also"]) - quiet
    faults += [f"{a}: shares the voice of {b}, which is not on the page" for a, b in sorted(d["also"].items()) if a in need - quiet and b not in listed]
    if faults:
        return [], faults
    out = []
    for dn in listed:
        r, kind = src[dn], d["kind"][dn]
        others = [a for a, b in d["also"].items() if b == dn]
        hints = dict(d["kindhint"][kind], **d["hint"].get(dn, {}))
        calls = [dict(key=k, title=t, when=w, hint=hints[k]) for k, t, w in CALLS]
        for k, v in d["extra"].get(dn, {}).items():
            title, _, hint = v.partition("|")
            calls.append(dict(key=k, title=title.strip(), when="", hint=hint.strip()))
        out.append(dict(id=dn, name=r["name"][:1].upper() + r["name"][1:], line=d["line"].get(dn) or short(r["desc"]), kind=kind, size=r["size"],
                        also=[src[a]["name"] for a in others], calls=calls, file=r["file"], tex=r["tex"], draw=r["draw"],
                        heard=round(sum(src[a].get("heard", 0.01) * max(src[a]["size"], .05) ** .35 for a in [dn] + others), 4)))
    first = {dn: i for i, dn in enumerate(d["first"])}
    out.sort(key=lambda a: (first.get(a["id"], 99), -a["heard"], a["name"]))
    return out, []


# ---- the pictures ----------------------------------------------------------------------------------------------

def scene(art, draw, width=960, height=560):
    """The animal beside a person of the game, both at the size that they have there, feet on one line."""
    from PIL import Image
    sys.path.insert(0, str(HERE.parent / "art"))
    import scale_panel as SP
    dx, dy = draw
    box = art.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox() or (0, 0, *art.size)
    w, h = (box[2] - box[0]) * dx / art.width, (box[3] - box[1]) * dy / art.height      # cells that the body really fills
    ppc = min((width - 60) / (w + 2.0), (height - 30) / max(h, 1.75), 260)
    beast = SP._premul_resize(art.crop(box), max(1, round(w * ppc)), max(1, round(h * ppc)))
    man = SP.human_sprite(round(ppc))[0]
    man = man.crop(man.getbbox())
    gap = round(0.35 * ppc)
    out = Image.new("RGBA", (man.width + gap + beast.width + 8, max(man.height, beast.height) + 8), (0, 0, 0, 0))
    out.alpha_composite(man, (4, out.height - 4 - man.height))
    out.alpha_composite(beast, (4 + man.width + gap, out.height - 4 - beast.height))
    return out


def picture(repo, tex, listing):
    """The side view of a texture path, read from git (a slim clone holds no pictures on disk)."""
    import io
    from PIL import Image
    for end in ("_east", "", "_south"):
        hit = listing.get((tex + end).lower())
        if hit:
            raw = subprocess.run(["git", "-C", str(repo), "show", "HEAD:" + hit], capture_output=True, check=True, timeout=CALL_S).stdout
            return Image.open(io.BytesIO(raw)).convert("RGBA")
    return None


def build(dest, repo=REPO):
    rows, faults = animals()
    if faults:
        print("\n".join(faults))
        return 1
    dest = Path(dest)
    (dest / "pictures").mkdir(parents=True, exist_ok=True)
    names = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD", "src"], capture_output=True, text=True, check=True, timeout=CALL_S).stdout
    listing = {m[1].lower(): m[0] for m in re.finditer(r"^src/.*?/Textures/(.*)\.png$", names, re.M)}
    bare = []
    for a in rows:
        nums = [float(v) for v in re.findall(r"[\d.]+", a["draw"] or "1")]
        art = picture(repo, a["tex"] or "", listing)
        if art is None:
            bare.append(a["id"])
            continue
        scene(art, (nums[0], nums[-1])).save(dest / "pictures" / (a["id"] + ".png"))
        a["picture"] = True
    tmp = dest / "animals.json.tmp"
    tmp.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, dest / "animals.json")
    print(f"{len(rows)} animals, {sum(len(a['calls']) for a in rows)} calls, {len(rows) - len(bare)} pictures"
          + (f"; NO PICTURE: {' '.join(bare)}" if bare else ""))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="do", required=True)
    sp.add_parser("list")
    sp.add_parser("build").add_argument("dest")
    a = ap.parse_args(argv)
    if a.do == "build":
        return build(a.dest)
    rows, faults = animals()
    for a in rows:
        print(f"{a['id']:34} {a['kind']:9} size {a['size']:<5g} heard {a['heard']:.3f}  {a['name']}" + (f" (+{len(a['also'])})" if a["also"] else ""))
    print("\n".join(faults) or f"{len(rows)} animals, {sum(len(a['calls']) for a in rows)} calls")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
