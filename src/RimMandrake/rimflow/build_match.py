#!/usr/bin/env python3
"""The BUILD MATCH: an in-game verdict counts only on the build he will walk. A program, no AI; run at the Stage 6 exit.

Owner, 2026-11-17, approving the Stage 6 -> Stage 7 change (item RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO;
spec design/specs/2026-11-13-maturation-pipeline.md, Stage 6 exit and Stage 7):
  every in-game verdict records the game, the mod's source sha, a hash of its deployed folder, the active mod list
  (ModsConfig.xml activeMods, parsed, in order) and the game build. A verdict whose mod hash or game build differs from
  the build he walks does not count; its check is re-run. The list for comparison is his walk's for a full-list test,
  or the list modset_builder.py builds for its tier for a minimal-list test. A mod joining or leaving that list reruns
  only checks that read it or whose mod-list relation cannot be read.

  python3 src/RimMandrake/rimflow/build_match.py identity --mod M (--tier T | --full) [--mod-sha SHA]
      one JSON line, the identity fields a live driver merges into each rows.jsonl row it writes (run it on the game
      machine, after the deploy and the list swap, before the check)
  python3 src/RimMandrake/rimflow/build_match.py loaded --mod M [--receipt FILE|-] [--game NAME]
      one JSON line: is what the RUNNING game loaded the deployed folder's and the commit's DLLs, on ModsConfig's list
      (loaded_build.py; the receipt is read over the bridge of the game this shell means, or from FILE). Exit 0 MATCH,
      1 a fault, 2 could not look, 4 the mod ships no DLL
  python3 src/RimMandrake/rimflow/build_match.py check --mod M [--visit N]
      reads each check's last row (visit N's, else the latest earlier visit's) against the walk build (the labelled
      savegame its Exit block names, read on Archmagi): one line per check, then cases read, how many count, the checks
      to run by name, and the worst; exit 0 only when every one counts and the walk folder is the current source.
      An unreadable walk prints WAIT, counts nothing, and orders only the source-related reruns already known.
  python3 src/RimMandrake/rimflow/build_match.py walk-reading --mod M --savegame PATH
      when his word passed the build match (no visit names the walk build): appends the staged walk's build, read from
      files only (the deployed folder, Version.txt, the save's and ModsConfig's lists), to the arrival's walk reading
      that maturation.py's walk_build clause reads; exit 0 when the reading names one whole build

Owner, 2026-11-21 (item RIMMANDRAKE_RERUN_ONLY_CHECKS_THE_CHANGE_TOUCHES_NOT_ALL_203), narrowing the 2026-11-17 ruling
to the checks a change touches: "No all 203 checks should NOT have to be rerun it should only be the ones pertaining to
the switch." A row made on an earlier build still counts when the change since its commit (`mod_sha`) touches nothing
its check reads or exercises (rerun_relation.py, one relation for every stage); a touched check, or one whose relation
cannot be read, runs again, and only those. A game build that differs still re-runs the row: the game itself changed.
When the deployed walk folder is not the current source (its .srchash differs), that is one act, a deploy, never a
rerun of checks.

Where each piece comes from:
  mod hash     sha256 over the deployed folder's files (posix relative path, size, bytes; sorted), so a redeploy of the
               same bytes keeps it and one changed byte changes it. A mod composed into Baroque Biomes
               (src/RimMandrake/Biomes.compose.json, wave <= compose_wave) has no folder of its own: its hash is the
               Biomes folder's, so a change to any composed biome re-runs its checks (the safe side).
  game build   the first line of the game's Version.txt ("1.6.4871 rev590" measured 2026-11-17).
  walk list    the labelled savegame's <modIds>, in order: his walk loads that save (spec: the walk's list is read when
               the walk savegame is made). He walks on Archmagi (WALK_HOST), so the walk build is read there only.
  tier list    modset_builder.resolve_tier(tier, scan()) on this machine and this commit; a tier it refuses or that
               misses a mod gives no list, so the row does not count. A row does not name the install it ran on, so a
               list that differs from this process's install is read against the machine's other installs too
               (ArchBig, ArchSmall: each reads its own Mods folder, so one deployed About.xml can differ). A tier
               this install refuses (a mod it lacks) is read on those installs too, and the refusal is said.
Packages compare lower-case with a trailing `_steam` dropped (RimWorld's own suffix for a Steam copy of a local mod).
MATURATION_WALK_BUILD names a JSON file that stands in for the live machine ({mod_hash, game_build, active_mods,
tiers: {name: [packageIds]}}); selftests use it, and every reading made with it names it.
"""
import errno
import argparse
import datetime
import hashlib
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from functools import cache

import live_kinds as LK
import own_cgroup
import rerun_relation as RR

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE) if HERE not in sys.path else None
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")

WALK_HOST = "archmagi"                       # he walks on Archmagi (spec Stage 8; GAMES in maturation.py)
STANDIN_ENV = "MATURATION_WALK_BUILD"
CACHE_DIR = "/mnt/d/ClaudeWork/rimmandrake/build_match"
REQUIRED = ("mod_hash", "game_build", "active_mods")
LIMIT = ("every check counts: its game build equals the walk's, any change of list membership leaves the mods it reads "
         "or exercises untouched, and its mod hash equals the walk's or the source change leaves it untouched")


# ---- reading the machine ---------------------------------------------------------------------------------------------

