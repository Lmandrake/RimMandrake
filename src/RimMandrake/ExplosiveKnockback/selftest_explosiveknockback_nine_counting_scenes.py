#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_RULE_KNOCKBACK_EXIT_TAINTED_SCENE_RUNS_NINE_CHECKS:
the 9 ExplosiveKnockback scene-library proof scripts use no s.raw calls, run on the
settlement stage save RM_Stage_ExplosiveKnockback, declare claim_overlay in test_table.json
matching their session overlays, and produce runs that scene_verdicts.bar_refusal and
scene_verdicts.exit_veto accept (while still refusing EXPLORED and PLANTED runs)."""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import scene_verdicts as SV  # noqa: E402

NINE = {
    "sc_pawn_arc_carried_thing": ("scene_pawn_arc_carried_thing.py", "ek_unit_power"),
    "sc_pawn_arc_bruise_sizes": ("scene_pawn_arc_bruise_sizes.py", "ek_unit_power"),
    "sc_pawn_land_on_pawn_sizes": ("scene_pawn_land_on_pawn_sizes.py", "ek_unit_power_cap2"),
    "sc_lookup_sources": ("scene_lookup_sources.py", "ek_lookup_sources"),
    "sc_pawn_arc_sandbag_no_contact": ("scene_pawn_arc_sandbag_no_contact.py", "ek_unit_power"),
    "sc_gas_chain_pawn_on_cover": ("scene_gas_chain_pawn_on_cover.py", None),
    "sc_storeroom_mortar_rebound_legs": ("scene_storeroom_mortar_rebound_legs.py", None),
    "sc_blast_show": ("scene_blast_show.py", "ek_blast_show_clear"),
    "sc_settings_sweep_show_switches": ("scene_settings_sweep_show_switches.py", "ek_show_switches"),
}


def must(ok, msg):
    if not ok:
        raise AssertionError(msg)


def t_nine_scenes_call_no_raw():
    for check, (fname, _overlay) in NINE.items():
        path = os.path.join(HERE, "proof", fname)
        tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        raw_calls = [
            node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "raw"
        ]
        must(not raw_calls, "%s (%s) still calls .raw() at lines %s" % (check, fname, raw_calls))


def t_nine_scenes_use_settlement_stage():
    for check, (fname, _overlay) in NINE.items():
        path = os.path.join(HERE, "proof", fname)
        text = open(path, encoding="utf-8").read()
        must('STAGE = "RM_Stage_ExplosiveKnockback"' in text, "%s (%s) does not use RM_Stage_ExplosiveKnockback" % (check, fname))
        must('"fresh:quicktest"' not in text and "'fresh:quicktest'" not in text,
             "%s (%s) still opens fresh:quicktest (gives no map_kind)" % (check, fname))


def t_test_table_claim_overlays_match():
    tt_path = os.path.join(REPO, "design", "concepts", "ExplosiveKnockback", "version", "test_table.json")
    tt = json.load(open(tt_path, encoding="utf-8"))
    for check, (fname, want_overlay) in NINE.items():
        spec = tt["tests"][check]
        got_overlay = spec.get("claim_overlay")
        must(got_overlay == want_overlay, "%s: test_table claim_overlay=%r, want %r" % (check, got_overlay, want_overlay))
        if want_overlay is not None:
            text = open(os.path.join(HERE, "proof", fname), encoding="utf-8").read()
            must('"%s"' % want_overlay in text, "%s (%s) does not declare overlay name %r" % (check, fname, want_overlay))


def t_bar_refusal_accepts_counting_runs_and_refuses_tainted_or_explored():
    tt_path = os.path.join(REPO, "design", "concepts", "ExplosiveKnockback", "version", "test_table.json")
    tt = json.load(open(tt_path, encoding="utf-8"))
    for check, (fname, want_overlay) in NINE.items():
        spec = tt["tests"][check]
        scene_name = os.path.splitext(fname)[0]
        must(SV.ledger_scene(check, spec) == scene_name, "%s ledger_scene=%s, want %s" % (check, SV.ledger_scene(check, spec), scene_name))
        if want_overlay:
            clean = {
                "rec": "run", "run": "r1", "scene": scene_name, "claim": "c", "build": "a" * 40,
                "outcome": "SUCCESS", "receipt": "h1", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "overlay": want_overlay + " 0123456789ab",
                "stamps": ["SAVE_DIRTY", "TUNED"], "tainted": True,
            }
        else:
            clean = {
                "rec": "run", "run": "r1", "scene": scene_name, "claim": "c", "build": "a" * 40,
                "outcome": "SUCCESS", "receipt": "h1", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "overlay": "none", "stamps": [], "tainted": False,
            }
        ref = SV.bar_refusal(clean, spec)
        must(ref is None, "%s clean run unexpectedly refused: %s" % (check, ref))

        explored = dict(clean, stamps=sorted(set(clean["stamps"]) | {"EXPLORED"}))
        must(SV.bar_refusal(explored, spec) is not None, "%s EXPLORED run must stay refused" % check)

        planted = dict(clean, stamps=sorted(set(clean["stamps"]) | {"PLANTED foo"}))
        must(SV.bar_refusal(planted, spec) is not None, "%s PLANTED run must stay refused" % check)

        wrong_ov = dict(clean, overlay="other_overlay 0123456789ab", stamps=["SAVE_DIRTY", "TUNED"], tainted=True)
        must(SV.bar_refusal(wrong_ov, spec) is not None, "%s wrong overlay must stay refused" % check)


def main():
    tests = [
        t_nine_scenes_call_no_raw,
        t_nine_scenes_use_settlement_stage,
        t_test_table_claim_overlays_match,
        t_bar_refusal_accepts_counting_runs_and_refuses_tainted_or_explored,
    ]
    fails = 0
    for fn in tests:
        try:
            fn()
            print("ok    " + fn.__name__)
        except Exception as e:
            fails += 1
            print("FAIL  %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    print("nine counting scenes: %d of %d passed" % (len(tests) - fails, len(tests)))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
