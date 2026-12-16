#!/usr/bin/env python3
"""selftest_rerun_relation.py: the promises of design/specs/2026-11-21-rerun-only-related/boundary.md, one test of each
promise's name (boundary_check.py), on a throwaway git repository with one planted mod. Item
RIMMANDRAKE_RERUN_ONLY_CHECKS_THE_CHANGE_TOUCHES_NOT_ALL_203.

No test reaches a launcher, a live game, the ledger or the repo's own files: every repository is a temp folder, and
main() checks that infrastructure/state/ledger/events/ is byte-for-byte unchanged after the run.

  --mutate relation_ignored   plants the fault "the build match ignores the relation" (the rule before 2026-11-21:
                              any change to the mod reruns every row); the run must go red
  --mutate parts_untouched    plants "a declared part is never touched"; the run must go red
  --mutate per_commit_reads   plants "a C# file is read and parsed once per commit, not once per content" (the tick's
                              memory grew with the commits its rows stand on, 2026-11-28); the run must go red
  --mutate store_kept         plants "the tick never empties the shared store"; the run must go red
  --mutate all_untouched      plants "the relation says untouched for every check"; the run must go red
"""
import hashlib
import io
import json
import os
os.environ["RM_RELATE_DISK"] = "0"      # the answer kept between processes is off but where a test turns it on (_disk)
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from copy import deepcopy
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_match as BM        # noqa: E402
import rerun_relation as RR     # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import time_budget              # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MOD = "Planted"
FAILS = []
SEEN = []

VALIDATION_0 = '''
ROWS = {"sc_a": ["A_row_one"], "sc_b": ["B_row_one"]}
SHIPPED = {"alpha": "1", "beta": "2"}


def helper_a(x):
    return x + 1


def helper_b(x):
    return x * 2


def scene_a(rows):
    rows.append(("A_row_one", helper_a(1)))


def scene_b(rows):
    rows.append(("B_row_one", helper_b(1)))


def floor_reset():
    return [k for k in SHIPPED]
'''

SCENES_0 = {"scenes": [{"id": "sc_a", "what": "a"}, {"id": "sc_b", "what": "b"}]}


def table(extra=None):
    t = {
        "sc_a": {"id": "sc_a", "kind": "live_minimal", "stage": "6", "tier": "t", "file": "src/RimMandrake/Planted/validation.py",
                 "entry": "scene_a", "reads": ["src/RimMandrake/Planted/Source/A.cs",
                                               "design/concepts/Planted/scenes.json"]},
        "sc_b": {"id": "sc_b", "kind": "live_minimal", "stage": "6", "tier": "t", "file": "src/RimMandrake/Planted/validation.py",
                 "entry": "scene_b", "reads": ["src/RimMandrake/Planted/Defs/B.xml", "src/RimMandrake/Planted/Source/B.cs",
                                               "design/concepts/Planted/scenes.json"]},
        "sc_c": {"id": "sc_c", "kind": "live_minimal", "stage": "6", "tier": "t",
                 "reads": ["src/RimMandrake/Planted/Source/C.cs"]},
        "sc_blank": {"id": "sc_blank", "kind": "live_minimal", "stage": "6", "tier": "t"},
        "sc_whole": {"id": "sc_whole", "kind": "live_minimal", "stage": "6", "tier": "t", "exercises": ["*"]},
        "sc_full": {"id": "sc_full", "kind": "live_full", "stage": "6", "why_full_list": "breadth",
                    "file": "src/RimMandrake/Planted/walk.py"},
    }
    t.update(extra or {})
    return t


class Tree:
    """A throwaway git repository with one mod; commit() returns the commit id."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="rerun_relation_selftest_")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "selftest@example.invalid")
        self.git("config", "user.name", "selftest")
        self.write("src/RimMandrake/Planted/validation.py", VALIDATION_0)
        self.write("src/RimMandrake/Planted/walk.py", "def scene_walk():\n    return 1\n")
        for c in "ABC":
            self.write("src/RimMandrake/Planted/Source/%s.cs" % c, "class %s { int v = 0; }\n" % c)
        self.write("src/RimMandrake/Planted/Defs/B.xml", "<Defs><ThingDef><defName>B</defName></ThingDef></Defs>\n")
        self.write("src/RimMandrake/Planted/Defs/Loose.xml", "<Defs/>\n")
        self.write("src/RimMandrake/Planted/Assemblies/P.dll", "dll0")
        self.write("src/RimMandrake/Planted/Assemblies/P.dll.srchash", "# dll: 0\n00 A.cs\n00 B.cs\n00 C.cs\n")
        self.write("design/concepts/Planted/scenes.json", json.dumps(SCENES_0, indent=1))
        self.set_table(table())
        self.base = self.commit("base")

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root] + list(a), capture_output=True, text=True, timeout=60,
                              check=True).stdout.strip()

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, rel)) as f:
            return f.read()

    def set_table(self, tests):
        self.write("design/concepts/Planted/version/test_table.json", json.dumps({"tests": tests}, indent=1))

    def commit(self, msg):
        self.git("add", "-A", ".")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def edit(self, rel, old, new):
        text = self.read(rel)
        if old not in text:   # a scenario whose edit misses tests an empty change and passes or fails for nothing
            raise AssertionError("edit of %s: %r is not in the file" % (rel, old))
        self.write(rel, text.replace(old, new))

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def relate(tr, rows, tests=None):
    tests = tests or json.loads(tr.read("design/concepts/Planted/version/test_table.json"))["tests"]
    return RR.relate(tr.root, MOD, tests, rows)


def all_rows(sha, tests=None):
    return {t: {"mod_sha": sha} for t in (tests or table())}


def ok(name, cond, why=""):
    SEEN.append(name)
    print("%s  %s%s" % ("ok   " if cond else "FAIL ", name, "" if cond else ": %s" % (why,)))
    if not cond:
        FAILS.append(name)
    return cond


# ---- the promises ---------------------------------------------------------------------------------------------------

def t_declared_paths_are_exercises_reads_and_file():
    paths, whole = RR.declared({"exercises": ["src/X/e.cs"], "reads": ["src/X/r.py", "src/RimMandrake (prose)"],
                                "file": "src/X/f.py"}, "M")
    ok("declared-paths-are-exercises-reads-and-file: all three, a bracketed note cut, a parent of the mod is whole",
       paths == ["src/X/e.cs", "src/X/f.py", "src/X/r.py"] and whole, (paths, whole))
    paths, whole = RR.declared({"reads": ["src/RimMandrake/M/Defs/"]}, "M")
    ok("declared-paths-are-exercises-reads-and-file: a folder covers the files under it, and is not the whole mod",
       RR.covers(paths[0], "src/RimMandrake/M/Defs/a.xml") and not whole, (paths, whole))


def t_untouched_row_counts():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Source/A.cs", "v = 0", "v = 1")
        new = tr.commit("A.cs")
        res = relate(tr, all_rows(tr.base))
        ok("untouched-row-counts: a change to A.cs leaves sc_b and sc_c untouched",
           res["rows"]["sc_b"]["state"] == "untouched" and res["rows"]["sc_c"]["state"] == "untouched", res["rows"])
        # the build match counts the untouched rows though the mod hash moved (the 203 case: red before 2026-11-21)
        walk = {"mod_hash": "sha256:new", "game_build": "1.6", "active_mods": ["x"]}
        last = {t: {"mod_sha": tr.base, "mod_hash": "sha256:old", "game_build": "1.6", "active_mods": ["x"],
                    "tier": "t"} for t in ("sc_a", "sc_b")}
        tests = [(t, table()[t]) for t in ("sc_a", "sc_b")]
        bm = BM.compare(tests, last, walk, lambda t: (["x"], None), relation=res)
        ok("untouched-row-counts: the build match counts sc_b on the new build and reruns only sc_a",
           bm["rerun"] == ["sc_a"] and bm["rows"]["sc_b"]["counts"], (bm["rerun"], bm["rows"]))
        del new
    finally:
        tr.close()


def t_touched_check_reruns():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Source/A.cs", "v = 0", "v = 1")
        tr.edit("src/RimMandrake/Planted/Defs/B.xml", "<defName>B</defName>", "<defName>B2</defName>")
        tr.commit("A.cs and B.xml")
        res = relate(tr, all_rows(tr.base))
        touched = sorted(res["touched"])
        ok("touched-check-reruns: a change to one C# file and one def reruns only the checks that declare them "
           "(and the whole-mod ones)", touched == ["sc_a", "sc_b", "sc_full", "sc_whole"], touched)
    finally:
        tr.close()
    # a path declared beside the table (version/exercises.json) outside the mod's folders is in the change too:
    # FlowWorks, 2026-11-28, 22 in-game checks declare the bridge file JawaBenchFlowWorksTools.cs there, and its change
    # c9c9f55530 read untouched for 20 of them, because the change was listed under the table's own paths only
    tr = Tree()
    try:
        bridge = "src/RimMandrake/bridgetools/Bench/BenchTools.cs"
        tr.write(bridge, "class BenchTools { int v = 0; }\n")
        tr.write(RR.DECLARATIONS % MOD, json.dumps({"checks": {"sc_c": [bridge]}}))
        tr.commit("bridge tool")
        old = tr.git("rev-parse", "HEAD")
        tr.edit(bridge, "v = 0", "v = 1")
        tr.commit("bridge tool changed")
        res = relate(tr, all_rows(old))
        ok("touched-check-reruns: a change to a file only exercises.json declares, outside the mod, reruns its check",
           res["rows"]["sc_c"]["state"] == "touched" and res["rows"]["sc_a"]["state"] == "untouched",
           (res["rows"]["sc_c"], res["rows"]["sc_a"]["state"]))
    finally:
        tr.close()


def t_undeclared_change_reruns_nothing_and_is_listed():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Defs/Loose.xml", "<Defs/>", "<Defs><X/></Defs>")
        tr.commit("loose")
        res = relate(tr, all_rows(tr.base))
        part = sorted(set(res["touched"]) - {"sc_whole", "sc_full"})
        ok("undeclared-change-reruns-nothing-and-is-listed: no declared check reruns, the file is listed",
           part == [] and res["undeclared"] == ["src/RimMandrake/Planted/Defs/Loose.xml"], (part, res["undeclared"]))
    finally:
        tr.close()


def t_shipped_csharp_reruns_the_live_checks_that_name_none():
    name = "shipped-csharp-reruns-the-live-checks-that-name-none"
    stamp = "# project: RimMandrake/Planted/Source/P.csproj\n# dll: %s\n%s A.cs\n00 B.cs\n00 C.cs\n"
    src = "src/RimMandrake/Planted/"
    extra = {
        # the Pyrelands shape: a scene script and scenes.json, no C# anywhere
        "sc_py": {"id": "sc_py", "kind": "live_minimal", "stage": "6", "tier": "t", "file": src + "validation.py",
                  "entry": "scene_a", "reads": [src + "validation.py", "design/concepts/Planted/scenes.json"]},
        "sc_def": {"id": "sc_def", "kind": "live_minimal", "stage": "6", "tier": "t", "reads": [src + "Defs/B.xml"]},
        "sc_folder": {"id": "sc_folder", "kind": "live_minimal", "stage": "6", "tier": "t", "reads": [src + "Source/Kernel/"]},
        "sc_selftest": {"id": "sc_selftest", "kind": "live_minimal", "stage": "6", "tier": "t",
                        "reads": [src + "Source/SelfTest/T.cs"]},
        "off_py": {"id": "off_py", "kind": "offline", "stage": "3", "file": src + "validation.py", "entry": "scene_a"},
    }

    def tree():
        tr = Tree()
        tr.write(src + "Source/P.csproj", "<Project/>\n")
        tr.write(src + "Source/Kernel/K.cs", "class K { int v = 0; }\n")
        tr.write(src + "Source/SelfTest/T.csproj", "<Project/>\n")
        tr.write(src + "Source/SelfTest/T.cs", "class T { int v = 0; }\n")
        tr.write(src + "Assemblies/P.dll.srchash", stamp % ("0", "00") + "00 Kernel/K.cs\n")
        tr.set_table(table(extra))
        return tr, tr.commit("the planted mod, its project and its offline program")

    def read(*edits):
        tr, base = tree()
        try:
            for rel, a, b in edits:
                tr.edit(rel, a, b)
            tr.commit("the change")
            return relate(tr, all_rows(base, table(extra)))
        finally:
            tr.close()

    res = read((src + "Source/A.cs", "v = 0", "v = 1"))
    un = sorted(set(res["unreadable"]) - {"sc_blank"})
    ok(name + ": a C# change reruns every live check that names no shipped C# (a def check and a check that names only "
       "an offline program among them), and no offline check", un == ["sc_def", "sc_py", "sc_selftest"] and
       res["rows"]["off_py"]["state"] == "untouched", (un, res["rows"]["off_py"]))
    ok(name + ": a check that names other C#, by file or by folder, keeps its own answer",
       all(res["rows"][t]["state"] == "untouched" for t in ("sc_b", "sc_c", "sc_folder"))
       and res["rows"]["sc_a"]["state"] == "touched", res["rows"])
    ok(name + ": the reading names the changed C#", res["rows"]["sc_py"]["files"] == [src + "Source/A.cs"] and
       "Source/A.cs" in res["rows"]["sc_py"]["why"], res["rows"]["sc_py"])
    res = read((src + "Source/SelfTest/T.cs", "v = 0", "v = 1"), (src + "Defs/Loose.xml", "<Defs/>", "<Defs><X/></Defs>"))
    un = sorted(set(res["unreadable"]) - {"sc_blank"})
    ok(name + ": an offline program and a def nobody declares rerun no live check", un == [] and all(
       res["rows"][t]["state"] == "untouched" for t in ("sc_py", "sc_b", "sc_def")), (un, res["rows"]))
    res = read((src + "validation.py", "def scene_b(rows):", "def scene_b(rows, x=1):"))
    ok(name + ": a scene-script change reruns only the check that reaches it", res["rows"]["sc_py"]["state"] ==
       "untouched" and res["rows"]["sc_b"]["state"] == "touched", (res["rows"]["sc_py"], res["rows"]["sc_b"]))
    # a declaration in exercises.json makes the relation readable again
    tr, base = tree()
    try:
        tr.write("design/concepts/Planted/version/exercises.json", json.dumps({"checks": {"sc_py": [src + "Source/B.cs"]}}))
        base = tr.commit("declared")
        tr.edit(src + "Source/A.cs", "v = 0", "v = 1")
        tr.commit("A.cs")
        res = relate(tr, all_rows(base, table(extra)))
        ok(name + ": a declared check is related by its declaration", res["rows"]["sc_py"]["state"] == "untouched" and
           res["rows"]["sc_def"]["state"] == "unreadable", (res["rows"]["sc_py"], res["rows"]["sc_def"]))
    finally:
        tr.close()


def t_rebuilt_dll_relates_by_its_srchash():
    name = "rebuilt-dll-relates-by-its-srchash"
    src = "src/RimMandrake/Planted/"
    live_def = {"sc_def": {"id": "sc_def", "kind": "live_minimal", "stage": "6", "tier": "t", "reads": [src + "Defs/B.xml"]}}
    tr = Tree()
    try:
        tr.set_table(table(live_def))
        tr.base = tr.commit("a check that names no C#")
        tr.write(src + "Assemblies/P.dll", "dll1")
        tr.write(src + "Assemblies/P.dll.srchash", "# dll: 1\n11 A.cs\n00 B.cs\n00 C.cs\n")
        tr.commit("the DLL rebuilt from source that landed before")
        res = relate(tr, all_rows(tr.base, table(live_def)))
        ok(name + ": the check that declares the recompiled file reruns, and so does the live check that names no C#; "
           "the check on another file does not", res["rows"]["sc_a"]["state"] == "touched" and
           res["rows"]["sc_def"]["state"] == "unreadable" and res["rows"]["sc_c"]["state"] == "untouched", res["rows"])
    finally:
        tr.close()
    tr = Tree()
    try:
        tr.set_table(table(live_def))
        tr.base = tr.commit("a check that names no C#")
        tr.write(src + "Assemblies/P.dll", "dll1")
        tr.write(src + "Assemblies/P.dll.srchash", "# dll: 1\n00 A.cs\n00 B.cs\n00 C.cs\n")
        tr.commit("the DLL rebuilt, no source moved")
        res = relate(tr, all_rows(tr.base, table(live_def)))
        ok(name + ": a rebuild of the same source touches no part check", all(
            res["rows"][t]["state"] == "untouched" for t in ("sc_a", "sc_b", "sc_c", "sc_def")), res["rows"])
    finally:
        tr.close()
    # the recompiled file's text changed too, but OLD's DLL was built from text older than OLD's (Rain edited, not
    # rebuilt): the DLL moved in Rain as well as Fire, so the member reading of OLD..NEW text must not hide Rain
    ck = {"rain": [H + "::Rain"], "fire": [H + "::Fire"]}
    for stale in (True, False):
        tr, base, tests = _part_tree(ck)
        try:
            def rebuild(n):
                tr.write(src + "Assemblies/P.dll", "dll%d" % n)
                tr.write(src + "Assemblies/P.dll.srchash", "# dll: %d\n00 A.cs\n00 B.cs\n00 C.cs\n%s H.cs\n00 S.cs\n" % (
                    n, hashlib.sha256(tr.read(H).encode("utf-8")).hexdigest()))
            rebuild(1)
            old = tr.commit("the DLL built from the text it holds")
            if stale:
                tr.edit(H, "return Settings.beta;", "return Settings.beta + 1;")
                old = tr.commit("Rain edited, not rebuilt")
            tr.edit(H, "return 1;", "return 2;")
            rebuild(2)
            tr.commit("Fire edited and rebuilt")
            got = _states(relate(tr, all_rows(old, tests), tests), ck)
            want = {"rain": "touched" if stale else "untouched", "fire": "touched"}
            ok(name + (": a recompiled file whose text at OLD is not the text OLD's DLL was built from relates whole"
                       if stale else ": a recompiled file whose DLL held its text at both commits relates by its members"),
               got == want, {"got": got, "want": want})
        finally:
            tr.close()


def t_unreadable_relation_reruns_alone():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Defs/Loose.xml", "<Defs/>", "<Defs><X/></Defs>")
        tr.commit("loose")
        rows = all_rows(tr.base)
        rows["sc_c"] = {"mod_sha": "0123456789abcdef"}              # a commit git cannot resolve
        res = relate(tr, rows)
        ok("unreadable-relation-reruns-alone: a check that declares nothing, and a row on an unknown commit, are "
           "unreadable; the others keep their answers",
           sorted(res["unreadable"]) == ["sc_blank", "sc_c"] and res["rows"]["sc_a"]["state"] == "untouched"
           and res["rows"]["sc_b"]["state"] == "untouched", (res["unreadable"], res["rows"]))
    finally:
        tr.close()


def t_whole_mod_check_reruns_on_any_change():
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/Assemblies/P.dll", "dll1")
        tr.commit("dll only")
        res = relate(tr, all_rows(tr.base))
        ok("whole-mod-check-reruns-on-any-change: a DLL-only change reruns the whole-mod and full-list checks only",
           sorted(res["touched"]) == ["sc_full", "sc_whole"], res["touched"])
    finally:
        tr.close()


def t_whole_mod_check_skips_hashignored():
    """A change only to files the mod's .hashignore lists (they never ship; the deployed mod_hash does not move) reruns no
    whole-mod or full-list check; the same change beside a shipped file still does (GSS in-game visit 3, 2026-11-21:
    three review/ docs sent his full-list walk back on an unchanged mod_hash)."""
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/.hashignore", "# never ships\nreview\nart_*\n")
        tr.write("src/RimMandrake/Planted/review/KEYSHEET.md", "v0\n")
        base = tr.commit("hashignore + review doc")
        tr.write("src/RimMandrake/Planted/review/KEYSHEET.md", "v1\n")
        tr.write("src/RimMandrake/Planted/art_source_a.psd", "x\n")
        tr.commit("review doc and art source only")
        res = relate(tr, all_rows(base))
        ok("whole-mod-check-skips-hashignored: a change only under .hashignore paths reruns no whole-mod or full-list "
           "check", not set(res["touched"]) & {"sc_full", "sc_whole"}, res["touched"])
        tr.write("src/RimMandrake/Planted/Defs/Loose.xml", "<Defs><!-- shipped --></Defs>\n")
        tr.commit("a shipped def beside it")
        res = relate(tr, all_rows(base))
        ok("whole-mod-check-skips-hashignored: a shipped file beside the ignored ones still reruns both",
           {"sc_full", "sc_whole"} <= set(res["touched"]), res["touched"])
    finally:
        tr.close()
    # a check's own script is never skipped: Explosive Knockback visit 5 (2026-11-23), its walk's validation.py never ships
    # and voided the barrage row that never reads it; ignored, it must still rerun the walk that does
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/.hashignore", "walk.py\nselftest_*\n")
        tr.write("src/RimMandrake/Planted/walk.py", "v = 0\n")
        base = tr.commit("walk.py ignored")
        tr.write("src/RimMandrake/Planted/walk.py", "v = 1\n")
        tr.commit("the full-list check's own script")
        res = relate(tr, all_rows(base))
        ok("whole-mod-check-skips-hashignored: an ignored script reruns the check that declares it, and only that one",
           set(res["touched"]) & {"sc_full", "sc_whole"} == {"sc_full"}, res["touched"])
    finally:
        tr.close()


def t_media_bytes_alone_touch_no_whole_mod_check():
    """An art change is judged as pictures (owner, 2026-11-30: "ONLY grabbing images from art changes rather than
    validating whole bars"): new bytes of a texture or sound that was there and stays there rerun no whole-mod or
    full-list check; the checks that declare the file or its folder still rerun. A media file added, removed or renamed
    reruns them, since a def may now name a path that is missing or a new one. GSS 0.3.0, 2026-11-30: a planted change
    of Aerial/Insulator.png reran sc_save_reload_wire_down and P_Z_log_budget, so the whole live proof_all."""
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/Textures/Planted/Lamp.png", "png0")
        tr.write("src/RimMandrake/Planted/Sounds/Hum.ogg", "ogg0")
        tests = table({"sc_art": {"id": "sc_art", "kind": "live_minimal", "stage": "6", "tier": "t",
                                  "reads": ["src/RimMandrake/Planted/Textures/"]}})
        tr.set_table(tests)
        base = tr.commit("art")
        tr.write("src/RimMandrake/Planted/Textures/Planted/Lamp.png", "png1")
        tr.write("src/RimMandrake/Planted/Sounds/Hum.ogg", "ogg1")
        tr.commit("new bytes of two media files")
        res = relate(tr, all_rows(base, tests), tests)
        ok("media-bytes-alone-touch-no-whole-mod-check: new bytes of a texture and a sound rerun only the check that "
           "declares the texture's folder", sorted(res["touched"]) == ["sc_art"], res["touched"])
        tr.write("src/RimMandrake/Planted/Textures/Planted/Lamp_east.png", "png2")
        tr.commit("a texture added")
        res = relate(tr, all_rows(base, tests), tests)
        ok("media-bytes-alone-touch-no-whole-mod-check: an added texture reruns the whole-mod and full-list checks",
           sorted(res["touched"]) == ["sc_art", "sc_full", "sc_whole"], res["touched"])
        mid = tr.git("rev-parse", "HEAD")
        tr.git("rm", "-q", "src/RimMandrake/Planted/Sounds/Hum.ogg")
        tr.commit("a sound removed")
        res = relate(tr, all_rows(mid, tests), tests)
        ok("media-bytes-alone-touch-no-whole-mod-check: a removed sound reruns the whole-mod and full-list checks",
           sorted(res["touched"]) == ["sc_full", "sc_whole"], res["touched"])
        tr.write("src/RimMandrake/Planted/Textures/Planted/Lamp.png", "png3")
        tr.write("src/RimMandrake/Planted/Defs/Loose.xml", "<Defs><!-- shipped --></Defs>\n")
        last = tr.git("rev-parse", "HEAD")
        tr.commit("texture bytes beside a def")
        res = relate(tr, all_rows(last, tests), tests)
        ok("media-bytes-alone-touch-no-whole-mod-check: texture bytes beside a shipped def still rerun both",
           sorted(res["touched"]) == ["sc_art", "sc_full", "sc_whole"], res["touched"])
    finally:
        tr.close()


def t_csharp_relates_by_source_file():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Source/C.cs", "v = 0", "v = 2")
        tr.write("src/RimMandrake/Planted/Assemblies/P.dll", "dll2")
        tr.write("src/RimMandrake/Planted/Assemblies/P.dll.srchash", "# dll: 2\n00 A.cs\n00 B.cs\n11 C.cs\n")
        tr.commit("C.cs, rebuilt")
        res = relate(tr, all_rows(tr.base))
        part = sorted(set(res["touched"]) - {"sc_whole", "sc_full"})
        ok("csharp-relates-by-source-file: C.cs reruns sc_c alone; the DLL and .srchash touch nothing by themselves",
           part == ["sc_c"] and not res["undeclared"], (part, res["undeclared"]))
    finally:
        tr.close()


PROOF_CS = '''using System;
using System.Collections.Generic;
namespace Planted
{
    public static partial class Proof
    {
        private sealed class Scene
        {
            public string name;
            public int a;
        }

        private static readonly Dictionary<string, Scene> scenes = new Dictionary<string, Scene>();
        internal static readonly HashSet<int> NoHarm = new HashSet<int>();

        public static string Stage(string arg)
        {
            var s = new Scene { name = arg };
            scenes[arg] = s;
            return Build(s);
        }

        private static int Helper(int x) => x + 1;

        private static string Build(Scene s)
        {
            switch (s.name)
            {
                case "alpha":
                    s.a = Helper(1);
                    return "A";
                case "beta":
                    // a comment with { a brace
                    if (NoHarm.Contains(7)) { return "B{" + '}'; }
                    return @"B "" {";
                case "gamma":
                    goto case "beta";
                case "reset":
                    scenes.Clear();
                    return "R";
            }
            return null;
        }
    }
}
'''

PROOF_OTHER_CS = "namespace Planted { public static class Other { public static int Use() => 1; } }\n"


def _proof_tests():
    f = "src/RimMandrake/Planted/Source/Proof.cs"
    return {k: {"id": k, "kind": "live_minimal", "stage": "6", "tier": "t", "file": f, "entry": e,
                "reads": [f, "src/RimMandrake/Planted/Source/Other.cs"]}
            for k, e in (("sc_alpha", "alpha"), ("sc_beta", "beta"), ("sc_gamma", "gamma"), ("sc_delta", "delta"))}


def _proof_case(edits, other=None):
    """-> the checks owed after the edits [(old, new)] to Proof.cs alone, or the error. other: Other.cs's text at both
    commits (it never changes, so it touches nothing by itself)."""
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/Source/Proof.cs", PROOF_CS)
        tr.write("src/RimMandrake/Planted/Source/Other.cs", other if other is not None else PROOF_OTHER_CS)
        tests = _proof_tests()
        tr.set_table(tests)
        base = tr.commit("proof base")
        for a, b in edits:
            if a not in tr.read("src/RimMandrake/Planted/Source/Proof.cs"):
                return "edit target missing: %r" % a
            tr.edit("src/RimMandrake/Planted/Source/Proof.cs", a, b)
        tr.commit("proof edit")
        res = relate(tr, all_rows(base, tests), tests)
        return sorted(res["touched"] + res["unreadable"])
    finally:
        tr.close()


def t_csharp_relates_by_scene_section():
    """One proof file holds every scene (ExplosiveKnockback RM_KnockbackProof.cs, 2026-11-23: a change to sc_spared's
    case alone sent all 54 scene checks of visit 5 back). Each scenario reads its touched set against the one it owes."""
    allc = ["sc_alpha", "sc_beta", "sc_delta", "sc_gamma"]
    cases = [
        ("an edit inside case beta reruns beta and gamma (goto case beta), and delta (no case of its own)",
         [('return "A";\n                case "beta":\n                    // a comment with { a brace\n'
           '                    if (NoHarm.Contains(7))', 'return "A";\n                case "beta":\n'
           '                    // a comment with { a brace\n                    if (NoHarm.Contains(8))')],
         None, ["sc_beta", "sc_delta", "sc_gamma"]),
        ("a new Scene field that only case alpha uses reruns alpha (and delta)",
         [("public int a;", "public int a;\n            public int b;"),
          ("s.a = Helper(1);", "s.a = Helper(1);\n                    s.b = 2;")], None, ["sc_alpha", "sc_delta"]),
        ("a helper only case alpha calls reruns alpha (and delta)",
         [("x + 1;", "x + 2;")], None, ["sc_alpha", "sc_delta"]),
        ("a comment-only edit inside case beta owes only delta's unanchored source read",
         [("a comment with { a brace", "a comment with no brace")], None, ["sc_delta"]),
        ("the bridge method Stage, called from outside the file, reruns every check",
         [("scenes[arg] = s;", "scenes[arg] = s; s.a = 0;")], None, allc),
        ("a Scene field initializer runs for every scene: every check",
         [("public int a;", "public int a = 3;")], None, allc),
        ("case reset, which no check's entry names, reruns every check",
         [('return "R";', 'return "R2";')], None, allc),
        ("case alpha starts writing a shared static case beta reads: alpha, beta, gamma (and delta)",
         [("s.a = Helper(1);", "s.a = Helper(1);\n                    NoHarm.Add(7);")], None, allc),
        ("a helper another C# file of the mod names reruns every check",
         [("x + 1;", "x + 2;")], "namespace Planted { public static class Other { public static int Use() => "
                                 "Proof.Helper(1); } }\n", allc),
        ("a new public method no check reaches (a bridge entry, called from outside) reruns every check",
         [("x + 1;", "x + 1;\n        public static int Spare() => 2;")], None, allc),
        ("a file that no longer parses (one brace short) relates whole",
         [('return null;\n        }', 'return null;\n')], None, allc),
        ("a using line relates whole", [("using System;\n", "using System;\nusing System.Linq;\n")], None, allc),
    ]
    for why, edits, other, want in cases:
        got = _proof_case(edits, other)
        ok("csharp-relates-by-scene-section: %s" % why, got == want, "got %s, want %s" % (got, want))
    # every .cs file of the repo read on 2026-11-23 (2,646); the six unread ones opened a verbatim string on "" (@""")
    u = RR.cs_units('class K { string v = @""" q"" x"; int w; }\n')
    ok("csharp-relates-by-scene-section: a verbatim string that opens on \"\" (@\"\"\" ...) reads",
       u is not None and "K/w" in u, sorted(u or {}))


