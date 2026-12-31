#!/usr/bin/env python3
"""builds.py: which finished build of each mod the idle games play, and the mod list of one play.

A build is a folder of a git commit, never a live working folder: a HanSolo run that goes on changes its `mod/` under a game.
  finished build of a run   the run folder at the newest commit that holds its DONE file (at HEAD, or the commit before the
                            last deletion of DONE). A run that never had a DONE has no finished build.
  shared folders            CreatureBehaviors, EnvironmentalHazards and the others of SHARED: alone, a run's own copy, because the
                            run built and tested against it; together, the one copy of the run SharedBiomeEngine, which is made to be it.
  every other folder        together, the newest of two: the run whose name it has (or, with none, each finished run that carries it), and
                            RimMandrake origin/main, where a passed build lands and is mended.

Page: design/specs/2026-12-27-idle-play/boundary.md. Tests: selftest_idle_play.py.
"""
import argparse
import collections
import errno
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import io
import zlib
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
HANSOLO = os.path.expanduser(os.environ.get("HANSOLO_ROOT", "~/hansolo"))
RM = os.path.expanduser(os.environ.get("IDLE_PLAY_RM", "~/rm/bench"))
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
SHARED_RUN = "SharedBiomeEngine"
SHARED = ("CreatureBehaviors", "EnvironmentalHazards", "ExplosiveGrowth", "Wreckage", "AcousticScanner", "ProximityHatch", "HugeThings")
FOLDER = {"Warscar": "Scarlands"}           # a run whose mod folder has another name (HanSolo next_step.FOLDER)
NOT_A_MOD = ("WholeGame", "GraffitiBlind", "GraffitiBlindOpus", "GraffitiBlindSonnet")     # trials: no build of a mod to ship
TEST_MOD = re.compile(r"^mandrake\.test\.|TestLand$|DoorTest$", re.I)
SHIP = ("About", "Assemblies", "Defs", "Languages", "Patches", "Textures", "Sounds", "Shaders", "WorldLooks", "LoadFolders.xml", "1.6", "1.7", "Common", "Biomes")
BASE = ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.royalty", "ludeon.rimworld.ideology", "ludeon.rimworld.biotech",
        "ludeon.rimworld.anomaly", "ludeon.rimworld.odyssey", "brrainz.rimbridgeserver", "ray1203.simplecamerasetting",
        "void.charactereditor"]
SOUTH = "mandrake.rm.southdrawsfront"
BIOMES = "mandrake.rm.biomes"               # the joined big mod: it holds the biome folders of main, so never beside a biome's own folder


STUB = "IdlePlayBiomesId"


# budget: danger=a hung git holds a lane, and with it a game; longest=28 s (all builds of the list, Archmagi 2026-12-27)
GIT_S = 1200


class CouldNotLook(Exception):
    pass


def git(root, *args, text=True):
    p = subprocess.run(["git", "-C", root, *args], capture_output=True, text=text, timeout=GIT_S)
    if p.returncode:
        raise CouldNotLook("git %s in %s: %s" % (" ".join(args)[:120], root, (p.stderr if text else p.stderr.decode())[-300:].strip()))
    return p.stdout


def runs_at_head(root):
    """-> the builder run folders of the clone, oldest first. A review run and a trial are none."""
    names = [n.split("/")[-1] for n in git(root, "ls-tree", "-d", "--name-only", "HEAD", "runs/").split()]
    out = [n for n in names if re.match(r"^[A-Za-z]+-\d{8}T\d{6}Z$", n) and "Review" not in n and n.split("-")[0] not in NOT_A_MOD]
    return sorted(out, key=lambda n: n.rsplit("-", 1)[-1])


def finished_at(root, run):
    """-> (commit, live) of the newest state of `run` that had a DONE, or (None, live). live: the run goes on after it."""
    path = "runs/%s/DONE" % run
    if git(root, "ls-tree", "--name-only", "HEAD", path).strip():
        return git(root, "rev-parse", "HEAD").strip(), False
    gone = git(root, "log", "-1", "--diff-filter=D", "--format=%H", "HEAD", "--", path).strip()
    return (git(root, "rev-parse", gone + "^").strip() if gone else None), True


def about(root, rev, folder):
    """-> {pid, version, deps, after, before, bad} of the mod in `folder` at `rev`."""
    raw = git(root, "show", "%s:%s/About/About.xml" % (rev, folder), text=False)
    return read_about(raw)


