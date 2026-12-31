#!/usr/bin/env python3
"""
biomes_compose.py — build the shipped folder of a big mod from the folders of its
parts: 'RimMandrake: Baroque Biomes' (BAROQUE_BIOMES_COMPOSE_1), and each other
big mod of src/big_mods.json (design/specs/2026-12-23-join-any-big-mod/boundary.md).

Not run directly. `deploy_custom_mods.py --compose <group>` calls build(), gets a
temp folder back, and hands it to its own existing compare/copy path, so
plan-first, --apply, DEPLOY_HOLD.txt and shippable-file filtering behave
exactly as they do for every other mod.

Spec of the biomes: design/RimMandrake/biome_mod_unification_spec.md §2/§3/§5; their
roster and load order: src/RimMandrake/Biomes.compose.json, and every entry of it
joins. For every other group big_mods.manifest() gives the join list: the parts that
have passed the owner's walk, in the order of src/big_mods.json. Such a part goes
below Parts/<key>/ and keeps its own settings screen: no shell DLL, no roster file.

WHAT build() WRITES (temp dir, never src/):

    <target>/
      About/About.xml       generated: manifest name/packageId + the UNION of every
                            composed entry's modDependencies / loadAfter /
                            loadBefore / incompatibleWith, deduped by packageId,
                            with every composed (folded) packageId and the unified
                            id itself dropped
      LoadFolders.xml       for each supported version: "/", then the load folders of each
                            composed entry, in manifest order (a part's own LoadFolders.xml
                            and version folders are kept, see part_roots)
      Biomes.roster.xml     data for the settings shell: key, label, blurb, group
                            and the concrete BiomeDef defNames each entry ships
      Assemblies/           ONLY the settings-shell DLL(s) (+ .srchash sidecars)
      Biomes/<key>/         verbatim copy of each composed entry minus About/
      Biomes/_Kits/<key>/   same, for group "engine" (spec §3)

🔴 WHY IT REFUSES ON A DUPLICATE RELATIVE PATH. Measured from the decompiled
1.6 engine: DirectXmlLoader.XmlAssetsInModFolder keys every Defs/ and Patches/
file by its path RELATIVE TO ITS LOAD ROOT and keeps the first one it sees
(Dictionary.TryAdd), walking roots in reverse LoadFolders order. Two biomes
both shipping Defs/BiomeDefs/Biomes.xml would therefore lose one of the two
files — silently, no log line. That is how versioned 1.5/ vs 1.6/ overrides
work, and it is fatal here. So any relative path (outside a root's top level)
shipped by more than one composed entry stops the build. So does a def, or a parent
Name, that two entries define, and one settings class in two entries: see collisions().
"""

import fnmatch
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

MANIFEST_REL = os.path.join("RimMandrake", "Biomes.compose.json")
TIER_DIR = "RimMandrake"

# Compose and MayRequire-rewrite scratch is a whole mod tree (textures included, GBs with Greentide). /tmp on WSL is an
# 18 GB tmpfs that agent scratch fills: on 2026-11-03T17:28Z four live proofs died with ENOSPC in this mkdtemp
# (TMPFS_SCRATCH_PRUNE_FIFTH_LESSON_SAME_DISK). So the scratch goes on the ext4 disk the sources live on, inside
# ~/.seat-tmp (a scratch_reap root, aged out by claude-seat-tmp.conf), never on a tmpfs. D: (drvfs) is ~24x slower
# for many small files (MEASURED), so not there. Env RM_COMPOSE_TMP overrides.
_TMPFS_ROOTS = ("/tmp", "/dev/shm", "/run")


def _on_tmpfs(d):
    r = os.path.realpath(d)
    return any(r == t or r.startswith(t + "/") for t in _TMPFS_ROOTS)


def scratch_dir():
    """Parent dir for compose scratch: RM_COMPOSE_TMP, else TMPDIR's dir when it is off tmpfs (a run_tmp run dir),
    else ~/.seat-tmp/compose. Created 0700 on demand."""
    d = os.environ.get("RM_COMPOSE_TMP")
    if not d:
        t = tempfile.gettempdir()
        d = t if not _on_tmpfs(t) else os.path.join(os.path.expanduser("~"), ".seat-tmp", "compose")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


class ComposeError(Exception):
    pass


def manifest_path(src_root):
    return os.path.join(src_root, MANIFEST_REL)


def load_manifest(src_root):
    """-> manifest dict, or None when there is no manifest (e.g. a selftest's
    synthetic src root)."""
    p = manifest_path(src_root)
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8") as fh:
        m = json.load(fh)
    keys = [e["key"] for e in m["entries"]]
    if len(keys) != len(set(keys)):
        raise ComposeError("manifest has duplicate keys: %s" % keys)
    return m


def entry_tier(e):
    return e.get("tier") or TIER_DIR


def entry_dir(src_root, e):
    """The entry's own folder under src/, whichever tier holds it."""
    return os.path.join(src_root, entry_tier(e), e["source"])