AFTER_CS = '''namespace Planted
{
    public static partial class After
    {
        private sealed class Scene { public string name; }

        private static int Ret(int x) => x + 1;
        private static int Brk(int x) => x + 2;
        private static int LaneHelper(int x) => x + 3;
        private static string Lane(Scene s) => "L" + LaneHelper(1);
        private static int Build(string def, int x, string stuff = null) => x;

        private static string Build(Scene s)
        {
            int pre = Ret(0);
            switch (s.name)
            {
                case "ret":
                    return "R" + Ret(pre);
                case "brk":
                    Brk(1);
                    break;
                case "cond":
                    if (pre > 0) return "C";
                    break;
                case "jump":
                    goto case "brk";
                case "loop":
                    yield_like();
                    return "Y";
                case "rec":
                    return Build(new Scene { name = "lane_x" });
                case "place":
                    Build("Wall", 1);
                    Build("Door", 2, "Wood");
                    return "P";
                case "group":
                    System.Func<Scene, string> f = Build;
                    return f(s);
                case "blk":
                {
                    System.Func<int> g = () => { return Ret(2); };
                    return "B" + g();
                }
                case "ifblk":
                    if (pre > 9) { return "I"; }
                    else { Brk(3); }
                    return "J";
                case "blkif":
                {
                    if (pre > 9) { return "K"; }
                }
            }
            if (s.name.StartsWith("lane_"))
            {
                return Lane(s);
            }
            return "unknown " + s.name;
        }

        private static void yield_like() { }
    }
}
'''

LOCALFN_CS = '''namespace Planted
{
    public static partial class After
    {
        private static int LaneHelper(int x) => x + 3;

        private static string Build(string n)
        {
            switch (n)
            {
                case "ret":
                    return Local();
            }
            string Local() { return "L" + LaneHelper(1); }
            return null;
        }
    }
}
'''


def _after_case(text, edits, entries):
    """-> the touched checks after the edits [(old, new)] to After.cs, or the error."""
    f = "src/RimMandrake/Planted/Source/After.cs"
    tr = Tree()
    try:
        tr.write(f, text)
        tests = {"sc_" + e: {"id": "sc_" + e, "kind": "live_minimal", "stage": "6", "tier": "t", "file": f, "entry": e,
                             "reads": [f]} for e in entries}
        tr.set_table(tests)
        base = tr.commit("after base")
        for a, b in edits:
            if a not in tr.read(f):
                return "edit target missing: %r" % a
            tr.edit(f, a, b)
        tr.commit("after edit")
        return sorted(relate(tr, all_rows(base, tests), tests)["touched"])
    finally:
        tr.close()


def t_csharp_code_after_a_switch_runs_when_a_section_falls_out():
    """Code after a method's switch runs for a scene only when its section can end without return or throw
    (ExplosiveKnockback visit 2, 2026-11-26: Build's `if (s.name.StartsWith("settings_sweep_")) return SettingsSweep(s);`
    after the switch sent all 64 scene checks back for a change in SweepLane that only sc_settings_sweep reaches)."""
    ents = ["ret", "brk", "cond", "jump", "loop", "rec", "place", "group", "blk", "ifblk", "blkif"]
    falls = ["sc_blkif", "sc_brk", "sc_cond", "sc_group", "sc_jump", "sc_rec"]
    cases = [
        ("a helper only the code after the switch calls reruns the sections that can fall out or call the method again "
         "(an overload of its name with another count of arguments is no such call; a method group may be)",
         AFTER_CS, [("x + 3;", "x + 4;")], ents, falls),
        ("an edit to the code after the switch reruns the same sections",
         AFTER_CS, [('return "unknown " + s.name;', 'return "unknown: " + s.name;')], ents, falls),
        ("an edit before the switch reruns every section", AFTER_CS, [("int pre = Ret(0);", "int pre = Ret(1);")], ents,
         ["sc_" + e for e in sorted(ents)]),
        ("a helper of the returning section reruns it and the sections that reach it (rec through Build, pre)",
         AFTER_CS, [("x + 1;", "x + 5;")], ents, ["sc_" + e for e in sorted(ents)]),
        ("a local function after the switch, called by a returning section, keeps the code after it in the method",
         LOCALFN_CS, [("x + 3;", "x + 4;")], ["ret"], ["sc_ret"]),
    ]
    for why, text, edits, entries, want in cases:
        got = _after_case(text, edits, entries)
        ok("csharp-code-after-a-switch-runs-when-a-section-falls-out: %s" % why, got == want,
           "got %s, want %s" % (got, want))


VERD_CS = ("namespace Planted\n{\n    public static class Verd\n    {\n        public static int Off(int x) => Deep.In(x);\n"
           "        public static int Other() => 2;\n    }\n}\n")
DEEP_CS = ("namespace Planted\n{\n    public static class Deep\n    {\n        public static int In(int y) => y;\n"
           "        public static int Out() => 4;\n    }\n}\n")
# a type only case beta names; its members carry words case alpha reaches (Off, a, Helper) without the type
PROBE_CS = ("namespace Planted\n{\n    public sealed class Probe : MonoBehaviour\n    {\n        public static int Off;\n"
            "        public static string[] Paths = { \"a\" };\n        public static bool Begin(int n) => n > 0;\n"
            "        public static string Tag() => \"Begin\";\n        public void OnDestroy() { Off = 0; }\n"
            "        public static int Pick(string k)\n        {\n            switch (k)\n            {\n"
            "                case \"Begin\":\n                    return 1;\n            }\n            return 0;\n        }\n"
            "    }\n}\n")
# an offline program of its own project, the shipped DLL not built from it, whose type name case alpha's code holds
SELFTEST_CS = ("namespace PlantedTest\n{\n    internal static class Helper\n    {\n        public static int fail;\n"
               "        public static void Main() { fail = 1; }\n    }\n}\n")


def t_csharp_reads_the_types_it_names():
    """A declared C# file reads the mod's C# files that define the types it names, at either commit (ExplosiveKnockback,
    2026-11-23: RM_KnockbackVerdicts.cs and the partial class's RM_KnockbackProof_StageThree.cs, where sc_frame_probe_check's
    RM_FrameProbe lives, are declared by no check; the whole-file relation had rerun them by the proof file alone)."""
    cases = [
        ("a changed member case alpha calls reruns alpha (and delta, which anchors nowhere)",
         ("int x) => Deep.In(x);", "int x) => Deep.In(x) + 1;"), ["sc_alpha", "sc_delta"], "Verd.cs"),
        ("a changed member of a file the named file names, which case alpha reaches through it, reruns alpha",
         ("int y) => y;", "int y) => y + 1;"), ["sc_alpha", "sc_delta"], "Deep.cs"),
        ("a member of that file nothing reaches reruns delta alone", ("() => 4;", "() => 5;"), ["sc_delta"], "Deep.cs"),
        ("a changed member no check's section calls reruns delta alone", ("() => 2;", "() => 3;"), ["sc_delta"], "Verd.cs"),
        ("a using line in the named file relates whole", ("namespace Planted\n", "using System;\nnamespace Planted\n"),
         ["sc_alpha", "sc_beta", "sc_delta", "sc_gamma"], "Verd.cs"),
        ("a member whose name case alpha holds, of a type case alpha never names, does not rerun alpha",
         ("public static int Off;", "public static int Off = 1;"), ["sc_delta"], "Probe.cs"),
        ("a list element whose value is a word case alpha holds does not rerun alpha", ('{ "a" }', '{ "a2" }'),
         ["sc_delta"], "Probe.cs"),
        ("a method whose string is a word case beta holds is not reached by it", ('=> "Begin";', '=> "Begin" + "!";'),
         ["sc_delta"], "Probe.cs"),
        ("a case section whose label is a word case beta holds is not reached by it", ("return 1;", "return 3;"),
         ["sc_delta"], "Probe.cs"),
        ("an engine-called member reruns the checks that name its type (beta, gamma by goto), not alpha",
         ("{ Off = 0; }", "{ Off = 2; }"), ["sc_beta", "sc_delta", "sc_gamma"], "Probe.cs"),
        ("a file of another C# project than the one the DLL is built from is no file a check names",
         ("{ fail = 1; }", "{ fail = 2; }"), [], "SelfTest/Program.cs"),
    ]
    for why, (a, b), want, name in cases:
        tr = Tree()
        try:
            tr.write("src/RimMandrake/Planted/Source/Proof.cs", PROOF_CS.replace(
                "s.a = Helper(1);", "s.a = Helper(1) + Verd.Off(1);").replace(
                "if (NoHarm.Contains(7))", "if (NoHarm.Contains(7) && Probe.Begin(1))"))
            tr.write("src/RimMandrake/Planted/Source/Probe.cs", PROBE_CS)
            tr.write("src/RimMandrake/Planted/Source/Planted.csproj", "<Project />\n")
            tr.write("src/RimMandrake/Planted/Source/SelfTest/SelfTest.csproj", "<Project />\n")
            tr.write("src/RimMandrake/Planted/Source/SelfTest/Program.cs", SELFTEST_CS)
            tr.write("src/RimMandrake/Planted/Assemblies/Planted.dll.srchash",
                     "# project: RimMandrake/Planted/Source/Planted.csproj\n# dll: 00\n11 Proof.cs\n22 Other.cs\n")
            tr.write("src/RimMandrake/Planted/Source/Other.cs", PROOF_OTHER_CS)
            tr.write("src/RimMandrake/Planted/Source/Verd.cs", VERD_CS)
            tr.write("src/RimMandrake/Planted/Source/Deep.cs", DEEP_CS)
            tests = _proof_tests()
            tr.set_table(tests)
            base = tr.commit("proof base")
            tr.edit("src/RimMandrake/Planted/Source/" + name, a, b)
            tr.commit("verd edit")
            res = relate(tr, all_rows(base, tests), tests)
            got = sorted(res["touched"])
            ok("csharp-reads-the-types-it-names: %s" % why, got == want, "got %s, want %s" % (got, want))
        finally:
            tr.close()


def t_declared_exercises_bound_the_types_named():
    """A check that anchors in no C# (a scene driven from Python) and lists the C# it exercises is related by that list,
    not whole through every file the list's types name (Gimme Some Slack, 2026-11-23: the CordBuilder.cs fix sent 75 more
    rows back, the aerial ones among them, past a declaration written so that it would not: 206 of 206 reran)."""
    src = "src/RimMandrake/Planted/Source/"
    cases = [
        ("a changed type of an undeclared file reruns the check with no list alone", "Verd.cs", ("() => 2;", "() => 3;"),
         ["sc_bare"]),
        ("a using line there reruns the check with no list alone", "Verd.cs",
         ("namespace Planted\n", "using System;\nnamespace Planted\n"), ["sc_bare"]),
        ("a change in the listed file itself reruns both", "Proof.cs", ("Helper(1)", "Helper(2)"), ["sc_bare", "sc_listed"]),
    ]
    for why, name, (a, b), want in cases:
        tr = Tree()
        try:
            tr.write(src + "Proof.cs", PROOF_CS.replace("s.a = Helper(1);", "s.a = Helper(1) + Verd.Off(1);"))
            tr.write(src + "Planted.csproj", "<Project />\n")
            tr.write("src/RimMandrake/Planted/Assemblies/Planted.dll.srchash",
                     "# project: RimMandrake/Planted/Source/Planted.csproj\n# dll: 00\n11 Proof.cs\n")
            tr.write(src + "Verd.cs", VERD_CS)
            tr.write(src + "Deep.cs", DEEP_CS)
            spec = {"kind": "live_minimal", "stage": "6", "tier": "t", "file": "src/RimMandrake/Planted/validation.py",
                    "entry": "no_such_entry"}
            tests = {"sc_listed": dict(spec, id="sc_listed", exercises=[src + "Proof.cs"]),
                     "sc_bare": dict(spec, id="sc_bare", reads=[src + "Proof.cs"])}
            tr.set_table(tests)
            base = tr.commit("listed base")
            tr.edit(src + name, a, b)
            tr.commit("listed edit")
            got = sorted(relate(tr, all_rows(base, tests), tests)["touched"])
            ok("declared-exercises-bound-the-types-named: %s" % why, got == want, "got %s, want %s" % (got, want))
        finally:
            tr.close()


def t_python_relates_by_symbol():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/validation.py", "return x + 1", "return x + 3")
        tr.edit("src/RimMandrake/Planted/validation.py", '"beta": "2"}', '"beta": "2", "gamma": "3"}')
        tr.edit("src/RimMandrake/Planted/validation.py", '"sc_b": ["B_row_one"]}',
                '"sc_b": ["B_row_one"], "sc_new": ["N_row_one"]}')
        tr.commit("helper_a, a new setting, a new scene's rows")
        res = relate(tr, all_rows(tr.base))
        ok("python-relates-by-symbol: a change in helper_a reruns sc_a (scene_a calls it), not sc_b; entries added to "
           "two tables rerun no other check", res["rows"]["sc_a"]["state"] == "touched"
           and res["rows"]["sc_b"]["state"] == "untouched", res["rows"])
    finally:
        tr.close()
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/validation.py", '"beta": "2"}', '"beta": "9"}')
        tr.commit("a shipped value changed")
        tt = table({"sc_floor": {"id": "sc_floor", "kind": "live_minimal", "stage": "6", "tier": "t",
                                 "file": "src/RimMandrake/Planted/validation.py", "entry": "floor_reset"}})
        res = relate(tr, all_rows(tr.base, tt), tests=tt)
        ok("python-relates-by-symbol: a changed entry of a table reruns a check that loops over the whole table",
           res["rows"]["sc_floor"]["state"] == "touched" and res["rows"]["sc_a"]["state"] == "untouched", res["rows"])
    finally:
        tr.close()


SCENES_PY = '''
import helpers as H


def scene_far(rows):
    import lines_proof as LP
    LP.main(["--only", "X"])


def scene_near(rows):
    H.run(rows)
'''

VALID_MAIN_PY = '''
OFFLINE_CALL_S = 600


def offline_gate():
    return OFFLINE_CALL_S


def main():
    return offline_gate()
'''

HELPERS_PY = '''
def run(rows):
    return 1


def main():
    return 2
'''


