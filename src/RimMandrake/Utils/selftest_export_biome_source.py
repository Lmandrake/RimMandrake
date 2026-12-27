#!/usr/bin/env python3
"""Selftest of export_biome_source.sh: an export of the biome source removes the exports that nothing reads any more.

    python3 selftest_export_biome_source.py      exit 0 green, 1 a red

The danger it guards: each export is about 1 GB and has the commit in its name, so each run left one more folder for ever
(4 dead ones, 4 GB, on 2026-12-26 on Archmagi's root disk). The opposite danger: the export that a reader still has open,
or that a person marked KEEP, goes. A throwaway HOME, clone and origin; the real folders are never touched.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(tempfile.mkdtemp(prefix="biome-export-"))
ENV = dict(os.environ, HOME=str(BASE / "home"), RM_CLONE=str(BASE / "clone"), GIT_CONFIG_GLOBAL="/dev/null",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
FILES = ["src/RimMandrake/Cauldron/a.txt", "src/Directory.Build.props", "src/Directory.Build.targets",
         "src/RimUtinni/EmpirePursuit/a.txt", "src/RimUtinni/ShipShields/a.txt", "src/RimUtinni/PropaneLakeMechanics/a.txt",
         "src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RUT_PropaneLakeFauna.xml", "GUIDING_PRINCIPLES.md",
         "design/concepts/X/VISION.md", "design/RimMandrake/a.md"]
FAILS = []


def check(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def run(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True, env=ENV).stdout.strip()


def export(n):
    """Commit version n on origin, export it, and return the folder that biomes-main names."""
    seed = BASE / "seed"
    for f in FILES:
        (seed / f).parent.mkdir(parents=True, exist_ok=True)
        (seed / f).write_text("v%d\n" % n)
    run("git", "-C", str(seed), "add", ".")
    run("git", "-C", str(seed), "commit", "-qm", "v%d" % n)
    run("git", "-C", str(seed), "push", "-q", "origin", "HEAD:main")
    run("bash", str(HERE / "export_biome_source.sh"))
    return (tools / "biomes-main").resolve()


tools = BASE / "home" / "hansolo_tools"
try:
    run("git", "init", "-q", "--bare", "-b", "main", str(BASE / "origin.git"))
    run("git", "clone", "-q", str(BASE / "origin.git"), str(BASE / "seed"))
    run("git", "clone", "-q", str(BASE / "origin.git"), str(BASE / "clone"))
    # A symlink lets the exports live on another volume. The previous export must still survive cleanup.
    export_store = BASE / "export-store"
    export_store.mkdir()
    tools.parent.mkdir()
    tools.symlink_to(export_store, target_is_directory=True)
    other = tools / "cuisine-0123456789-v1"
    other.mkdir()
    kept = tools / "biomes-0000000000-v2"
    kept.mkdir()
    (kept / "KEEP").write_text("keep this\n")
    one, two = export(1), export(2)
    check(one.is_dir() and two.is_dir(), "the export before the newest stays: a run may still be copying from it")
    three = export(3)
    check(not one.exists(), "an export that two newer ones replaced is removed, though its files are read-only")
    check(two.is_dir() and three.is_dir() and (three / "GUIDING_PRINCIPLES.md").read_text() == "v3\n",
          "biomes-main is the newest export and the one before it stays")
    run("bash", str(HERE / "export_biome_source.sh"))
    check(two.is_dir() and three.is_dir(), "a second export of the same commit removes nothing more")
    check((kept / "KEEP").is_file() and other.is_dir(), "a folder with a KEEP file and the exports of other mods stay")
finally:
    subprocess.run(["chmod", "-R", "u+w", str(BASE)])
    shutil.rmtree(BASE, ignore_errors=True)
print("%s" % ("RED: %d" % len(FAILS) if FAILS else "GREEN"))
sys.exit(1 if FAILS else 0)