def composed_entries(m):
    wave = m.get("compose_wave", 0)
    return [e for e in m["entries"] if e.get("wave", 99) <= wave]


def joined_manifests(src_root, also=None):
    """The join lists that count as shipped: the biomes, each group that src/big_mods.json calls joined, and `also`."""
    import big_mods
    try:
        return big_mods.joined(src_root, also)
    except big_mods.ListError as e:
        raise ComposeError(str(e))


def folded_sources(src_root):
    """-> {source folder name: (target, key)} for every entry that ships inside a
    joined mod. deploy_custom_mods.py drops these from discovery so
    nobody redeploys one standalone by habit (spec §2)."""
    return {e["source"]: (m["target"], e["key"]) for m in joined_manifests(src_root) for e in composed_entries(m)}


def folded_paths(src_root):
    """-> {"<tier>/<source folder>"} of the same entries."""
    return {"%s/%s" % (entry_tier(e), e["source"]) for m in joined_manifests(src_root) for e in composed_entries(m)}


def group_of(src_root, target):
    """The word that --compose takes for a joined target folder."""
    return next((m.get("group", "biomes") for m in joined_manifests(src_root) if m["target"] == target), "biomes")


# ------------------------------------------------------- folded-id MayRequire
# A composed mod DROPS every folded packageId from the game's mod list, so a
# MayRequire / MayRequireAnyOf naming one is a ghost guard: it can never be
# satisfied, and RimWorld drops the guarded node silently
# (MAYREQUIRE_REPAIR_GUARDS_NAME_A_GHOST). Deploy rewrites them in the DEPLOYED
# copy only; src/ is never touched.
_MR_RE = re.compile(r'(\bMayRequire(?:AnyOf)?\s*=\s*)(")([^"]*)(")', re.I)


def _about_text(src_root, e, tag):
    try:
        return (ET.parse(os.path.join(entry_dir(src_root, e), "About", "About.xml")).getroot().findtext(tag) or "").strip()
    except (OSError, ET.ParseError):
        return ""


def folded_ids(src_root, also=None):
    """-> {folded packageId (lower): composed packageId} for every joined mod (and the group `also`)."""
    out = {}
    for m in joined_manifests(src_root, also):
        target = m["about"]["packageId"].lower()
        # A mod ABSORBED into a member's code (no folder of its own left, e.g. mandrake.rut.plantgrowth, fused into the
        # ExplosiveGrowth engine by PLANT_GROWTH_MERGE_NEVER_MEANT_APART): its packageId is retired the same way.
        for pid in [_about_text(src_root, e, "packageId") for e in composed_entries(m)] + list(m.get("absorbed", ())):
            pid = (pid or "").strip().lower()
            if pid and pid != target:
                out[pid] = target
    return out


def rewrite_mayrequire(text, mapping):
    """-> (new text, [(attr, folded id)] hits). Comma lists are rewritten per
    member and de-duplicated; everything else is preserved byte for byte."""
    hits = []

    def sub(mo):
        parts = [x.strip() for x in mo.group(3).split(",")]
        out, changed = [], False
        for x in parts:
            t = mapping.get(x.lower())
            if t:
                hits.append((mo.group(1).split("=")[0].strip(), x))
                changed = True
                x = t
            if x not in out:
                out.append(x)
        if not changed:
            return mo.group(0)
        return mo.group(1) + '"' + ",".join(out) + '"'
    return _MR_RE.sub(sub, text), hits


# PatchOperationFindMod names a mod by its display NAME, which compose never rewrites either
# (FINDMOD_GUARDS_REPAIR_GHOSTS_BY_NAME_TOO): FindMod matches on the About.xml <name> of an ACTIVE mod.
_MODS_RE = re.compile(r'(<mods>)(.*?)(</mods>)', re.S | re.I)
_LI_RE = re.compile(r'(<li>)([^<]*)(</li>)', re.I)


def folded_names(src_root, also=None):
    """-> {folded mod display name (lower): composed mod display name}."""
    out = {}
    for m in joined_manifests(src_root, also):
        target = (m["about"].get("name") or "").strip()
        for e in composed_entries(m):
            nm = _about_text(src_root, e, "name")
            if nm and target and nm.lower() != target.lower():
                out[nm.lower()] = target
    return out


def rewrite_findmod(text, names):
    """-> (new text, [folded name] hits): <li>NAME</li> inside <mods>...</mods> (PatchOperationFindMod)
    renamed to the composed mod's name, de-duplicated within the block; all else byte for byte."""
    hits = []

    def block(mo):
        lis = _LI_RE.findall(mo.group(2))
        if not any(x[1].strip().lower() in names for x in lis):
            return mo.group(0)
        seen = set()

        def li(lm):
            n = lm.group(2).strip()
            t = names.get(n.lower())
            if t:
                hits.append(n)
                n = t
            if n.lower() in seen:
                return ""
            seen.add(n.lower())
            return lm.group(1) + n + lm.group(3)
        return mo.group(1) + _LI_RE.sub(li, mo.group(2)) + mo.group(3)
    return _MODS_RE.sub(block, text), hits


