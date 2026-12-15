#!/usr/bin/env python3
"""Selftest for build_match.py: an in-game verdict counts only on the build he walks (owner, 2026-11-17, approving the
Stage 6 -> Stage 7 change; RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO).

  python3 selftest_build_match.py              every check; exit 0 only when all hold
  python3 selftest_build_match.py --mutant M   the same checks with guard M broken: must exit 1
  python3 selftest_build_match.py --mutants    run every mutant; exit 0 only if each one is caught

Offline: temp folders stand in for the deployed mod, ModsConfig.xml, Version.txt and the savegame. Never reads the live
game. The range it reads, per row: the mod hash same or different, the game build same or different, the list kind
(full or minimal) against its reference (his walk's list, or the tier's list), the list equal, short, reordered or
differing only in case or the `_steam` suffix, a field missing, a tier unresolved, the walk itself unreadable.
"""
import errno
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_match as B     # noqa: E402

FAILS = []
CASES = [0]


def check(ok, what):
    CASES[0] += 1
    print("%s  %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def write(p, text, mode="w"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode) as f:
        f.write(text)


ABOUT = "<?xml version=\"1.0\"?>\n<ModMetaData>\n  <packageId>%s</packageId>\n  <modDependencies><li>" \
        "<packageId>brrainz.harmony</packageId></li></modDependencies>\n</ModMetaData>\n"


def io_checks(tmp):
    # ---- deployed_hash: bytes and names, never timestamps ------------------------------------------------------------
    d = os.path.join(tmp, "Mods", "DeployedName")
    write(os.path.join(d, "About", "About.xml"), ABOUT % "mandrake.rm.testmod")
    write(os.path.join(d, "Defs", "a.xml"), "<Defs/>")
    write(os.path.join(d, "Textures", "t.png"), b"\x89PNG\x00\x01", "wb")
    h1 = B.deployed_hash(d)
    check(bool(h1) and h1.startswith("sha256:"), "a deployed folder hashes to sha256:<hex> (%s)" % (h1 or "")[:20])
    os.utime(os.path.join(d, "Defs", "a.xml"), (1, 1))
    check(B.deployed_hash(d) == h1, "a touched file with the same bytes keeps the hash (bytes decide, not times)")
    write(os.path.join(d, "Defs", "a.xml"), "<Defs> </Defs>")
    h2 = B.deployed_hash(d)
    check(h2 != h1, "one changed byte in one file changes the hash")
    write(os.path.join(d, "Defs", "a.xml"), "<Defs/>")
    check(B.deployed_hash(d) == h1, "the bytes put back give the first hash again")
    os.rename(os.path.join(d, "Defs", "a.xml"), os.path.join(d, "Defs", "b.xml"))
    check(B.deployed_hash(d) != h1, "a renamed file changes the hash (the path is hashed)")
    os.rename(os.path.join(d, "Defs", "b.xml"), os.path.join(d, "Defs", "a.xml"))
    check(B.deployed_hash(os.path.join(tmp, "Mods", "Nothing")) is None, "no folder hashes to None, never a value")
    cache = os.path.join(tmp, "cache")
    check(B.deployed_hash(d, cache_dir=cache) == h1 and B.deployed_hash(d, cache_dir=cache) == h1,
          "the stat-keyed cache returns the same hash, first read and second")
    unwritable = os.path.join(tmp, "cache_is_a_file")          # fifth GPT review: a cache that cannot be written
    write(unwritable, "x")
    check(B.deployed_hash(d, cache_dir=unwritable) == h1,
          "a cache that cannot be written leaves a readable folder's hash as it is, never None")
    write(os.path.join(d, "Defs", "a.xml"), "<Defs>!</Defs>")
    check(B.deployed_hash(d, cache_dir=cache) not in (None, h1), "the cache misses when a file's bytes change")
    write(os.path.join(d, "Defs", "a.xml"), "<Defs/>")
    # GPT review 2026-11-17 (D:\ClaudeWork\rimmandrake\conductor\bm_gpt_review.md): the cache must not hide a rewrite
    # whose size and mtime were kept, nor lend one folder's hash to another.
    a = os.path.join(d, "Defs", "a.xml")
    B.deployed_hash(d, cache_dir=cache)
    st = os.stat(a)
    write(a, "<Defz/>")                                                     # same size, other bytes
    os.utime(a, ns=(st.st_atime_ns, st.st_mtime_ns))                        # its mtime put back
    check(B.deployed_hash(d, cache_dir=cache) == B.deployed_hash(d) != h1,
          "a same-size rewrite with its mtime put back misses the cache (the key holds the change time)")
    write(a, "<Defs/>")
    twin_a, twin_b = os.path.join(tmp, "TwinA"), os.path.join(tmp, "TwinB")
    write(os.path.join(twin_a, "x"), "A")
    write(os.path.join(twin_b, "x"), "B")
    os.utime(os.path.join(twin_a, "x"), ns=(1, 10 ** 18))
    os.utime(os.path.join(twin_b, "x"), ns=(1, 10 ** 18))
    ha = B.deployed_hash(twin_a, cache_dir=cache)
    check(B.deployed_hash(twin_b, cache_dir=cache) == B.deployed_hash(twin_b) != ha,
          "two folders whose files share names, sizes and mtimes do not share a cache entry")
    ext = os.path.join(tmp, "External")
    write(os.path.join(ext, "e.xml"), "<Defs/>")
    lk = os.path.join(tmp, "Linked")
    write(os.path.join(lk, "About", "About.xml"), "x")
    os.symlink(ext, os.path.join(lk, "Defs"))
    os.symlink(lk, os.path.join(ext, "loop"))                                # a cycle must not hang the walk
    hl = B.deployed_hash(lk)
    write(os.path.join(ext, "e.xml"), "<Defs> </Defs>")
    check(hl and B.deployed_hash(lk) not in (None, hl),
          "a linked directory's files are hashed (the game follows the link), and a cycle ends: %s" % (hl or "")[:20])
    if os.geteuid() != 0:
        locked = os.path.join(d, "Locked")
        write(os.path.join(locked, "l.xml"), "<Defs/>")
        os.chmod(locked, 0)
        try:
            got = B.deployed_hash(d)
        finally:
            os.chmod(locked, 0o755)
        check(got is None, "a folder with an unreadable subfolder hashes to None, never to the readable part: %s" % got)
        shutil.rmtree(locked)
    else:
        check(True, "unreadable subfolder: running as root, not testable here")
    # second GPT review (D:\ClaudeWork\rimmandrake\conductor\bm_gpt_review2.md): two links to one directory are two
    # paths the game loads; dropping either must change the hash (only a cycle is cut, never an alias)
    alias = os.path.join(tmp, "Alias")
    write(os.path.join(alias, "About", "About.xml"), "x")
    os.symlink(ext, os.path.join(alias, "a"))
    os.symlink(ext, os.path.join(alias, "b"))
    hb = B.deployed_hash(alias)
    seen_a = sorted({r.split("/")[0] for r, _ in B._files(alias)})
    os.unlink(os.path.join(alias, "b"))
    check(hb and seen_a == ["About", "a", "b"] and B.deployed_hash(alias) not in (None, hb),
          "two links to one directory are both hashed, and removing one changes the hash: %s" % seen_a)
    # third GPT review (D:\ClaudeWork\rimmandrake\conductor\bm_gpt_review3.md)
    nl_a = os.path.join(tmp, "Nl", "mod")
    nl_b = nl_a + "\n0"
    write(os.path.join(nl_a, "0\n!"), "bytes")
    os.makedirs(nl_b)
    os.link(os.path.join(nl_a, "0\n!"), os.path.join(nl_b, "!"))            # one inode: every stat field the same
    B.deployed_hash(nl_a, cache_dir=cache)
    got_b, true_b = B.deployed_hash(nl_b, cache_dir=cache), B.deployed_hash(nl_b)
    check(got_b == true_b and true_b != B.deployed_hash(nl_a),
          "a folder and file name holding newlines cannot make two folders share a cache entry: %s vs %s"
          % ((got_b or "")[:16], (true_b or "")[:16]))
    odd = os.path.join(tmp, "Odd")
    write(os.path.join(odd, "About", "About.xml"), "x")
    os.symlink("/proc/uptime", os.path.join(odd, "uptime"))              # stat says size 0, a read gives bytes
    check(B.deployed_hash(odd) is None and B.deployed_hash(odd, cache_dir=cache) is None,
          "a file whose read length is not its size (a /proc file) is not hashed: no value to cache or match")
    fifo = os.path.join(tmp, "Fifo")
    write(os.path.join(fifo, "About", "About.xml"), "x")
    os.mkfifo(os.path.join(fifo, "pipe"))
    check(B.deployed_hash(fifo) is None and B.deployed_hash(fifo, cache_dir=cache) is None,
          "a folder holding a pipe is not hashed (and the reading does not wait on it)")
    bad = os.path.join(tmp, "Undecodable")
    write(os.path.join(bad, "About", "About.xml"), "x")
    try:
        write(os.path.join(os.fsencode(bad), b"n\xff.xml").decode("utf-8", "surrogateescape"), "y")
        hu = B.deployed_hash(bad, cache_dir=cache)
        hu2 = B.deployed_hash(bad)
    except OSError as e:
        if e.errno != errno.EILSEQ:
            raise
        # APFS refuses non-UTF-8 on disk; exercise _hash_files directly on a surrogate-escaped relative name
        fake_files = [("About/About.xml", os.path.join(bad, "About", "About.xml")),
                      (b"n\xff.xml".decode("utf-8", "surrogateescape"), os.path.join(bad, "About", "About.xml"))]
        hu = B._hash_files(bad, fake_files, cache)
        hu2 = B._hash_files(bad, fake_files, None)
    check(bool(hu) and hu == hu2, "a file name that is not UTF-8 hashes, cached and not: %s"
          % (hu or "")[:20])
    # a link back to an ancestor under another spelling (drvfs folds case; realpath does not) is still a cycle
    ci_base = "/mnt/d/ClaudeWork/rimmandrake/build_match"
    if os.path.isdir(ci_base):
        ci = tempfile.mkdtemp(prefix="bm_case_", dir=ci_base)
        try:
            top = os.path.join(ci, "BmCase")
            write(os.path.join(top, "x"), "x")
            os.symlink(os.path.join(ci, "bmcase"), os.path.join(top, "self"))
            if os.path.isdir(os.path.join(ci, "bmcase")):
                seen = [r for r, _ in B._files(top)]
                check(seen == ["x"], "a link to an ancestor spelt in another case is cut as a cycle: %s" % seen)
            else:
                check(True, "case alias: %s is case-sensitive, not testable here" % ci_base)
        finally:
            shutil.rmtree(ci, ignore_errors=True)
    else:
        check(True, "case alias: no case-folding drive here (%s), not testable" % ci_base)

    # Exercise the same cycle on a case-sensitive test host: realpath can spell the reached directory
    # differently while scandir and stat still see the same inode.
    top = os.path.join(tmp, "BmCase")
    link = os.path.join(top, "self")
    write(os.path.join(top, "x"), "x")
    os.symlink(top, link)
    realpath = os.path.realpath
    with patch.object(os.path, "realpath", side_effect=lambda p: top.lower() if p == link else realpath(p)):
        seen = [r for r, _ in B._files(top)]
    check(seen == ["x"], "a differently spelt path to the same directory inode still ends the cycle: %s" % seen)

    # ---- the deployed folder is found by packageId, not by name ------------------------------------------------------
    root = os.path.join(tmp, "repo")
    write(os.path.join(root, "src", "RimMandrake", "TestMod", "About", "About.xml"), ABOUT % "Mandrake.RM.TestMod")
    check(B.mod_package_id(root, "TestMod") == "mandrake.rm.testmod",
          "the mod's packageId is its About.xml's top-level one (a dependency's packageId is not it)")
    check(B.deployed_folder(os.path.join(tmp, "Mods"), "mandrake.rm.testmod", "TestMod") == d,
          "the deployed folder is the one whose About.xml names the packageId (here DeployedName, not TestMod)")
    # a mod composed into Biomes is read from the Biomes folder even when an old standalone copy is still deployed
    root2, mods2 = os.path.join(tmp, "repo2"), os.path.join(tmp, "Mods2")
    write(os.path.join(root2, "src", "RimMandrake", "Comp", "About", "About.xml"), ABOUT % "mandrake.rm.comp")
    write(os.path.join(root2, "src", "RimMandrake", "Biomes.compose.json"), json.dumps({
        "compose_wave": 1, "entries": [{"key": "Comp", "wave": 1}], "about": {"packageId": "Mandrake.RM.Biomes"},
        "target": "RimMandrake.Biomes"}))
    write(os.path.join(mods2, "Comp", "About", "About.xml"), ABOUT % "mandrake.rm.comp")
    write(os.path.join(mods2, "RimMandrake.Biomes", "About", "About.xml"), ABOUT % "mandrake.rm.biomes")
    got2 = B._mod_folder(root2, "Comp", mods2)[1]
    check(got2 == os.path.join(mods2, "RimMandrake.Biomes"),
          "a composed mod is hashed in the Biomes folder, not in a stale standalone copy: %s" % got2)
    shutil.rmtree(os.path.join(mods2, "RimMandrake.Biomes"))
    got3 = B._mod_folder(root2, "Comp", mods2)[1]
    check(got3 is None, "a composed mod whose Biomes folder is not deployed has no folder (never the stale "
          "standalone copy): %s" % got3)
    write(os.path.join(root2, "src", "RimMandrake", "Solo", "About", "About.xml"), ABOUT % "mandrake.rm.solo")
    write(os.path.join(mods2, "Solo", "About", "About.xml"), ABOUT % "mandrake.rm.solo")
    check(B._mod_folder(root2, "Solo", mods2)[1] == os.path.join(mods2, "Solo"),
          "a mod the composition does not name is read from its own folder")
    # Pyrelands visit 2 (2026-11-21): a composed member's DLL stamp is deployed at Biomes/<key>/Assemblies; the shell's
    # own Assemblies holds only the shell's stamp, so reading there owed a deploy forever
    biomes = os.path.join(mods2, "RimMandrake.Biomes")
    write(os.path.join(biomes, "About", "About.xml"), ABOUT % "mandrake.rm.biomes")
    write(os.path.join(biomes, "Assemblies", "RimMandrake.Biomes.dll.srchash"), "# project: shell\n# dll: aa\n")
    write(os.path.join(root2, "src", "RimMandrake", "Comp", "Assemblies", "Comp.dll.srchash"), "# project: comp\n# dll: bb\n")
    write(os.path.join(biomes, "Biomes", "Comp", "Assemblies", "Comp.dll.srchash"), "# project: comp\n# dll: bb\n")
    walk_c = {"deployed_folder": biomes}
    check(B.walk_source(root2, "Comp", walk_c)[0] is None,
          "a composed member whose deployed stamp (Biomes/<key>/Assemblies) equals its source owes no deploy")
    # a stamp copied beside a DLL the running game had locked is no deploy (Explosive Knockback, 2026-11-24)
    write(os.path.join(root2, "src", "RimMandrake", "Comp", "Assemblies", "Comp.dll"), "new build")
    write(os.path.join(biomes, "Biomes", "Comp", "Assemblies", "Comp.dll"), "old build")
    check("Comp.dll" in (B.walk_source(root2, "Comp", walk_c)[0] or ""),
          "the source's stamp beside another build's DLL owes a deploy, named by the DLL")
    write(os.path.join(biomes, "Biomes", "Comp", "Assemblies", "Comp.dll"), "new build")
    check(B.walk_source(root2, "Comp", walk_c)[0] is None, "the source's stamp beside the source's DLL owes nothing")
    write(os.path.join(biomes, "Biomes", "Comp", "Assemblies", "Comp.dll.srchash"), "# project: comp\n# dll: cc\n")
    owed = B.walk_source(root2, "Comp", walk_c)[0]
    check(bool(owed) and "deploy" in owed, "a composed member whose deployed stamp differs owes a deploy: %r" % (owed,))
    # a composed engine (group: engine) deploys at Biomes/_Kits/<key>/Assemblies, and an entry with key != source
    # (Warscar -> Scarlands) resolves both its source folder and its Biomes/<key> folder
    write(os.path.join(root2, "src", "RimMandrake", "Biomes.compose.json"), json.dumps({
        "compose_wave": 2,
        "entries": [
            {"key": "Comp", "source": "Comp", "group": "biome", "wave": 1},
            {"key": "EngMod", "source": "EngMod", "group": "engine", "wave": 2},
            {"key": "Warscar", "source": "Scarlands", "group": "biome", "wave": 0},
        ],
        "about": {"packageId": "Mandrake.RM.Biomes"},
        "target": "RimMandrake.Biomes",
    }))
    write(os.path.join(root2, "src", "RimMandrake", "EngMod", "About", "About.xml"), ABOUT % "mandrake.rm.engmod")
    write(os.path.join(root2, "src", "RimMandrake", "EngMod", "Assemblies", "EngMod.dll.srchash"), "# dll: ee\n")
    write(os.path.join(biomes, "Biomes", "_Kits", "EngMod", "Assemblies", "EngMod.dll.srchash"), "# dll: ee\n")
    check(B.walk_source(root2, "EngMod", walk_c)[0] is None,
          "a composed engine (Biomes/_Kits/<key>/Assemblies) whose stamp matches owes no deploy: %r"
          % (B.walk_source(root2, "EngMod", walk_c)[0],))
    write(os.path.join(root2, "src", "RimMandrake", "Scarlands", "About", "About.xml"), ABOUT % "mandrake.rm.scarlands")
    write(os.path.join(root2, "src", "RimMandrake", "Scarlands", "Assemblies", "Scar.dll.srchash"), "# dll: ss\n")
    write(os.path.join(biomes, "Biomes", "Warscar", "Assemblies", "Scar.dll.srchash"), "# dll: ss\n")
    check(B.composed_into(root2, "Scarlands") == ("mandrake.rm.biomes", "RimMandrake.Biomes")
          and B.mod_package_id(root2, "Warscar") == "mandrake.rm.scarlands"
          and B.walk_source(root2, "Warscar", walk_c)[0] is None,
          "a composed entry with key != source resolves both its source folder and Biomes/<key>")
    # a mod under src/RimStarWars or src/RimUtinni resolves its packageId, deployed folder and DLL stamps
    write(os.path.join(root2, "src", "RimStarWars", "SwMod", "About", "About.xml"), ABOUT % "mandrake.rsw.swmod")
    write(os.path.join(root2, "src", "RimStarWars", "SwMod", "Assemblies", "SwMod.dll.srchash"), "# dll: new\n")
    sw_dep = os.path.join(mods2, "SwMod")
    write(os.path.join(sw_dep, "About", "About.xml"), ABOUT % "mandrake.rsw.swmod")
    write(os.path.join(sw_dep, "Assemblies", "SwMod.dll.srchash"), "# dll: old\n")
    check(B.mod_package_id(root2, "SwMod") == "mandrake.rsw.swmod"
          and B._mod_folder(root2, "SwMod", mods2)[1] == sw_dep,
          "a RimStarWars mod resolves its packageId and deployed folder")
    sw_owed = B.walk_source(root2, "SwMod", {"deployed_folder": sw_dep})[0]
    check(bool(sw_owed) and "deploy" in sw_owed,
          "a RimStarWars mod with a stale deployed .srchash owes a deploy (never 'ships no DLL'): %r" % (sw_owed,))
    check(bool(B.source_sha(B.REPO, "Cuisine")) and bool(B.source_sha(B.REPO, "Warscar")),
          "source_sha resolves non-RimMandrake tiers (Cuisine) and composed key!=source (Warscar -> Scarlands)")
    homed = B._mod_src_rels(B.REPO, "DirectSun")
    check(bool(B.source_sha(B.REPO, "DirectSun")) and len(homed) > 1 and all(p.startswith("src/") for p in homed)
          and os.path.isdir(B._mod_src_dir(B.REPO, "DirectSun")),
          "source_sha of a mod built inside other mods' folders (DirectSun, code_home.json) reads its code in its "
          "homes, and its source folder is its first home (%d paths)" % len(homed))
    # DirectSun visit 1 on Steve2 (2026-12-11): identity read mod_hash None, "no folder whose About.xml names
    # mandrake.rm.creaturebehaviors", because a homed mod's first home is composed into Biomes; the deployed folder of a
    # homed mod is its first home's folder in the game, as _mod_src_dir reads its first home in the repo
    mods3 = os.path.join(tmp, "Mods3")
    write(os.path.join(mods3, "RimMandrake.Biomes", "About", "About.xml"), ABOUT % "mandrake.rm.biomes")
    first = B.RR.mod_root("DirectSun", B.REPO).rstrip("/").rsplit("/", 1)[-1]
    want_pid, want_dep, _m = B.member_folder(B.REPO, first, mods3)
    got_pid, got_dep = B._mod_folder(B.REPO, "DirectSun", mods3)
    check(want_dep is not None and (got_pid, got_dep) == (want_pid, want_dep),
          "a homed mod (DirectSun) is read in its first home's deployed folder (%s): got %s" % (want_dep, got_dep))
    # fourth GPT review (D:\ClaudeWork\rimmandrake\conductor\bm_gpt_review4.log, the job's own probes): a composition
    # file that is there but cannot be read must not send a composed mod to its stale standalone copy
    for bad_json in ("{not json", json.dumps({"compose_wave": 1, "entries": ["Comp"]})):
        write(os.path.join(root2, "src", "RimMandrake", "Biomes.compose.json"), bad_json)
        got4 = B._mod_folder(root2, "Comp", mods2)[1]
        check(got4 is None, "an unreadable Biomes.compose.json (%s) gives no folder, never the standalone copy: %s"
              % (bad_json[:12], got4))

    # ---- ModsConfig.xml is parsed, in order; a commented-out line is not a mod ---------------------------------------
    cfg = os.path.join(tmp, "ModsConfig.xml")
    write(cfg, "<?xml version=\"1.0\"?>\n<ModsConfigData>\n  <version>1.6</version>\n  <activeMods>\n"
               "    <li>brrainz.harmony</li>\n    <li>ludeon.rimworld</li>\n    <!-- <li>old.mod</li> -->\n"
               "    <li>Mandrake.RM.TestMod_steam</li>\n  </activeMods>\n  <knownExpansions>\n"
               "    <li>ludeon.rimworld.royalty</li>\n  </knownExpansions>\n</ModsConfigData>\n")
    am = B.active_mods(cfg)
    check(am == ["brrainz.harmony", "ludeon.rimworld", "Mandrake.RM.TestMod_steam"],
          "activeMods read in order; the comment and knownExpansions are not mods: %s" % am)
    check(B.norm_list(am) == ["brrainz.harmony", "ludeon.rimworld", "mandrake.rm.testmod"],
          "a packageId compares lower-case with its _steam suffix dropped")
    vt = os.path.join(tmp, "Version.txt")
    write(vt, "1.6.4871 rev590\n")
    check(B.game_build(vt) == "1.6.4871 rev590", "the game build is Version.txt's first line")
    check(B.game_build(os.path.join(tmp, "none.txt")) is None, "no Version.txt reads None")

    # ---- identity: the four things a row records ---------------------------------------------------------------------
    os.environ["RM_ROLE_UNIT"] = "rm-detached-selftest-driver-1"
    try:
        idn = B.identity(root, "TestMod", tier="bridge", mods_dir=os.path.join(tmp, "Mods"), config=cfg,
                         version_txt=vt, host="Archmagi", mod_sha="abc1234")
    finally:
        os.environ.pop("RM_ROLE_UNIT", None)
    check(idn.get("game") == "archmagi" and idn.get("mod_sha") == "abc1234" and idn.get("mod_hash") == h1
          and idn.get("game_build") == "1.6.4871 rev590" and idn.get("active_mods") == am
          and idn.get("tier") == "bridge" and idn.get("unit") == "rm-detached-selftest-driver-1"
          and not idn.get("why"), "identity names the game, sha, deployed hash, build, list, tier and unit: %s"
          % {k: idn.get(k) for k in ("game", "mod_hash", "tier", "why")})
    full = B.identity(root, "TestMod", full=True, mods_dir=os.path.join(tmp, "Mods"), config=cfg, version_txt=vt,
                      host="Archmagi", mod_sha="abc1234", scan=lambda m: dict.fromkeys(B.norm_list(am)))
    check(full.get("full_list") is True and "tier" not in full, "identity --full marks the row full_list, no tier")
    gone = B.identity(root, "TestMod", tier="bridge", mods_dir=os.path.join(tmp, "Nomods"), config=cfg,
                      version_txt=vt, host="Archmagi", mod_sha="abc1234")
    check(gone.get("mod_hash") is None and any("deployed" in w for w in gone.get("why") or []),
          "a mod not deployed: identity says so and gives no hash: %s" % gone.get("why"))

    # ---- the walk build: read on his machine, the list from the labelled savegame ------------------------------------
    sv = os.path.join(tmp, "walk.rws")
    write(sv, "﻿<?xml version=\"1.0\"?>\n<savegame><meta><gameVersion>1.6.4871 rev590</gameVersion><modIds>"
              "<li>brrainz.harmony</li><li>ludeon.rimworld</li><li>mandrake.rm.testmod</li></modIds>"
              "</meta></savegame>\n")
    w = B.walk_build(root, "TestMod", sv, host="Archmagi", mods_dir=os.path.join(tmp, "Mods"), version_txt=vt)
    check(not w["why"] and w["mod_hash"] == h1 and w["game_build"] == "1.6.4871 rev590"
          and w["active_mods"] == ["brrainz.harmony", "ludeon.rimworld", "mandrake.rm.testmod"],
          "the walk build: Archmagi's deployed hash, its Version.txt, the savegame's modIds in order: %s" % w["why"])
    w2 = B.walk_build(root, "TestMod", sv, host="SteveDesktop", mods_dir=os.path.join(tmp, "Mods"), version_txt=vt)
    check(w2["why"] and "archmagi" in " ".join(w2["why"]).lower(),
          "the walk build read on another machine is refused (he walks on Archmagi): %s" % w2["why"])
    write(os.path.join(tmp, "bare.rws"), "<?xml version=\"1.0\"?>\n<savegame><meta/></savegame>\n")
    w3 = B.walk_build(root, "TestMod", os.path.join(tmp, "bare.rws"), host="Archmagi",
                      mods_dir=os.path.join(tmp, "Mods"), version_txt=vt)
    check(w3["why"] and "modIds" in " ".join(w3["why"]), "a savegame with no modIds gives no walk list: %s" % w3["why"])
    # drvfs returned ENOMEM on one 618 kB Biomes texture and read it whole the next time (measured 2026-11-24, on
    # ArchSmall's Mods folder): the walk build then read "Pyrelands is not deployed" and 0 of 39 checks counted.
    png = os.path.join(tmp, "Mods", "DeployedName", "Textures", "t.png")
    real_open, fails = open, {"left": 0}

    def flaky_open(path, *a, **k):
        if os.path.abspath(str(path)) == os.path.abspath(png) and fails["left"]:
            fails["left"] -= 1
            raise OSError(errno.ENOMEM, "Cannot allocate memory", path)
        return real_open(path, *a, **k)
    B.open, B.RETRY_PAUSE_S = flaky_open, 0
    try:
        fails["left"] = 1
        check(B.deployed_hash(d) == h1, "a file that drvfs refuses once with ENOMEM is read again: the same hash")
        fails["left"] = 10 ** 6
        check(B.deployed_hash(d) is None, "a file that never reads gives no hash, never a value")
        fails["left"] = 10 ** 6
        wn = B.walk_build(root, "TestMod", sv, host="Archmagi", mods_dir=os.path.join(tmp, "Mods"), version_txt=vt)
        txt = " ".join(wn["why"])
        check(wn["why"] and "not deployed" not in txt and "could not be read" in txt and "t.png" in txt,
              "a deployed folder that cannot be read says so and names the file, never 'not deployed': %s" % wn["why"])
    finally:
        del B.open
    stand = os.path.join(tmp, "standin.json")
    write(stand, json.dumps({"mod_hash": "sha256:feed", "game_build": "1.6.1 rev1", "active_mods": ["a", "b"],
                             "tiers": {"t1": ["a"]}}))
    os.environ[B.STANDIN_ENV] = stand
    try:
        ws = B.walk_build(root, "TestMod", sv, host="Elsewhere")
    finally:
        os.environ.pop(B.STANDIN_ENV, None)
    check(not ws["why"] and ws["mod_hash"] == "sha256:feed" and ws.get("standin") == stand,
          "%s stands in for the live machine and is named on the reading" % B.STANDIN_ENV)
    check(B.tier_lister(ws)("t1") == (["a"], None) and B.tier_lister(ws)("t9")[0] is None,
          "a stand-in's tiers answer the tier lists; a tier it lacks resolves to nothing, with a reason")
    os.environ[B.STANDIN_ENV] = stand
    try:
        # the repo this selftest sits in, found from its own path, not from build_match
        wr = B.walk_build(os.path.abspath(os.path.join(HERE, "..", "..", "..")), "TestMod", sv, host="Archmagi")
    finally:
        os.environ.pop(B.STANDIN_ENV, None)
    check(wr["why"] and B.STANDIN_ENV in " ".join(wr["why"]),
          "a stand-in left in the environment is refused against the real repo (it cannot pass a live exit): %s"
          % wr["why"])
    clone = os.path.join(tmp, "poolclone")                  # another checkout of the repo (or its case alias)
    os.makedirs(os.path.join(clone, ".git"))
    os.environ[B.STANDIN_ENV] = stand
    try:
        wc = B.walk_build(clone, "TestMod", sv, host="Archmagi")
    finally:
        os.environ.pop(B.STANDIN_ENV, None)
    check(wc["why"] and B.STANDIN_ENV in " ".join(wc["why"]),
          "a stand-in is refused in any git checkout, not only the one this file sits in: %s" % wc["why"])
    wf = B.walk_build(clone, "TestMod", sv, host="Archmagi")   # fifth GPT review: --root naming another checkout
    check(wf["why"] and "build_match.py" in " ".join(wf["why"]) and not wf.get("mod_hash"),
          "another checkout's walk build is not read with this checkout's modset_builder and readers: %s" % wf["why"])

    # ---- the tier list is built fresh each reading: no on-disk cache can hand back a list the builder now refuses -----
    calls = {"scan": 0}

    class FakeMB:
        refuse = False
        DATA = tmp          # the game install's Data folder (_resolve_tier reads it first)

        @staticmethod
        def tier_def(t):
            return {} if t in ("bridge", "other") else None

        @staticmethod
        def scan(*a, **k):
            calls["scan"] += 1
            return {}

        @staticmethod
        def resolve_tier(t, installed):
            return (["ludeon.rimworld"], ["gone.mod"] if FakeMB.refuse else [], [])
    real = sys.modules.get("modset_builder")
    sys.modules["modset_builder"] = FakeMB
    try:
        live = {"game": "archmagi", "why": []}
        f1 = B.tier_lister(live)
        first = (f1("bridge"), f1("other"), f1("bridge"))
        FakeMB.refuse = True
        again = B.tier_lister(live)("bridge")
        FakeMB.DATA, scans0 = os.path.join(tmp, "no-such-install", "Data"), calls["scan"]
        unset = B.tier_lister(live)("bridge")
    finally:
        if real is None:
            sys.modules.pop("modset_builder", None)
        else:
            sys.modules["modset_builder"] = real
    check(first[0] == (["ludeon.rimworld"], None) and scans0 == 2 and again[0] is None and "gone.mod" in again[1],
          "one reading scans the installed mods once; the next reading sees a mod gone and refuses the tier "
          "(scans %d, then %s)" % (scans0, again))
    # RIMMANDRAKE_RESOLVE_MOD_LISTS_ON_STEVEDESKTOP_TWENTY_ONE_CHECKS_RERUN (2026-12-01): a unit on SteveDesktop without the
    # machine's game paths read an install with no Data folder, and the tier read as a list of missing mods
    check(unset[0] is None and "no Data folder" in unset[1] and "RM_STEAMAPPS" in unset[1] and calls["scan"] == scans0,
          "an install with no Data folder names the unset game paths, not missing mods, and scans nothing: %s" % (unset,))

    # ---- RIMMANDRAKE_READ_TIER_LIST_FROM_EVERY_GAME_INSTALL_HERE: the tier's list on this machine's other install -----
    other = os.path.join(tmp, "b", "Mods")
    os.makedirs(other, exist_ok=True)
    scans = []

    class TwoMB:
        gone = False
        home_gone = False
        DATA = tmp

        @staticmethod
        def tier_def(t):
            return {} if t == "bridge" else None

        @staticmethod
        def scan(local_mods=None, keep=False):
            scans.append(local_mods)
            return {"where": local_mods}

        @staticmethod
        def resolve_tier(t, installed):
            b = installed["where"] == other
            return (["ludeon.rimworld"] + (["dep.mod"] if b else []), ["gone.mod"] if b and TwoMB.gone else
                    ["new.mod"] if not b and TwoMB.home_gone else [], [])
    real_dirs = getattr(B, "other_installs", None)
    sys.modules["modset_builder"] = TwoMB
    B.other_installs = lambda: [("ArchSmall", other)]
    walk = dict(WALK, why=[])
    try:
        def judged(mods):
            return B.judge_row("min_t", {}, row("min_t", active_mods=mods), walk, B.tier_lister(walk))
        plain = judged(["ludeon.rimworld"])
        lazy = list(scans)
        alt = judged(["ludeon.rimworld", "dep.mod"])
        bad = judged(["ludeon.rimworld", "dep.mod", "stray.mod"])
        TwoMB.home_gone = True
        home_refused = judged(["ludeon.rimworld", "dep.mod"])
        TwoMB.gone = True
        lost = judged(["ludeon.rimworld", "dep.mod"])
        TwoMB.home_gone = False
        lost_other = judged(["ludeon.rimworld", "dep.mod"])
    finally:
        B.other_installs = real_dirs
        if real is None:
            sys.modules.pop("modset_builder", None)
        else:
            sys.modules["modset_builder"] = real
    check(plain[0] and lazy == [None], "a row on the default install's list counts and no other install is scanned: %s %s"
          % (plain, lazy))
    check(alt[0] and "ArchSmall" in alt[1], "a row whose list is the tier's on the other install counts, named: %s" % (alt,))
    check(not bad[0] and "list" in bad[1], "a list that is the tier's on no install does not count: %s" % (bad,))
    check(not lost_other[0] and "ArchSmall" in lost_other[1],
          "an install the tier cannot be built on counts nothing, and is named: %s" % (lost_other,))
    # RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_THREE_FAILURES_BACK_RUN_TWO (2026-12-10): ColdStorage became mandrake.rsw.coldstorage;
    # ArchBig's install (this process's) still held mandrake.rm.coldstorage, so tier evening_20261113 "gave no list" and two
    # FlowWorks rows stopped counting, though ArchSmall's install builds the tier
    check(home_refused[0] and "ArchSmall" in home_refused[1] and "new.mod" in home_refused[1],
          "a tier this install refuses is read on the other install, which is named with the refusal: %s" % (home_refused,))
    check(not lost[0] and "new.mod" in lost[1] and "gone.mod" in lost[1],
          "a tier no install can build counts nothing, and every install's refusal is said: %s" % (lost,))


WALK = {"game": "archmagi", "mod_hash": "sha256:aaaa", "game_build": "1.6.4871 rev590",
        "active_mods": ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.royalty", "mandrake.rm.testmod",
                        "other.big.mod"], "why": []}