def norm_pid(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def norm_list(xs):
    return [norm_pid(x) for x in xs or []]


def same_list(a, b):
    """The same mods in the same order. A mod that every game loads (every_list_mods.EVERY: South Draws Front, which changes the
    order of drawing and nothing else) is on every list now, so a row measured before it came still stands."""
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    from every_list_mods import EVERY
    return [p for p in norm_list(a) if p not in EVERY] == [p for p in norm_list(b) if p not in EVERY]


# drvfs (/mnt/d) can refuse one read with ENOMEM under memory pressure and read the same file whole the next time
# (measured 2026-11-24 on a 618 kB Biomes texture, ArchSmall's Mods folder). The bound guards a file that always fails
# from holding the reading for ever; the need measured is one read again, so ten tries is ten times that.
TRANSIENT_READ = (errno.ENOMEM, errno.EAGAIN, errno.EINTR)
READ_TRIES = 10
RETRY_PAUSE_S = 0.5


def _retry_read(fn, *args):
    """Run one drvfs read/stat/directory call, retrying transient kernel-memory or signal errnos."""
    for attempt in range(READ_TRIES):
        try:
            return fn(*args)
        except OSError as e:
            if e.errno not in TRANSIENT_READ or attempt == READ_TRIES - 1:
                raise
            time.sleep(RETRY_PAUSE_S)


def _scandir_entries(d):
    with os.scandir(d) as it:
        return list(it)


def _enomem_text(text):
    t = str(text or "")
    return ("[Errno %d]" % errno.ENOMEM) in t or os.strerror(errno.ENOMEM) in t


def _digest_file(path, h):
    """A plain file's size and bytes. Anything else raises OSError, so the folder hashes to None: a pipe or device is
    never opened (a pipe would wait for a writer), and a file whose read length is not its size (a /proc file reads
    bytes at size 0) is refused, so every hash the cache keeps was read from bytes its size key describes (third GPT
    review, 2026-11-17). A read that fails with a transient errno is read again from its start; the bytes go into h
    only after one whole read, returning a streamed copy so a retry never changes the caller's hash."""
    if not stat.S_ISREG(_retry_read(os.stat, path).st_mode):
        raise OSError("not a plain file: %s" % path)
    for attempt in range(READ_TRIES):
        try:
            candidate = h.copy()
            with open(path, "rb") as f:
                size = os.fstat(f.fileno()).st_size
                candidate.update(b"%d\0" % size)
                got = 0
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    got += len(chunk)
                    candidate.update(chunk)
            if got != size:
                raise OSError("read %d bytes of a %d-byte file: %s" % (got, size, path))
            return candidate
        except OSError as e:
            if e.errno not in TRANSIENT_READ or attempt == READ_TRIES - 1:
                raise
            time.sleep(RETRY_PAUSE_S)



def _files(folder):
    """(posix relative path, path) of every file, sorted. Linked directories are followed, as the game follows them
    (a link to a directory already on the path down is a cycle and is cut; two links to one directory are two paths the
    game loads, both hashed); an unreadable directory raises OSError, never drops out of the hash.
    Empty directories are not hashed: the game loads files, and a folder holding no file changes nothing it loads.
    A directory is known by its device and inode, not by its path: drvfs folds case and realpath does not, so a link to
    an ancestor spelt in another case was hashed once more (third GPT review; inode equal across case on /mnt/d,
    measured 2026-11-17)."""
    out = []
    st = _retry_read(os.stat, folder)
    stack = [(folder, "", frozenset(((st.st_dev, st.st_ino),)))]
    while stack:
        d, rel, chain = stack.pop()
        entries = _retry_read(_scandir_entries, d)
        for e in entries:
            r = rel + e.name
            if _retry_read(e.is_dir):                  # follows a link, as the game does
                s = _retry_read(e.stat)
                ident = (s.st_dev, s.st_ino)
                if ident not in chain:                  # every directory down this path is in chain: no loop
                    stack.append((e.path, r + "/", chain | {ident}))
            else:
                out.append((r, e.path))
    return sorted(out)


def deployed_hash(folder, cache_dir=None):
    """sha256:<hex> over the folder's files, or None when there is no folder or a part of it cannot be read. With
    cache_dir, a hash is kept under a key of the folder's real path and every file's path, size, mtime and change time
    (ctime: a write moves it and no utime can put it back; measured on drvfs 2026-11-17), so an unchanged folder is not
    read twice (RimMandrake.Biomes, 704 MB, 4761 files: 72 s uncached, measured 2026-11-17). The key is metadata, so it
    cannot see a change no write call makes (stores through a live shared mapping) or a file only another user cannot
    open; a deployed mod folder is written by deploy_custom_mods with plain writes as the one user, and the game opens
    it read-only. A deploy during a reading is the same race an uncached read has: the next reading sees it."""
    return deployed_hash_why(folder, cache_dir)[0]


def deployed_hash_why(folder, cache_dir=None):
    """(hash, None), or (None, why): why is "no folder" when there is none, else the read error, so a deployed folder
    that cannot be read is never reported as not deployed."""
    if not folder:
        return None, "no folder"
    try:
        st = _retry_read(os.stat, folder)
    except (FileNotFoundError, NotADirectoryError):
        return None, "no folder"
    except OSError as e:
        return None, "a part of %s could not be read: %s" % (folder, e)
    if not stat.S_ISDIR(st.st_mode):
        return None, "no folder"
    try:
        return _hash_files(folder, _files(folder), cache_dir), None
    except OSError as e:
        return None, "a part of %s could not be read: %s" % (folder, e)


def _deploy_stamp(folder):
    return os.path.join(os.path.dirname(folder), ".%s.walk-build.json" % os.path.basename(folder))


def _folder_id(folder):
    st = os.stat(folder)
    return [st.st_dev, st.st_ino]


def _stamped_hash(folder):
    try:
        with open(_deploy_stamp(folder), encoding="utf-8") as f:
            stamp = json.load(f)
        h = stamp.get("mod_hash") if isinstance(stamp, dict) else None
        if isinstance(h, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", h) and stamp.get("folder") == _folder_id(folder):
            return h
    except (OSError, ValueError):
        pass                                     # no usable stamp: read the deployed files
    return None


@contextmanager
def stamp_composed_deploy(folder):
    """Invalidate the forecast's stamp before composing into Mods, then publish the actual deployed hash. The
    writer lock keeps two applies from publishing through one another. An interrupted apply leaves no stamp."""
    import fcntl

    stamp = _deploy_stamp(folder)
    with open(stamp + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            os.unlink(stamp)
        except FileNotFoundError:
            pass
        yield
        try:
            folder_id = _folder_id(folder)
        except OSError:
            return
        h = deployed_hash(folder)
        if h is None:
            return
        _write_stamp(stamp, folder, folder_id, h)


def _write_stamp(stamp, folder, folder_id, h):
    """Write {folder, mod_hash} at stamp when folder is still the folder hashed (folder_id); best-effort."""
    tmp = None
    try:
        if folder_id != _folder_id(folder):
            return
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(stamp),
                                         prefix=os.path.basename(stamp) + ".", delete=False) as f:
            tmp = f.name
            json.dump({"folder": folder_id, "mod_hash": h}, f)
        os.replace(tmp, stamp)
        tmp = None
    except OSError as e:
        print("Could not write the walk build stamp for %s: %s" % (folder, e), file=sys.stderr)
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


@contextmanager
def deploy_invalidates(folder):
    """Every deploy apply of a folder holds its stamp's lock and removes its stamp before it writes: a stamp that a
    tick wrote (stamp_by_tick) never outlives the bytes it hashed."""
    import fcntl

    stamp = _deploy_stamp(folder)
    try:
        lock = open(stamp + ".lock", "a")
    except OSError:                     # no lock can be held here, so no tick can keep a stamp here either
        lock = None
    try:
        if lock is not None:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            os.unlink(stamp)
        except FileNotFoundError:
            pass
        yield
    finally:
        if lock is not None:
            lock.close()


def stamp_by_tick(folder, cache_dir=None):
    """-> (hash, why) of a deployed folder that has no stamp, as deployed_hash_why reads it; the hash is then kept as
    the folder's stamp when no deploy holds the folder's lock. A deploy removes the stamp under the same lock before it
    writes (deploy_invalidates, stamp_composed_deploy), so the next ticks read one stamp file instead of one stat per
    deployed file over drvfs (5.6 s for 564 files, Archmagi 2026-12-11). A deploy that holds the lock leaves the
    hash unkept."""
    import fcntl

    stamp = _deploy_stamp(folder)
    try:
        lock = open(stamp + ".lock", "a")
    except OSError:
        return deployed_hash_why(folder, cache_dir=cache_dir)
    with lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:                 # a deploy holds the folder: read it, keep nothing
            return deployed_hash_why(folder, cache_dir=cache_dir)
        try:
            folder_id = _folder_id(folder)
        except OSError:
            return deployed_hash_why(folder, cache_dir=cache_dir)
        h, err = deployed_hash_why(folder, cache_dir=cache_dir)
        if h:
            _write_stamp(stamp, folder, folder_id, h)
        return h, err


def _cache_key(folder, files, cache_dir):
    """Each part is one JSON line: a name may hold a newline, and JSON escapes it, so no two
    folders serialize alike (third GPT review, 2026-11-17). A part that is not a plain file has no key."""
    sig = hashlib.sha256(json.dumps(_retry_read(os.path.realpath, folder)).encode("ascii") + b"\n")
    for r, p in files:
        st = _retry_read(os.stat, p)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a plain file: %s" % p)
        sig.update(json.dumps([r, st.st_size, st.st_mtime_ns, st.st_ctime_ns]).encode("ascii") + b"\n")
    return os.path.join(cache_dir, "hash_%s.txt" % sig.hexdigest()[:32])


def _hash_files(folder, files, cache_dir):
    key = None
    if cache_dir:
        key = _cache_key(folder, files, cache_dir)
        try:
            with open(key) as f:
                got = f.read().strip()
            if got.startswith("sha256:"):
                return got
        except OSError:
            pass
    h = hashlib.sha256()
    for r, p in files:
        h.update(os.fsencode(r) + b"\0")                 # a name that is not UTF-8 hashes too
        h = _digest_file(p, h)
    out = "sha256:" + h.hexdigest()
    if key:
        _keep(key, out)
    return out


def _keep(key, out):
    """Keeping a hash is best-effort: a cache that cannot be written (read-only, full) costs the next reading time,
    never this reading's hash (fifth GPT review, 2026-11-17)."""
    try:
        os.makedirs(os.path.dirname(key), exist_ok=True)
        with open(key, "w") as f:
            f.write(out + "\n")
    except OSError:
        pass


def active_mods(config):
    """ModsConfig.xml's activeMods, parsed (never grepped: a commented-out line is not a mod), in order; None unread."""
    try:
        node = _retry_read(ET.parse, config).getroot().find("activeMods")
    except (OSError, ET.ParseError):
        return None
    return [(li.text or "").strip() for li in node.findall("li")] if node is not None else None


def game_build(version_txt):
    def _read_first(p):
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.readline().strip() or None
    try:
        return _retry_read(_read_first, version_txt)
    except OSError:
        return None


def _first_package_id(about):
    try:
        r = _retry_read(ET.parse, about).getroot()
    except (OSError, ET.ParseError):
        return None
    n = r.find("packageId")
    return norm_pid(n.text) if n is not None and n.text else None


SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
COMPOSE_UNREADABLE = (None, None)   # the composition file is there but cannot be read: which folder loads is unknown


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
    if RR.code_homes(mod, root):
        return os.path.join(root, *RR.mod_root(mod, root).split("/"))
    state, e, _ = _composed_entry(root, mod)
    name = (e.get("source") or e.get("key") or mod) if state == "entry" else mod
    return _src_dir(root, name)


def _mod_src_rel(root, mod):
    return os.path.relpath(_mod_src_dir(root, mod), root).replace(os.sep, "/")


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


def deployed_folder(mods_dir, pid, mod):
    """The game's folder for packageId `pid`: Mods/<mod> when its About.xml names pid, else the folder that does."""
    first = os.path.join(mods_dir, mod)
    if pid and _first_package_id(os.path.join(first, "About", "About.xml")) == pid:
        return first
    try:
        names = sorted(_retry_read(os.listdir, mods_dir))
    except OSError:
        return None
    for n in names:
        p = os.path.join(mods_dir, n)
        if pid and os.path.isdir(p) and _first_package_id(os.path.join(p, "About", "About.xml")) == pid:
            return p
    return None


def _paths():
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import game_paths
    return game_paths.LOCAL_MODS, game_paths.MODS_CONFIG, os.path.join(game_paths.GAME_DIR, "Version.txt")


def _mod_folder(root, mod, mods_dir):
    """A mod composed into Biomes is read from the Biomes folder only: a standalone copy left from before it was
    composed is not what the walk loads (second GPT review, 2026-11-17), and with Biomes not deployed the mod is not
    deployed (third). A mod built inside other mods' folders (code_home.json) is read in its first home's deployed
    folder, the home _mod_src_dir reads in the repo (DirectSun visit 1, 2026-12-11: its first home, Creature Behaviors,
    is composed into Biomes, so a lookup by its packageId found no folder and every row's mod_hash read None)."""
    if RR.code_homes(mod, root):
        pid, folder, _member = member_folder(root, RR.mod_root(mod, root).rstrip("/").rsplit("/", 1)[-1], mods_dir)
        return pid, folder
    pid = mod_package_id(root, mod)
    comp = composed_into(root, mod)
    if comp == COMPOSE_UNREADABLE:                      # composed or not is unknown: no folder (fourth GPT review)
        return pid, None
    if comp:                                            # composed: Biomes or nothing (third GPT review)
        return pid, deployed_folder(mods_dir, comp[0], comp[1] or "")
    return pid, deployed_folder(mods_dir, pid, mod)


def member_folder(root, name, mods_dir):
    """-> (packageId that carries source folder `name`, the game's folder of it, member): a member composed into Baroque
    Biomes is read at <Biomes folder>/<its dest_rel> (Biomes/<key>, or Biomes/_Kits/<key> for an engine), member True;
    any other mod at its own folder (_mod_folder), member False. (None, None, None) when Biomes.compose.json cannot be
    read: composed or not is unknown."""
    state, e, man = _composed_entry(root, name)
    if state == "unreadable":
        return None, None, None
    if state != "entry":
        pid, folder = _mod_folder(root, name, mods_dir)
        return pid, folder, False
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import biomes_compose
    try:
        pid, target, dest = norm_pid(man["about"]["packageId"]), man.get("target") or "", biomes_compose.dest_rel(e)
    except (KeyError, TypeError, AttributeError):
        return None, None, None
    top = deployed_folder(mods_dir, pid, target)
    return pid, (os.path.join(top, *dest.split("/")) if top else None), True


def home_folders(root, mod, mods_dir):
    """-> for a mod built inside other mods' folders (design/concepts/<Mod>/code_home.json), one row per home:
    {"folder", "only", "pid", "deployed", "member"} (member_folder of the home's folder name); None for a mod that names
    no homes (item RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY)."""
    homes = RR.code_homes(mod, root)
    if not homes:
        return None
    out = []
    for h in homes:
        pid, dep, member = member_folder(root, h["folder"].rstrip("/").rsplit("/", 1)[-1], mods_dir)
        out.append(dict(h, pid=pid, deployed=dep, member=member))
    return out


def _mod_src_rels(root, mod):
    """The repo paths that are the mod's source: each home's `only` or folder (code_home.json), else its one folder."""
    return RR.mod_scopes(mod, root) if RR.code_homes(mod, root) else [_mod_src_rel(root, mod)]


def source_sha(root, mod):
    try:
        r = own_cgroup.run(["git", "-C", root, "log", "-1", "--format=%h", "--"] + _mod_src_rels(root, mod),
                           capture_output=True, text=True, timeout=60)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def run_sha(root, mod):
    """The commit a row ran: the newest commit of what rerun_relation reads at a row's mod_sha (the mod's source, its
    test_table.json and exercises.json). source_sha alone named a commit older than a test-table change the run had
    already carried, so the relation read 'its test-table entry changed' after every such change (GimmeSomeSlack
    visit 3, 2026-12-13). It also holds each path a check of the test table declares (another mod's file included):
    without them a row run on a newer Ignition Air.cs was stamped with Pyrelands' older commit, and the relation
    ordered the run again (Pyrelands visit 5, 2026-12-14)."""
    design = ["design/concepts/%s/version/test_table.json" % mod, RR.DECLARATIONS % mod]
    try:
        with open(os.path.join(root, design[0]), encoding="utf-8") as f:
            tests = (json.load(f) or {}).get("tests") or {}
        reads = sorted({p for s in tests.values() if isinstance(s, dict) for p in RR.declared(s, mod, root)[0]
                        if RR.in_repo(p) and os.path.exists(os.path.join(root, p))})
    except (OSError, ValueError, AttributeError):
        reads = []      # no readable test table: the source and the design files alone, as before
    try:
        r = own_cgroup.run(["git", "-C", root, "log", "-1", "--format=%h", "--"] + _mod_src_rels(root, mod) + design + reads,
                           capture_output=True, text=True, timeout=60)  # budget: danger=a hung git log holds the row's identity read; evidence=SteveDesktop 2026-12-13, run_sha and source_sha of GimmeSomeSlack together 0.10 s; longest=0.1s (one measured run)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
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


def stamps_match(src_dir, dep_dir):
    """-> (state, why): does a deployed mod folder hold the source's build? state: ok (each Assemblies/*.srchash of the
    source equals the deployed one, and the DLL beside each equals the source's bytes; or the source ships none),
    stamp (a stamp differs), dll (a stamp agrees beside another DLL, or none: a deploy onto a running game wrote the new
    stamp beside the old, locked DLL), unreadable (a part could not be read)."""
    dep, src = srchash_files(dep_dir), srchash_files(src_dir)
    if dep is None or src is None:
        return "unreadable", "the .srchash of %s or of %s cannot be read" % (dep_dir, src_dir)
    if src and dep != src:
        return "stamp", "its deployed .srchash differs from the source's (%s)" % ", ".join(
            sorted(n for n in set(src) | set(dep) if src.get(n) != dep.get(n)))
    for nm in src:          # a DLL that cannot be read raises: the caller says what that means
        dll = nm[:-len(".srchash")]
        want = _file_sha256(os.path.join(src_dir, "Assemblies", dll))
        if want and _file_sha256(os.path.join(dep_dir, "Assemblies", dll)) != want:
            return "dll", dll
    return "ok", "its stamps and DLLs equal the source's" if src else "it ships no DLL"


def list_builds(root, mod, mods_dir, tier=None):
    """-> ({source folder: {pid, deployed_folder, current, why}} for each repo mod of the list but `mod`, None) or
    (None, why) when the list cannot be read. current: True when stamps_match reads ok, False when a stamp or DLL
    differs, None when it could not be read or the mod is not deployed. A member of Baroque Biomes is read at
    <Biomes folder>/<its dest_rel> (Biomes/<key>, or Biomes/_Kits/<key> for an engine), its shell at the folder itself."""
    try:
        mods = list_repo_mods(root, mod, tier)
    except ListUnreadable as e:
        return None, str(e)
    src_mod = os.path.basename(_mod_src_dir(root, mod))
    out, folders = {}, {}
    for m in mods:
        if m["mod"] in (mod, src_mod):
            continue
        key = (m["pid"], m.get("target") or m["mod"])
        if key not in folders:      # one search per folder: Baroque Biomes stands for every member
            folders[key] = deployed_folder(mods_dir, m["pid"], key[1])
        top = folders[key]
        dep = os.path.join(top, m["dest"]) if top is not None and m.get("dest") else top   # the shell's dest: "" (the top)
        if dep is None or not os.path.isdir(dep):
            out[m["mod"]] = {"pid": m["pid"], "deployed_folder": dep, "current": None,
                             "why": "no deployed folder of %s in %s (not deployed, or the folder could not be listed)"
                                    % (m["pid"], mods_dir)}
            continue
        try:
            state, why = stamps_match(_src_dir(root, m["mod"]), dep)
        except OSError as e:
            state, why = "unreadable", "a DLL could not be read: %s" % e
        if state == "dll":
            why = "its deployed %s is not the one its .srchash names (a deploy onto a running game)" % why
        out[m["mod"]] = {"pid": m["pid"], "deployed_folder": dep, "current": {"ok": True, "unreadable": None}.get(
            state, False), "why": why}
    return out, None


def _installed_only(am, mods_dir, scan=None):
    """-> (the packages of am this machine has installed, the ones it has not, why[]). The game skips an active package
    with no mod on disk, so a save never names it (koth.isid, ExplosiveKnockback visit 4). A scan that fails or finds no
    base game is 'could not look': the list comes back whole, with the reason."""
    try:
        if scan is None:
            sys.path.insert(0, UTILS) if UTILS not in sys.path else None
            import modset_builder
            scan = modset_builder.scan
        here = {norm_pid(p) for p in scan(mods_dir)}
    except Exception as e:
        return am, None, ["the installed mods could not be scanned (%s: %s)" % (type(e).__name__, e)]
    if "ludeon.rimworld" not in here:
        return am, None, ["the scan of the installed mods found no base game, so which packages the game loads is unknown"]
    return [p for p in am if norm_pid(p) in here], [p for p in am if norm_pid(p) not in here], []


def identity(root, mod, tier=None, full=False, mods_dir=None, config=None, version_txt=None, host=None, mod_sha=None,
             cache_dir=None, scan=None):
    """The fields a row records: game, mod_sha, mod_hash, game_build, active_mods, unit, and tier or full_list. `why`
    names what could not be read (a row with a missing field does not count). A full row's active_mods are the packages
    of ModsConfig that this machine has installed, the ones the game loads and a save names; the rest are `not_installed`.
    scan: a stand-in for modset_builder.scan (selftests)."""
    if None in (mods_dir, config, version_txt):
        m, c, v = _paths()
        mods_dir, config, version_txt = mods_dir or m, config or c, version_txt or v
    why = []
    pid, folder = _mod_folder(root, mod, mods_dir)
    h, err = deployed_hash_why(folder, cache_dir=cache_dir)
    if composed_into(root, mod) == COMPOSE_UNREADABLE:
        why.append("%s cannot be read, so which folder the game loads %s from is unknown: repair it"
                   % (compose_file(root), mod))
    if h is None and err == "no folder":
        why.append("%s is not deployed in %s (no folder whose About.xml names %s): deploy it first"
                   % (mod, mods_dir, pid or "its packageId"))
    elif h is None:
        why.append("%s is deployed, but %s; read it again" % (mod, err))
    am = active_mods(config)
    if not am:
        why.append("no activeMods read from %s" % config)
    absent = None
    if full and am:
        am, absent, bad = _installed_only(am, mods_dir, scan)
        why += bad
    gb = game_build(version_txt)
    if not gb:
        why.append("no game build read from %s" % version_txt)
    sha = mod_sha or run_sha(root, mod)
    if not sha:
        why.append("no source sha for %s" % _mod_src_rel(root, mod))
    out = {"game": (host or socket.gethostname()).strip().lower(), "mod_sha": sha, "mod_hash": h, "game_build": gb,
           "active_mods": am, "deployed_folder": folder}
    # the build of each other repo mod of the list (design/specs/2026-11-29-deploy-small-list-mods): FlowWorks visit 14's
    # 12:13 AM rerun named FlowWorks' build only, and ran on a Pyrelands DLL older than main
    lb, lwhy = list_builds(root, mod, mods_dir, tier=None if full else tier)
    out["list_builds"] = lb if lb is not None else {"": {"current": None, "why": lwhy}}
    stale = sorted(n for n, b in out["list_builds"].items() if b.get("current") is not True)
    if stale:
        out["list_stale"] = stale
    if os.environ.get("RM_ROLE_UNIT"):
        out["unit"] = os.environ["RM_ROLE_UNIT"]
    if full:
        out["full_list"] = True
        if absent:
            out["not_installed"] = absent
    else:
        out["tier"] = tier
    if why:
        out["why"] = why
    return out


def _standin_refused(root):
    """A stand-in walk build is for a test tree only: refused in this repo and in any git checkout (a pool clone, or
    this repo reached by another spelling on a case-insensitive drive; fourth GPT review, 2026-11-17)."""
    return os.path.realpath(root) == os.path.realpath(REPO) or os.path.exists(os.path.join(root, ".git"))


def _foreign_checkout(root):
    """A git checkout that is not the one this file sits in: tier lists come from UTILS, this checkout's modset_builder,
    so another checkout's rows are not read here (fifth GPT review, 2026-11-17). The same folder by another spelling is
    not foreign (samefile: drvfs is case-insensitive)."""
    if not os.path.exists(os.path.join(root, ".git")):
        return False
    try:
        return not os.path.samefile(root, REPO)
    except OSError:
        return True


def walk_letter(savegame):
    """-> the letter of the game he walks this savegame on: the game whose instance folder holds it (ArchSmall reads its own
    Saves folder), else "a" (ArchBig's Saves folder, and a path that names no game). Owner, 2026-11-24: full-list testing is
    retired, so a walk save stands on a small list, on any game of Archmagi."""
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import game_instance
    p = str(savegame or "").replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", p)
    p = "/mnt/%s/%s" % (m.group(1).lower(), m.group(2)) if m else p
    try:
        top = game_instance.root().replace("\\", "/")
    except Exception:       # no instance root on this machine: no named game's save can be here
        return "a"
    m = re.match(r"^([A-Za-z]):/(.*)$", top)
    top = "/mnt/%s/%s" % (m.group(1).lower(), m.group(2)) if m else top
    m = re.match(re.escape(top.rstrip("/")) + r"/([a-z])/Saves/", p, re.I)
    return m.group(1).lower() if m else "a"


def _game_name(letter):
    import game_names
    return game_names.show(letter)


def walk_paths(savegame):
    """-> (Mods folder, Version.txt) of the game that holds the walk savegame."""
    letter = walk_letter(savegame)
    if letter == "a":
        m, _, v = _paths()
        return m, v
    import game_instance
    d = game_instance.game_dir(letter)
    return os.path.join(d, "Mods"), os.path.join(d, "Version.txt")


def walk_build(root, mod, savegame, host=None, mods_dir=None, version_txt=None, cache_dir=None, *, deploy_stamp=False):
    """The build he will walk: {game, mod_hash, game_build, active_mods, why[]} (why non-empty: unreadable here).
    The Dispatch forecast can use the composed deploy's stamp. The game version and save are read live."""
    sp = os.environ.get(STANDIN_ENV)
    if sp:
        with open(sp, encoding="utf-8") as f:
            d = json.load(f)
        d.setdefault("game", WALK_HOST)
        d["standin"] = sp
        d["why"] = [w for w in (None if d.get(k) else "the stand-in names no %s" % k for k in REQUIRED) if w]
        if _standin_refused(root):
            # selftests read temp trees; a stand-in left in a shell's environment must not pass a live exit
            d["why"].append("%s=%s is set while reading the repo checkout %s; a stand-in counts only for a test tree: "
                            "unset it" % (STANDIN_ENV, sp, root))
        return d
    out = {"game": (host or socket.gethostname()).strip().lower(), "why": []}
    if _foreign_checkout(root):
        out["why"].append("%s is another checkout: its walk build and tier lists are read by its own build_match.py "
                          "(this one's modset_builder and readers are %s's)" % (root, REPO))
        return out
    if WALK_HOST and out["game"] != WALK_HOST:
        out["why"].append("the walk build is read on %s, where he walks; this is %s" % (WALK_HOST, out["game"]))
        return out
    if mods_dir is None or version_txt is None:
        m, v = walk_paths(savegame)
        mods_dir, version_txt = mods_dir or m, version_txt or v
    out["walk_game"] = walk_letter(savegame)
    _, folder = _mod_folder(root, mod, mods_dir)
    out["deployed_folder"] = folder
    # Only top-level Mods folders have stamps invalidated by their deploy writer.
    # A member stamp would also become a hashed file inside the composed shell.
    can_stamp = bool(deploy_stamp and folder and
                     os.path.realpath(os.path.dirname(folder)) == os.path.realpath(mods_dir))
    stamped = _stamped_hash(folder) if can_stamp else None
    if stamped:
        out["deploy_stamp"] = _deploy_stamp(folder)
    if stamped:
        out["mod_hash"], err = stamped, None
    elif can_stamp:
        out["mod_hash"], err = stamp_by_tick(folder, cache_dir)
    else:
        out["mod_hash"], err = deployed_hash_why(folder, cache_dir=cache_dir)
    out["game_build"] = game_build(version_txt)
    if not out["mod_hash"]:
        if err != "no folder" and _enomem_text(err):
            out["could_not_look"] = True
        out["why"].append("%s is not deployed in %s" % (mod, mods_dir) if err == "no folder"
                          else "%s is deployed, but %s; read it again" % (mod, err))
    if not out["game_build"]:
        out["why"].append("no game build read from %s" % version_txt)
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import modsconfig_from_save
    sv = str(savegame or "")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", sv)
    sv = "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else sv
    if not sv or not os.path.isfile(sv):
        out["why"].append("the walk savegame %s is not on disk" % (savegame or "(none named)"))
    else:
        ids = modsconfig_from_save.mod_list(sv).get("modIds") or []
        out["active_mods"] = ids
        if not ids:
            out["why"].append("the walk savegame %s records no modIds" % savegame)
    return out


def tier_lister(walk, cache_dir=None):
    """-> f(tier) -> (ordered packageIds, None) or (None, why): the stand-in's tiers, else modset_builder's on this
    machine. Built fresh for each reading, never from a file: modset_builder reads more than its own source (each
    installed mod's About.xml, Biomes.compose.json), so no key short of a scan proves a kept list current. One scan()
    of the installed mods (~13 s) serves every tier in the reading. cache_dir is accepted and unused."""
    if walk.get("standin"):
        tiers = walk.get("tiers") or {}
        return lambda t: (list(tiers[t]), None) if t in tiers else (None, "the stand-in has no tier %s" % t)
    memo, installed = {}, []

    def f(t):
        if t not in memo:
            memo[t] = _resolve_tier(t, installed)
        return memo[t]
    scanned, seen = {}, {}

    def others(t):
        """The tier's list on each other install of this machine -> [(game, list or None, why)]: built only when a row's
        list is not this install's, one scan per install per reading."""
        if t not in seen:
            seen[t] = [(g, *_resolve_tier(t, scanned.setdefault(g, []), d)) for g, d in other_installs()]
        return seen[t]
    f.others = others
    return f


def other_installs():
    """-> [(game name, its Mods folder)] for this machine's game installs other than the one this process reads."""
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import game_instance
    import game_names
    here, out = os.path.realpath(_paths()[0]), []
    for game, _key, machine, letter in game_names.GAMES:
        d = os.path.join(game_instance.game_dir(letter), "Mods") if machine == WALK_HOST else ""
        if d and os.path.isdir(d) and os.path.realpath(d) != here:
            out.append((game, d))
    return out


def other_tier_match(tier, mods, tiers):
    """-> (game name whose install gives exactly this list for the tier, or None; what else was read, as text)."""
    said = []
    try:
        lists = (getattr(tiers, "others", None) or (lambda t: []))(tier)
    except Exception as e:                  # could not look is said, and counts nothing
        if could_not_look(e):
            raise
        return None, "; the other installs could not be read (%s: %s)" % (type(e).__name__, e)
    for g, ref, why in lists:
        if ref is not None and same_list(mods, ref):
            return g, ""
        said.append("on %s: %s" % (g, why if ref is None else _first_diff(mods, ref)))
    return None, "".join("; " + x for x in said)


def home_refused_tier(tier, mods, tiers):
    """The tier as this machine's other installs give it, read when this process's install refuses it -> (game, list,
    "") for the install whose list is the row's, else the first install that builds it, else (None, None, what each
    install said)."""
    try:
        lists = (getattr(tiers, "others", None) or (lambda t: []))(tier)
    except Exception as e:                  # could not look is said, and counts nothing
        if could_not_look(e):
            raise
        return None, None, "; the other installs could not be read (%s: %s)" % (type(e).__name__, e)
    built = [(g, ref) for g, ref, _why in lists if ref is not None]
    for g, ref in built:
        if same_list(mods, ref):
            return g, ref, ""
    if built:
        return built[0][0], built[0][1], ""
    return None, None, "".join("; on %s: %s" % (g, why) for g, _ref, why in lists)


def could_not_look(e):
    """True when e is a read that failed for want of kernel memory (modset_builder.AboutUnreadable is one): it ends by
    itself, and says nothing of what it read."""
    return isinstance(e, OSError) and e.errno == errno.ENOMEM


def _resolve_tier(t, installed, mods_dir=None):
    """installed: [] until the first tier of a reading scans; then [scan()] for the rest of it. mods_dir: another
    install's Mods folder."""
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import modset_builder as MB
    try:
        if MB.tier_def(t) is None:
            return None, "modset_builder has no tier %s" % t
        if not os.path.isdir(MB.DATA):      # not a list of missing mods: the paths name the wrong install (2026-12-01)
            return None, ("the game install this process reads has no Data folder (%s): this machine's game paths are "
                          "unset (RM_STEAMAPPS; on Guardian, infrastructure/stevedesktop/testcentre_env.sh)" % MB.DATA)
        if not installed:
            installed.append(MB.scan(mods_dir, keep=True) if mods_dir else MB.scan(keep=True))
        ordered, missing, refusals = MB.resolve_tier(t, installed[0])
        if missing or refusals:
            return None, "modset_builder refuses tier %s: %s" % (t, "; ".join(map(str, (missing and [
                "missing %s" % ", ".join(missing)] or []) + list(refusals or []))))
        return list(ordered), None
    except MB.AboutUnreadable:              # could not look: no reading, never "this row does not count"
        raise
    except Exception as e:                  # a tier that cannot be built gives no list; the row does not count
        return None, "modset_builder could not build tier %s (%s: %s)" % (t, type(e).__name__, e)


# ---- the comparison --------------------------------------------------------------------------------------------------

def is_full(test):
    """A full-list check: its why_full_list says why, or the test table gives it kind live_full (sc_walk carries only the kind)."""
    return bool((test or {}).get("why_full_list")) or (test or {}).get("kind") == "live_full"


def _first_diff(a, b):
    a, b = norm_list(a), norm_list(b)
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else "(end)"
        y = b[i] if i < len(b) else "(end)"
        if x != y:
            return "at position %d the row has %s, the reference %s (row %d mods, reference %d)" % (
                i + 1, x, y, len(a), len(b))
    return "none"


def _list_why(mods, label):
    if isinstance(mods, (list, tuple)) and not mods:
        return "the %s mod list (active_mods) is empty" % label
    if not isinstance(mods, (list, tuple)) or any(not isinstance(p, str) or not norm_pid(p) for p in mods):
        return "the %s mod list (active_mods) cannot be read" % label
    return None


def mod_list_relation(root, mod):
    """Read the mod-list relation on demand. A check or scene names extra package IDs in `mods`; none named,
    it reads what the mod itself reads (its small list holds every mod that it patches or requires)."""
    sys.path.insert(0, UTILS) if UTILS not in sys.path else None
    import small_list as SL

    def read_once(read):
        @cache
        def outcome():
            try:
                return read(), None
            except (OSError, ValueError, KeyError, TypeError, SL.CouldNotLook) as e:
                if could_not_look(e):
                    raise
                # Keep the failed reading, without retaining exception tracebacks for every check.
                return None, str(e)
        return outcome

    @read_once
    def scenes():
        path = os.path.join(root, "design", "concepts", mod, "scenes.json")
        if not os.path.exists(path):        # a mod with no scenes file names no scene reads
            return {}
        with open(path, encoding="utf-8") as f:
            return {s["id"]: s for s in json.load(f)["scenes"]}

    @read_once
    def common():
        folder = SL.mod_dir(root, mod)
        pid = _first_package_id(os.path.join(folder, "About", "About.xml"))
        if not pid:
            raise SL.CouldNotLook("About.xml names no readable packageId")
        need = SL.needs(folder)
        small = SL.load_spec(root, mod)
        ids = {pid, *norm_list(small.get("also", {}) if small is not None else ())}
        names = {n.lower() for kind, k in need if kind == "name" for n in k.split("\n")}
        if names:
            by_name = {"core": {"ludeon.rimworld"}, **{p.rsplit(".", 1)[1]: {p} for p in SL.DLC}}
            for p, rec in SL.with_our_names(SL.scan(), root).items():
                by_name.setdefault(rec["name"].strip().lower(), set()).add(norm_pid(p))
            if names - by_name.keys():
                raise SL.CouldNotLook("no packageId for patch target(s) %s" % ", ".join(sorted(names - by_name.keys())))
            ids.update(p for n in names for p in by_name[n])
        ids.update(p for kind, k in need if kind != "name" for p in k.split(","))
        comp = composed_into(root, mod)
        if comp == COMPOSE_UNREADABLE:
            raise SL.CouldNotLook("Biomes.compose.json")
        if comp:
            ids.add(comp[0])
        return ids

    def compare_lists(test, spec, old, new):
        why = _list_why(old, "old") or _list_why(new, "new")
        if why:
            return False, why
        if same_list(old, new):
            return True, ""
        before, after = set(norm_list(old)), set(norm_list(new))
        left, joined = before - after, after - before
        if not (left or joined):
            return False, "the mod list order differs: %s" % _first_diff(old, new)
        try:
            scene_map, error = scenes()
            if error is not None:
                return False, "the mod read list cannot be read: %s" % error
            scene = scene_map.get(test, {})
            lists = [s["mods"] for s in (spec, scene) if "mods" in s]
            if any(not isinstance(xs, list) or any(not isinstance(p, str) or not norm_pid(p) for p in xs)
                   for xs in lists):
                return False, "the check or scene's mod read list cannot be read"
            shared, error = common()
            if error is not None:
                return False, "the mod read list cannot be read: %s" % error
            reads = shared | {norm_pid(p) for xs in lists for p in xs}
        except (OSError, ValueError, KeyError, TypeError, SL.CouldNotLook) as e:
            if could_not_look(e):
                raise
            return False, "the mod read list cannot be read: %s" % e
        hit = ["%s %s" % (", ".join(sorted(reads & diff)), verb) for diff, verb in ((left, "left"), (joined, "joined"))
               if reads & diff]
        return ((False, "; ".join(hit) + " the mod list") if hit else
                (True, "; the mod list changed outside what this check reads"))
    return compare_lists


def planned_list_owed(root, mod, tests, last, new):
    """List changes from the published tier definitions can be read before there is a new walk save."""
    if not new:
        return {}
    git = RR.Git(root)
    small = "design/concepts/%s/version/small_list.json" % mod
    out, tiers = {}, None
    git.revs((last.get(t) or {}).get("mod_sha") for t, _ in tests)      # every commit named, in one git call
    for t, spec in tests:
        r = last.get(t) or {}
        old = git.rev(r.get("mod_sha"))
        if not old or old == new:
            continue
        changed = git.changed(old, new, [small])     # not modset_builder.py: a tier's list costs 13 s a tick, Stage 6 reads it
        if changed is None:
            out[t] = "git cannot read the change to the mod list definitions"
            continue
        tier = spec.get("tier") or r.get("tier")
        if not changed and (is_full(spec) or not r.get("tier") or tier == r["tier"]):
            continue
        if is_full(spec):
            raw = git.show(new, small)
            if raw is None and small not in changed:
                continue                    # full-list check without a configured walk tier
            try:
                tier = json.loads(raw)["tier"]
            except (TypeError, ValueError, KeyError):
                out[t] = "the new mod list cannot be read from small_list.json"
                continue
        if tiers is None:
            tiers, lists = tier_lister({}), mod_list_relation(root, mod)
        ref, why = tiers(tier) if tier else (None, "the check and its row name no tier")
        if ref is None and tier:
            _game, ref, said = home_refused_tier(tier, r.get("active_mods"), tiers)
            why = "%s%s" % (why, said)
        if ref is None:
            out[t] = "the new mod list cannot be read: %s" % why
            continue
        mods = r.get("active_mods")
        if not is_full(spec) and not _list_why(mods, "old") and not same_list(mods, ref):
            game, _ = other_tier_match(tier, mods, tiers)
            if game:
                continue
        counts, why = lists(t, spec, mods, ref)
        if not counts:
            out[t] = why
    return out


def judge_row(test, spec, r, walk, tiers, relation=None, deploy=None):
    """-> (counts, why) for one check's last row. relation: rerun_relation.relate's reading; a row whose mod hash
    differs from the walk's counts only when it reads this check untouched. deploy (the walk folder is not the current
    source): a row on the folder's own hash is judged by the relation to the source too, never counted on a stale
    folder (GimmeSomeSlack visit 1, 2026-11-23: 206 count, 0 to run, with 206 touched)."""
    if walk.get("why"):
        return False, "the walk build is unreadable, so nothing counts yet: %s" % "; ".join(walk["why"])
    if not r:
        return False, "no row for this check"
    lists = (relation or {}).get("mod_lists")
    if lists:
        why = _list_why(r.get("active_mods"), "old")
        if why:
            return False, why
    for f in REQUIRED:
        if not r.get(f):
            return False, "the row records no %s (run `build_match.py identity` and merge it into the row)" % f
    stale = {n: b for n, b in (r.get("list_builds") or {}).items() if not isinstance(b, dict) or b.get("current") is not True}
    read = stale_list_mates_read(test, stale, (relation or {}).get("list_mates"))
    if read:
        return False, "the row ran on a build of %s that was not the source of its commit (%s; %s): deploy the small " \
            "list (`maturation.py game-repair`) and run it again" % (
                ", ".join(sorted(n or "its small list" for n in read)),
                "; ".join("%s: %s" % (n or "list", (b or {}).get("why") if isinstance(b, dict) else b)
                          for n, b in sorted((n, stale[n]) for n in read)[:3]),
                "; ".join("%s: %s" % (n or "list", w) for n, w in sorted(read.items())[:3]))
    carried = "; it ran beside an older build of %s, of which the check reads nothing" % ", ".join(sorted(stale)) \
        if stale else ""
    if r.get("game_build") != walk.get("game_build"):
        return False, "the game build differs: the row ran on %s, he walks %s" % (r.get("game_build"),
                                                                                  walk.get("game_build"))
    if deploy and r.get("mod_hash") == walk.get("mod_hash"):
        rel = ((relation or {}).get("rows") or {}).get(test) or {}
        if rel.get("state") == "touched":
            return False, "the walk folder is stale, and the change since %s to the source touches it: %s" % (
                rel.get("old"), rel["why"])
        if rel.get("state") == "unreadable":
            return False, "the walk folder is stale, and no readable change relation (%s): declare what it exercises" % (
                rel["why"])
    if r.get("mod_hash") != walk.get("mod_hash"):
        rel = ((relation or {}).get("rows") or {}).get(test)
        if not rel:
            return False, "the mod hash differs (the row ran on %s, he walks %s) and no change relation was read" % (
                r.get("mod_hash"), walk.get("mod_hash"))
        if rel["state"] == "touched":
            return False, "the change since %s touches it: %s" % (rel.get("old"), rel["why"])
        if rel["state"] == "unreadable":
            return False, "no readable change relation (%s): declare what it exercises" % rel["why"]
        carried = "; made on %s, and the change since touches nothing it reads or exercises" % rel.get("old")
    if is_full(spec):
        ref = walk.get("active_mods")
        if lists:
            counts, why = lists(test, spec, r["active_mods"], ref)
            if not counts:
                return False, why
            carried += why
        elif not same_list(r.get("active_mods"), ref):
            return False, "a full-list test whose list is not his walk's: %s" % _first_diff(
                r.get("active_mods"), ref)
        return True, "game build and his walk's full list (%d mods)%s" % (len(ref), carried)
    tier = spec.get("tier") or r.get("tier")
    if not tier:
        return False, "a minimal-list test whose row names no tier"
    if not lists and spec.get("tier") and r.get("tier") and spec["tier"] != r["tier"]:
        return False, "the row ran on tier %s; the test table names tier %s" % (r["tier"], spec["tier"])
    ref, why = tiers(tier)
    if ref is None:
        # this install refuses the tier (a mod it lacks, as ArchBig after ColdStorage's packageId changed, 2026-12-10):
        # the row may have run on another install of this machine that builds it, so the tier is read there too
        game, ref, said = home_refused_tier(tier, r.get("active_mods"), tiers)
        if ref is None:
            return False, "tier %s gives no list: %s%s" % (tier, why, said)
        carried = "%s; this install refuses tier %s (%s), read on %s's install" % (carried, tier, why, game)
    if lists:
        bad = _list_why(ref, "new")
        if bad:
            return False, bad
    if not same_list(r.get("active_mods"), ref):
        game, said = other_tier_match(tier, r.get("active_mods"), tiers)
        if game:
            ref, carried = r["active_mods"], "%s; the list as %s's install gives it" % (carried, game)
        elif lists:
            counts, why = lists(test, spec, r["active_mods"], ref)
            if not counts:
                return False, why + said
            carried += why
        else:
            return False, "a minimal-list test whose list is not tier %s's: %s%s" % (tier, _first_diff(
                r.get("active_mods"), ref), said)
    return True, "game build and tier %s's list (%d mods)%s%s" % (
        tier, len(ref), "" if spec.get("tier") else "; tier named by the row, the test table names none", carried)


def list_mate_relation(root, mod, tests):
    """What a stale list-mate is read against (item RIMMANDRAKE_FIX_STALE_LIST_MATE_VOIDS_ALL_LIVE_ROWS: Ignition visit 1,
    2026-12-04, sent all 10 passed rows back for a GimmeSomeSlack change that the list carries for the bridge alone).
    -> {root, needs: the source folders of the mods `mod` needs by its About.xml (None: could not be read), needs_why,
    decl: {check id: (declared paths, whole)} with exercises.json's declarations (None: could not be read), decl_why}.
    Never raises: a part that cannot be read is None, and then every stale list-mate relates."""
    out = {"root": root, "needs": None, "needs_why": "", "decl": None, "decl_why": ""}
    try:
        out["needs"] = {m["mod"] for m in list_repo_mods(root, mod, own=True)}
    except Exception as e:      # noqa: BLE001  could not look: each stale list-mate relates
        out["needs_why"] = "%s: %s" % (type(e).__name__, e)
    try:
        extra = RR.declarations(root, mod)
        out["decl"] = {t: RR.declared(dict(spec or {}, exercises=RR._aslist((spec or {}).get("exercises"))
                                           + extra.get(t, [])), mod) for t, spec in tests}
    except Exception as e:      # noqa: BLE001  a declaration that cannot be read is never read as none
        out["decl_why"] = "%s: %s" % (type(e).__name__, e)
    return out


def stale_list_mates_read(test, stale, lm):
    """-> {list-mate: why the check may read it} for the stale list-mates of `stale` ({name: list_builds entry}) that
    the check reads, or whose relation cannot be read; {} when the check reads none of them, so its row still counts
    (CLAUDE.md §After a change, only the checks that the change touches run again). A list-mate relates when: no
    relation was read (lm None), its build could not be read, the mod under test needs it (its About.xml's
    modDependencies, closed), or the check declares nothing readable or a path in or above its source folder."""
    if not stale:
        return {}
    if callable(lm):
        lm = lm()
    out = {}
    decl = ((lm or {}).get("decl") or {}).get(test)
    for n, b in stale.items():
        if not lm:
            out[n] = "no list-mate relation was read"
        elif not n or not isinstance(b, dict) or b.get("current") is None:
            out[n] = "its build could not be read"
        elif lm.get("needs") is None:
            out[n] = "which mods the mod under test needs could not be read (%s)" % lm.get("needs_why")
        elif n in lm["needs"]:
            out[n] = "the mod under test depends on it"
        elif not decl or (not decl[1] and not any(RR.in_repo(p) for p in decl[0])):
            out[n] = "the check declares no path in the repository that it reads (%s)" % (
                lm.get("decl_why") or "no exercises, reads or file there")
        else:
            sources = lm.setdefault("sources", {})
            if n not in sources:
                sources[n] = os.path.relpath(_src_dir(lm["root"], n), lm["root"]).replace(os.sep, "/")
            src = sources[n]
            hit = [p for p in decl[0] if RR.in_repo(p) and (RR.covers(p, src) or RR.covers(src, p))]
            if hit:
                out[n] = "the check reads %s" % hit[0]
    return out


def visit_relation(root, mod, tests, last, runner=None):
    """The relation a visit's rows are judged through: rerun_relation's, the mod-list relation and the list-mate
    relation. tests: [(id, spec)]; last: {id: row}."""
    kw = {"runner": runner} if runner else {}
    try:
        rel = RR.relate(root, mod, dict(tests), {t: r for t, r in last.items() if t}, compare_mod_lists=True, **kw)
    except Exception as e:      # a relation that cannot be read relates nothing: each changed row runs again
        rel = {"rows": {}, "undeclared": [], "unreadable": [], "error": "%s: %s" % (type(e).__name__, e)}
    rel["mod_lists"] = mod_list_relation(root, mod)
    rel["list_mates"] = cache(lambda: list_mate_relation(root, mod, tests))
    return rel


def compare(tests, last_rows, walk, tiers, relation=None, deploy=None):
    """tests: [(id, spec)]; last_rows: {id: the last row or None}; relation: rerun_relation.relate's reading; deploy:
    the one act owed when the walk folder is not the current source (None when it is). -> {rows: {id: {counts, why,
    full}}, read, count, rerun, waiting, worst, deploy, undeclared, unreadable}. waiting rows count nothing until
    the walk can be read, but that missing reading alone does not order their rerun."""
    out = {"rows": {}, "rerun": [], "waiting": [], "worst": None, "standin": walk.get("standin"), "walk_why": list(walk.get("why") or []),
           "walk": {k: walk.get(k) for k in ("game", "mod_hash", "game_build", "active_mods", "standin")},
           "deploy": deploy, "undeclared": list((relation or {}).get("undeclared") or []),
           "unreadable": list((relation or {}).get("unreadable") or []), "new": (relation or {}).get("new")}
    if walk.get("deploy_stamp"):
        out["walk"]["deploy_stamp"] = walk["deploy_stamp"]
    if walk.get("could_not_look"):
        out["walk"]["could_not_look"] = True
    for t, spec in tests:
        ok, why = judge_row(t, spec, last_rows.get(t), walk, tiers, relation, deploy)
        # relation: what the source change relation says of the row (None: not read); walk_owed reads it
        out["rows"][t] = {"counts": ok, "why": why, "full": is_full(spec),
                          "relation": (((relation or {}).get("rows") or {}).get(t) or {}).get("state")}
        if not ok:
            rel = (((relation or {}).get("rows") or {}).get(t) or {})
            # No walk save exists during much of a sitting. That missing reading counts nothing, but is not
            # evidence that an untouched source check must run again (GSS faba43d998: 159 became 234).
            if walk.get("why") and last_rows.get(t) and rel.get("state") not in ("touched", "unreadable"):
                out["waiting"].append(t)
            else:
                out["rerun"].append(t)
                if walk.get("why"):
                    out["rows"][t]["why"] = rel.get("why") or "no row for this check"
            out["worst"] = out["worst"] or "%s: %s" % (t, why)
    out["read"] = len(tests)
    out["count"] = sum(x["counts"] for x in out["rows"].values())
    known = {t for t, _ in tests}
    out["unmatched"] = sum(len(v) if k == "" else 1 for k, v in last_rows.items() if k not in known)
    return out


def summary(res):
    names = res["rerun"][:24]
    return "build match: read %d case(s), %d count, %d to run (%s)%s%s; limit: %s; worst: %s%s%s" % (
        res["read"], res["count"], len(res["rerun"]), ", ".join(names) + (
            " and %d more" % (len(res["rerun"]) - len(names)) if len(res["rerun"]) > len(names) else "") or "none",
        "; owed first: %s" % res["deploy"] if res.get("deploy") else "",
        "; %d changed file(s) no check declares (%s)" % (len(res["undeclared"]), ", ".join(res["undeclared"][:6]))
        if res.get("undeclared") else "",
        LIMIT, res["worst"] or "none (every one counts)",
        "; %d row(s) name no check in the test table (read, not counted)" % res["unmatched"]
        if res.get("unmatched") else "",
        ("; %d waiting for a readable walk (no rerun ordered)" % len(res["waiting"]) if res.get("waiting") else "")
        + ("; walk from stand-in %s" % res["standin"] if res.get("standin") else ""))


def last_rows(rows):
    """{check id: its last row}; rows naming no check are kept as a list under "" so a reading can count them."""
    out = {}
    for r in rows or []:
        t = r.get("test") or r.get("id")
        if t:
            out[t] = r
        else:
            out.setdefault("", []).append(r)
    return out


def _early_file(path, label):
    """-> [row] of one early_rows.jsonl with an int `before_visit`; [] when there is none. Raises ValueError when the
    file is there and cannot be read."""
    import maturation as M
    if not os.path.exists(path):
        return []
    rows = M._jsonl(path)
    if rows is None:
        raise ValueError("%s is there and cannot be read" % label)
    return [r for r in rows if isinstance(r, dict) and "_bad" not in r and isinstance(r.get("before_visit"), int)]


def _iso(t):
    try:
        return __import__("datetime").datetime.fromisoformat(str(t))
    except (TypeError, ValueError):
        return None


def version_opened(root, mod):
    """-> (opened, version): when the current Design Version opened (the stage record's `seeded.at`, written by
    `maturation.py next-version`) and the version it opened from; (None, None) when the record names no such move."""
    import maturation as M
    rec, _ = M.read_json(root, mod, M.RECORD)
    s = rec.get("seeded") if isinstance(rec, dict) else None
    if not isinstance(s, dict) or s.get("by") != "maturation.py next-version":
        return None, None
    return _iso(s.get("at")), s.get("from_version")


def _before_open(r, opened):
    t = _iso(r.get("at"))
    try:
        return opened is not None and t is not None and t < opened
    except TypeError:       # one time with a zone and one without: not known to be earlier
        return False


def _split_early(root, mod, strict):
    """-> (current, stale, from_version): the rows of version/in_game/early_rows.jsonl made in this version, and those
    made before it opened (the file was not set aside then: they are rows of the version it opened from)."""
    import maturation as M
    try:
        rows = _early_file(os.path.join(M.mod_dir(root, mod), M.EARLY_FILE), M.EARLY_FILE)
    except ValueError:
        if strict:
            raise
        rows = []
    rows = with_asserted(rows, root, mod)
    opened, was = version_opened(root, mod)
    current, stale = [], []
    for r in rows:
        (stale if _before_open(r, opened) else current).append(r)
    return current, stale, was


def with_asserted(rows, root, mod):
    """-> the early rows with the Conductor's in-game assertions merged in (conductor_assert.feed_rows: each is the
    asserted pass row on the commit it stands on, item RIMMANDRAKE_BUILD_CONDUCTOR_ASSERTS_PASSED_CHECKS_PASS_AGAIN), each
    after the last early row written no later than it, so a real run made after an assertion decides in its place."""
    import conductor_assert as CA
    import maturation as M
    fed = CA.feed_rows(root, mod)
    if not fed:
        return rows
    out = list(rows)
    for a in fed:
        ta = M._ts(a.get("at"))
        i = len(out)
        while i > 0 and ta is not None and (M._ts(out[i - 1].get("at")) or 0) > ta and not CA.is_asserted(out[i - 1]):
            i -= 1
        out.insert(i, a)
    return out


def early_rows(root, mod):
    """-> [row]: the runs of in-game checks that a builder or fixer made outside a visit (maturation.py live-row,
    version/in_game/early_rows.jsonl) in the current Design Version, oldest first, each with its int `before_visit`: the
    visit whose rows it joins, read before that visit's own rows (design/specs/2026-11-24-live-checks-in-builder-run/
    boundary.md). A row made before the version opened is a row of the earlier version (earlier_version_rows), never one
    of this version's visit of the same number. [] when there is none. Raises ValueError when the file is there and
    cannot be read, since an UNRESOLVED run in it would be missed."""
    return _split_early(root, mod, True)[0]


def _semver_key(name):
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)(.*)$", name)
    # a release sorts after its pre-releases (0.3.0-rc.1 < 0.3.0); a name that is no version sorts first, by name
    return (1, int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) == "", m.group(4)) if m else (0, 0, 0, 0,
                                                                                                          False, name)