def scan_ghost_findmods(src_root, names=None):
    """Lint: every FindMod <li> in src/ naming a folded mod -> [(relpath, line, folded name)]."""
    names = folded_names(src_root) if names is None else names
    found = []
    if not names:
        return found
    for dp, dn, fn in os.walk(src_root):
        dn[:] = [d for d in dn if d not in (".git", "Source", "obj", "bin", "About")]
        for f in fn:
            if not f.lower().endswith(".xml"):
                continue
            p = os.path.join(dp, f)
            try:
                with open(p, "rb") as fh:
                    txt = fh.read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if "<mods>" not in txt.lower():
                continue
            for mo in _MODS_RE.finditer(txt):
                for lm in _LI_RE.finditer(mo.group(2)):
                    n = lm.group(2).strip()
                    if n.lower() in names:
                        line = txt.count("\n", 0, mo.start(2) + lm.start()) + 1
                        found.append((os.path.relpath(p, src_root), line, n))
    return found


def scan_ghost_guards(src_root, mapping=None):
    """Lint: every MayRequire* in src/ that names a folded id ->
    [(relative path, line, attr, folded id, ghost)]. ghost is True when no member
    of the attribute is satisfiable without rewriting (a prose About.xml mention
    is skipped; a list that already also names the composed id is not a ghost)."""
    mapping = folded_ids(src_root) if mapping is None else mapping
    found = []
    if not mapping:
        return found
    for dp, dn, fn in os.walk(src_root):
        dn[:] = [d for d in dn if d not in (".git", "Source", "obj", "bin", "About")]
        for f in fn:
            if not f.lower().endswith(".xml"):
                continue
            p = os.path.join(dp, f)
            try:
                with open(p, "rb") as fh:
                    txt = fh.read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if "MayRequire" not in txt:
                continue
            for i, line in enumerate(txt.splitlines(), 1):
                for a, x in rewrite_mayrequire(line, mapping)[1]:
                    ids = [y.strip().lower() for mo in _MR_RE.finditer(line)
                           for y in mo.group(3).split(",")]
                    ghost = all(y in mapping for y in ids)
                    found.append((os.path.relpath(p, src_root), i, a, x, ghost))
    return found


def stage_rewritten(src_dir, mapping, log=print, names=None):
    """-> staged dir (links, or copies when Windows denies symlink privilege), or
    None when nothing in src_dir needs rewriting. Caller removes the dir."""
    bad = {}
    for dp, dn, fn in os.walk(src_dir):
        for f in fn:
            if not f.lower().endswith(".xml"):
                continue
            p = os.path.join(dp, f)
            try:
                with open(p, "rb") as fh:
                    txt = fh.read().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            new, nh = txt, 0
            if "MayRequire" in new:
                new, hits = rewrite_mayrequire(new, mapping)
                nh += len(hits)
            if names and "<mods>" in new.lower():
                new, hits = rewrite_findmod(new, names)
                nh += len(hits)
            if nh:
                bad[p] = (new, nh)
    if not bad:
        return None
    tmp = tempfile.mkdtemp(prefix="mrfix_", dir=scratch_dir())
    root = os.path.join(tmp, os.path.basename(os.path.normpath(src_dir)))
    try:
        for dp, dn, fn in os.walk(src_dir):
            rel = os.path.relpath(dp, src_dir)
            os.makedirs(os.path.join(root, rel), exist_ok=True)
            for f in fn:
                s, t = os.path.join(dp, f), os.path.join(root, rel, f)
                if s in bad:
                    with open(t, "wb") as fh:
                        fh.write(bad[s][0].encode("utf-8"))
                    shutil.copystat(s, t)
                else:
                    try:
                        os.symlink(s, t)
                    except OSError as ex:
                        if getattr(ex, "winerror", None) != 1314:
                            raise
                        shutil.copy2(s, t)
    except BaseException:
        # the caller only learns the dir on success: a failed farm (a symlink refused on native Windows without the
        # privilege, a source vanishing mid-walk) must not strand it
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    log("  MayRequire: rewrote %d folded-id/name guard(s) in %d file(s) of %s (deployed copy only)"
        % (sum(n for _, n in bad.values()), len(bad), os.path.basename(src_dir)))
    return root


def dest_rel(e):
    if e.get("dest"):
        return e["dest"]
    if e.get("group") == "engine":
        return "Biomes/_Kits/%s" % e["key"]
    return "Biomes/%s" % e["key"]


# ---------------------------------------------------------- a part's load folders
_IF = ("IfModActive", "IfModActiveAll", "IfModNotActive")
_VER_RE = re.compile(r"^\d+\.\d+$")


def _num(v):
    return tuple(int(x) for x in v.split("."))


