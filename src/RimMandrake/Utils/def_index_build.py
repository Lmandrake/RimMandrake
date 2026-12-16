#!/usr/bin/env python3
"""def_index_build.py - build the def index that game_defs.py reads: every def that a mod of the full list defines,
before Cherry Picker. Stdlib only; run it from a clone on the machine that holds the sources (Archmagi). It is not one
file: it imports game_version.py and reads src/Directory.Build.props, so `ssh ... python3 - < it` fails on that import.

    python3 def_index_build.py --frozen <capture dir> --full-capture <capture dir> --full-list <ModsConfig.xml>
                               --root <mods root>... --out <file.tsv.gz>

Each row: type<TAB>defName<TAB>packageId<TAB>sources. The sources are letters:
  F  the frozen official capture (the design target; refresh.py's registry names it). Its type is the DefDatabase type.
  C  the newest capture taken on the full list. It holds the defs that C# makes (Corpse_, Meat_, generated genes), and
     a ThingDef that Cherry Picker cut; it lacks a def of the 13 types that Cherry Picker deletes when it is cut.
  X  the XML of each full-list mod, in the folders that RimWorld 1.6 loads (loadFolders.xml, else the root and the
     newest version folder up to 1.6). Its type is the XML element, namespace removed.
A cut def of a deleted type is in no capture of a load that cut it; the X rows hold it. Page:
design/specs/2026-12-03-one-def-list-after-cherry-picker/boundary.md.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

# the loader's version: RimWorldReferenceVersion in src/Directory.Build.props (game_version.reference()), never a literal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_version as _GV  # noqa: E402
GAME_VERSION = tuple(int(x) for x in _GV.reference().split("."))
VERSION_DIR = re.compile(r"^v?(\d+)\.(\d+)$")
NAME = re.compile(r"<defName>\s*([^<\s]+)\s*</defName>")


def norm(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def full_list(path):
    a = ET.parse(path).getroot().find("activeMods")
    return [norm(li.text) for li in a.findall("li") if (li.text or "").strip()]


def list_sha(ids):
    return hashlib.sha256("\n".join(sorted(set(ids))).encode()).hexdigest()[:16]


def stream_defs(path, chunk=4 << 20):
    """Each record of the `defs` array of a capture's defs/<Type>.json, one at a time (ThingDef.json is ~330 MB)."""
    dec = json.JSONDecoder()
    with open(path, encoding="utf-8") as fh:
        buf = fh.read(chunk)
        i = buf.find('"defs"')
        while i < 0:
            more = fh.read(chunk)
            if not more:
                return
            buf += more
            i = buf.find('"defs"')
        i = buf.index("[", i) + 1
        eof = False
        while True:
            while True:
                while i < len(buf) and buf[i] in " \t\r\n,":
                    i += 1
                if i < len(buf) or eof:
                    break
                more = fh.read(chunk)
                eof = not more
                buf, i = buf[i:] + more, 0
            if i >= len(buf) or buf[i] == "]":
                return
            try:
                obj, j = dec.raw_decode(buf, i)
            except ValueError:
                if eof:
                    raise
                more = fh.read(chunk)
                eof = not more
                buf, i = buf[i:] + more, 0
                continue
            yield obj
            i = j
            if i > chunk:
                buf, i = buf[i:], 0


def capture_rows(cap):
    """-> {(type, name): packageId} of a capture. The type is the file name: the DefDatabase type (a record's own
    defType is its class, ThingDef_AlienRace for a race, and Cherry Picker keys on the database type)."""
    d = os.path.join(cap, "defs")
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            for o in stream_defs(os.path.join(d, f)):
                if o.get("defName"):
                    out[(f[:-5], o["defName"])] = norm(o.get("packageId"))
    if not out:
        raise SystemExit("UNMEASURED: no def records under %s" % d)
    return out


def capture_mods(cap):
    with open(os.path.join(cap, "manifest.json"), encoding="utf-8") as fh:
        m = json.load(fh)
    return [norm(x.get("packageId")) for x in m.get("mods") or []], m.get("capturedUtc") or ""