def earlier_version_rows(root, mod, strict=False, *, early_split=None):
    """-> [row] of the in-game checks of the mod's earlier Design Versions, oldest first: for each version set aside in
    version/previous/<v>/ (maturation.py next-version), oldest version first, its visits in order with each visit's
    early rows before its own; then the early rows made before the current version opened. Each row carries `_visit` 0
    (before visit 1 of this version) and `_version` <v>; a row that names no check is left out. The change relation
    decides whether each still counts, as it does for a row of an earlier visit (design/specs/2026-11-21-rerun-only-
    related/boundary.md, earlier-version-rows-carry-by-the-relation). strict: a rows file there that cannot be read
    raises ValueError; else it reads as no rows."""
    import maturation as M
    base = os.path.join(M.mod_dir(root, mod), M.PREVIOUS_DIR)
    out = []
    names = sorted((v for v in (os.listdir(base) if os.path.isdir(base) else [])
                    if os.path.isdir(os.path.join(base, v, "in_game"))), key=_semver_key)
    for v in names:
        d = os.path.join(base, v, "in_game")
        label = "%s/%s/in_game" % (M.PREVIOUS_DIR, v)
        try:
            early = _early_file(os.path.join(d, "early_rows.jsonl"), label + "/early_rows.jsonl")
        except ValueError:
            if strict:
                raise
            early = []
        have = sorted(int(m.group(1)) for m in (re.match(r"visit_(\d+)$", f) for f in os.listdir(d)) if m)
        for k in sorted(set(have) | {r["before_visit"] for r in early}):
            rows = [r for r in early if r["before_visit"] == k]
            p = os.path.join(d, "visit_%d" % k, "rows.jsonl")
            if k in have and os.path.exists(p):
                got = M._jsonl(p)
                if got is None and strict:
                    raise ValueError("%s/visit_%d/rows.jsonl is there and cannot be read" % (label, k))
                rows += got or []
            out += [dict(r, _visit=0, _version=v) for r in rows if isinstance(r, dict) and (r.get("test") or r.get("id"))]
    if early_split is None:
        _, stale, was = _split_early(root, mod, strict)
    else:
        stale, was = early_split
    out += [dict(r, _visit=0, _version=str(was or "earlier")) for r in stale if r.get("test") or r.get("id")]
    return out


