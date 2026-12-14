#!/usr/bin/env python3
"""selftest_save_classes.py - save_classes.py tells a save that names a class the source no longer holds. No game.

Each test is named for its promise (save_classes.py's docstring).
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import save_classes as S  # noqa: E402

FAILS = []
GONE = "RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn"   # removed at dbb3ca19ed


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def write_save(d, name, classes):
    p = os.path.join(d, name + ".rws")
    with open(p, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0"?>\n<savegame><meta><modIds><li>ludeon.rimworld</li></modIds></meta><game>'
                + "".join('<li Class="%s" />' % c for c in classes) + "</game></savegame>")
    return p


def t_a_declared_class_is_held_in_its_namespace():
    text = ("using Verse;\nnamespace RimMandrake.A\n{\n  // class Commented {}\n  public class Kept : MapComponent {}\n"
            "  internal sealed class Outer { class Inner {} }\n  string s = \"class InString\";\n}\n")
    h = S.held_in_text(text)
    check("block_namespace_class_held", ("RimMandrake.A", "Kept") in h, str(h))
    check("nested_class_held_by_its_leaf", S.is_held("RimMandrake.A.Outer+Inner", h))
    check("a_commented_class_is_not_held", ("RimMandrake.A", "Commented") not in h, str(h))
    check("a_class_in_a_string_is_not_held", ("RimMandrake.A", "InString") not in h, str(h))
    h2 = S.held_in_text("namespace RimMandrake.B;\npublic record R(int X);\n")
    check("file_scoped_namespace_record_held", ("RimMandrake.B", "R") in h2, str(h2))
    check("same_name_in_another_namespace_is_not_held", not S.is_held("RimMandrake.Other.Kept", h))


def t_a_load_time_type_map_of_ours_holds_the_old_name():
    h = {("RimMandrake.EnvironmentalHazards", "RM_MapComponent_TheTenant"), ("RimMandrake.Utinni.Rites", "GameComponent_Ninefold")}
    check("rut_prefix_maps_to_rm", S.is_held("RimMandrake.EnvironmentalHazards.RUT_MapComponent_TheTenant", h))
    check("ninefold_namespace_maps_to_rites", S.is_held("RimMandrake.Ninefold.GameComponent_Ninefold", h))
    check("an_unmapped_name_is_not_held", not S.is_held("RimMandrake.EnvironmentalHazards.RUT_Missing", h))
    for f, home, mark in S.CONVERTERS:
        p = os.path.join(S.REPO, home)
        ok = os.path.isfile(p) and mark in open(p, encoding="utf-8", errors="replace").read()
        check("converter_home_still_holds_its_map_" + f.__name__, ok, "%s lacks %r: drop the map here too" % (home, mark))


def t_the_four_answers_stay_apart():
    d = tempfile.mkdtemp()
    try:
        held = {("RimMandrake.A", "Kept")}
        v = S.absent(write_save(d, "STALE", [GONE, "RimMandrake.A.Kept", "MapComponent_Vanilla"]), held)
        check("a_removed_class_is_absent", v[0] == "ABSENT" and v[1] == [GONE] and v[2] == 2, str(v))
        v = S.absent(write_save(d, "FRESH", ["RimMandrake.A.Kept", "RimWorld.Thing"]), held)
        check("a_held_class_is_clean", v == ("CLEAN", [], 1), str(v))
        v = S.absent(write_save(d, "NONE", ["Verse.Thing", "OtherAuthor.Mod.Comp"]), held)
        check("other_authors_classes_are_not_read", v == ("CLEAN", [], 0), str(v))
        v = S.absent(os.path.join(d, "MISSING.rws"), held)
        check("a_missing_file_could_not_be_read", v[0] == "COULD NOT READ", str(v))
        with open(os.path.join(d, "JUNK.rws"), "w") as f:
            f.write("not a save")
        check("a_file_with_no_savegame_could_not_be_read", S.absent(os.path.join(d, "JUNK.rws"), held)[0] == "COULD NOT READ")
        truncated = os.path.join(d, "TRUNCATED.rws")
        with open(truncated, "w", encoding="utf-8") as f:
            f.write("<savegame><game>")
        v = S.absent(truncated, held)
        check("a_truncated_savegame_could_not_be_read", v == ("COULD NOT READ", [], 0), str(v))
        rc = S.main(["check", os.path.join(d, "STALE.rws"), os.path.join(d, "FRESH.rws")])
        check("check_exits_1_on_an_absent_class", rc == 1, str(rc))
    finally:
        shutil.rmtree(d)


def t_the_real_source_lacks_the_removed_class():
    held = S.source_classes()
    check("threshold_smoke_column_is_absent_from_the_source", not S.is_held(GONE, held))
    check("a_living_map_component_is_held", S.is_held("RimMandrake.Abyss.RM_MapComponent_Dark", held))


def main():
    for t in (t_a_declared_class_is_held_in_its_namespace, t_a_load_time_type_map_of_ours_holds_the_old_name,
              t_the_four_answers_stay_apart, t_the_real_source_lacks_the_removed_class):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a case that raises is a red case
            check(t.__name__[2:], False, "raised %s: %s" % (type(e).__name__, e))
    print("selftest_save_classes: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
