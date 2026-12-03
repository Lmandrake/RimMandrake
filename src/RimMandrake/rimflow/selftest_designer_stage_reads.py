#!/usr/bin/env python3
"""Offline selftest of designer_stage.py's reads: one test per promise on design/specs/2026-11-19-designer-stage-reads/
boundary.md, each named after it (boundary_check.py reads that).

    python3 src/RimMandrake/rimflow/selftest_designer_stage_reads.py                 every test; exit 0 PASS, 1 FAILED
    python3 src/RimMandrake/rimflow/selftest_designer_stage_reads.py --only t_x ...  those alone
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import designer_stage as DS  # noqa: E402

TMP = tempfile.mkdtemp(prefix="selftest_designer_stage_reads_")
FAILS = []


def check(ok, what, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def write(rel, text):
    p = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def t_absent_is_default_unparseable_refuses():
    """read_json: an absent file is the caller's default; a file that does not parse raises Refused, never a default."""
    check(DS.read_json(os.path.join(TMP, "absent.json")) is None, "absent reads the default None")
    check(DS.read_json(os.path.join(TMP, "absent.json"), {}) == {}, "absent reads the default given")
    bad = write("bad.json", "{not json")
    try:
        got = DS.read_json(bad, {})
        check(False, "an unparseable file refuses", got)
    except DS.Refused:
        check(True, "an unparseable file refuses")


def t_unread_owner_shard_is_none():
    """owner_uncited: None when no copy of OWNER.jsonl can be read, [] when one was read and nothing is uncited."""
    real = DS.CT.owner_lines
    try:
        DS.CT.owner_lines = lambda *a: None
        got = DS.owner_uncited(TMP, "RIMMANDRAKE_PLANT_A_READ_FOR_THE_TEST", TMP)
        check(got is None, "an unreadable shard reads None", got)
        DS.CT.owner_lines = lambda *a: []
        got = DS.owner_uncited(TMP, "RIMMANDRAKE_PLANT_A_READ_FOR_THE_TEST", TMP)
        check(got == [], "a read shard with nothing for the item reads []", got)
    finally:
        DS.CT.owner_lines = real


def t_unread_ledger_is_said_in_the_packet():
    """built_evidence: a ledger done_items cannot read is a note "ledger UNMEASURED", not a mod with no done items."""
    real = DS.done_items
    try:
        DS.done_items = lambda repo: None
        refs, notes = DS.built_evidence(TMP, "PlantedMod")
        check(any("ledger UNMEASURED" in n for n in notes), "the unread ledger is named in the notes", notes)
        packet = DS.packet(TMP, {"stage": 0, "mod": "PlantedMod"}, {}, None, repo=TMP)
        check("UNMEASURED: ledger UNMEASURED: done items not read" in packet,
              "the packet prints the unread ledger note", packet)
        DS.done_items = lambda repo: {}
        refs, notes = DS.built_evidence(TMP, "PlantedMod")
        check(not any("ledger" in n for n in notes), "a read ledger with no done items says nothing of it", notes)
    finally:
        DS.done_items = real


def t_polish_return_to_bool_is_rejected():
    """polish: a result {"outcome": "return", "to": true} is rejected; JSON true is not the stage 1."""
    st = {"stage": 3, "running": {"run": "r"}, "item": "RIMMANDRAKE_PLANT_A_READ_FOR_THE_TEST"}
    d = os.path.join(TMP, "ret")
    os.makedirs(d, exist_ok=True)
    got = DS.result_errors({"run": "r", "stage": 3, "outcome": "return", "to": True, "decision": "d"}, d, st, repo=TMP)
    check(any("earlier stage" in e for e in got), "to: true is not an earlier stage", got)
    got = DS.result_errors({"run": "r", "stage": 3, "outcome": "return", "to": 1, "decision": "d"}, d, st, repo=TMP)
    check(not any("earlier stage" in e for e in got), "to: 1 is an earlier stage", got)


def t_polish_unblock_closed_writes_nothing_on_a_bad_state():
    """polish: unblock_closed reads every stage.json before it writes; one that does not parse refuses with no lift
    written, and an absent root refuses (Refused), never FileNotFoundError."""
    root = os.path.join(TMP, "concepts")
    good = write("concepts/Good/stage.json", json.dumps({"status": "blocked", "blocked_on": "ITEM_X"}))
    write("concepts/Zbad/stage.json", "{not json")
    real = (DS.closed_items, DS.lift_closed_block)
    try:
        DS.closed_items = lambda repo: {"ITEM_X": "done"}

        def lift(st, repo=None, closed=None):
            st["status"] = "ready"
            return "ITEM_X"
        DS.lift_closed_block = lift
        try:
            DS.unblock_closed(root, repo=TMP, apply=True)
            check(False, "an unparseable stage.json refuses")
        except DS.Refused:
            check(True, "an unparseable stage.json refuses")
        check(json.load(open(good)).get("status") == "blocked", "no lift was written before the refusal",
              open(good).read())
        try:
            DS.unblock_closed(os.path.join(TMP, "no-such-root"), repo=TMP)
            check(False, "an absent root refuses")
        except DS.Refused:
            check(True, "an absent root refuses")
    finally:
        DS.closed_items, DS.lift_closed_block = real


def t_polish_conversion_version_not_an_object_is_unmeasured():
    """polish: a version/VERSION.json that holds a JSON non-object reads unmeasured, never AttributeError."""
    d = os.path.join(TMP, "design", "concepts", "Alpha")
    write("design/concepts/Alpha/version/VERSION.json", "[1, 2]")
    write(DS.CONVERSION_LIST, "## Alpha\n\n- Version on 2026-11-21: `0.1.0`\n")
    got = DS.conversion_owed(TMP, d, {"mod": "Alpha"})
    check(got[0] == "unmeasured", "a list in VERSION.json is unmeasured", got)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    for t in (t_absent_is_default_unparseable_refuses, t_unread_owner_shard_is_none, t_unread_ledger_is_said_in_the_packet,
              t_polish_return_to_bool_is_rejected, t_polish_unblock_closed_writes_nothing_on_a_bad_state,
              t_polish_conversion_version_not_an_object_is_unmeasured):
        if only is not None and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_designer_stage_reads")
    return 0


if __name__ == "__main__":
    sys.exit(main())