TIER = ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.royalty", "mandrake.rm.testmod"]
TESTS = {"full_t": {"kind": "live", "stage": "6", "why_full_list": "it reads a mod only the full list holds"},
         "min_t": {"kind": "live", "stage": "6"}}


def tiers(name):
    return (list(TIER), None) if name == "bridge" else (None, "no tier %s" % name)


def row(test, **kw):
    r = {"test": test, "verdict": "PASS", "mod_sha": "abc1234", "mod_hash": WALK["mod_hash"],
         "game_build": WALK["game_build"], "game": "archmagi"}
    if test == "full_t":
        r.update(active_mods=list(WALK["active_mods"]), full_list=True)
    else:
        r.update(active_mods=list(TIER), tier="bridge")
    r.update(kw)
    return {k: v for k, v in r.items() if v is not None}


def one(test, r, walk=WALK):
    res = B.compare([(test, TESTS[test])], {test: r}, walk, tiers)
    x = res["rows"][test]
    return x["counts"], x["why"]


def compare_checks():
    # RIMMANDRAKE_READ_LIVE_FULL_KIND_AS_FULL_LIST: the test table marks sc_walk by kind live_full with no why_full_list; a
    # check of that kind ran on his full list and must be read as one (FlowWorks visit 2: sc_walk refused as "names no tier")
    check(B.is_full({"kind": "live_full", "stage": "6"}), "a test of kind live_full is a full-list test without why_full_list")
    check(not B.is_full({"kind": "live_minimal", "stage": "6"}), "a test of kind live_minimal is not a full-list test")
    ok, why = one("full_t", row("full_t"))
    check(ok, "a full-list row on the walk's hash, build and exact list counts (%s)" % why)
    ok, why = one("min_t", row("min_t"))
    check(ok, "a minimal-list row on the walk's hash and build whose list is its tier's counts (%s)" % why)
    cases = (
        ("full_t", dict(mod_hash="sha256:bbbb"), "mod hash", "the mod hash differs"),
        ("min_t", dict(mod_hash="sha256:bbbb"), "mod hash", "the mod hash differs (minimal list)"),
        ("full_t", dict(game_build="1.6.4633 rev1261"), "game build", "the game build differs"),
        ("min_t", dict(game_build="1.6.4633 rev1261"), "game build", "the game build differs (minimal list)"),
        ("full_t", dict(active_mods=WALK["active_mods"][:-1]), "list", "the full list is one mod short of his walk's"),
        ("full_t", dict(active_mods=[WALK["active_mods"][1], WALK["active_mods"][0]] + WALK["active_mods"][2:]),
         "list", "the full list holds his mods in another order"),
        ("full_t", dict(active_mods=TIER), "list", "a full-list test run on the tier's list (not his walk's)"),
        ("min_t", dict(active_mods=WALK["active_mods"]), "list",
         "a minimal-list test run on his full list (not its tier's)"),
        ("min_t", dict(active_mods=TIER[:-1]), "list", "the minimal list is one mod short of its tier's"),
        ("min_t", dict(tier=None), "tier", "a minimal-list row that names no tier"),
        ("min_t", dict(tier="nosuch"), "tier", "a minimal-list row whose tier modset_builder cannot build"),
        ("full_t", dict(mod_hash=None), "mod_hash", "a row that records no mod_hash"),
        ("min_t", dict(game_build=None), "game_build", "a row that records no game_build"),
        ("full_t", dict(active_mods=None), "active_mods", "a row that records no active_mods"),
        ("full_t", dict(active_mods=[]), "active_mods", "a row whose active_mods is empty"),
    )
    for test, kw, word, what in cases:
        ok, why = one(test, row(test, **kw))
        check(not ok and word in why, "%s: does not count, and says %r: %s" % (what, word, why))
    ok, why = one("full_t", row("full_t", active_mods=[m.upper() + ("_steam" if i == 3 else "")
                                                        for i, m in enumerate(WALK["active_mods"])]))
    check(ok, "the same list in other case, one with the _steam suffix, counts (%s)" % why)
    ok, why = one("full_t", row("full_t", mod_sha="def5678"))
    check(ok, "another source sha on the same deployed bytes counts: the hash decides, as ruled (%s)" % why)
    ok, why = one("full_t", None)
    check(not ok and "no row" in why, "a check with no row does not count: %s" % why)
    bad_walk = dict(WALK, why=["the walk build is read on Archmagi"], mod_hash=None)
    ok, why = one("full_t", row("full_t"), walk=bad_walk)
    check(not ok and "walk build" in why, "the walk unreadable: no row counts, and each says why: %s" % why)
    res = B.compare([(t, TESTS[t]) for t in ("full_t", "min_t")],
                    {"full_t": row("full_t"), "min_t": row("min_t", mod_hash="sha256:bbbb")}, WALK, tiers)
    check(res["read"] == 2 and res["count"] == 1 and res["rerun"] == ["min_t"] and "min_t" in (res["worst"] or ""),
          "the reading prints cases read (2), how many count (1), the re-runs and the worst: %s"
          % {k: res[k] for k in ("read", "count", "rerun", "worst")})
    line = B.summary(res)
    check(all(w in line for w in ("read 2", "1 count", "limit", "worst")),
          "the summary line names the cases read, the count, the limit and the worst: %s" % line)
    ok, why = one("min_t", row("min_t"))
    check("named by the row" in why, "a minimal-list check whose table names no tier says the row named it: %s" % why)
    lr = B.last_rows([row("full_t"), row("unknown_t"), {"verdict": "PASS"}])
    res = B.compare([("full_t", TESTS["full_t"])], lr, WALK, tiers)
    line = B.summary(res)
    check(res["count"] == 1 and res["unmatched"] == 2 and "2 row(s) name no check" in line,
          "rows naming no check in the table, or none at all, are counted and printed, never silently dropped: %s"
          % line)