ALIASES_FILE = "version/check_aliases.json"


def check_aliases(root, mod):
    """-> {old check name: current check name} from design/concepts/<mod>/version/check_aliases.json ({"aliases": {old: new}});
    {} when the mod has no such file. A row recorded under an old name is read as a row of the renamed check (the user's
    reword of a bar renames its check; rows of past visits keep the name they were recorded under). A file that is there
    and cannot be read raises ValueError, as an unreadable rows.jsonl does: no alias is not the same as an alias not read."""
    import maturation as M
    p = os.path.join(M.mod_dir(root, mod), ALIASES_FILE)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        al = d["aliases"]
        if not isinstance(al, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in al.items()):
            raise ValueError("aliases is not a map of names to names")
    except (OSError, ValueError, KeyError) as e:
        raise ValueError("%s is there and cannot be read (%s)" % (ALIASES_FILE, e))
    return al


def apply_aliases(aliases, rows):
    """-> rows with each old check name (`test` or `id`) replaced by its current name; the row keeps `_alias_of` (the name it
    was recorded under). Rows of other checks, and rows naming no check, pass unchanged."""
    if not aliases:
        return rows
    out = []
    for r in rows:
        for key in ("test", "id"):
            if isinstance(r, dict) and r.get(key) in aliases:
                r = dict(r, **{key: aliases[r[key]], "_alias_of": r[key]})
                break
        out.append(r)
    return out