def part_roots(sdir, rels, version):
    """The load folders of one part for one game version, as the game finds them when the part ships alone
    (ModContentPack.InitLoadFolders, 1.7), lowest priority first -> [(folder, "" for the part's root; {condition: ids})]."""
    lf = os.path.join(sdir, "LoadFolders.xml")
    lists = {}
    if os.path.isfile(lf):
        try:
            for v in ET.parse(lf).getroot():
                if not isinstance(v.tag, str):
                    continue
                k = v.tag.lower()
                rows = lists.setdefault(k[1:] if k.startswith("v") else k, [])
                for li in v:
                    if not isinstance(li.tag, str):
                        continue
                    odd = sorted(set(li.attrib) - set(_IF))
                    if odd:
                        raise ComposeError("%s: LoadFolders.xml has a rule this tool does not know (%s) on %r: it would "
                                           "be lost" % (os.path.basename(sdir), ", ".join(odd), li.text))
                    rows.append(((li.text or "").strip().replace("\\", "/").strip("/"),
                                 {a: li.attrib[a] for a in _IF if a in li.attrib}))
        except ET.ParseError as ex:
            raise ComposeError("%s: LoadFolders.xml does not parse: %s" % (os.path.basename(sdir), ex))
        older = sorted((k for k in lists if _VER_RE.match(k) and _num(k) <= _num(version)), key=_num)
        pick = version if lists.get(version) else older[-1] if older else "default" if "default" in lists else None
        if pick and not lists[pick]:      # ModContentPack.InitLoadFolders takes the empty entry and stops looking
            raise ComposeError("%s: LoadFolders.xml has an empty <%s> entry, so the game loads nothing of this part on %s. "
                               "REPAIR: delete the entry, or write its folders"
                               % (os.path.basename(sdir), pick if pick == "default" else "v" + pick, version))
        if pick:
            return lists[pick]
    tops = {r.split(os.sep)[0] for r in rels if os.sep in r}
    vers = sorted((t for t in tops if _VER_RE.match(t)), key=_num)
    best = [t for t in vers if _num(t) <= _num(version)][-1:] or vers[:1]
    return [("", {})] + [(d, {}) for d in ["Common"] if d in tops] + [(d, {}) for d in best]


def live_roots(sdir, rels, version, fmap, tid, key, log=None):
    """part_roots() inside the joined mod `tid`: a condition that names a joined part names the joined mod, a stand-in for a
    joined part (IfModNotActive) is left out, and so is a folder that the part does not ship. Each one left out is logged."""
    out = []
    for sub, cond in part_roots(sdir, rels, version):
        cond = {a: ",".join(dict.fromkeys(fmap.get(x.strip().lower(), x.strip()) for x in ids.split(","))) for a, ids in cond.items()}
        gone = tid in cond.get("IfModNotActive", "").lower().split(",")
        shipped = not sub or any(r.replace(os.sep, "/").lower().startswith(sub.lower() + "/") for r in rels)
        if gone or not shipped:
            if log:
                log("  compose  %-20s load folder %s left out: %s" % (key, sub or "/", "it loads only without a part that is "
                                                                     "joined here" if gone else "the part ships no file in it"))
            continue
        out.append((sub, cond))
    return out


def _content(rels, sub, subs):
    """{path relative to load folder `sub`: rel}, without what lies in another load folder of the part."""
    out, pre = {}, sub + "/" if sub else ""
    for r in rels:
        n = r.replace(os.sep, "/")
        if n.startswith(pre) and not any(o != sub and o.startswith(pre) and n.startswith(o + "/") for o in subs):
            if "/" in n[len(pre):]:          # a load root's top-level files (LICENSE) are never read as content
                out[n[len(pre):]] = r
    return out


_MOD_CLASS = re.compile(r"class\s+(\w+)\s*:\s*(?:Verse\.)?Mod\b")


def _settings_classes(sdir):
    out = set()
    for dp, dns, fns in os.walk(os.path.join(sdir, "Source")):
        dns[:] = [d for d in dns if d not in ("obj", "bin")]
        for fn in fns:
            if fn.endswith(".cs"):
                with open(os.path.join(dp, fn), encoding="utf-8", errors="replace") as fh:
                    out.update(_MOD_CLASS.findall(fh.read()))
    return out


