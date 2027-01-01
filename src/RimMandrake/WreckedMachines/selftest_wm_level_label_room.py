#!/usr/bin/env python3
"""The text half of levels_told_apart is decided in a judge's room: sc_text_names_no_setting, run in a room of only its
declared reads, goes red when a level label says Repaired and only then.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_level_label_room.py

The three levels a player tells apart are Wrecked, Kludged and Refurbished; a label that calls a level "repaired" breaks
the agreement between picture and text (rule R_level_names). In the blind_round look of 2026-12-06 the check that reads the
labels stopped at its start in the judge's room (an undeclared canon library), so it was red on broken and unbroken text
alike and the bar went undecided (refusal levels_told_apart). Each row runs the row's command in a fresh room of its
declared reads, with one file changed:

  shipped_text_green              nothing changed: "sc_text_names_no_setting: PASS"
  smelter_label_repaired          the Refurbished smelter labelled "repaired automated smelter": FAIL, the hit names that
                                  file and Repaired
  distillation_label_repaired     the Refurbished distillation module labelled "repaired distillation module": FAIL, the
                                  hit names that patch and Repaired
  verb_in_description_not_a_hit   the Refurbished smelter's description gains "It can be repaired when it breaks down.":
                                  PASS (the lower-case verb in a description names no level)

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
SMELTER_DESC = "<description>An automated smelter refurbished from salvage"
TIMEOUT_S = 600

# (row, file, old text, new text, should the check FAIL, the file the hit must name)
CASES = (
    ("shipped_text_green", None, None, None, False, None),
    ("smelter_label_repaired", SMELTER, "<label>refurbished automated smelter</label>",
     "<label>repaired automated smelter</label>", True, "Buildings_WreckedMachines_AutomatedSmelter.xml"),
    ("distillation_label_repaired", DISTILL, "<label>refurbished distillation module</label>",
     "<label>repaired distillation module</label>", True, "Buildings_WreckedMachines_Distillation.xml"),
    ("verb_in_description_not_a_hit", SMELTER, SMELTER_DESC,
     "<description>It can be repaired when it breaks down. An automated smelter refurbished from salvage", False, None),
)


def declared(spec):
    out = set()
    for p in list(spec.get("reads") or ()) + [spec.get("file")]:
        if isinstance(p, str) and p:
            out.add(p.split("::", 1)[0].strip().lstrip("./").rstrip("/"))
    return sorted(out)


def build_room(rels):
    room = tempfile.mkdtemp(prefix="wm_label_room_")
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
        texts = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in (SMELTER, DISTILL)}
    except (OSError, ValueError, KeyError) as e:
        print("COULD NOT LOOK: %r" % (e,))
        return 2
    for _, path, old, _, _, _ in CASES:
        if path and old not in texts[path]:
            print("COULD NOT LOOK: %s holds no %r to plant over" % (path, old))
            return 2
    rels = declared(spec)
    rows = []
    for name, path, old, new, want_fail, names_file in CASES:
        room = build_room(rels)
        try:
            if path:
                with open(os.path.join(room, path), "w", encoding="utf-8") as f:
                    f.write(texts[path].replace(old, new, 1))
            rc, text = run(command, room)
        finally:
            shutil.rmtree(room, ignore_errors=True)
        verdict = [l for l in text.splitlines() if l.startswith(TEST_ID + ":")]
        hit = [l for l in text.splitlines() if l.startswith("no_text_names_the_setting FAIL")]
        if want_fail:
            ok = rc != 0 and bool(hit) and names_file in hit[0] and "Repaired" in hit[0]
            detail = "rc %d; %s" % (rc, (hit[0] if hit else " | ".join(l for l in text.splitlines() if "FAIL" in l) or "no FAIL line")[:300])
        else:
            ok = rc == 0 and bool(verdict) and verdict[-1].startswith(TEST_ID + ": PASS")
            detail = "rc %d; %s" % (rc, (verdict[-1] if verdict else "no verdict line")
                                    + ("" if ok else "; " + " | ".join(l for l in text.splitlines() if "FAIL" in l)[:300]))
        rows.append((name, ok, detail))
    for name, ok, detail in rows:
        print("%-30s %s %s" % (name, "PASS" if ok else "FAIL", detail))
    bad = [r for r in rows if not r[1]]
    print("T_LEVEL_LABEL_ROOM: %s (%d rows, %d not PASS, %d declared reads)" % ("PASS" if not bad else "FAIL", len(rows), len(bad), len(rels)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