def _visit_rows(root, mod, n, *, strict, have=None):
    """-> [(visit, row)] in the order they were made: first the rows of the mod's earlier Design Versions as visit 0
    (earlier_version_rows), then for each visit k up to n (n None: every visit on disk and every early row), the early
    rows of visit k, then visit k's rows.jsonl. strict: a rows.jsonl there that cannot be read raises ValueError; else it
    reads as no rows."""
    import maturation as M
    have = M.visit_numbers(root, mod) if have is None else have
    early, stale, was = _split_early(root, mod, strict)
    top = n if n is not None else max(have + [r["before_visit"] for r in early] + [0])
    newest = n is not None and n >= max(have + [0])
    if newest and M.visit_open(root, mod, n):
        # n is the newest visit and still open: an early row stamped for a later visit was made after visit n's driver wrote, so it is
        # the newest run of its check and counts here, read after visit n's own rows (rows count across visits and
        # games; owner, 2026-12-05: Ignition's 17 of 17 on RimWorld 1.7, before_visit 3, count while visit 2 is open)
        top = max([top] + [r["before_visit"] for r in early])
    # the Conductor's assertion speaks for the mod now: it counts at the newest visit, open or closed (no reader may hold
    # the walk for an asserted check on the build it names; conductor_assert.py)
    early = [r for r in early if r["before_visit"] <= top or (newest and r.get("asserted"))]
    ks = sorted({v for v in have if v <= top} | {r["before_visit"] for r in early})
    out = [(0, r) for r in earlier_version_rows(root, mod, strict=strict, early_split=(stale, was))]
    for k in ks:
        out += [(k, dict(r, _early=True)) for r in early if r["before_visit"] == k]
        p = os.path.join(M.mod_dir(root, mod), M.INGAME_DIR, "visit_%d" % k, "rows.jsonl")
        if k not in have or not os.path.exists(p):
            continue
        rows = M._jsonl(p)
        if rows is None and strict:
            raise ValueError("visit_%d/rows.jsonl is there and cannot be read" % k)
        out += [(k, r) for r in rows or []]
    ordered = _early_in_time_order(out)
    try:
        aliases = check_aliases(root, mod)
    except ValueError:
        if strict:
            raise
        return ordered
    if not aliases:
        return ordered
    return [(k, r) for (k, _), r in zip(ordered, apply_aliases(aliases, [r for _, r in ordered]))]