def t_python_module_attribute_reaches_only_its_module():
    """`M.name` read through `import m as M` reaches `name` in m's own file only; a module outside the declared files
    reaches none of them. (GSS, 2026-11-30: `LP.main(...)` of FlowWorks' lines_proof in scene_rows.py reached
    validation.py's `main`, and through it every offline gate: 52 live checks read touched for a timeout constant.)"""
    tr = Tree()
    try:
        d = "src/RimMandrake/Planted/"
        tr.write(d + "scenes_py.py", SCENES_PY)
        tr.write(d + "valid_main.py", VALID_MAIN_PY)
        tr.write(d + "helpers.py", HELPERS_PY)
        files = [d + "scenes_py.py", d + "valid_main.py", d + "helpers.py"]
        spec = {"kind": "live_minimal", "stage": "6", "tier": "t", "file": d + "scenes_py.py", "reads": files}
        tests = {"sc_far": dict(spec, id="sc_far", entry="scene_far"),
                 "sc_near": dict(spec, id="sc_near", entry="scene_near")}
        tr.set_table(tests)
        base = tr.commit("module attributes")
        tr.edit(d + "valid_main.py", "OFFLINE_CALL_S = 600", "OFFLINE_CALL_S = 6000")
        tr.commit("an offline constant")
        res = relate(tr, all_rows(base, tests), tests)
        ok("python-module-attribute-reaches-only-its-module: an outside module's `main` reaches no declared `main`",
           res["touched"] == [], res["touched"])
        mid = tr.git("rev-parse", "HEAD")
        tr.edit(d + "helpers.py", "return 1", "return 3")
        tr.commit("the helper a scene calls through its module")
        res = relate(tr, all_rows(mid, tests), tests)
        ok("python-module-attribute-reaches-only-its-module: `H.run` reaches run in helpers.py",
           res["touched"] == ["sc_near"], res["touched"])
        mid = tr.git("rev-parse", "HEAD")
        tr.edit(d + "helpers.py", "return 2", "return 4")
        tr.commit("helpers.main, which no scene calls")
        res = relate(tr, all_rows(mid, tests), tests)
        ok("python-module-attribute-reaches-only-its-module: `LP.main` does not reach helpers.main either",
           res["touched"] == [], res["touched"])
    finally:
        tr.close()


def t_python_def_name_is_no_row_id():
    """Pyrelands in-game visit 8: "RM_FurnaceBeast" in a check's own strings read as a row id, so every def of the 7,000-line
    validation.py holding that string was the check's own, and an edit to the walk reran seven other checks."""
    src = ('def scene_a(t):\n    t.spawn("RM_FurnaceBeast")\n    rows("A7_row_one")\n\n\n'
           'def scene_b(t):\n    t.spawn("RM_FurnaceBeast")\n\n\n'
           'def maker(t):\n    rows("A7_row_one")\n')
    got = RR.py_reach({"v.py": RR.py_symbols(src)}, {"scene_a"})["v.py"]
    ok("python_relates_by_symbol: a def naming the same creature is not reached", "scene_b" not in got, sorted(got))
    ok("python_relates_by_symbol: a def writing a row the anchor names still is", "maker" in got, sorted(got))


REGISTER_IDIOM = '''
def scene_a(t):
    return 1


def _register_other():
    spec = importlib.util.spec_from_file_location("other", "other.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.register(suite, types.SimpleNamespace(**globals()))


_register_other()
'''


def t_python_chain_registration_is_the_other_files():
    """Pyrelands in-game visit 8: 077f18f8b0 registered two new chains from a new file by this idiom; the added top-level call
    reads as a changed '<module>', so 32 checks of validation.py reran."""
    with_call, without = RR.py_symbols(REGISTER_IDIOM), RR.py_symbols(REGISTER_IDIOM.replace("\n_register_other()\n", "\n"))
    ok("python_relates_by_symbol: registering another file's chains changes no module-level state",
       "<module>" not in RR.py_changed(without, with_call), sorted(RR.py_changed(without, with_call)))
    ok("python_relates_by_symbol: the registration call is still a symbol of its own",
       "<call _register_other>" in RR.py_changed(without, with_call), sorted(RR.py_changed(without, with_call)))
    loop = REGISTER_IDIOM.replace('    spec = importlib.util.spec_from_file_location("other", "other.py")',
                                  '    for n in ("other", "third"):\n        spec = importlib.util.spec_from_file_location(n, n + ".py")')
    loop = loop.replace("\n    mod = ", "\n        mod = ").replace("\n    spec.l", "\n        spec.l").replace("\n    mod.r", "\n        mod.r")
    ok("python_relates_by_symbol: a loop over two files registered (5411bd360c) changes no module-level state",
       "<module>" not in RR.py_changed(with_call, RR.py_symbols(loop)), sorted(RR.py_changed(with_call, RR.py_symbols(loop))))
    other = REGISTER_IDIOM.replace("    mod.register(suite, types.SimpleNamespace(**globals()))", "    globals()['LIMIT'] = 3")
    a, b = RR.py_symbols(other.replace("\n_register_other()\n", "\n")), RR.py_symbols(other)
    ok("python_relates_by_symbol: a module-level call that does anything else still relates whole",
       "<module>" in RR.py_changed(a, b), sorted(RR.py_changed(a, b)))
    kept = REGISTER_IDIOM.replace("    mod.register(", "    suite.limit = 3\n    mod.register(")
    a, b = RR.py_symbols(kept.replace("\n_register_other()\n", "\n")), RR.py_symbols(kept)
    ok("python_relates_by_symbol: a registration that also sets something still relates whole",
       "<module>" in RR.py_changed(a, b), sorted(RR.py_changed(a, b)))


TUPLE_OLD = '''
def kink_turns(pts):
    return pts


def scene_a(rows):
    rows("A_row_one")
    return 1
'''

TUPLE_NEW = '''
KINK_ARC, KINK_DEG = 0.12, 50.0


def kink_turns(pts):
    return [p for p in pts if p > KINK_ARC]


def scene_a(rows):
    rows("A_row_one")
    return 1
'''


def t_python_tuple_assignment_relates_by_name():
    """GSS 0.3.0, 2026-12-01: `KINK_ARC, KINK_DEG, KINK_STEP, FORCE_NEAR = 0.12, 50.0, 0.02, 0.3` added to validation_aerial.py for
    one new scene read as a changed '<module>', so 175 in-game checks that reach anything in that file reran."""
    a, b = RR.py_symbols(TUPLE_OLD), RR.py_symbols(TUPLE_NEW)
    chg = RR.py_changed(a, b)
    ok("python-tuple-assignment-relates-by-name: names assigned together by a tuple are no module-level state",
       "<module>" not in chg and {"KINK_ARC", "KINK_DEG"} <= chg, sorted(chg))
    c = RR.py_symbols(TUPLE_NEW.replace("0.12, 50.0", "0.12, 45.0"))
    ok("python-tuple-assignment-relates-by-name: a changed value changes its own name only",
       RR.py_changed(b, c) == {"KINK_DEG"}, sorted(RR.py_changed(b, c)))
    got = RR.py_reach({"v.py": b}, {"kink_turns"})["v.py"]
    ok("python-tuple-assignment-relates-by-name: a def that reads one of the names reaches it",
       "KINK_ARC" in got and "KINK_DEG" not in got, sorted(got))
    d, e = (RR.py_symbols(TUPLE_NEW.replace("0.12, 50.0", "limits(%s)" % n)) for n in ("1", "2"))
    ok("python-tuple-assignment-relates-by-name: one value unpacked into several names changes each of them",
       {"KINK_ARC", "KINK_DEG"} <= RR.py_changed(d, e) and "<module>" not in RR.py_changed(d, e), sorted(RR.py_changed(d, e)))
    f, g = (RR.py_symbols(TUPLE_NEW.replace("KINK_ARC, KINK_DEG = 0.12, 50.0", "(KINK_ARC, KINK_DEG), X = %s" % v))
            for v in ("(0.12, 50.0), 1", "(0.12, 45.0), 1"))
    ok("python-tuple-assignment-relates-by-name: a nested target still relates as module-level state",
       "<module>" in RR.py_changed(f, g), sorted(RR.py_changed(f, g)))


DICT_CALL = '''
_MATRIX = {"MX_one": ["leaf_m"]}
ROW_LEAVES = dict(_MATRIX, **{
    "R1_row_one": ["leaf_a"],
    "R2_row_two": ["leaf_b"],
})


def scene_a(rows):
    rows("R1_row_one")


def gate_two(rows):
    rows("R2_row_two")


def all_leaves():
    return sorted(ROW_LEAVES)
'''


def t_python_dict_call_table_relates_by_key():
    """GSS northstar/proof_leaves.py, polish line of 2026-11-30: `ROW_LEAVES = dict(_MATRIX, **{...})` was one symbol whose strings
    held every row id, so a check anchored in it reached every def that writes any row id (validation.py's offline gates)."""
    a = RR.py_symbols(DICT_CALL)
    got = RR.py_reach({"v.py": a}, {"R1_row_one"})["v.py"]
    ok("python-dict-call-table-relates-by-key: a check anchored in one entry does not reach the defs of the other rows",
       "ROW_LEAVES[R1_row_one]" in got and "gate_two" not in got, sorted(got))
    b = RR.py_symbols(DICT_CALL.replace('"R2_row_two": ["leaf_b"]', '"R2_row_two": ["leaf_c"]'))
    ok("python-dict-call-table-relates-by-key: a changed entry changes that entry only",
       RR.py_changed(a, b) == {"ROW_LEAVES[R2_row_two]"}, sorted(RR.py_changed(a, b)))
    whole = RR.py_reach({"v.py": a}, {"all_leaves"})["v.py"]
    ok("python-dict-call-table-relates-by-key: a use of the whole table reaches every entry and the table it copies",
       {"ROW_LEAVES[R1_row_one]", "ROW_LEAVES[R2_row_two]", "_MATRIX[MX_one]"} <= whole, sorted(whole))
    c = RR.py_symbols(DICT_CALL.replace("dict(_MATRIX, **{", "dict(_OTHER, **{"))
    ch = RR.py_changed(a, c)
    ok("python-dict-call-table-relates-by-key: a changed table it copies is a change that a whole-table use reaches, and one entry's "
       "check does not", ch == {"ROW_LEAVES[*]"} and "ROW_LEAVES[*]" in RR.py_reach({"v.py": c}, {"all_leaves"})["v.py"]
       and "ROW_LEAVES[*]" not in RR.py_reach({"v.py": c}, {"R1_row_one"})["v.py"], sorted(ch))


def t_keyed_module_write_follows_its_key():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        tr.write(path, """SCENES = {"a": 0, "b": 0}
SCENES["a"] = 1

def scene_a():
    return SCENES["a"]

def scene_b():
    return SCENES["b"]

def all_scenes():
    return list(SCENES.values())
""")
        tests = {tid: {"file": path, "entry": entry, "kind": "live_minimal"}
                 for tid, entry in (("sc_a", "scene_a"), ("sc_b", "scene_b"), ("sc_all", "all_scenes"))}
        tr.set_table(tests)
        old = tr.commit("two scenes and a registry reader")
        tr.edit(path, 'SCENES["a"] = 1', 'SCENES["a"] = 2')
        tr.commit("change only scene a registration")
        res = relate(tr, all_rows(old, tests), tests)
        ok("keyed-module-write-follows-its-key",
           res["touched"] == ["sc_a", "sc_all"] and res["untouched"] == ["sc_b"], res["rows"])
        tr.write(path, """class Registry(dict):
    def __setitem__(self, key, value):
        super().__setitem__("b", value)

SCENES = {"a": 0, "b": 0}
if True:
    SCENES = Registry(SCENES)
SCENES["a"] = 1

def scene_a():
    return SCENES["a"]

def scene_b():
    return SCENES["b"]

def all_scenes():
    return list(SCENES.values())
""")
        old = tr.commit("the registry is replaced with an effectful mapping")
        tr.edit(path, 'SCENES["a"] = 1', 'SCENES["a"] = 2')
        tr.commit("the apparent write to key a changes key b")
        res = relate(tr, all_rows(old, tests), tests)
        ok("keyed-module-write-follows-its-key: a rebinding keeps the write shared",
           not res["untouched"], res["rows"])
    finally:
        tr.close()


def t_shared_module_effects_still_run():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        tests = {tid: {"file": path, "entry": tid.replace("sc_", "scene_")} for tid in ("sc_a", "sc_b")}
        tr.set_table(tests)
        old = tr.commit("two scene entries")
        tr.write(path, tr.read(path) + "\nglobals().clear()\n")
        tr.commit("opaque shared setup")
        res = relate(tr, all_rows(old, tests), tests)
        ok("shared-module-effects-still-run", not res["untouched"], res["rows"])
        tests_with_walk = dict(tests, sc_walk={"file": "src/RimMandrake/Planted/walk.py", "entry": "scene_walk"})
        tr.set_table(tests_with_walk)
        old = tr.commit("one independent script")
        tr.write(path, "def broken(\n")
        tr.commit("the shared script can no longer be read")
        res = relate(tr, all_rows(old, tests_with_walk))
        ok("shared-module-effects-still-run: parse failure stays local",
           set(res["unreadable"]) == set(tests) and res["untouched"] == ["sc_walk"], res["rows"])
    finally:
        tr.close()


def t_first_version_plans_all_checks():
    import maturation as M
    tr = Tree()
    try:
        tt = {"tests": table()}
        planned, counted = M.ingame_to_run(tr.root, MOD, 1, tt)
        ok("first-version-plans-all-checks",
           set(planned) == {t for t, _ in M.ingame_tests(tt)} and bool(planned) and not counted)
    finally:
        tr.close()


def t_module_docstring_relates_only_to_its_readers():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        tr.write(path, '"""Old usage."""\n\ndef scene_a():\n    return 1\n\n'
                       'def scene_b():\n    return __doc__\n')
        tests = {"sc_" + k: {"file": path, "entry": "scene_" + k} for k in ("a", "b")}
        tr.set_table(tests)
        old = tr.commit("module doc with one reader")
        tr.edit(path, "Old usage.", "New usage.")
        tr.commit("edit the module doc")
        res = relate(tr, all_rows(old, tests), tests)
        ok("module-docstring-relates-only-to-its-readers",
           res["touched"] == ["sc_b"] and res["untouched"] == ["sc_a"], res["rows"])
    finally:
        tr.close()


def t_entry_anchors_in_its_own_file():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        other = "src/RimMandrake/Planted/walk.py"
        tr.write(path, "def main():\n    return 1\n")
        tr.write(other, "def main():\n    return 2\n")
        tests = {
            "sc_a": {"file": path, "entry": "main", "reads": [other]},
            "sc_b": {"file": other, "entry": "main"},
        }
        tr.set_table(tests)
        old = tr.commit("two files each have a main")
        tr.edit(other, "return 2", "return 3")
        tr.commit("change the other main")
        res = relate(tr, all_rows(old, tests), tests)
        ok("entry-anchors-in-its-own-file",
           res["touched"] == ["sc_b"] and res["untouched"] == ["sc_a"], res["rows"])
    finally:
        tr.close()


def t_entry_that_names_its_own_file_is_read_whole():
    """Explosive Knockback in-game visit 3 (2026-12-13): sc_ied_flash_dust declares file proof/ied_flash_dust.py and entry
    "ied_flash_dust.py", the script itself, run whole by its command. An entry that is a file name is no symbol, so the
    seeds reached nothing and an edit of the script's own blasts() read "no readable relation, declare it" (12 checks
    of the mod have this shape). Such a file is the check's own script: every top-level name in it is reached."""
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/proof/flash.py"
        helper = "src/RimMandrake/Planted/proof/helper.py"
        tr.write(helper, "def probe():\n    return 1\n\ndef sibling():\n    return 3\n")
        tr.write(path, '"""Live check."""\n\nimport helper\n\ndef blasts(rb):\n    return helper.probe()\n\n\ndef main():\n    return blasts(None)\n')
        tests = {"sc_flash": {"file": path, "entry": "flash.py", "reads": [path, helper],
                              "command": "python.exe src\\RimMandrake\\Planted\\proof\\flash.py --z 110"}}
        tr.set_table(tests)
        old = tr.commit("a check whose entry is its own file")
        tr.edit(path, "return helper.probe()", "return helper.probe() + 1")
        script_edit = tr.commit("edit the script's own blasts()")
        res = relate(tr, all_rows(old, tests), tests)
        ok("entry-names-its-own-file: an edit of the script's own blasts() sends it back (state %s, want touched; "
           "1 case)" % res["rows"]["sc_flash"]["state"], res["rows"]["sc_flash"]["state"] == "touched", res["rows"])
        tr.edit(helper, "return 3", "return 4")
        sibling_edit = tr.commit("edit an unrelated helper function")
        res = relate(tr, all_rows(script_edit, tests), tests)
        ok("entry-names-its-own-file: an unrelated function in a declared helper leaves the row untouched",
           res["rows"]["sc_flash"]["state"] == "untouched", res["rows"])
        tr.edit(helper, "return 1", "return 2")
        tr.commit("edit the helper function called by blasts")
        res = relate(tr, all_rows(sibling_edit, tests), tests)
        ok("entry-names-its-own-file: a helper called by the script sends the check back",
           res["rows"]["sc_flash"]["state"] == "touched", res["rows"])
    finally:
        tr.close()


GUARDED_0 = """try:
    from modcheck import Suite
except ImportError:
    Suite = None


def helper(t):
    return 1


def other_helper(t):
    return 2


if Suite is not None:
    suite = Suite("Planted")
    LIMIT = 3

    @suite.chain("scene_a")
    def scene_a(t):
        return helper(t) + LIMIT

    @suite.chain("scene_b")
    def scene_b(t):
        return other_helper(t)

    @suite.chain("scene_c")
    def scene_c(t):
        return helper(t)
else:
    suite = None


def main():
    return suite
"""


def t_python_guarded_block_relates_by_name():
    """Scenes defined under `if Suite is not None:` (DirectSun's live_direct_sun_scenes.py, 2026-12-13: a change to two
    scenes read 16 of 18 checks as having no readable relation) relate by name, as top-level defs do."""
    path = "src/RimMandrake/Planted/validation.py"
    tests = {"sc_" + k: {"file": path, "entry": "scene_" + k, "kind": "live_minimal"} for k in "abc"}
    cases = (
        ("one nested scene", [("return other_helper(t)", "return other_helper(t) + 1")], ["sc_b"], ["sc_a", "sc_c"]),
        ("a shared helper", [("    return 1\n", "    return 5\n")], ["sc_a", "sc_c"], ["sc_b"]),
        ("a nested constant", [("LIMIT = 3", "LIMIT = 4")], ["sc_a"], ["sc_b", "sc_c"]),
        ("a new helper one scene calls", [("\n\nif Suite is not None:", "\n\ndef fresh(t):\n    return 9\n\n\n"
                                          "if Suite is not None:"),
                                         ("return other_helper(t)", "return other_helper(t) + fresh(t)")],
         ["sc_b"], ["sc_a", "sc_c"]),
        ("the guard's test", [("if Suite is not None:", "if Suite:")], None, []),
        ("an opaque statement in the block", [("    LIMIT = 3\n", "    LIMIT = 3\n    suite.preconditions = False\n")],
         None, []),
        ("the else branch", [("else:\n    suite = None", "else:\n    suite = object()")], ["sc_a", "sc_b", "sc_c"], []),
        ("a name both branches bind", [('Suite("Planted")', 'Suite("Other")')], ["sc_a", "sc_b", "sc_c"], []),
    )
    for name, edits, touched, untouched in cases:
        tr = Tree()
        try:
            tr.write(path, GUARDED_0)
            tr.set_table(tests)
            old = tr.commit("three scenes under a guard")
            for a, b in edits:
                tr.edit(path, a, b)
            tr.commit(name)
            res = relate(tr, all_rows(old, tests), tests)
            if touched is None:     # the change cannot be related: every check stays owed
                good = not res["untouched"] and not res["touched"]
            else:
                good = res["touched"] == touched and res["untouched"] == untouched and not res["unreadable"]
            ok("python-guarded-block-relates-by-name: %s" % name, good,
               {t: res["rows"][t].get("why") for t in res["rows"]})
        finally:
            tr.close()


def t_own_scene_script_is_read_whole():
    """F1 of the in-game grill (0cff8e86): a scene's own script holds collect()/decide(), which the scene library calls
    by convention, so no name reaches them; an edit there is the check's own edit and sends it back. The shared entry
    file is not an own script: its module docstring stays with its readers."""
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        own = "src/RimMandrake/Planted/scenes/sc_x.py"
        tr.write(path, '"""Old usage."""\n\ndef scene_x():\n    return run_scene("sc_x")\n\n'
                       'def run_scene(name):\n    return name\n')
        tr.write(own, "def collect(rows):\n    return rows\n\ndef decide(rows):\n    return 1\n")
        tests = {"sc_x": {"file": path, "entry": "scene_x", "reads": [own],
                          "command": "python3 %s --scene sc_x" % path},
                 "sc_y": {"file": path, "entry": "scene_x"}}
        tr.set_table(tests)
        old = tr.commit("a scene with its own script")
        tr.edit(own, "return 1", "return 2")
        tr.commit("edit the scene's own decide()")
        res = relate(tr, all_rows(old, tests), tests)
        ok("own-scene-script-is-read-whole: an edit of the scene's own decide() sends it back (worst state %s, want "
           "touched; 1 case)" % res["rows"]["sc_x"]["state"], res["rows"]["sc_x"]["state"] == "touched", res["rows"])
        old = tr.commit("again")
        tr.edit(path, "Old usage.", "New usage.")
        tr.commit("edit the shared entry file's docstring")
        res = relate(tr, all_rows(old, tests), tests)
        ok("own-scene-script-is-read-whole: the entry file its command names is not its own (state %s, want "
           "untouched; 1 case)" % res["rows"]["sc_x"]["state"], res["rows"]["sc_x"]["state"] == "untouched",
           res["rows"])
    finally:
        tr.close()


