#!/usr/bin/env python3
"""selftest for mod_roadmap.py, mod_roadmap_read.py and mod_roadmap.html (the public mod roadmap). Fixtures only: no
network, no ssh, no push, no read of a real run. Boundary page: design/specs/2026-12-18-public-monitors/boundary.md.

The dangers it guards: a wrong count that reads like a fact (a fault counted twice, a builder's claim shown as a check, an
unread figure shown as 0), and a private name or path on a page that everyone can read.

    python3 src/RimMandrake/Utils/selftest_mod_roadmap.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mod_roadmap as M  # noqa: E402
import mod_roadmap_read as R  # noqa: E402

FAILS = []


def check(got, want, msg):
    ok = got == want
    print(("ok    " if ok else "FAIL  ") + msg + ("" if ok else "\n      got  %r\n      want %r" % (got, want)))
    if not ok:
        FAILS.append(msg)


# HanSolo's own patterns (harness/fix_batch.py), copied so the test needs no HanSolo clone; test_patterns_are_hansolos
# compares them with the real file where there is one.
_ID = r"[A-Z][A-Za-z]{0,3}(?:\d+(?:-[A-Z]?\d+)?|-[A-Z]?\d+)"
FB = SimpleNamespace(HEADING=re.compile(r"^#{2,4}\s+(%s(?![\w-])[^.:(—]*)" % _ID),
                     ID=re.compile(r"(?<![\w-])%s(?![\w-])" % _ID))


HANSOLO_FB = os.path.join(os.path.expanduser(os.environ.get("HANSOLO_HOME") or "~/hansolo"), "harness", "fix_batch.py")


def test_patterns_are_hansolos():
    if not os.path.isfile(HANSOLO_FB):
        print("UNMEASURED: no HanSolo clone here; its finding patterns are not compared")
        return
    sys.path.insert(0, os.path.dirname(HANSOLO_FB))
    import fix_batch
    check((fix_batch.HEADING.pattern, fix_batch.ID.pattern), (FB.HEADING.pattern, FB.ID.pattern),
          "the test's finding patterns are HanSolo's")


def test_findings():
    """roadmap_counts_a_reviews_own_faults: the shapes are those of eight real review pages."""
    n = lambda t: R.finding_ids(t, FB)  # noqa: E731
    check(n("# Arms 0.2.2: findings\n## F1. Four guns\n1. **Survival pod** (x): y\n## F2. Dearer guns\n"), ["F1", "F2"],
          "plain headings; a numbered list inside a fault is no fault")
    check(n("## Summary\n## Previous findings (0.3.5)\n### F11 (eater): fixed\n### P1 (cost): the same\n## Earlier fixes "
            "re-checked (F5-F10)\n## New findings (0.3.6)\n### F12. After a meal\n### P4. While\n### Not faults\n"),
          ["F12", "P4"], "an earlier review's faults, checked again, are not counted")
    check(n("## The first review's 13 findings\n| ST-1 | closed |\n## SR-1. The walk\n## SR-2. Shade\n## Not seen\n"),
          ["SR-1", "SR-2"], "a fault heading at the level of the 'earlier' heading ends that part")
    check(n("## EKR3-1. Bare pads\n## Earlier findings that still hold\n## EKR-9. Soot squares\n## The four fixes\n"),
          ["EKR3-1"], "faults listed as 'still hold' at the same level stay with the earlier review")
    check(n("# Findings\n## WM5-1. Thirst\n# Earlier findings that still hold\n## WM4-4 (remnant). Palette\n"), ["WM5-1"],
          "a level 1 'earlier' part holds its level 2 headings")
    check(n("### F1. Bar 3 FAILS\n### Lesser problems\n- **F6. Breach half** (bar 7)\n- **F7. Second look** x\n"),
          ["F1", "F6", "F7"], "lesser faults in a list with a bold id count")
    check(n("- **WM4-1: closed.** At 16:00\n- **The walk:** I made\n## WM5-1. x\n"), ["WM5-1"],
          "a bold word on an earlier fault is no fault")
    check(n("## F1 — Bar 1\n# Second pass\n## Pass-1 items, re-checked live\n## New problems\n### P2-1 — Bar 7\n"
            "## F4 (minor). A pawn\n## F1. again\n"), ["F1", "P2-1", "F4"],
          "'Pass-1' is no id, 'P2-1' is one, and an id counts once")
    check(n("# Earlier findings\n## Fixed items\n### F1. Old fault\n# New findings\n## F2. New fault\n"), ["F2"],
          "a subheading inside a level 1 'earlier' part does not end it")
    check(n("## Findings\n### Previous findings\n#### F1. Old fault\n### New findings\n#### F2. New fault\n"), ["F2"],
          "a level 3 'previous' heading hides its level 4 headings")
    check(n("# Findings\nNothing found.\n"), [], "a review that found nothing counts 0, not 'unknown'")


def test_questions():
    q = R.questions_open
    check(q("# Questions\n1. ANSWERED 12-18: x\n2. (closed by you)\n3. **Mud?** Should\n10. (Review 036) Should\n"), 2,
          "answered and closed questions do not count")
    check(q("## For the WholeGame run\n1. a\n## For the owner\n2. b\n## Answered\n3. c\n"), 1,
          "questions to another run, and an 'Answered' part, do not count")


def sess(tag, start, end=None, tokens=None, live=False, floor=False, **k):
    s = {"tag": tag, "start": start, "end": end, "sid": None, "live": live, "wrote": end}
    s.update({"tokens": tokens, "floor": floor} if tokens is not None else {"why": "no transcript"})
    return dict(s, **k)


def run(name, live=False, at=0, here=True, **k):
    m = R.RUN.match(name)
    r = {"run": name, "mod": m.group(1), "suffix": m.group(2) or "", "stamp": m.group(3), "here": here, "live": live,
         "at": at, "loop": "running" if live else "done", "done": not live, "bars_why": None, "bars": [], "bars_at": 0,
         "faults": None, "verdicts": [], "answered_at": None, "requests": [], "questions": 0, "questions_at": None,
         "versions": {}, "sessions": []}
    if not m.group(2):
        r["ledger"] = {"open": [], "all": [], "handed": []}
    return dict(r, **k)


def test_join():
    """roadmap_joins_both_machines."""
    a = run("Sump-20261222T175902Z", live=True, at=50, sessions=[sess("a_s001", 0, 10), sess("b_s001", 40, live=True, tokens=5)])
    b = run("Sump-20261222T175902Z", at=30, bars=[[1, "old", "untested"]],
            sessions=[sess("a_s001", 0, 10, tokens=7), sess("c_s001", 20, 30, tokens=9, floor=True)])
    for order in ([a, b], [b, a]):
        j = R.join([{"runs": [r]} for r in order])["Sump-20261222T175902Z"]
        check((j["live"], j["bars"], [(s["tag"], s.get("tokens")) for s in j["sessions"]]),
              (True, [], [("a_s001", 7), ("b_s001", 5), ("c_s001", 9)]),
              "the running machine's facts, and each session's tokens from the machine that has them")
        check("why" in j["sessions"][0], False, "a session read on one machine keeps no 'not read' from the other")
    j = R.join([{"runs": [a], "old": True}])["Sump-20261222T175902Z"]
    check(j["live"], None, "an answer kept from an earlier pass cannot say that a run runs now")
    check([s["live"] for s in j["sessions"]], [False, False],
          "an answer kept from an earlier pass leaves no session marked live")
    c_old = M.cost([j], 10000)
    check((c_old["sec"], c_old["sec_floor"]), (10, True),
          "an unended session from an unreachable machine does not fabricate hours up to now")
    fresh_done = run("Sump-20261222T175902Z", live=False, at=200, done=True, bars=[[1, "new", "passing"]])
    for order in ([{"runs": [a], "old": True}, {"runs": [fresh_done]}], [{"runs": [fresh_done]}, {"runs": [a], "old": True}]):
        j2 = R.join(order)["Sump-20261222T175902Z"]
        check((j2["live"], j2["at"], j2["done"]), (False, 200, True),
              "a fresh machine's newer finished record beats a stale cached answer")
    synced = run("Sump-20261222T175902Z", live=False, at=50, here=False)
    for order in ([{"runs": [a], "old": True}, {"runs": [synced]}], [{"runs": [synced]}, {"runs": [a], "old": True}]):
        check(R.join(order)["Sump-20261222T175902Z"]["live"], None,
              "at the same timestamp, an unreachable host's unknown state beats a synced copy")
    live_no_tok = run("Sump-20261222T175902Z", live=True, at=60, sessions=[sess("b_s001", 40, end=None, live=True)])
    other_tok = run("Sump-20261222T175902Z", live=False, at=55, sessions=[sess("b_s001", 40, end=55, tokens=12)])
    jm = R.join([{"runs": [live_no_tok]}, {"runs": [other_tok]}])["Sump-20261222T175902Z"]
    check((jm["sessions"][0]["live"], jm["sessions"][0]["end"], jm["sessions"][0]["tokens"]), (True, None, 12),
          "merging tokens from the other machine does not close a live session")


def test_sessions():
    """roadmap_joins_both_machines: a moved run's live session is picked chronologically, not alphabetically by tag."""
    fake_now = SimpleNamespace(_result_row=lambda p: (None, "none"), _stream_session_id=lambda p: (None, "none"),
                               _agy_usage=lambda p: (None, "none"))
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "metrics"))
        with open(os.path.join(d, "metrics", "sessions.jsonl"), "w") as fh:
            fh.write(json.dumps({"tag": "SteveDesktop_s001", "start": 100, "end": 200}) + "\n")
            fh.write(json.dumps({"tag": "Archmagi_s001", "start": 300}) + "\n")
        got = {s["tag"]: s for s in R.sessions(d, True, {}, fake_now)}
    check((got["Archmagi_s001"]["live"], got["Archmagi_s001"]["end"]), (True, None),
          "a live session whose tag sorts before an earlier machine's tag stays live")
    check((got["SteveDesktop_s001"]["live"], got["SteveDesktop_s001"]["end"]), (False, 200),
          "the earlier ended session stays ended")


