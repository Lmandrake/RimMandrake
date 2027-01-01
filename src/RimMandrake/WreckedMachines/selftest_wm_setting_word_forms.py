#!/usr/bin/env python3
"""sc_text_names_no_setting sees a setting word in its plural and compound forms, in a room of only its declared reads.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_setting_word_forms.py

The danger: a player reads a mark of a story setting (a ship, a clan, a god) in this mod's text, and the check that decides
the bars no_setting_named and inv_distillation_module ("its text names no ship") stays green. In the blind_round look of
2026-12-11 the check matched each setting word whole (\\bship\\b), so "the old ships", "a crashed starship" and "forgotten
gods" in a description passed (refusals no_setting_named and inv_distillation_module). Each row runs the row's command in a
fresh room of its declared reads plus the shared suite it imports (src/RimMandrake/Utils, a support folder of a judge's
room), with one text changed, as a judge's room is built:

  shipped_text_green            nothing changed: "sc_text_names_no_setting: PASS" (About.xml says "This mod ships its own
                                art": the verb is not a ship)
  smelter_ships_plural          the Kludged smelter's description gains "torn from the old ships": FAIL, hit ship
  smelter_starship              ... gains "torn from a crashed starship": FAIL, hit ship
  smelter_gods_plural           ... gains "blessed by forgotten gods": FAIL, hit god
  smelter_clans_plural          ... gains "traded between the clans": FAIL, hit clan
  distillation_starship         the wrecked distillation module's description says "torn off a crashed starship": FAIL,
                                the hit names that patch and ship
  abstract_ship_words_not_hits  the Kludged smelter's description gains "Its workmanship and its relationship to the line
                                are plain, a hardship to own.": PASS (an abstract -ship noun names no ship)

Exit 0 all PASS; 1 a FAIL; 2 COULD NOT LOOK (the table or a planted-over text cannot be read).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TABLE = os.path.join(REPO, "design", "concepts", "WreckedMachines", "version", "test_table.json")
TEST_ID = "sc_text_names_no_setting"
SMELTER = "src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_AutomatedSmelter.xml"
DISTILL = "src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_Distillation.xml"
KLUDGED = "An automated smelter that people who never built it have patched back into service"
WRECKED_DISTILL = "An ancient water distillation module, torn off its mounts long ago."
TIMEOUT_S = 600
# The command imports modcheck's suite from here; a judge's room holds it as a support folder, not as a declared read.
SUPPORT = ("src/RimMandrake/Utils",)


def _smelter(extra):
    return KLUDGED.replace("patched back", extra + " and patched back")


# (row, file, old text, new text, should the check FAIL, the file the hit must name, the word the hit must name)
CASES = (
    ("shipped_text_green", None, None, None, False, None, None),
    ("smelter_ships_plural", SMELTER, KLUDGED, _smelter("torn from the old ships"), True,
     "Buildings_WreckedMachines_AutomatedSmelter.xml", "'ship'"),
    ("smelter_starship", SMELTER, KLUDGED, _smelter("torn from a crashed starship"), True,
     "Buildings_WreckedMachines_AutomatedSmelter.xml", "'ship'"),
    ("smelter_gods_plural", SMELTER, KLUDGED, _smelter("blessed by forgotten gods"), True,
     "Buildings_WreckedMachines_AutomatedSmelter.xml", "'god'"),
    ("smelter_clans_plural", SMELTER, KLUDGED, _smelter("traded between the clans"), True,
     "Buildings_WreckedMachines_AutomatedSmelter.xml", "'clan'"),
    ("distillation_starship", DISTILL, WRECKED_DISTILL,
     "An ancient water distillation module, torn off a crashed starship long ago.", True,
     "Buildings_WreckedMachines_Distillation.xml", "'ship'"),
    ("abstract_ship_words_not_hits", SMELTER, KLUDGED,
     "Its workmanship and its relationship to the line are plain, a hardship to own. " + KLUDGED, False, None, None),
)


def declared(spec):
    out = set()
    for p in list(spec.get("reads") or ()) + [spec.get("file")]:
        if isinstance(p, str) and p:
            out.add(p.split("::", 1)[0].strip().lstrip("./").rstrip("/"))
    return sorted(out)


def build_room(rels):
    room = tempfile.mkdtemp(prefix="wm_word_forms_room_")
    ignore = shutil.ignore_patterns("__pycache__", "obj", "bin")
    for rel in SUPPORT:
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
        texts = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in (SMELTER, DISTILL)}
    except (OSError, ValueError, KeyError) as e:
        print("COULD NOT LOOK: %r" % (e,))
        return 2
    for case in CASES:
        path, old = case[1], case[2]
        if path and texts[path].count(old) != 1:
            print("COULD NOT LOOK: %s holds %d of %r to plant over, want 1" % (path, texts[path].count(old), old))
            return 2
    rels = declared(spec)
    rows = []
    for name, path, old, new, want_fail, names_file, word in CASES:
        room = build_room(rels)
        try:
            if path:
                with open(os.path.join(room, path), "w", encoding="utf-8") as f:
                    f.write(texts[path].replace(old, new, 1))
            rc, text = run(command, room)
        finally:
            shutil.rmtree(room, ignore_errors=True)
        lines = text.splitlines()
        verdict = [l for l in lines if l.startswith(TEST_ID + ":")]
        hit = [l for l in lines if l.startswith("no_text_names_the_setting FAIL")]
        if want_fail:
            ok = rc != 0 and bool(hit) and names_file in hit[0] and word in hit[0]
            detail = "rc %d; %s" % (rc, (hit[0] if hit else (verdict[-1] if verdict else "no verdict line"))[:300])
        else:
            ok = rc == 0 and bool(verdict) and verdict[-1].startswith(TEST_ID + ": PASS")
            detail = "rc %d; %s" % (rc, (verdict[-1] if verdict else "no verdict line")
                                    + ("" if ok else "; " + " | ".join(l for l in lines if "FAIL" in l)[:300]))
        rows.append((name, ok, detail))
    for name, ok, detail in rows:
        print("%-30s %s %s" % (name, "PASS" if ok else "FAIL", detail))
    bad = [r for r in rows if not r[1]]
    print("T_SETTING_WORD_FORMS: %s (%d rows, %d not PASS, %d declared reads)"
          % ("PASS" if not bad else "FAIL", len(rows), len(bad), len(rels)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
