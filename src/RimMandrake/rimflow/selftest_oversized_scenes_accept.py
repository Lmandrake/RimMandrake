#!/usr/bin/env python3
"""Selftest of src/RimMandrake/rimflow/acceptance/oversized_scenes_accept.py on synthetic fixtures (Graffiti is held).

Item RIMMANDRAKE_CHECK_GRAFFITI_ALL_SEVEN_SCENE_REPLACEMENTS. The checker is the outcome check of
RIMMANDRAKE_SHRINK_GRAFFITI_SCENES_SIX_RAIDS_THREE_WEEKS (design/specs/2026-11-24-oversized-scenes/table.md section 3):
all seven oversized Graffiti scenes are gone, and each replacement states the minimum scene contract.

    python3 src/RimMandrake/rimflow/selftest_oversized_scenes_accept.py      exit 0 PASS, 1 FAIL
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "acceptance"))
import oversized_scenes_accept as A  # noqa: E402

SCRIPT = "src/RimMandrake/Graffiti/validation.py"
OLD = ["sc_lived_in_soak", "sc_walk", "sc_raider_pressure", "sc_breach_bias_raid", "sc_raid_exit", "sc_rereads",
       "sc_fights"]
# replacement -> (split_from, the bar it decides). The first four are the names the contract fixes.
NEW = {"sc_mood_returns_to_zero": ("sc_lived_in_soak", "stories_not_tax"),
       "sc_message_counts": ("sc_lived_in_soak", "stories_not_tax"),
       "sc_marks_survive_reload": ("sc_walk", "walk_lived_in"),
       "sc_visit_orders": ("sc_walk", "walk_lived_in"),
       "sc_pressure_points_read": ("sc_raider_pressure", "raider_pressure"),
       "sc_breach_pick_read": ("sc_breach_bias_raid", "inv_breach_bias"),
       "sc_leaving_toil_tags": ("sc_raid_exit", "raid_mark_troubles"),
       "sc_reread_same_day": ("sc_rereads", "rereads_daily"),
       "sc_fight_giver_pairs": ("sc_fights", "fights_reasons")}
# bar -> deciders other than the replacements (as the real table has them on 2026-12-02)
OTHER = {"stories_not_tax": [], "walk_lived_in": [], "raider_pressure": [], "inv_raider_future_marks": [],
         "inv_breach_bias": ["sc_breach_toggle"], "stands_alone_settings": ["sc_breach_toggle"],
         "inv_raid_marks": ["sc_going_over"], "raid_mark_troubles": ["sc_going_over"],
         "inv_viewer_mood": ["sc_hostile_thought"], "rereads_daily": [], "inv_social_layer": ["sc_mockery"],
         "fights_reasons": []}
# the second bar each old scene decided, decided by its replacement too in the good fixture
SECOND = {"sc_raider_pressure": "inv_raider_future_marks", "sc_breach_bias_raid": "stands_alone_settings",
          "sc_raid_exit": "inv_raid_marks", "sc_rereads": "inv_viewer_mood", "sc_fights": "inv_social_layer"}


def scene(i, split_from):
    return {"id": i, "kind": "acceptance", "requirement": ["leaf"], "staged_by": "script",
            "entry_point": "%s::scene_%s" % (SCRIPT, i[3:]), "start": ["asserted start"], "action": "one call",
            "expect": "the read", "control": {"case": "c", "expect": "e", "rules_out": "r"},
            "restore": "reload the save", "hold": "immediate", "split_from": split_from}


def good():
    scenes = [scene(i, s) for i, (s, _) in sorted(NEW.items())]
    others = sorted({x for v in OTHER.values() for x in v})
    scenes += [scene(i, None) for i in others]
    tests = {i: {"id": i, "kind": "live_minimal", "stage": "6", "file": SCRIPT} for i in list(NEW) + others}
    bars = {b: list(v) for b, v in OTHER.items()}
    for i, (old, bar) in NEW.items():
        bars[bar].append(i)
        if old in SECOND:
            bars[SECOND[old]].append(i)
    table = {"tests": tests, "bars": [{"id": b, "decides": d, "supports": []} for b, d in sorted(bars.items())]}
    return {"scenes": scenes, "table": table, "script": "".join("def scene_%s(t):\n    pass\n" % x["id"][3:]
                                                                  for x in scenes)}


def write(fx):
    root = tempfile.mkdtemp(prefix="oversized_accept_")
    d = os.path.join(root, "design", "concepts", "Graffiti")
    os.makedirs(os.path.join(d, "version"))
    os.makedirs(os.path.join(root, os.path.dirname(SCRIPT)))
    if fx.get("scenes") is not None:
        with open(os.path.join(d, "scenes.json"), "w") as f:
            json.dump({"scenes": fx["scenes"]}, f)
    with open(os.path.join(d, "version", "test_table.json"), "w") as f:
        json.dump(fx["table"], f)
    with open(os.path.join(root, SCRIPT), "w") as f:
        f.write(fx["script"])
    return root


def run(fx):
    root = write(fx)
    try:
        return A.main(["Graffiti", "--root", root])
    finally:
        shutil.rmtree(root, ignore_errors=True)


def sc(fx, i):
    return next(x for x in fx["scenes"] if x["id"] == i)


def bar(fx, b):
    return next(x for x in fx["table"]["bars"] if x["id"] == b)


def ticket_case(fx):
    """The ticket's case: the four named replacements are in, the five other old scenes stay as original rows."""
    for o in OLD[2:]:
        fx["scenes"].append(scene(o, None))
        fx["table"]["tests"][o] = {"id": o, "kind": "live_minimal", "stage": "6", "file": SCRIPT}
    keep = set(NEW) - {"sc_pressure_points_read", "sc_breach_pick_read", "sc_leaving_toil_tags",
                       "sc_reread_same_day", "sc_fight_giver_pairs"}
    fx["scenes"] = [x for x in fx["scenes"] if x["id"] in keep or x["id"] not in NEW]
    for i in set(NEW) - keep:
        fx["table"]["tests"].pop(i)
    for b in fx["table"]["bars"]:
        b["decides"] = [x for x in b["decides"] if x not in set(NEW) - keep]
    b = {"sc_raider_pressure": ["raider_pressure", "inv_raider_future_marks"],
         "sc_breach_bias_raid": ["inv_breach_bias", "stands_alone_settings"],
         "sc_raid_exit": ["inv_raid_marks", "raid_mark_troubles"], "sc_rereads": ["inv_viewer_mood", "rereads_daily"],
         "sc_fights": ["inv_social_layer", "fights_reasons"]}
    for o, bs in b.items():
        for x in bs:
            bar(fx, x)["decides"].append(o)


