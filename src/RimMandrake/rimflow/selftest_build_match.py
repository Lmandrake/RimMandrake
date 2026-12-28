#!/usr/bin/env python3
"""Selftest for build_match.py: which source folder, packageId and big mod a mod name stands for, and a small list's repo
mods. Offline: temp folders stand in for the repo, and two readings use this checkout's own mods."""
import errno
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_match as B     # noqa: E402

FAILS = []
ABOUT = ("<ModMetaData><name>x</name><modDependencies><li><packageId>%s</packageId></li></modDependencies>"
         "<packageId>%s</packageId></ModMetaData>")


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def mod(root, name, pid, dep="brrainz.harmony", tier="RimMandrake"):
    write(os.path.join(root, "src", tier, name, "About", "About.xml"), ABOUT % (dep, pid))


def compose(root, d):
    write(os.path.join(root, "src", "RimMandrake", "Biomes.compose.json"), d if isinstance(d, str) else json.dumps(d))


def t_package_id_and_folder(root):
    mod(root, "TestMod", "Mandrake.RM.TestMod")
    mod(root, "SwMod", "mandrake.rsw.swmod", tier="RimStarWars")
    check(B.mod_package_id(root, "TestMod") == "mandrake.rm.testmod",
          "the packageId is the About.xml's top-level one, lower-case (a dependency's packageId is not it)")
    check(B.mod_package_id(root, "SwMod") == "mandrake.rsw.swmod", "a RimStarWars mod resolves")
    check(B.mod_package_id(root, "Nothing") is None, "a mod with no folder has no packageId")
    real, left = B.ET.parse, [1]

    def flaky(p):
        if left[0]:
            left[0] -= 1
            raise OSError(errno.ENOMEM, "Cannot allocate memory", p)
        return real(p)
    with patch.object(B.ET, "parse", flaky), patch.object(B, "RETRY_PAUSE_S", 0):
        check(B.mod_package_id(root, "TestMod") == "mandrake.rm.testmod" and not left[0],
              "an About.xml that the drive refuses once with ENOMEM is read again")


def t_composed(root):
    mod(root, "Comp", "mandrake.rm.comp")
    mod(root, "Later", "mandrake.rm.later")
    mod(root, "Scarlands", "mandrake.rm.scarlands")
    check(B.composed_into(root, "Comp") is None, "with no composition file a mod is not composed")
    compose(root, {"compose_wave": 1, "about": {"packageId": "Mandrake.RM.Biomes"}, "target": "RimMandrake.Biomes",
                   "shell": {"source": "BiomesShell"},
                   "entries": [{"key": "Comp", "source": "Comp", "wave": 1}, {"key": "Later", "source": "Later", "wave": 2},
                               {"key": "Warscar", "source": "Scarlands", "wave": 0}]})
    want = ("mandrake.rm.biomes", "RimMandrake.Biomes")
    check(B.composed_into(root, "Comp") == want and B.composed_into(root, "Later") is None,
          "an entry of the composed waves is composed; one of a later wave is not")
    check(B.composed_into(root, "Scarlands") == B.composed_into(root, "Warscar") == want
          and B.mod_package_id(root, "Warscar") == "mandrake.rm.scarlands",
          "an entry with key != source resolves by both names")
    for bad in ("{not json", json.dumps({"compose_wave": 1, "entries": ["Comp"]})):
        compose(root, bad)
        check(B.composed_into(root, "Comp") == B.COMPOSE_UNREADABLE,
              "an unreadable composition file is COMPOSE_UNREADABLE, never 'not composed' (%s)" % bad[:12])
    os.unlink(B.compose_file(root))


def t_small_list(root):
    mod(root, "Lib", "mandrake.rm.lib")
    mod(root, "User", "mandrake.rm.user", dep="mandrake.rm.lib")
    got = [(r["mod"], r["composed"]) for r in B.list_repo_mods(root, "User")]
    check(got == [("User", False), ("Lib", False)], "a mod with no small list brings the repo mods that it needs: %s" % got)
    write(os.path.join(root, "design", "concepts", "User", "version", "small_list.json"), "{broken")
    try:
        B.list_repo_mods(root, "User")
        said = None
    except B.ListUnreadable as e:
        said = str(e)
    check(said and "small_list.json" in said, "a small list that cannot be read raises, never a shorter list: %s" % said)


def t_a_mod_built_in_other_mods_folders():
    d = B._mod_src_dir(B.REPO, "DirectSun")
    check(os.path.isdir(d) and B.mod_package_id(B.REPO, "DirectSun"),
          "a mod that code_home.json builds inside other mods (DirectSun) reads its first home (%s)" % os.path.relpath(d, B.REPO))
    a, b = "src/RimMandrake/A", "src/RimMandrake/B"

    def homes(text, there=(a, b)):
        return B.MB.code_homes("M", lambda rel: text, lambda rel: rel in there)
    check(homes(None, ("src/RimStarWars/M",)) == ([{"folder": "src/RimStarWars/M", "only": None}], None),
          "with no code_home.json the one folder that exists is the home")
    good = homes(json.dumps({"homes": [{"folder": a + "/", "only": [a + "/Source/X/"]}, {"folder": b}]}))
    check(good == ([{"folder": a, "only": [a + "/Source/X"]}, {"folder": b, "only": None}], None), "two homes: %s" % (good,))
    for text, word in (("{not json", "parse"), (json.dumps({"homes": []}), "no homes"),
                       (json.dumps({"homes": [{"folder": "src/RimMandrake/Gone"}]}), "absent"),
                       (json.dumps({"homes": [{"folder": "docs/x"}]}), "shipping folder"),
                       (json.dumps({"homes": [{"folder": a, "only": [b + "/Source"]}]}), "outside")):
        got, why = homes(text)
        check(got == [] and word in (why or ""), "a code_home.json that cannot be used gives no home and says why (%s): %s"
              % (word, why))


def main():
    root = tempfile.mkdtemp(prefix="build_match_selftest_")
    try:
        for t in (t_package_id_and_folder, t_composed, t_small_list):
            t(root)
        t_a_mod_built_in_other_mods_folders()
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