def t_declaration_edit_relates_under_both_declarations():
    """A table entry whose only change is what it declares (`reads`, `exercises`) is not a changed check: the scene runs
    the same code. It relates under the old and the new declaration together (owner 2026-12-05: no void from the text
    of a table entry)."""
    tr = Tree()
    try:
        t = table()
        t["sc_c"]["reads"] = ["src/RimMandrake/Planted/Source/C.cs", "src/RimMandrake/Planted/Source/B.cs"]
        tr.set_table(t)
        tr.commit("sc_c declares B.cs too")
        res = relate(tr, all_rows(tr.base))
        ok("declaration-edit-relates-under-both-declarations: a new `reads` path that did not change (state %s, want "
           "untouched)" % res["rows"]["sc_c"]["state"], res["rows"]["sc_c"]["state"] == "untouched", res["rows"])
        tr.edit("src/RimMandrake/Planted/Source/B.cs", "v = 0", "v = 1")
        mid = tr.commit("B.cs changed")
        res = relate(tr, all_rows(tr.base))
        ok("declaration-edit-relates-under-both-declarations: a change under the new declaration (state %s, want "
           "touched)" % res["rows"]["sc_c"]["state"], res["rows"]["sc_c"]["state"] == "touched", res["rows"])
        t["sc_c"]["reads"] = ["src/RimMandrake/Planted/Source/B.cs"]
        tr.set_table(t)
        tr.edit("src/RimMandrake/Planted/Source/C.cs", "v = 0", "v = 1")
        tr.commit("sc_c no longer declares C.cs, and C.cs changed")
        res = relate(tr, all_rows(mid))
        ok("declaration-edit-relates-under-both-declarations: a change under the old declaration alone (state %s, "
           "want touched)" % res["rows"]["sc_c"]["state"], res["rows"]["sc_c"]["state"] == "touched", res["rows"])
        t["sc_c"]["command"] = "run sc_c --harder"
        tr.set_table(t)
        tr.commit("sc_c's command")
        res = relate(tr, all_rows(tr.git("rev-parse", "HEAD~1")))
        ok("declaration-edit-relates-under-both-declarations: a run key beyond the declaration still sends it back "
           "(state %s, want touched)" % res["rows"]["sc_c"]["state"], res["rows"]["sc_c"]["state"] == "touched",
           res["rows"])
    finally:
        tr.close()


    tr, _, tests = _part_tree({})
    try:
        tests["sc_a"]["exercises"] = [H + "::Fire"]
        tr.set_table(tests)
        old = tr.commit("sc_a exercises Fire")
        tests["sc_a"]["exercises"] = [H + "::Rain"]
        tr.set_table(tests)
        tr.commit("sc_a now exercises Rain")
        res = relate(tr, all_rows(old, tests), tests)
        ok("declaration-edit-relates-under-both-declarations: changing only the exercised part keeps the row",
           res["rows"]["sc_a"]["state"] == "untouched", res["rows"]["sc_a"])

        tr.edit(H, "return 1;", "return 2;")
        tr.commit("Fire.Spot changed under the old exercise")
        res = relate(tr, all_rows(old, tests), tests)
        ok("declaration-edit-relates-under-both-declarations: a changed member under the old exercise sends it back",
           res["rows"]["sc_a"]["state"] == "touched", res["rows"]["sc_a"])
    finally:
        tr.close()


def t_import_setup_follows_the_scene():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        helper = "src/RimMandrake/Planted/helper.py"
        tr.write(path, "def scene_a():\n    import helper\n    return 1\n\n"
                       "def scene_b():\n    return 2\n")
        tr.write(helper, "print('setup')\n")
        tests = {"sc_" + k: {"file": path, "entry": "scene_" + k} for k in ("a", "b")}
        tr.set_table(tests)
        old = tr.commit("only scene a imports helper")
        tr.edit(helper, "setup", "other setup")
        tr.commit("a change to the helper's setup")
        res = relate(tr, all_rows(old, tests), tests)
        ok("import-setup-follows-the-scene",
           res["unreadable"] == ["sc_a"] and res["untouched"] == ["sc_b"], res["rows"])
        tr.edit(path, "def scene_a():\n    import helper", "import helper\n\ndef scene_a():")
        old = tr.commit("make the import shared")
        tr.write(helper, "def broken(\n")
        tr.commit("shared import does not parse")
        res = relate(tr, all_rows(old, tests), tests)
        ok("import-setup-follows-the-scene: shared import still runs both",
           res["unreadable"] == list(tests), res["rows"])
    finally:
        tr.close()


def t_aliased_import_reaches_its_definition():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/validation.py"
        helper = "src/RimMandrake/Planted/helper.py"
        tr.write(path, "from helper import probe as p\n\n"
                       "def scene_a():\n    return p()\n\n"
                       "def scene_b():\n    return 2\n")
        tr.write(helper, "def probe():\n    return 1\n")
        tests = {"sc_" + k: {"file": path, "entry": "scene_" + k} for k in ("a", "b")}
        tr.set_table(tests)
        old = tr.commit("probe imported under an alias")
        tr.edit(helper, "return 1", "return 3")
        tr.commit("change the probe")
        res = relate(tr, all_rows(old, tests), tests)
        ok("aliased-import-reaches-its-definition",
           res["touched"] == ["sc_a"] and res["untouched"] == ["sc_b"], res["rows"])
    finally:
        tr.close()


def t_csharp_unknown_scope_is_local():
    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/Source/A.cs"
        tests = {
            "sc_a": {"file": path, "entry": "no_member_with_this_name"},
            "sc_b": {"file": "src/RimMandrake/Planted/walk.py", "entry": "scene_walk"},
            "census": {"reads": [path]},
        }
        tr.set_table(tests)
        old = tr.commit("one check has an unanchored C# read")
        tr.edit(path, "int v", "/* field */ int v")
        tr.commit("comment change")
        res = relate(tr, all_rows(old, tests), tests)
        ok("csharp-unknown-scope-is-local: a text reader still sees the comment",
           res["touched"] == ["census"] and res["untouched"] == ["sc_a", "sc_b"], res["rows"])
        tr.edit(path, "v = 0", "v = 1")
        tr.commit("changed field")
        res = relate(tr, all_rows(old, tests), tests)
        ok("csharp-unknown-scope-is-local",
           res["unreadable"] == ["sc_a"] and res["untouched"] == ["sc_b"] and res["touched"] == ["census"], res["rows"])
        tr.write(path, 'class A { string Mode() { return "Power  off"; } }')
        old = tr.commit("a literal with an inner space")
        tr.edit(path, "Power  off", "Power off")
        tr.commit("a literal whose value changes")
        res = relate(tr, all_rows(old, tests), tests)
        ok("csharp-unknown-scope-is-local: a literal value is code", res["unreadable"] == ["sc_a"], res["rows"])
    finally:
        tr.close()


def t_certificate_red_seen_follows_the_entry():
    import judge_certificate as JC

    tr = Tree()
    try:
        path = "src/RimMandrake/Planted/offline.py"
        tests = {tid: {"file": path, "entry": entry, "kind": "offline",
                       "command": "python3 %s %s" % (path, entry)}
                 for tid, entry in (("T_A", "check_a"), ("T_B", "check_b"))}
        tr.write(path, """import sys

def helper():
    return 1

def check_a():
    return helper()

def check_b():
    return 2

if __name__ == "__main__":
    sys.exit({"check_a": check_a, "check_b": check_b}[sys.argv[1]]())
""")
        tr.write("design/concepts/Planted/version/test_table.json", json.dumps({
            "tests": tests, "bars": [{"id": "decided", "proves_at": "4-5", "offline_decides": list(tests)}]}))
        tr.commit("original proof file")
        blob = JC.test_blob(tr.root, tests["T_A"])
        JC._write_evidence(tr.root, MOD, JC.RED_SEEN, {
            t: {"rc": 1, "file": path, "test_blob": blob, "command": s["command"]} for t, s in tests.items()})

        def statuses():
            return {r["test"]: r["status"] for r in JC.certify(tr.root, MOD)["rows"] if r["clause"] == "red_seen"}

        tr.edit(path, "return 2", "return 3")
        got = statuses()
        ok("certificate-red-seen-follows-the-entry", got == {"T_A": "PASS", "T_B": "REFUSED"}, got)
        tr.edit(path, "return 1", "return 4")
        got = statuses()
        ok("certificate-red-seen-follows-the-entry: a helper change refuses its proof",
           got == {"T_A": "REFUSED", "T_B": "REFUSED"}, got)
        tr.edit(path, "return 4", "return 1")
        tr.edit(path, "sys.argv[1]", '"check_b"')
        got = statuses()
        ok("certificate-red-seen-follows-the-entry: a changed dispatcher refuses the proof",
           got == {"T_A": "REFUSED", "T_B": "REFUSED"}, got)

        tr.write(path, """def check_a():
    return 0

def check_b():
    return 0

if __name__ == "__main__":
    raise SystemExit(check_a())
""")
        tests["T_A"]["command"] = ("python3 %s ; PYTHONPATH=%s python3 -c 'from offline import check_b; "
                                   "raise SystemExit(check_b())'" % (path, os.path.dirname(path)))
        tr.write("design/concepts/Planted/version/test_table.json", json.dumps({
            "tests": tests, "bars": [{"id": "decided", "proves_at": "4-5", "offline_decides": list(tests)}]}))
        tr.commit("compound check also invokes a sibling")
        JC._write_evidence(tr.root, MOD, JC.RED_SEEN, {"T_A": {
            "rc": 1, "file": path, "test_blob": JC.test_blob(tr.root, tests["T_A"]),
            "command": tests["T_A"]["command"]}})
        tr.edit(path, "def check_b():\n    return 0", "def check_b():\n    return 1")
        got = statuses()
        ok("certificate-red-seen-follows-the-entry: a compound command needs exact content",
           got["T_A"] == "REFUSED", got)
    finally:
        tr.close()


def t_json_relates_by_entry():
    tr = Tree()
    try:
        s = json.loads(tr.read("design/concepts/Planted/scenes.json"))
        s["scenes"][1]["what"] = "b, restaged"
        tr.write("design/concepts/Planted/scenes.json", json.dumps(s, indent=1))
        tr.commit("sc_b restaged")
        res = relate(tr, all_rows(tr.base))
        ok("json-relates-by-entry: restaging sc_b in scenes.json reruns sc_b, not sc_a",
           res["rows"]["sc_b"]["state"] == "touched" and res["rows"]["sc_a"]["state"] == "untouched", res["rows"])
    finally:
        tr.close()


def t_renamed_scene_is_no_change_to_its_showcase():
    """The user's reword renames a check (check_aliases.json): a showcase entry that lists the scene under its new name is
    not a change to the other scenes that the entry lists. Without the alias file the same edit reruns them."""
    for aliased in (False, True):
        tr = Tree()
        try:
            s = json.loads(tr.read("design/concepts/Planted/scenes.json"))
            s["showcases"] = [{"id": "scene_a", "scenes": ["sc_a", "sc_b"]}]  # a showcase is found by its id: the check's entry
            tr.write("design/concepts/Planted/scenes.json", json.dumps(s, indent=1))
            c1 = tr.commit("a showcase lists sc_a and sc_b")
            s["scenes"][1]["id"] = "sc_b2"
            s["showcases"][0]["scenes"] = ["sc_a", "sc_b2"]
            tr.write("design/concepts/Planted/scenes.json", json.dumps(s, indent=1))
            if aliased:
                tr.write("design/concepts/Planted/version/check_aliases.json",
                         json.dumps({"aliases": {"sc_b": "sc_b2"}}))
            tr.commit("sc_b renamed sc_b2")
            res = relate(tr, all_rows(c1))
            want = "untouched" if aliased else "touched"
            ok("renamed-scene-showcase: sc_a, whose entry is the showcase, reads %s %s the alias file" % (
                want, "with" if aliased else "without"), res["rows"]["sc_a"]["state"] == want, res["rows"]["sc_a"])
        finally:
            tr.close()


def t_spec_change_reruns():
    tr = Tree()
    try:
        t = table()
        t["sc_c"]["command"] = "run sc_c --harder"
        t["sc_a"]["command"] = None
        tr.set_table(t)
        tr.commit("sc_c's command")
        res = relate(tr, all_rows(tr.base))
        ok("spec-change-reruns: a changed command reruns its own check only",
           res["rows"]["sc_c"]["state"] == "touched" and res["rows"]["sc_b"]["state"] == "untouched", res["rows"])
        ok("spec-change-reruns: a trailing note in brackets is the table maker's prose, not a change",
           RR.run_key({"command": "x --scene a   (minimal list; entry ABSENT)"}, "command")
           == RR.run_key({"command": "x --scene a   (minimal list; entry exists)"}, "command"))
    finally:
        tr.close()


def t_rows_from_several_builds():
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/Source/A.cs", "v = 0", "v = 1")
        mid = tr.commit("A.cs")
        tr.edit("src/RimMandrake/Planted/Source/C.cs", "v = 0", "v = 1")
        tr.commit("C.cs")
        rows = all_rows(tr.base)
        rows["sc_a"] = {"mod_sha": mid}                 # sc_a was rerun on the middle build
        res = relate(tr, rows)
        ok("rows-from-several-builds: sc_a's row on the middle build is untouched by C.cs; sc_c's on the base is "
           "touched", res["rows"]["sc_a"]["state"] == "untouched" and res["rows"]["sc_c"]["state"] == "touched",
           res["rows"])
    finally:
        tr.close()


def t_walk_not_the_source_is_one_deploy():
    d = tempfile.mkdtemp(prefix="rerun_relation_walk_")
    try:
        for side, text in (("src/RimMandrake/W", "00 A.cs\n"), ("game/W", "99 A.cs\n")):
            os.makedirs(os.path.join(d, side, "Assemblies"))
            with open(os.path.join(d, side, "Assemblies", "W.dll.srchash"), "w") as f:
                f.write(text)
        deploy, _ = BM.walk_source(d, "W", {"deployed_folder": os.path.join(d, "game", "W")})
        with open(os.path.join(d, "game/W/Assemblies/W.dll.srchash"), "w") as f:
            f.write("00 A.cs\n")
        deploy2, _ = BM.walk_source(d, "W", {"deployed_folder": os.path.join(d, "game", "W")})
        walk = {"mod_hash": "sha256:new", "game_build": "1.6", "active_mods": ["x"]}
        bm = BM.compare([("sc_a", table()["sc_a"])], {"sc_a": {"mod_sha": "abc1234", "mod_hash": "sha256:new",
                                                               "game_build": "1.6", "active_mods": ["x"], "tier": "t"}},
                        walk, lambda t: (["x"], None), relation={"rows": {}}, deploy=deploy)
        ok("walk-not-the-source-is-one-deploy: a stale walk folder names one deploy and reruns no check; a current one "
           "names none", bool(deploy) and "deploy" in deploy and deploy2 is None and bm["rerun"] == []
           and bm["deploy"] == deploy, (deploy, deploy2, bm["rerun"]))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_stale_walk_folder_still_reads_the_source_change():
    """GimmeSomeSlack in-game visit 1, 2026-11-23: the folder still held the rows' build while CordBuilder.cs had changed
    at HEAD; the match read "206 count, 0 to run ... no check reruns for this", and the relation read 206 touched."""
    rows = {t: {"mod_sha": "abc1234", "mod_hash": "sha256:old", "game_build": "1.6", "active_mods": ["x"], "tier": "t"}
            for t in ("sc_a", "sc_b", "sc_c", "sc_d")}
    walk = {"mod_hash": "sha256:old", "game_build": "1.6", "active_mods": ["x"]}
    rel = {"rows": {"sc_a": {"state": "touched", "why": "A.cs", "old": "abc1234"},
                    "sc_b": {"state": "untouched", "why": "", "old": "abc1234"},
                    "sc_c": {"state": "unreadable", "why": "no declared path", "old": "abc1234"}}}
    tests = [(t, dict(table()["sc_a"])) for t in sorted(rows)]
    stale = BM.compare(tests, rows, walk, lambda t: (["x"], None), relation=rel, deploy="deploy it")
    cur = BM.compare(tests, rows, walk, lambda t: (["x"], None), relation=rel, deploy=None)
    ok("stale-walk-folder-still-reads-the-source-change: while a deploy is owed, a row made on the folder's own build "
       "reruns when the change to the source touches it or cannot be read, the others count; a current folder's equal "
       "hash counts every row", stale["rerun"] == ["sc_a", "sc_c"] and cur["rerun"] == [], (stale["rerun"], cur["rerun"]))


def t_tier_list_of_any_install_here_counts():
    """RIMMANDRAKE_READ_TIER_LIST_FROM_EVERY_GAME_INSTALL_HERE (Pyrelands visit 7, 2026-11-23): 37 ArchSmall rows read "to
    run" because the reference came from ArchBig's older About.xml."""
    walk = {"mod_hash": "h", "game_build": "g", "active_mods": ["x"], "why": []}
    r = {"mod_hash": "h", "game_build": "g", "active_mods": ["x", "dep"], "tier": "t", "mod_sha": "s"}

    def tiers(t):
        return ["x"], None
    tiers.others = lambda t: [("ArchSmall", ["x", "dep"], None)]
    yes = BM.judge_row("c", {}, r, walk, tiers)
    no = BM.judge_row("c", {}, dict(r, active_mods=["x", "stray"]), walk, tiers)
    ok("tier-list-of-any-install-here-counts: the list on the other install counts, a list on neither does not",
       yes[0] and "ArchSmall" in yes[1] and not no[0], (yes, no))


def t_mod_list_only_reruns_related_rows():
    import maturation as M

    name = "mod-list-only-reruns-related-rows"
    tr = Tree()
    try:
        d = "design/concepts/Planted/"
        src = "src/RimMandrake/Planted/"
        tr.write(src + "About/About.xml", "<ModMetaData><packageId>test.planted</packageId><modDependencies>"
                 "<li><packageId>test.required</packageId></li></modDependencies></ModMetaData>")
        tr.write(src + "Patches/Target.xml", '<Patch><Operation MayRequire="test.target"/></Patch>')
        tests = {k: dict(table()["sc_full"], id=k) for k in ("a", "b")}
        tests["b"] = dict(tests["b"], kind="live_minimal", why_full_list=None, tier="small", mods=[])
        scenes = [{"id": "a", "mods": ["test.a"]}, {"id": "b"}]
        tr.set_table(tests)
        tr.write(d + "scenes.json", json.dumps({"scenes": scenes}))
        old = tr.commit("the rows' build before the walk switched lists")
        tr.write(d + "version/small_list.json", '{"tier":"small"}')
        tr.commit("the new walk list")
        tt = {"tests": tests}
        base = ["test.planted", "test.required", "test.target"]

        def match(before, after, specs=tt, b_before=None):
            walk = {"mod_hash": "h", "game_build": "g", "active_mods": after, "standin": "planted"}
            rows = {k: dict(test=k, mod_sha=old, mod_hash="h", game_build="g", active_mods=before,
                            tier="small", verdict="PASS", site_checked=True) for k in tests}
            if b_before is not None:
                rows["b"]["active_mods"] = b_before
            tr.write(d + "version/in_game/visit_1/rows.jsonl", "".join(json.dumps(r) + "\n" for r in rows.values()))
            tier = lambda _: (after, "planted new list unreadable" if after is None else None)
            with patch.object(BM, "walk_build", return_value=walk), patch.object(BM, "tier_lister", return_value=tier):
                return BM.check_visit(tr.root, MOD, 1, specs, "planted.rws", cache_dir=None)

        for before, after, owed, label in (
                (base + ["test.unused"], base, [], "dropping only unread mods owes zero rows"),
                (base + ["TEST.A_steam"], base, ["a"], "dropping a read mod owes only its row"),
                (base, base + ["test.a"], ["a"], "joining a read mod owes only its row"),
                (base, base + ["test.unused"], [], "joining only unread mods owes zero rows, including an empty read set"),
                (base, base[1:], ["a", "b"], "each row reads the tested mod"),
                (base, base[:1] + base[2:], ["a", "b"], "each row reads its required mods"),
                (base, base[:-1], ["a", "b"], "each row reads its patch targets"),
                (base, [base[1], base[0], base[2]], ["a", "b"], "reordering the same mods owes both rows")):
            res = match(before, after)
            ok(name + ": " + label, res["rerun"] == owed, "owed %s, expected %s" % (res["rerun"], owed))
        res = match(None, base, b_before=base)
        ok(name + ": unreadable old list owes only its row and says why",
           res["rerun"] == ["a"] and "old mod list" in res["rows"]["a"]["why"], res["rows"])
        res = match([], base, b_before=base)
        ok(name + ": an empty old list is said as empty",
           res["rerun"] == ["a"] and "is empty" in res["rows"]["a"]["why"], res["rows"])
        res = match(base, None)
        ok(name + ": unreadable new list owes rows and says why",
           res["rerun"] == ["a", "b"] and all("list" in x["why"] for x in res["rows"].values()), res["rows"])
        no_mods = dict(tt, tests=dict(tests, b={k: v for k, v in tests["b"].items() if k != "mods"}))
        res = match(base + ["test.unused"], base, no_mods)
        ok(name + ": a check and scene that name no extra mods keep the row of an unread mod", not res["rerun"], res["rows"])
        res = match(base, base[:-1], no_mods)
        ok(name + ": and owe it for a mod that the mod itself reads", res["rerun"] == ["a", "b"], res["rows"])
        match(base + ["test.a"], base)
        with patch.object(BM, "tier_lister", return_value=lambda _: (base, None)):
            wo = M.walk_owed(tr.root, MOD, {"stage": "his_walk"})
            plan = M.ingame_to_run(tr.root, MOD, 2, tt)
        ok(name + ": the tick and next visit owe only the row the list change touches",
           list(wo["owed"]) == ["a"] and "test.a" in wo["owed"]["a"] and plan == (["a"], ["b"]), (wo, plan))
        switched = dict(tests, b=dict(tests["b"], tier="next-small"))
        tr.set_table(switched)
        tr.commit("check b switches to a tier that only drops an unread mod")
        res = match(base + ["test.unused"], base, {"tests": switched})
        with patch.object(BM, "tier_lister", return_value=lambda _: (base, None)):
            plan = M.ingame_to_run(tr.root, MOD, 2, {"tests": switched})
        ok(name + ": switching the named tier keeps a row when its reads are unchanged",
           not res["rerun"] and plan == ([], ["a", "b"]), (res["rerun"], plan))
    finally:
        tr.close()