def mod_folders(roots, want):
    """packageId -> folder, for each wanted mod found under the roots (Data/<Core|DLC> named for the game's ids)."""
    out = {}
    for r in roots:
        for d in sorted(os.listdir(r)):
            path = os.path.join(r, d)
            if os.path.basename(r.rstrip("/")).lower() == "data":
                pid = "ludeon.rimworld" if d.lower() == "core" else "ludeon.rimworld." + d.lower()
            else:
                about = os.path.join(path, "About", "About.xml")
                try:
                    pid = norm(ET.parse(about).getroot().findtext("packageId"))
                except (OSError, ET.ParseError):
                    continue
            if pid in want and pid not in out:
                out[pid] = path
    return out


def load_folders(folder):
    """-> the folders (relative, "" = root) that 1.6 loads from a mod."""
    lf = os.path.join(folder, "loadFolders.xml")
    if os.path.isfile(lf):
        try:
            r = ET.parse(lf).getroot()
            node = r.find("v%d.%d" % GAME_VERSION)
            if node is not None:
                return sorted({(li.text or "").strip().strip("/\\") for li in node.findall("li")})
        except ET.ParseError:
            pass
    vers = []
    for d in os.listdir(folder):
        m = VERSION_DIR.match(d)
        if m and os.path.isdir(os.path.join(folder, d)) and (int(m.group(1)), int(m.group(2))) <= GAME_VERSION:
            vers.append(((int(m.group(1)), int(m.group(2))), d))
    return [""] + ([max(vers)[1]] if vers else [])


def xml_rows(folder):
    """-> {(element, name)} of the Defs and Patches XML in the folders 1.6 loads."""
    out = set()
    for sub in load_folders(folder):
        base = os.path.join(folder, sub) if sub else folder
        for kind in ("Defs", "Patches"):
            top = os.path.join(base, kind)
            for dp, _dn, fn in os.walk(top):
                for f in fn:
                    if f.lower().endswith(".xml"):
                        out |= file_defs(os.path.join(dp, f))
    return out


def file_defs(path):
    """-> {(element, name)} of one XML file: each element (not an <li>) with a <defName> child. A file that does not
    parse gives its names with the type "?" (a name-only match), never nothing. A file that cannot be read raises
    OSError: the build stops and names it, because an index that silently lacks a mod's defs reads ABSENT for them."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return {("?", n) for n in NAME.findall(fh.read())}
    out = set()
    for e in root.iter():
        if not isinstance(e.tag, str) or e.tag == "li":
            continue
        n = (e.findtext("defName") or "").strip()
        if n and " " not in n:
            out.add((e.tag.rsplit(".", 1)[-1], n))
    return out


def build(frozen, full_capture, full_list_path, roots):
    ids = full_list(full_list_path)
    want = set(ids)
    rows = {}

    def add(t, n, pid, src):
        rows.setdefault((t, n, pid), set()).add(src)
    for (t, n), pid in capture_rows(frozen).items():
        add(t, n, pid, "F")
    for (t, n), pid in capture_rows(full_capture).items():
        add(t, n, pid, "C")
    folders = mod_folders(roots, want)
    for pid, folder in sorted(folders.items()):
        for t, n in xml_rows(folder):
            add(t, n, pid, "X")
    fmods, fwhen = capture_mods(frozen)
    cmods, cwhen = capture_mods(full_capture)
    head = {
        "what": "every def that a mod of the full list defines, before Cherry Picker (def_index_build.py)",
        "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "frozen_capture": "%s (%d mods)" % (fwhen, len(fmods)),
        "full_capture": "%s (%d mods)" % (cwhen, len(cmods)),
        "full_list_sha": list_sha(ids),
        "full_list": ",".join(sorted(want)),
        "xml_mods": ",".join(sorted(folders)),
        "xml_not_found": ",".join(sorted(want - set(folders))) or "none",
        "rows": str(len(rows)),
    }
    lines = ["# %s: %s" % kv for kv in head.items()]
    lines += ["%s\t%s\t%s\t%s" % (t, n, pid or "", "".join(sorted(src))) for (t, n, pid), src in sorted(rows.items())]
    return "\n".join(lines) + "\n", head


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--full-capture", required=True)
    ap.add_argument("--full-list", required=True)
    ap.add_argument("--root", action="append", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    text, head = build(a.frozen, a.full_capture, a.full_list, a.root)
    with gzip.open(a.out, "wt", encoding="utf-8", compresslevel=9) as fh:
        fh.write(text)
    print("wrote %s rows to %s; full list %s; xml not found: %s" % (head["rows"], a.out, head["full_list_sha"],
                                                                     head["xml_not_found"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
