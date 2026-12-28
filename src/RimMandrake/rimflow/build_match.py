#!/usr/bin/env python3
"""Which source folder, packageId and big mod a mod name stands for, and the repo mods of a mod's small list.

walk_stage.py and the scene library read these from the repo's files alone (About.xml, Biomes.compose.json,
code_home.json, small_list.json, modset_builder's tiers); no game and no deployed folder is read.
Packages compare lower-case with a trailing `_steam` dropped (RimWorld's own suffix for a Steam copy of a local mod).
"""
import errno
import json
import os
import sys
import time
import xml.etree.ElementTree as ET

import mod_built as MB

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
# drvfs (/mnt/d) can refuse one read with ENOMEM under memory pressure and read the same file whole the next time
# (measured 2026-11-24 on a 618 kB Biomes texture, ArchSmall's Mods folder). The bound guards a file that always fails
# from holding the reading for ever; the need measured is one read again, so ten tries is ten times that.
TRANSIENT_READ = (errno.ENOMEM, errno.EAGAIN, errno.EINTR)
READ_TRIES = 10
RETRY_PAUSE_S = 0.5
SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
COMPOSE_UNREADABLE = (None, None)   # the composition file is there but cannot be read: which folder loads is unknown


def norm_pid(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def _retry_read(fn, *args):
    """Run one drvfs read/stat/directory call, retrying transient kernel-memory or signal errnos."""
    for attempt in range(READ_TRIES):
        try:
            return fn(*args)
        except OSError as e:
            if e.errno not in TRANSIENT_READ or attempt == READ_TRIES - 1:
                raise
            time.sleep(RETRY_PAUSE_S)


def _first_package_id(about):
    try:
        r = _retry_read(ET.parse, about).getroot()
    except (OSError, ET.ParseError):
        return None
    n = r.find("packageId")
    return norm_pid(n.text) if n is not None and n.text else None


def compose_file(root):
    return os.path.join(root, "src", "RimMandrake", "Biomes.compose.json")


def _composed_entry(root, mod):
    """-> ('entry', entry_dict, manifest_dict) | ('none', None, None) | ('unreadable', None, None)."""
    try:
        with open(compose_file(root), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return "none", None, None
    except (OSError, ValueError):
        return "unreadable", None, None
    try:
        cw = d.get("compose_wave", 0)
        for e in d.get("entries") or ():
            if (e.get("key") == mod or e.get("source") == mod) and e.get("wave", 99) <= cw:
                return "entry", e, d
    except (AttributeError, TypeError):
        return "unreadable", None, None
    return "none", None, None


def _src_dir(root, name):
    return next((os.path.join(root, "src", t, name) for t in SRC_TIERS
                 if os.path.isdir(os.path.join(root, "src", t, name))), os.path.join(root, "src", "RimMandrake", name))


def _mod_src_dir(root, mod):
    """The mod's source folder: a composed entry's source, the first home that code_home.json names (a mod built inside
    other mods' folders; _mod_src_rels names all of its code), else src/<tier>/<Mod>."""
    homes = MB.named_homes(root, mod)
    if homes:
        return os.path.join(root, *homes[0]["folder"].split("/"))
    state, e, _ = _composed_entry(root, mod)
    name = (e.get("source") or e.get("key") or mod) if state == "entry" else mod
    return _src_dir(root, name)


def mod_package_id(root, mod):
    """The mod's own packageId: About.xml's top-level <packageId> (one under modDependencies is a dependency)."""
    return _first_package_id(os.path.join(_mod_src_dir(root, mod), "About", "About.xml"))


def composed_into(root, mod):
    """(packageId, folder name) of Baroque Biomes when Biomes.compose.json composes `mod` into it; None when it does
    not or there is no such file; COMPOSE_UNREADABLE when the file is there but cannot be read or has the wrong shape,
    so a composed mod is never sent to a stale standalone copy (fourth GPT review, 2026-11-17)."""
    try:
        with open(compose_file(root), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return COMPOSE_UNREADABLE
    try:
        cw = d.get("compose_wave", 0)
        if any((e.get("key") == mod or e.get("source") == mod) and e.get("wave", 99) <= cw for e in d.get("entries") or ()):
            return norm_pid((d.get("about") or {}).get("packageId")), d.get("target")
    except (AttributeError, TypeError):
        return COMPOSE_UNREADABLE
    return None


class ListUnreadable(Exception):
    """The repo mods of a small list could not be read: never a list of one (could not look)."""


def _read_deps(about):
    """-> (packageId, [dependency packageIds]) of an About.xml, or (None, []) when it names no packageId."""
    try:
        r = ET.parse(about).getroot()
    except (OSError, ET.ParseError) as e:
        raise ListUnreadable("%s: %s" % (about, e))
    n = r.find("packageId")
    pid = norm_pid(n.text) if n is not None and n.text else None
    deps = [norm_pid(li.findtext("packageId")) for li in list(r.findall("modDependencies/li"))
            + list(r.findall("modDependenciesByVersion/v1.6/li")) if norm_pid(li.findtext("packageId"))]
    return pid, deps


def list_repo_mods(root, mod, tier=None, own=False):
    """-> [{pid, mod, composed}]: every repo mod of `mod`'s small list (design/specs/2026-11-29-deploy-small-list-mods),
    `mod` included (a composed member carries `dest`, its path inside the Biomes folder: biomes_compose.dest_rel; the
    shell's is ""). The list: `tier` (the tier a row loaded), else small_list.json's; its `want`, the file's `also` and
    `mod`, closed over the modDependencies of our About.xml files. `mod` is a source folder name; a member of Baroque
    Biomes is composed (it deploys inside that folder), and Baroque Biomes stands for every member and its shell.
    A mod with no small_list.json and no tier is a list of one. own: the small list is not read, so the list is the mods
    that `mod` needs by its About.xml alone. Raises ListUnreadable when a part cannot be read."""
    spec, also = os.path.join(root, "design", "concepts", mod, "version", "small_list.json"), []
    if not own and os.path.isfile(spec):
        try:
            with open(spec, encoding="utf-8") as f:
                d = json.load(f)
            if tier is None:
                configured = d.get("tier")
                tier = configured.strip() if isinstance(configured, str) else None
            also = list(d["also"]) if isinstance(d.get("also"), dict) else []      # no `also` key: none declared
        except (OSError, ValueError, AttributeError) as e:
            raise ListUnreadable("%s: %s" % (spec, e))
        if not tier:
            raise ListUnreadable("%s names no tier" % spec)
    ours = {}                                   # packageId -> {mod, deps, composed}
    for t in SRC_TIERS:
        d = os.path.join(root, "src", t)
        try:
            names = sorted(os.listdir(d)) if os.path.isdir(d) else ()
        except OSError as e:                    # a folder there that cannot be listed: could not look, never a shorter list
            raise ListUnreadable("%s: %s" % (d, e))
        for n in names:
            about = os.path.join(d, n, "About", "About.xml")
            if os.path.isfile(about):
                pid, deps = _read_deps(about)
                if pid:
                    ours.setdefault(pid, {"mod": n, "deps": deps, "composed": False})
    try:
        with open(compose_file(root), encoding="utf-8") as f:
            man = json.load(f)
        cw = man.get("compose_wave", 0)
        sys.path.insert(0, UTILS) if UTILS not in sys.path else None
        import biomes_compose
        dest = {e["source"]: biomes_compose.dest_rel(e) for e in man.get("entries") or () if e.get("wave", 99) <= cw}
        members = list(dest)            # source folder names; each deploys at its dest_rel inside the Biomes folder
        bpid, shell, target = norm_pid(man["about"]["packageId"]), man["shell"]["source"], man["target"]
    except FileNotFoundError:
        members, bpid, shell, dest, target = [], None, None, {}, None
    except (OSError, ValueError, AttributeError, TypeError, KeyError) as e:
        raise ListUnreadable("%s: %s" % (compose_file(root), e))
    if members and bpid:
        bdeps = []
        for pid, rec in ours.items():
            if rec["mod"] in members:
                rec["composed"] = True
                bdeps += rec["deps"]
        ours[bpid] = {"mod": shell or bpid, "deps": bdeps, "composed": True, "biomes": True}
    src_mod = os.path.basename(_mod_src_dir(root, mod))
    me = next((p for p, rec in ours.items() if rec["mod"] in (mod, src_mod)), None)
    if tier is None:
        want = [me] if me else []
    else:
        sys.path.insert(0, UTILS) if UTILS not in sys.path else None
        import modset_builder as MB
        try:
            t = MB.tier_def(tier, ours)
        except ValueError as e:
            raise ListUnreadable("tier %s: %s" % (tier, e))
        if t is None:
            raise ListUnreadable("modset_builder has no tier %s" % tier)
        want = [norm_pid(x) for x in t.get("want") or ()] + [norm_pid(x) for x in also] + ([me] if me else [])
    seen, queue = [], list(want)
    while queue:
        pid = queue.pop(0)
        if pid in seen or pid not in ours:
            continue
        seen.append(pid)
        queue.extend(ours[pid]["deps"])
    out, names = [], set()
    for pid in seen:
        rec = ours[pid]
        if rec.get("biomes"):
            for m in members + ([shell] if shell else []):
                if m not in names:
                    names.add(m)
                    out.append({"pid": bpid, "mod": m, "composed": True, "dest": dest.get(m, ""), "target": target})
        elif rec["mod"] not in names:
            names.add(rec["mod"])
            if rec["composed"] and bpid and rec["mod"] in dest:
                out.append({"pid": bpid, "mod": rec["mod"], "composed": True, "dest": dest.get(rec["mod"], ""),
                            "target": target})
            else:
                out.append({"pid": pid, "mod": rec["mod"], "composed": rec["composed"]})
    if mod not in names and src_mod not in names:                        # a mod with no About.xml here still names itself
        out.insert(0, {"pid": me, "mod": src_mod, "composed": bool(composed_into(root, mod))})
    return out
