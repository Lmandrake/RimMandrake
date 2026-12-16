#!/usr/bin/env python3
"""A missing existing C# case becomes work owed to the offline build. The table the maker writes is one the maturation
reader reads, and each bar's runnable-today flags follow what its tests do today (item
RIMMANDRAKE_DIRECTSUN_TEST_TABLE_WRITE_THE_RUNNABLE_TODAY)."""

import io
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PROGRAM = REPO / "src/RimMandrake/CreatureBehaviors/Source/SelfTest/Program.cs"
sys.path.insert(0, str(REPO / "src/RimMandrake/rimflow"))
import maturation as M  # noqa: E402  the real reader of a test table


def maker():
    return runpy.run_path(str(HERE / "make_test_table.py"))


def passed(t):
    return {"ran": True, "rc": 0, "result": "PASS"}


def failed(t):
    return {"ran": True, "rc": 1, "result": "FAIL"}


def main():
    real_open = open

    def open_without_existing_cases(file, *args, **kwargs):
        if file == str(PROGRAM):
            return io.StringIO("")
        return real_open(file, *args, **kwargs)

    with patch("builtins.open", open_without_existing_cases):
        tests = runpy.run_path(str(HERE / "make_test_table.py"))["out"]["tests"]
    for cid in ("C_no_biome_input", "C_cast_length"):
        assert tests[cid]["new"] and tests[cid]["owed_by"], tests[cid]
    cover_scene_entry_is_detected()
    bar_sources_name_files()
    reader_reads_the_table()
    print("ALL PASS")


def cover_scene_entry_is_detected():
    scene = "scene_cover_at_two_heights"
    row = "sc_cover_at_two_heights"
    assert maker()["out"]["tests"][row]["entry_written"] is True, row
    script = REPO / "src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py"
    renamed = script.read_text(encoding="utf-8").replace(scene, "unregistered_cover_entry")
    real_open = open

    def open_without_cover_entry(file, *args, **kwargs):
        if file == str(script):
            return io.StringIO(renamed)
        return real_open(file, *args, **kwargs)

    with patch("builtins.open", open_without_cover_entry):
        ns = maker()
        assert ns["out"]["tests"][row]["entry_written"] is False, row
        bars = {b["id"]: b for b in ns["finish"](passed)["bars"]}
        for bar_id in ("inv_cover", "cover_takes_sun"):
            assert bars[bar_id]["every_decider_runnable_today"] is False, bar_id


def bar_sources_name_files():
    # A source is read with git show by the blind look; a bare record stopped three real looks.
    for bar in maker()["out"]["bars"]:
        assert bar["source"] in ("record.json", "tree.json"), bar
        assert (HERE.parent / bar["source"]).is_file(), bar


def reader_reads_the_table():
    ns = maker()
    out, tests = ns["out"], ns["T"]
    # the real reader returns a list and a count for the table the maker writes; (None, why) is the fault
    locked, error = M.locked_bars(REPO, "DirectSun")
    assert locked is not None, error
    red, n = M._table_runnable(out, locked=locked)
    assert red is not None and n == len(locked), (red, n)
    # nothing measured: no offline test ran, so no bar whose deciders include one reads runnable
    assert all(not b["every_decider_runnable_today"] for b in out["bars"] if b["offline_decides"])
    # every offline test measured PASS: a bar runs today only when each decider is built; a live row is built only
    # when its file and its entry are written; a look never runs today
    good = ns["finish"](passed)
    red_good, n_good = M._table_runnable(good, locked=locked)
    assert red_good is not None and n_good == len(locked), (red_good, n_good)
    by = {b["id"]: b for b in good["bars"]}
    t = good["tests"]
    runs = {d for d, x in t.items() if not x["new"] and (x["kind"] == "offline" or x.get("entry_written"))}
    assert t["T_DIRECT_SUN"]["new"] is False and "T_DIRECT_SUN" in runs
    # an unwritten C# case, an unwritten scene entry and a look never run today (read from the rows, not named: each
    # batch of the build writes more of them, RIMMANDRAKE_AUTOBUILD_DIRECTSUN_THIRTYONE_BARS_LEFT)
    assert "sc_greatbole_review" not in runs
    assert all(d not in runs for d, x in t.items() if x["kind"] == "offline" and x["new"])
    assert all(d not in runs for d, x in t.items() if x["kind"].startswith("live") and not x.get("entry_written"))
    for b in good["bars"]:
        assert b["every_decider_runnable_today"] is all(d in runs for d in b["decides"]), b["id"]
        assert b["any_test_runnable_today"] is any(d in runs for d in b["decides"] + b["supports"]), b["id"]
        offd = b["offline_decides"]
        assert b["offline_green_today"] is (bool(offd) and all(d in runs for d in offd)), b["id"]
    assert by["inv_legacy_strip"]["every_decider_runnable_today"] is True       # T_DIRECT_SUN alone, built
    for b in good["bars"]:      # a bar with an unwritten decider does not run today
        if any(d not in runs for d in b["decides"]):
            assert by[b["id"]]["every_decider_runnable_today"] is False, b["id"]
    # a failing offline test is not runnable today
    bad = {b["id"]: b for b in ns["finish"](failed)["bars"]}
    assert bad["inv_legacy_strip"]["every_decider_runnable_today"] is False
    assert bad["inv_legacy_strip"]["offline_green_today"] is False


if __name__ == "__main__":
    main()
