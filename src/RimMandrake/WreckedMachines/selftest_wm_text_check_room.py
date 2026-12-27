#!/usr/bin/env python3
"""sc_text_names_no_setting runs in a room that holds only what its test-table row declares (bar no_setting_named).

    python3 src/RimMandrake/WreckedMachines/selftest_wm_text_check_room.py

A judge's room is built from each check's `file` and `reads`. The check once read the canon library
design/RimStarWars/canon_references (191 MB, not declared), so in a judge's room it stopped at its start and was red on
every tree (blind_round look of 2026-12-06, refusal no_setting_named). The names now ship beside validation.py, in
canon_names.txt, which the declared read src/RimMandrake/WreckedMachines covers.

  names_match_library     canon_names.txt holds exactly the names that the canon library gives (one per entry folder;
                          `chak_root` reads "chak root", every `droid_*` entry reads "droid"; an entry in
                          BASE_GAME_WORDS gives no name). Checked only where the library is in the tree; a judge's room
                          has no library and this row says so.
  room_runs_the_check     the row's command, run in a room of its declared reads, ends "sc_text_names_no_setting: PASS".
  room_sees_planted_label the same room with the Refurbished smelter labelled "repaired automated smelter" ends FAIL,
                          and the hit names that label (not the start): the check still sees in the room.

Exit 0 all PASS; 1 a FAIL; 2 COULD NOT LOOK (the table or the smelter def cannot be read).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TABLE = os.path.join(REPO, "design", "concepts", "WreckedMachines", "version", "test_table.json")
LIBRARY = os.path.join(REPO, "design", "RimStarWars", "canon_references")
NAMES = os.path.join(HERE, "canon_names.txt")
SMELTER = "src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_AutomatedSmelter.xml"
TEST_ID = "sc_text_names_no_setting"
PASS_LINE = TEST_ID + ": PASS"
TIMEOUT_S = 600
# Library entries that are the base game's own words. The bar no_setting_named excludes such words ("the base game's own words
# ... are not a setting"), so canon_names.txt may not hold them: a text of this mod that says "human" names no story setting.
# `human` is the library's wardrobe of Star Wars people (its defName is the vanilla xenotype Baseliner).
BASE_GAME_WORDS = frozenset(("human",))


def library_names(lib):
    """The Star Wars names the library gives: one per entry folder, without BASE_GAME_WORDS."""
    entries = [n for n in os.listdir(lib) if os.path.isdir(os.path.join(lib, n)) and re.match(r"[a-z][a-z0-9_]+$", n)]
    names = set()
    for n in entries:
        if n.startswith("droid_"):
            names.add("droid")
        elif len(n) >= 4 and n not in BASE_GAME_WORDS:
            names.add(n.replace("_", " "))
    return sorted(names)


def declared(spec):
    out = set()
    for p in list(spec.get("reads") or ()) + [spec.get("file")]:
        if isinstance(p, str) and p:
            out.add(p.split("::", 1)[0].strip().lstrip("./").rstrip("/"))
    return sorted(out)


def build_room(rels):
    room = tempfile.mkdtemp(prefix="wm_text_room_")
    ignore = shutil.ignore_patterns("__pycache__", "obj", "bin")
    # The command imports modcheck's suite from src/RimMandrake/Utils; a judge's room holds it as a support folder, not as a
    # declared read, and without it the command stops at "modcheck not importable" on every tree.
    for rel in ("src/RimMandrake/Utils",):
        os.makedirs(os.path.dirname(os.path.join(room, rel)), exist_ok=True)
        os.symlink(os.path.join(REPO, rel), os.path.join(room, rel))
    for rel in rels:
        src, dst = os.path.join(REPO, rel), os.path.join(room, rel)
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)
        elif os.path.isfile(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    return room


def run(command, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run(["bash", "-c", command], cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
    return r.returncode, r.stdout + r.stderr


def main():
    try:
        with open(TABLE, encoding="utf-8") as f:
            spec = json.load(f)["tests"][TEST_ID]
        command = spec["command"]
        smelter = open(os.path.join(REPO, SMELTER), encoding="utf-8").read()
    except (OSError, ValueError, KeyError) as e:
        print("COULD NOT LOOK: %r" % (e,))
        return 2
    good_label, bad_label = "<label>refurbished automated smelter</label>", "<label>repaired automated smelter</label>"
    if good_label not in smelter:
        print("COULD NOT LOOK: %s holds no %s to plant over" % (SMELTER, good_label))
        return 2
    rows = []

    if os.path.isdir(LIBRARY):
        want = library_names(LIBRARY)
        have = sorted(l.strip() for l in open(NAMES, encoding="utf-8") if l.strip() and not l.startswith("#")) \
            if os.path.isfile(NAMES) else None
        if have is None:
            rows.append(("names_match_library", False, "%s is missing; the library gives %d names" % (os.path.relpath(NAMES, REPO), len(want))))
        else:
            gone, extra = sorted(set(want) - set(have)), sorted(set(have) - set(want))
            rows.append(("names_match_library", not gone and not extra,
                         "%d names; library gives %d; missing %s; extra %s" % (len(have), len(want), gone[:6], extra[:6])))
    else:
        rows.append(("names_match_library", True, "no library in this tree (a judge's room); not compared"))

    rels = declared(spec)
    room = build_room(rels)
    try:
        rc, text = run(command, room)
        last = [l for l in text.splitlines() if l.startswith(TEST_ID + ":")]
        ok = rc == 0 and PASS_LINE in text
        rows.append(("room_runs_the_check", ok, "rc %d, %d declared reads; %s%s" % (
            rc, len(rels), last[-1] if last else "no verdict line",
            "" if ok else "; " + " | ".join(l[:200] for l in text.splitlines() if "FAIL" in l)[:600])))

        p = os.path.join(room, SMELTER)
        with open(p, "w", encoding="utf-8") as f:
            f.write(smelter.replace(good_label, bad_label, 1))
        rc2, text2 = run(command, room)
        hit = [l for l in text2.splitlines() if l.startswith("no_text_names_the_setting FAIL")]
        seen = rc2 != 0 and bool(hit) and "Buildings_WreckedMachines_AutomatedSmelter.xml" in hit[0] and "Repaired" in hit[0]
        rows.append(("room_sees_planted_label", seen, "rc %d; %s" % (
            rc2, hit[0][:240] if hit else " | ".join(l[:160] for l in text2.splitlines() if "FAIL" in l)[:400] or "no FAIL line")))
    finally:
        shutil.rmtree(room, ignore_errors=True)

    for name, ok, detail in rows:
        print("%-24s %s %s" % (name, "PASS" if ok else "FAIL", detail))
    bad = [r for r in rows if not r[1]]
    print("T_TEXT_CHECK_ROOM: %s (%d rows, %d not PASS)" % ("PASS" if not bad else "FAIL", len(rows), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