def cli_checks(tmp):
    stand = os.path.join(tmp, "standin2.json")
    write(stand, json.dumps(dict(WALK, tiers={"bridge": TIER})))
    root = os.path.join(tmp, "repo2")
    mod = "TestMod"
    vdir = os.path.join(root, "design", "concepts", mod, "version")
    write(os.path.join(vdir, "test_table.json"), json.dumps({"version": "0.1.0", "tests": TESTS}))
    write(os.path.join(vdir, "in_game", "visit_1", "rows.jsonl"),
          json.dumps(row("full_t")) + "\n" + json.dumps(row("min_t", game_build="1.0 rev1")) + "\n")
    write(os.path.join(vdir, "in_game", "visit_1", "SUMMARY.md"), "# v\n\n## Exit\nsavegame: %s\n" % os.path.join(
        tmp, "walk.rws"))
    env = dict(os.environ, **{B.STANDIN_ENV: stand})
    r = subprocess.run([sys.executable, os.path.join(HERE, "build_match.py"), "check", "--root", root, "--mod", mod,
                        "--visit", "1"], capture_output=True, text=True, timeout=120, env=env)
    check(r.returncode == 1 and "min_t" in r.stdout and "game build" in r.stdout and "read 2" in r.stdout,
          "`build_match.py check` exits 1 naming the row to re-run and its reason: rc %d %s" % (
              r.returncode, r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else r.stderr[-200:]))
    import contextlib, io
    mod = sys.modules[__name__]
    saved_fails, saved_cases = list(FAILS), list(CASES)
    try:
        FAILS.clear()
        CASES[0] = 0
        fake = subprocess.CompletedProcess([], 1, "0 of 1 mutants caught\n", "")
        with contextlib.redirect_stdout(io.StringIO()), \
                patch.object(sys, "argv", [os.path.abspath(__file__)]), \
                patch.object(subprocess, "run", return_value=fake), \
                patch.object(mod, "io_checks"), patch.object(mod, "compare_checks"), \
                patch.object(mod, "cli_checks"), patch.object(mod, "tick_walk_checks"):
            bare_rc = main()
    finally:
        FAILS[:] = saved_fails
        CASES[:] = saved_cases
    check(bare_rc == 1, "bare run exits 1 when --mutants fails even if every check passes (rc %s)" % bare_rc)