def test_bars():
    """roadmap_never_mixes_a_claim_with_a_check."""
    b = run("X-20261220T000000Z", bars_at=100, bars=[[1, "a", "passing"], [2, "b", "working"], [3, "c", "passing"], [4, "d", "untested"],
            [5, "e", "failing"], [6, "f", "aside"], [7, None, "passing"], [8, "g", "passing"]])
    r1 = run("XReview001-20261220T010000Z", sessions=[sess("t", 40, 50)],
             bars=[[1, "a", "passing"], [2, "b", "failing"], [3, "c", "failing"], [5, "e", "passing"], [8, "g", "passing"]])
    r2 = run("XReview002-20261220T020000Z", sessions=[sess("t", 100, 200)], bars=[[3, "c", "failing"], [8, "g", "untested"]])
    st = lambda *r: [x[2] for x in M.bar_states(b, r)]  # noqa: E731
    check(st(), ["claimed", "claimed", "claimed", "untested", "failing", "aside", "claimed", "claimed"],
          "with no review, the builder's passing is a claim")
    check(st(r1, r2), ["checked", "refixed", "failing", "untested", "failing", "aside", "claimed", "checked"],
          "a reviewer's pass is a check; his red stands until the builder writes again, and is then marked; a later review that did not try a "
          "bar changes nothing")
    cell, k = M.bars_cell(M.bar_states(b, [r1, r2]))
    check((cell.total, k["failing"], k["untested"]), ("2,1,1,7", 2, 1), "the bar set aside is in no count")
    check("2<b>+2</b><s>/7</s>" in cell.show, True, "the cell writes checked, then +claimed, then all")
    aside_cell, _ = M.bars_cell([(1, "a", "aside")])
    check((aside_cell.show, aside_cell.sort), ("—", None), "all bars set aside returns a dash, never ZeroDivisionError")