def mut(fn):
    fx = good()
    fn(fx)
    return fx


# each planted fault: (name, mutation, a text one FAIL line must hold)
FAULTS = [
    ("ticket: five old scenes still present as original rows", ticket_case, "sc_raider_pressure is still in scenes.json"),
    ("an old scene left in the test table only",
     lambda fx: fx["table"]["tests"].update({"sc_fights": {"id": "sc_fights", "file": SCRIPT}}),
     "sc_fights is still in the test table"),
    ("an old scene still named by a bar", lambda fx: bar(fx, "stories_not_tax")["supports"].append("sc_rereads"),
     "sc_rereads is still named by bar stories_not_tax"),
    ("a named replacement is missing", lambda fx: fx["scenes"].remove(sc(fx, "sc_visit_orders")),
     "sc_visit_orders is not in scenes.json"),
    ("a named replacement has a null test row",
     lambda fx: fx["table"]["tests"].update({"sc_visit_orders": None}),
     "sc_visit_orders has an invalid test table row"),
    ("no scene splits from an old scene",
     lambda fx: sc(fx, "sc_fight_giver_pairs").update({"split_from": None}), "no scene replaces sc_fights"),
    ("a control with no rules_out", lambda fx: sc(fx, "sc_breach_pick_read")["control"].pop("rules_out"),
     "sc_breach_pick_read: its control has no rules_out"),
    ("no control", lambda fx: sc(fx, "sc_leaving_toil_tags").pop("control"),
     "sc_leaving_toil_tags: it has no control"),
    ("the entry function is not in the script",
     lambda fx: sc(fx, "sc_reread_same_day").update({"entry_point": SCRIPT + "::scene_nowhere"}),
     "sc_reread_same_day: entry point"),
    ("staged by hand", lambda fx: sc(fx, "sc_mood_returns_to_zero").update({"staged_by": "hand"}),
     "sc_mood_returns_to_zero: staged_by"),
    ("an exploration scene", lambda fx: sc(fx, "sc_message_counts").update({"kind": "exploration"}),
     "sc_message_counts: kind"),
    ("no start", lambda fx: sc(fx, "sc_marks_survive_reload").update({"start": []}),
     "sc_marks_survive_reload: it has no start"),
    ("no expect", lambda fx: sc(fx, "sc_pressure_points_read").update({"expect": ""}),
     "sc_pressure_points_read: it has no expect"),
    ("no requirement", lambda fx: sc(fx, "sc_pressure_points_read").update({"requirement": []}),
     "sc_pressure_points_read: it has no requirement"),
    ("a bad hold", lambda fx: sc(fx, "sc_visit_orders").update({"hold": "forever"}), "sc_visit_orders: hold"),
    ("no restore", lambda fx: sc(fx, "sc_visit_orders").pop("restore"), "sc_visit_orders: it has no restore"),
    ("a replacement stages a raid",
     lambda fx: fx["table"]["tests"]["sc_leaving_toil_tags"].update({"stages_raid": "four raiders"}),
     "sc_leaving_toil_tags stages a raid"),
    ("a replacement on the full list",
     lambda fx: fx["table"]["tests"]["sc_marks_survive_reload"].update({"kind": "live_full"}),
     "sc_marks_survive_reload runs on the full list"),
    ("a replacement's file is not on disk",
     lambda fx: fx["table"]["tests"]["sc_reread_same_day"].update({"file": "nope.py"}),
     "sc_reread_same_day: its file"),
    ("a replacement decides and supports none of its old scene's bars",
     lambda fx: [b["decides"].remove("sc_fight_giver_pairs") for b in fx["table"]["bars"]
                 if "sc_fight_giver_pairs" in b["decides"]], "sc_fight_giver_pairs decides or supports none of"),
    ("a bar of an old scene is left with no decider", lambda fx: (
        bar(fx, "raider_pressure")["decides"].clear(),
        bar(fx, "raider_pressure")["supports"].append("sc_pressure_points_read")), "bar raider_pressure has no decider"),
]