def tick_walk_checks(tmp):
    sys.path.insert(0, B.UTILS)
    import deploy_custom_mods as D
    import maturation as M
    import maturation_dispatch as MD
    import scratch_clone

    root = os.path.join(tmp, "tick")
    mod = "Comp"
    vdir = os.path.join(M.mod_dir(root, mod), "version")
    visit = os.path.join(vdir, "in_game", "visit_1")
    src = os.path.join(root, "src", "RimMandrake")
    mods = os.path.join(tmp, "TickMods")
    folder = os.path.join(mods, "RimMandrake.Biomes")
    write(os.path.join(src, mod, "About", "About.xml"), ABOUT % "mandrake.rm.comp")
    write(os.path.join(src, "Biomes.compose.json"), json.dumps({
        "compose_wave": 1, "entries": [{"key": mod, "wave": 1}], "about": {"packageId": "mandrake.rm.biomes"},
        "target": "RimMandrake.Biomes"}))
    write(os.path.join(folder, "About", "About.xml"), ABOUT % "mandrake.rm.biomes")
    for i in range(32):
        write(os.path.join(folder, "Biomes", mod, "Defs", "%d.xml" % i), "<Defs/>")
    ver = os.path.join(tmp, "TickVersion.txt")
    write(ver, "1.6.4871 rev590\n")
    save = os.path.join(tmp, "tick.rws")
    write(save, "<?xml version=\"1.0\"?><savegame><meta><modIds><li>mandrake.rm.biomes</li></modIds></meta></savegame>")
    state = {"stage": "in_game", "version": "0.1.0", "moves": [{"to": "in_game"}]}
    write(os.path.join(M.mod_dir(root, mod), M.RECORD), json.dumps(state))
    write(os.path.join(vdir, "VERSION.json"), json.dumps({"version": "0.1.0"}))
    table = {"tests": {"full_t": {"kind": "live_full", "stage": 6, "why_full_list": "walk test"}}}
    write(os.path.join(vdir, "test_table.json"), json.dumps(table))
    h = B.deployed_hash(folder)
    write(os.path.join(visit, "rows.jsonl"), json.dumps(row(
        "full_t", mod_hash=h, game_build="1.6.4871 rev590", active_mods=["mandrake.rm.biomes"],
        site_checked=True, site="fixture site checked", mod_sha="abc1234")) + "\n")
    write(os.path.join(visit, "strange.jsonl"), "")
    write(os.path.join(visit, "SUMMARY.md"), "## Exit\ningame_rows: {full_t: pass}\nstrange_open: 0\n"
          "savegame: %s\nexit_met: true\n" % save)
    stamp = os.path.join(mods, ".RimMandrake.Biomes.walk-build.json")
    config = os.path.join(tmp, "tick-config.xml")
    write(config, "<ModsConfigData/>")
    applying = []

    def compose_apply(change, apply=True):
        # Run the CLI's orchestration with its writer and staging build replaced. The fixture's source is outside
        # the caller clone, so the real compose media-widening branch cannot inspect or change that clone.
        staged = os.path.join(tmp, "staged", "RimMandrake.Biomes")
        os.makedirs(staged, exist_ok=True)

        def run(args, targets, holds, mods_dir, active):
            if args.apply:
                applying.append(not os.path.exists(stamp))
                change()
            return 0

        argv = [D.__file__, "--compose", "biomes"] + (["--apply"] if apply else [])
        with patch.object(sys, "argv", argv), patch.object(D, "SRC_ROOT", os.path.join(root, "src")), \
                patch.object(D, "_MODS", [mods]), patch.object(D, "_CONFIG", [config]), \
                patch.object(D, "_is_real_game", return_value=False), patch.object(D, "mod_dirs", return_value=[]), \
                patch.object(D, "load_holds", return_value=[]), patch.object(D, "folded_refusal"), \
                patch.object(D, "widen_slim_clone", return_value=None), \
                patch.object(D.biomes_compose, "folded_ids", return_value=[]), \
                patch.object(D.biomes_compose, "build", return_value=("RimMandrake.Biomes", staged, [])), \
                patch.object(D, "_run", side_effect=run):
            return D.main()

    with patch.object(scratch_clone, "is_slim", return_value=False) as slim_check:
        plan_rc = compose_apply(lambda: None, apply=False)
    check(slim_check.call_count == 0,
          "compose_apply never inspects or widens the caller's live clone (%d call(s))" % slim_check.call_count)
    check(plan_rc == 0 and not os.path.exists(stamp),
          "a compose plan leaves the walk build stamp alone")
    check(compose_apply(lambda: None) == 0 and os.path.isfile(stamp) and
          json.load(open(stamp, encoding="utf-8"))["mod_hash"] == h,
          "a compose apply stamps the bytes of the deployed folder, including its extra files")
    hash_files = B._hash_files
    with patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": os.path.join(tmp, "dispatch")}), \
            patch.object(B.socket, "gethostname", return_value="archmagi"), \
            patch.object(B, "_paths", return_value=(mods, None, ver)), \
            patch.object(B, "_hash_files", side_effect=lambda d, files, cache_dir: hash_files(
                d, files, os.path.join(tmp, "tick_cache") if cache_dir else None)), \
            patch.object(B, "_files", wraps=B._files) as walk, \
            patch.object(M, "certificate", return_value={}), patch.object(MD, "rerun_result", return_value=None):
        def tick_match():
            return MD.add_ingame(root, mod, {"stage": "in_game"}, [])["exit"]["build_match"]

        matches = [tick_match() for _ in range(2)]
        check(walk.call_count == 0 and all(m["count"] == 1 for m in matches),
              "tick-uses-deploy-build-without-walking: %d deployed tree walks on two ticks" % walk.call_count)
        # the two other exit readings a tick makes: the open set's reading of the visit before, and the checks owed
        # before his walk (RIMMANDRAKE_MEASURE_WHERE_THE_MATURATION_DISPATCH_TICK_SPENDS: 51 s of a 108 s dry tick)
        record = os.path.join(M.mod_dir(root, mod), M.RECORD)
        write(record, json.dumps(dict(state, moves=[{"to": "in_game"}, {"to": "in_game"}])))
        before = walk.call_count
        second = MD.add_ingame(root, mod, {"stage": "in_game"}, [])
        write(record, json.dumps(state))
        check(second["visit"] == 2 and walk.call_count == before and not second["open_set"]["unread"],
              "tick-open-set-reads-the-visit-before-without-walking: %d walk(s), %r" % (
                  walk.call_count - before, second["open_set"]["unread"]))
        import maturation_autonomy as AUT
        before, matched = walk.call_count, B.check_visit
        touched = {"touched": ["full_t"], "unreadable": [], "rows": {}, "new": "abc1234"}
        with patch.object(B.RR, "relate", return_value=touched), \
                patch.object(B, "planned_list_owed", return_value={}), \
                patch.object(B, "check_visit", wraps=matched) as read:
            AUT._walk_owed(root, {"mod": mod, "stage": "his_walk"}, "0.1.0")
        check(read.call_count == 1 and walk.call_count == before,
              "tick-walk-owed-uses-deploy-build-without-walking: %d build match(es), %d walk(s)" % (
                  read.call_count, walk.call_count - before))
        strict = M.read_ingame_exit(root, mod, 1)["build_match"]
        f = os.path.join(folder, "Biomes", mod, "Defs", "0.xml")
        s = os.stat(f)
        write(f, "<Defz/>")
        os.utime(f, ns=(s.st_atime_ns, s.st_mtime_ns))
        fresh = M.read_ingame_exit(root, mod, 1)["build_match"]
        check(strict["count"] == 1 and fresh["count"] == 0 and fresh["walk"]["mod_hash"] != h,
              "the explicit exit reader detects a same-size manual edit with its mtime restored, even with a stamp")
        before = walk.call_count
        check(tick_match()["walk"].get("deploy_stamp") == stamp and walk.call_count == before,
              "the Dispatch forecast identifies the deploy stamp it used")
        check(compose_apply(lambda: write(f, "<Defy/>")) == 0 and all(applying),
              "a second apply invalidates yesterday's stamp before the writer runs")
        before = walk.call_count
        new = tick_match()
        check(new["count"] == 0 and new["walk"]["mod_hash"] not in (h, fresh["walk"]["mod_hash"])
              and walk.call_count == before, "the next tick uses the changed deploy's hash without walking")
        if not os.path.isfile(stamp):
            return  # the stamp-writing check above reports its absence
        old_stamp = os.path.join(mods, ".RimMandrake.Biomes.previous")
        os.rename(stamp, old_stamp)
        check(tick_match()["walk"]["mod_hash"] == new["walk"]["mod_hash"] and walk.call_count == before + 1,
              "a legacy install without a stamp still hashes the deployed files")
        os.rename(old_stamp, stamp)
        os.rename(folder, os.path.join(tmp, "old-biomes"))
        write(os.path.join(folder, "About", "About.xml"), ABOUT % "mandrake.rm.biomes")
        fallback = tick_match()
        check(fallback["walk"]["mod_hash"] != new["walk"]["mod_hash"] and walk.call_count == before + 2,
              "a replacement folder cannot borrow the old folder's stamp")
        write(stamp, "invalid stamp")
        check(tick_match()["walk"]["mod_hash"] == fallback["walk"]["mod_hash"] and walk.call_count == before + 3,
              "an invalid stamp falls back to hashing the deployed files")



