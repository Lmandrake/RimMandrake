#!/usr/bin/env python3
"""selftest_early_look.py: the opportunistic early look on a version heavy in visuals or UI.

Item RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP. Each test is named for a promise of
design/specs/2026-11-30-early-look/boundary.md. Every fixture is a temp tree. Offline, no game, no model.
"""

import inspect
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import early_look as EL  # noqa: E402
import maturation as M  # noqa: E402

FAILS = []
MOD = "LookMod"


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def make(root, plan=None, stage="in_game", version="0.2.0", record=None):
    d = os.path.join(root, "design", "concepts", MOD)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "version"))
    with open(os.path.join(d, "version", "stage_record.json"), "w") as f:
        json.dump({"schema": 1, "mod": MOD, "version": version, "stage": stage, "stage_label": M.label(stage),
                   "since": "2026-11-30T08:00:00+00:00", "cycles": {"visit": 1, "total": 1}, "moves": []}, f)
    with open(os.path.join(d, "version", "VERSION.json"), "w") as f:
        json.dump({"mod": MOD, "version": version, "state": "locked"}, f)
    with open(os.path.join(d, "version", "test_table.json"), "w") as f:
        json.dump({"mod": MOD, "bars": [], "tests": {}}, f)
    with open(os.path.join(d, "journal.md"), "w") as f:
        f.write("# journal\n\n- **Stage now:** x.\n- **Waiting on:** x.\n- **Next:** x.\n")
    if plan is not None:
        with open(os.path.join(d, "plan.md"), "w") as f:
            f.write(plan)
    if record is not None:
        with open(os.path.join(d, "version", "early_look.json"), "w") as f:
            json.dump(record, f)
    return d


MARKED = "# plan\n\n## Structure\n\n- **Early look:** 0.2.0 (new drawing code and a new tab)\n"
SAVED = {"version": "0.2.0", "visit": 1, "game": "ArchSmall", "save": r"D:\Saves\EarlyLook_LookMod_0.2.0.rws",
         "grid_key": "design/concepts/LookMod/version/in_game/visit_1/early_look_grid_key.md",
         "at": "2026-11-30T09:00:00Z", "unit": "rm-ingame-1"}


def t_a_marked_version_is_read_from_plan_md(root):
    make(root, plan=MARKED)
    check(EL.marked(root, MOD, "0.2.0"), "a mark line naming 0.2.0 marks 0.2.0")
    check(not EL.marked(root, MOD, "0.3.0"), "it does not mark another version")
    make(root, plan="# plan\n\nNo look here. The early look is a later idea.\n")
    check(not EL.marked(root, MOD, "0.2.0"), "a plan with no mark line marks nothing")
    make(root)
    check(not EL.marked(root, MOD, "0.2.0"), "a missing plan.md marks nothing")
    make(root, plan="Early look: 0.1.0, 0.2.0 — new art\n")
    check(EL.marked(root, MOD, "0.2.0"), "a bare mark line with two versions marks each")


def t_a_marked_first_visit_brief_asks_for_the_save(root):
    make(root, plan=MARKED)
    lines = M.early_look_lines(root, MOD, "0.2.0", 1)
    text = "\n".join(lines)
    check("## Early look: one keeper save" in text and "early_look.json" in text and "grid key" in text
          and "No exit reads this save" in text, "a marked version with no record asks for the save, its grid key "
          "and its record, and says no exit reads it")
    make(root, plan="# plan\n")
    check(not M.early_look_lines(root, MOD, "0.2.0", 1), "an unmarked version's brief has no early-look section")
    make(root, plan=MARKED, record=SAVED)
    check("## Early look: one keeper save" not in "\n".join(M.early_look_lines(root, MOD, "0.2.0", 2)),
          "a version whose record exists is not asked again")
    make(root, plan=MARKED)
    try:
        text, _ = M.ingame_brief_text(root, MOD)
    except Exception as e:  # noqa: BLE001  the whole brief may lean on stores this fixture lacks: say so
        text = "the brief raised %s: %s" % (type(e).__name__, e)
    check("## Early look: one keeper save" in text, "the in-game brief itself carries the section (%s)" % (
        "found" if "## Early look" in text else text[:160]))


def t_a_recorded_look_shows_one_ready_line(root):
    make(root, plan=MARKED, record=SAVED)
    rows = EL.ready_rows(root, [MOD])
    check(len(rows) == 1 and "early look ready" in rows[0]["what"] and "ArchSmall" in rows[0]["where"]
          and SAVED["save"] in rows[0]["where"], "one 'early look ready' row with the game and the save (%s)" % rows)
    import selftest_maturation_nonmod as TN       # its store fixture: the page's own section and markdown
    st = TN.stores()
    st["early_looks"] = rows
    page = "\n".join(TN.N.markdown(TN.sec(st)))
    head = next((ln for ln in page.splitlines() if "Ready for his review" in ln), "")
    check("early look ready" in page and SAVED["save"] in page and "(3)" in head,
          "the page's Ready for his review list draws it beside the two other looks (%s)" % head)
    make(root, plan=MARKED, record=SAVED, stage="his_walk")
    check(not EL.ready_rows(root, [MOD]), "at his walk the early look is moot: no row")