def test_open_faults():
    """roadmap_open_faults_join_the_newest_review."""
    rev = run("XReview002-20261220T010000Z", faults=["F1", "F2", "F3"])
    led = lambda **k: dict({"open": [], "all": [], "handed": []}, **k)  # noqa: E731
    f = R.open_faults
    check(f(led(), None), (None, None), "no list and no review: none yet, not 0")
    check(f(led(all=["own"]), None), (0, 0), "a list with every line closed is 0 open")
    check(f(led(open=["review_001 F9"], all=["review_001 F9"]), rev), (4, 0), "a review the builder was not handed is open whole")
    check(f(led(open=["review_002 F2", "own F1"], all=["review_002 F1", "review_002 F2", "own F1"]), rev), (2, 2),
          "faults of the newest review that the builder closed are told apart from the open ones")
    check(f(led(handed=["20261220T020000Z_findings_review_002.md"]), rev), (0, 3), "handed over and closed: 3 on his word")
    check(f({"why": "unread"}, rev), (None, "unread"), "a list that could not be read keeps its cause")
    with tempfile.TemporaryDirectory() as d:
        if os.path.isfile(HANSOLO_FB):
            sys.path.insert(0, os.path.dirname(HANSOLO_FB))
            import fix_batch
            with open(os.path.join(d, "FINDINGS.md"), "w") as fh:
                fh.write("- [ ] review_002 F2: slow: very\n- [x] review_002 F1: x — seen\n- [x] review_002 F3: no word\n")
            check(R.fault_list(d, fix_batch), {"open": ["review_002 F2", "review_002 F3"], "handed": [],
                  "all": ["review_002 F2", "review_002 F1", "review_002 F3"]}, "the open lines by HanSolo's own answer")


def test_bar_titles():
    t = R.bar_titles("7. **Felling it is a project of days,** and gives the only\n   true hardwood; it also. Fails\n   if: x\n8. **It *falls*.** By crack.\n"
                     "38. **Mod Settings:** one switch\n    and tuning.\n\n## Next, 9\n")
    check(t, {7: "Felling it is a project of days, and gives the only true hardwood", 8: "It *falls*",
              38: "Mod Settings: one switch and tuning"}, "a title that stops inside its sentence goes on to its end")
    check(M.ranges([84, 82, 83, 90]), "82–84, 90", "untitled bars are named by their numbers")