def _find_collisions(plan, versions, fmap, tid, read=None):
    """plan: [(key, source folder, rels)] -> [text]: a path, a def, a parent Name or a settings class that two parts ship."""
    from deploy_def_guard import def_type
    paths, defs, classes, parsed = {}, {}, {}, {}
    for key, sdir, rels in plan:
        for c in _settings_classes(sdir):
            classes.setdefault(c, set()).add(key)
        for v in versions:
            declared = {s for s, _ in part_roots(sdir, rels, v)} | {
                t for t in (r.split(os.sep)[0] for r in rels if os.sep in r) if _VER_RE.match(t) or t == "Common"}
            for sub, _ in live_roots(sdir, rels, v, fmap, tid, key):
                for path, rel in _content(rels, sub, declared).items():
                    paths.setdefault(path, set()).add(key)
                    if not (path.startswith("Defs/") and path.lower().endswith(".xml")):
                        continue
                    f = os.path.join(sdir, rel)
                    if f not in parsed:
                        try:
                            parsed[f] = [el for el in ET.parse(f).getroot() if isinstance(el.tag, str)]
                        except (ET.ParseError, OSError):
                            parsed[f] = []          # copy() refuses a malformed file later, by name
                    for el in parsed[f]:
                        dn = (el.findtext("defName") or "").strip()
                        if dn and (el.get("Abstract") or "").lower() != "true":
                            defs.setdefault("%s %s" % (def_type(el.tag), dn), {}).setdefault(key, rel)
                        if el.get("Name"):
                            defs.setdefault('parent Name="%s"' % el.get("Name"), {}).setdefault(key, rel)
    if read is not None:
        read.update(paths=len(paths), defs=len(defs), settings=len(classes))
    shadow = ["%s  <- %s" % (r, ", ".join(sorted(k))) for r, k in sorted(paths.items()) if len(k) > 1]
    out = []
    if shadow:
        out.append("%d relative path(s) shipped by more than one entry; RimWorld keeps "
                   "only one of each (DirectXmlLoader TryAdd), silently:\n  %s" % (len(shadow), "\n  ".join(shadow)))
    out += ["%s is defined by more than one part: %s. Keep one" % (d, ", ".join("%s (%s)" % kv for kv in sorted(k.items())))
            for d, k in sorted(defs.items()) if len(k) > 1]
    out += ["settings class %s is in more than one part (%s): the joined mod would write both to one settings file. Rename one"
            % (c, ", ".join(sorted(k))) for c, k in sorted(classes.items()) if len(k) > 1]
    return out


def collisions(src_root, m, read=None):
    """What would refuse the join of manifest m, read from the working tree and, for the media a slim clone does not
    hold, from git's list of files. Builds and copies nothing. `read` (a dict) gets the counts of what was read."""
    import subprocess
    import deploy_custom_mods as D
    versions, tid, plan, out = m["about"]["supportedVersions"], m["about"]["packageId"].lower(), [], []
    for e in composed_entries(m):
        sdir = entry_dir(src_root, e)
        rels = set(D.tree(sdir))
        ls = subprocess.run(["git", "-C", sdir, "ls-files", "-z", "--", "."], capture_output=True, text=True, encoding="utf-8",
                            timeout=600)    # danger: git waiting for ever on a dead mount; a normal read is under 1 s
        if ls.returncode == 0:
            rels |= {r for r in (x.replace("/", os.sep) for x in ls.stdout.split("\0") if x) if D.shippable(r)}
        elif "not a git repository" not in ls.stderr:
            out.append("%s: COULD NOT LOOK at git's list of its files, so a media file may be missed: %s" % (e["key"], ls.stderr.strip()))
        rels = sorted(r for r in rels if r.split(os.sep)[0] != "About")
        try:
            part_roots(sdir, rels, versions[-1])
            plan.append((e["key"], sdir, rels))
        except ComposeError as ex:
            out.append(str(ex))
    return out + _find_collisions(plan, versions, _own_map(src_root, m), tid, read)


def _own_map(src_root, m):
    """{package id of a part, or absorbed: the joined mod's id} for one manifest."""
    target = m["about"]["packageId"].lower()
    ids = [_about_text(src_root, e, "packageId") for e in composed_entries(m)] + list(m.get("absorbed", ()))
    return {(p or "").strip().lower(): target for p in ids if (p or "").strip().lower() not in ("", target)}


# ------------------------------------------------------------------ About.xml
_LIST_FIELDS = ("modDependencies", "loadAfter", "loadBefore", "incompatibleWith",
                "forceLoadAfter", "forceLoadBefore")


def _li_id(field, li):
    if field == "modDependencies":
        return (li.findtext("packageId") or "").strip().lower()
    return (li.text or "").strip().lower()


def union_about(abouts, drop_ids, m, elsewhere=None):
    """abouts: [(key, About root)]. elsewhere: {package id of a part of ANOTHER joined mod: (that mod's id, its name)}: a
    need for the part becomes a need for that mod. Returns (xml root, provenance dict)."""
    elsewhere = elsewhere or {}
    a = m["about"]
    root = ET.Element("ModMetaData")
    ET.SubElement(root, "name").text = a["name"]
    ET.SubElement(root, "packageId").text = a["packageId"]
    ET.SubElement(root, "author").text = a["author"]
    sv = ET.SubElement(root, "supportedVersions")
    for v in a["supportedVersions"]:
        ET.SubElement(sv, "li").text = v
    prov = {}
    for field in _LIST_FIELDS:
        seen, items = set(), []
        for key, ab in abouts:
            node = ab.find(field)
            if node is None:
                continue
            for li in node.findall("li"):
                pid = _li_id(field, li)
                if pid in elsewhere:
                    pid, nm = elsewhere[pid]
                    li = ET.Element("li")
                    if field == "modDependencies":
                        ET.SubElement(li, "packageId").text = pid
                        ET.SubElement(li, "displayName").text = nm
                    else:
                        li.text = pid
                if not pid or pid in drop_ids:
                    continue
                prov.setdefault((field, pid), []).append(key)
                if pid in seen:
                    continue
                seen.add(pid)
                items.append(li)
        if items:
            out = ET.SubElement(root, field)
            for li in items:
                out.append(li)
    ET.SubElement(root, "description").text = a["description"]
    return root, prov