def t_full_list_is_the_mods_the_game_can_load():
    """RIMMANDRAKE_DROP_UNINSTALLED_MOD_FROM_FULL_LIST_IDENTITY_KOTH (ExplosiveKnockback visit 4, 2026-11-23): ModsConfig named
    koth.isid, which is not installed; the rows listed 315 mods, the save the game wrote 314, and no full row counted."""
    d = tempfile.mkdtemp(prefix="full_list_")
    try:
        cfg, vt = os.path.join(d, "ModsConfig.xml"), os.path.join(d, "Version.txt")
        with open(cfg, "w") as f:
            f.write("<ModsConfigData><activeMods><li>ludeon.rimworld</li><li>Koth.ISID</li><li>A.Mod_steam</li>"
                    "</activeMods></ModsConfigData>")
        with open(vt, "w") as f:
            f.write("1.6.4871 rev590\n")

        def idn(scan, **k):
            return BM.identity(d, "Planted", mods_dir=d, config=cfg, version_txt=vt, mod_sha="s", scan=scan, **k)
        here = {"ludeon.rimworld": {}, "a.mod": {}}
        full = idn(lambda m: here, full=True)
        ok("full-list-is-the-mods-the-game-can-load: a package with no mod on this machine is left out and named",
           full["active_mods"] == ["ludeon.rimworld", "A.Mod_steam"] and full.get("not_installed") == ["Koth.ISID"], full)
        both = idn(lambda m: dict(here, **{"koth.isid": {}}), full=True)
        ok("full-list-is-the-mods-the-game-can-load: an installed package stays in",
           len(both["active_mods"]) == 3 and not both.get("not_installed"), both)

        def boom(m):
            raise OSError("no drive")
        for name, scan in (("raises", boom), ("finds no game", lambda m: {})):
            bad = idn(scan, full=True)
            ok("full-list-is-the-mods-the-game-can-load: a scan that %s is 'could not look', never a filtered list" % name,
               len(bad["active_mods"]) == 3 and "not_installed" not in bad
               and any("installed mods" in w for w in bad["why"]), bad)
        tier = idn(boom, tier="t")
        ok("full-list-is-the-mods-the-game-can-load: a tier row is not scanned",
           len(tier["active_mods"]) == 3 and not any("installed mods" in w for w in tier.get("why") or []), tier)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_a_path_outside_the_repo_is_not_in_the_change():
    """RIMMANDRAKE_KEEP_RERUN_RELATION_READABLE_PAST_THE_STEAM_FOLDER: Pyrelands' table declared `/mnt/c/Program Files`
    paths; git diff refused the whole pathspec (exit 128), and all 64 checks read 'git cannot list the change'."""
    tr = Tree()
    try:
        extra = {"sc_out_mixed": {"id": "sc_out_mixed", "kind": "live_minimal", "stage": "6", "tier": "t",
                                  "reads": ["/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data",
                                            "src/RimMandrake/Planted/Source/C.cs"]},
                 "sc_out_only": {"id": "sc_out_only", "kind": "live_minimal", "stage": "6", "tier": "t",
                                 "reads": ["/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data",
                                           "C:\\Users\\Someone\\AppData\\ModsConfig.xml"]}}
        tr.set_table(table(extra))
        base = tr.commit("table with paths outside the repository")
        tr.edit("src/RimMandrake/Planted/Source/A.cs", "v = 0", "v = 1")
        tr.commit("A.cs")
        res = relate(tr, all_rows(base, table(extra)))
        ok("a-path-outside-the-repo-is-not-in-the-change: a declared path outside the repository leaves the change "
           "readable; a check declaring only such paths is unreadable alone",
           sorted(res["unreadable"]) == ["sc_blank", "sc_out_only"] and res["rows"]["sc_a"]["state"] == "touched"
           and res["rows"]["sc_out_mixed"]["state"] == "untouched" and res["rows"]["sc_b"]["state"] == "untouched",
           (res["unreadable"], {k: v["state"] for k, v in res["rows"].items()}))
    finally:
        tr.close()


def t_python_imports_read_once_per_commit():
    """Three checks declare validation.py and it changed: its imports are parsed once at each of the two commits (the
    symbol tables parse it once more per commit), never once per check."""
    import ast
    tr = Tree()
    try:
        tr.edit("src/RimMandrake/Planted/validation.py", "return x + 1", "return x + 3")
        tr.commit("helper_a")
        tt = table({"sc_a2": dict(table()["sc_a"], id="sc_a2"), "sc_a3": dict(table()["sc_a"], id="sc_a3")})
        texts = {tr.git("show", "%s:src/RimMandrake/Planted/validation.py" % s) for s in (tr.base, "HEAD")}
        counts = {}
        real = ast.parse

        def counting(src, *a, **k):
            if src.strip() in texts:
                counts[src.strip()] = counts.get(src.strip(), 0) + 1
            return real(src, *a, **k)
        ast.parse = counting
        try:
            res = relate(tr, all_rows(tr.base, tt), tests=tt)
        finally:
            ast.parse = real
        ok("python-imports-read-once-per-commit: three checks on one changed file parse it at most twice per commit "
           "(imports once, symbols once)", counts and max(counts.values()) <= 2
           and res["rows"]["sc_a3"]["state"] == "touched", {"parses": sorted(counts.values()), "rows": res["rows"]})
    finally:
        tr.close()


def t_commit_reads_shared_across_relations():
    """A second relation in the same process, with the same runner, reads a file at a full commit id and the C# units
    of that file from the first relation's reads: no second git call. A read at a name that can move (HEAD) still asks
    git each time it resolves the name."""
    tr = Tree()
    try:
        calls = []

        def counting(argv, *a, **k):
            calls.append(list(argv))
            return subprocess.run(argv, *a, **k)
        full = tr.git("rev-parse", tr.base)
        path = "src/RimMandrake/Planted/Source/A.cs"
        r1 = RR.Relation(tr.root, MOD, table(), runner=counting)
        a1 = r1.git.show(full, path)
        u1 = r1._cs(full, path)
        before = len(calls)
        r2 = RR.Relation(tr.root, MOD, table(), runner=counting)
        after_new = len(calls)
        a2 = r2.git.show(full, path)
        u2 = r2._cs(full, path)
        shows = [c for c in calls[after_new:] if "show" in c]
        ok("commit-reads-shared-across-relations: a second relation reads a file and its C# units at a full commit id "
           "with no second git show", a1 == a2 and a1 is not None and u1 is not None and set(u1) == set(u2)
           and not shows, {"shows": shows, "calls_before": before})
        tr.edit(path, "int v = 0;", "int v = 9;")
        moved = tr.commit("move HEAD")
        r3 = RR.Relation(tr.root, MOD, table(), runner=counting)
        ok("commit-reads-shared-across-relations: HEAD is resolved again by each relation, so a moved HEAD is seen",
           r3.new == moved and r1.new == full, {"r3.new": r3.new, "moved": moved})
    finally:
        tr.close()


def t_repeated_relation_reads_nothing_again():
    """The forecast relates the same rows on each simulated tick: a second relate() in the process with the same rows,
    table, declarations and commit now answers from the first, with no git read but the one that resolves HEAD, and as
    a copy (a caller that edits its answer changes no later one). A new commit now, or a changed declarations file,
    relates again (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG: the relation drops each old commit's reads,
    so the forecast would read them again 31 times)."""
    tr = Tree()
    try:
        calls = []

        def counting(argv, *a, **k):
            calls.append(list(argv))
            return subprocess.run(argv, *a, **k)
        RR._SHARED.clear()
        tests = table()
        tr.edit("src/RimMandrake/Planted/Source/A.cs", "int v = 0;", "int v = 9;")
        tr.commit("a change")
        rows = all_rows(tr.base, tests)
        a1 = RR.relate(tr.root, MOD, tests, rows, runner=counting)
        n1 = len(calls)
        expected = deepcopy(a1)
        a1["rows"]["sc_a"]["state"] = "untouched"
        a2 = RR.relate(tr.root, MOD, tests, rows, runner=counting)
        again = calls[n1:]
        ok("repeated-relation-reads-nothing-again: the same relate() a second time asks git only to resolve HEAD, and "
           "a caller's edit to a nested row leaves the answer unchanged",
           n1 > 5 and len(again) <= 1 and all("rev-parse" in c for c in again)
           and expected["rows"]["sc_a"]["state"] == "touched" and a2 == expected,
           {"first": n1, "again": again, "row": a2["rows"]["sc_a"]})
        tr.write("design/concepts/Planted/version/exercises.json", json.dumps({"checks": {}}))
        n2 = len(calls)
        RR.relate(tr.root, MOD, tests, rows, runner=counting)
        ok("repeated-relation-reads-nothing-again: a changed declarations file relates again", len(calls) - n2 > 1,
           {"calls": len(calls) - n2})
    finally:
        RR._SHARED.clear()
        tr.close()


def _counting_runner(calls):
    def counting(argv, *a, **k):
        calls.append(list(argv))
        return subprocess.run(argv, *a, **k)
    return counting


def t_one_status_read_starts_a_few_git_processes():
    """One relate() of a table with many rows on many old commits starts git by the commit, not by the file: a status
    read of Pyrelands in its in-game visit started 412 git processes, 6 to 12 s (2026-12-06). Here 12 old commits, 30
    checks and 33 C# files: the count follows the commits (a tree read, a batch of its files, a batch of the files
    outside the mod and one diff for each), never the files or the checks."""
    tr = Tree()
    try:
        src = "src/RimMandrake/Planted/Source/"
        tr.write(src + "Proof.cs", PROOF_CS.replace("s.a = Helper(1);", "s.a = Helper(1) + Verd.Off(1);"))
        tr.write(src + "Other.cs", PROOF_OTHER_CS)
        tr.write(src + "Verd.cs", VERD_CS)
        tr.write(src + "Deep.cs", DEEP_CS)
        for i in range(30):
            tr.write(src + "Fill%d.cs" % i, _filler_cs(i))
        tr.write("src/RimMandrake/_Shared/Kit/Kit.cs", "namespace Kit { public static class K { public static int V = 0; } }\n")
        base = _proof_tests()["sc_alpha"]
        olds = 12
        tests = {"sc_alpha_%d" % i: dict(base, id="sc_alpha_%d" % i,
                                         reads=base["reads"] + ["src/RimMandrake/_Shared/Kit/Kit.cs"]) for i in range(30)}
        tr.set_table(tests)
        shas = [tr.commit("base")]
        for i in range(1, olds):
            tr.edit(src + "Deep.cs", "int y) => y + %d;" % (i - 1) if i > 1 else "int y) => y;", "int y) => y + %d;" % i)
            shas.append(tr.commit("build %d" % i))
        tr.edit(src + "Deep.cs", "int Out() => 4;", "int Out() => 5;")
        tr.commit("now")
        rows = {t: {"mod_sha": shas[i % olds]} for i, t in enumerate(tests)}
        RR._SHARED.clear()
        calls = []
        res = RR.relate(tr.root, MOD, tests, rows, runner=_counting_runner(calls))
        RR._SHARED.clear()
        kinds = {}
        for c in calls:
            kinds[c[3]] = kinds.get(c[3], 0) + 1
        ok("one-status-read-starts-a-few-git-processes: 12 old commits, 30 rows, 33 C# files start at most 6 git processes "
           "for each old commit and a few more, with no `show` and no `rev-parse` for each name",
           len(calls) <= 6 * olds + 8 and "show" not in kinds and kinds.get("rev-parse", 0) <= 2,
           {"calls": len(calls), "by kind": kinds})
        # Only rows on the last old build already include every change to Deep.In.
        want = {t: "untouched" if row["mod_sha"] == shas[-1] else "touched" for t, row in rows.items()}
        got = {t: row["state"] for t, row in res["rows"].items()}
        ok("one-status-read-starts-a-few-git-processes: only rows that already include the last Deep.In change count",
           got == want, {t: (got.get(t), want.get(t)) for t in got.keys() | want.keys() if got.get(t) != want.get(t)})
    finally:
        RR._SHARED.clear()
        tr.close()


def _oracle_show(root, sha, path):
    r = subprocess.run(["git", "-C", root, "show", "%s:%s" % (sha, path)], capture_output=True, timeout=time_budget.CALL_S)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def _oracle_rev(root, name):
    r = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "--quiet", "%s^{commit}" % name],
                       capture_output=True, timeout=time_budget.CALL_S)
    return r.stdout.decode().strip() if r.returncode == 0 and r.stdout.strip() else None


def _oracle_anc(root, a, b):
    return subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", a, b], capture_output=True,
                          timeout=time_budget.CALL_S).returncode == 0


def t_batched_git_reads_equal_the_per_file_reads():
    """The batched reads (revs, tree + read-ahead + show, want, is_ancestor) give what one `git rev-parse`, `git show`
    and `git merge-base --is-ancestor` for each name, file and pair give, on a real repository with a missing file, a
    commit git does not know, an empty file, a file that is not UTF-8, a file outside the mod, a diverged branch and a
    merge. A read that fails is None, never empty text."""
    tr = Tree()
    try:
        mod = "src/RimMandrake/Planted/"
        tr.write(mod + "Source/Empty.cs", "")
        with open(os.path.join(tr.root, mod, "Source/Raw.cs"), "wb") as f:
            f.write(b"class R { /* \xff\xfe */ }\n")
        tr.write(mod + "Source/Gone.cs", "class G {}\n")
        tr.write("src/RimMandrake/_Shared/Kit/Kit.cs", "class K {}\n")
        c1 = tr.commit("one")
        os.remove(os.path.join(tr.root, mod, "Source/Gone.cs"))
        tr.edit(mod + "Source/A.cs", "v = 0", "v = 1")
        c2 = tr.commit("two")
        tr.git("checkout", "-q", "-b", "side", c1)
        tr.edit(mod + "Source/B.cs", "v = 0", "v = 2")
        s1 = tr.commit("side")
        tr.git("checkout", "-q", "main")
        tr.edit(mod + "Source/C.cs", "v = 0", "v = 3")
        c3 = tr.commit("three")
        tr.git("merge", "-q", "--no-edit", "side")
        m = tr.git("rev-parse", "HEAD")
        shas = [c1, c2, c3, s1, m]
        # revs: every kind of name, as one rev-parse for each name reads it
        names = ["HEAD", c2, c2[:10], "f" * 40, "nonsense", "main", "side", "HEAD~1", c1 + "^{tree}", None, ""]
        calls = []
        g = RR.Git(tr.root, _counting_runner(calls))
        g.revs(names)
        got = {n: g.rev(n) for n in names}
        want = {n: _oracle_rev(tr.root, n) if n else None for n in names}
        ok("batched-git-reads-equal-the-per-file-reads: revs() reads each name as `rev-parse --verify` reads it, in one call",
           got == want and len(calls) == 1, {"bad": {n: (got[n], want[n]) for n in names if got[n] != want[n]},
                                            "calls": len(calls)})
        # show: files under the read tree (read ahead), outside it (wanted), missing, empty, not UTF-8, deleted, a folder
        paths = [mod + "Source/A.cs", mod + "Source/B.cs", mod + "Source/Empty.cs", mod + "Source/Raw.cs",
                 mod + "Source/Gone.cs", mod + "Source/Nope.cs", mod + "Defs/B.xml", "src/RimMandrake/_Shared/Kit/Kit.cs",
                 "src/RimMandrake/_Shared/Kit/Missing.cs", "design/concepts/Planted/scenes.json"]
        diffs, calls = {}, []
        for sha in shas + ["f" * 40]:
            g = RR.Git(tr.root, _counting_runner(calls))
            g.tree(sha, mod)                      # no trailing slash: read as git reads it, no sub-tree to share
            g.tree(sha, mod + "Source/")
            g.want(sha, [p for p in paths if not p.startswith(mod)])
            for p in paths:
                got, want = g.show(sha, p), _oracle_show(tr.root, sha, p)
                if got != want:
                    diffs[(sha[:8], p)] = (got, want)
        ok("batched-git-reads-equal-the-per-file-reads: show() of each file at each commit is what `git show` gives (a "
           "missing file, a commit git does not know: None; an empty file: empty text)", not diffs, diffs)
        empty = RR.Git(tr.root)
        empty.tree(c1, mod + "Source/")
        ok("batched-git-reads-equal-the-per-file-reads: an empty file reads as empty text and a missing one as None",
           empty.show(c1, mod + "Source/Empty.cs") == "" and empty.show(c1, mod + "Source/Nope.cs") is None, "")
        # a folder of a tree already read is the same listing as its own ls-tree
        g = RR.Git(tr.root)
        whole = g.tree(m, mod)
        part = g.tree(m, mod + "Source/")
        oracle = RR.Git(tr.root).tree(m, mod + "Source/")
        ok("batched-git-reads-equal-the-per-file-reads: a folder of a tree already read lists as its own tree read lists it",
           part == oracle and part, {"part": part, "oracle": oracle})
        del whole
        # is_ancestor: every ordered pair (diverged, merged, equal), then with a commit git does not know
        pairs = [(a, b) for a in shas for b in shas]
        calls = []
        g = RR.Git(tr.root, _counting_runner(calls))
        got = g.is_ancestor(pairs)
        want = {p: _oracle_anc(tr.root, *p) for p in pairs}
        ok("batched-git-reads-equal-the-per-file-reads: is_ancestor() answers each pair as `merge-base --is-ancestor` does, "
           "in a few calls", got == want and len(calls) <= 3, {"calls": len(calls), "diff": {p: (got[p], want[p]) for p in pairs
                                                                                        if got[p] != want[p]}})
        odd = [(c1, "0" * 40), ("0" * 40, c1), (c1, c1), (c1, "HEAD"), (c2, m)]
        g = RR.Git(tr.root)
        got = g.is_ancestor(odd)
        want = {p: _oracle_anc(tr.root, *p) for p in odd}
        ok("batched-git-reads-equal-the-per-file-reads: is_ancestor() with a commit git does not know, or a name, "
           "asks each pair alone and answers as git does", got == want, {"got": got, "want": want})
        # a git that fails: None, never empty text
        def failing(argv, *a, **k):
            return subprocess.CompletedProcess(argv, 1, b"", b"fatal")
        g = RR.Git(tr.root, failing)
        g.revs([c1, "HEAD"])
        g.tree(c1, mod + "Source/")
        g.want(c1, ["design/concepts/Planted/scenes.json"])
        ok("batched-git-reads-equal-the-per-file-reads: when git fails every read is None, never empty text",
           g.rev(c1) is None and g.show(c1, mod + "Source/A.cs") is None
           and g.show(c1, "design/concepts/Planted/scenes.json") is None and g.names(c1, mod + "Source/") is None,
           (g.rev(c1), g.show(c1, mod + "Source/A.cs")))
    finally:
        RR._SHARED.clear()
        tr.close()


def _filler_cs(i, gen=0):
    """A C# file of one type with forty members; `gen` gives every member a new body (another content of the file)."""
    body = "".join("        public static int M%d_%d(int x) { int y = x + %d; return y * %d; }\n" % (i, j, j + 1000 * gen, i)
                   for j in range(40))
    return "namespace Planted\n{\n    public static class Fill%d\n    {\n%s    }\n}\n" % (i, body)


def _held_per_content(builds, fillers=30, trace=True, churn=False):
    """relate() of a mod whose checks' last rows stand on `builds` distinct commits; each commit changes one member of
    Deep.cs (the last one a member no check reaches), and `fillers` other C# files stay the same at every commit, or with
    `churn` get a new content at every commit. -> (the parses of a C# text, the tracemalloc peak of the relate call in
    bytes, the touched checks, the relation's rows; with churn also each row related alone). The shared store is emptied
    first: a fresh process."""
    import tracemalloc
    tr = Tree()
    try:
        src = "src/RimMandrake/Planted/Source/"
        tr.write(src + "Proof.cs", PROOF_CS.replace("s.a = Helper(1);", "s.a = Helper(1) + Verd.Off(1);"))
        tr.write(src + "Other.cs", PROOF_OTHER_CS)
        tr.write(src + "Verd.cs", VERD_CS)
        tr.write(src + "Deep.cs", DEEP_CS)
        for i in range(fillers):
            tr.write(src + "Fill%d.cs" % i, _filler_cs(i))
        base = _proof_tests()["sc_alpha"]
        tests = {"sc_alpha_%d" % i: dict(base, id="sc_alpha_%d" % i) for i in range(builds)}
        tr.set_table(tests)
        shas = [tr.commit("proof base")]
        for i in range(1, builds):      # a member case alpha reaches through Verd.cs, then one it does not reach
            tr.edit(src + "Deep.cs", "int y) => y + %d;" % (i - 1) if i > 1 else "int y) => y;", "int y) => y + %d;" % i)
            for k in range(fillers if churn else 0):
                tr.write(src + "Fill%d.cs" % k, _filler_cs(k, i))
            shas.append(tr.commit("build %d" % i))
        tr.edit(src + "Deep.cs", "int Out() => 4;", "int Out() => 5;")
        shas.append(tr.commit("build %d" % builds))
        rows = {"sc_alpha_%d" % i: {"mod_sha": shas[i]} for i in range(builds)}
        RR._SHARED.clear()
        parses, real = [0], RR.cs_units

        def counting(text):
            parses[0] += 1
            return real(text)
        RR.cs_units = counting
        if trace:
            tracemalloc.start()
        try:
            res = relate(tr, rows, tests)
            peak = tracemalloc.get_traced_memory()[1] if trace else 0
        finally:
            if trace:
                tracemalloc.stop()
            RR.cs_units = real
            RR._SHARED.clear()
        alone = {}
        for t in (rows if churn else ()):   # the oracle: each row in its own relation, which holds one old commit only
            alone.update(relate(tr, {t: rows[t]}, {t: tests[t]})["rows"])
            RR._SHARED.clear()
        return parses[0], peak, res["touched"], res["rows"], alone
    finally:
        tr.close()


def t_csharp_held_once_per_file_content():
    """The C# text and units of a file are read and held once per file content (git blob), not once per commit: the
    memory of one relation follows the distinct file contents, not the number of commits its rows stand on. Measured
    2026-11-28: one tick's relation of FlowWorks held 3,290 parsed (commit, file) pairs of 489 distinct contents, about
    830 MB, and every tick reached its 1 GB limit (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG)."""
    p2, m2, t2, _, _ = _held_per_content(2)
    p20, m20, t20, _, _ = _held_per_content(20)
    # 33 C# files that never change and Deep.cs at 21 contents: about 60 parses; once per commit is over 600
    ok("csharp-held-once-per-file-content: rows on 20 commits parse each unchanged file once (case 1)",
       p20 <= 33 + 21 + 10, {"parses at 20 commits": p20, "at 2": p2})
    # budget: the margin is the 18 checks and rows more at 20 commits, and one Deep.cs per commit; once per commit is 8x
    ok("csharp-held-once-per-file-content: ten times the commits raise the relation's peak by under half (case 2)",
       m20 < 1.5 * m2, {"peak MB at 2": round(m2 / 1e6, 2), "at 20": round(m20 / 1e6, 2)})
    ok("csharp-held-once-per-file-content: the relation lists touched checks in table order (case 3)",
       t20 == ["sc_alpha_%d" % i for i in range(19)] and t2 == ["sc_alpha_0"], (t2, t20))



def t_relation_holds_no_copy_per_old_commit():
    """One relation holds the parsed C# of the commit now and of the old commit it relates, never one copy of every
    content that its rows' commits hold: its peak does not grow with the number of old commits whose files differ.
    Measured 2026-11-29 on Archmagi: a dry tick's two FlowWorks relations stood on 13 and 19 old commits and held 406 MB
    of parsed units and texts at the tick's peak (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG)."""
    _, m2, _, _, _ = _held_per_content(2, churn=True)
    p12, m12, _, rows, alone = _held_per_content(12, churn=True)
    # budget: one old commit's contents beside the commit now is about 2x the 2-commit peak; a copy per commit is 6x+
    ok("relation-holds-no-copy-per-old-commit: rows on 12 commits whose 30 C# files all differ peak under twice the "
       "peak of 2 commits (case 1)", m12 < 2 * m2, {"peak MB at 2": round(m2 / 1e6, 2), "at 12": round(m12 / 1e6, 2),
                                                    "parses at 12": p12})
    ok("relation-holds-no-copy-per-old-commit: each row answers as it does in a relation of its own (case 2)",
       rows == alone and len(rows) == 12, {t: (rows.get(t), alone.get(t)) for t in set(rows) | set(alone)
                                          if rows.get(t) != alone.get(t)})


