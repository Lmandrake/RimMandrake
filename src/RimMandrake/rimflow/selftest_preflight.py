#!/usr/bin/env python3
"""Selftest of preflight.py: one test per promise of design/specs/2026-12-05-preflight-one-program/boundary.md.

Each test builds a hand-made mod in a temporary git tree (a fake repository), runs the real program over it and reads
the record it writes, through maturation.read_preflight_exit where the exit is the promise. No game, no model.

    python3 src/RimMandrake/rimflow/selftest_preflight.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preflight as PF  # noqa: E402
import maturation as M  # noqa: E402

MOD = "Mod"
CON = "design/concepts/Mod"
OFFLINE_MARKER = "offline_ran"
FAILS = []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text, indent=1))


def git(root, *a):
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=120).stdout.strip()


def table():
    return {
        "mod": MOD, "version": "0.1.0",
        "tests": {
            "T_OK": {"id": "T_OK", "kind": "offline", "stage": "4-5", "file": "src/Mod/selftest_ok.py",
                     "command": "python3 src/Mod/selftest_ok.py", "reads": ["src/Mod/A.cs"], "new": False},
            "sc_a": {"id": "sc_a", "kind": "live_minimal", "stage": "6", "file": "src/Mod/live.py", "entry": "scene_a",
                     "reads": ["src/Mod/live.py", "src/Mod/A.cs"], "why_game": "a live pawn", "item": "ITEM_A"},
            "LOOK": {"id": "LOOK", "kind": "look", "stage": "8", "file": None, "reads": []},
        },
        "bars": [{"id": "b1", "decides": ["sc_a"], "supports": ["LOOK"],
                  "every_decider_runnable_today": True, "offline_green_today": False, "any_test_runnable_today": True},
                 {"id": "b2", "decides": ["T_OK"], "supports": [],
                  "every_decider_runnable_today": True, "offline_green_today": True, "any_test_runnable_today": True}],
    }


def fixture(tt=None, extra=None, scene_requirements=None):
    root = tempfile.mkdtemp(prefix="selftest_preflight_")
    git(root, "init", "-q", "-b", "main")
    write(root, CON + "/version/VERSION.json", {"mod": MOD, "version": "0.1.0", "state": "locked"})
    write(root, CON + "/version/locked_bars.json", {"mod": MOD, "version": "0.1.0", "ids": ["b1", "b2"]})
    write(root, CON + "/scenes.json", {"scenes": [{"id": "sc_a", "kind": "acceptance", "requirement": ["b1"] if scene_requirements is None
                                                    else scene_requirements,
                                                    "entry_point": "src/Mod/live.py::scene_a"}]})
    write(root, CON + "/record.json", {"inventory": [{"id": "b2", "impl_evidence": ["src/Mod/A.cs"]}]})
    write(root, "src/Mod/A.cs", "class A {}\n")
    write(root, "src/Mod/live.py", "def scene_a(s):\n    return 1\n")
    write(root, "src/Mod/selftest_ok.py",
          "from pathlib import Path\nPath(%r).touch()\nprint('ALL PASS')\n" % OFFLINE_MARKER)
    write(root, "src/Mod/selftest_red.py", "import sys\nprint('1/2 passed')\nsys.exit(1)\n")
    write(root, "infrastructure/state/ledger/events/BENCH.jsonl", '{"id": "ITEM_A", "event": "file"}\n')
    blob = subprocess.run(["git", "hash-object", os.path.join(root, CON, "scenes.json")], capture_output=True,
                          text=True).stdout.strip()
    write(root, CON + "/version/bars.md", "| file | blob | role |\n|---|---|---|\n| `%s/scenes.json` | `%s` | locked |\n"
          % (CON, blob))
    write(root, CON + "/version/test_table.json", tt if tt is not None else table())
    for rel, text in (extra or {}).items():
        write(root, rel, text)
    git(root, "add", "-A", ".")
    git(root, "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q", "-m", "base")
    return root


def run(root, *flags):
    rc = PF.main(["run", MOD, "--write", "--root", root] + list(flags))
    pf = None
    p = os.path.join(root, CON, "version", "preflight.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            pf = json.load(f)
    return rc, pf


def routes(pf):
    return sorted({r["route"] for r in (pf or {}).get("refusals", [])})


def has(pf, check, route, words=""):
    return any(r["check"] == check and r["route"] == route and words in (r["line"] + " " + r["evidence"])
               for r in (pf or {}).get("refusals", []))


def t_a_sound_table_passes():
    root = fixture()
    try:
        rc, pf = run(root)
        ok(rc == 0 and pf and pf["verdict"] == "pass", "a sound table: verdict pass, exit 0 (rc %s, %s)" % (
            rc, (pf or {}).get("refusals")))
        ok(os.path.isfile(os.path.join(root, OFFLINE_MARKER)), "a sound table: built offline command ran")
        ok(M.read_preflight_exit(root, MOD, "0.1.0")[0], "a sound table: maturation.read_preflight_exit passes")
        ok(M._table_runnable(table(), None, ["b1", "b2"])[0] is not None,
           "a sound table: maturation._table_runnable accepts the table")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_work_owed_to_the_build_routes_to_stage_three():
    tt = table()
    tt["tests"]["T_NEW"] = {"id": "T_NEW", "kind": "offline", "stage": "4-5", "file": "src/Mod/selftest_new.py",
                            "reads": ["src/Mod/B.cs"], "new": True, "owed_by": "bundle step 1"}
    tt["tests"]["T_RED"] = {"id": "T_RED", "kind": "offline", "stage": "4-5", "file": "src/Mod/selftest_red.py",
                            "command": "python3 src/Mod/selftest_red.py", "reads": ["src/Mod/A.cs"]}
    tt["tests"]["sc_b"] = {"id": "sc_b", "kind": "live_minimal", "stage": "6", "file": "src/Mod/live.py",
                           "entry": "scene_b", "reads": ["src/Mod/live.py"], "why_game": "a live map"}
    tt["bars"][1]["decides"] += ["T_NEW", "T_RED"]
    tt["bars"][1]["every_decider_runnable_today"] = False
    tt["bars"][1]["offline_green_today"] = False
    tt["bars"][0]["decides"] += ["sc_b"]
    tt["bars"][0]["every_decider_runnable_today"] = False
    root = fixture(tt)
    try:
        rc, pf = run(root)
        ok(has(pf, "owed_to_the_build", "Stage 3", "T_NEW"), "a new test: a Stage 3 refusal")
        ok(has(pf, "offline_green", "Stage 3", "T_RED"), "a red built test: a Stage 3 refusal")
        ok(has(pf, "entries_written", "Stage 3", "scene_b"), "an unwritten live entry: a Stage 3 refusal")
        ok(routes(pf) == ["Stage 3"], "only Stage 3 routes (%s)" % routes(pf))
        ok(rc == 0 and pf["verdict"] == "refuse", "verdict refuse, exit 0 (rc %s)" % rc)
        ok(M.read_preflight_exit(root, MOD, "0.1.0")[0], "maturation.read_preflight_exit passes Stage 3 refusals")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_table_fault_routes_to_stage_two():
    plants = []
    t = table(); t["bars"].pop(); plants.append(("bars_complete", "b2", t))
    t = table(); t["bars"].append({"id": "b9", "decides": ["T_OK"], "every_decider_runnable_today": True,
                                   "offline_green_today": True, "any_test_runnable_today": True})
    plants.append(("bars_complete", "b9", t))
    t = table(); t["bars"][0]["decides"] = []; t["bars"][0]["supports"] = ["sc_a"]
    plants.append(("bars_decided", "b1", t))
    t = table(); t["bars"][0]["supports"].append("T_NOPE"); plants.append(("bars_decided", "T_NOPE", t))
    t = table(); t["tests"]["T_OK"]["stage"] = "7"; plants.append(("stages_named", "T_OK", t))
    t = table(); t["tests"]["T_OK"]["file"] = "src/Mod/selftest_gone.py"; plants.append(("files_real", "T_OK", t))
    t = table(); t["tests"]["T_OK"]["reads"].append("src/Mod/Gone.cs"); plants.append(("files_real", "Gone.cs", t))
    t = table(); t["tests"]["sc_a"]["why_game"] = ""; plants.append(("why_game", "sc_a", t))
    t = table(); t["bars"][0]["decides"] = ["T_OK"]; t["bars"][0]["supports"] = ["LOOK"]
    plants.append(("scenes_wired", "sc_a", t))
    t = table(); t["tests"]["sc_a"]["item"] = "ITEM_NOPE"; plants.append(("items_real", "ITEM_NOPE", t))
    t = table(); t["bars"][0]["decides"] = ["T_OK"]; t["bars"][0]["supports"] = ["sc_a"]
    t["bars"][1]["decides"].append("sc_a")
    plants.append(("scenes_wired", "bar b1 scene sc_a", t))
    for check, words, tt in plants:
        root = fixture(tt)
        try:
            rc, pf = run(root)
            ok(has(pf, check, "Stage 2", words) and rc == 1 and not M.read_preflight_exit(root, MOD, "0.1.0")[0],
               "planted %s (%s): a Stage 2 refusal, exit 1, the exit refuses (rc %s, %s)" % (
                   check, words, rc, [(r["check"], r["route"]) for r in (pf or {}).get("refusals", [])]))
        finally:
            shutil.rmtree(root, ignore_errors=True)


def t_a_table_missing_runnable_flags_routes_to_stage_two():
    # DirectSun's first table lacked every_decider_runnable_today and its companions on 2026-12-05: preflight passed it
    # while maturation._table_runnable refused it and blocked Stage 3 for 30 min.
    plants = []
    # 1. missing every_decider_runnable_today (the exact DirectSun failure)
    t = table(); t["bars"][0].pop("every_decider_runnable_today")
    plants.append(("b1 every_decider_runnable_today", t, True))
    # 2. missing companion flags read by maturation_now
    t = table(); t["bars"][1].pop("offline_green_today")
    plants.append(("b2 offline_green_today", t, False))
    t = table(); t["bars"][0].pop("any_test_runnable_today")
    plants.append(("b1 any_test_runnable_today", t, False))
    # 3. non-boolean values (string, None, int 1)
    for bad_val, label in (("true", "str"), (None, "None"), (1, "int")):
        t = table(); t["bars"][0]["every_decider_runnable_today"] = bad_val
        plants.append(("b1 every_decider_runnable_today", t, True))
    # 4. non-object entry in bars list, or bars not a list (both refused by maturation._table_runnable)
    t = table(); t["bars"].append("not-a-bar")
    plants.append(("version/test_table.json", t, True))
    t = table(); t["bars"] = {}
    plants.append(("version/test_table.json", t, True))
    for words, tt, reader_refuses in plants:
        root = fixture(tt)
        try:
            rc, pf = run(root)
            if reader_refuses:
                ok(M._table_runnable(tt, None, ["b1", "b2"])[0] is None,
                   "planted %s: maturation._table_runnable refuses it" % words)
            needle = words.split()[-1]
            ok(has(pf, "runnable_flags", "Stage 2", needle) and rc == 1
               and not M.read_preflight_exit(root, MOD, "0.1.0")[0],
               "planted %s: runnable_flags Stage 2 refusal, exit 1, exit refuses (rc %s, %s)" % (
                   words, rc, [(r["check"], r["route"], r["line"]) for r in (pf or {}).get("refusals", [])]))
        finally:
            shutil.rmtree(root, ignore_errors=True)
    # Valid boolean False flags pass runnable_flags and maturation._table_runnable accepts the table
    t = table()
    for b in t["bars"]:
        b["every_decider_runnable_today"] = False
        b["offline_green_today"] = False
        b["any_test_runnable_today"] = False
    root = fixture(t)
    try:
        rc, pf = run(root)
        ok(rc == 0 and pf and pf["verdict"] == "pass" and M._table_runnable(t, None, ["b1", "b2"])[0] is not None,
           "boolean False runnable flags pass preflight and maturation._table_runnable (rc %s, %s)" % (
               rc, (pf or {}).get("refusals")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_support_only_scene_routes_to_stage_two():
    tt = table()
    tt["bars"][0]["decides"] = ["T_OK"]
    tt["bars"][0]["supports"].append("sc_a")
    root = fixture(tt, scene_requirements=[])
    try:
        rc, pf = run(root)
        ok(has(pf, "scenes_wired", "Stage 2", "sc_a") and rc == 1
           and not M.read_preflight_exit(root, MOD, "0.1.0")[0],
           "a scene that only supports a bar: a Stage 2 refusal, exit 1, the exit refuses")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_whole_unit_declaration_is_refused():
    for declaration in ("src/Mod/", "*", "src/*.cs"):
        tt = table()
        row = tt["tests"]["T_OK"]
        row["reads"].append(declaration)
        root = fixture(tt)
        try:
            rc, pf = run(root)
            ok(rc == 1 and has(pf, "parts_named", "Stage 2", repr(declaration)),
               "whole read %r: a Stage 2 refusal, exit 1 (%s)" % (declaration, routes(pf)))

            row["whole_why"] = "a lint of every file of the mod"
            write(root, CON + "/version/test_table.json", tt)
            rc, pf = run(root)
            ok(rc == 0 and pf and pf["verdict"] == "pass",
               "whole read %r with whole_why: verdict pass, exit 0 (%s)" % (declaration, routes(pf)))
        finally:
            shutil.rmtree(root, ignore_errors=True)


def t_a_design_fault_routes_to_stage_one():
    root = fixture()
    try:
        write(root, CON + "/scenes.json", {"scenes": [{"id": "sc_a", "kind": "acceptance", "requirement": ["b1"],
                                                        "entry_point": "src/Mod/live.py::scene_a", "edited": 1}]})
        rc, pf = run(root)
        ok(has(pf, "pins_current", "Stage 1", "scenes.json") and rc == 1, "a moved pin: a Stage 1 refusal (%s)" % routes(pf))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    root = fixture(extra={CON + "/version/VERSION.json": {"mod": MOD, "version": "0.1.0", "state": "open"}})
    try:
        rc, pf = run(root)
        ok(has(pf, "version_locked", "Stage 1"), "an unlocked version: a Stage 1 refusal (%s)" % routes(pf))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    root = fixture(extra={CON + "/record.json": {"inventory": [{"id": "b2", "impl_evidence": ["src/Mod/Gone.cs"]}]}})
    try:
        rc, pf = run(root)
        ok(has(pf, "record_evidence", "Stage 1", "Gone.cs"), "a record path not real: a Stage 1 refusal (%s)" % routes(pf))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_could_not_look_is_not_a_verdict():
    root = fixture()
    try:
        os.remove(os.path.join(root, CON, "version", "locked_bars.json"))
        rc, pf = run(root)
        ok(rc == 2 and pf is None, "no locked bars: exit 2, nothing written (rc %s)" % rc)
        write(root, CON + "/version/locked_bars.json", {"mod": MOD, "version": "0.1.0", "ids": ["b1", "b2"]})
        write(root, CON + "/version/test_table.json", "{not json")
        rc, pf = run(root)
        ok(rc == 2 and pf is None, "a table that does not parse: exit 2, nothing written (rc %s)" % rc)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_an_absent_table_routes_to_stage_two():
    # RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE: UtilityCreatures 0.1.0 reached Stage 2 with its
    # bars locked and no test_table.json; the program said COULD NOT LOOK, wrote nothing, and the mod paused for good.
    # The absent table is a measured Stage 2 fault (this stage writes the table), never a could-not-look.
    root = fixture()
    try:
        os.remove(os.path.join(root, CON, "version", "test_table.json"))
        rc, pf = run(root)
        ok(rc == 1 and pf is not None and pf.get("verdict") == "refuse" and pf.get("version") == "0.1.0",
           "an absent table: exit 1, a refuse record of this version written (rc %s, %s)" % (
               rc, (pf or {}).get("verdict")))
        ok(has(pf, "table_present", "Stage 2", "test_table.json"),
           "an absent table: a table_present refusal routed to Stage 2 (%s)" % routes(pf))
        ok(has(pf, "bars_complete", "Stage 2", "bar b1") and has(pf, "bars_complete", "Stage 2", "bar b2"),
           "an absent table: each locked bar is named as owed to the table (%s)" % routes(pf))
        ok(not M.read_preflight_exit(root, MOD, "0.1.0")[0], "an absent table: the exit refuses")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_no_run_is_unmeasured():
    root = fixture()
    try:
        rc, pf = run(root, "--no-run")
        ok(not os.path.exists(os.path.join(root, OFFLINE_MARKER)), "--no-run: built offline command was skipped")
        c = [x for x in pf["checks"] if x["id"] == "offline_green"][0]
        ok(rc == 1 and c["verdict"] == "unmeasured" and pf["verdict"] == "refuse"
           and has(pf, "offline_green", "Stage 2"),
           "--no-run: exit 1, offline_green unmeasured, verdict refuse, route Stage 2 (rc %s, %s, %s)" % (
               rc, c["verdict"], routes(pf)))
        ok(not M.read_preflight_exit(root, MOD, "0.1.0")[0], "--no-run: the exit refuses")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    # 0 built offline tests under --no-run: nothing was skipped, so offline_green passes and agrees with read_preflight_exit
    tt = table()
    tt["tests"].pop("T_OK")
    tt["bars"][1]["decides"] = ["sc_a"]
    tt["bars"][1]["offline_green_today"] = False
    root = fixture(tt)
    try:
        rc, pf = run(root, "--no-run")
        c = [x for x in pf["checks"] if x["id"] == "offline_green"][0]
        ok(rc == 0 and c["verdict"] == "pass" and pf["verdict"] == "pass"
           and M.read_preflight_exit(root, MOD, "0.1.0")[0],
           "--no-run with 0 built offline tests: offline_green passes and exit passes (rc %s, %s)" % (
               rc, (pf or {}).get("verdict")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_an_interaction_removed_or_moved_scene_passes():
    # 1. kind="interaction" with no requirement is not an acceptance scene: not refused
    tt = table()
    root = fixture(tt)
    try:
        sc = json.load(open(os.path.join(root, CON, "scenes.json"), encoding="utf-8"))
        sc["scenes"].append({"id": "sc_int", "kind": "interaction", "entry_point": "src/Mod/live.py::scene_a"})
        # 2. a scene recorded as removed from the test table in version/polish.md is not refused
        sc["scenes"].append({"id": "sc_removed", "kind": "acceptance", "requirement": ["b1"],
                             "entry_point": "src/Mod/live.py::scene_a"})
        # 3. a scene whose required bar moved out of this version's locked_bars is not refused
        sc["scenes"].append({"id": "sc_moved", "kind": "acceptance", "requirement": ["bar_moved_to_other_mod"],
                             "entry_point": "src/Mod/live.py::scene_a"})
        write(root, CON + "/scenes.json", sc)
        blob = subprocess.run(["git", "hash-object", os.path.join(root, CON, "scenes.json")], capture_output=True,
                              text=True).stdout.strip()
        write(root, CON + "/version/bars.md", "| file | blob | role |\n|---|---|---|\n| `%s/scenes.json` | `%s` | locked |\n"
              % (CON, blob))
        write(root, CON + "/version/polish.md",
              "## Visit 1, checks removed from the test table\n\n- `sc_removed` (no bar needs it)\n")
        rc, pf = run(root)
        bad = [r for r in (pf or {}).get("refusals", []) if r["check"] == "scenes_wired"]
        ok(rc == 0 and not bad,
           "interaction, polish-removed, and moved-bar scenes pass scenes_wired (rc %s, %s)" % (rc, bad))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_legacy_ledger_item_passes():
    tt = table()
    tt["tests"]["sc_a"]["item"] = "ITEM_LEGACY"
    root = fixture(tt, extra={
        "infrastructure/state/ledger/events.jsonl": '{"id": "ITEM_LEGACY", "event": "file"}\n',
        CON + "/record.json": {"inventory": [{"id": "b2", "impl_evidence": ["src/Mod/A.cs", "ITEM:ITEM_LEGACY"]}]},
    })
    try:
        rc, pf = run(root)
        ok(rc == 0 and pf and pf["verdict"] == "pass",
           "a legacy events.jsonl item passes record_evidence and items_real (rc %s, %s)" % (
               rc, (pf or {}).get("refusals")))
        write(root, CON + "/record.json",
              {"inventory": [{"id": "b2", "impl_evidence": ["src/Mod/A.cs", "ITEM:ITEM_GHOST"]}]})
        rc2, pf2 = run(root)
        ok(has(pf2, "record_evidence", "Stage 1", "ITEM_GHOST") and rc2 == 1,
           "an item in neither events.jsonl nor shards is still refused (rc %s, %s)" % (rc2, routes(pf2)))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_bar_source_names_a_real_file():
    for source, good in (("nosuch.json", False), ("record", True), ("record.json", True), ("record+tree", False),
                         ("nosuch.json+record", False), ("OWNER: the owner said so", True)):
        tt = table()
        tt["bars"][1]["source"] = source
        root = fixture(tt)
        try:
            rc, pf = run(root)
            if good:
                ok(rc == 0 and pf and pf["verdict"] == "pass", "bar source %r: verdict pass, exit 0 (%s)" % (
                    source, (pf or {}).get("refusals")))
            else:
                name = "tree.json" if source == "record+tree" else "nosuch.json"
                ok(rc == 1 and has(pf, "bar_sources_real", "Stage 2", "b2") and any(r["check"] == "bar_sources_real" and r["route"] == "Stage 2"
                           and repr(name) in r["evidence"] and CON + "/" + name in r["evidence"]
                           for r in pf["refusals"])
                   and any("test_table.json" in r["smallest_fix"] for r in pf["refusals"] if r["check"] == "bar_sources_real"),
                   "bar source %r: a Stage 2 refusal naming the bar, the value and the file to fix, exit 1 (%s)" % (
                       source, (pf or {}).get("refusals")))
        finally:
            shutil.rmtree(root, ignore_errors=True)


def t_pins_hash_in_one_git_call_and_scene_files_read_once():
    """Waste read 71: every bars.md pin hashes in one git call, and each live test file is read once per run."""
    tests = {"sc_a": {"stage": "6", "kind": "live_minimal", "file": "src/Mod/live.py", "entry": "scene_a",
                      "reads": ["src/Mod/A.cs"], "why_game": "needs the game"},
             "sc_b": {"stage": "6", "kind": "live_minimal", "file": "src/Mod/live.py", "entry": "scene_b",
                      "reads": ["src/Mod/A.cs"], "why_game": "needs the game"},
             "sc_c": {"stage": "6", "kind": "live_minimal", "file": "src/Mod/live.py", "entry": "scene_a",
                      "reads": ["src/Mod/A.cs"], "why_game": "needs the game"}}
    root = fixture()
    try:
        blobs = {}
        for rel in ("record.json", "version/locked_bars.json"):
            blobs[rel] = subprocess.run(["git", "hash-object", os.path.join(root, CON, rel)], capture_output=True,
                                        text=True).stdout.strip()
        with open(os.path.join(root, CON, "version", "bars.md"), "a", encoding="utf-8") as fh:
            for rel, b in blobs.items():
                fh.write("| `%s/%s` | `%s` | locked |\n" % (CON, rel, b))
            fh.write("| `%s/gone.json` | `%s` | locked |\n" % (CON, "0" * 40))
        tt = table()
        tt["tests"].update(tests)
        write(root, CON + "/version/test_table.json", tt)
        calls, opened = [], []
        real_run, real_open = PF.subprocess.run, open

        def counting_run(cmd, *a, **k):
            calls.append(list(cmd))
            return real_run(cmd, *a, **k)

        def counting_open(path, *a, **k):
            opened.append(os.path.abspath(str(path)))
            return real_open(path, *a, **k)
        PF.subprocess.run, PF.open = counting_run, counting_open
        try:
            pf = PF.preflight(root, MOD, run_tests=False)
        finally:
            PF.subprocess.run = real_run
            del PF.open
        git_calls = [c for c in calls if c[:2] == ["git", "hash-object"]]
        live_reads = opened.count(os.path.abspath(os.path.join(root, "src/Mod/live.py")))
        pins = next(c for c in pf["checks"] if c["id"] == "pins_current")
        moved = [r["line"] for r in pf["refusals"] if r["check"] == "pins_current"]
        ok(len(git_calls) == 1 and pins["evidence"] == "4 pins read" and moved == [CON + "/gone.json"],
           "four pins hash in one git call, only the absent pin is refused (%d calls, %s, %s)"
           % (len(git_calls), pins["evidence"], moved))
        ok(live_reads == 1 and has(pf, "entries_written", "Stage 3", "scene_b")
           and not has(pf, "entries_written", "Stage 3", "entry scene_a"),
           "three live rows on one file read it once and still refuse only the missing entry (%d reads)" % live_reads)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_ledger_ids_streams_each_shard():
    """Waste read 71: the ledger id set is read line by line; the peak memory stays far below one shard's size."""
    import tracemalloc
    root = tempfile.mkdtemp(prefix="selftest_preflight_")
    try:
        line = '{"event": "note", "id": "ITEM_%d", "text": "%s"}\n'
        with open(os.path.join(root, "events.jsonl"), "w", encoding="utf-8") as fh:
            fh.write('{"id": "OLD_ONE"}\n')
        write(root, "infrastructure/state/ledger/events/BENCH.jsonl", "")
        shard = os.path.join(root, "infrastructure/state/ledger/events/BENCH.jsonl")
        with open(shard, "w", encoding="utf-8") as fh:
            for i in range(40000):
                fh.write(line % (i % 50, "x" * 150))
        os.makedirs(os.path.join(root, "infrastructure/state/ledger"), exist_ok=True)
        shutil.move(os.path.join(root, "events.jsonl"), os.path.join(root, "infrastructure/state/ledger/events.jsonl"))
        size = os.path.getsize(shard)
        tracemalloc.start()
        ids = PF.ledger_ids(root)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        ok(ids == {"OLD_ONE"} | {"ITEM_%d" % i for i in range(50)} and peak < size / 4,
           "the ledger ids of a %d-byte shard read with a %d-byte peak (%d ids)" % (size, peak, len(ids or ())))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    for c in (t_a_sound_table_passes, t_work_owed_to_the_build_routes_to_stage_three,
              t_a_table_fault_routes_to_stage_two, t_a_table_missing_runnable_flags_routes_to_stage_two,
              t_a_support_only_scene_routes_to_stage_two,
              t_an_interaction_removed_or_moved_scene_passes,
              t_a_whole_unit_declaration_is_refused,
              t_a_design_fault_routes_to_stage_one, t_a_legacy_ledger_item_passes, t_a_bar_source_names_a_real_file,
              t_could_not_look_is_not_a_verdict, t_an_absent_table_routes_to_stage_two, t_no_run_is_unmeasured,
              t_pins_hash_in_one_git_call_and_scene_files_read_once, t_ledger_ids_streams_each_shard):
        c()
    print("%s: %d failed" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