def _write_xml(root, path):
    ET.indent(root, space="  ")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def biome_defnames(src_dir):
    """Concrete BiomeDef defNames under an entry's Defs/ (never Abstract)."""
    out = []
    defs = os.path.join(src_dir, "Defs")
    for dp, _, fns in os.walk(defs):
        for fn in sorted(fns):
            if not fn.lower().endswith(".xml"):
                continue
            try:
                r = ET.parse(os.path.join(dp, fn)).getroot()
            except ET.ParseError:
                continue            # wellformed() refuses it later, loudly
            for el in r:
                if el.tag != "BiomeDef":
                    continue
                if (el.get("Abstract") or "").lower() == "true":
                    continue
                dn = (el.findtext("defName") or "").strip()
                if dn:
                    out.append(dn)
    return sorted(set(out))


# ----------------------------------------------------------------------- build
def joining(src_root, group):
    """-> the join list of `group`, with at least one entry; else ComposeError with each part's reason."""
    if group == "biomes":
        m = load_manifest(src_root)
        if not m:
            raise ComposeError("no manifest at %s" % manifest_path(src_root))
    else:
        import big_mods
        try:
            m = big_mods.manifest(src_root, group)
        except big_mods.ListError as ex:
            raise ComposeError(str(ex))
    if not composed_entries(m):
        raise ComposeError("compose_wave %s selects no entries" % m.get("compose_wave") if group == "biomes" else
                           "no part of %s can join yet:\n  %s" % (group, "\n  ".join("%s: %s" % x for x in m["left_out"])))
    return m


def ship_world_looks(src_root, shell, dest):
    """The looks of the world map (design/specs/2026-12-29-world-map-look/boundary.md) -> (number of files,
    [(source path below its tier folder, path below dest)] of each file that is copied, so build() can carry a hold on it).
    The pictures leave Textures/ on the way: the game takes in every file of a Textures/ folder at start, and only the chosen look may be loaded.
    The landform sheets are named in one JSON file of the art; the mod reads the same facts as landforms.xml."""
    cfg = shell["world_looks"]
    home = os.path.join(src_root, TIER_DIR, shell["source"])
    table, pics = os.path.join(home, cfg["table"]), os.path.join(home, cfg["pictures"])
    sheets = os.path.join(os.path.dirname(os.path.abspath(src_root)), cfg["landforms"])
    for p in (table, sheets):
        if not os.path.isfile(p):
            raise ComposeError("the looks of the world map: no file %s" % p)
    os.makedirs(dest)
    tier = os.path.join(src_root, TIER_DIR)
    copied = []

    def copy(source, rel):
        t = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(source, t)
        copied.append((os.path.relpath(source, tier).replace(os.sep, "/"), rel.replace(os.sep, "/")))

    copy(table, "looks.xml")
    _write_xml(landforms_xml(sheets), os.path.join(dest, "landforms.xml"))
    want = {k.get("key") for k in ET.parse(table).getroot().findall("look")}
    have = sorted(os.listdir(pics)) if os.path.isdir(pics) else []
    for look in have:
        if look not in want:
            raise ComposeError("the looks of the world map: %s has pictures and no <look> in %s" % (look, cfg["table"]))
        for dp, _, fn in os.walk(os.path.join(pics, look)):
            for f in sorted(fn):
                if not f.endswith(".dds"):
                    continue
                copy(os.path.join(dp, f), os.path.join(look, os.path.relpath(os.path.join(dp, f), os.path.join(pics, look))))
    return len(copied) + 1, copied          # + 1: landforms.xml is written, not copied


WORLD_NAMES_FILES = ("names.xml", "letters.xml", "letters.dds", "LETTERS_LICENCE.txt")


def ship_world_names(src_root, shell, dest):
    """The names of lands and seas of the world map (design/specs/2026-12-31-world-region-names/boundary.md) -> number of files:
    the names with their lines, the sheet of letters with its measures, and the licence of the typeface."""
    home = os.path.join(src_root, TIER_DIR, shell["source"], shell["world_names"])
    want = WORLD_NAMES_FILES
    for f in want:
        if not os.path.isfile(os.path.join(home, f)):
            raise ComposeError("the names of the world map: no file %s" % os.path.join(home, f))
    os.makedirs(dest)
    for f in want:
        shutil.copy2(os.path.join(home, f), os.path.join(dest, f))
    return len(want)