def t_csharp_parse_leaves_no_cycle():
    """A file's parse is freed when its last reference goes: cs_units leaves no reference cycle (its nested helpers held
    the text and the units through their cells), so a relation that drops an old commit's parses frees them at once, not
    at a later cyclic collection that a large heap seldom runs (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG:
    one parse left 580 objects for the collector)."""
    import gc
    gc.collect()
    was = gc.isenabled()
    gc.disable()
    try:
        u = RR.cs_units(_filler_cs(3) + HUB_CS)
        n = len(u)
        del u
        left = gc.collect()
    finally:
        if was:
            gc.enable()
    ok("csharp-parse-leaves-no-cycle: a parse that is let go leaves nothing for the cyclic collector", n > 40 and left == 0,
       {"units": n, "objects the collector freed": left})


def t_csharp_parses_share_their_words():
    """The parses of the commit now hold every C# file of a mod at once: two parses share each word they hold and each set
    of call arities, so a word or an arity set is one object however many units name it (measured 2026-11-29 on Archmagi:
    after the drop of old commits, FlowWorks' parses at the commit now still held 261 MB, 121 MB of it the per-unit call
    sets and 51 MB the per-unit word sets; RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG)."""
    a = RR.cs_units(_filler_cs(1) + HUB_CS)
    b = RR.cs_units(_filler_cs(2) + HUB_CS)
    wa = {w: w for u in a.values() for w in u.refs | set(u.calls)}
    wb = [w for u in b.values() for w in u.refs | set(u.calls) if w in wa]
    pool = {v: v for u in a.values() for v in u.calls.values() if isinstance(v, frozenset)}
    sb = [v for u in b.values() for v in u.calls.values()]
    shared_arities = [v for v in sb if v in pool]
    ok("csharp-parses-share-their-words: a word two parses hold is one object, and so is an arity set",
       wb and all(w is wa[w] for w in wb) and all(isinstance(v, frozenset) for v in sb)
       and shared_arities and all(pool[v] is v for v in shared_arities),
       {"words": len(wb), "shared words": sum(w is wa[w] for w in wb), "arity sets": len(sb)})


def t_python_read_once_per_content():
    """A Python file of the mod (a scene script) is parsed once per content (its git blob) in one relation, for its
    symbols and for its imports, however many old commits the rows stand on. Measured 2026-11-29: a dry tick's three
    relations made 4,005 symbol parses and 2,348 import parses, about half of the relations' CPU, for a few dozen
    distinct scene files (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG: the tick's median wall over 120 s)."""
    seen = {}
    real_syms, real_parse = RR.py_symbols, RR.ast.parse

    def syms(text):
        seen["syms"] = seen.get("syms", 0) + 1
        return real_syms(text)

    def parse(text, *a, **k):
        seen["parse"] = seen.get("parse", 0) + 1
        return real_parse(text, *a, **k)
    got = {}
    src = "src/RimMandrake/Planted/"
    for n in (2, 12):
        tr = Tree()
        try:
            tr.write(src + "validation.py", "import helper\n\n\ndef scene_x():\n    return helper.h(1)\n\n\n" + "".join(
                "def other_%d():\n    return %d\n\n\n" % (i, i) for i in range(40)))
            tr.write(src + "helper.py", "def h(x):\n    return x\n")
            tests = {"sc_x_%d" % i: {"id": "sc_x_%d" % i, "kind": "live_minimal", "stage": "6", "tier": "t",
                                     "file": src + "validation.py", "entry": "scene_x"} for i in range(n)}
            tr.set_table(tests)
            shas = [tr.commit("base")]
            for i in range(1, n + 1):       # the helper the scene imports changes; the scene script never does
                tr.write(src + "helper.py", "def h(x):\n    return x + %d\n" % i)
                shas.append(tr.commit("helper %d" % i))
            rows = {"sc_x_%d" % i: {"mod_sha": shas[i]} for i in range(n)}
            RR._SHARED.clear()
            seen.clear()
            RR.py_symbols, RR.ast.parse = syms, parse
            try:
                res = relate(tr, rows, tests)
            finally:
                RR.py_symbols, RR.ast.parse = real_syms, real_parse
                RR._SHARED.clear()
            got[n] = dict(seen, touched=len(res["touched"]))
        finally:
            tr.close()
    # the contents read at 12 commits: the scene script once and 13 helper contents, each parsed once for its symbols
    # and once for its imports; a parse per commit reads the scene script 13 times
    ok("python-read-once-per-content: rows on 12 commits parse the unchanged scene script once, not once per commit",
       got[12]["touched"] == 12 and got[12].get("syms", 0) <= 1 + 13 and got[12].get("parse", 0) <= 2 * (1 + 13), got)


def t_tick_frees_the_shared_store_after_each_mod():
    """The tick's gather empties the shared store after each mod's facts: the live tick relates each mod once, so the
    reads of one mod never stay in memory beside the next mod's whole-ledger fold. Measured 2026-11-28: 170 MB of
    FlowWorks' parses were still held when GimmeSomeSlack's certificate read and replayed the whole ledger (215 MB)."""
    import maturation_dispatch as MD
    seen = []

    def blind(root, mod, f, runs):
        seen.append((mod, len(RR._SHARED)))
        return f

    def ingame(root, mod, f, runs):
        RR._SHARED[("planted", mod)] = "reads of %s" % mod
        return f
    RR._SHARED.clear()
    with patch.object(MD.MN, "gather", lambda root, live=True, tick=False: {"mods": []}), \
            patch.object(MD.M, "build_facts", lambda root, mod: {"stage": "offline_build"}), \
            patch.object(MD.M, "load", lambda root, mod: {}), \
            patch.object(MD, "add_blind", blind), patch.object(MD, "add_ingame", ingame):
        MD.gather(tempfile.gettempdir(), {"advancing": ["A", "B"]})
    left = dict(RR._SHARED)
    RR._SHARED.clear()
    ok("tick-frees-the-shared-store-after-each-mod: the next mod starts with an empty store, and none is left",
       seen == [("A", 0), ("B", 0)] and not left, {"seen": seen, "left": left})

HUB_CS = """namespace P {
class Fire {
    static int Roll() { return Spot() + Settings.alpha; }
    static int Spot() { return 1; }
    int made = 1;
    public override void ExposeData() { int e = 0; }
}
class Rain {
    static int Douse() { return Settings.beta; }
    static int Wet() { return Help.Both(); }
}
class Help { static int Both() { return 7; } }
}
"""
SETTINGS_CS = """namespace P {
class Settings {
    static int alpha = 1;
    static int beta = 2;
    static int gamma = 3;
    static int Reset() { return 4; }
    public override void ExposeData() { int e = 0; }
}
}
"""


def _part_tree(checks):
    """A planted mod with two hub C# files; `checks` {id: exercises} declared beside the table."""
    src = "src/RimMandrake/Planted/"
    tests = table({t: {"id": t, "kind": "live_minimal", "stage": "6", "tier": "t", "file": src + "validation.py",
                       "entry": "scene_a"} for t in checks})
    tr = Tree()
    tr.write(src + "Source/H.cs", HUB_CS)
    tr.write(src + "Source/S.cs", SETTINGS_CS)
    tr.write(src + "Assemblies/P.dll.srchash", "# dll: 0\n00 A.cs\n00 B.cs\n00 C.cs\n00 H.cs\n00 S.cs\n")
    tr.set_table(tests)
    tr.write("design/concepts/Planted/version/exercises.json", json.dumps({"checks": checks}))
    return tr, tr.commit("hubs"), tests


def _part_case(checks, *edits):
    """relate() after `edits` (file under Source/, old text, new text)."""
    tr, base, tests = _part_tree(checks)
    try:
        for f, a, b in edits:
            tr.edit("src/RimMandrake/Planted/Source/" + f, a, b)
        tr.commit("the change")
        return relate(tr, all_rows(base, tests), tests)
    finally:
        tr.close()


H, S = "src/RimMandrake/Planted/Source/H.cs", "src/RimMandrake/Planted/Source/S.cs"


def _states(res, checks):
    return {t: res["rows"][t]["state"] for t in checks}


def t_csharp_part_relates_by_its_members():
    name = "csharp-part-relates-by-its-members"
    ck = {"fire": [H + "::Fire"], "rain": [H + "::Rain"], "both": [H + "::Fire,Rain"], "spot": [H + "::Spot"],
          "wet": [H + "::Wet"], "file": [H], "split": [H + "::Rain", H + "::Fire"]}
    got = _states(_part_case(ck, ("H.cs", "return 1;", "return 2;")), ck)
    ok(name + ": a changed member touches the checks that declare its type, itself or the file, and no other",
       got == {"fire": "touched", "rain": "untouched", "both": "touched", "spot": "touched", "wet": "untouched",
               "file": "touched", "split": "touched"}, got)
    got = _states(_part_case(ck, ("H.cs", "return 7;", "return 8;")), ck)
    ok(name + ": a helper that a declared part calls in the same file touches the check",
       got["rain"] == "touched" and got["wet"] == "touched" and got["fire"] == "untouched", got)
    got = _states(_part_case(ck, ("H.cs", "int e = 0", "int e = 1")), ck)
    ok(name + ": a member the engine calls touches the checks that declare its type, not one that declares another member",
       got["fire"] == "touched" and got["rain"] == "untouched" and got["spot"] == "untouched", got)
    got = _states(_part_case(ck, ("H.cs", "made = 1", "made = 2")), ck)
    ok(name + ": an instance field's initializer runs with its type, so it touches a check that declares any member of it",
       got["spot"] == "touched" and got["fire"] == "touched" and got["rain"] == "untouched", got)
    got = RR.run_key({"exercises": [H + "::Fire"]}, "exercises") != RR.run_key({"exercises": [H + "::Rain"]}, "exercises")
    ok(name + ": a table entry whose declared part changed is a changed entry", got)
    got = _states(_part_case(ck, ("H.cs", "namespace P {\nclass Fire", "using System;\nnamespace P {\nclass Fire")), ck)
    ok(name + ": a using line touches every check that declares a part of the file", set(got.values()) == {"touched"}, got)
    got = _states(_part_case({"a": [H + "::Rain", H]}, ("H.cs", "return 1;", "return 2;")), ["a"])
    ok(name + ": the whole file declared beside a part is the whole file", got["a"] == "touched", got)
    got = _states(_part_case({"a": [H + "::Rain", "src/RimMandrake/Planted/Source/"]}, ("H.cs", "return 1;", "return 2;")), ["a"])
    ok(name + ": a folder declared beside a part is the whole file", got["a"] == "touched", got)
    res = _part_case(ck, ("H.cs", "class Help {", "class Help { /* unclosed"))
    ok(name + ": a file that does not read relates whole", set(ck).issubset(res["touched"] + res["unreadable"]),
       _states(res, ck))
    tr, base, tests = _part_tree({"rain": [H + "::Rain"]})
    try:
        tr.write("src/RimMandrake/Planted/Assemblies/P.dll.srchash", "# dll: 1\n00 A.cs\n00 B.cs\n00 C.cs\n11 H.cs\n00 S.cs\n")
        tr.commit("recompiled, its text landed before")
        res = relate(tr, all_rows(base, tests), tests)
        ok(name + ": a recompiled file whose text did not change relates whole", res["rows"]["rain"]["state"] == "touched",
           res["rows"]["rain"])
    finally:
        tr.close()


def t_unknown_part_relates_whole():
    name = "unknown-part-relates-whole"
    ck = {"typo": [H + "::Rian"], "gone": [H + "::Help"], "half": [H + "::Rain,Rian"]}
    res = _part_case(ck, ("H.cs", "return 1;", "return 2;"))
    got = _states(res, ck)
    ok(name + ": a declared part that the file holds at neither commit relates the whole file, and the reading says so",
       got["typo"] == "touched" and got["half"] == "touched" and "Rian" in res["rows"]["typo"]["why"], res["rows"]["typo"])
    got = _states(_part_case(ck, ("H.cs", "class Help {", "class Aid {")), ck)
    ok(name + ": a declared part that the change renames touches the check", got["gone"] == "touched", got)


def t_reached_part_follows_the_declared_csharp():
    name = "reached-part-follows-the-declared-csharp"
    ck = {"fire": [H + "::Fire", S + "::~"], "rain": [H + "::Rain", S + "::~"], "file": [H, S + "::~"]}
    got = _states(_part_case(ck, ("S.cs", "alpha = 1", "alpha = 5")), ck)
    ok(name + ": a member of a ~ file touches only the checks whose declared C# names it",
       got == {"fire": "touched", "rain": "untouched", "file": "touched"}, got)
    got = _states(_part_case(ck, ("S.cs", "gamma = 3", "gamma = 5"), ("S.cs", "return 4;", "return 5;")), ck)
    ok(name + ": a member no declared C# names touches none", set(got.values()) == {"untouched"}, got)
    got = _states(_part_case(ck, ("S.cs", "int e = 0", "int e = 1")), ck)
    ok(name + ": a member the engine calls, on a type the declared C# names, touches the check",
       set(got.values()) == {"touched"}, got)
    got = _states(_part_case({"only": [S + "::~"]}, ("S.cs", "gamma = 3", "gamma = 5")), ["only"])
    ok(name + ": a ~ file with no other declared C# has nothing to follow and relates whole", got["only"] == "touched", got)
    tr, base, tests = _part_tree({"a": [H + "::Fire", "src/RimMandrake/Planted/Source/A.cs", S + "::~"]})
    try:
        tr.write("src/RimMandrake/Planted/Source/A.cs", "class A { /* unclosed\n")
        base = tr.commit("a declared file that does not read, at both commits")
        tr.edit("src/RimMandrake/Planted/Source/S.cs", "gamma = 3", "gamma = 5")
        tr.commit("the change")
        res = relate(tr, all_rows(base, tests), tests)
        ok(name + ": declared C# that does not read leaves nothing to follow, and ~ relates whole",
           res["rows"]["a"]["state"] == "touched", res["rows"]["a"])
    finally:
        tr.close()
    got = _states(_part_case(ck, ("H.cs", "Settings.beta", "Settings.gamma"), ("S.cs", "gamma = 3", "gamma = 5")), ck)
    ok(name + ": a name that the change starts to use is followed", got["rain"] == "touched" and got["fire"] == "untouched", got)
    ck = {"sc": [H + "::Rain", S + "::~,gamma"]}
    got = [_states(_part_case(ck, ("S.cs", a, b)), ck)["sc"] for a, b in
           (("gamma = 3", "gamma = 5"), ("beta = 2", "beta = 5"), ("alpha = 1", "alpha = 5"))]
    ok(name + ": ~ and a named member of one file are both read", got == ["touched", "touched", "untouched"], got)


def t_part_words_are_shared_by_declaration():
    """Checks that declare the same C# by the same parts share the words they follow, and a word that names no unit of
    a file neither changes that file's reach nor runs cs_reach again. (GSS 0.3.0, 2026-12-05: with every check
    declared by parts, a cache keyed on the check and on all its words ran cs_reach 10,317 times for 40 checks; the
    table took over 10 minutes, 35 s after.)"""
    name = "part-words-are-shared-by-declaration"
    decl = [H + "::Fire", S + "::~"]
    tr, base, tests = _part_tree({"c0": list(decl), "c1": list(decl), "other": [H + "::Rain", S + "::~"]})
    try:
        RR.forget()
        rel = RR.Relation(tr.root, "Planted", tests)
        a, b, c = (rel._part_words(t, base) for t in ("c0", "c1", "other"))
        ok(name + ": two checks with one declaration share one set of words", a is b and a and a != c,
           "c0 %d words, c1 the same object: %s, other differs: %s" % (len(a), a is b, a != c))
        calls, real = [], RR.cs_reach

        def counted(*x, **k):
            calls.append(1)
            return real(*x, **k)
        RR.cs_reach = counted
        try:
            one = rel._part_reach(base, S, frozenset(), a)
            n = len(calls)
            two = rel._part_reach(base, S, frozenset(), set(a) | {"NoUnitOfSettingsHasThisName"})
        finally:
            RR.cs_reach = real
        ok(name + ": a word that names no unit of the file leaves its reach and runs no cs_reach again",
           one == two and len(calls) == n, "same reach: %s; cs_reach calls %d then %d" % (one == two, n, len(calls)))
    finally:
        tr.close()


def t_part_hits_are_read_once_per_declaration():
    """One relation reads a changed part-declared file once for each declaration and old commit, however many checks
    share the declaration and though `undeclared` asks again after `touches`. (GimmeSomeSlack, 2026-12-16, cold relation
    of its 234 in-game checks: 11,397 part_hits calls, 5,873 of them a repeat of an earlier (declaration, file, old commit);
    `undeclared` alone 7.4 s of 18.1 s.)"""
    name = "part-hits-are-read-once-per-declaration"
    decl = [H + "::Fire", S + "::~"]
    ck = {"c0": list(decl), "c1": list(decl), "other": [H + "::Rain", S + "::~"]}
    tr, base, tests = _part_tree(ck)
    try:
        tr.edit(S, "return 4;", "return 5;")
        tr.edit(H, "return 1;", "return 2;")
        after_fire = tr.commit("change Settings.Reset and Fire.Spot")
        RR.forget()
        # the reading itself: `_part_hits` where the asks are kept apart from it, else each ask of `part_hits` reads
        inner = "_part_hits" if hasattr(RR.Relation, "_part_hits") else "part_hits"
        calls, real = [], getattr(RR.Relation, inner)

        def counted(self, tid, f, o, spec=None):
            calls.append((tid, f, o))
            return real(self, tid, f, o, spec)
        with patch.object(RR.Relation, inner, counted):
            res = relate(tr, all_rows(base, tests), tests)
        ok(name + ": the answer is the answer of each check alone",
           _states(res, ck) == {"c0": "touched", "c1": "touched", "other": "untouched"}
           and res["undeclared"] in ([S + "::P/Settings/Reset()"], [S + "::Settings/Reset()"]),
           (_states(res, ck), res["undeclared"]))
        ok(name + ": two declarations and two changed part files read four times, not once per check and asker",
           len(calls) == 4, "%d part reads: %s" % (len(calls), calls))

        # Both rows see H.cs change, but only the older row predates the change to Fire.Spot.
        tr.edit(H, "return Settings.beta;", "return Settings.beta + 1;")
        tr.commit("change only Rain.Douse")
        fire_tests = {t: tests[t] for t in ("c0", "c1")}
        rows = {"c0": {"mod_sha": base}, "c1": {"mod_sha": after_fire}}
        calls.clear()
        with patch.object(RR.Relation, inner, counted):
            res = relate(tr, rows, fire_tests)
        got = _states(res, fire_tests)
        ok(name + ": only the row from before the Fire edit reruns",
           got == {"c0": "touched", "c1": "untouched"}, got)
        reads = [old for _, path, old in calls if path == H]
        ok(name + ": the shared Fire declaration reads H.cs once per old commit",
           sorted(reads) == sorted([base, after_fire]), reads)
    finally:
        RR.forget()
        tr.close()


def t_part_file_follows_what_the_other_declared_csharp_calls():
    """A file declared by some of its parts still holds what the check's other declared C# calls there: Graffiti's
    sc_weathered_raid_mark declared Filth_Mark whole (MakeMark calls GraffitiSocial.Notify_WentOver) and GraffitiSocial.cs by
    other parts, so a change of Notify_WentOver kept its PASS, while a check that declared no part of GraffitiSocial.cs
    reran (item RIMMANDRAKE_REVIEW_PREPARED_GRAFFITI_ADVERSARIALLY_PREDICT_FAILURES, design/specs/2026-12-05-graffiti-
    adversary/predictions.md). Declaring more must never relate less."""
    name = "part-file-follows-what-the-other-declared-csharp-calls"
    ck = {"x": [H + "::Fire", S + "::Reset"], "y": [H + "::Rain", S + "::Reset"]}
    got = _states(_part_case(ck, ("S.cs", "alpha = 1", "alpha = 5")), ck)
    ok(name + ": a member of a part-declared file that the declared Fire reads touches the check; Rain reads none",
       got == {"x": "touched", "y": "untouched"}, got)
    got = _states(_part_case(ck, ("S.cs", "gamma = 3", "gamma = 5")), ck)
    ok(name + ": a member no declared C# names touches none", set(got.values()) == {"untouched"}, got)
    got = _states(_part_case(ck, ("S.cs", "return 4;", "return 5;")), ck)
    ok(name + ": the declared part itself still touches", set(got.values()) == {"touched"}, got)


    tuning = "src/RimMandrake/Planted/Source/Tuning.cs"
    checks = {tid: parts + [tuning + "::Other"] for tid, parts in ck.items()}
    tr, _, tests = _part_tree(checks)
    try:
        tr.edit(H, "Spot() + Settings.alpha", "Spot() + Settings.Read()")
        tr.edit(S, "    static int Reset()", "    static int Read() { return Tuning.Value(); }\n    static int Reset()")
        tr.write(tuning, """namespace P {
class Tuning {
    static int Value() { return 8; }
    static int Other() { return 9; }
}
}
""")
        old = tr.commit("Fire reaches Tuning.Value through Settings.Read")
        tr.edit(tuning, "return 8;", "return 10;")
        tr.commit("change only the member reached through two part files")
        got = _states(relate(tr, all_rows(old, tests), tests), checks)
        ok(name + ": cross-file calls through two part-declared files reach the changed member",
           got == {"x": "touched", "y": "untouched"}, got)
    finally:
        tr.close()


def t_changed_member_no_check_declares_is_listed():
    name = "changed-member-no-check-declares-is-listed"
    ck = {"fire": [H + "::Fire", S + "::~"], "rain": [H + "::Rain"]}
    res = _part_case(ck, ("S.cs", "return 4;", "return 5;"))
    ok(name + ": the member is listed with its file", res["undeclared"] == [S + "::P/Settings/Reset()"] or
       res["undeclared"] == [S + "::Settings/Reset()"], res["undeclared"])
    res = _part_case(ck, ("S.cs", "alpha = 1", "alpha = 5"))
    ok(name + ": a member that a check reaches is not listed", res["undeclared"] == [], res["undeclared"])
    res = _part_case(dict(ck, file=[S]), ("S.cs", "return 4;", "return 5;"))
    ok(name + ": a file that another check declares whole lists nothing", res["undeclared"] == [], res["undeclared"])