def read_about(raw):
    r = ET.fromstring(raw)

    def many(tag):
        out = []
        for t in (tag, tag + "ByVersion/v1.7"):
            for li in (r.find(t) if r.find(t) is not None else []):
                out.append((li.findtext("packageId") or li.text or "").strip().lower())
        return [x for x in out if x]
    return {"pid": (r.findtext("packageId") or "").strip().lower(), "name": (r.findtext("name") or "").strip(),
            "version": (r.findtext("modVersion") or "").strip(), "deps": many("modDependencies"),
            "after": many("loadAfter") + many("forceLoadAfter"), "before": many("loadBefore") + many("forceLoadBefore"),
            "bad": many("incompatibleWith")}


def build(root, rev, folder, run, live=False):
    d = about(root, rev, folder)
    d.update(folder=folder.split("/")[-1], root=root, rev=rev, path=folder, run=run, live=live,
             tree=git(root, "rev-parse", "%s:%s" % (rev, folder)).strip()[:12])
    return d


def inventory(root=None, rm=None):
    """-> {"runs": {mod: {run, rev, live, folders: {folder: build}}}, "main": {folder: build}, "none": [runs with no finished build]}"""
    root, rm = root or HANSOLO, rm or RM
    runs, none = {}, []
    for run in runs_at_head(root):
        rev, live = finished_at(root, run)
        if not rev:
            none.append(run)
            continue
        dirs = [p for p in git(root, "ls-tree", "-d", "--name-only", rev, "runs/%s/mod/" % run).split("\n") if p]
        got = {}
        for p in dirs:
            try:
                b = build(root, rev, p, run, live)
            except (CouldNotLook, ET.ParseError):
                continue                            # _Shared and the like: no About.xml, so no mod
            if b["pid"] and not TEST_MOD.search(b["pid"]):
                got[b["folder"]] = b
        if got:
            runs[run.split("-")[0]] = {"run": run, "rev": rev, "live": live, "folders": got}    # the newest finished run of a mod wins
    main = {}
    for tier in TIERS:
        for p in git(rm, "ls-tree", "-d", "--name-only", "origin/main", "src/%s/" % tier).split("\n"):
            if p:
                try:
                    b = build(rm, "origin/main", p, "main")
                except (CouldNotLook, ET.ParseError):
                    continue
                main[b["folder"]] = b
    return {"runs": runs, "main": main, "none": none}


def own_folder(mod):
    return FOLDER.get(mod, mod)


def touched(b, _seen={}):
    """-> when the build's folder last changed on its own branch (a commit's time)."""
    k = (b["root"], b["rev"], b["path"])
    if k not in _seen:
        _seen[k] = int(git(b["root"], "log", "-1", "--format=%ct", b["rev"], "--", b["path"]).strip() or 0)
    return _seen[k]


def version(b):
    """-> (1, 0, 5): the version of the About file as numbers; () when it has none."""
    return tuple(int(x) for x in re.findall(r"\d+", b["version"] or ""))


def one_copy(inv, when=touched):
    """-> {folder: build}: the one build of each folder when all mods play together: the shared run's copy of a shared folder; else the
    newest of the folder's own run and main; else, for a folder that no run is named after, the newest of its carriers and main. The
    version says which is newest, and the time only between equals: a new picture in main is no landing of the finished build."""
    carried = collections.defaultdict(list)
    for mod, r in inv["runs"].items():
        for f, b in r["folders"].items():
            carried[f].append((mod, b))
    out = {}
    for f, at in carried.items():
        shared = [b for m, b in at if m == SHARED_RUN and f in SHARED]
        mine = [b for m, b in at if own_folder(m) == f] or [b for _m, b in at]
        pool = shared or mine + ([inv["main"][f]] if f in inv["main"] else [])
        out[f] = pool[0] if len({b["tree"] for b in pool}) == 1 else max(pool, key=lambda b: (version(b), when(b)))
    return out


def by_pid(builds):
    return {b["pid"]: b for b in builds.values()}


def workshop(places):
    """-> {packageId: folder} of the third-party mods in `places` (a game's Mods, Steam's Workshop); the first place wins."""
    out = {}
    for place in places:
        if not os.path.isdir(place):
            continue
        for n in sorted(os.listdir(place)):
            p = os.path.join(place, n, "About", "About.xml")
            if n.isdigit() and os.path.isfile(p):
                try:
                    pid = read_about(open(p, "rb").read())["pid"]
                except (ET.ParseError, OSError):
                    continue
                out.setdefault(pid, os.path.join(place, n))
    return out