PLAN = {"with": {"Fire": "X"}, "verdicts": {"X": {"20261220T030000Z": "fix asked", "20261220T040000Z": "accepted"}},
        "runs_of_no_mod": {}, "not_scheduled": {"title": "Tools", "folders": ["Fixes"]},
        "builds": {"Zed": "two"}, "waves": [["First wave: two", [["X", ""], ["Zed", "after X"]]]], "design_names": {"Tree": "The tree"},
        "groups": [{"title": "", "mods": [["X", "Pitch <b>.", "Biome", "", "X", ["X"]],
                                                         ["Fire", "Hot.", "Mechanic", "", "X", ["Fire"]],
                                                         ["Zed", "", "Biome", "Old words", "", ["Zed"]]]}]}
BIG = {"groups": {"one": {"name": "One <i>", "tier": "RimMandrake", "joined": False, "parts": [
                      {"folder": "RimMandrake/Fire", "name": "Fire"}, {"folder": "RimMandrake/X", "name": "X"},
                      {"folder": "RimMandrake/Fixes", "name": "The fixes"}, {"folder": "RimMandrake/New", "name": "New", "planned": "x"}]},
                  "two": {"name": "Two", "tier": "RimUtinni", "joined": False, "parts": []}},
       "alone": [], "never_shipped": []}


def entries(*known):
    return M.specs(PLAN, BIG, set(known))


def row(*runs, i=0, concepts=None):
    facts = {"runs": {r["run"]: r for r in runs}, "concepts": concepts or {}, "unread": []}
    return M.row_of(entries("X", *(concepts or {}))[i], facts, PLAN["verdicts"], 1000 + R.epoch("20261220T050000Z"))


def test_stage():
    """roadmap_stage_is_computed."""
    t = R.epoch
    b = lambda **k: run("X-20261220T000000Z", **k)  # noqa: E731
    rev = run("XReview001-20261220T010000Z", live=True)
    check((row(i=2)["stage"], row(i=2, concepts={"Zed": [[1, "a", "untested"]]})["stage"]), ("later", "next"),
          "no run: not started, or designed when its concept folder has bars")
    check((row(i=1, concepts={"X": [[1, "a", "untested"]]})["stage"], row(b(live=True), i=1)["stage"]), ("next", "building"),
          "a mod built with another has that mod's stage")
    check(row(b(live=True, requests=[t("20261220T010000Z")]))["stage"], "building", "a live builder builds, walk written or not")
    check(row(b(), rev)["stage"], "review", "a live review")
    check(row(b(requests=[t("20261220T010000Z")]))["stage"], "walk", "a finished builder and an open walk request")
    check(row(b(done=False, requests=[t("20261220T010000Z")]))["stage"], "paused", "a builder that stopped unfinished offers no walk")
    check(row(b(requests=[t("20261220T010000Z")], verdicts=["20261220T030000Z"]))["stage"], "paused",
          "a verdict after the request answers it")
    check(row(b(requests=[t("20261220T045000Z")], verdicts=["20261220T030000Z", "20261220T040000Z"]))["stage"], "done",
          "accepted stays done after a later tweak")
    r = row(b(verdicts=["20261220T034500Z"]))
    check((">walked<" in r["cells"]["verdict"].show, r["cells"]["verdict"].sort), (True, 2),
          "a verdict nobody has sorted says 'walked', and guesses nothing")
    walk = b(requests=[t("20261220T010000Z")], bars=[[1, "a", "failing"]], ledger={"open": ["own"], "all": ["own"], "handed": []})
    check("<small>1 failing, 1 open, not reviewed</small>" in row(walk)["cells"]["needs"].show, True,
          "a walk that is ready says what is still wrong")
    check((row(b(live=True), i=1)["running"], row(b(live=True))["running"]), (False, True), "a run that builds two mods runs once")
    r = row(b(live=None))
    check((r["cells"]["now"].show, r["cells"]["now"].sort, "did not answer" in r["cells"]["now"].tip), ("?", None, True),
          "a machine that does not answer reads '?' with the cause, not 'nothing runs'")
    rr = row(b(), run("XReview001-20261220T010000Z", live=None, sessions=[sess("r", 0, 3600, tokens=100)]))
    check(rr["stage"], "review", "a review whose machine did not answer keeps stage 'review', not 'building'")
    dhtml = M.detail_html(rr, "X")
    check(("running" in dhtml, "<td>—<td class=n>?<" in dhtml), (False, True),
          "a review whose machine did not answer reads '?' in the detail table, not 'running'")