def t_an_unmarked_version_shows_no_line(root):
    make(root, plan="# plan\n", record=SAVED)
    check(not EL.ready_rows(root, [MOD]), "an unmarked version with a record gives no row")
    make(root, plan=MARKED)
    check(not EL.ready_rows(root, [MOD]), "a marked version with no save yet gives no row")


def t_a_skip_or_a_look_removes_the_line(root):
    make(root, plan=MARKED, record=SAVED)
    EL.answer(root, MOD, "skipped", why="he has no time this week")
    r = EL.read_record(root, MOD)
    check(r.get("skipped", {}).get("why") and r.get("save") == SAVED["save"] and not EL.ready_rows(root, [MOD]),
          "a skip is recorded beside the save and the row goes away")
    make(root, plan=MARKED, record=SAVED)
    EL.answer(root, MOD, "looked", said="the pipe joints flicker at play zoom")
    check(not EL.ready_rows(root, [MOD]), "a look removes the row")
    make(root, plan=MARKED, record=dict(SAVED, version="0.1.0"))
    check(not EL.ready_rows(root, [MOD]), "a record of another version gives no row")
    make(root, plan="# plan\n")
    print(EL.set_mark(root, MOD, "0.2.0", True, "new UI"))
    check(EL.marked(root, MOD, "0.2.0"), "the Conductor's mark command marks the version")
    print(EL.set_mark(root, MOD, "0.2.0", False, "no UI after all"))
    check(not EL.marked(root, MOD, "0.2.0"), "the unmark command removes it")

    make(root, plan="Early look: 0.1.0, 0.2.0 — new art\n", record=SAVED)
    EL.set_mark(root, MOD, "0.2.0", False, "no UI after all")
    check(not EL.marked(root, MOD, "0.2.0") and not EL.ready_rows(root, [MOD]),
          "unmarking one version from a shared line clears its mark and ready row")
    check(EL.marked(root, MOD, "0.1.0"), "unmarking one version keeps the other version marked")


def t_his_words_reach_the_fixer(root):
    make(root, plan=MARKED, record=SAVED, stage="offline_build")
    EL.answer(root, MOD, "looked", said="the pipe joints flicker at play zoom")
    text = "\n".join(M.early_look_lines(root, MOD, "0.2.0", None))
    check("the pipe joints flicker at play zoom" in text and "counted pass waits" in text
          and "early_look.py resolve" in text,
          "his words reach the offline build brief as findings the next counted pass waits on")
    text = "\n".join(M.early_look_lines(root, MOD, "0.2.0", 2))
    check("the pipe joints flicker at play zoom" in text and "## Early look: one keeper save" not in text,
          "and the in-game brief, with no new ask for a save")


def t_no_stage_exit_reads_the_look(root):
    for fn in (M.read_exit, M.read_ingame_exit, M.exit_met_clause, M.evaluate, M.advance, M.blind_facts):
        src = inspect.getsource(fn)
        check("early_look" not in src and "early look" not in src.lower(),
              "%s does not read the early look" % fn.__name__)
    make(root, plan=MARKED)
    before = M.read_ingame_exit(root, MOD, 1)
    make(root, plan=MARKED, record=SAVED)
    after = M.read_ingame_exit(root, MOD, 1)
    check(before.get("state") == after.get("state") and before.get("why") == after.get("why"),
          "the in-game exit reads the same with or without a ready, unlooked early look (%s)" % after.get("state"))

    def look_blocks(record):
        make(root, plan=MARKED, record=record)
        op = M.open_fix_set(root, MOD, 1, {}, "0.2.0")
        return ([i["ref"] for i in op["blocking"] if i["source"] == "early_look"]
                + [u for u in op["unread"] if u.startswith("early_look")])
    said = dict(SAVED, looked={"said": "the pipe joints flicker", "at": "2026-11-30T10:00:00Z"})
    cases = [("a ready, unlooked save", SAVED, False),
             ("a skip", dict(SAVED, skipped={"why": "no time", "at": "2026-11-30T10:00:00Z"}), False),
             ("a look with no words", dict(SAVED, looked={"said": " ", "at": "2026-11-30T10:00:00Z"}), False),
             ("a look with words, resolved after", dict(said, resolved={"sha": "abc1234",
                                                                         "at": "2026-11-30T11:00:00Z"}), False),
             ("a look with words, not resolved", said, True)]
    got = [(name, look_blocks(rec)) for name, rec, _ in cases]
    bad = [name for (name, _, want), (_, b) in zip(cases, got) if bool(b) != want]
    print("  gate before the counted pass: %d of %d look records read as ruled (worst: %s; limit 0 wrong)"
          % (len(cases) - len(bad), len(cases), bad[0] if bad else "none"))
    check(not bad, "only a look with words and no resolve holds the counted pass (wrong: %s)" % bad)


def main():
    root = tempfile.mkdtemp(prefix="early_look_")
    was = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(root, "_mdispatch")
    try:
        for t in (t_a_marked_version_is_read_from_plan_md, t_a_marked_first_visit_brief_asks_for_the_save,
                  t_a_recorded_look_shows_one_ready_line, t_an_unmarked_version_shows_no_line,
                  t_a_skip_or_a_look_removes_the_line, t_his_words_reach_the_fixer, t_no_stage_exit_reads_the_look):
            try:
                t(root)
            except Exception as e:  # noqa: BLE001  a test that raises is red, named
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        if was is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = was
        shutil.rmtree(root, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