def biomes_stub(lst, store, rm=None):
    """-> `lst` and one empty mod with the id of the joined big mod Baroque Biomes, after each of its parts. The finished builds load the
    parts as mods of their own, so nothing has that id, and what other mods ask of it (`loadAfter`, `MayRequire`) falls away: the
    Bestiary's bloddle plant then loads before Stillsand's murrowbulb that it copies, and no new game starts (2026-12-27)."""
    entries = json.loads(git(rm or RM, "show", "origin/main:src/RimMandrake/Biomes.compose.json"))
    names = {e["source"].split("/")[-1] for e in entries["entries"] if e.get("wave", 0) <= entries.get("compose_wave", 0)}
    parts = sorted(b["pid"] for b in lst if b["folder"] in names)
    if not parts or any(b["pid"] == BIOMES for b in lst):
        return lst
    to = os.path.join(store, STUB)
    os.makedirs(os.path.join(to, "About"), exist_ok=True)
    with open(os.path.join(to, "About", "About.xml"), "w", encoding="utf-8") as fh:
        fh.write("<ModMetaData><packageId>%s</packageId><name>Baroque Biomes (id only)</name><author>idle play</author>"
                 "<supportedVersions><li>1.6</li><li>1.7</li></supportedVersions></ModMetaData>" % BIOMES)
    return lst + [{"pid": BIOMES, "name": STUB, "version": "", "deps": [], "after": parts, "before": [], "bad": [], "folder": STUB,
                   "dir": to, "tree": "id", "run": "workshop"}]


def closure(want, pools):
    """want: builds. pools: [{packageId: build}], the first that has an id wins. -> (builds in no order, ids that no pool has)"""
    got, missing, todo = {b["pid"]: b for b in want}, [], list(want)
    while todo:
        for d in todo.pop()["deps"]:
            if d in got or d in BASE or d.startswith("ludeon."):
                continue
            hit = next((p[d] for p in pools if d in p), None)
            if hit is None:
                missing.append(d)
            else:
                got[d] = hit
                todo.append(hit)
    return list(got.values()), sorted(set(missing))


def ring_break(after, needs, left):
    """-> the mod of a ring that goes next. The ring is the one that waits for nothing outside itself; in it, first who needs none of
    the others (modDependencies), then who asks for the fewest of them, then the name."""
    here = set(left)

    def reach(i):
        seen, todo = set(), [i]
        while todo:
            for d in (after[todo.pop()] & here) - seen:
                seen.add(d)
                todo.append(d)
        return seen
    rings = {i: reach(i) for i in left}
    ring = min((r for i, r in rings.items() if i in r), key=lambda r: (len(r), sorted(r)))
    return min(ring, key=lambda i: (len(needs[i] & here), len(after[i] & here), i))


def order(builds):
    """The load order: each mod after what it needs, what it asks to load after, and before what it asks to load before."""
    ids = {b["pid"]: b for b in builds}
    after = {i: {d for d in b["deps"] + b["after"] if d in ids and d != i} for i, b in ids.items()}
    for i, b in ids.items():
        for d in b["before"]:
            if d in ids and d != i:
                after[d].add(i)
    out, left = [], list(ids)
    while left:
        ready = [i for i in left if not (after[i] & set(left))]
        if not ready:                               # a ring of loadAfter: break it inside the first ring, where the fewest asks fall
            ready = [ring_break(after, {i: set(ids[i]["deps"]) for i in left}, left)]
        out.append(ready[0])
        left.remove(ready[0])
    return [ids[i] for i in out]


def shipped_parts(root, rev, path):
    names = [n.split("/")[-1] for n in git(root, "ls-tree", "--name-only", rev, path + "/").split("\n") if n]
    parts = [n for n in names if n in SHIP]
    if "LoadFolders.xml" in names:
        text = git(root, "show", "%s:%s/LoadFolders.xml" % (rev, path))
        parts += [f for f in dict.fromkeys(x.strip("/ ").split("/")[0] for x in re.findall(r"<li[^>]*>([^<]*)</li>", text))
                  if f in names and f not in parts]
    return parts