def _at(r):
    """-> a row's `at` as an aware datetime, or None when it has none or it does not parse."""
    try:
        t = datetime.datetime.fromisoformat(str(r.get("at")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else None


def _time_order_rows(rows):
    """-> rows in recorded `at` order when every row has a readable aware `at`, else rows unchanged (could not look:
    no reordering)."""
    if len(rows) < 2 or any(_at(r) is None for r in rows):
        return rows
    return sorted(rows, key=_at)


def _early_in_time_order(out):
    """Order each visit's own rows and any immediately following early rows stamped for a later visit by recorded `at`.
    A later stamp says an early row was made after visit k's driver wrote, but a driver that writes on after it makes
    the stamp's order wrong — whether visit k is still open, closed at Stage 7, or followed by visit k+1 (Pyrelands,
    2026-12-13: closing visit 2 to pre_human turned visit_open False, letting a 12-12 22:10 UNMEASURED early row
    outrank visit 2's 12-13 17:02 PASS and triggering a false autovisit rollback to Stage 6). Earlier-version rows
    (k == 0) stay untouched, and any span holding an unreadable `at` keeps its original order."""
    res, i, m = [], 0, len(out)
    while i < m:
        k, r = out[i]
        if k == 0 or r.get("_early"):
            res.append(out[i])
            i += 1
            continue
        j, has_later_early = i + 1, False
        while j < m:
            kj, rj = out[j]
            if kj == k and not rj.get("_early"):
                j += 1
            elif kj > k and rj.get("_early"):
                has_later_early = True
                j += 1
            else:
                break
        span = out[i:j]
        if has_later_early and all(_at(x[1]) is not None for x in span):
            span = sorted(span, key=lambda kr: _at(kr[1]))
        res.extend(span)
        i = j
    return res


def carried_rows(root, mod, n=None):
    """{check id: its deciding row}: visit n's last row for each check it ran, else the last row of the latest earlier
    visit that ran it (a row is carried with `_visit` naming its visit). A spoiled run speaks for nobody, so its row never
    replaces one that is not spoiled (live_kinds.later; owner, 2026-11-23). n None: the latest visit on disk, and every
    early row after it. An early row (a builder's or fixer's live run, early_rows) is a row of the visit it precedes, read
    before that visit's own. Rows naming no check are kept as a list under "" (visit n's only)."""
    import maturation as M
    have = M.visit_numbers(root, mod)
    last = n if n is not None else (have[-1] if have else 1)
    out = {}
    for k, r in _visit_rows(root, mod, n, strict=False, have=have):
        t = r.get("test") or r.get("id")
        if t:
            out[t] = LK.later(out.get(t), dict(r, _visit=k))
        elif k == last:
            out.setdefault("", []).append(r)
    return out


def rows_before(root, mod, n, strict=True):
    """-> (last, runs) of what was recorded before visit n's driver wrote: every visit before n, and the early rows of
    visits up to n. last is carried_rows' shape ({check: its deciding row}), runs check_runs' ({check: [(visit, row)]}).
    What visit n's brief counts and lists (maturation.ingame_to_run, unclassed_lines). strict: an unreadable rows file
    raises ValueError, as check_runs does."""
    last, runs = {}, {}
    for k, r in _visit_rows(root, mod, n, strict=strict):
        if k >= n and not r.get("_early"):
            continue
        t = r.get("test") or r.get("id")
        if t:
            last[t] = LK.later(last.get(t), dict(r, _visit=k))
            runs.setdefault(t, []).append((k, r))
    return last, runs


def check_runs(root, mod, n=None):
    """{check id: [(visit, row)]}: every row of every visit up to n, in order, an early row as a row of the visit it
    precedes (live_kinds.reading). A visit with no rows.jsonl yet has no rows; one that is there and cannot be read
    raises, since an UNRESOLVED run in it would be missed."""
    out = {}
    for k, r in _visit_rows(root, mod, n, strict=True):
        t = r.get("test") or r.get("id")
        if t:
            out.setdefault(t, []).append((k, r))
    return out


def srchash_files(folder):
    """{name: text} of every Assemblies/*.srchash under a mod folder; {} when there is none; None unreadable."""
    a = os.path.join(folder or "", "Assemblies")
    if not folder or not os.path.isdir(a):
        return {}
    try:
        out = {}
        for nm in sorted(os.listdir(a)):
            if nm.endswith(".srchash"):
                with open(os.path.join(a, nm), encoding="utf-8", errors="replace") as f:
                    out[nm] = f.read()
        return out
    except OSError:
        return None


def _file_sha256(path):
    """-> the sha256 of a file's bytes; None when there is no such file. A file that cannot be read raises: the Stage 6
    exit then reads refused by its cause, never met."""
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def walk_source(root, mod, walk, *, need_sha=True):
    """-> (deploy, source): deploy None when the deployed walk folder's .srchash files equal the source's at HEAD (or
    the mod has none), else the one act owed: a deploy, named; source: the source commit the relation reads to.
    need_sha False: skip the source lookup unless the deploy message needs it."""
    if walk.get("standin"):
        return walk.get("deploy"), walk.get("source_sha") or (source_sha(root, mod) if need_sha else None)
    sha = source_sha(root, mod) if need_sha else None
    folder = walk.get("deployed_folder")
    if not folder:
        return None, sha
    comp = composed_into(root, mod)
    if comp == COMPOSE_UNREADABLE:
        return ("%s cannot be read, so which folder %s loads from is unknown: repair it and read again"
                % (compose_file(root), mod)), sha
    if comp:
        # a composed member's DLL stamp is deployed at its dest_rel (Biomes/<key> or Biomes/_Kits/<key>)/Assemblies;
        # the shell's own Assemblies holds only the shell's stamp (Pyrelands visit 2, 2026-11-21)
        sys.path.insert(0, UTILS) if UTILS not in sys.path else None
        import biomes_compose
        state_e, e, _ = _composed_entry(root, mod)
        sub = biomes_compose.dest_rel(e) if state_e == "entry" else os.path.join("Biomes", mod)
        folder = os.path.join(folder, *sub.split("/"))
    inst = "" if walk.get("walk_game", "a") == "a" else " --instance %s" % _game_name(walk["walk_game"])
    # the stamps, then the DLL beside each: a deploy onto a running game wrote the new stamp beside the old, locked DLL,
    # and this read met (RIMMANDRAKE_KEEP_STAMP_OFF_A_DLL_THE_DEPLOY_COULD_NOT_WRITE)
    state, why = stamps_match(_mod_src_dir(root, mod), folder)
    if state != "ok" and not need_sha:
        sha = source_sha(root, mod)
    if state == "unreadable":
        return ("the walk folder's .srchash cannot be read (%s): deploy %s from the source at %s and read again" % (
            folder, mod, sha)), sha
    if state == "stamp":
        return ("the deployed walk folder %s is not the source at %s (its .srchash differs): deploy it "
                "(`python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod %s%s --apply`); the deploy itself reruns no check"
                % (folder, sha, mod, inst)), sha
    if state == "dll":
        return ("the deployed walk folder %s holds the source's stamp at %s beside another %s, or none: deploy it "
                "with the game down (`python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod %s%s --apply`)"
                % (folder, sha, why, mod, inst)), sha
    return None, sha


def check_visit(root, mod, n, tt, savegame, cache_dir=CACHE_DIR, runner=None, *, deploy_stamp=False):
    """The reading maturation.py's Stage 6 exit makes: each check's last row (visit n's, else an earlier visit's)
    against the walk build, through the change relation. Dispatch can forecast against the last composed deploy."""
    import maturation as M
    last = carried_rows(root, mod, n)
    walk = walk_build(root, mod, savegame, cache_dir=cache_dir, deploy_stamp=deploy_stamp)
    tests = M.ingame_tests(tt)
    deploy, _ = walk_source(root, mod, walk, need_sha=False) if not walk.get("why") else (None, None)
    rel = visit_relation(root, mod, tests, last, runner)
    return compare(tests, last, walk, tier_lister(walk, cache_dir), relation=rel, deploy=deploy)


def write_walk_reading(root, mod, savegame, mod_sha=None, rec=None, cache_dir=None):
    """The walk reading of the staged walk, for a pass whose build match his word passed (no visit names the walk
    build): walk_build's mod hash, game build and the walk savegame's mod list, the source sha whose .srchash stamps
    the deployed folder holds (walk_source), and, on ArchBig, ModsConfig's list (the one the game loaded) against the
    save's. Files only, never the bridge. Appended to maturation.WALK_READING of the record's arrival, never written
    over: two readings of two builds name no walk build. -> the reading ({fields..., why[]}).
    design/specs/2026-11-29-his-word-passes-build-match/boundary.md, walk-reading-command-writes-the-walk-build."""
    import maturation as M
    rec = rec if rec is not None else M.load(root, mod)
    walk = walk_build(root, mod, savegame, cache_dir=cache_dir)
    why = list(walk.get("why") or [])
    deploy, sha = walk_source(root, mod, walk) if not why else (None, None)
    if deploy:
        why.append(deploy)
    r = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "mod_sha": mod_sha or sha, "savegame": savegame,
         "by": os.environ.get("RM_ROLE_UNIT") or "hand"}
    for k in ("mod_hash", "game_build", "active_mods", "game", "walk_game", "deployed_folder", "standin"):
        if walk.get(k) is not None:
            r[k] = walk[k]
    if not r["mod_sha"]:
        why.append("no source sha read for %s" % _mod_src_rel(root, mod))
    if not walk.get("standin") and walk.get("walk_game") == "a" and r.get("active_mods"):
        cfg = _paths()[1]
        mc = active_mods(cfg)
        r["modsconfig"] = cfg
        if mc is None:
            why.append("no activeMods read from %s, so the list the game loaded is not known" % cfg)
        elif not same_list(mc, r["active_mods"]):
            why.append("%s and the walk savegame list different mods (ModsConfig as the row, the save as the "
                       "reference: %s), so the list the game loaded is not known to be the save's" % (
                           cfg, _first_diff(mc, r["active_mods"])))
    r["why"] = why
    p = os.path.join(M.mod_dir(root, mod), M.WALK_READING % (rec.get("pre_human_arrivals") or 0))
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {"mod": mod, "arrival": rec.get("pre_human_arrivals") or 0, "readings": []}
    d.setdefault("readings", []).append(r)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)
    r["path"] = p
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("identity", help="the identity fields for one row, as one JSON line")
    a.add_argument("--mod", required=True)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--tier", help="the modset_builder tier the check ran on (a minimal-list test)")
    g.add_argument("--full", action="store_true", help="the check ran on his full list (its why_full_list says why)")
    a.add_argument("--mod-sha")
    a.add_argument("--root", default=REPO)
    d = sub.add_parser("loaded", help="what the RUNNING game loaded, against the deployed folder, the commit and the list")
    d.add_argument("--mod", required=True)
    d.add_argument("--receipt", help="a file holding jawa/running_mods' reply (loadedOf=ours), or - for stdin; else read it over the bridge")
    d.add_argument("--game", help="the game it must be (ArchSmall, ...): another game is WRONG_GAME")
    d.add_argument("--root", default=REPO)
    c = sub.add_parser("check", help="read a visit's rows against the walk build")
    c.add_argument("--mod", required=True)
    c.add_argument("--visit", type=int)
    c.add_argument("--root", default=REPO)
    w = sub.add_parser("walk-reading", help="append the staged walk's build (files only) to the walk reading of the "
                                            "record's arrival, for a pass whose build match his word passed")
    w.add_argument("--mod", required=True)
    w.add_argument("--savegame", required=True, help="the walk savegame he loaded (Windows or WSL path)")
    w.add_argument("--root", default=REPO)
    args = ap.parse_args(argv)
    if args.cmd == "walk-reading":
        sys.path.insert(0, HERE) if HERE not in sys.path else None
        r = write_walk_reading(args.root, args.mod, args.savegame, cache_dir=CACHE_DIR)
        print(json.dumps({k: v for k, v in r.items() if k != "active_mods"}, sort_keys=True))
        print("%s: %s" % ("WROTE" if not r["why"] else "WROTE, NAMES NO WALK BUILD", r["path"]))
        return 1 if r["why"] else 0
    if args.cmd == "loaded":
        sys.path.insert(0, HERE) if HERE not in sys.path else None
        import game_names
        import loaded_build as LB
        try:
            if args.receipt:
                with (sys.stdin if args.receipt == "-" else open(args.receipt, encoding="utf-8")) as f:
                    reply = LB.unwrap(json.load(f))
            else:
                reply = LB.fetch(UTILS)
        except (OSError, ValueError) as e:
            reply = {"success": False, "message": "the receipt could not be read: %s" % e}
        out = LB.loaded(args.root, args.mod, reply, expected_game=game_names.key(args.game))
        print(json.dumps(out))
        return LB.EXIT.get(out["verdict"], 1)
    if args.cmd == "identity":
        out = identity(args.root, args.mod, tier=args.tier, full=args.full, mod_sha=args.mod_sha, cache_dir=CACHE_DIR)
        print(json.dumps(out))
        return 1 if out.get("why") else 0
    sys.path.insert(0, HERE) if HERE not in sys.path else None
    import maturation as M
    tt, _ = M.read_json(args.root, args.mod, "version/test_table.json")
    n = args.visit or (M.visit_numbers(args.root, args.mod) or [0])[-1]
    blk = M.ingame_exit_block(M.read_text(args.root, args.mod, "%s/visit_%d/SUMMARY.md" % (M.INGAME_DIR, n))) or {}
    res = check_visit(args.root, args.mod, n, tt, blk.get("savegame"))
    for t, x in res["rows"].items():
        if t in res["rerun"]:
            print("RERUN  %s%s: %s" % (t, " (full list)" if x["full"] else "", x["why"]))
    if res.get("walk_why"):
        print("WAIT  read the walk build: %s" % "; ".join(res["walk_why"]))
    for f in res.get("undeclared") or []:
        print("UNDECLARED  %s: changed, and no check declares it" % f)
    if res.get("deploy"):
        print("DEPLOY  %s" % res["deploy"])
    print(summary(res))
    return 0 if not res["rerun"] and res["read"] and not res.get("deploy") and not res.get("walk_why") else 1


if __name__ == "__main__":
    sys.exit(main())
