#!/usr/bin/env python3
"""Selftest: the PROJECT_VERB_INTENTION_TWIST item-id grammar (owner 2026-11-05; older doc design/RimMandrake/ticket_naming_2026-10-10.md).

New ids are minted in the new form; legacy `..._N` ids (and B58-style ids) stay valid
forever for everything that already exists; malformed and colliding names are refused
at mint time with a message that says why.
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import model, gitindex                              # noqa: E402

PASS, FAIL = [], []

# Every example the design doc prints must actually pass the grammar — a doc whose
# examples the checker refuses teaches the wrong thing.
DOC_EXAMPLES = [
    "RIMMANDRAKE_UNSTICK_BRIDGE_HANG_THIRD_TIME_LUCKY",
    "RIMMANDRAKE_AUDIT_TIMERS_WATCHING_THE_WATCH",
    "RIMMANDRAKE_PRUNE_ARTPIPE_QUEUE_182_AND_COUNTING",
    "RIMMANDRAKE_FROBNICATE_ANYTHING_THE_VERB_IS_FREE",   # no word bank: any verb
    "PROJNOW_TIDY_SCRATCH_SHELF_ONCE_MORE",
]
OLD_FORMS = ["GREATBOLE_CORE_RESKIN_NOT_A_DRILL", "TPS_TIMERS_AUDIT_WATCHING_THE_WATCH",
             "SANDSTORM_WEATHER_TUNING_1", "DIRTY_CODE_REVIEW_LOOP_RESTART_10"]


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))
    except Exception as e:                               # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %s: %s" % (name, type(e).__name__, e))


def t_new_style_accepted():
    for iid in DOC_EXAMPLES:
        probs = model.mint_problems(iid, set())
        assert probs == [], "%s refused: %s" % (iid, probs)


def t_parse_new_form_by_position():
    assert model.parse_name("RIMMASTER_UNSTICK_BRIDGE_HANG_THIRD_TIME_LUCKY") == (
        ["RIMMASTER"], "UNSTICK", ["BRIDGE", "HANG", "THIRD", "TIME", "LUCKY"])


def t_project_name_and_stable_id_both_work():
    old = os.environ.get("LODESTAR_ROOT")
    try:
        with tempfile.TemporaryDirectory() as root:
            registry = Path(root) / "sync" / "registry.md"
            registry.parent.mkdir()
            registry.write_text("| Name | Id |\n|---|---|\n| RimMandrake | rimmaster |\n",
                                encoding="utf-8")
            os.environ["LODESTAR_ROOT"] = root
            slots, err = model.project_slots()
            assert err is None, err
            assert slots == frozenset(("RIMMANDRAKE", "RIMMASTER") + model.THROWAWAY_SLOTS), slots
            for slot in ("RIMMANDRAKE", "RIMMASTER"):
                iid = slot + "_FROBNICATE_BRIDGE_THIRD_TIME_LUCKY"
                assert model.mint_problems(iid, set(), strict=True) == [], iid
                assert model.parse_name(iid) == ([slot], "FROBNICATE", ["BRIDGE", "THIRD", "TIME", "LUCKY"])
                assert model.is_named_id(iid), iid
                assert gitindex.ids_in(iid) == [iid], iid
                assert model.with_project_slot(iid) == iid, iid  # never rename an existing id
            minted = model.with_project_slot("FROBNICATE_BRIDGE_THIRD_TIME_LUCKY")
            assert minted == "RIMMANDRAKE_FROBNICATE_BRIDGE_THIRD_TIME_LUCKY", minted
            assert model.with_project_slot(minted) == minted
            assert model.mint_problems("UNREGISTERED_FROBNICATE_BRIDGE_THIRD_TIME", set(), strict=True)
            # Name changes invalidate the cache without changing the stable Id.
            registry.write_text("| Name | Id |\n|---|---|\n| New Project | rimmaster |\n",
                                encoding="utf-8")
            slots, err = model.project_slots()
            assert err is None, err
            assert "NEWPROJECT" in slots and "RIMMASTER" in slots and "RIMMANDRAKE" not in slots, slots
    finally:
        if old is None:
            os.environ.pop("LODESTAR_ROOT")
        else:
            os.environ["LODESTAR_ROOT"] = old


def t_registry_follows_the_data_root_pointer():
    """The registry moved out of ~/dev/Lodestar on 2026-12-25; with no env set, the pointer file finds it."""
    keys = ("LODESTAR_ROOT", "LODESTAR_DATA_ROOT", "LODESTAR_DATA_ROOT_POINTER")
    old = {k: os.environ.get(k) for k in keys}
    try:
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "private" / "lodestar"
            (data / "sync").mkdir(parents=True)
            (data / "sync" / "registry.md").write_text("| Name | Id |\n|---|---|\n| RimMandrake | rimmaster |\n",
                                                       encoding="utf-8")
            pointer = Path(d) / "data-root"
            pointer.write_text("# comment\n%s\n" % data, encoding="utf-8")
            for k in keys:
                os.environ.pop(k, None)
            os.environ["LODESTAR_DATA_ROOT_POINTER"] = str(pointer)
            assert model.registry_path() == str(data / "sync" / "registry.md"), model.registry_path()
            slots, err = model.project_slots()
            assert err is None and "RIMMANDRAKE" in slots, (slots, err)
            want = str(data / "sync" / "registry.md")
            os.environ["LODESTAR_ROOT"] = "/sandbox/lodestar"          # an explicit pointer beats LODESTAR_ROOT,
            assert model.registry_path() == want, model.registry_path()   # as in Lodestar's paths.data_root()
            os.environ.pop("LODESTAR_DATA_ROOT_POINTER")                # LODESTAR_ROOT alone: never the live pointer
            assert model.registry_path() == "/sandbox/lodestar/sync/registry.md", model.registry_path()
            os.environ["LODESTAR_DATA_ROOT_POINTER"] = str(Path(d) / "missing")   # unreadable pointer: the code root
            assert model.registry_path() == "/sandbox/lodestar/sync/registry.md", model.registry_path()
            os.environ["LODESTAR_DATA_ROOT"] = str(data)               # the data-root env beats all
            assert model.registry_path() == want, model.registry_path()
            sys.path.insert(0, os.path.expanduser("~/dev/Lodestar/bin"))
            try:                                                        # the same answer as Lodestar's own resolver
                from lib import paths as lodestar_paths
            except ImportError:
                lodestar_paths = None
            if lodestar_paths is not None:
                for env in ({"LODESTAR_ROOT": "/sandbox/lodestar", "LODESTAR_DATA_ROOT_POINTER": str(pointer)},
                            {"LODESTAR_ROOT": "/sandbox/lodestar"}, {"LODESTAR_DATA_ROOT_POINTER": str(pointer)}):
                    for k in keys:
                        os.environ.pop(k, None)
                    os.environ.update(env)
                    assert model.registry_path() == os.path.join(lodestar_paths.data_root(), "sync", "registry.md"), env
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_parse_old_form_still_reads():
    assert model.parse_name("GREATBOLE_CORE_RESKIN_NOT_A_DRILL") == (
        ["GREATBOLE", "CORE"], "RESKIN", ["NOT", "A", "DRILL"])


def t_old_forms_still_recognised_not_mintable():
    for iid in OLD_FORMS[:2]:
        assert model.is_named_id(iid), iid
        assert model.mint_problems(iid, set(), strict=True), "%s mintable under the old grammar" % iid


def t_legacy_still_valid_for_existing_items():
    for iid in ("SANDSTORM_WEATHER_TUNING_1", "DIRTY_CODE_REVIEW_LOOP_RESTART_10", "B58"):
        assert model.ID_RE.match(iid), "%s no longer matches ID_RE: replay would break" % iid
        assert model.is_named_id(iid) or iid == "B58", "%s not recognised as an item id" % iid
    assert model.is_named_id("SANDSTORM_WEATHER_TUNING_1")


def t_legacy_form_refused_for_new_items():
    probs = model.mint_problems("SANDSTORM_WEATHER_TUNING_1", set())
    assert probs and any("_1" in p or "number" in p for p in probs), probs


def t_malformed_rejected():
    bad = {
        "rimmaster_audit_lowercase": "UPPER",
        "AUDIT_THE_TIMERS_WATCHING": "project",         # slot 1 not a registry Id
        "RIMMASTER_AUDIT_TIMERS": "words",               # 3 words
        "RIMMASTER_AUDIT_TIMERS_STUFF": "vague",
        "RIMMASTER_AUDIT_" + "VERYLONGWORD_" * 5 + "END": "long",
        "RIMMASTER_A_B_C_D_E_F_G_H_I": "words",            # 9+ words
        "RIMMASTER-AUDIT-DASHES-HERE": "UPPER",
        "RIMMASTER_AUDIT_TIMERS_42": "number",           # trailing bare digits
    }
    for iid, needle in bad.items():
        probs = model.mint_problems(iid, set(), strict=True)
        assert probs, "%s accepted but should be refused (%s)" % (iid, needle)
        assert any(needle.lower() in p.lower() for p in probs), (
            "%s refused but the reason does not mention %r: %s" % (iid, needle, probs))


def t_unreadable_registry_refuses_loudly():
    old = os.environ.get("LODESTAR_ROOT")
    os.environ["LODESTAR_ROOT"] = "/nonexistent/lodestar"
    try:
        probs = model.mint_problems("RIMMASTER_AUDIT_TIMERS_WATCHING_THE_WATCH", set(), strict=True)
        assert any("/nonexistent/lodestar" in p for p in probs), probs
    finally:
        if old is None:
            os.environ.pop("LODESTAR_ROOT")
        else:
            os.environ["LODESTAR_ROOT"] = old


def t_collision_rejected():
    known = {DOC_EXAMPLES[0]}
    probs = model.mint_problems(DOC_EXAMPLES[0], known)
    assert any("already exists" in p for p in probs), probs


def t_gitindex_sees_new_ids_not_constants():
    got = gitindex.ids_in("Fix MAX_FLIGHT_TIME for TPS_TIMERS_AUDIT_WATCHING_THE_WATCH "
                          "and SANDSTORM_WEATHER_TUNING_1 (CLAUDE_MD, ID_RE)")
    assert got == ["TPS_TIMERS_AUDIT_WATCHING_THE_WATCH", "SANDSTORM_WEATHER_TUNING_1"], got


def t_harness_repair_names_mint():
    """RIMMANDRAKE_RENAME_INGEST_REPAIR_ITEMS_MINT_REFUSES_THEM: testq ingest spawns retest.repair_base(cause) and its
    _N generations; strict mint refused every one from 2026-11-05 on, so no harness repair was filed (10 jobs)."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils", "testq"))
    import retest                                            # noqa: E402
    for cause in ("bridge timeout at step 3", "x", "the 17704C88 cause"):
        base = retest.repair_base(cause)
        for name in (base, "%s_2" % base, "%s_13" % base):
            probs = model.mint_problems(name, set(), strict=True)
            assert probs == [], "%s refused: %s" % (name, probs)
    all_digits = "HARNESS_REPAIR_CAUSE_12345678"             # a hex digest with no letter in it
    assert model.mint_problems(all_digits, set(), strict=True) == [], model.mint_problems(all_digits, set(), strict=True)
    for human in ("HARNESS_REPAIR_THE_BRIDGE_AGAIN", "HARNESS_REPAIR_CAUSE_ABCD123", "HARNESS_REPAIR_CAUSE_abcd1234"):
        assert model.mint_problems(human, set(), strict=True), "%s is not the machine shape, yet it minted" % human
    assert model.mint_problems(base, {base}, strict=True), "an existing repair name still collides"


def t_item_heading_recognises_new_ids():
    assert model.is_item_heading("TPS_TIMERS_AUDIT_WATCHING_THE_WATCH", [])
    assert not model.is_item_heading("The", [])


CASES = [(k[2:], v) for k, v in sorted(globals().items()) if k.startswith("t_")]

if __name__ == "__main__":
    for name, fn in CASES:
        case(name, fn)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
