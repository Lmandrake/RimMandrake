#!/usr/bin/env python3
"""
deploy_custom_mods.py — push our authored mods from the repo into RimWorld.

THE PROBLEM THIS SOLVES
=======================
`src/` in this repo is the SOURCE of our four authored mods. It is
NOT what the game reads. RimWorld loads a separate copy from its own Mods
folder, which `Player.log` states plainly on every launch:

    Adding mandrake.jawa.patches(C:\\...\\RimWorld\\Mods\\Jawa_Patches)

Nothing kept the two in sync. Editing only the repo copy meant the change
silently never reached the game — no error, no warning, the def just was not
there. That cost a full test cycle on 2026-08-11 (a Gamorrean xenotype authored
into the repo, reported ready, invisible in game because the deployed copy was
untouched).

So: "the file is written" and "the game can see it" are two different claims.
This script is what turns the first into the second, and what proves it.

USAGE
  python3 src/RimMandrake/Utils/deploy_custom_mods.py                  # plan only; changes NOTHING (default)
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --apply          # repo -> game, then verify
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --apply --mod Jawa_Patches
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --apply --prune  # also delete ALL game-only files (repo-deleted ones are pruned by --apply alone)
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --pull Jawa_Patches   # game -> repo, rescue a hand-edit
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --compose biomes       # plan the composed Baroque Biomes mod
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --compose biomes --apply
  python3 src/RimMandrake/Utils/deploy_custom_mods.py --compose <group>      # any other big mod of src/big_mods.json

COMPOSED MODS (BAROQUE_BIOMES_COMPOSE_1)
========================================
`--compose biomes` builds the one player-facing 'RimMandrake: Baroque Biomes'
folder from the per-biome dev folders listed in src/RimMandrake/Biomes.compose.json
(biomes_compose.py does the building), then runs it through the SAME
compare/copy/verify/hold path as any other mod. Every source folder the
manifest's current compose_wave folds in is REMOVED from ordinary discovery:
`--mod Contagion` refuses and points here, so a folded biome is never
redeployed standalone by habit.

Every other big mod is a group in src/big_mods.json (`big_mods.py show` lists them).
`--compose <group>` joins the parts that have passed the owner's walk and names each
other part with its reason. Its parts stay deployable alone until the list says
`joined: true` (design/specs/2026-12-23-join-any-big-mod/boundary.md).

Plans run from WSL or native Windows. Use WSL python3 for --apply so the
deploy can read the machine's game holds.
Exit code is 0 when repo and game agree, 1 when they do not — so it doubles as a
pre-flight check ("am I about to test what I think I am testing?").

WHAT IS NOT SHIPPED
===================
Authoring-side files are excluded: `Source/` trees, `*.py`, `README.md`,
`__pycache__/`, `.gitignore`. RimWorld ignores them anyway; keeping them out
means a deployed mod is only the files the game actually reads.

AFTER DEPLOYING
===============
**Restart RimWorld.** Defs are parsed once at startup — a running game will not
pick up a new XML no matter how many times you reload the save. Adding brand new
defs (a new xenotype, a new pawnkind) is safe for an existing save; CHANGING or
REMOVING a def that a save already references is not.
"""

import argparse
import fnmatch
import errno
import contextlib
import os
import shlex
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SRC_ROOT = os.path.join(ROOT, "src")
DEPLOY_COMMAND = "python3 src/RimMandrake/Utils/deploy_custom_mods.py"
# plan §4 dep 2. `custom_patches/` was flat; the two-tier split puts mods under
# src/Jawa/ AND src/RimMandrake/, so discovery gains one level. The deployed
# folder name is still the bare mod name — the game never sees the tier.
SRC_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni", "SPLIT_Phase3")


def folded():
    """-> {source folder: (composed target, key)} for folders a joined mod
    folds in. Read from SRC_ROOT at call time (the deploy-hold selftest rebinds
    SRC_ROOT to a synthetic tree that has no manifest)."""
    try:
        return biomes_compose.folded_sources(SRC_ROOT)
    except Exception as e:                    # a broken manifest must not hide mods
        print("deploy_custom_mods.py: could not read the compose manifest (%s: %s); "
              "treating nothing as folded" % (type(e).__name__, e), file=sys.stderr)
        return {}


def folded_refusal(names):
    """Exit with a pointer if any requested name is folded into a composed mod."""
    f = folded()
    hit = [n for n in names if n in f]
    if hit:
        word = biomes_compose.group_of(SRC_ROOT, f[hit[0]][0])
        sys.exit("deploy_custom_mods.py: %s %s folded into %s (src/%s) and is no longer deployed standalone.\n"
                 "  deploy it with: %s --instance %s --compose %s [--apply]"
                 % (", ".join(hit), "is" if len(hit) == 1 else "are", f[hit[0]][0],
                    "RimMandrake/Biomes.compose.json" if word == "biomes" else "big_mods.json",
                    DEPLOY_COMMAND, _game_name(), word))


def mod_dirs():
    """-> {mod name: source dir}. A mod is a dir carrying About/About.xml.
    Folders folded into a composed mod are excluded (see folded())."""
    out = {}
    skip = biomes_compose.folded_paths(SRC_ROOT) if folded() else ()
    for tier in SRC_TIERS:
        d = os.path.join(SRC_ROOT, tier)
        if not os.path.isdir(d):
            continue
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n)
            if os.path.isfile(os.path.join(p, "About", "About.xml")):
                if "%s/%s" % (tier, n) in skip:
                    continue
                if n in out:
                    # Two tiers using the same bare folder name collide silently
                    # here otherwise — the second tier scanned wins with no
                    # warning, and the loser is never deployed and never
                    # appears in the plan. This has bitten before (two mods
                    # both named FireEcology in different tiers).
                    sys.exit("deploy_custom_mods.py: duplicate mod folder name "
                             "%r in both %s and %s — rename one." % (n, out[n], p))
                out[n] = p
    return out


def mod_dir(name):
    """Source dir for a mod name, whichever tier holds it."""
    return mod_dirs().get(name, os.path.join(SRC_ROOT, SRC_TIERS[0], name))

# The game side. Native-Windows form first, WSL form second; first one that
# exists wins, so the same script serves both ways of running it.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _instance_arg(argv):
    """`--instance <letter>` from the command line, read BEFORE game_paths is imported: the Mods folder and ModsConfig
    are fixed at import, and each game has its own (RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_FOLDER_SHARED_WITH_FIRST)."""
    for i, a in enumerate(argv):
        if a == "--instance" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--instance="):
            return a.split("=", 1)[1]
    return None


def _game_name():
    from game_instance import current
    from game_names import show
    return show(current())