def blank_png(data, _made={}):
    """A picture of the same size in one plain colour. A headless game draws nothing, and the pictures were 2,190 of the 2,290 MB of the
    whole list: the copy to the laptop took over 15 minutes (2026-12-27). What reads the size of a picture still reads it."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 2000:
        return data
    size = struct.unpack(">II", data[16:24])
    if size not in _made:
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        w, h = size
        _made[size] = (data[:8] + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress((b"\0" + b"\x80\x80\x80\xff" * w) * h, 9)) + chunk(b"IEND", b""))
    return min(data, _made[size], key=len)


def export(b, store):
    """Put the build's shipped files in store/<folder>@<tree> once -> that folder. The files are the commit's own, but for the pictures
    (blank_png)."""
    if b.get("dir"):
        return b["dir"]
    to = os.path.join(store, "%s@%s" % (b["folder"], b["tree"]))
    if os.path.isfile(os.path.join(to, "About", "About.xml")):
        return to
    parts = shipped_parts(b["root"], b["rev"], b["path"])
    raw = git(b["root"], "archive", "--format=tar", b["rev"], *["%s/%s" % (b["path"], p) for p in parts], text=False)
    tmp = to + ".part%d" % os.getpid()
    shutil.rmtree(tmp, ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        depth = len(b["path"].split("/"))
        for m in tar.getmembers():
            m.name = "/".join(m.name.split("/")[depth:])
            if m.name and not m.name.endswith((".pdb", ".srchash")):
                if m.isfile() and m.name.lower().endswith(".png"):
                    data = blank_png(tar.extractfile(m).read())
                    to_file = os.path.join(tmp, m.name)
                    os.makedirs(os.path.dirname(to_file), exist_ok=True)
                    with open(to_file, "wb") as fh:
                        fh.write(data)
                    os.utime(to_file, (m.mtime, m.mtime))
                else:
                    tar.extract(m, tmp, filter="data")
    with open(os.path.join(tmp, "About", "About.xml"), encoding="utf-8") as fh:
        text = fh.read()
    if "<li>1.7</li>" not in text and "<li>1.6</li>" in text:         # as HanSolo's kit does at each deploy
        with open(os.path.join(tmp, "About", "About.xml"), "w", encoding="utf-8") as fh:
            fh.write(text.replace("<li>1.6</li>", "<li>1.6</li><li>1.7</li>", 1))
    try:
        os.rename(tmp, to)
    except OSError as e:
        if e.errno not in (errno.EEXIST, errno.ENOTEMPTY) or not os.path.isfile(os.path.join(to, "About", "About.xml")):
            raise
        shutil.rmtree(tmp)
    return to


def sources(b, store):
    """The build's C# files in store/<folder>@<tree>.cs, once -> that folder; empty when the build carries none."""
    to = os.path.join(store, "%s@%s.cs" % (b["folder"], b["tree"]))
    if b.get("dir") or os.path.isdir(to):
        return to
    names = [n for n in git(b["root"], "ls-tree", "-r", "--name-only", b["rev"], "--", b["path"]).splitlines()
             if n.endswith(".cs") and not re.search(r"/(obj|bin|SelfTest)/", n)]
    tmp = to + ".part%d" % os.getpid()
    os.makedirs(tmp)
    if names:
        with tarfile.open(fileobj=io.BytesIO(git(b["root"], "archive", "--format=tar", b["rev"], "--", *names, text=False))) as tar:
            tar.extractall(tmp, filter="data")
    os.replace(tmp, to)
    return to


def home_biomes(folder):
    """-> the defNames of the BiomeDefs of an exported mod, abstract ones left out."""
    out = []
    for base, _d, files in os.walk(folder):
        if "Defs" not in base:
            continue
        for f in sorted(files):
            if f.endswith(".xml"):
                try:
                    r = ET.parse(os.path.join(base, f)).getroot()
                except ET.ParseError:
                    continue
                out += [d.findtext("defName").strip() for d in r.iter("BiomeDef") if d.get("Abstract") != "True" and d.findtext("defName")]
    return list(dict.fromkeys(out))


def label(b):
    return "%s %s" % (b["folder"], b["version"] or "no version")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    inv = inventory()
    if a.json:
        print(json.dumps(inv, indent=1))
    else:
        for mod, r in inv["runs"].items():
            print("%-18s %-38s %s%s  %s" % (mod, r["run"], r["rev"][:10], " (goes on)" if r["live"] else "",
                                          ", ".join("%s %s@%s" % (f, b["version"] or "-", b["tree"][:7]) for f, b in r["folders"].items())))
        print("no finished build:", ", ".join(inv["none"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