def test_four_answers():
    """roadmap_four_answers_differ: 0, none yet, not applicable, could not read."""
    c = row(run("X-20261220T000000Z", bars_why="no list of bars", sessions=[sess("a", 0, 7200)]))["cells"]
    check((c["reviews"].show, c["reviews"].sort), ("0", 0), "no review is a count of 0")
    check((c["mean"].show, c["mean"].sort, c["open"].show), ("—", None, "—"), "no mean and no fault list yet: a dash")
    check((c["bars"].show, c["tokens"].show, c["tokens"].sort), ("?", "?", None), "unread bars and tokens: '?', never 0")
    check("no list of bars" in c["bars"].tip, True, "the '?' carries its cause")
    check((c["hours"].show, c["hours"].sort), ("2.0", 2.0), "hours are read")
    f = row(run("X-20261220T000000Z", sessions=[sess("a", 0, 7200, tokens=3)]), i=1)["cells"]
    check((f["tokens"].show, f["tokens"].sort, f["bars"].show), ("", None, ""), "a mod built with another: blank, counted once")
    c = row(run("X-20261220T000000Z", sessions=[sess("a", 0, 3600, tokens=2000000), sess("b", 1, None)]))["cells"]
    check((c["tokens"].show, c["hours"].show, c["tokens"].floor), ("≥2.0M", "≥1.0", True), "a sum with an unread part says at least")
    c_no_dur = row(run("X-20261220T000000Z", sessions=[sess("b", 100, None)]))
    check((c_no_dur["cells"]["hours"].show, c_no_dur["cells"]["hours"].sort), ("?", None),
          "sessions with no measurable duration read '?' for hours, never '≥0.0'")
    check("? hours" in M.detail_html(c_no_dur, "X"), True, "detail cost reads '? hours' when no session duration was read")
    c_zero_sess = row(run("X-20261220T000000Z", sessions=[]))["cells"]
    check((c_zero_sess["hours"].show, c_zero_sess["hours"].sort), ("—", None), "no sessions yet reads '—' for hours")
    z = row(i=2, concepts={"Zed": [[1, "a", "untested"]] * 3})["cells"]
    check((z["bars"].show, z["bars"].sort), ("—<s>/3</s>", None), "bars written, nothing built: no 0 of 3")
    c = row(run("X-20261220T000000Z"), run("XReview001-20261220T010000Z", faults=["F1"] * 9),
            run("XReview002-20261220T020000Z", faults=[]), run("XReview003-20261220T040000Z", live=True, faults=["F1"]))["cells"]
    check((c["reviews"].show, c["latest"].show, c["mean"].sort, c["open"].show), ("2", "0", 4.5, "0"),
          "a running review is not counted; a review with no fault is a 0 in the mean")


def test_public():
    """roadmap_holds_no_private_name."""
    for what, bad in [("a file path", "see /home/x/y"), ("a file path", r"D:\Luke\dev"), ("a file path", "outbox/findings.md"),
                      ("a file path", "~/hansolo"), ("a machine or game name", "on Archmagi"), ("a machine or game name", "Steve2 is free"),
                      ("a machine or game name", "ArchBig"), ("a person or account name", "for Lukas"),
                      ("a person or account name", "account stevenacct"), ("an address", "a@b.org"), ("an address", "10.0.0.12"),
                      ("an address", "localhost:8080"), ("money", "$12"), ("a run's folder name", "X-20261220T000000Z")]:
        check([x.split(":")[0] for x in M.leaks("<p>%s</p>" % bad)][:1], [what], "refused: %s" % bad)
    check(M.leaks('<a title="&#47;home/x">'), ["a file path: '/home/'"], "an escaped path in an attribute is refused")
    for good in ["RimMandrake mod roadmap", "MandrakePatches", "12+3/16", "at 12:30 and/or 9:26 PM", "version 0.3.12",
                 "One hunter / one herd", "The Guardian of the nest"]:
        check(M.leaks("<p>%s</p>" % good), [], "allowed: %s" % good)
    check(M.public("It works on ArchBig"), "(title not shown)", "one bad title is left out, not the whole page")


def page_of(*runs):
    facts = {"runs": {r["run"]: r for r in runs}, "concepts": {}, "unread": []}
    with patch.object(M.B, "ready", lambda src, key, part: (False, "")):   # the real one reads the real list
        return M.render(PLAN, dict(facts, designs={"X": "written", "Tree": "open"}), 1000 + R.epoch("20261220T050000Z"), BIG)[0]


def test_specs():
    """roadmap_run_is_found_by_folder, roadmap_shows_the_big_mods."""
    check([e["run"] for e in entries("X")], ["X", "X", ""], "no run and no concept of its folder: no run")
    check(entries("X", "Zed")[2]["run"], "Zed", "a run named like the folder is found with no edit of the plan")
    check([(e["n"], e["home"], e["ships"]) for e in entries()], [(2, "one", "One <i>"), (1, "one", "One <i>"), (3, "two", "Two")],
          "the place in the plan and the big mod come from the list of the big mods")
    with open(os.path.join(HERE, "mod_roadmap.json"), encoding="utf-8") as fh:
        plan = json.load(fh)
    got = M.specs(plan, M.B.load(M.SRC), set())
    check(got[61]["mod"][0], "Weather Suite", "the open address #show=later&open=61 still names Weather Suite")
    names = {e["mod"][0] for e in got}
    asked = set(plan["with"]) | set(plan["with"].values()) | set(plan["builds"]) | {m for _, ms in plan["waves"] for m, _ in ms}
    check((asked - names, set(plan["builds"].values()) - set(M.B.load(M.SRC)["groups"])), (set(), set()),
          "each name in the real plan's lists is an entry, and each big mod exists")
    check([e["mod"][0] for e in got if not e["home"]], [], "each mod of the real plan has a place in the list of the big mods")
    fixes = set(plan["not_scheduled"]["folders"]) | {"SouthDrawsFront"}
    check([p["folder"] for _, _, ps in M.homes(M.B.load(M.SRC)) for p in ps
           if M.row_of_part(p, got) is None and p["folder"].split("/")[1] not in fixes], [], "each part of a big mod has a row")