def landforms_xml(path):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    root = ET.Element("landforms", {"grid": str(d["grid"])})
    for name, cells in sorted(d["landmarks"].items()):
        for c in cells:
            if c["sheet"] not in d["sheets"] or not 0 <= c["cell"] < d["grid"] ** 2:
                raise ComposeError("%s: %s has a cell that no sheet holds: %s" % (os.path.basename(path), name, c))
            ET.SubElement(root, "form", {"landmark": name, "sheet": c["sheet"], "cell": str(c["cell"]),
                                         "own": str(bool(c["keeps_own_colour"])).lower(), "coast": str(bool(c["coast"])).lower(), "land": str(bool(c["made_of_land"])).lower()})
    return root


def build(src_root, tree_fn, holds, log=print, group="biomes"):
    """Compose the big mod `group` into a fresh temp dir. Outside the biomes only the parts that have passed the
    owner's walk join; each other part is named with its reason.

    tree_fn: deploy_custom_mods.tree (shippable-file walk — reused, so the
             composed tree ships exactly what a standalone deploy would).
    holds:   deploy_custom_mods.load_holds() entries; a hold on a SOURCE path
             ("TheSump/Defs/x.xml") is translated to the composed path
             ("RimMandrake.Biomes/Biomes/TheSump/Defs/x.xml") and returned, so
             the existing split_held() keeps honouring it.

    -> (target name, composed folder, extra holds). The composed folder sits
    alone inside a fresh temp dir; the caller deletes its PARENT.
    """
    m = joining(src_root, group)
    for nm, why in m.get("left_out", ()):
        log("  compose  %-20s stays out: %s" % (nm, why))
    target = m["target"]
    entries = composed_entries(m)
    versions = m["about"]["supportedVersions"]

    # --- read every composed entry, and refuse before copying anything
    abouts, drop_ids, plan = [], {m["about"]["packageId"].lower()}, []
    for e in entries:
        sdir = entry_dir(src_root, e)
        about = os.path.join(sdir, "About", "About.xml")
        if not os.path.isfile(about):
            raise ComposeError("%s: no About/About.xml at %s" % (e["key"], sdir))
        try:
            ab = ET.parse(about).getroot()
        except ET.ParseError as ex:     # deploy_custom_mods catches ComposeError only: refuse, never a traceback
            raise ComposeError("%s: About/About.xml does not parse: %s" % (e["key"], ex))
        pid = (ab.findtext("packageId") or "").strip().lower()
        if not pid:
            raise ComposeError("%s: About.xml has no packageId" % e["key"])
        drop_ids.add(pid)
        abouts.append((e["key"], ab))
        rels = sorted(r for r in tree_fn(sdir)
                      if r.split(os.sep)[0] != "About")
        plan.append((e, sdir, pid, rels))

    # A mod ABSORBED into a member (manifest "absorbed", see folded_ids) is retired exactly like a folded one: a
    # member's MayRequire naming it is rewritten and a member's About list naming it dropped.
    retired = drop_ids | {(p or "").strip().lower() for p in m.get("absorbed", ())} - {""}

    tid = m["about"]["packageId"].lower()
    own = {p: tid for p in retired if p != tid}
    lost = _find_collisions([(e["key"], sdir, rels) for e, sdir, _, rels in plan], versions, own, tid)
    if lost:
        raise ComposeError("\n".join(lost))

    shell = m.get("shell") or {"source": "", "assemblies": []}
    shell_dir = os.path.join(src_root, TIER_DIR, shell["source"], "Assemblies")
    shell_files = []
    for dll in shell["assemblies"]:
        p = os.path.join(shell_dir, dll)
        if not os.path.isfile(p):
            raise ComposeError("settings-shell assembly not built: %s — build "
                               "src/RimMandrake/%s/Source first"
                               % (p, shell["source"]))
        shell_files.append(p)
        if os.path.isfile(p + ".srchash"):
            shell_files.append(p + ".srchash")

    # --- write
    tmp = tempfile.mkdtemp(prefix="compose_%s_" % target, dir=scratch_dir())
    try:
        out = os.path.join(tmp, target)
        os.makedirs(out)
        extra_holds = []

        def carry_hold(source, built):
            """A hold on the source path `source` holds `built`, a path below the target folder."""
            for h in holds:
                if fnmatch.fnmatch(source, h["pattern"]):
                    h["hits"] += 1
                    extra_holds.append({
                        "pattern": "%s/%s" % (target, built),
                        "reason": "%s (hold DEPLOY_HOLD.txt:%d on %s)" % (h["reason"], h["lineno"], source),
                        "lineno": h["lineno"], "hits": 0})
                    break

        # a guard on a part of ANOTHER joined mod is the same ghost: it names that mod's id
        others = {p: t for p, t in folded_ids(src_root).items() if p not in own and t != tid}
        fmap = dict(others, **own)
        nfix = 0
        tname = (m["about"].get("name") or "").strip()
        nmap = {n: t for n, t in folded_names(src_root).items() if t != tname}
        for e, sdir, pid, rels in plan:
            try:
                nm = (ET.parse(os.path.join(sdir, "About", "About.xml")).getroot().findtext("name") or "").strip()
            except (OSError, ET.ParseError):
                nm = ""
            if nm and tname and nm.lower() != tname.lower():
                nmap[nm.lower()] = tname
        for e, sdir, pid, rels in plan:
            d = dest_rel(e)
            for r in rels:
                t = os.path.join(out, d, r)
                os.makedirs(os.path.dirname(t), exist_ok=True)
                shutil.copy2(os.path.join(sdir, r), t)
                if r.lower().endswith(".xml"):
                    try:
                        with open(t, "rb") as fh:
                            txt = fh.read().decode("utf-8")
                    except UnicodeDecodeError:
                        txt = ""
                    new, nh = txt, 0
                    if "MayRequire" in new:
                        new, hits = rewrite_mayrequire(new, fmap)
                        nh += len(hits)
                    if nmap and "<mods>" in new.lower():
                        new, hits = rewrite_findmod(new, nmap)
                        nh += len(hits)
                    if nh:
                        nfix += nh
                        with open(t, "wb") as fh:
                            fh.write(new.encode("utf-8"))
                carry_hold("%s/%s" % (e["source"], r.replace(os.sep, "/")), "%s/%s" % (d, r.replace(os.sep, "/")))
            log("  compose  %-20s %-34s %4d file(s) -> %s" % (e["key"], pid, len(rels), d))
        if m.get("shell"):
            os.makedirs(os.path.join(out, "Assemblies"))
            for p in shell_files:
                shutil.copy2(p, os.path.join(out, "Assemblies", os.path.basename(p)))
            log("  compose  %-20s %-34s %4d file(s) -> Assemblies/"
                % ("(settings shell)", shell["source"], len(shell_files)))
            if shell.get("world_looks"):
                n, looks = ship_world_looks(src_root, shell, os.path.join(out, "WorldLooks"))
                for source, shipped in looks:
                    carry_hold(source, "WorldLooks/" + shipped)
                log("  compose  %-20s %-34s %4d file(s) -> WorldLooks/" % ("(world map looks)", shell["source"], n))
            if shell.get("world_names"):
                n = ship_world_names(src_root, shell, os.path.join(out, "WorldNames"))
                log("  compose  %-20s %-34s %4d file(s) -> WorldNames/" % ("(world map names)", shell["source"], n))

        names = {x["about"]["packageId"].lower(): x["about"]["name"] for x in joined_manifests(src_root)} if others else {}
        about_root, prov = union_about(abouts, retired, m, {p: (t, names[t]) for p, t in others.items()})
        _write_xml(about_root, os.path.join(out, "About", "About.xml"))

        lf = ET.Element("loadFolders")
        nroots = 0
        for ver in versions:
            v = ET.SubElement(lf, "v" + ver)
            ET.SubElement(v, "li").text = "/"
            for e, sdir, _, rels in plan:
                for sub, cond in live_roots(sdir, rels, ver, fmap, tid, e["key"], log if ver == versions[-1] else None):
                    ET.SubElement(v, "li", cond).text = dest_rel(e) + ("/" + sub if sub else "")
            nroots = len(v) - 1
        _write_xml(lf, os.path.join(out, "LoadFolders.xml"))

        ro = ET.Element("BaroqueBiomesRoster")
        ro.set("compose_wave", str(m.get("compose_wave", 0)))
        for e, sdir, pid, _ in plan:
            n = ET.SubElement(ro, "entry", {
                "key": e["key"], "label": e["label"], "group": e.get("group", "biome"),
                "sourcePackageId": pid})
            ET.SubElement(n, "blurb").text = e.get("blurb", "")
            for dn in biome_defnames(sdir):
                ET.SubElement(n, "biomeDef").text = dn
        if m.get("shell"):                  # only the biomes' shared settings screen reads it
            _write_xml(ro, os.path.join(out, "Biomes.roster.xml"))

        deps = [pid for (f, pid) in prov if f == "modDependencies"]
        log("  compose  About.xml: %d hard dependencies (%s); %d folded packageId(s) "
            "dropped from every list" % (len(deps), ", ".join(sorted(deps)),
                                         len(drop_ids) - 1))
        if nfix:
            log("  compose  MayRequire: rewrote %d folded-id guard(s) to %s"
                % (nfix, m["about"]["packageId"]))
        log("  compose  LoadFolders.xml: / + %d root(s), manifest order, for %s\n" % (nroots, " and ".join(versions)))
        return target, out, extra_holds
    except BaseException:
        # a refused/failed compose must not strand a ~470 MB tree (BIOMESCOMPOSE_FIX_TEMPDIR_LEAK); on
        # success the caller owns the dir and deletes it
        shutil.rmtree(tmp, ignore_errors=True)
        raise
