#!/usr/bin/env python3
"""selftest_maturation_now_walk.py: the board shows a mod at Stage 8 as his walk only when the walk look reads READY.

    python3 src/RimMandrake/Utils/selftest_maturation_now_walk.py

Danger (RIMMANDRAKE_THE_BOARD_SHOWS_A_WALK_AS_HIS_ONLY_WHEN, 2026-12-13): MATURATION_NOW showed FlowWorks, Gimme Some
Slack and Ignition as "Stage 8 His walk" with a run mark while the pipeline still checked their walks; the owner took
that as three walks waiting for him and went to the game. Evidence: his words, "I thought it was for me because the
MATURATION_NOW shows three items as run:item on 'his walk'".

1 the READY reading comes from the dispatcher's one decider (maturation.walk_look_read), never a second one: a tree with
  no walk look record reads not ready; a READY from the decider reads ready
2 with no READY look, no form of the board (where word, aria, SVG row, card, summary row, .md block, phone line) says the
  walk is his; each says the pipeline checks the walk first and nothing is for him yet
3 with a READY look, every form says the walk is ready for him, and "Needs you" names it
4 a run on a mod at Stage 8 says what the run is (walk look, walk fix, repair), never only "run: item"
"""

import importlib.util
import os
import re
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
PROG = os.environ.get("MATURATION_NOW_UNDER_TEST") or os.path.join(HERE, "maturation_now.py")   # a mutant, to watch red
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if (detail and not ok) else ""))
    if not ok:
        FAILS.append(name)


def MN():
    spec = importlib.util.spec_from_file_location("maturation_now_under_test", PROG)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sample(M, walk=None, runs=(), waits="waiting: the tick waits", tick=None):
    m = {"name": "FooMod", "label": "Foo & Bar", "version": "0.2.0", "state": "locked", "scope": "",
         "versionless": False, "owner_lock": False, "column": "8", "at_door": False, "held": False,
         "waits_on": waits, "next": "NEXT: x", "stage_text": "Stage 8", "stage_from": "stage record",
         "designer_step": 5, "designer_step_name": "Lock", "designer_status": "locked", "designer_why": "",
         "bars_total": 1, "bars_met": 0, "judge_rounds": 0, "tokens": 0, "estimates": 0, "held_statements": 0,
         "runs": list(runs), "last_move": M.UNM, "last_move_what": "", "disagree": [], "his": [], "questions": "",
         "table": None, "boxes": {}, "records": [], "unread": [], "files": [], "level": 0, "stops": "stops 0",
         "tick": tick}
    if walk is not None:
        m["walk"] = walk
    m["status"], m["status_what"] = M.badge_of(m)
    return m


def forms(M, m):
    """-> {form: text} of every form of the board that names the mod's stage."""
    d = {"mods": [m]}
    svg = M.mod_row(m, 0, 78)
    return {"where": M.where_word(m), "aria": M.aria(d), "svg": re.sub(r"<[^>]+>", " ", svg),
            "card": re.sub(r"<[^>]+>", " ", M.card(m)), "summary": " | ".join(map(str, M.summary_rows(d)[0])),
            "md": "\n".join(M.one_line_md(d)),
            "phone": "%s · %s · %s" % (m["version"], M.where_word(m), M.status_word(m))}


HIS = re.compile(r"(?i)his walk|ready for you|your walk")
NOT_YET = re.compile(r"(?i)not yet for you")


def t_reading_from_the_one_decider(M):
    check("1 the board has a walk reading", hasattr(M, "walk_reading"), "no walk_reading in maturation_now.py")
    if not hasattr(M, "walk_reading"):
        return
    with tempfile.TemporaryDirectory(prefix="mn_walk_") as root:
        r = M.walk_reading(root, "FooMod")
        check("1 a tree with no walk look record reads not ready, with a reason", r.get("ready") is False and r.get("why"),
              repr(r))
        import maturation as MAT
        with patch.object(MAT, "walk_look_read", lambda root_, mod, *a, **k: {"ready": True, "why": []}):
            r = M.walk_reading(root, "FooMod")
        check("1 a READY from maturation.walk_look_read reads ready", r.get("ready") is True, repr(r))
        with patch.object(MAT, "walk_look_read", lambda root_, mod, *a, **k: {"ready": False,
                                                                              "why": ["the look reads NOT READY: x"]}):
            r = M.walk_reading(root, "FooMod")
        check("1 a NOT READY from maturation.walk_look_read reads not ready", r.get("ready") is False, repr(r))

        def boom(*a, **k):
            raise OSError("planted")
        with patch.object(MAT, "walk_look_read", boom):
            r = M.walk_reading(root, "FooMod")
        check("1 a decider that raises reads not ready, never READY", r.get("ready") is False and "planted" in r["why"],
              repr(r))