def test_designs():
    """roadmap_reads_the_design_passes."""
    d = R.design_state
    check((d(["README.md"]), d(["DEEP_PASS_BRIEF.md"]), d(["DEEP_PASS_BRIEF.md", "DEEP_PASS.md"])), (None, "open", "written"),
          "no pass; a brief alone is open; a plan is written")
    check((d(["DESIGN_PASS_2.md", "DESIGN_PASS_3_GUIDE.md"]), d(["DESIGN_PASS_2_GUIDE.md", "DESIGN_PASS_3.md"])), ("open", "written"),
          "the newest pass decides")
    a = {"concepts": {"A": [1]}, "passes": {"A": ["DEEP_PASS_BRIEF.md"]}}
    b = {"concepts": {"A": [2], "B": [3]}, "passes": {"A": ["DEEP_PASS.md"]}}
    check(R.join_designs([a, b]), ({"A": [1], "B": [3]}, {"A": "written"}), "a page that only one machine has yet still counts")
    check(R.join_designs([{"concepts": {}}]), ({}, {}), "an answer kept from before this reading holds no pass")


def test_big_mods_view():
    """roadmap_shows_the_big_mods."""
    j = lambda ok: M.missing(False, [("A", "done", ok), ("B", "walk", False), ("C", "building", False), ("D", "later", False)])  # noqa: E731
    check(j(True), "Can join now: A. Still missing: 1 to pass a walk, 1 to be finished and walked, 1 to be built. Then one walk of "
          "the joined mod.", "what is missing before a big mod can be joined")
    check(j(False).startswith("No part can join yet. Still missing: 1 to land in the build that was walked"), True,
          "a passed part whose walked build is not in the shared code is still missing")
    check(M.missing(False, [("A", "done", True)]), "All 1 parts can join now. Then the joined mod gets one walk of its own.", "all passed")
    p = page_of(run("X-20261220T000000Z", live=True), run("Odd-20261220T000000Z", live=True))
    card = p[p.index("<details class=big data-g=one"):]
    card = card[:card.index("</details>")]
    check(("One &lt;i&gt;" in card, "<small>2 parts</small>" in card, "<b>2</b> building" in card, "kept working: The fixes." in card,
           card.count("class=pt")), (True, True, True, True, 2), "a big mod shows its parts by stage; fixes are named, not counted")
    check("not in the table yet: New." in p, True, "a planned part with no row is named, not lost")
    check(("1 of 2 started" in p, "after X" in p, "New designs written <small>1</small></h3><p>X</p>" in p, "<p>The tree</p>" in p),
          (True, True, True, True), "what comes next: the waves by real stage, and the design passes")
    check("no place in the plan yet</h3><p>Odd</p>" in p, True, "a run that nobody has placed is shown, not hidden")


def test_page():
    p = page_of(run("X-20261220T000000Z", bars=[[1, "Eats <i>rock</i>", "passing"]]))
    check(M.leaks(p), [], "the page's own words, script and style pass the public check")
    check(("Pitch <b>." in p, "Pitch &lt;b&gt;." in p, "Eats &lt;i&gt;" in p), (False, True, True), "texts are escaped")
    check(("noindex,nofollow" in p, "@@" in p, "http" in p), (True, False, False), "noindex; no unfilled slot; no outside request")


def test_plus():
    a, b = M.plus(0, 11, ""), M.plus(1, 0, "")
    check((a.show, a.sort < b.sort, a.total, a.cls, b.cls), ("0<b>+11</b>", True, "0,11", "", ""), "a plus never outranks a count")