if __name__ == "__main__" and _instance_arg(sys.argv[1:]):
    # The letter, not the name as typed: game_paths takes every value but "a" for a second game, so "ArchBig" raised.
    sys.path.append(os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
    import game_names
    try:
        os.environ["RM_GAME_INSTANCE"] = game_names.letter(_instance_arg(sys.argv[1:]))
    except game_names.GameNameError as e:
        sys.exit("deploy_custom_mods.py: --instance: %s" % e)
from game_paths import LOCAL_MODS, MODS_CONFIG            # noqa: E402
import biomes_compose                                      # noqa: E402
import deploy_bulk                                         # noqa: E402
import deploy_index as DI                                  # noqa: E402
from deploy_listing import ListingError, entry_stat, listed_folder  # noqa: E402

_MODS = [LOCAL_MODS]
_CONFIG = [MODS_CONFIG]


def first_existing(paths, what):
    for p in paths:
        if os.path.exists(p):
            return p
    sys.exit("could not find %s; tried:\n  %s" % (what, "\n  ".join(paths)))


# Shared with deploy_def_guard.xml_files() so the guard judges exactly what ships.
from deploy_def_guard import DEPLOY_EXCLUDE_DIRS as EXCLUDE_DIRS  # noqa: E402
EXCLUDE_FILES = {".gitignore", ".DS_Store", "Thumbs.db"}
# .md is excluded wholesale rather than just README.md: WreckedMachines carries
# DESIGN.md, MACHINES.md and PLACEHOLDER.md files that are authoring notes, not
# game data. RimWorld ignores them either way, but a deployed mod should be only
# the files the game actually reads — that is what makes the deploy diff
# meaningful. `art_source/` and `_artsrc/` are likewise workshops, not payloads
# (review 2026-09-06: `_artsrc/raw/*.png`, 28 MB, was about to deploy); `obj/`,
# `bin/`, `.csproj` are build residue — the game reads Assemblies/*.dll only.
EXCLUDE_EXTS = {".py", ".pyc", ".md", ".csproj", ".sln", ".user"}


def shippable(rel):
    parts = rel.split(os.sep)
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    if name in EXCLUDE_FILES:
        return False
    return os.path.splitext(name)[1].lower() not in EXCLUDE_EXTS


# One inventory per root per run (DEPLOY_PLAN_FIX_REDUNDANT_TREE_PASSES). On the
# /mnt/c game copy a stat costs ~1.7 ms and a full plan used to make ~116k of them:
# tree() did an os.path.exists() per file, filecmp.cmp() stat'ed both sides again,
# and the stale-hold scan walked every root a third time. Now the inventory takes
# sizes and times relative to the open folder. DirEntry.is_file() uses d_type for
# regular files and follows links, so a dangling symlink is still dropped.
_INV = {}
INVENTORY_WORKERS = 24
_MT = {}      # root -> {rel: mtime_ns}, from the same one stat as the size (the deploy index compares it)


def inventory(root, only=None):
    """{rel: size} of shippable files under root. Cache only complete inventories."""
    hit = _INV.get(root) if only is None else None
    if hit is not None:
        return hit
    def visit(rel_dir):
        """One folder -> (its subfolders, {rel: (size, mtime_ns)})."""
        folders, files = [], {}
        folder = os.path.join(root, rel_dir) if rel_dir else root
        with listed_folder(folder, missing_ok=not rel_dir) as (fd, entries):
            for e in entries:
                rel = os.path.join(rel_dir, e.name) if rel_dir else e.name
                try:
                    if e.is_dir():           # follows links, as os.walk(followlinks=False)
                        if e.name not in EXCLUDE_DIRS and not e.is_symlink():
                            folders.append(rel)
                        continue
                    # A dangling symlink is not a file: a staged (MayRequire-rewritten)
                    # copy is a symlink farm over src/, and a source file deleted after
                    # staging -- another helper's move, mid-run -- left a link whose
                    # filecmp raised FileNotFoundError and killed the whole plan
                    # (DEPLOY_PLANNER_FIX_CRASH_ON_DELETED, SWBestiary Karrask.png).
                    if shippable(rel) and (only is None or only(rel)) and e.is_file():
                        st = entry_stat(e, fd)
                        files[rel] = (st.st_size, st.st_mtime_ns)
                except OSError as exc:
                    if exc.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
                        raise
        return folders, files

    out, mts = {}, {}
    # On a Windows drive each stat waits about 2.7 ms on the mount, so its folders are read many at a time (a mod of
    # 38,790 files: 104 s one by one, measured 2026-12-31).
    with ThreadPoolExecutor(INVENTORY_WORKERS if deploy_bulk.windows_path(root) else 1) as pool:
        level = [""]
        while level:
            below = []
            for folders, files in pool.map(visit, level):
                below += folders
                for rel, (size, mtime_ns) in files.items():
                    out[rel], mts[rel] = size, mtime_ns
            level = below
    if only is None:
        _INV[root] = out
        _MT[root] = mts
    return out


def forget(root):
    """Drop root's cached inventory (after anything wrote or deleted under it)."""
    _INV.pop(root, None)
    _MT.pop(root, None)


def forget_all():
    """Drop every cached inventory. The cache lives for ONE run: main() clears it on
    entry and exit, and a tool that imports this module and calls tree()/compare()
    over trees that may have changed since (preflight_bridge) clears it first."""
    _INV.clear()
    _MT.clear()


def tree(root):
    """relative paths of every shippable file under root"""
    return set(inventory(root))


def _z(text):
    """names from `git ... -z` output (NUL-separated, never quoted -- without -z
    core.quotepath wraps non-ASCII/special names in "..." and they never match)."""
    return [n for n in text.split("\0") if n]


def _gone_for_good(src, g):
    """True when no file of EXACTLY this spelling is in the repo working tree.
    os.path.exists() is case-blind on a case-insensitive checkout, so a case-only
    rename of a file or directory (Textures/Foo/a.png -> foo/a.png) looked alive."""
    return g.replace("/", os.sep) not in tree(src)


def repo_deleted(src, gone):
    """Subset of `gone` (game-only files) that the repo once TRACKED and later
    deleted -- as opposed to files that only ever existed in the game (hand
    edits, which --pull exists to rescue). One git call per mod. Returns an
    empty set when src is not in a git work tree (composed temp dirs, tests)."""
    import subprocess
    if not gone or not os.path.isdir(src):
        return set()
    try:
        out = subprocess.run(
            # --no-renames: a file `git mv`ed OUT of this mod (or renamed in
            # place, Shyrack _44 -> _4) is a delete here; rename detection
            # would report it R and --diff-filter=D would drop it.
            ["git", "-C", src, "log", "-z", "--no-renames", "--diff-filter=D", "--name-only",
             "--pretty=format:", "--", "."],
            capture_output=True, text=True, encoding="utf-8", timeout=120)
        # Paths TRACKED at HEAD are not committed-stale even if some past commit
        # deleted them (deleted, re-added, now deleted only in the worktree):
        # worktree_deleted() owns those. A repo with no HEAD tracks nothing.
        head = subprocess.run(["git", "-C", src, "ls-tree", "-r", "-z", "--name-only",
                               "HEAD", "--", "."],
                              capture_output=True, text=True, encoding="utf-8", timeout=120)
        top = subprocess.run(["git", "-C", src, "rev-parse", "--show-prefix"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return set()
    if out.returncode or top.returncode:
        return set()
    prefix = top.stdout.strip()          # e.g. src/RimMandrake/Pyrelands/
    deleted = set()
    for line in _z(out.stdout):
        if line.startswith(prefix):
            deleted.add(line[len(prefix):].replace("/", os.sep))
    # ls-tree paths are relative to the cwd (src), already without the prefix
    if not head.returncode:
        deleted -= {n.replace("/", os.sep) for n in _z(head.stdout)}
    return {g for g in gone if g.replace("/", os.sep) in deleted
            and _gone_for_good(src, g)}


def composed_repo_deleted(gone, man=None):
    """repo_deleted() for the COMPOSED target (COMPOSE_PLAN_FIX_COMMITTED_DELETES):
    its temp folder has no git history, so map each game-only path under
    Biomes/<key>/ back through the manifest entry to its source folder and ask
    that folder's history. Paths outside every current entry stay hand edits."""
    if not gone:
        return set()
    man = man if man is not None else biomes_compose.load_manifest(SRC_ROOT)
    if not man:
        return set()
    out = set()
    for e in biomes_compose.composed_entries(man):
        sdir = biomes_compose.entry_dir(SRC_ROOT, e)
        pre = biomes_compose.dest_rel(e).replace("/", os.sep) + os.sep
        sub = [g.replace("/", os.sep)[len(pre):] for g in gone
               if g.replace("/", os.sep).startswith(pre)]
        out |= {pre + r for r in repo_deleted(sdir, sub)}
    return {g for g in gone if g.replace("/", os.sep) in out}


def worktree_deleted(src, gone):
    """Subset of `gone` that HEAD still TRACKS but the working tree no longer
    has: a delete, `git rm` or `git mv` not yet committed (often another helper's move in
    progress). It is a repo-side removal, so the plan says so instead of
    calling it a hand edit to --pull -- but it is UNCOMMITTED, so a plain
    --apply does not prune it (only --prune does). Empty outside a git tree."""
    import subprocess
    if not gone or not os.path.isdir(src):
        return set()
    # `ls-files --deleted` sees only deletes still in the index; a `git rm`
    # (staged delete) is gone from the index, so ask the index-vs-HEAD diff too.
    # --no-renames: a staged `git mv` must read as a delete here, not a rename.
    try:
        outs = [subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  timeout=120) for cmd in (
            ["git", "-C", src, "ls-files", "-z", "--deleted", "--", "."],
            ["git", "-C", src, "diff", "-z", "--cached", "--no-renames", "--relative",
             "--name-only", "--diff-filter=D", "--", "."])]
    except (OSError, subprocess.SubprocessError):
        return set()
    if any(o.returncode for o in outs):
        return set()
    missing = {n.replace("/", os.sep) for o in outs for n in _z(o.stdout)}
    return {g for g in gone if g.replace("/", os.sep) in missing
            and _gone_for_good(src, g)}


def respell(dst, rel):
    """Make every component of dst/rel carry rel's spelling. On a case-insensitive
    folder a directory case rename (Textures/Foo -> foo) never converges by copying:
    the files land inside the OLD-spelled directory. A component that EXISTS but is
    not listed under that exact name is the old spelling of the same entry; rename it."""
    cur = dst
    for part in rel.split(os.sep):
        nxt = os.path.join(cur, part)
        if os.path.lexists(nxt) and part not in os.listdir(cur):
            old = [n for n in os.listdir(cur) if n.lower() == part.lower()]
            if old:
                os.rename(os.path.join(cur, old[0]), nxt)
        cur = nxt


def inside(dst, rel):
    """True only if dst/rel resolves to a path strictly inside dst."""
    base = os.path.realpath(dst)
    p = os.path.realpath(os.path.join(dst, rel))
    return p.startswith(base + os.sep)


def package_id(mod_dir):
    about = os.path.join(mod_dir, "About", "About.xml")
    try:
        node = ET.parse(about).getroot().find("packageId")
        return (node.text or "").strip() if node is not None else None
    except Exception:
        return None


def active_ids(config):
    try:
        root = ET.parse(config).getroot()
        return {(li.text or "").strip().lower()
                for li in root.find("activeMods").findall("li")}
    except Exception:
        return set()


HOLD_FILE = os.path.join(SRC_ROOT, "DEPLOY_HOLD.txt")
# The owner's real full list (what modlist_swap.py --restore restores): a game
# folder with no repo source and not on this list never loads, so the def guard
# leaves it out of scope. Missing file -> nothing is left out.
FULL_LIST = os.path.join(ROOT, "infrastructure", "state", "modlists", "ModsConfig.FULL.LATEST.xml")
# The painted planet (painted_planet.py builds it straight into a game): its Defs/ are stand-ins for the biomes, landmarks
# and factions of our other mods. It loads before them, so the real def wins. Its repo folder holds no Defs, so the
# guard read all of them as stale copies, refused each deploy of Baroque Biomes to a game that holds it, and named a
# --prune that would have emptied it (Steve1, 2027-01-01: 148 false blocks).
STAND_INS = frozenset({"mandrake.rm.paintedplanet"})


def pretty(path, start=None):
    """Path relative to the repo when possible, absolute when not.

    `os.path.relpath` RAISES on Windows when the two paths are on different
    drives — "path is on mount 'C:', start on mount 'D:'". That is the standard
    layout here (repo on D:, game install on C:), and this is display code:
    a cosmetic shortening must never be able to abort a deploy. Reported by
    A retired seat, 2026-08-13, who hit it running the selftest under python.exe while
    python3 passed, because a temp dir landed on the other drive.
    """
    try:
        return os.path.relpath(path, start or ROOT)
    except ValueError:
        return path


def load_holds():
    """Parse DEPLOY_HOLD.txt -> [{pattern, reason, lineno, hits}].

    WHY A DECLARED LIST AND NOT AN INFERENCE. The plan used to report every
    difference as drift and end with "re-run with --apply", so a tree parked on
    purpose and a tree half-finished rendered identically. Two Jawa_Armoury
    files the owner ruled SHIP NEITHER sat in that plan looking exactly like
    work someone had forgotten to deploy.

    Reading it off ModsConfig instead was considered and is not sufficient: a
    disabled mod is INERT, which is not the same claim as INTENDED, and the hint
    evaporates the moment the mod is enabled.
    """
    holds = []
    try:
        with open(HOLD_FILE, "r", encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                body, _, comment = line.partition("#")
                pattern = body.strip()
                if not pattern:
                    continue
                holds.append({"pattern": pattern.replace(os.sep, "/"),
                              "reason": comment.strip(),
                              "lineno": n, "hits": 0})
    except OSError:
        pass                                   # no hold file is a valid state
    return holds


def hold_for(holds, key):
    """Return the hold entry covering this 'Mod/rel/path', or None."""
    for h in holds:
        if fnmatch.fnmatch(key, h["pattern"]):
            h["hits"] += 1
            return h
    return None


def split_held(holds, name, rels):
    """Partition a rel-path list into (deployable, [(rel, hold), ...])."""
    free, held = [], []
    for rel in rels:
        h = hold_for(holds, "%s/%s" % (name, rel.replace(os.sep, "/")))
        (held.append((rel, h)) if h else free.append(rel))
    return free, held


def _read_retry(f, n=1 << 14):
    """One read, waiting out ENOMEM: a /mnt/c read needs contiguous kernel memory, which a
    fragmented page cache denies for seconds at a time (measured 2026-10-31, even at 64 KiB)."""
    for wait in (0.5, 1, 2, 4, 8):
        try:
            return f.read(n)
        except OSError as e:
            if e.errno != errno.ENOMEM:
                raise
            time.sleep(wait)
    return f.read(n)


def same_bytes(a, b, size_a, size_b):
    """Byte-equal? Differing sizes are differing bytes; equal sizes are READ, never
    trusted on size+mtime alone. Unbuffered small reads, with _read_retry for ENOMEM."""
    if size_a != size_b:
        return False
    with open(a, "rb", buffering=0) as fa, open(b, "rb", buffering=0) as fb:
        while True:
            x, y = _read_retry(fa), _read_retry(fb)
            if x != y:
                # A raw read may return short on either mount: refill before calling it different.
                while len(x) != len(y):
                    short, longer = (x, y) if len(x) < len(y) else (y, x)
                    more = _read_retry(fa if short is x else fb, len(longer) - len(short))
                    if not more:
                        return False
                    if short is x:
                        x += more
                    else:
                        y += more
                if x != y:
                    return False
            if not x:
                return True


def is_dll(rel):
    return rel.lower().endswith(".dll")


def same_indexed(src, dst, rel, size_s, size_d, index):
    """Byte-equal by sha256, the game side taken from the deploy index while its size and time still match
    (deploy_index.py); a game file with no valid entry is READ, and what was read is recorded."""
    equal_size = size_s == size_d
    if not equal_size and not index.full_read:
        return False
    mt = _MT.get(dst, {}).get(rel)
    theirs = index.sha(os.path.join(dst, rel), size_d, mt)
    return equal_size and theirs == DI.hash_plain(os.path.join(src, rel))


def read_in_bulk(dst, rels, sizes, index):
    """Give the index the files of dst that it does not know, in one bulk read (deploy_bulk.py). What the bulk read did
    not bring back stays unknown, and same_indexed reads it by itself."""
    mts = _MT.get(dst, {})
    ask = deploy_bulk.fit(dst, [r for r in rels if not index.knows(os.path.join(dst, r), sizes[r], mts.get(r))])
    if ask:
        for r, (sha, size, mtime_ns) in deploy_bulk.read_back(dst, ask)[0].items():
            index.learn(os.path.join(dst, r), size, mtime_ns, sha)


def compare(src, dst, only=None, index=None):
    """-> (new, changed, gone, same) rels; `only` narrows both trees to the rels it accepts (--gate: the DLLs).
    `index` (a deploy_index.Index) answers for the DST side: the game copy. Without it every equal-size pair is read."""
    si, di = inventory(src), inventory(dst)
    if only:
        si, di = {r: n for r, n in si.items() if only(r)}, {r: n for r, n in di.items() if only(r)}
    s, d = set(si), set(di)
    new = sorted(s - d)
    gone = sorted(d - s)                       # deployed but no longer in repo
    changed = []
    if index is not None:
        read_in_bulk(dst, sorted(d) if index.full_read else [r for r in s & d if si[r] == di[r]], di, index)
    if index is not None and index.full_read:
        # These files have no source to compare, but still belong in the refreshed index.
        for r in gone:
            try:
                index.sha(os.path.join(dst, r), di[r], _MT[dst][r])
            except FileNotFoundError:
                # The game-only file was deleted after listing.
                continue
    for r in sorted(s & d):
        try:
            if index is not None:
                same_now = same_indexed(src, dst, r, si[r], di[r], index)
            else:
                same_now = same_bytes(os.path.join(src, r), os.path.join(dst, r), si[r], di[r])
            if not same_now:
                changed.append(r)
        except OSError:
            # vanished between the walk and the compare (a concurrent delete):
            # classify by what is there NOW instead of crashing the plan.
            if not os.path.exists(os.path.join(src, r)):
                s.discard(r)
                gone.append(r)
            elif not os.path.exists(os.path.join(dst, r)):
                d.discard(r)
                new.append(r)
            else:
                raise
    new.sort()
    gone.sort()
    # A list, not a count: DEPLOY_HOLD_SAME_BUCKET_BLIND_1 — a file that was
    # deployed byte-identical BEFORE it was added to DEPLOY_HOLD.txt never
    # shows up in new/changed/gone again, so a hold added after the fact was
    # silently invisible (not reported, not removed) forever. The caller
    # still needs len(same) for the "in sync (N files)" count.
    same = sorted((s & d) - set(changed))
    return new, changed, gone, same


def wellformed(src, rels):
    """Refuse to deploy XML that does not parse. Returns a list of failures.

    WHY THIS IS IN THE DEPLOY SCRIPT AND NOT LEFT TO DISCIPLINE. Twice on
    2026-08-11 a malformed patch reached the game's Mods folder because the
    validator was run *alongside* the deploy rather than *before* it, and the
    shell ran both regardless of the first one's exit status:

      * DroidsAreMachines.xml   -- '--' inside an XML comment
      * MegafaunaYield.xml      -- a raw '&' from the mod name
                                   "Big and Small - Genes & More"

    A patch file that does not parse is not a partial failure. RimWorld drops
    the WHOLE file, so all 1311 operations in the second one would have gone
    missing silently. This check is cheap, needs no game knowledge, and makes
    the failure impossible rather than merely unlikely. Deeper checks stay in
    skills/rimworld-modding/scripts/validate_patch.py; this is the floor.
    """
    bad = []
    for rel in rels:
        if not rel.lower().endswith(".xml"):
            continue
        path = os.path.join(src, rel)
        try:
            ET.parse(path)
        except ET.ParseError as e:
            bad.append((rel, str(e)))
        except OSError:
            # vanished since compare() (a concurrent delete, or a staged link
            # gone dangling): not malformed. copy() then records it as a failed
            # write, which blocks pruning and fails verify -- instead of a
            # traceback that skips every later mod.
            continue
    return bad


def one_by_one(rel):
    """A DLL and its stamp never go in the bulk copy: the running game locks a DLL, and the stamp waits for its DLL."""
    return rel.lower().endswith((".dll", ".dll.srchash"))


def copy(src, dst, rels, index=None):
    """Returns (copied, refused, failed). `refused` is True when the mod's XML
    is malformed and NOTHING was copied; `failed` lists (rel, error) for files
    the OS would not write (a DLL locked by the running game, a permission
    error on the Program Files tree). One bad file must not abort the run —
    every later mod in the list still deploys and the summary still prints
    (review 2026-09-06). Many files for a Windows drive go in bulk (deploy_bulk.py); `index` learns what was read
    back. A file that the bulk copy did not prove on the target is written here one by one, like any other."""
    bad = wellformed(src, rels)
    if bad:
        print("  ! REFUSING TO DEPLOY: malformed XML")
        for rel, err in bad:
            print("  !   %s: %s" % (rel, err))
        print("  ! fix the file, then re-run. Nothing was copied for this mod.")
        return 0, True, []
    copied, failed = 0, []
    bulk = deploy_bulk.fit(dst, [r for r in rels if not one_by_one(r)])
    if bulk:
        t = time.monotonic()
        try:
            proven, faults = deploy_bulk.carry(src, dst, bulk)
        except OSError as e:
            proven, faults = {}, [str(e)]
        copied = len(proven)
        if index is not None:
            for rel, (sha, size, mtime_ns) in proven.items():
                index.learn(os.path.join(dst, rel), size, mtime_ns, sha)
        print("    bulk copy: %d of %d file(s) written and read back equal in %.0f s"
              % (len(proven), len(bulk), time.monotonic() - t))
        if len(proven) < len(bulk):
            print("  ! BULK COPY INCOMPLETE: %d file(s) are not proven on the target; writing them one by one. %s"
                  % (len(bulk) - len(proven), "; ".join(faults[:3]) or "tar.exe named no fault"))
        rels = [r for r in rels if r not in proven]
    # a stamp goes after its DLL, and only with it: a stamp beside a DLL that could not be written names a build that is
    # not there (RIMMANDRAKE_KEEP_STAMP_OFF_A_DLL_THE_DEPLOY_COULD_NOT_WRITE)
    for rel in sorted(rels, key=lambda r: r.endswith(".dll.srchash")):
        target = os.path.join(dst, rel)
        if rel.endswith(".dll.srchash") and rel[:-len(".srchash")] in [f[0] for f in failed]:
            failed.append((rel, "its DLL was not written"))
            print("  ! NOT written %s: its DLL was not written" % rel)
            continue
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(src, rel), target)
            copied += 1
        except OSError as e:
            failed.append((rel, str(e)))
            print("  ! FAILED to write %s: %s" % (rel, e))
    if failed:
        print("  ! %d file(s) NOT written for this mod (locked by the running "
              "game, or permissions). Nothing here is deployed until they are."
              % len(failed))
    return copied, False, failed


def widen_slim_clone(root):
    """A slim clone (scratch_clone --slim: no media on disk) makes every deployed texture look like a file the repo
    does not ship, and the plan then offers --prune, which deletes them from the game (measured 2026-11-29: 3530
    textures, game-repair FlowWorks). A fault of form: make the clone full here. -> one note line, or None when the
    clone was not slim."""
    import scratch_clone
    if not scratch_clone.is_slim(root):
        return None
    return "deploy_custom_mods.py: %s was a slim clone (no media on disk); made it %s before the plan" % (
        root, scratch_clone.shape(root, slim=False))


def main():
    """Use complete media during deployment, then return the job's disk space."""
    import scratch_clone
    shape_state = {}
    try:
        return _main(shape_state)
    finally:
        root = shape_state.get("root")
        if shape_state.get("was_slim") and not scratch_clone.is_slim(root):
            print("deploy_custom_mods.py: %s restored to %s after the command" % (
                root, scratch_clone.shape(root, slim=True)))


def _main(shape_state=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true",
                    help="actually copy repo -> game (default is plan only)")
    ap.add_argument("--prune", action="store_true",
                    help="with --apply, delete deployed files no longer in the repo")
    ap.add_argument("--mod", action="append",
                    help="limit to this mod folder (repeatable)")
    ap.add_argument("--pull", metavar="MOD",
                    help="reverse direction: copy the DEPLOYED copy back into the "
                         "repo, to rescue an edit made directly in the game folder")
    ap.add_argument("--compose", metavar="GROUP",
                    help="build one big mod from its parts into a temp dir and plan/deploy THAT (instead of the per-mod "
                         "folders): `biomes` (src/RimMandrake/Biomes.compose.json, every entry) or a group of "
                         "src/big_mods.json (the parts that have passed the owner's walk; `big_mods.py show` lists them)")
    ap.add_argument("--with", dest="with_mods", action="append", metavar="MOD",
                    help="with --compose: also plan/deploy this ordinary mod in the SAME "
                         "run, so the def guard judges both together (e.g. --compose "
                         "biomes --with SWBestiary after a creature moved between them)")
    ap.add_argument("--instance", metavar="GAME",
                    help="the game to deploy to (ArchBig: Steam's install; ArchSmall: its own install under the instances root). "
                         "Default: RM_GAME_INSTANCE, else ArchBig")
    ap.add_argument("--despite-hold", dest="despite_hold", metavar="WHY",
                    help="--apply into a game held by `pipe off game:<g>`, on purpose: why")
    ap.add_argument("--gate", action="store_true",
                    help="plan only, for a gate that reads the mod headers and stale DLLs: skips the def guard and "
                         "compares *.dll alone (the full plan took 260 s over the Windows mount in a supervisor tick, "
                         "RELENTLESS_TICK_TUNE_FIFTEEN_MINUTE_NAPS). NOT evidence that a mod's other files are deployed")
    ap.add_argument("--full-read", dest="full_read", action="store_true",
                    help="ignore the deploy index for this run: read every game file (and every def file for the def "
                         "guard) and write the index again. For a person who doubts the index")
    args = ap.parse_args()
    forget_all()                               # a second main() in one process re-walks
    if args.gate and (args.apply or args.pull):
        ap.error("--gate is a read-only partial plan; it never combines with --apply or --pull")
    if args.compose and (args.mod or args.pull):
        ap.error("--compose builds one target; it does not combine with --mod/--pull "
                 "(use --with MOD to deploy an ordinary mod alongside it)")
    if args.with_mods and not args.compose:
        ap.error("--with only combines with --compose; use --mod for ordinary mods")
    if args.apply and os.name == "nt":
        game = _game_name()
        argv = sys.argv[1:]
        if not _instance_arg(argv):
            argv = ["--instance", game] + argv
        sys.exit("deploy_custom_mods.py: REFUSING native Windows --apply into %s: "
                 "the authoritative game hold store is in WSL.\n"
                 "  from the repo root in WSL, run: %s %s" % (game, DEPLOY_COMMAND, shlex.join(argv)))
    for n in (args.mod or []) + (args.with_mods or []) + ([args.pull] if args.pull else []):
        folded_refusal([n])
    if args.compose and args.compose != "biomes":       # said before the clone is made full and any game folder is read
        try:
            biomes_compose.joining(SRC_ROOT, args.compose)
        except biomes_compose.ComposeError as e:
            sys.exit("deploy_custom_mods.py: REFUSING TO COMPOSE: %s" % e)

    mods_dir = first_existing(_MODS, "the RimWorld Mods folder")
    if args.apply and _is_real_game(mods_dir):
        import game_instance
        held = game_instance.hold_refusal(game_instance.current(), args.despite_hold)
        if held:
            sys.exit("deploy_custom_mods.py: REFUSING --apply into %s: %s" % (mods_dir, held))
    config = first_existing(_CONFIG, "ModsConfig.xml")
    active = active_ids(config)

    # The repair of a slim clone, just before the first read of the repo's mods: a run that stops before (a refused
    # flag, a parse-only probe) leaves the clone as it is, and only the clone whose files this run deploys is widened, so
    # a selftest's SRC_ROOT in a temp dir never widens the clone that runs it (2026-12-02: a slim clone went from 1.8 to
    # 5.8 GB); a --gate plan reads no media. Page design/specs/2026-12-02-deploy-slim-clone/boundary.md.
    own = os.path.realpath(SRC_ROOT) == os.path.realpath(ROOT) or \
        os.path.realpath(SRC_ROOT).startswith(os.path.realpath(ROOT) + os.sep)
    slim_note = None
    if own and not args.gate:
        if shape_state is not None:
            import scratch_clone
            shape_state.update(root=ROOT, was_slim=scratch_clone.is_slim(ROOT))
        slim_note = widen_slim_clone(ROOT)
    if slim_note:
        print(slim_note)
    known_mods = mod_dirs()
    if args.pull:
        # Same guard --mod has: mod_dir() GUESSES a path for an unknown name,
        # so `--pull Core` or a typo would import an entire game folder into
        # the repo as a brand-new tree (review 2026-09-06).
        if args.pull not in known_mods:
            sys.exit("deploy_custom_mods.py: no such mod in the repo: %s\n"
                     "  known mods: %s" % (args.pull, ", ".join(sorted(known_mods))))
        src = os.path.join(mods_dir, args.pull)
        dst = mod_dir(args.pull)
        if not os.path.isdir(src):
            sys.exit("not deployed: %s" % src)
        new, changed, _, _ = compare(src, dst)
        if not (new or changed):
            print("nothing to pull; %s already matches the repo" % args.pull)
            return 0
        print("pulling %d file(s) from the game copy into the repo:" % len(new + changed))
        for r in new + changed:
            print("   ", r)
        pulled, refused, failed = copy(src, dst, new + changed)
        if refused or failed or pulled == 0:
            # copy() already printed its own "REFUSING TO DEPLOY: malformed
            # XML" — the likely case for --pull specifically, since its whole
            # purpose is rescuing a hand-edit made directly in the Mods
            # folder. Without this check nothing was actually copied and the
            # command still printed "done" and exited 0.
            print("nothing was pulled — fix the malformed file in the game copy and re-run.")
            return 1
        print("done — review with `git diff` before committing")
        return 0

    asked = (args.mod or []) + (args.with_mods or [])
    if asked:
        # mod_dir() falls back to a guessed path for an unknown name rather
        # than raising, so a typo'd --mod used to sail through: tree() on the
        # nonexistent guessed dir returns an empty set, `gone` becomes EVERY
        # deployed file for that name, and --apply --prune would delete the
        # entire deployed mod folder. Refuse before any of that can happen.
        unknown = [n for n in asked if n not in known_mods]
        if unknown:
            sys.exit("deploy_custom_mods.py: no such mod in the repo: %s\n"
                     "  known mods: %s" % (", ".join(unknown), ", ".join(sorted(known_mods))))
    holds = load_holds()
    compose_tmp = None
    if args.compose:
        print("compose: %s  (manifest %s)" % (args.compose, pretty(
            biomes_compose.manifest_path(SRC_ROOT) if args.compose == "biomes" else os.path.join(SRC_ROOT, "big_mods.json"))))
        try:
            # The composer reads member headers itself. Stage only DLLs for a gate.
            compose_tree = (lambda root: inventory(root, only=is_dll)) if args.gate else tree
            cname, csrc, extra = biomes_compose.build(SRC_ROOT, compose_tree, holds, **_group(args, "group"))
        except biomes_compose.ComposeError as e:
            sys.exit("deploy_custom_mods.py: REFUSING TO COMPOSE: %s" % e)
        compose_tmp = os.path.dirname(csrc)
        try:
            holds = holds + extra
            targets = [(cname, csrc)] + [(n, mod_dir(n)) for n in (args.with_mods or [])]
            args.compose_target = cname
            # A folded member's OWN packageId still active in ModsConfig loads that member a second time beside the
            # composed copy (its defs and types twice). EXPLOSIVE_GROWTH_MERGE_COMES_HOME folded a mod that was live
            # standalone; say so on every compose plan until the list is fixed. Never edits ModsConfig itself.
            twice = sorted(p for p, t in dict(biomes_compose.folded_ids(SRC_ROOT, **_group(args))).items()
                           if p in active and t == (package_id(csrc) or "").lower())
            if twice:
                print("WARNING: folded into %s but STILL ACTIVE standalone in ModsConfig.xml: %s\n"
                      "  remove them from the mod list (and their old deployed folders) before the next load, or their "
                      "defs and types load twice." % (cname, ", ".join(twice)))
        except BaseException:
            shutil.rmtree(compose_tmp, ignore_errors=True)   # the build succeeded; nothing below may strand it
            raise
    else:
        names = args.mod or sorted(known_mods)
        targets = [(n, mod_dir(n)) for n in names]
    try:
        if args.apply:
            with contextlib.ExitStack() as held:
                for name in sorted(n for n, _ in targets):     # one lock order: two deploys never wait on each other
                    held.enter_context(_one_writer(os.path.join(mods_dir, name)))
                return _run(args, targets, holds, mods_dir, active)
        return _run(args, targets, holds, mods_dir, active)
    finally:
        forget_all()
        for d in _STAGED:
            shutil.rmtree(d, ignore_errors=True)
        if compose_tmp:
            shutil.rmtree(compose_tmp, ignore_errors=True)


@contextlib.contextmanager
def _one_writer(folder):
    """Hold the deployed folder's lock while this apply writes it: two deploys of one mod never mix their files."""
    import fcntl
    try:
        lock = open(os.path.join(os.path.dirname(folder), ".%s.walk-build.json.lock" % os.path.basename(folder)), "a")
    except OSError:                     # no lock can be held here
        lock = None
    try:
        if lock is not None:
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield
    finally:
        if lock is not None:
            lock.close()


_STAGED = []


def _group(args, word="also"):
    """The keyword that tells biomes_compose which group this run joins; nothing for the biomes, which always count."""
    g = getattr(args, "compose", None)
    return {word: g} if g and g != "biomes" else {}


def _join_list(args):
    """The join list of the big mod that this run composes; the biomes' for every other run."""
    import big_mods
    g = getattr(args, "compose", None) or "biomes"
    return big_mods.manifest(SRC_ROOT, g) if g != "biomes" else biomes_compose.load_manifest(SRC_ROOT)


def _run(args, targets, holds, mods_dir, active):
    """The plan or the deploy, with the deploy index (deploy_index.py) open around it: the index is saved
    whatever the verdict, and never decides one beyond what a read of the file would."""
    import deploy_def_guard
    idx = DI.Index(scope=mods_dir, full_read=getattr(args, "full_read", False), disabled=not _is_real_game(mods_dir))
    deploy_def_guard.STORE = idx
    try:
        return _run_with(args, targets, holds, mods_dir, active, idx)
    finally:
        deploy_def_guard.STORE = None
        idx.save()


def _run_with(args, targets, holds, mods_dir, active, idx):
    names = [n for n, _ in targets]
    print("repo : %s" % SRC_ROOT)
    print("game : %s" % mods_dir)
    print("mode : %s" % ("APPLY" if args.apply else "gate: mod headers and DLLs only, other files NOT compared"
                         if args.gate else "plan only (use --apply to write)"))
    print("holds: %d pattern(s) from %s"
          % (len(holds), pretty(HOLD_FILE)))
    print("skip : dirs %s · exts %s\n"
          % (" ".join(sorted(EXCLUDE_DIRS)), " ".join(sorted(EXCLUDE_EXTS))))

    # SWB_BIOMES_DEPLOY_GUARD_DUPLICATE_DEFS: judge the RESULTING game-copy mod
    # set before anything is written. --apply refuses; a plan says it would.
    guard_block = [] if args.gate else _def_guard(args, targets, holds, mods_dir) + _field_guard(targets, mods_dir)
    if guard_block and args.apply:
        print("REFUSING --apply: the game copy would carry %d def or field conflict(s) "
              "listed above. NOTHING WAS WRITTEN." % len(guard_block))
        return 1

    drift = False
    any_leftover = False   # apply-mode exit code; unlike `drift`, NEVER reset by a
                           # later mod's clean verify — see the return statement below.
    wrote = 0
    deployed = []          # (mod, files copied) for the telemetry `deploy` event
    for name, src in targets:
        dst = os.path.join(mods_dir, name)
        real_src = src
        # the composed temp folder is not a git tree and is never re-staged;
        # ordinary mods riding along with --compose (--with) are both.
        composed = name == getattr(args, "compose_target", None)
        if not composed:
            # ghost guards: MayRequire naming a folded packageId (see biomes_compose)
            fmap = biomes_compose.folded_ids(SRC_ROOT, **_group(args))
            nmap = biomes_compose.folded_names(SRC_ROOT, **_group(args))
            staged = biomes_compose.stage_rewritten(src, fmap, names=nmap) if (fmap or nmap) else None
            if staged:
                _STAGED.append(os.path.dirname(staged))
                src = staged
        pid = package_id(src)
        new, changed, gone, same = compare(src, dst, is_dll if args.gate else None, index=idx)
        new, held_new = split_held(holds, name, new)
        changed, held_changed = split_held(holds, name, changed)
        # `gone` is filtered too, and that is not symmetry for its own sake.
        # A hold means "do not change the game's copy of this path" — writing
        # and deleting are both changes. Without this, --apply --prune would
        # DELETE a held file that exists in the game but not the repo, which is
        # a plausible way to park something. Found by a retired seat reviewing this code
        # before it landed; the write path was filtered and the delete path was
        # not, so the hold protected against writing only.
        gone, held_gone = split_held(holds, name, gone)
        # `same` too (DEPLOY_HOLD_SAME_BUCKET_BLIND_1): a file already deployed
        # byte-identical to the repo copy, deployed BEFORE a hold on it was
        # written, otherwise never appears in any of the three drift lists —
        # the plan reads "in sync" forever with no sign it is held at all.
        same, held_same = split_held(holds, name, same)
        held = held_new + held_changed + held_gone + held_same
        # Files the REPO deleted (git history) are stale deploys, not hand
        # edits: --apply prunes them without --prune. Hand-edits stay kept.
        stale = repo_deleted(real_src, gone) if not composed else composed_repo_deleted(gone, _join_list(args))
        stale = {r for r in stale if inside(dst, r)}
        wt_gone = worktree_deleted(real_src, gone) if not composed else set()

        flags = []
        if not os.path.isdir(dst):
            flags.append("NOT DEPLOYED")
        if pid and pid.lower() not in active:
            flags.append("not enabled in ModsConfig")
        if pid is None:
            flags.append("no packageId in About.xml")

        if held:
            flags.append("%d file(s) HELD" % len(held))

        head = "%-16s %-26s %s" % (name, pid or "?", " · ".join(flags))
        print(head.rstrip())

        # Held files are printed even when nothing else differs. Silently
        # omitting them would recreate the original bug in mirror image: the
        # plan would read "in sync" while the repo and the game genuinely
        # differ, and the next person would trust it.
        for rel, h in held:
            # A held file that is ALREADY deployed in some other state is worth
            # saying out loud: holding stops us updating the game copy, it does
            # not remove what is already there. Left as a note rather than an
            # action — deleting a deployed file is the owner's call, not this
            # script's.
            # Say WHICH state it is in. "game holds an older copy" was wrong for
            # a held path that exists only in the game — the two cases need
            # different words or the note misleads on the case it exists for.
            in_game = os.path.exists(os.path.join(dst, rel))
            in_repo = os.path.exists(os.path.join(real_src, rel))     # the repo path, not a staged copy
            note = ("   (game copy left as-is)" if in_game and in_repo else
                    "   (game-only; kept, not pruned)" if in_game else
                    "   (repo-only; not deployed)")
            print("    H  %s%s" % (rel, note))
            print("           held: %s" % (h["reason"] or
                                           "NO REASON GIVEN — see DEPLOY_HOLD.txt:%d"
                                           % h["lineno"]))

        if not (new or changed or gone):
            print("    %s (%d files%s)\n"
                  % ("DLLs in sync" if args.gate else "in sync", len(same), ", %d held" % len(held) if held else ""))
            continue

        drift = True
        for r in new:
            print("    +  %s" % r)
        for r in changed:
            print("    ~  %s" % r)
        for r in gone:
            if r in stale:
                why = ("; deleted in repo -- %s" % ("will be pruned" if args.apply
                       else "--apply prunes it"))
            elif r in wt_gone:
                why = ("; deleted in repo working tree, UNCOMMITTED -- %s"
                       % ("will be deleted" if args.apply and args.prune
                          else "kept; commit the delete, or --prune"))
            elif args.apply and args.prune:
                why = "; will be deleted"
            else:
                why = "; kept — use --prune to delete, or --pull to rescue"
            print("    -  %s   (in game, not in repo%s)" % (r, why))

        if args.apply:
            # copy() returns 0 (having already printed its own refusal) rather
            # than the requested count when the source XML is malformed —
            # `wrote` must reflect what actually happened, not what was asked
            # for, or a refused deploy still prints "Deployed N file(s)."
            if pid is None:
                # SKILL §6: no About.xml packageId means not deployable — it
                # was a flag only and --apply deployed anyway (review 2026-09-06).
                print("  ! REFUSING TO DEPLOY: no packageId in About.xml. "
                      "Nothing was copied for this mod.")
                copied, refused, failed = 0, True, []
            else:
                idx.drop_under(dst, new + changed + gone)  # what a deploy writes or deletes is read again, then recorded
                copied, refused, failed = copy(src, dst, new + changed, idx)
            wrote += copied
            if copied:
                deployed.append((name, copied))
            if refused or failed:
                any_leftover = True
            # Never prune after a refusal or a failed write: `gone` files are
            # by definition the hand-edits --pull exists to rescue, and a
            # refused copy is not a deploy to prune behind (review 2026-09-06).
            if (args.prune or stale) and not refused and not failed:
                # Mirrors copy()'s per-file OSError handling: a locked DLL or a
                # permissions error on os.remove() must not crash the whole run
                # mid-loop (which would skip every later mod's deploy and print
                # a raw traceback instead of this script's own "STILL DIFFERS"
                # report). The leftover file still shows up in g2 below, which
                # already sets any_leftover — this only stops the exception.
                pruned = 0
                # Case-only rename (Foo.xml -> foo.xml; --no-renames makes the
                # old spelling a repo delete): on the case-INSENSITIVE game
                # folder copy() just wrote the new content INTO Foo.xml, so
                # removing "Foo.xml" would delete the file just deployed. Fix
                # the spelling instead. On a case-sensitive fs they are two
                # files (samefile False) and the old one is pruned as usual.
                by_case = {x.lower(): x for x in tree(src)}
                for r in gone:
                    if not (args.prune or r in stale):
                        continue
                    if not inside(dst, r):
                        print("  ! REFUSING to delete %s: outside %s" % (r, dst))
                        continue
                    twin = by_case.get(r.lower())
                    try:
                        if (twin and twin != r and os.path.exists(os.path.join(dst, twin))
                                and os.path.samefile(os.path.join(dst, r),
                                                     os.path.join(dst, twin))):
                            respell(dst, twin)
                            pruned += 1
                            continue
                        os.remove(os.path.join(dst, r))
                        pruned += 1
                    except OSError as e:
                        print("  ! FAILED to delete %s: %s" % (r, e))
                wrote += pruned
            forget(dst)                # copy/prune wrote under it: re-inventory once
            n2, c2, g2, _ = compare(src, dst, index=idx)
            # Held files legitimately still differ after a deploy — that is the
            # whole point of holding them. Without this filter the verify step
            # reports "STILL DIFFERS" on a correct run, which trains people to
            # ignore the one line that proves the deploy worked.
            n2, _ = split_held(holds, name, n2)
            c2, _ = split_held(holds, name, c2)
            g2, _ = split_held(holds, name, g2)
            leftover = n2 + c2 + (g2 if args.prune else [r for r in g2 if r in stale])
            print("    -> %s" % ("VERIFIED in sync" if not leftover
                                 else "STILL DIFFERS: %s" % leftover))
            if not leftover:
                drift = False
            else:
                any_leftover = True
        print()

    # A hold that no longer matches anything is the same failure shape as a
    # stale instruction in a doc: still present, still read, no longer true —
    # and it silently stops protecting whatever it was written for. Only
    # meaningful on a full run; with --mod most patterns legitimately miss.
    if not args.mod and not args.compose and not args.gate:     # a gate narrows what holds can match
        # Staleness is "does this pattern name a file that EXISTS", not "did it
        # fire this run". A hold on an in-sync file never appears in the drift
        # lists and would otherwise be reported stale on every clean run —
        # a warning that cries wolf until nobody reads it.
        # Both sides, because a hold may legitimately name a path that exists
        # only in the GAME — that is exactly the parked-by-removal case the
        # `gone` filter above protects. Walking the repo alone would report
        # such a hold as stale while it was actively doing its job.
        for name in names:
            for root in (mod_dir(name),
                         os.path.join(mods_dir, name)):
                for rel in tree(root):
                    key = "%s/%s" % (name, rel.replace(os.sep, "/"))
                    for h in holds:
                        if fnmatch.fnmatch(key, h["pattern"]):
                            h["hits"] += 1
        stale = [h for h in holds if not h["hits"]]
        if stale:
            print("⚠️  %d hold pattern(s) matched NOTHING — stale, or the file "
                  "moved:" % len(stale))
            for h in stale:
                print("      %s:%d  %s" % (pretty(HOLD_FILE),
                                           h["lineno"], h["pattern"]))
            print("    A hold that matches nothing protects nothing. Fix the "
                  "pattern or delete the line.\n")

    if guard_block:
        print("DEF GUARD: --apply of this plan would be REFUSED (%d conflict(s); "
              "see the top of this plan)." % len(guard_block))
    if args.apply and deployed and _is_real_game(mods_dir):
        _emit_deploy(deployed, any_leftover)
    if args.apply and wrote:
        print("Deployed %d file(s). RESTART RIMWORLD — defs are only parsed at "
              "startup, so reloading a save will not pick these up." % wrote)
    elif args.apply and any_leftover:
        # wrote == 0 does NOT mean "nothing needed doing". copy() returns 0 after
        # printing its own malformed-XML refusal, so the old unconditional
        # "already in sync" printed a flat lie directly under the refusal — the
        # exact false-deployed shape this script exists to prevent.
        print("NOTHING WAS WRITTEN, and the repo and game still DIFFER — see the "
              "refusal(s) above. Fix them and re-run.")
    elif args.apply:
        print("Nothing to do; already in sync. No restart needed.")
    elif args.gate:
        print("Gate: DLL drift found." if drift else "Gate: DLLs in sync; other files NOT compared.")
    elif drift:
        print("Drift found. Re-run with --apply to deploy.")
    else:
        print("Everything in sync.")
    # `drift` is a single accumulator across every mod in the loop and gets
    # RESET by a later mod's clean verify (`drift = False` above) — reused
    # here for the plan-mode message, which is a per-run summary and fine as
    # a single flag, but wrong for the apply-mode exit code, which promises
    # "0 when repo and game agree" per this module's own docstring. Use the
    # accumulator that is never reset once any mod's post-deploy verify fails.
    return 1 if (any_leftover if args.apply else drift) else 0


def _fix_cmd(mods, prune, words):
    """The command that deploys `mods` together. words: {joined target folder: its --compose word}; --compose builds one
    big mod, so a second one is a second command."""
    base = "%s --instance %s" % (DEPLOY_COMMAND, _game_name())
    tail = " --apply" + (" --prune" if prune else "")
    fold = folded()
    names = sorted({fold[m][0] if m in fold else m for m in mods})
    big = [m for m in names if m in words]
    rest = "".join(" --%s %s" % ("with" if big else "mod", m) for m in names if m not in words)
    if not big:
        return base + rest + tail
    return " && ".join(base + " --compose " + words[m] + (rest if i == 0 else "") + tail for i, m in enumerate(big))


def _def_guard(args, targets, holds, mods_dir):
    """Cross-mod def check of the post-plan game copy (deploy_def_guard.py).
    Prints its findings; returns the BLOCKING ones (findings touching a target)."""
    import deploy_def_guard as G
    tnames = {n for n, _ in targets}
    try:
        man = _join_list(args)
        lists = biomes_compose.joined_manifests(SRC_ROOT, **_group(args)) if man else []
    except Exception:                                    # noqa: BLE001
        man, lists = None, []
    # A part that this run joins has no folder of its own beside the joined mod: a copy that still stands in the game's
    # Mods folder is stale, and the guard says to remove it.
    inside = {e["source"] for m in lists for e in biomes_compose.composed_entries(m)}
    post, pre, repo, game_stats = {}, {}, {}, {}
    known = (set(mod_dirs()) - inside) | {m["target"] for m in lists}
    full = (active_ids(FULL_LIST) or None) if os.path.isfile(FULL_LIST) else None
    dead, stand_ins = [], []
    with listed_folder(mods_dir) as (_, entries):
        # package_id checks whether a symlink points to a mod, including links to directories.
        other_dirs = sorted(e.name for e in entries
                            if e.name not in tnames and (e.is_dir(follow_symlinks=False) or e.is_symlink()))
    for n in other_dirs:
        p = os.path.join(mods_dir, n)
        pid = (package_id(p) or "").lower()
        if pid in STAND_INS:
            stand_ins.append(n)
        elif pid.startswith("mandrake."):
            if full is not None and n not in known and pid not in full:
                dead.append(n)              # orphan, never loads: out of scope
                continue
            post[n] = G.xml_files(p, prune=G.NON_DEF_DIRS, def_stats=game_stats)
    for n, src in targets:
        dst = os.path.join(mods_dir, n)
        s, d = G.xml_files(src), G.xml_files(dst, def_stats=game_stats)
        pre[n] = d
        held = G.held_fn(holds, n)
        gone = [r for r in d if r not in s and not held(r)]
        if args.prune:
            pruned = set(gone)
        elif n == getattr(args, "compose_target", None):
            pruned = {r.replace(os.sep, "/") for r in
                      composed_repo_deleted([g.replace("/", os.sep) for g in gone], man or {})}
        else:
            pruned = {r.replace(os.sep, "/") for r in
                      repo_deleted(src, [g.replace("/", os.sep) for g in gone])}
        post[n] = G.post_files(s, d, held, pruned)
    for n, p in mod_dirs().items():
        if n not in inside:
            repo[n] = dict(G.def_files(G.xml_files(p)))
    for m in lists:
        for e in biomes_compose.composed_entries(m):
            pre_rel = biomes_compose.dest_rel(e) + "/"
            bucket = repo.setdefault(m["target"], {})
            for rel, p in G.def_files(G.xml_files(biomes_compose.entry_dir(SRC_ROOT, e))):
                bucket[pre_rel + rel] = p
    block, old = G.check(post, pre, tnames, repo,
                         lambda mods, prune: _fix_cmd(mods, prune, {m["target"]: m.get("group", "biomes") for m in lists}),
                         game_stats=game_stats)
    print("def guard: %d mod(s) in the resulting game copy (mandrake.*), %d target(s): "
          "%s" % (len(post), len(tnames), "%d BLOCKING" % len(block) if block else "clean"))
    if dead:
        print("  (out of scope: %d orphan game folder(s) with no repo source, not on the "
              "owner's full list -- never load: %s)" % (len(dead), ", ".join(dead)))
    if stand_ins:
        print("  (not judged: the stand-in defs of %s, built by painted_planet.py; they load before the real ones)" % ", ".join(stand_ins))
    for m in block:
        print("  ! %s" % m)
    if old:
        print("  (%d PRE-EXISTING conflict(s) not touching this plan's mods; not blocking)"
              % len(old))
        for m in old[:20]:
            print("    . %s" % m)
        if len(old) > 20:
            print("    . ... %d more" % (len(old) - 20))
    print()
    return block


def _leftovers(mods, targets):
    """Folders of ours with no source in the repo that the full list does not name (the same rule as _def_guard): they never load."""
    full = (active_ids(FULL_LIST) or None) if os.path.isfile(FULL_LIST) else None
    if full is None:
        return set()
    known = (set(mod_dirs()) - set(biomes_compose.folded_sources(SRC_ROOT))) | {n for n, _ in targets} | {
        m["target"] for m in biomes_compose.joined_manifests(SRC_ROOT)}
    ids = {n: (package_id(p) or "").lower() for n, p in mods.items() if n not in known}
    return {n for n, pid in ids.items() if pid.startswith("mandrake.") and pid not in STAND_INS and pid not in full}


def _field_guard(targets, mods_dir):
    """XML fields that the deployed DLLs do not have, after this plan (deploy_field_guard.py). Returns the findings that touch a target."""
    import deploy_field_guard as F
    with listed_folder(mods_dir) as (_, entries):
        mods = {e.name: os.path.join(mods_dir, e.name) for e in entries if e.is_dir(follow_symlinks=True)}
    for n in _leftovers(mods, targets):
        del mods[n]
    mods.update(targets)
    assembly = F.game_assembly(mods_dir)
    if not assembly:                                     # without the game's own names, a field of a vanilla base class would read as missing
        print("field guard: COULD NOT LOOK, no Assembly-CSharp.dll beside %s\n" % mods_dir)
        return []
    found, judged = F.check(mods, assembly, only={n for n, _ in targets})
    print("field guard: %d XML fields of our own types judged, %d that the deployed DLL does not have" % (judged, len(found)))
    lines = [F.line(f) for f in found]
    for m in lines:
        print("  ! %s" % m)
    print()
    return lines


def _is_real_game(mods_dir):
    """A deploy into the real RimWorld Mods folder, not a selftest's throwaway one (review wave 87: 143 of 521
    telemetry `deploy` events were selftest fixtures named ModA, annotated on Grafana as real deploys)."""
    try:
        return os.path.realpath(mods_dir) == os.path.realpath(LOCAL_MODS)
    except (OSError, TypeError, ValueError):
        return False


def _emit_deploy(deployed, leftover):
    """Telemetry change event (TELEMETRY_BUILD_EVERY_TICK_ACCOUNTED); never fails the deploy."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "telemetry"))
        from telemetry_emit import emit_change, git_head
        emit_change("deploy", ",".join(m for m, _ in deployed), sha=git_head(os.path.dirname(os.path.abspath(__file__))),
                    detail={"mods": dict(deployed), "leftover": bool(leftover), "tool": "deploy_custom_mods.py"})
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ListingError as exc:
        sys.exit(f"deploy_custom_mods.py: {exc}")