def t_declared_none_is_read_as_no_csharp():
    name = "declared-none-is-read-as-no-csharp"
    ck = {"none": ["none"], "blank": []}
    got = _states(_part_case(ck, ("H.cs", "return 1;", "return 2;")), ck)
    ok(name + ": a live check declared to exercise no C# keeps its row on a C# change; one that declares nothing reruns",
       got == {"none": "untouched", "blank": "unreadable"}, got)
    ok(name + ": none is no path: a check that declares it and nothing else declares nothing it reads",
       RR.declared({"exercises": ["none"]}, MOD) == ([], False), RR.declared({"exercises": ["none"]}, MOD))
    got = _states(_part_case({"none": ["none", H + "::Fire"]}, ("H.cs", "return 1;", "return 2;")), ["none"])
    ok(name + ": none beside a C# part does not hide the part", got["none"] == "touched", got)
    got = _states(_part_case({"none": ["none"]}, ("../validation.py", "helper_a(1)", "helper_a(2)")), ["none"])
    ok(name + ": its scene script still relates", got["none"] == "touched", got)
    ck = {"none": ["none (the scene reads defs only)"], "blank": []}
    got = _states(_part_case(ck, ("H.cs", "return 1;", "return 2;")), ck)
    ok(name + ": none with prose in brackets reads as none", got == {"none": "untouched", "blank": "unreadable"}, got)


def t_reading_counts_live_checks_that_name_no_csharp_member():
    """GSS 0.3.0, 2026-12-01: 133 in-game checks listed whole C# files and anchored in none, so every change of those files
    reran them, and nothing the relation printed said so. The command line counts them for every mod."""
    tr = Tree()
    try:
        tr.write("src/RimMandrake/Planted/Source/P.cs", 'class P { string Run(string c) { switch (c) { case "scene_p": return "1"; '
                 'default: return ""; } } }\n')
        tests = table({
            "sc_part": {"id": "sc_part", "kind": "live_minimal", "stage": "6", "tier": "t",
                        "exercises": ["src/RimMandrake/Planted/Source/A.cs::A"]},
            "sc_none": {"id": "sc_none", "kind": "live_minimal", "stage": "6", "tier": "t", "exercises": ["none"],
                        "reads": ["src/RimMandrake/Planted/Source/C.cs"]},
            "sc_p": {"id": "sc_p", "kind": "live_minimal", "stage": "6", "tier": "t", "entry": "scene_p",
                     "reads": ["src/RimMandrake/Planted/Source/P.cs"]},
            "sc_folder": {"id": "sc_folder", "kind": "live_minimal", "stage": "6", "tier": "t",
                          "exercises": ["src/RimMandrake/Planted/Source/"]},
            "off_a": {"id": "off_a", "kind": "offline", "file": "src/RimMandrake/Planted/validation.py"},
        })
        tr.set_table(tests)
        tr.commit("checks")
        rel = RR.Relation(tr.root, MOD, tests)
        got = sorted(t for t in tests if rel.names_no_csharp(t))
        # sc_a, sc_b, sc_c list whole files and anchor in none; sc_blank, sc_whole, sc_full and sc_folder name no member;
        # sc_part names a part, sc_none says none, sc_p anchors by its entry's case; an offline check is not counted
        want = ["sc_a", "sc_b", "sc_blank", "sc_c", "sc_folder", "sc_full", "sc_whole"]
        ok("reading-counts-live-checks-that-name-no-csharp-member: each in-game check with no part, no none and no anchor",
           got == want, got)
        out = io.StringIO()
        with patch.object(sys, "stdout", out):
            RR.main(["--mod", MOD, "--root", tr.root, "--old", tr.base])
        line = [ln for ln in out.getvalue().splitlines() if "name no C# member" in ln]
        ok("reading-counts-live-checks-that-name-no-csharp-member: the command line prints the count",
           line == ["%d in-game check(s) name no C# member of their own (no F.cs::Type,member, no none, no anchor by id "
                    "or entry): a change of shipped C# relates each of them by whole files" % len(want)], out.getvalue()[-600:])
    finally:
        tr.close()


def _ledger_digest():
    h = hashlib.sha256()
    d = os.path.join(REPO, "infrastructure", "state", "ledger", "events")
    for nm in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, nm)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h.update(nm.encode() + b"\0" + f.read())
    return h.hexdigest()


def _mutate(kind):
    """Plant one fault in the code under test, in this process only."""
    if kind == "relation_ignored":
        real = BM.judge_row
        BM.judge_row = lambda test, spec, r, walk, tiers, relation=None, deploy=None: real(test, spec, r, walk, tiers, None, deploy)
    elif kind == "all_untouched":
        RR.Relation.touches = lambda self, tid, old: ("untouched", "planted", [])
    elif kind == "parts_untouched":
        RR.Relation.part_hits = lambda self, tid, f, o, spec=None: (False, "planted", set(), set())
    elif kind == "per_commit_reads":
        RR.Git.blob = lambda self, sha, path: None
    elif kind == "store_kept":
        RR.forget = lambda: None
    elif kind == "kept_reads_ignored":      # a kept answer stands whatever changed since
        RR._covered = lambda path, changed: False
    elif kind == "kept_key_ignores_rows":   # a kept answer stands for any rows
        real = RR._inputs_hash
        RR._inputs_hash = lambda rel, tests, last_rows, old_tests, cml: real(rel, tests, {}, old_tests, cml)
    elif kind == "kept_head_shortcut_ignored":     # a kept answer ignores the old == new shortcut
        real_get = RR._disk_get

        def get(rel, slot, last_rows):
            return real_get(rel, slot, {t: None for t in last_rows})
        RR._disk_get = get
    else:
        raise SystemExit("unknown mutation %s" % kind)


def t_tick_uses_deploy_build_without_walking():
    """The page's promise of that name: its checks live in selftest_build_match.tick_walk_checks (a compose apply
    stamps the deployed folder; two Dispatch ticks read the stamp and walk no tree). Run here so the page's test of
    the same name runs them."""
    import selftest_build_match as SBM
    tmp = tempfile.mkdtemp(prefix="rerun_relation_tickwalk_")
    try:
        before = len(SBM.FAILS)
        SBM.tick_walk_checks(tmp)
        bad = SBM.FAILS[before:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok("tick-uses-deploy-build-without-walking", not bad, "; ".join(bad))


_ACROSS = {}


def _across(name):
    """The promises about the rows of a mod's earlier Design Versions live in selftest_rows_across_versions.py (a mod tree
    with set-aside versions, read through maturation); it runs once, in its own process, and each promise is reported here
    under its own name."""
    if not _ACROSS:
        r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_rows_across_versions.py")], capture_output=True,
                           text=True, timeout=1200)  # budget: danger=a hung child selftest holds this one for ever; evidence=none recorded, a hang guard only; longest=10s (selftest_rows_across_versions.py alone, 2026-11-30)
        for ln in r.stdout.splitlines():
            w = ln.split(None, 2)
            if len(w) >= 2 and w[0] in ("ok", "FAIL"):
                _ACROSS[w[1].rstrip(":")] = (w[0] == "ok", ln)
        _ACROSS.setdefault("", (r.returncode == 0, r.stdout[-400:] + r.stderr[-400:]))
    got = _ACROSS.get(name) or (False, "not reported: %s" % _ACROSS[""][1])
    ok(name, got[0], got[1])


def t_earlier_version_rows_carry_by_the_relation():
    _across("earlier-version-rows-carry-by-the-relation")


def t_newest_row_of_any_version_decides():
    _across("newest-row-of-any-version-decides")


def t_new_or_changed_check_in_the_version_runs():
    _across("new-or-changed-check-in-the-version-runs")


def t_early_row_before_the_version_opened_is_the_earlier_versions():
    _across("early-row-before-the-version-opened-is-the-earlier-versions")


class _disk:
    """With the answer kept between processes turned on; `relate_kept` counts the relations it computed."""

    def __enter__(self):
        self.was = os.environ.get("RM_RELATE_DISK")
        os.environ["RM_RELATE_DISK"] = "1"
        return self

    def __exit__(self, *a):
        os.environ["RM_RELATE_DISK"] = self.was or "0"


def _fresh_answer(tr, rows, tests, compare_mod_lists=False):
    """The answer with nothing kept: one relation, computed."""
    RR.forget()
    RR._HOMES.clear()       # the code homes are read once per process, as the next tick's process reads them
    was = os.environ["RM_RELATE_DISK"]
    os.environ["RM_RELATE_DISK"] = "0"
    try:
        return RR.relate(tr.root, MOD, tests, rows, compare_mod_lists=compare_mod_lists)
    finally:
        os.environ["RM_RELATE_DISK"] = was


def _kept_answer(tr, rows, tests, compare_mod_lists=False):
    """-> (answer, computed): the answer as the next process would get it (the shared store empty), and whether it had to
    be computed."""
    RR.forget()
    RR._HOMES.clear()
    seen, real = [], RR._relate
    RR._relate = lambda *a, **k: (seen.append(1), real(*a, **k))[1]
    try:
        return RR.relate(tr.root, MOD, tests, rows, compare_mod_lists=compare_mod_lists), bool(seen)
    finally:
        RR._relate = real


def t_the_kept_answer_equals_the_fresh_answer():
    """A relation is kept in the clone's .git folder, so that the next tick (a new process) reads it and relates nothing,
    while no file the relation read has changed. Red before 2026-12-07: nothing was kept between processes, and a tick with
    every mod held spent 55 s of 143 s on three relations that had not changed (item
    RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS). The answer is the one a fresh relation gives, with the
    commit now."""
    name = "the-kept-answer-equals-the-fresh-answer"
    tr = Tree()
    try:
        P = "src/RimMandrake/Planted"
        tests = json.loads(tr.read("design/concepts/Planted/version/test_table.json"))["tests"]
        rows = all_rows(tr.base)
        tr.edit(P + "/Source/A.cs", "v = 0", "v = 1")
        tr.commit("A.cs")
        with _disk():
            first, computed = _kept_answer(tr, rows, tests)
            ok(name + ": the first relation is computed and kept", computed and first == _fresh_answer(tr, rows, tests))
            again, computed = _kept_answer(tr, rows, tests)
            ok(name + ": the same question at the same commit relates nothing", not computed and again == first)
            tr.write("elsewhere/note.txt", "a file no check, no mod and no design folder holds\n")
            head = tr.commit("a file outside what the relation reads")
            moved, computed = _kept_answer(tr, rows, tests)
            ok(name + ": a commit that changes nothing the relation read relates nothing",
               not computed and moved == _fresh_answer(tr, rows, tests) and moved["new"] == head, (computed, moved["new"], head))
            edits = [(P + "/Source/B.cs", "v = 0", "v = 1"), (P + "/Defs/B.xml", "<defName>B", "<defName>B2"),
                     (P + "/Defs/Loose.xml", "<Defs/>", "<Defs><x/></Defs>"), (P + "/validation.py", "x + 1", "x + 2"),
                     (P + "/walk.py", "return 1", "return 2"), ("design/concepts/Planted/scenes.json", '"what": "a"', '"what": "aa"'),
                     (P + "/Assemblies/P.dll.srchash", "00 A.cs", "11 A.cs")]
            for rel, old, new in edits:
                _kept_answer(tr, rows, tests)           # an entry at the commit before the edit
                tr.edit(rel, old, new)
                tr.commit("edit " + rel)
                got, computed = _kept_answer(tr, rows, tests)
                ok(name + ": an edit of %s, which the relation read, is related again" % rel, computed, rel)
                ok(name + ": and gives the fresh answer after the edit of %s" % rel, got == _fresh_answer(tr, rows, tests),
                   (got["touched"], _fresh_answer(tr, rows, tests)["touched"]))
    finally:
        tr.close()


def t_a_kept_answer_checks_ancestry_when_the_tree_is_unchanged():
    tr = Tree()
    try:
        tests = table()
        path = "src/RimMandrake/Planted/Source/A.cs"
        tr.edit(path, "v = 0", "v = 1")
        row_commit = tr.commit("row's build")
        tr.edit(path, "v = 1", "v = 2")
        descendant = tr.commit("descendant")
        tr.git("checkout", "-q", "-b", "diverged", tr.base)
        tr.edit(path, "v = 0", "v = 2")
        diverged = tr.commit("same tree, different ancestry")
        assert tr.git("rev-parse", descendant + "^{tree}") == tr.git("rev-parse", diverged + "^{tree}")
        rows = all_rows(row_commit, tests)
        compute = RR._relate

        def with_ancestry_read(rel, tests, rows):
            # Register the cache input through Git.is_ancestor, as a relation that uses ancestry would.
            rel.git.is_ancestor([(row_commit, rel.new)])
            return compute(rel, tests, rows)

        with _disk(), patch.object(RR, "_relate", with_ancestry_read):
            tr.git("checkout", "-q", "main")
            _, first = _kept_answer(tr, rows, tests)
            _, same = _kept_answer(tr, rows, tests)
            tr.git("checkout", "-q", "diverged")
            got, computed = _kept_answer(tr, rows, tests)
            ok("the-kept-answer-equals-the-fresh-answer: same tree with changed ancestry computes again",
               first and not same and computed and got == _fresh_answer(tr, rows, tests),
               (first, same, computed))
    finally:
        RR.forget()
        tr.close()