def main():
    fails = []

    def ok(cond, what):
        print(("ok   " if cond else "FAIL ") + what)
        if not cond:
            fails.append(what)

    ok(run(good()) == 0, "the good fixture (all seven replaced, each with the contract) passes")
    for name, fn, text in FAULTS:
        fx = mut(fn)
        root = write(fx)
        try:
            got = A.check(root, "Graffiti")
            code = A.main(["Graffiti", "--root", root])
        finally:
            shutil.rmtree(root, ignore_errors=True)
        ok(code == 1 and any(text in g for g in got or []), "planted fault fails: %s (%r)" % (name, text))
    fx = good()
    fx["scenes"] = None
    ok(run(fx) == 2, "no scenes.json reads UNMEASURED (exit 2), never a pass")
    fx = good()
    fx["table"]["bars"][0]["decides"] = "not a list"
    ok(run(fx) == 2, "a bar whose decides is not a list reads UNMEASURED (exit 2)")
    # LeaningScrub keeps its own contract: the named scenes are in, the old ones gone (no scene contract asked)
    root = tempfile.mkdtemp(prefix="oversized_accept_ls_")
    try:
        d = os.path.join(root, "design", "concepts", "LeaningScrub")
        os.makedirs(os.path.join(d, "version"))
        ids = ["sc_claim_survives_reload", "sc_trip_orders", "floor_reload_once", "floor_growth_offline"]
        for path, body in ((os.path.join(d, "scenes.json"), {"scenes": [{"id": i} for i in ids]}),
                           (os.path.join(d, "version", "test_table.json"), {"tests": {i: {} for i in ids}})):
            with open(path, "w") as f:
                json.dump(body, f)
        ok(A.main(["LeaningScrub", "--root", root]) == 0, "LeaningScrub's contract is unchanged (named scenes pass)")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("%s selftest_oversized_scenes_accept: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
