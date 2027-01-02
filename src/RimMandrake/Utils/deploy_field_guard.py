#!/usr/bin/env python3
"""deploy_field_guard.py: an XML field that the deployed DLL does not have.

The game drops such a field with one red line, and the mod then works without it. Two mods that ship on their own make the case: on 2027-01-01 a new
Droidworks wrote <elsewhereAway> into a def of an old Inhabited, in four games.

What is read. In the XML of each mod: each def whose tag is a full type name (RimMandrake.Inhabited.SettlementManifestDef), each element with such a
Class="...", and the <value> of a patch whose xpath ends at such a def. In the DLLs: the names, by their bytes. A field name stands in a DLL as
name + NUL, so a name that is not there is surely no field. It is looked for in the DLL of the type, in the mod DLLs that this DLL uses, and in the
game's own Assembly-CSharp. A type whose DLL is not deployed is not judged.

A field that a PatchOperationRemove of a deployed mod takes off is not judged. What is not read: fields below the first level of a def or a Class element, and a name that is in the DLL for another reason (<tile>).

    python3 src/RimMandrake/Utils/deploy_field_guard.py GAME_MODS_FOLDER [--with MOD_FOLDER ...] [--only MOD ...]
        --with: judge the folder as if these mods were copied in (a mod folder of the same name is replaced)
        exit 0 clean, 1 a field is missing, 2 could not look
"""
import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

TYPE = re.compile(r"^(?:[A-Za-z_]\w*\.)+[A-Za-z_]\w*$")
TAIL = re.compile(r"((?:[A-Za-z_]\w*\.)+[A-Za-z_]\w*)(?:\[[^\]]*\])?\s*$")
OURS = (b"RimMandrake.", b"RimStarWars.", b"RimUtinni.")
SKIP_DIRS = {"Source", "Textures", "Sounds", "Languages", "AssetBundles", ".git", "__pycache__", "art_source"}
# A patch that takes an old field off again: .../li[@Class="Type"]/field
REMOVED = re.compile(r"""@Class=["']([\w.]+)["']\]/(\w+)\s*$""")
# Members of every patch operation and the like that the engine reads by itself.
ENGINE = {"defName", "label", "description"}


def files(root, ext):
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            if n.lower().endswith(ext):
                yield os.path.join(base, n)


def dll_files(root):
    """The DLLs that the game loads: <mod>/Assemblies and <mod>/<version or Common>/Assemblies."""
    for pattern in ("Assemblies/*.dll", "*/Assemblies/*.dll"):
        yield from glob.glob(os.path.join(glob.escape(root), pattern))


def read(path):
    with open(path, "rb") as f:
        return f.read()


def ours(root):
    """A mod of this project: only its XML is read."""
    try:
        return b"mandrake." in read(os.path.join(root, "About", "About.xml")).lower()
    except OSError:
        return False


def game_assembly(mods_folder):
    """The game's own Assembly-CSharp.dll: beside Mods since 1.7, in the Managed folder before. None: not there."""
    game = os.path.dirname(os.path.abspath(mods_folder))
    places = [game, os.path.join(game, "RimWorldWin64_Data", "Managed")]
    return next((p for p in (os.path.join(d, "Assembly-CSharp.dll") for d in places) if os.path.isfile(p)), None)


class Dlls:
    """The names in the DLLs of a set of mods, and in the game's own assembly. A DLL of another author is read when one of ours uses it."""

    def __init__(self, mods, assembly=None):
        self.paths = {}                                       # assembly name -> files
        with ThreadPoolExecutor(8) as pool:
            for found in pool.map(lambda r: list(dll_files(r)), mods.values()):
                for p in found:
                    self.paths.setdefault(os.path.basename(p)[:-4], []).append(p)
        self.game = read(assembly) if assembly else b""
        self.data, self.near, self.homes, self.known = {}, {}, {}, {}
        mine = {p for r in mods.values() if ours(r) for p in dll_files(r)}
        self.mine = [n for n, ps in self.paths.items() if mine.intersection(ps)]

    def copies(self, name):
        if name not in self.data:
            self.data[name] = [read(p) for p in self.paths[name]]
        return self.data[name]

    def home(self, full):
        """The DLLs in which the type stands: its short name and its namespace are both there."""
        if full not in self.homes:
            space, name = full.rsplit(".", 1)
            a, b = name.encode() + b"\0", space.encode() + b"\0"
            found = [n for n in self.mine if any(a in d and b in d for d in self.copies(n))]
            # A DLL that only uses the type holds its name too; the one named as the namespace is named first in the finding.
            self.homes[full] = sorted(found, key=lambda n: (n != space, not space.endswith(n), n))
        return self.homes[full]

    def around(self, name):
        """The bytes of this DLL and of each mod DLL that it uses."""
        if name not in self.near:
            words = {w for d in self.copies(name) for w in re.findall(rb"[\w.\-]+(?=\0)", d)}
            self.near[name] = self.copies(name) + [d for n in self.paths if n != name and n.encode() in words for d in self.copies(n)]
        return self.near[name]

    def has(self, full, field):
        key = (full, field)
        if key not in self.known:
            raw = field.encode()
            end, alias = raw + b"\0", bytes([min(len(raw), 127)]) + raw          # a field, or a [LoadAlias("...")]
            self.known[key] = any(end in d or alias in d for n in self.home(full) for d in self.around(n)) or end in self.game
        return self.known[key]


