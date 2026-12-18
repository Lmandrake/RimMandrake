#!/usr/bin/env python3
"""Selftest for src/RimMandrake/rimflow/visit_kit.py and combined boundary coverage for design/specs/2026-11-23-visit-and-cycle-kits/boundary.md."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import selftest_cycle_kit as SCK  # noqa: E402
import visit_kit as VK  # noqa: E402

PY = sys.executable
ROW_CMD = "import json; print('ROW ' + json.dumps({'check': 'c1', 'verdict': '%s', 'why': 'w'}))"


def _scene(code, sid="s1"):
    return {"id": sid, "argv": [PY, "-c", code]}


def t_a_dead_scene_leaves_a_row():
    d = tempfile.mkdtemp(prefix="vk_dead_")
    # Dead scene (exit 3) leaves COULD NOT LOOK naming exit 3 and does NOT stop next scene.
    r1 = VK.run_scenes([_scene("import sys; sys.exit(3)", "s_die"), _scene(ROW_CMD % "PASS", "s_ok")],
                       d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert [x["verdict"] for x in r1["rows"]] == ["COULD NOT LOOK", "PASS"], r1
    assert "3" in r1["rows"][0]["why"], r1["rows"][0]

    # Exit 0 with no row is COULD NOT LOOK, never PASS.
    r2 = VK.run_scenes([_scene("pass", "s_empty")], d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert r2["rows"][0]["verdict"] == "COULD NOT LOOK", r2

    # Dies after PASS keeps PASS and adds COULD NOT LOOK.
    r3 = VK.run_scenes([_scene(ROW_CMD % "PASS" + "; import sys; sys.exit(9)", "s_half")],
                       d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert sorted(x["verdict"] for x in r3["rows"]) == ["COULD NOT LOOK", "PASS"], r3

    # Hung scene past deadline is COULD NOT LOOK and why says hung.
    r4 = VK.run_scenes([_scene("import time; time.sleep(30)", "s_hung")],
                       d, lambda: "B1", "B1", deadline_s=2)  # budget: fixture
    assert r4["rows"][0]["verdict"] == "COULD NOT LOOK" and "hung" in r4["rows"][0]["why"].lower(), r4

    # Missing executable is COULD NOT LOOK.
    r5 = VK.run_scenes([{"id": "s_miss", "argv": ["/no/such/program"]}],
                       d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert r5["rows"][0]["verdict"] == "COULD NOT LOOK", r5

    # Empty scenes list reads empty and writes empty rows.jsonl.
    r6 = VK.run_scenes([], d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert r6["status"] == "empty" and r6["rows"] == [], r6

    # Disk persistence verified.
    r7 = VK.run_scenes([_scene(ROW_CMD % "PASS", "s_disk")], d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    disk_lines = open(os.path.join(d, "rows.jsonl"), encoding="utf-8").read().splitlines()
    assert len(disk_lines) == 1 and json.loads(disk_lines[0])["verdict"] == "PASS", (r7, disk_lines)


def t_undecodable_scene_output_leaves_a_row_and_next_scene_runs():
    d = tempfile.mkdtemp(prefix="vk_bytes_")
    row = 'ROW {"check": "c1", "verdict": "PASS"}'
    bad = "import sys; sys.stdout.buffer.write(%r + b'\\n\\xff\\xfe\\n'); sys.stdout.flush()" % row.encode()
    r = VK.run_scenes([_scene(bad, "s_bytes"), _scene(ROW_CMD % "PASS", "s_next")],
                      d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    by_scene = {}
    for row in r["rows"]:
        by_scene.setdefault(row["scene"], []).append(row["verdict"])
    assert by_scene.get("s_bytes"), r
    assert by_scene.get("s_next") == ["PASS"], r
    disk = open(os.path.join(d, "rows.jsonl"), encoding="utf-8").read().splitlines()
    assert len(disk) == len(r["rows"]), (disk, r)


def t_the_kit_never_classes():
    d = tempfile.mkdtemp(prefix="vk_cls_")
    # Even if a scene prints a FAIL row with a class field, the kit forces class=None.
    sneaky = "import json; print('ROW ' + json.dumps({'check': 'c1', 'verdict': 'FAIL', 'why': 'broken', 'class': 'MOD'}))"
    r = VK.run_scenes([_scene(ROW_CMD % "PASS", "s1"), _scene(sneaky, "s2")],
                      d, lambda: "B1", "B1", deadline_s=10)  # budget: fixture
    assert all(row["class"] is None for row in r["rows"]), r
    assert r["rows"][1]["verdict"] == "FAIL", r
    sp = VK.write_summary(d, "TestMod", "visit_1", r["rows"], "B1")
    txt = open(sp, encoding="utf-8").read()
    assert "  Class:\n" in txt and "  Why:\n" in txt, txt


def t_the_build_is_read_before_each_scene():
    d = tempfile.mkdtemp(prefix="vk_bld_")
    reads = iter(["B1", "OLD", None])

    def reader():
        return next(reads)

    r = VK.run_scenes(
        [_scene(ROW_CMD % "PASS", "s1"), _scene(ROW_CMD % "PASS", "s2"), _scene(ROW_CMD % "PASS", "s3")],
        d,
        reader,
        "B1",
        deadline_s=10,  # budget: fixture
    )
    assert [x["verdict"] for x in r["rows"]] == ["PASS", "COULD NOT LOOK", "COULD NOT LOOK"], r
    assert "OLD" in r["rows"][1]["why"] and "B1" in r["rows"][1]["why"], r["rows"][1]
    assert r["rows"][2]["build"] is None, r["rows"][2]

    # A build_read that raises leaves COULD NOT LOOK (build None), never runs the scene, and the next scene still runs.
    marker = os.path.join(d, "ran.marker")
    ran = "open(%r, 'w').write('x')" % marker
    calls = iter(["RAISE", "B1"])

    def raising_reader():
        v = next(calls)
        if v == "RAISE":
            raise RuntimeError("reader boom")
        return v

    r2 = VK.run_scenes([_scene(ran, "s_raise"), _scene(ROW_CMD % "PASS", "s_after")],
                       d, raising_reader, "B1", deadline_s=10)  # budget: fixture
    assert [x["verdict"] for x in r2["rows"]] == ["COULD NOT LOOK", "PASS"], r2
    assert r2["rows"][0]["build"] is None and "raised" in r2["rows"][0]["why"], r2["rows"][0]
    assert not os.path.exists(marker), "scene ran despite a raising build reader"


def t_no_cross_mod_copy_on_open():
    root = tempfile.mkdtemp(prefix="vk_open_")
    os.makedirs(os.path.join(root, "OtherMod", "visit_7"))
    with open(os.path.join(root, "OtherMod", "visit_7", "runner.sh"), "w", encoding="utf-8") as fh:
        fh.write("echo other\n")
    p = VK.open_plan("NewMod", os.path.join(root, "NewMod"))
    assert p["last_visit"] is None, p
    assert "no last visit" in p["text"].lower(), p["text"]
    assert "OtherMod" not in p["text"], p["text"]
    assert os.path.isdir(p["folder"]) and os.listdir(p["folder"]) == [], "must copy no scripts"

    # Second visit finds visit_1 and strips spend from prior summary.
    with open(os.path.join(p["folder"], "SUMMARY.md"), "w", encoding="utf-8") as fh:
        fh.write("Used $25 budget. All scenes green.\n")
    p2 = VK.open_plan("NewMod", os.path.join(root, "NewMod"))
    assert p2["visit"] == "visit_2" and p2["last_visit"] == p["folder"], p2
    assert "$" not in p2["text"] and "All scenes green." in p2["text"], p2["text"]


def t_the_kit_writes_no_fault():
    SCK.t_the_kit_writes_no_fault()


def t_clean_baseline_and_build_error_rules():
    SCK.t_clean_baseline_and_build_error_rules()


def t_tree_restored_after_every_fault():
    SCK.t_tree_restored_after_every_fault()


def main():
    tests = [
        t_a_dead_scene_leaves_a_row,
        t_undecodable_scene_output_leaves_a_row_and_next_scene_runs,
        t_the_kit_never_classes,
        t_the_build_is_read_before_each_scene,
        t_no_cross_mod_copy_on_open,
        t_the_kit_writes_no_fault,
        t_clean_baseline_and_build_error_rules,
        t_tree_restored_after_every_fault,
    ]
    for fn in tests:
        fn()
        print("PASS %s" % fn.__name__)
    print("PASS %d/%d" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