def t_not_ready_is_not_his(M):
    for label, walk in (("no reading", None), ("NOT READY", {"ready": False, "why": "the look reads NOT READY"})):
        m = sample(M, walk)
        for form, text in forms(M, m).items():
            check("2 %s: the %s form does not say the walk is his" % (label, form), not HIS.search(text),
                  repr(text[:300]))
            check("2 %s: the %s form says the pipeline checks the walk first and it is not yet for you"
                  % (label, form),
                  bool(NOT_YET.search(text) and re.search(r"(?i)walk check|checks the walk first", text)),
                  repr(text[:300]))
        check("2 %s: the Needs you cell says the pipeline checks the walk first" % label,
              "checks the walk first" in M.summary_rows({"mods": [m]})[0][5], repr(M.summary_rows({"mods": [m]})[0][5]))


def t_ready_is_his(M):
    m = sample(M, {"ready": True, "why": ""})
    f = forms(M, m)
    for form in ("where", "aria", "summary", "md", "phone", "card", "svg"):
        check("3 READY: the %s form says the walk is ready for him" % form,
              re.search(r"(?i)ready for you", f[form]) is not None, repr(f[form][:300]))
    needs = M.summary_rows({"mods": [m]})[0][5]
    check("3 READY: the Needs you cell names his walk", "walk" in needs and "nothing" not in needs, repr(needs))
    check("3 READY: the card's Needs you row names his walk",
          re.search(r"Needs you\s+Your walk", f["card"]) is not None, repr(f["card"][:600]))


def t_run_says_what_it_is(M):
    now = 1_800_000_000.0
    spend = lambda r: ("UNMEASURED", None, "UNMEASURED")      # noqa: E731
    live = {"at": now - 600, "status": "running", "live_state": "running", "out": "/nonexistent", "model": "gemini",
            "unit": "rm-gemini-job-abc", "next_act_owner": "maturation_dispatch"}
    cases = (("RIMMANDRAKE_FIX_FOOMOD_WALK_LOOK_FAULTS_BEFORE_HIS_WALK", "walk fix"),
             ("RIMMANDRAKE_REPAIR_FOOMOD_WALK_LOOK_STAGING", "repair"))
    for item, kind in cases:
        runs = M.runs_for_mods(["FooMod"], [dict(live, item=item)], [], {}, now, spend=spend)["FooMod"]
        m = sample(M, {"ready": False, "why": "x"}, runs=runs)
        s, l_ = M.status_word(m, short=True), M.status_word(m)
        check("4 a %s run at Stage 8: the mark says %r" % (kind, kind), s == "run: " + kind and "item" not in s,
              "short %r long %r" % (s, l_))
        check("4 a %s run at Stage 8: the long words name no item id" % kind, "RIMMANDRAKE_" not in l_, repr(l_))
    m = sample(M, {"ready": False, "why": "x"}, waits="waiting: rm-walk-look-foomod-1797 (the walk look on ArchBig)",
               tick={"decision": "live", "stage": "his_walk"})
    s, l_ = M.status_word(m, short=True), M.status_word(m)
    check("4 the walk-look unit live at Stage 8: the mark says walk look", s == "run: walk look", "short %r" % s)
    check("4 the walk-look unit live at Stage 8: its words name no unit", "rm-walk-look" not in l_, repr(l_))
    fix = M.runs_for_mods(["FooMod"], [dict(live, item=cases[0][0])], [], {}, now, spend=spend)["FooMod"]
    m = sample(M, {"ready": False, "why": "x"}, runs=fix, tick={"decision": "live", "stage": "his_walk"},
               waits="waiting: the pipeline stages FooMod's walk on ArchBig and a fresh judge looks: STARTED "
                     "rm-walk-look-foomod-1797228671: walk_stage.py FooMod --game ArchBig --keep-guard (log /x/y.log)")
    check("4 the tick's walk-look unit outranks an older fix run still read live: the mark says walk look",
          M.status_word(m, short=True) == "run: walk look", repr(M.status_word(m, short=True)))
    w = M.waits_text(m)
    check("4 the wait he reads names no unit and no command",
          "rm-walk-look" not in w and "walk_stage.py" not in w and "a fresh judge looks" in w, repr(w))
    w = M.plain_wait("waiting: the walk-look unit rm-walk-look-ignition-1797230251 stages Ignition's walk and a fresh "
                     "judge looks")
    check("4 the tick's walk-look wait he reads names no unit", "rm-walk-look" not in w and "stages Ignition's walk" in w,
          repr(w))
    check("2 the column head of Stage 8 does not say the walk is his", not HIS.search(M.COL_NAME["8"] + " " +
                                                                               M.stage_title("8")), M.stage_title("8"))


def main():
    M = MN()
    t_reading_from_the_one_decider(M)
    t_not_ready_is_not_his(M)
    t_ready_is_his(M)
    t_run_says_what_it_is(M)
    print("FAILED: %d (%s)" % (len(FAILS), ", ".join(FAILS)) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