def t_tick_stamps_plain_deploys():
    """A deployed folder with no stamp is hashed once by the tick and kept as its stamp; a held lock keeps nothing;
    every plain deploy apply removes the stamp before its writer runs."""
    import fcntl
    sys.path.insert(0, B.UTILS)
    import deploy_custom_mods as D
    tmp = tempfile.mkdtemp(prefix="bm_tick_stamp_")
    try:
        mods = os.path.join(tmp, "Mods")
        folder = os.path.join(mods, "Plain")
        write(os.path.join(folder, "About", "About.xml"), ABOUT % "mandrake.rm.plain")
        write(os.path.join(folder, "Defs", "a.xml"), "<Defs/>")
        stamp = B._deploy_stamp(folder)
        h = B.deployed_hash(folder)
        with open(stamp + ".lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            got = B.stamp_by_tick(folder)
        check(got == (h, None) and not os.path.exists(stamp),
              "a tick reads the hash but keeps no stamp while a deploy holds the folder's lock")
        check(B.stamp_by_tick(folder) == (h, None) and B._stamped_hash(folder) == h,
              "a tick keeps the hash of an unstamped deployed folder as its stamp")
        with patch.object(B, "_files", wraps=B._files) as walk, \
                patch.object(B, "_foreign_checkout", return_value=False), \
                patch.object(B, "_mod_folder", return_value=("mandrake.rm.plain", folder)):
            out = B.walk_build(tmp, "Plain", None, host=B.WALK_HOST or "archmagi", mods_dir=mods,
                               version_txt=os.path.join(tmp, "none.txt"), deploy_stamp=True)
        check(out.get("mod_hash") == h and walk.call_count == 0,
              "the next tick reads the stamp and walks no deployed file (%d walks)" % walk.call_count)
        seen = []
        config = os.path.join(tmp, "ModsConfig.xml")
        write(config, "<ModsConfigData/>")

        def run(args, targets, holds, mods_dir, active):
            seen.append(os.path.exists(stamp))
            return 0

        argv = [D.__file__, "--mod", "Plain", "--apply"]
        with patch.object(sys, "argv", argv), patch.object(D, "SRC_ROOT", os.path.join(tmp, "src")), \
                patch.object(D, "_MODS", [mods]), patch.object(D, "_CONFIG", [config]), \
                patch.object(D, "_is_real_game", return_value=False), patch.object(D, "mod_dirs",
                                                                                   return_value=["Plain"]), \
                patch.object(D, "mod_dir", return_value=os.path.join(tmp, "src", "Plain")), \
                patch.object(D, "load_holds", return_value=[]), patch.object(D, "folded_refusal"), \
                patch.object(D, "widen_slim_clone", return_value=None), \
                patch.object(D, "_run", side_effect=run):
            rc = D.main()
        check(rc == 0 and seen == [False] and not os.path.exists(stamp),
              "a plain deploy apply removes the folder's stamp before its writer runs (%r, %r)" % (rc, seen))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def _regex_active(path):
    return re.findall(r"<li>([^<]*)</li>", open(path).read().split("<activeMods>")[-1].split("</activeMods>")[0])


def _old_files(folder):
    """the first build's walk: links not followed, unreadable directories skipped in silence."""
    return sorted((os.path.relpath(os.path.join(d, n), folder).replace(os.sep, "/"), os.path.join(d, n))
                  for d, _, names in os.walk(folder) for n in names)


def _old_key(folder, files, cache_dir):
    """the first build's cache key: each file's path, size and mtime only."""
    sig = B.hashlib.sha256()
    for r, p in files:
        st = os.stat(p)
        sig.update(("%s\0%d\0%d\n" % (r, st.st_size, st.st_mtime_ns)).encode())
    return os.path.join(cache_dir, "hash_%s.txt" % sig.hexdigest()[:32])


def _seen_once_files(folder):
    """the second build's walk: each real directory once, so a second link to one directory was dropped."""
    out, seen, stack = [], set(), [(folder, "")]
    while stack:
        d, rel = stack.pop()
        if os.path.realpath(d) in seen:
            continue
        seen.add(os.path.realpath(d))
        for e in os.scandir(d):
            (stack.append((e.path, rel + e.name + "/")) if e.is_dir() else out.append((rel + e.name, e.path)))
    return sorted(out)


def _standalone_first(root, mod, mods_dir):
    pid, comp = B.mod_package_id(root, mod), B.composed_into(root, mod)
    folder = B.deployed_folder(mods_dir, pid, mod)
    return pid, folder if folder or not comp else B.deployed_folder(mods_dir, comp[0], comp[1] or "")


def _newline_key(folder, files, cache_dir):
    """the second build's cache key: names joined by newlines, which a name may hold."""
    sig = B.hashlib.sha256(os.path.realpath(folder).encode("utf-8", "surrogateescape") + b"\n")
    for r, p in files:
        st = os.stat(p)
        sig.update(("%s\0%d\0%d\0%d\n" % (r, st.st_size, st.st_mtime_ns, st.st_ctime_ns)).encode(
            "utf-8", "surrogateescape"))
    return os.path.join(cache_dir, "hash_%s.txt" % sig.hexdigest()[:32])


def _any_file_digest(path, h):
    """the second build's file read: any file opened, its stat size trusted (a pipe is opened non-blocking here so the
    mutant fails its check instead of hanging the selftest)."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        h.update(b"%d\0" % os.fstat(f.fileno()).st_size)
        for chunk in iter(lambda: f.read(1 << 20) or b"", b""):
            h.update(chunk)
    return h


def _path_chain_files(folder):
    """the second build's walk: a cycle known by its real path string, which drvfs case folding defeats."""
    out, top = [], os.path.realpath(folder)
    stack = [(folder, "", top, frozenset((top,)))]
    while stack:
        d, rel, real, chain = stack.pop()
        for e in list(os.scandir(d)):
            if e.is_dir():
                sub = os.path.realpath(e.path) if e.is_symlink() else os.path.join(real, e.name)
                if sub not in chain:
                    stack.append((e.path, rel + e.name + "/", sub, chain | {sub}))
            else:
                out.append((rel + e.name, e.path))
    return sorted(out)


def _fallback_mod_folder(root, mod, mods_dir):
    """the second build: a composed mod whose Biomes folder is missing fell back to its standalone folder."""
    pid, comp = B.mod_package_id(root, mod), B.composed_into(root, mod)
    folder = B.deployed_folder(mods_dir, comp[0], comp[1] or "") if comp else None
    return pid, folder or B.deployed_folder(mods_dir, pid, mod)


def _strict_keep(key, out):
    """the fourth build: a cache write that fails failed the whole hash."""
    os.makedirs(os.path.dirname(key), exist_ok=True)
    with open(key, "w") as f:
        f.write(out + "\n")


def _compose_error_ignored(root, mod):
    """the third build: an unreadable composition file read as composing nothing."""
    try:
        with open(os.path.join(root, "src", "RimMandrake", "Biomes.compose.json"), encoding="utf-8") as f:
            d = json.load(f)
        cw = d.get("compose_wave", 0)
        if any(e.get("key") == mod and e.get("wave", 99) <= cw for e in d.get("entries") or ()):
            return B.norm_pid((d.get("about") or {}).get("packageId")), d.get("target")
    except (OSError, ValueError, AttributeError):
        pass
    return None


def t_digest_streams_with_retry_safety():
    import builtins
    import hashlib
    import tracemalloc
    with tempfile.TemporaryDirectory() as root:
        target = os.path.join(root, "large.bin")
        chunk = b"x" * (1 << 20)
        with open(target, "wb") as f:
            for _ in range(8):
                f.write(chunk)
        reference = hashlib.sha256(b"large.bin\0" + b"8388608\0")
        for _ in range(8):
            reference.update(chunk)
        expected = "sha256:" + reference.hexdigest()
        tracemalloc.start()
        try:
            got = B.deployed_hash(root)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        check(got == expected, "streamed digest preserves exact path, size and file byte identity")
        check(peak < 4 * (1 << 20), "8 MiB file uses less than 4 MiB traced temporary allocation: %d bytes" % peak)
        real_open = builtins.open
        attempts = []

        class Interrupted:
            def __init__(self, file, fail):
                self.file, self.fail, self.reads = file, fail, 0
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.file.close()
            def fileno(self):
                return self.file.fileno()
            def read(self, n):
                self.reads += 1
                if self.fail and self.reads == 2:
                    raise OSError(errno.ENOMEM, "fixture interrupted after first chunk")
                return self.file.read(n)

        def interrupted(path, mode="r", *args, **kw):
            file = real_open(path, mode, *args, **kw)
            if path == target and mode == "rb":
                attempts.append(path)
                return Interrupted(file, len(attempts) == 1)
            return file

        with patch.object(builtins, "open", side_effect=interrupted), patch.object(B, "RETRY_PAUSE_S", 0):
            got = B.deployed_hash(root)
        check(got == expected and len(attempts) == 2,
              "a partial read retry contributes every byte exactly once (%d opens)" % len(attempts))


def t_row_sha_holds_the_test_table_it_ran():
    """GimmeSomeSlack visit 3 (2026-12-13): a commit that changed only test_table.json came after the mod's last source
    commit; the rows ran its commands, yet identity stamped the older source commit, so the change relation read
    'its test-table entry changed' and the unrun reader 'does not hold' the commit forever. A row's mod_sha is the
    newest commit of what the relation reads at it: the source, the test table and exercises.json."""
    root = tempfile.mkdtemp(prefix="build_match_runsha_")
    try:
        def git(*a):
            return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, check=True).stdout.strip()

        def commit(path, text):
            p = os.path.join(root, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
            git("add", path)
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", path)
            return git("rev-parse", "HEAD")
        git("init", "-q")
        src = commit("src/RimMandrake/M/About/About.xml", "<ModMetaData/>")
        table = commit("design/concepts/M/version/test_table.json", "{}")
        commit("design/concepts/M/version/in_game/visit_1/rows.jsonl", "{}\n")
        got = B.run_sha(root, "M")
        check(got and table.startswith(got) and not src.startswith(got),
              "a row's sha is the newest commit of the source or the test table it ran, not of a visit record (%s)" % got)
        check(B.source_sha(root, "M") and src.startswith(B.source_sha(root, "M")),
              "source_sha still names the source commit alone")
        with patch.object(B, "run_sha", return_value="feed123"), patch.object(B, "source_sha", return_value="old0000"):
            ident = B.identity(root, "M", tier="t", mods_dir=root, config=os.path.join(root, "none.xml"),
                               version_txt=os.path.join(root, "none.txt"))
        check(ident.get("mod_sha") == "feed123", "identity's default mod_sha is run_sha (%s)" % ident.get("mod_sha"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_row_sha_holds_another_mods_file_a_check_reads():
    """Pyrelands visit 5 (2026-12-14): sc_smoke_weather_chokes declares Ignition's Air.cs in its reads; Air.cs changed
    (a7bd2998a2) after Pyrelands' last commit, the visit deployed and ran the newer Air.cs, yet identity stamped
    Pyrelands' older commit, so the relation read 'Air.cs changed since' and ordered the run again. A row's mod_sha
    covers every path a check of the test table declares, another mod's file included."""
    root = tempfile.mkdtemp(prefix="build_match_runsha_reads_")
    try:
        def git(*a):
            return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, check=True).stdout.strip()

        def commit(path, text):
            p = os.path.join(root, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
            git("add", path)
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", path)
            return git("rev-parse", "HEAD")
        git("init", "-q")
        commit("src/RimMandrake/O/Air.cs", "class A {}")
        commit("design/concepts/M/version/test_table.json",
               json.dumps({"tests": {"sc_x": {"reads": ["src/RimMandrake/O/Air.cs"]}}}))
        src = commit("src/RimMandrake/M/About/About.xml", "<ModMetaData/>")
        air = commit("src/RimMandrake/O/Air.cs", "class A { int b; }")
        commit("src/RimMandrake/O/Other.cs", "class C {}")
        got = B.run_sha(root, "M")
        check(got and air.startswith(got) and not src.startswith(got),
              "a row's sha holds another mod's file that a check reads, and no file that no check reads (%s)" % got)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_check_visit_skips_unused_source_sha():
    import maturation as M
    walk = {"mod_hash": "h", "game_build": "g", "active_mods": ["core"], "deployed_folder": "deployed"}
    with patch.object(B, "carried_rows", return_value={}), patch.object(B, "walk_build", return_value=walk), \
            patch.object(B, "visit_relation", return_value={"rows": {}}), \
            patch.object(B, "tier_lister", return_value=lambda t: (["core"], None)), \
            patch.object(B, "composed_into", return_value=None), \
            patch.object(B, "_mod_src_dir", return_value="source"), \
            patch.object(B, "stamps_match", return_value=("ok", "same")) as stamps, \
            patch.object(B, "source_sha", return_value="abc1234") as source, \
            patch.object(M, "ingame_tests", return_value=[]):
        result = B.check_visit("unused", "Mod", 1, {}, None)
        check(result["deploy"] is None and source.call_count == 0,
              "healthy visit comparison starts zero unused source git lookups (%d)" % source.call_count)
        source.reset_mock()
        check(B.walk_source("unused", "Mod", walk) == (None, "abc1234") and source.call_count == 1,
              "walk-reading callers still receive the requested source sha")
        source.reset_mock()
        stamps.return_value = ("stamp", "differs")
        result = B.check_visit("unused", "Mod", 1, {}, None)
        check("abc1234" in result["deploy"] and source.call_count == 1,
              "a stale deploy message still resolves and names the source sha once")
        source.reset_mock()
        walk.update(standin="fixture", source_sha="fixture-sha", deploy=None)
        result = B.check_visit("unused", "Mod", 1, {}, None)
        check(result["deploy"] is None and source.call_count == 0,
              "a stand-in with its own source sha needs no git lookup")


def t_mod_list_failure_read_once():
    sys.path.insert(0, B.UTILS)
    import small_list as SL
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, "src", "RimMandrake", "ListMod")
        write(os.path.join(folder, "About", "About.xml"), ABOUT % "test.listmod")
        write(os.path.join(folder, "Patches", "target.xml"),
              '<Patch><Operation Class="PatchOperationFindMod"><mods><li>Missing Target</li></mods></Operation></Patch>')
        with patch.object(SL, "needs", wraps=SL.needs) as needs, patch.object(SL, "scan", return_value={}) as scan:
            compare = B.mod_list_relation(root, "ListMod")
            results = [compare(t, {}, ["core"], ["core", "unrelated"]) for t in ("a", "b", "c")]
            check(all(not ok and "Missing Target".lower() in why.lower() for ok, why in results) and
                  len(set(results)) == 1, "all checks preserve the same unreadable patch-target refusal")
            check(needs.call_count == scan.call_count == 1,
                  "three checks share one failed needs/installed scan (%d, %d)" % (needs.call_count, scan.call_count))
            check(compare("clean", {}, ["core"], ["core"])[0], "an equal list still counts beside failed reads")
        scenes = os.path.join(root, "design", "concepts", "ListMod", "scenes.json")
        write(scenes, "{broken")
        with patch.object(B.json, "load", wraps=B.json.load) as loads:
            compare = B.mod_list_relation(root, "ListMod")
            results = [compare(t, {}, ["core"], ["core", "unrelated"]) for t in ("a", "b", "c")]
        check(all(not ok and "cannot be read" in why for ok, why in results) and loads.call_count == 1,
              "three checks share one failed scenes JSON read (%d)" % loads.call_count)
        with patch.object(SL, "needs", side_effect=OSError(errno.ENOMEM, "memory")):
            os.unlink(scenes)
            compare = B.mod_list_relation(root, "ListMod")
            try:
                compare("a", {}, ["core"], ["core", "unrelated"])
            except OSError as e:
                check(e.errno == errno.ENOMEM, "kernel memory failure still propagates as could not look")
            else:
                check(False, "kernel memory failure still propagates as could not look")


def t_visit_rows_read_early_once():
    import maturation as M
    import conductor_assert as CA
    with tempfile.TemporaryDirectory() as root:
        mod = "Rows"
        base = M.mod_dir(root, mod)
        old = {"test": "old", "at": "2026-11-29T00:00:00+00:00", "before_visit": 1}
        cur = {"test": "new", "at": "2026-12-01T00:00:00+00:00", "before_visit": 1}
        write(os.path.join(base, M.EARLY_FILE), json.dumps(old) + "\n" + json.dumps(cur) + "\n")
        write(os.path.join(base, M.RECORD), json.dumps({"seeded": {"by": "maturation.py next-version",
              "at": "2026-11-30T00:00:00+00:00", "from_version": "0.1.0"}}))
        write(os.path.join(base, M.INGAME_DIR, "visit_1", "rows.jsonl"), json.dumps({"test": "visit"}) + "\n")
        with patch.object(B, "_early_file", wraps=B._early_file) as early, \
                patch.object(B, "version_opened", wraps=B.version_opened) as opened, \
                patch.object(B, "_before_open", wraps=B._before_open) as before, \
                patch.object(CA, "feed_rows", return_value=[]) as assertions, \
                patch.object(M, "visit_numbers", wraps=M.visit_numbers) as visits:
            got = B.carried_rows(root, mod)
        check(set(got) == {"old", "new", "visit"} and got["old"]["_visit"] == 0 and
              got["old"]["_version"] == "0.1.0" and got["new"]["_visit"] == 1,
              "the single early partition preserves old, current and visit rows")
        counts = (early.call_count, opened.call_count, assertions.call_count, before.call_count, visits.call_count)
        check(counts == (1, 1, 1, 2, 1),
              "one early file, opening, assertions feed, partition per row and visit listing: %s" % (counts,))
        read = M._jsonl
        with patch.object(CA, "feed_rows", return_value=[]), patch.object(M, "_jsonl", side_effect=
                lambda p: None if p.endswith("early_rows.jsonl") else read(p)):
            check("visit" in B.carried_rows(root, mod), "lenient rows preserve visit rows beside an unreadable early file")
            try:
                B.check_runs(root, mod)
            except ValueError:
                check(True, "strict rows still reject an unreadable early file")
            else:
                check(False, "strict rows still reject an unreadable early file")


def t_renamed_check_reads_its_old_rows():
    """The user renames a bar, so its check: rows recorded under the old name speak for the new name (check_aliases.json);
    a row under any other name is untouched; an alias file that is there and unreadable raises, never reads as no alias."""
    import maturation as M
    import conductor_assert as CA
    with tempfile.TemporaryDirectory() as root:
        mod = "Rows"
        base = M.mod_dir(root, mod)
        write(os.path.join(base, M.RECORD), json.dumps({"seeded": {"by": "maturation.py next-version",
              "at": "2026-11-30T00:00:00+00:00", "from_version": "0.1.0"}}))
        write(os.path.join(base, M.INGAME_DIR, "visit_1", "rows.jsonl"),
              json.dumps({"test": "sc_old_name", "verdict": "PASS"}) + "\n" + json.dumps({"test": "sc_other", "verdict": "FAIL"}) + "\n")
        with patch.object(CA, "feed_rows", return_value=[]):
            plain = B.carried_rows(root, mod)
            check(set(plain) == {"sc_old_name", "sc_other"} and "_alias_of" not in plain["sc_old_name"],
                  "with no alias file the rows read under the names they were recorded under")
            write(os.path.join(base, B.ALIASES_FILE), json.dumps({"aliases": {"sc_old_name": "sc_new_name"}}))
            got = B.carried_rows(root, mod)
            check(set(got) == {"sc_new_name", "sc_other"} and got["sc_new_name"]["verdict"] == "PASS"
                  and got["sc_new_name"]["_alias_of"] == "sc_old_name" and got["sc_other"]["verdict"] == "FAIL",
                  "a row under the old name is the renamed check's row; another check's row is unchanged")
            check(set(B.check_runs(root, mod)) == {"sc_new_name", "sc_other"}, "check_runs reads the alias too")
            write(os.path.join(base, B.ALIASES_FILE), "{not json")
            try:
                B.check_runs(root, mod)
            except ValueError:
                check(True, "an unreadable alias file refuses a strict read")
            else:
                check(False, "an unreadable alias file refuses a strict read")


def t_list_mate_relation_is_lazy():
    with tempfile.TemporaryDirectory() as root:
        for mod in ("Main", "Other"):
            write(os.path.join(root, "src", "RimMandrake", mod, "About", "About.xml"), ABOUT % ("test." + mod))
        tests = [(t, {"reads": ["src/RimMandrake/Main/Defs/"], "kind": "live_full"}) for t in ("a", "b")]
        row = {"mod_hash": "h", "game_build": "g", "active_mods": ["core"]}
        with patch.object(B.RR, "relate", return_value={"rows": {}}), \
                patch.object(B, "list_mate_relation", wraps=B.list_mate_relation) as scan, \
                patch.object(B, "_src_dir", wraps=B._src_dir) as src:
            rel = B.visit_relation(root, "Main", tests, {})
            for t, spec in tests:
                check(B.judge_row(t, spec, row, row, None, rel)[0], "no stale list mate keeps the row")
            B.judge_row("a", tests[0][1], row, {"why": ["no walk"]}, None, rel)
            check(scan.call_count == 0, "no stale row or readable walk needs zero list-mate scans (%d)" % scan.call_count)
            stale_row = dict(row, list_builds={"Other": {"current": False}})
            results = [B.judge_row(t, spec, stale_row, row, None, rel)[0] for t, spec in tests]
            other_reads = sum(c.args[1] == "Other" for c in src.call_args_list)
            check(results == [True, True] and scan.call_count == 1 and other_reads == 1,
                  "two unrelated stale rows count with one scan and one mate lookup (%s, %d, %d)" %
                  (results, scan.call_count, other_reads))
            missing = dict(row, list_builds={"Other": {"current": None}})
            check(not B.judge_row("a", tests[0][1], missing, row, None, rel)[0],
                  "an unreadable stale mate still reruns the row")


def t_planned_list_uses_other_install():
    def tiers(t):
        return None, "home install lacks target"
    tiers.others = lambda t: [("ArchSmall", ["core", "target"], None)]
    row = {"mod_sha": "old", "tier": "small", "active_mods": ["core", "target"],
           "mod_hash": "hash", "game_build": "game"}
    tests = [("check", {"tier": "small"})]
    with patch.object(B.RR, "Git") as git, patch.object(B, "tier_lister", return_value=tiers):
        git.return_value.rev.return_value = "old"
        git.return_value.changed.return_value = ["small_list.json"]
        owed = B.planned_list_owed("unused", "Mod", tests, {"check": row}, "new")
        check(owed == {}, "planned list accepts the matching other install: %s" % owed)
        walk = dict(row)
        check(B.judge_row("check", tests[0][1], row, walk, tiers)[0],
              "visit and planned list agree when the home tier is refused")
        tiers.others = lambda t: [("ArchSmall", None, "also missing")]
        owed = B.planned_list_owed("unused", "Mod", tests, {"check": row}, "new")
        check("check" in owed and "also missing" in owed["check"],
              "a tier refused by every install still owes the row and says why: %s" % owed)


def t_nested_walk_does_not_stamp():
    """A homed member's forecast must not add files to the enclosing composed build."""
    with tempfile.TemporaryDirectory() as tmp:
        mods = os.path.join(tmp, "Mods")
        shell = os.path.join(mods, "RimMandrake.Biomes")
        member = os.path.join(shell, "Biomes", "Home")
        write(os.path.join(member, "Defs", "x.xml"), "<Defs/>")
        before = B.deployed_hash(shell)
        with patch.dict(os.environ, {}, clear=True), patch.object(B, "_foreign_checkout", return_value=False), \
                patch.object(B, "_mod_folder", return_value=("member", member)):
            first = B.walk_build(B.REPO, "Homed", None, host=B.WALK_HOST, mods_dir=mods,
                                 version_txt=os.path.join(tmp, "Version.txt"), deploy_stamp=True)
            write(os.path.join(member, "Defs", "x.xml"), "<Defs>changed</Defs>")
            second = B.walk_build(B.REPO, "Homed", None, host=B.WALK_HOST, mods_dir=mods,
                                  version_txt=os.path.join(tmp, "Version.txt"), deploy_stamp=True)
        check(not os.path.exists(B._deploy_stamp(member)) and not os.path.exists(B._deploy_stamp(member) + ".lock"),
              "nested member tick writes zero files into its composed parent")
        check(first["mod_hash"] != second["mod_hash"], "nested member forecast sees the next deployed bytes")
        write(os.path.join(member, "Defs", "x.xml"), "<Defs/>")
        check(B.deployed_hash(shell) == before, "a member forecast preserves the composed folder hash")


def _old_last_rows(rows):
    return {r.get("test") or r.get("id"): r for r in rows or [] if r.get("test") or r.get("id")}


def _field_ignored(field, real=B.judge_row):
    """judge_row that never compares one field: the row is given the walk's own (a missing field stays missing)."""
    def f(test, spec, r, walk, tiers, relation=None):
        r = dict(r, **{field: walk.get(field)}) if r and r.get(field) else r
        return real(test, spec, r, walk, tiers, relation)
    return f


def t_transient_walk_and_stat_enomem_retried():
    """RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_SIXTEEN (measured 2026-12-14 00:03 PST): drvfs raised
    [Errno 12] Cannot allocate memory during os.scandir on Biomes/FloodedCanyon/Defs/GameConditionDefs inside
    build_match._files, which had no retry (only _digest_file retried). Every directory walk, stat, and metadata
    read in deployed hashing retries TRANSIENT_READ; persistent ENOMEM marks walk_build could_not_look."""
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "repo")
        mods_dir = os.path.join(tmp, "Mods")
        d = os.path.join(mods_dir, "RimMandrake.Biomes")
        sub = os.path.join(d, "Biomes", "FloodedCanyon", "Defs", "GameConditionDefs")
        write(os.path.join(root, "src", "RimMandrake", "TestMod", "About", "About.xml"), ABOUT % "mandrake.rm.testmod")
        write(os.path.join(d, "About", "About.xml"), ABOUT % "mandrake.rm.testmod")
        target = os.path.join(sub, "cond.xml")
        write(target, "<Defs/>")
        vt = os.path.join(tmp, "Version.txt")
        write(vt, "1.6.4871 rev590\n")
        sv = os.path.join(tmp, "walk.rws")
        write(sv, "<?xml version=\"1.0\"?>\n<savegame><meta><gameVersion>1.6.4871 rev590</gameVersion>"
                  "<modIds><li>ludeon.rimworld</li><li>mandrake.rm.testmod</li></modIds></meta></savegame>\n")
        cache = os.path.join(tmp, "cache")
        expected = B.deployed_hash(d)
        check(bool(expected and expected.startswith("sha256:")), "baseline deployed_hash succeeds")

        real_scandir = os.scandir
        scandir_fails = {"n": 1}

        def flaky_scandir(path):
            if os.path.abspath(str(path)) == os.path.abspath(sub) and scandir_fails["n"] > 0:
                scandir_fails["n"] -= 1
                raise OSError(errno.ENOMEM, "Cannot allocate memory", path)
            return real_scandir(path)

        with patch.object(B.os, "scandir", side_effect=flaky_scandir), patch.object(B, "RETRY_PAUSE_S", 0):
            got = B.deployed_hash(d)
        check(got == expected and scandir_fails["n"] == 0,
              "transient ENOMEM in _files os.scandir is retried and returns the same hash (%s)" % (got,))

        real_stat = os.stat
        stat_fails = {"dir": 1, "file": 1}

        def flaky_stat(path, *a, **kw):
            ap = os.path.abspath(str(path))
            if ap == os.path.abspath(d) and stat_fails["dir"] > 0:
                stat_fails["dir"] -= 1
                raise OSError(errno.ENOMEM, "Cannot allocate memory", path)
            if ap == os.path.abspath(target) and stat_fails["file"] > 0:
                stat_fails["file"] -= 1
                raise OSError(errno.ENOMEM, "Cannot allocate memory", path)
            return real_stat(path, *a, **kw)

        with patch.object(B.os, "stat", side_effect=flaky_stat), patch.object(B, "RETRY_PAUSE_S", 0):
            got2, err2 = B.deployed_hash_why(d, cache_dir=cache)
        check(got2 == expected and err2 is None and stat_fails == {"dir": 0, "file": 0},
              "transient ENOMEM on folder/file os.stat is retried and never reads as 'no folder' (%s, %s)" % (got2, err2))

        def always_enomem(path):
            if os.path.abspath(str(path)) == os.path.abspath(sub):
                raise OSError(errno.ENOMEM, "Cannot allocate memory", path)
            return real_scandir(path)

        with patch.object(B.os, "scandir", side_effect=always_enomem), patch.object(B, "RETRY_PAUSE_S", 0):
            wb = B.walk_build(root, "TestMod", sv, host="Archmagi", mods_dir=mods_dir, version_txt=vt)
        check(wb.get("could_not_look") is True and wb.get("why") and "could not be read" in " ".join(wb["why"]),
              "persistent ENOMEM in walk_build sets could_not_look while keeping readable why (%s)" % (wb,))

        def always_eacces(path):
            if os.path.abspath(str(path)) == os.path.abspath(sub):
                raise PermissionError(errno.EACCES, "Permission denied", path)
            return real_scandir(path)

        with patch.object(B.os, "scandir", side_effect=always_eacces), patch.object(B, "RETRY_PAUSE_S", 0):
            wb_perm = B.walk_build(root, "TestMod", sv, host="Archmagi", mods_dir=mods_dir, version_txt=vt)
        check(not wb_perm.get("could_not_look") and wb_perm.get("why") and "could not be read" in " ".join(wb_perm["why"]),
              "non-ENOMEM OSError (EACCES) in walk_build is not could_not_look (%s)" % (wb_perm,))

        h_miss, err_miss = B.deployed_hash_why(os.path.join(tmp, "no_such_dir"))
        check(h_miss is None and err_miss == "no folder",
              "a missing folder still returns (None, 'no folder'): %r" % ((h_miss, err_miss),))


MUTANTS = {
    "links_and_errors_skipped": lambda: setattr(B, "_files", _old_files),
    "cache_key_size_mtime": lambda: setattr(B, "_cache_key", _old_key),
    "aliases_cut": lambda: setattr(B, "_files", _seen_once_files),
    "standalone_before_composed": lambda: setattr(B, "_mod_folder", _standalone_first),
    "key_newline_ambiguous": lambda: setattr(B, "_cache_key", _newline_key),
    "any_file_read": lambda: setattr(B, "_digest_file", _any_file_digest),
    "cycle_by_path_string": lambda: setattr(B, "_files", _path_chain_files),
    "composed_falls_back": lambda: setattr(B, "_mod_folder", _fallback_mod_folder),
    "standin_on_real_repo": lambda: setattr(B, "_standin_refused", lambda root: False),
    "standin_by_path_only": lambda: setattr(
        B, "_standin_refused", lambda root: os.path.realpath(root) == os.path.realpath(B.REPO)),
    "compose_error_ignored": lambda: setattr(B, "composed_into", _compose_error_ignored),
    "cache_write_strict": lambda: setattr(B, "_keep", _strict_keep),
    "foreign_checkout_read": lambda: setattr(B, "_foreign_checkout", lambda root: False),
    "idless_rows_dropped": lambda: setattr(B, "last_rows", _old_last_rows),
    "tier_scans_every_tier": lambda: setattr(B, "_resolve_tier", (lambda o: lambda t, i: o(t, []))(B._resolve_tier)),
    "other_installs_ignored": lambda: setattr(B, "other_tier_match", lambda *a: (None, "")),
    "other_installs_always_match": lambda: setattr(B, "other_tier_match", lambda *a: ("ArchSmall", "")),
    "home_refusal_is_final": lambda: setattr(B, "home_refused_tier", lambda *a: (None, None, "")),
    "hash_ignored": lambda: setattr(B, "judge_row", _field_ignored("mod_hash")),
    "build_ignored": lambda: setattr(B, "judge_row", _field_ignored("game_build")),
    "list_as_set": lambda: setattr(B, "same_list", lambda a, b: set(B.norm_list(a)) == set(B.norm_list(b))),
    "full_read_as_minimal": lambda: setattr(B, "is_full", lambda test: False),
    "missing_counts": lambda: setattr(B, "REQUIRED", ()),
    "modsconfig_grepped": lambda: setattr(B, "active_mods", _regex_active),
    "hash_names_only": lambda: setattr(B, "_digest_file", lambda p, h: h),
    "any_host_walks": lambda: setattr(B, "WALK_HOST", None),
    "walk_stamp_ignored": lambda: setattr(B, "_stamped_hash", lambda folder: None),
    "transient_read_not_retried": lambda: setattr(B, "READ_TRIES", 1),
    "unreadable_as_not_deployed": lambda: setattr(
        B, "deployed_hash_why", (lambda o: lambda f, cache_dir=None: (o(f, cache_dir)[0], "no folder"))(B.deployed_hash_why)),
}


def main():
    if "--mutants" in sys.argv:
        bad = []
        for m in MUTANTS:
            try:
                r = subprocess.run([sys.executable, os.path.abspath(__file__), "--mutant", m], capture_output=True,
                                   text=True, timeout=120)
            except subprocess.TimeoutExpired:                   # a mutant that hangs the reading is caught too
                print("ok    mutant %s: hung past 120 s, caught" % m)
                continue
            n = r.stdout.count("\nFAIL") + r.stdout.startswith("FAIL")
            print("%s  mutant %s: exit %d, %d check(s) failed" % ("ok  " if r.returncode == 1 else "FAIL", m,
                                                                   r.returncode, n))
            if r.returncode != 1:
                bad.append(m)
        print("%d of %d mutants caught" % (len(MUTANTS) - len(bad), len(MUTANTS)))
        return 1 if bad else 0
    if "--mutant" in sys.argv:
        MUTANTS[sys.argv[sys.argv.index("--mutant") + 1]]()
    mutants_rc = 0
    if "--mutant" not in sys.argv and "--default" not in sys.argv:
        # the door runs this file bare: the bare run also runs the mutants (RIMMANDRAKE_RUN_SELFTEST_MODES_AT_THE_DOOR)
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--mutants"], capture_output=True, text=True,
                           timeout=900)
        print((r.stdout.strip().splitlines() or ["(no output)"])[-1])
        mutants_rc = 0 if r.returncode == 0 else 1
        if mutants_rc:
            print("FAIL mutants did not all die (exit %d)\n%s" % (r.returncode, r.stdout[-1500:] + r.stderr[-500:]))
    tmp = tempfile.mkdtemp(prefix="build_match_selftest_")
    try:
        t_digest_streams_with_retry_safety()
        t_row_sha_holds_the_test_table_it_ran()
        t_row_sha_holds_another_mods_file_a_check_reads()
        t_check_visit_skips_unused_source_sha()
        t_mod_list_failure_read_once()
        t_visit_rows_read_early_once()
        t_renamed_check_reads_its_old_rows()
        t_list_mate_relation_is_lazy()
        t_planned_list_uses_other_install()
        t_nested_walk_does_not_stamp()
        t_transient_walk_and_stat_enomem_retried()
        io_checks(tmp)
        compare_checks()
        if "--mutant" not in sys.argv:
            cli_checks(tmp)
        if "--mutant" not in sys.argv or "walk_stamp_ignored" in sys.argv:
            tick_walk_checks(tmp)
            t_tick_stamps_plain_deploys()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d checks failed" % (len(FAILS), CASES[0]))
    return 1 if (FAILS or mutants_rc) else 0


if __name__ == "__main__":
    sys.exit(main())