def t_a_kept_answer_stands_only_for_the_same_question():
    """The key names every input: the table, the rows' commits, the declarations, the code homes and the commit the row
    stands on. Another value of any of them is another question."""
    name = "a-kept-answer-stands-only-for-the-same-question"
    tr = Tree()
    try:
        P = "src/RimMandrake/Planted"
        tests = json.loads(tr.read("design/concepts/Planted/version/test_table.json"))["tests"]
        tr.edit(P + "/Source/A.cs", "v = 0", "v = 1")
        c1 = tr.commit("A.cs")
        rows = all_rows(tr.base)
        with _disk():
            _kept_answer(tr, rows, tests)
            other = all_rows(c1)
            got, computed = _kept_answer(tr, other, tests)
            ok(name + ": rows made on another commit are another question", computed and got == _fresh_answer(tr, other, tests))
            _kept_answer(tr, rows, tests)
            changed = deepcopy(tests)
            changed["sc_a"]["reads"] = changed["sc_a"]["reads"] + [P + "/Source/B.cs"]
            got, computed = _kept_answer(tr, rows, changed)
            ok(name + ": another table is another question", computed and got == _fresh_answer(tr, rows, changed))
            _kept_answer(tr, rows, tests)
            tr.write("design/concepts/Planted/version/exercises.json", json.dumps({"checks": {"sc_c": [P + "/Source/A.cs"]}}))
            got, computed = _kept_answer(tr, rows, tests)
            ok(name + ": another declarations file is another question",
               computed and got == _fresh_answer(tr, rows, tests))
            _kept_answer(tr, rows, tests)
            tr.write("design/concepts/%s/code_home.json" % MOD, json.dumps({"homes": [
                {"folder": P, "only": [P + "/Source/A.cs"]}]}))
            got, computed = _kept_answer(tr, rows, tests)
            ok(name + ": other code homes are another question", computed and got == _fresh_answer(tr, rows, tests))
            # a row made AT the commit the answer was kept at is related by the shortcut old == new, which no later commit shares
            head = tr.commit("homes")
            at_head = all_rows(head)
            first, _ = _kept_answer(tr, at_head, tests)
            tr.write("elsewhere/note.txt", "x\n")
            tr.commit("unrelated")
            got, computed = _kept_answer(tr, at_head, tests)
            ok(name + ": a row made at the commit the answer was kept at is related again when the commit moves",
               computed and got == _fresh_answer(tr, at_head, tests), (first["untouched"], got["untouched"]))
            short = {t: {"mod_sha": tr.base[:10]} for t in tests}
            _kept_answer(tr, short, tests)
            tr.write("elsewhere/note2.txt", "y\n")
            tr.commit("unrelated again")
            got, computed = _kept_answer(tr, short, tests)
            ok(name + ": a row named by a short commit id is kept and equal to the fresh answer",
               not computed and got == _fresh_answer(tr, short, tests), computed)
            RR.forget()
            RR._HOMES.clear()
            h = RR._disk_slot(RR.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
            with open(h[0], "w") as f:
                f.write("{not json")
            got, computed = _kept_answer(tr, rows, tests)
            ok(name + ": a kept file that cannot be read is no answer: the relation is computed",
               computed and got == _fresh_answer(tr, rows, tests))
            nogit = lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b"")    # noqa: E731
            ok(name + ": nothing is kept for a runner that is not git", RR._disk_slot(
                RR.Relation(tr.root, MOD, tests, runner=nogit), tests, rows, None, False, None, nogit) is None)
            with patch.dict(os.environ, {"RM_RELATE_DISK": "0"}):
                ok(name + ": nothing is kept when RM_RELATE_DISK=0",
                   RR._disk_slot(RR.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run) is None)
            plain = tempfile.mkdtemp(prefix="rerun_relation_nogit_")
            try:
                rel_nogit = RR.Relation(tr.root, MOD, tests)
                rel_nogit.root = plain
                ok(name + ": nothing is kept for a clone with no .git folder",
                   RR._disk_slot(rel_nogit, tests, rows, None, False, None, subprocess.run) is None)
            finally:
                shutil.rmtree(plain, ignore_errors=True)
            code_dir = tempfile.mkdtemp(prefix="rerun_relation_code_")
            try:
                code_files = ("rerun_relation.py", "declaration_check.py", "mod_built.py")
                for nm in code_files:
                    shutil.copyfile(os.path.join(RR.HERE, nm), os.path.join(code_dir, nm))
                RR.forget()
                RR._HOMES.clear()
                with patch.object(RR, "HERE", code_dir):
                    base_slot = RR._disk_slot(RR.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
                    changed_slots = {}
                    for nm in code_files:
                        p_nm = os.path.join(code_dir, nm)
                        orig = open(p_nm, "rb").read()
                        with open(p_nm, "ab") as f:
                            f.write(b"\n# changed\n")
                        changed_slots[nm] = RR._disk_slot(
                            RR.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
                        with open(p_nm, "wb") as f:
                            f.write(orig)
                ok(name + ": changed relation code is another question",
                   base_slot is not None and all(s is not None and s != base_slot for s in changed_slots.values()),
                   (base_slot, changed_slots))
            finally:
                shutil.rmtree(code_dir, ignore_errors=True)
            tr.git("branch", "mark", tr.base)
            by_branch = {t: {"mod_sha": "mark"} for t in tests}
            first_br, _ = _kept_answer(tr, by_branch, tests)
            tr.git("branch", "-f", "mark", c1)
            got_br, computed = _kept_answer(tr, by_branch, tests)
            ok(name + ": a row named by a branch that moves is related again",
               computed and first_br["rows"]["sc_a"]["state"] == "touched"
               and got_br["rows"]["sc_a"]["state"] == "untouched"
               and got_br == _fresh_answer(tr, by_branch, tests), (computed, got_br["rows"]["sc_a"]))
            tier_tests = deepcopy(tests)
            tier_tests["sc_b"]["tier"] = "t2"
            tr.set_table(tier_tests)
            tr.commit("tier changed")
            got_false, _ = _kept_answer(tr, rows, tier_tests, compare_mod_lists=False)
            got_true, computed = _kept_answer(tr, rows, tier_tests, compare_mod_lists=True)
            ok(name + ": another compare_mod_lists flag is another question",
               computed and got_false["rows"]["sc_b"]["state"] == "touched"
               and got_true["rows"]["sc_b"]["state"] == "untouched"
               and got_true == _fresh_answer(tr, rows, tier_tests, compare_mod_lists=True),
               (computed, got_false["rows"]["sc_b"], got_true["rows"]["sc_b"]))
            stale = os.path.join(tr.root, ".git", RR.DISK_DIR, "stale.json")
            os.makedirs(os.path.dirname(stale), exist_ok=True)
            with open(stale, "w") as f:
                f.write("{}")
            old_t = time.time() - RR.DISK_KEEP_S - 60
            os.utime(stale, (old_t, old_t))
            _kept_answer(tr, all_rows(c1, tier_tests), tier_tests, compare_mod_lists=True)
            ok(name + ": files not asked for in three days are removed", not os.path.exists(stale), stale)
    finally:
        tr.close()


def t_code_home_reads_the_named_folders():
    """A mod built inside another mod's folder (DirectSun in Creature Behaviors) names it in
    design/concepts/<Mod>/code_home.json; the relation reads that folder as the mod's, and `only` as the mod's own
    paths: a whole-mod check reruns on a change to them, never on the rest of the folder (item
    RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER). Red before: the relation read src/RimMandrake/Homed, which
    does not exist, so a whole-mod check read untouched on every change (a stale PASS)."""
    tr = Tree()
    try:
        P = "src/RimMandrake/Planted"
        tr.write("design/concepts/Homed/code_home.json", json.dumps({"homes": [
            {"folder": P, "only": [P + "/Source/A.cs", P + "/Source/B.cs"]}]}))
        tests = {"sc_h1": {"id": "sc_h1", "kind": "live_minimal", "stage": "6", "tier": "t", "reads": [P + "/Source/A.cs"]},
                 "sc_hw": {"id": "sc_hw", "kind": "live_minimal", "stage": "6", "tier": "t", "exercises": ["*"]}}
        tr.write("design/concepts/Homed/version/test_table.json", json.dumps({"tests": tests}, indent=1))
        base = tr.commit("Homed")
        tr.edit(P + "/Source/C.cs", "v = 0", "v = 1")
        tr.commit("C.cs, outside Homed's only")
        rows = {t: {"mod_sha": base} for t in tests}
        outside = RR.relate(tr.root, "Homed", tests, rows)
        tr.edit(P + "/Source/A.cs", "v = 0", "v = 1")
        tr.commit("A.cs, Homed's own")
        inside = RR.relate(tr.root, "Homed", tests, rows)
        one, w1 = RR.declared({"reads": [P + "/Source/A.cs"]}, "Homed", tr.root)
        two, w2 = RR.declared({"reads": [P]}, "Homed", tr.root)
        ok("code-home-reads-the-named-folders: the mod's root is the folder its code_home names",
           RR.mod_root("Homed", tr.root) == P and RR.mod_root(MOD, tr.root) == P, RR.mod_root("Homed", tr.root))
        ok("code-home-reads-the-named-folders: a change outside `only` touches no check and is not listed undeclared",
           outside["rows"]["sc_hw"]["state"] == "untouched" and outside["rows"]["sc_h1"]["state"] == "untouched"
           and P + "/Source/C.cs" not in outside["undeclared"], (outside["rows"], outside["undeclared"]))
        ok("code-home-reads-the-named-folders: a change to an `only` path reruns the whole-mod check and its reader",
           inside["rows"]["sc_hw"]["state"] == "touched" and inside["rows"]["sc_h1"]["state"] == "touched",
           inside["rows"])
        ok("code-home-reads-the-named-folders: one own file declared is not the whole mod; the folder is",
           not w1 and w2, (one, w1, two, w2))
    finally:
        tr.close()


def _blob_parse_process():
    root, rows, tests = json.load(sys.stdin)
    counts = dict.fromkeys(("syms", "imports", "cs"), 0)

    def counted(kind, parse):
        def run(text):
            counts[kind] += 1
            return parse(text)
        return run

    with _disk(), patch.object(RR, "py_symbols", counted("syms", RR.py_symbols)), \
            patch.object(RR, "py_imports", counted("imports", RR.py_imports)), \
            patch.object(RR, "cs_units", counted("cs", RR.cs_units)):
        answer = RR.relate(root, MOD, tests, rows)
    print(json.dumps({"answer": answer, "counts": counts}))


def _blob_parse_in_child(tr, rows, tests):
    proc = subprocess.run([sys.executable, "-c", "from selftest_rerun_relation import _blob_parse_process; "
                           "_blob_parse_process()"], cwd=HERE, input=json.dumps([tr.root, rows, tests]),
                          capture_output=True, text=True, timeout=time_budget.CALL_S)
    if proc.returncode:
        raise RuntimeError("blob parse subprocess failed (%d): %s" % (proc.returncode, proc.stderr.strip()))
    return json.loads(proc.stdout)


def t_blob_parses_are_kept_across_processes():
    """Each content-addressed parse (py_symbols, py_imports, cs_units) of a mod git blob is kept in
    .git/rm_relate_blobs/ across processes, so when a commit edits one file of the mod and the whole-answer cache misses,
    unchanged old blobs load from disk with zero reparses (item RIMMANDRAKE_SPEED_PIPE_WHY_PYTHON_PARSE_THREE_SECONDS_OF_SIX)."""
    import gc
    name = "blob-parses-are-kept-across-processes"
    tr = Tree()
    try:
        P = "src/RimMandrake/Planted"
        tr.write(P + "/helper.py", "def h(x):\n    return x\n")
        tr.write(P + "/validation.py", "import helper\n" + VALIDATION_0.replace("helper_a(1)", "helper.h(helper_a(1))"))
        tr.write(P + "/Source/A.cs", HUB_CS)
        tests = {
            "sc_a_0": {"id": "sc_a_0", "kind": "live_minimal", "stage": "6", "tier": "t",
                       "file": P + "/validation.py", "entry": "scene_a", "reads": [P + "/Source/A.cs"]},
            "sc_a_1": {"id": "sc_a_1", "kind": "live_minimal", "stage": "6", "tier": "t",
                       "file": P + "/validation.py", "entry": "scene_a", "reads": [P + "/Source/A.cs"]},
            "sc_b_0": {"id": "sc_b_0", "kind": "live_minimal", "stage": "6", "tier": "t",
                       "file": P + "/validation.py", "entry": "scene_b", "reads": [P + "/Source/B.cs"]},
            "sc_b_1": {"id": "sc_b_1", "kind": "live_minimal", "stage": "6", "tier": "t",
                       "file": P + "/validation.py", "entry": "scene_b", "reads": [P + "/Source/B.cs"]},
        }
        tr.set_table(tests)
        c0 = tr.commit("c0")
        tr.edit(P + "/validation.py", "return x + 1", "return x + 2")
        tr.edit(P + "/Source/A.cs", "return 1;", "return 2;")
        c1 = tr.commit("c1")
        tr.edit(P + "/validation.py", "return x * 2", "return x * 3")
        tr.edit(P + "/Source/B.cs", "v = 0", "v = 1")
        tr.commit("c2")
        rows = {"sc_a_0": {"mod_sha": c0}, "sc_a_1": {"mod_sha": c1},
                "sc_b_0": {"mod_sha": c0}, "sc_b_1": {"mod_sha": c1}}

        with _disk():
            first = _blob_parse_in_child(tr, rows, tests)
            ok(name + ": first process computes and matches fresh answer",
               all(first["counts"].values()) and first["answer"] == _fresh_answer(tr, rows, tests), first["counts"])

            # Change one blob so the fresh interpreter cannot answer from the whole-relation cache.
            tr.edit(P + "/validation.py", "return x * 3", "return x * 4")
            tr.commit("c3 validation edit")
            second = _blob_parse_in_child(tr, rows, tests)
            fresh2 = _fresh_answer(tr, rows, tests)
            ok(name + ": second process parses only the new Python blob and no C# blobs",
               second["counts"] == {"syms": 1, "imports": 1, "cs": 0}, second["counts"])
            ok(name + ": answer from kept blob parses equals fresh uncached answer",
               second["answer"] == fresh2, (second["answer"]["rows"], fresh2["rows"]))

            real_ps = RR.py_symbols
            # An unrelated commit outside the mod must still hit whole-answer cache (proves Git.reads was recorded on blob cache hits)
            tr.write("elsewhere/other.txt", "outside\n")
            head_out = tr.commit("unrelated after blob hit")
            moved, computed_out = _kept_answer(tr, rows, tests)
            ok(name + ": whole-answer cache still hits across an unrelated commit after blob-cache-assisted relate",
               not computed_out and moved["new"] == head_out and moved == _fresh_answer(tr, rows, tests),
               (computed_out, moved["new"], head_out))

            # Loaded C# units share interned words, share arity frozensets, and leave no reference cycle
            RR.forget()
            rel_load = RR.Relation(tr.root, MOD, tests)
            gc.collect()
            was_gc = gc.isenabled()
            gc.disable()
            try:
                u_a = rel_load._cs(c1, P + "/Source/A.cs")
                u_b = rel_load._cs(c0, P + "/Source/A.cs")
                wa = {w: w for u in u_a.values() for w in u.refs | set(u.calls)}
                wb = [w for u in u_b.values() for w in u.refs | set(u.calls) if w in wa]
                pool = {v: v for u in u_a.values() for v in u.calls.values() if isinstance(v, frozenset)}
                sb = [v for u in u_b.values() for v in u.calls.values()]
                shared_arities = [v for v in sb if v in pool]
                words_ok = bool(wb) and all(w is wa[w] for w in wb)
                arities_ok = bool(shared_arities) and all(isinstance(v, frozenset) for v in sb) and all(pool[v] is v for v in shared_arities)
                del u_a, u_b, wa, wb, pool, sb, shared_arities, rel_load
                RR.forget()
                left = gc.collect()
            finally:
                if was_gc:
                    gc.enable()
            ok(name + ": loaded C# parses keep interned words, shared arity frozensets, and zero reference cycles",
               words_ok and arities_ok and left == 0, {"words_ok": words_ok, "arities_ok": arities_ok, "cyclic_left": left})

            # Corrupt the symbol cache for a blob the next relation still reads.
            path = P + "/validation.py"
            original_blob = tr.git("rev-parse", "%s:%s" % (c0, path))
            original_text = tr.git("show", "%s:%s" % (c0, path))
            blob_dir = os.path.join(tr.root, ".git", RR.BLOB_DISK_DIR)
            corrupt_file = os.path.join(blob_dir, "syms_%s.json" % original_blob)
            cached = os.path.isfile(corrupt_file)
            ok(name + ": the original validation.py blob has a kept symbol parse", cached, corrupt_file)
            if cached:
                with open(corrupt_file, "wb") as f:
                    f.write(zlib.compress(b"{broken json"))
            tr.edit(path, "return x * 4", "return x * 5")
            tr.commit("c4 after corrupt blob")

            reparses = []

            def count_original(text):
                if text.strip() == original_text:
                    reparses.append(1)
                return real_ps(text)

            with patch.object(RR, "py_symbols", count_original):
                got_corrupt, comp_corrupt = _kept_answer(tr, rows, tests)
            ok(name + ": the corrupt symbol entry is reparsed once and the answer matches fresh",
               comp_corrupt and len(reparses) == 1 and got_corrupt == _fresh_answer(tr, rows, tests),
               {"computed": comp_corrupt, "original blob reparses": len(reparses)})

            # RM_PARSE_DISK=0 disables the per-blob parse cache
            tr.edit(P + "/validation.py", "return x * 5", "return x * 6")
            tr.commit("c5 parse disk off")
            counts2 = {"syms": 0}
            RR.py_symbols = lambda t: (counts2.__setitem__("syms", counts2["syms"] + 1), real_ps(t))[1]
            try:
                with patch.dict(os.environ, {"RM_PARSE_DISK": "0"}):
                    got_off, _ = _kept_answer(tr, rows, tests)
            finally:
                RR.py_symbols = real_ps
            ok(name + ": RM_PARSE_DISK=0 bypasses kept blob parses and reparses all distinct Python blobs",
               counts2["syms"] >= 3 and got_off == _fresh_answer(tr, rows, tests), counts2)

            # Changed rerun_relation.py invalidates kept blob parses
            code_dir = tempfile.mkdtemp(prefix="rerun_relation_blob_code_")
            try:
                for nm in ("rerun_relation.py", "declaration_check.py", "mod_built.py"):
                    shutil.copyfile(os.path.join(RR.HERE, nm), os.path.join(code_dir, nm))
                with open(os.path.join(code_dir, "rerun_relation.py"), "ab") as f:
                    f.write(b"\n# changed parser version\n")
                counts3 = {"syms": 0}
                RR.py_symbols = lambda t: (counts3.__setitem__("syms", counts3["syms"] + 1), real_ps(t))[1]
                try:
                    with patch.object(RR, "HERE", code_dir):
                        got_ver, _ = _kept_answer(tr, rows, tests)
                finally:
                    RR.py_symbols = real_ps
                ok(name + ": changed rerun_relation.py code invalidates kept blob parses",
                   counts3["syms"] >= 3 and got_ver == _fresh_answer(tr, rows, tests), counts3)
            finally:
                shutil.rmtree(code_dir, ignore_errors=True)

            # Unparseable .py and .cs blobs work identically with blob cache on and off
            tr.write(P + "/validation.py", "def broken(:\n")
            tr.write(P + "/Source/A.cs", "class A { /* unclosed\n")
            tr.commit("c6 syntax errors")
            got_bad1, _ = _kept_answer(tr, rows, tests)
            ok(name + ": unparseable .py and .cs blobs match fresh answer on first run",
               got_bad1 == _fresh_answer(tr, rows, tests), (got_bad1["rows"], _fresh_answer(tr, rows, tests)["rows"]))
            tr.edit(P + "/Source/B.cs", "v = 1", "v = 2")
            tr.commit("c7 B edit with cached bad blobs")
            got_bad2, _ = _kept_answer(tr, rows, tests)
            ok(name + ": unparseable .py and .cs blobs match fresh answer after another edit",
               got_bad2 == _fresh_answer(tr, rows, tests), (got_bad2["rows"], _fresh_answer(tr, rows, tests)["rows"]))

            # Non-git runner, RM_RELATE_DISK=0, RM_PARSE_DISK=0, and clone with no .git keep nothing
            nogit = lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b"")    # noqa: E731
            rel_nogit_runner = RR.Relation(tr.root, MOD, tests, runner=nogit)
            with patch.dict(os.environ, {"RM_RELATE_DISK": "0"}):
                rel_disk_off = RR.Relation(tr.root, MOD, tests)
            with patch.dict(os.environ, {"RM_PARSE_DISK": "0"}):
                rel_parse_off = RR.Relation(tr.root, MOD, tests)
            plain = tempfile.mkdtemp(prefix="rerun_relation_blob_nogit_")
            try:
                rel_no_gitdir = RR.Relation(plain, MOD, tests, runner=subprocess.run)
            finally:
                shutil.rmtree(plain, ignore_errors=True)
            ok(name + ": non-git runner, RM_RELATE_DISK=0, RM_PARSE_DISK=0, and clone without .git disable blob disk cache",
               getattr(rel_nogit_runner, "_blob_disk", "missing") is None
               and getattr(rel_disk_off, "_blob_disk", "missing") is None
               and getattr(rel_parse_off, "_blob_disk", "missing") is None
               and getattr(rel_no_gitdir, "_blob_disk", "missing") is None,
               (getattr(rel_nogit_runner, "_blob_disk", "missing"),
                getattr(rel_disk_off, "_blob_disk", "missing"),
                getattr(rel_parse_off, "_blob_disk", "missing"),
                getattr(rel_no_gitdir, "_blob_disk", "missing")))

            # Stale blob files older than DISK_KEEP_S are removed on write
            if os.path.isdir(blob_dir):
                stale = os.path.join(blob_dir, "syms_" + ("0" * 40) + ".json")
                with open(stale, "w") as f:
                    f.write("{}")
                old_t = time.time() - RR.DISK_KEEP_S - 60
                os.utime(stale, (old_t, old_t))
                tr.write(P + "/validation.py", VALIDATION_0)
                tr.commit("c8 trigger prune")
                _kept_answer(tr, rows, tests)
                ok(name + ": blob files not asked for in three days are removed", not os.path.exists(stale), stale)
    finally:
        tr.close()


def t_python_blob_is_parsed_once_for_imports_and_symbols():
    """In a cold relation (no disk parse cache), a changed Python file that py_closure reads for imports and _touches
    reads for symbols is passed to ast.parse once per distinct blob, not twice (item
    RIMMANDRAKE_SPEED_PIPE_WHY_PYTHON_PARSE_THREE_SECONDS_OF_SIX)."""
    name = "python-blob-is-parsed-once-for-imports-and-symbols"
    tr = Tree()
    try:
        P = "src/RimMandrake/Planted"
        tr.write(P + "/helper.py", "def h(x):\n    return x + 1\n")
        tr.write(P + "/validation.py", "import helper\n" + VALIDATION_0.replace("helper_a(1)", "helper.h(helper_a(1))"))
        tests = {
            "sc_a": {"id": "sc_a", "kind": "live_minimal", "stage": "6", "tier": "t",
                     "file": P + "/validation.py", "entry": "scene_a"},
            "sc_b": {"id": "sc_b", "kind": "live_minimal", "stage": "6", "tier": "t",
                     "file": P + "/validation.py", "entry": "scene_b"},
        }
        tr.set_table(tests)
        c0 = tr.commit("c0")
        tr.edit(P + "/validation.py", "return x + 1", "return x + 9")
        tr.commit("c1")
        rows = {"sc_a": {"mod_sha": c0}, "sc_b": {"mod_sha": c0}}

        parse_counts = {}
        real_parse = RR.ast.parse

        def counting_parse(src, *a, **k):
            parse_counts[src] = parse_counts.get(src, 0) + 1
            return real_parse(src, *a, **k)

        RR.forget()
        RR.ast.parse = counting_parse
        try:
            res = RR.relate(tr.root, MOD, tests, rows)
        finally:
            RR.ast.parse = real_parse
        ok(name + ": each distinct Python blob is parsed once for both imports and symbols (not twice)",
           bool(parse_counts) and max(parse_counts.values()) == 1,
           {"max_parses_per_blob": max(parse_counts.values()) if parse_counts else 0, "counts": list(parse_counts.values())})
        ok(name + ": relation answer matches expected touched/untouched rows",
           res["rows"]["sc_a"]["state"] == "touched" and res["rows"]["sc_b"]["state"] == "untouched",
           res["rows"])
        RR.forget()
        rel_drop = RR.Relation(tr.root, MOD, tests)
        rel_drop.py_closure([P + "/validation.py"], c0)
        had_tmp = bool(rel_drop._ast_tmp)
        rel_drop.drop(c0)
        ok(name + ": drop clears the transient AST cache",
           had_tmp and not rel_drop._ast_tmp, {"had_tmp": had_tmp, "after_drop": len(rel_drop._ast_tmp)})
        RR.forget()
        rel_end = RR.Relation(tr.root, MOD, tests)
        rel_end._ast_tmp["planted_blob"] = ("x = 1\n", None)
        RR._relate(rel_end, tests, {})
        ok(name + ": _relate clears the transient AST cache on finish",
           not rel_end._ast_tmp, {"after_relate": len(rel_end._ast_tmp)})
    finally:
        tr.close()


def t_a_kept_parse_is_tagged_with_the_code_the_process_runs():
    """A process that imported rerun_relation.py before a pull replaced the file tags its kept parses and answers with the
    code it runs, not with the file now on disk (dispatch clone 2026-12-12 15:29:41: old-parser output under the new tag)."""
    import importlib.util
    name = "a-kept-parse-is-tagged-with-the-code-the-process-runs"
    tr = Tree()
    code_dir = tempfile.mkdtemp(prefix="rerun_relation_loaded_code_")
    try:
        for nm in ("rerun_relation.py", "declaration_check.py", "mod_built.py"):
            shutil.copyfile(os.path.join(RR.HERE, nm), os.path.join(code_dir, nm))

        def load():
            spec = importlib.util.spec_from_file_location("rr_loaded_%d" % time.time_ns(),
                                                          os.path.join(code_dir, "rerun_relation.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
        tests = table()
        rows = all_rows(tr.base)
        env = {k: v for k, v in os.environ.items() if k not in ("RM_RELATE_DISK", "RM_PARSE_DISK")}
        with patch.dict(os.environ, env, clear=True):
            old = load()
            blob_before = old._blob_disk_slot(tr.root, subprocess.run)
            slot_before = old._disk_slot(old.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
            with open(os.path.join(code_dir, "rerun_relation.py"), "ab") as f:      # the pull: a new parser on disk
                f.write(b"\n# a newer parser\n")
            blob_after = old._blob_disk_slot(tr.root, subprocess.run)
            slot_after = old._disk_slot(old.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
            fresh = load()      # a process started after the pull runs the new parser
            blob_new = fresh._blob_disk_slot(tr.root, subprocess.run)
            slot_new = fresh._disk_slot(fresh.Relation(tr.root, MOD, tests), tests, rows, None, False, None, subprocess.run)
        ok(name + ": a parse kept after the pull by the old process keeps the old tag",
           blob_before is not None and blob_after == blob_before, (blob_before, blob_after))
        ok(name + ": an answer kept after the pull by the old process keeps the old key",
           slot_before is not None and slot_after == slot_before, (slot_before, slot_after))
        ok(name + ": a process started after the pull tags with the new parser, so the old process's files are never read by it",
           blob_new is not None and blob_new != blob_before and slot_new is not None and slot_new[1] != slot_before[1],
           (blob_new, blob_before))
    finally:
        shutil.rmtree(code_dir, ignore_errors=True)
        tr.close()


def main():
    if "--mutate" in sys.argv:
        _mutate(sys.argv[sys.argv.index("--mutate") + 1])
    before = _ledger_digest()
    t_declared_paths_are_exercises_reads_and_file()
    t_code_home_reads_the_named_folders()
    t_the_kept_answer_equals_the_fresh_answer()
    t_a_kept_answer_checks_ancestry_when_the_tree_is_unchanged()
    t_a_kept_answer_stands_only_for_the_same_question()
    t_blob_parses_are_kept_across_processes()
    t_python_blob_is_parsed_once_for_imports_and_symbols()
    t_a_kept_parse_is_tagged_with_the_code_the_process_runs()
    t_untouched_row_counts()
    t_touched_check_reruns()
    t_undeclared_change_reruns_nothing_and_is_listed()
    t_shipped_csharp_reruns_the_live_checks_that_name_none()
    t_rebuilt_dll_relates_by_its_srchash()
    t_unreadable_relation_reruns_alone()
    t_whole_mod_check_reruns_on_any_change()
    t_whole_mod_check_skips_hashignored()
    t_media_bytes_alone_touch_no_whole_mod_check()
    t_csharp_relates_by_source_file()
    t_csharp_relates_by_scene_section()
    t_csharp_code_after_a_switch_runs_when_a_section_falls_out()
    t_csharp_reads_the_types_it_names()
    t_declared_exercises_bound_the_types_named()
    t_python_relates_by_symbol()
    t_python_module_attribute_reaches_only_its_module()
    t_python_def_name_is_no_row_id()
    t_python_chain_registration_is_the_other_files()
    t_python_tuple_assignment_relates_by_name()
    t_python_dict_call_table_relates_by_key()
    t_keyed_module_write_follows_its_key()
    t_shared_module_effects_still_run()
    t_first_version_plans_all_checks()
    t_module_docstring_relates_only_to_its_readers()
    t_entry_anchors_in_its_own_file()
    t_own_scene_script_is_read_whole()
    t_python_guarded_block_relates_by_name()
    t_entry_that_names_its_own_file_is_read_whole()
    t_declaration_edit_relates_under_both_declarations()
    t_import_setup_follows_the_scene()
    t_aliased_import_reaches_its_definition()
    t_csharp_unknown_scope_is_local()
    t_certificate_red_seen_follows_the_entry()
    t_json_relates_by_entry()
    t_renamed_scene_is_no_change_to_its_showcase()
    t_spec_change_reruns()
    t_rows_from_several_builds()
    t_walk_not_the_source_is_one_deploy()
    t_stale_walk_folder_still_reads_the_source_change()
    t_tier_list_of_any_install_here_counts()
    t_mod_list_only_reruns_related_rows()
    t_full_list_is_the_mods_the_game_can_load()
    t_a_path_outside_the_repo_is_not_in_the_change()
    t_python_imports_read_once_per_commit()
    t_commit_reads_shared_across_relations()
    t_csharp_held_once_per_file_content()
    t_relation_holds_no_copy_per_old_commit()
    t_repeated_relation_reads_nothing_again()
    t_one_status_read_starts_a_few_git_processes()
    t_batched_git_reads_equal_the_per_file_reads()
    t_csharp_parse_leaves_no_cycle()
    t_csharp_parses_share_their_words()
    t_python_read_once_per_content()
    t_tick_frees_the_shared_store_after_each_mod()
    t_csharp_part_relates_by_its_members()
    t_unknown_part_relates_whole()
    t_reached_part_follows_the_declared_csharp()
    t_part_file_follows_what_the_other_declared_csharp_calls()
    t_part_words_are_shared_by_declaration()
    t_part_hits_are_read_once_per_declaration()
    t_changed_member_no_check_declares_is_listed()
    t_declared_none_is_read_as_no_csharp()
    t_reading_counts_live_checks_that_name_no_csharp_member()
    t_tick_uses_deploy_build_without_walking()
    t_earlier_version_rows_carry_by_the_relation()
    t_newest_row_of_any_version_decides()
    t_new_or_changed_check_in_the_version_runs()
    t_early_row_before_the_version_opened_is_the_earlier_versions()
    ok("the run left infrastructure/state/ledger/events/ unchanged", _ledger_digest() == before)
    print("%d of %d checks failed" % (len(FAILS), len(SEEN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