def test_refresh_refuses():
    """roadmap_failed_build_keeps_the_old_page."""
    good = run("Graffiti-20261220T000000Z", live=True)   # a mod of the real plan, which refresh() reads
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "roadmap.html")
        with open(out, "w") as fh:
            fh.write("old")
        pm = SimpleNamespace(leaks=lambda page: [])
        for why, facts, pm_leaks in [
            ("a leak", {"runs": {good["run"]: good}, "concepts": {}, "unread": []}, []),
            ("an untracked project", {"runs": {good["run"]: good}, "concepts": {}, "unread": []}, [(1, "untracked project")]),
            ("no run read", {"runs": {}, "concepts": {}, "unread": []}, []),
        ]:
            leak = (lambda p: ["money: '$1'"]) if why == "a leak" else (lambda p: [])
            pm_cur = SimpleNamespace(leaks=lambda page, r=pm_leaks: r)
            with patch.object(M.R, "gather", lambda s: facts), patch.object(M, "leaks", leak), patch.dict(sys.modules, {"public_monitors": pm_cur}):
                try:
                    M.refresh(out, d)
                    got = "written"
                except ValueError:
                    got = "refused"
            check((got, open(out).read()), ("refused", "old"), "%s: the old page stays" % why)
        with patch.object(M.R, "gather", lambda s: {"runs": {good["run"]: good}, "concepts": {}, "unread": []}), \
                patch.dict(sys.modules, {"public_monitors": pm}):
            page, say = M.refresh(out, d)
        check(open(out, encoding="utf-8").read() == page, True, "a good build replaces the page")


def test_sort():
    """roadmap_unknown_sorts_last: the page's own compare function, run by node over the four answers."""
    node = shutil.which("node")
    if not node:
        print("UNMEASURED: no node here; the page's sort is not run")
        return
    text = open(os.path.join(HERE, "mod_roadmap.html"), encoding="utf-8").read()
    fn = text[text.index("function val("):text.index("function hit(")]
    js = """var S={sort:"v",dir:"up"},col={v:0,plan:1};%s
var R=[["10",1],["9",2],[undefined,3],["0",4],[undefined,5],["9",6]].map(function(x){return{cells:[{dataset:{v:x[0]}},{dataset:{v:""+x[1]}}]}});
function go(num,dir){S.dir=dir;return R.slice().reverse().sort(cmp(num)).map(function(r){return +r.cells[1].dataset.v})}
console.log(JSON.stringify([go(true,"up"),go(true,"down")]))""" % fn
    p = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=600)   # danger: a loop in the page's script
    check(json.loads(p.stdout or "null"), [[4, 2, 6, 1, 3, 5], [1, 2, 6, 4, 3, 5]],
          "numbers sort as numbers, unknown last both ways, equal values in plan order")