def uses(root):
    """(type, field) for each field that one XML document gives to a type with a full name."""
    def walk(e, is_def=False):
        full = e.tag if is_def and isinstance(e.tag, str) else None
        cls = e.get("Class")
        if cls and TYPE.match(cls):
            full = cls
        if full and TYPE.match(full):
            for c in e:
                if isinstance(c.tag, str) and c.tag != "li" and c.tag not in ENGINE:
                    yield full, c.tag
        for c in e:
            yield from walk(c)

    if root.tag == "Defs":
        for d in root:
            yield from walk(d, True)
        return
    yield from walk(root)
    for op in root.iter():
        xpath, value = op.find("xpath"), op.find("value")
        if xpath is None or value is None or not str(op.get("Class")).endswith("PatchOperationAdd"):
            continue
        m = TAIL.search(xpath.text or "")
        if m:
            for c in value:
                if isinstance(c.tag, str) and c.tag != "li":
                    yield m.group(1), c.tag


def check(mods, assembly=None, only=None):
    """mods: {name: folder}. Returns (findings, count of fields judged); a finding is (mod, file, type, field, [DLL])."""
    dlls = Dlls(mods, assembly)
    mine = {n: r for n, r in mods.items() if ours(r)}
    if only is not None and not any(list(dll_files(mods[n])) for n in only if n in mods):
        mine = {n: r for n, r in mine.items() if n in only}   # no DLL changes, so the XML of the other mods stands as it stood
    with ThreadPoolExecutor(8) as pool:
        listed = [(n, r, p) for (n, r), ps in zip(mine.items(), pool.map(lambda r: list(files(r, ".xml")), mine.values())) for p in ps]
        texts = list(pool.map(lambda x: read(x[2]), listed))
    seen, removed = {}, set()
    for (mod, root, p), raw in zip(listed, texts):
        if not any(o in raw for o in OURS):
            continue
        try:
            doc = ET.fromstring(raw)
        except ET.ParseError:
            continue                                          # the XML checks of the deploy say so
        for op in doc.iter():
            if op.get("Class") == "PatchOperationRemove":
                removed.update(REMOVED.findall(op.findtext("xpath") or ""))
        for use in set(uses(doc)):
            if use[0].encode().startswith(OURS):
                seen.setdefault(use, []).append((mod, os.path.relpath(p, root)))
    out, judged = [], 0
    for (full, field), places in sorted(seen.items()):
        home = dlls.home(full)
        if not home or (full, field) in removed:
            continue
        judged += 1
        if dlls.has(full, field):
            continue
        holds_dll = {n for n in only or () if n in mods for p in dll_files(mods[n]) if os.path.basename(p)[:-4] in home}
        out += [(mod, rel, full, field, home) for mod, rel in sorted(places) if only is None or mod in only or holds_dll]
    return out, judged


def line(f):
    return "FIELD: %s %s gives <%s> to %s, and the deployed %s.dll has no such field: deploy the two mods together" % (
        f[0], f[1], f[3], f[2], f[4][0])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("--with", dest="extra", action="append", default=[])
    ap.add_argument("--only", action="append", help="report only what touches these mods")
    a = ap.parse_args(argv)
    try:
        mods = {n: os.path.join(a.folder, n) for n in os.listdir(a.folder) if os.path.isdir(os.path.join(a.folder, n, "About"))
                and not n.isdigit()}
    except OSError as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for p in a.extra:
        mods[os.path.basename(os.path.normpath(p))] = p
    managed = game_assembly(a.folder)
    if not managed:
        print("COULD NOT LOOK: no Assembly-CSharp.dll beside " + a.folder)
        return 2
    found, judged = check(mods, managed, a.only)
    for f in found:
        print(line(f))
    print("field guard: %d mods, %d fields judged, %d missing" % (len(mods), judged, len(found)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