def test_page_script():
    """mod_roadmap.html: typing a space in the search box keeps the space; bars total marks missing '?' with '≥'; a day-old page says it
    is old and a fresh one does not; an address that holds only sort or q opens the table."""
    node = shutil.which("node")
    if not node:
        print("UNMEASURED: no node here; the page's script is not run")
        return
    text = open(os.path.join(HERE, "mod_roadmap.html"), encoding="utf-8").read()
    script = text[text.index("<script>") + len("<script>"):text.index("</script>")]
    js = r"""
var listeners = {};
function mkEl(tag, ds, txt) {
  var cls = new Set(), attrs = {};
  return {
    tagName: tag, dataset: ds || {}, textContent: txt || "", innerHTML: "", value: "", hidden: false,
    children: [], cells: [], style: { setProperty: function(){} }, clientWidth: 1000, scrollWidth: 1000, scrollLeft: 0, scrollTop: 0,
    classList: { toggle: function(c,v){ v ? cls.add(c) : cls.delete(c); }, add: function(c){ cls.add(c); },
                 remove: function(c){ cls.delete(c); }, contains: function(c){ return cls.has(c); } },
    setAttribute: function(k,v){ attrs[k] = String(v); }, removeAttribute: function(k){ delete attrs[k]; },
    addEventListener: function(ev, fn){ (listeners[this._id + ":" + ev] = listeners[this._id + ":" + ev] || []).push(fn); },
    appendChild: function(c){ var i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); this.children.push(c); c.parentNode = this; }, matches: function(){ return false; },
    after: function(){}, remove: function(){}
  };
}
var cols = ["mod","plan","stage","needs","now","bars","failing","untested","open","latest","mean","reviews","seen","version","walks","verdict","sessions","hours","tokens","last","ships","kind"];
var heads = mkEl("tr"); heads.children = cols.map(function(k){ return mkEl("th", {k:k, n:(k==="mod"||k==="kind"||k==="ships"||k==="seen"||k==="version")?"t":"n"}); });
var sum = mkEl("tr"); sum.children = cols.map(function(k){ return mkEl("td", {k:k}); });
function mkRow(i, name, kind, barsTxt, barsT) {
  var r = mkEl("tr", {i: ""+i, s: "building"});
  r.cells = cols.map(function(k){
    if (k === "mod") return mkEl("td", {v: name.toLowerCase()}, name);
    if (k === "plan") return mkEl("td", {v: ""+(i+1)}, ""+(i+1));
    if (k === "kind") return mkEl("td", {v: kind}, kind);
    if (k === "bars") return mkEl("td", barsT ? {t: barsT, v: "0.5"} : {}, barsTxt);
    return mkEl("td", {}, "");
  });
  return r;
}
var body = mkEl("tbody"); body._id = "rows";
body.children = [mkRow(0, "Graffiti Framework", "Mechanic", "5/10", "5,0,0,10"), mkRow(1, "Other Mod", "Biome", "?", "")];
var q = mkEl("input"); q._id = "q";
var box = mkEl("div"); box._id = "box";
var plan = mkEl("div"); plan._id = "plan"; var next = mkEl("details"); next.open = true;
var pt = mkEl("div", {p: "1"}); pt.children = [mkEl("button")]; var big = mkEl("details", {g: "one"});
var tabs = [mkEl("button", {v: "plan"}), mkEl("button", {v: "table"})]; tabs.forEach(function(t, i){ t._id = "tab" + i; });
global.innerWidth = 390;
var els = {d1: {content: {cloneNode: function(){ return mkEl("div"); }}}, plan: plan, next: next, box: box, rows: body, heads: heads, sum: sum, q: q, count: mkEl("span"), more: mkEl("span"), stamp: mkEl("span")};
var chips = [mkEl("button", {c:"active"}), mkEl("button", {c:"later"}), mkEl("button", {c:"all"})];
global.document = {
  getElementById: function(id){ return els[id]; },
  querySelectorAll: function(q){ return q === ".big" ? [big] : q === ".pt" ? [pt] : q === ".tabs button" ? tabs : chips; },
  documentElement: { dataset: { gen: "" + Math.floor(Date.now()/1000 - +(process.argv[2] || 0)) } },
  hidden: false, activeElement: null,
  addEventListener: function(){}, createElement: function(t){ return mkEl(t); }
};
global.location = { hash: "", pathname: "/roadmap.html", search: "", reload: function(){} };
global.history = { replaceState: function(a,b,u){ global.location.hash = u.indexOf("#") >= 0 ? u.slice(u.indexOf("#")) : ""; } };
global.sessionStorage = { getItem: function(){ return null; }, setItem: function(){}, removeItem: function(){} };
var winL = {}; global.addEventListener = function(e, f){ winL[e] = f; };
global.setInterval = function(){};
eval(process.argv[1]);
var first = [plan.hidden, box.hidden, next.open, location.hash];
listeners["tab1:click"][0].call(tabs[1]);
var second = [plan.hidden, box.hidden, location.hash];
global.location.hash = "#show=later&open=1"; winL.hashchange();
var old = [plan.hidden, box.hidden, location.hash];
global.location.hash = "#big=one"; winL.hashchange();
var bigs = [plan.hidden, big.open, location.hash];
var alone = ["#sort=mod", "#q=other"].map(function(h){
  global.location.hash = ""; winL.hashchange();
  global.location.hash = h; winL.hashchange();
  return [plan.hidden, box.hidden];
});
var stale = [els.stamp.classList.contains("old"), els.stamp.textContent.indexOf("not being refreshed") >= 0];
global.location.hash = ""; winL.hashchange();
var barsBefore = sum.children[cols.indexOf("bars")].innerHTML;
q.value = "Graffiti ";
listeners["q:input"].forEach(function(fn){ fn.call(q); });
var afterSpace = q.value;
q.value = afterSpace + "F";
listeners["q:input"].forEach(function(fn){ fn.call(q); });
var shown = body.children.filter(function(r){ return !r.hidden; }).map(function(r){ return r.cells[0].textContent; });
console.log(JSON.stringify({afterSpace: afterSpace, shown: shown, barsHasFloor: barsBefore.indexOf("≥") >= 0, first: first, second: second, old: old, bigs: bigs, found: plan.hidden, alone: alone, stale: stale}));
"""
    def load(age_s):
        p = subprocess.run([node, "-e", js, script, str(age_s)], capture_output=True, text=True, timeout=600)
        if p.returncode:
            print(p.stderr[-600:])
        return json.loads(p.stdout or "null")

    res, day_old = load(0), load(86400)
    check(((res or {}).pop("stale", None), (day_old or {}).get("stale")), ([False, False], [True, True]),
          "a day-old page says that it is not being refreshed, and a fresh one does not")
    check((res or {}).pop("alone", None), [[True, False], [True, False]],
          "an address from before that holds only sort, or only q, opens the table")
    view = {k: (res or {}).pop(k, None) for k in ("first", "second", "old", "bigs", "found")}
    check(view, {"first": [False, True, False, ""], "second": [True, False, "#view=table"],
                 "old": [True, False, "#view=table&show=later&open=1"], "bigs": [False, True, "#big=one"], "found": True},
          "the page opens on the big mods; one click shows the table; an address from before still opens its row in the table; "
          "a search goes to the table")
    check(res, {"afterSpace": "Graffiti ", "shown": ["Graffiti Framework"], "barsHasFloor": True},
          "search input keeps trailing space for multi-word names, and bars total shows '≥' when a mod has '?'")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    sys.exit(1 if FAILS else 0)
