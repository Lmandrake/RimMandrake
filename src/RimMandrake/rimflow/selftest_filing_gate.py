#!/usr/bin/env python3
"""Selftest of filing_gate.py (RIMMANDRAKE_REFUSE_FILING_WITHOUT_EVIDENCE_WHY_NOT_FIX_IT_NOW). Each promise of
design/specs/2026-11-24-filing-gate/boundary.md has a test of its name. Offline: the gate is a pure function, and the
doors are driven through cli.py on a scratch ledger, a scratch state folder and a scratch git repository.

    python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/rimflow/selftest_filing_gate.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from functools import partial
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import filing_gate as FG  # noqa: E402
import time_budget  # noqa: E402

FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest_filing_gate.")
CLI = os.path.join(HERE, "cli.py")
HOOK = os.path.join(REPO, ".claude", "hooks", "filing_refusal_before_stop.py")
UNIT = "rm-detached-bench-some-run-1"
LIVE = {"rm-detached-bench-other-run-2"}


def check(what, ok, got=None):
    print("  %s  %s" % ("PASS" if ok else "FAIL", what) + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def gate(kind="bug", unit=UNIT, owner=False, program="", not_now=None, live=LIVE, mods=("FlowWorks",), own_mod=None):
    return FG.decide(kind=kind, unit=unit, owner=owner, program=program, not_now=not_now, live_units=live,
                     mod_exists=lambda m: m in mods, own_mod=own_mod)


def t_a_helper_work_ticket_with_no_evidence_is_refused():
    for kind in ("bug", "task", None):
        d = gate(kind=kind)
        check("kind %s, no flag: refused" % kind, not d.ok and FG.FIXER in d.text, d)
    check("an empty flag is no evidence", not gate(not_now="  ").ok)


def no_menu(text):
    """The refusal prints no list of classes: at most one class name stands in it."""
    return sum(1 for c in FG.CLASSES if c in text) <= 1


def t_the_refusal_is_a_path_to_pass():
    d = gate()
    check("names the flag and the form", "--not-now" in d.text and "<class>: <evidence>" in d.text, d.text)
    check("no menu of classes", no_menu(d.text), d.text)
    check("leads with the fixer's words, test first", d.text.splitlines()[1] == FG.FIXER and "test first" in FG.FIXER,
          d.text)
    check("says what a valid set-down shows, with an example", "valid set-down" in d.text and "example" in d.text.lower(),
          d.text)
    d = gate(not_now="independent: x")
    check("a set-down of one class gets that class's requirement and no other", "independent" in d.text and
          no_menu(d.text) and FG.REQUIREMENTS["independent"] in d.text, d.text)
    src = open(os.path.join(HERE, "filing_gate.py"), encoding="utf-8").read()
    check("refusal() is the one home of the wording", src.count("FIXER") >= 2 and src.count("def refusal(") == 1)


def t_evidence_of_a_known_class_files_the_ticket():
    d = gate(not_now="no-tool: the bridge DLL cannot be replaced while a game runs")
    check("filed", d.ok, d)
    check("class and evidence recorded", d.record == {"class": "no-tool",
          "evidence": "the bridge DLL cannot be replaced while a game runs"}, d.record)
    check("the class name again is not evidence", not gate(not_now="no-tool: no-tool no tool").ok)
    check("short evidence is refused", not gate(not_now="fix-unknown: busy").ok)
    check("a class with no colon is refused", not gate(not_now="no-tool the bridge cannot be replaced").ok)


def t_an_unknown_class_is_refused():
    for bad in ("large: the work has four parts and a live proof", "my work would not finish: three more parts",
                "later: the next run can do this part better"):
        d = gate(not_now=bad)
        check("refused, no menu: %s" % bad.split(":")[0], not d.ok and no_menu(d.text), d)


def t_files_held_names_a_live_run():
    check("a live unit passes", gate(not_now="files-held: rm-detached-bench-other-run-2 edits cli.py").ok)
    d = gate(not_now="files-held: rm-detached-bench-dead-run-9 edits cli.py")
    check("a unit that is not live is refused", not d.ok and "live" in d.text, d)
    check("no unit named is refused", not gate(not_now="files-held: somebody else has the files").ok)
    check("its own unit is not another run", not gate(not_now="files-held: %s edits cli.py" % UNIT, live=LIVE | {UNIT}).ok)


def t_a_live_role_run_is_a_live_run():
    st = {"roles": {"Designer": {"runs": [{"unit": "rm-role-designer-1795748853", "state": "running"},
                                          {"unit": "rm-role-designer-1795291426", "state": "done"}]},
                    "Operations": {"runs": []}}}
    lr = getattr(FG, "live_role_units", lambda st: set())
    got = lr(st)
    check("a running role run is live, a done one is not", got == {"rm-role-designer-1795748853"}, got)
    check("a state that cannot be read adds no role run", lr(None) == set() and lr({"roles": "torn"}) == set(), "")
    live = FG.facts(REPO, None, roles_state=lambda: st)[0] if "roles_state" in FG.facts.__code__.co_varnames else set()
    check("facts carries the live role run with the detached ones", "rm-role-designer-1795748853" in (live or set()), live)


def t_other_mod_names_a_mod_folder():
    check("a mod folder passes", gate(not_now="other-mod: FlowWorks, the pit cover scene").ok)
    # 2026-11-25, ExplosiveKnockback visit 2: Armoury (src/RimStarWars/Armoury) was refused as "no mod folder"; every tier counts
    mod_exists = FG.facts(REPO)[1]
    check("a RimStarWars mod folder exists for the door", mod_exists("Armoury"))
    check("a RimMandrake mod folder still exists for the door", mod_exists("FlowWorks"))
    check("a word that is no folder does not", not mod_exists("NoSuchModAnywhere"))
    import set_down_calibration as SC
    case = {"unit": UNIT, "kind": "bug", "class": "other-mod", "evidence": "Armoury, the pit cover scene"}
    with patch.object(FG, "own_mod_of", return_value=FG.own_mod_of(
            UNIT, read_record=lambda _: {"env": {"RM_CONTROL_MOD": "ExplosiveKnockback"}})):
        got = SC.program_of(case)
    check("calibration passes an other-mod set-down that names Armoury", got == "pass", got)
    d = gate(not_now="other-mod: NoSuchMod, its walk scene needs work")
    check("an unknown mod is refused", not d.ok and "mod" in d.text, d)


def t_other_mod_refuses_the_mod_of_the_run():
    # 2026-11-25: Explosive Knockback's visit-1 driver filed the rename of 12 of its own defNames as other-mod
    mods = ("FlowWorks", "ExplosiveKnockback")
    d = gate(not_now="other-mod: ExplosiveKnockback, rename the 12 scar defNames", mods=mods, own_mod="ExplosiveKnockback")
    check("its own mod is refused", not d.ok, d)
    check("the refusal says fix it in this sitting, red test first, and names fix-unknown",
          "in this sitting" in d.text and "red test first" in d.text and "fix-unknown" in d.text
          and "what you tried" in d.text, d.text)
    check("letter case does not hide its own mod", not gate(not_now="other-mod: ExplosiveKnockback, rename the defs",
                                                            mods=mods, own_mod="explosiveknockback").ok)
    d = gate(not_now="other-mod: FlowWorks, the pit cover scene", mods=mods, own_mod="ExplosiveKnockback")
    check("another mod passes, and is the one recorded", d.ok and d.record.get("checked") == "mod: FlowWorks", d)
    d = gate(not_now="other-mod: ExplosiveKnockback needs FlowWorks to expose its lane", mods=mods,
             own_mod="ExplosiveKnockback")
    check("its own mod named beside another passes, the other recorded", d.ok and d.record.get("checked") == "mod: FlowWorks", d)
    recs = {"u-own": {"env": {"RM_CONTROL_MOD": "ExplosiveKnockback"}}, "u-none": {"env": {"RM_CONTROL_MOD": "none"}},
            "u-bare": {"env": {}}}
    a = FG.own_mod_of("u-own", read_record=recs.get)
    check("the run's mod is its launch record's RM_CONTROL_MOD", a.kind == "value" and a.value == "ExplosiveKnockback", a)
    for u in ("u-none", "u-bare"):
        a = FG.own_mod_of(u, read_record=recs.get)
        check("%s: looked, no mod" % u, a.kind == "empty" and FG.own_mod_read(a)[0] is None, a)
    a = FG.own_mod_of("u-missing", read_record=recs.get)
    check("no record: could not look, never empty", a.kind == "could_not_look" and "could not look" in FG.own_mod_read(a)[1], a)

    def boom(unit):
        raise OSError("no record dir")
    a = FG.own_mod_of("u-own", read_record=boom)
    check("a record that cannot be read: could not look", a.kind == "could_not_look" and "no record dir" in a.cause, a)
    dd = FG.at_door("file", "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "t", "bug", unit=UNIT, owner=False, program="",
                    not_now="other-mod: ExplosiveKnockback, rename the 12 scar defNames", did_it=None, not_worth_it=None,
                    state_dir=scratch("own_mod_answer"), facts_fn=lambda: (LIVE, lambda m: m in mods,
                                                                           FG.own_mod_of("u-own", read_record=recs.get)),
                    look_sha=lambda s: {}, now="2026-11-24T00:00:00Z")
    check("the door reads the answer facts gives: its own mod refused", not dd.go and dd.rc == 6, dd)


def t_a_run_mod_that_cannot_be_read_is_not_a_refusal():
    d = gate(not_now="other-mod: FlowWorks, the pit cover scene", own_mod=None)
    check("filed", d.ok, d)
    check("the record notes the run's mod could not be read", "could not look" in (d.record or {}).get("own_mod", ""),
          d.record)
    st = scratch("own_mod_unread")
    dd = FG.at_door("file", "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "t", "bug", unit=UNIT, owner=False, program="",
                    not_now="other-mod: FlowWorks, the pit cover scene", did_it=None, not_worth_it=None, state_dir=st,
                    facts_fn=lambda: (LIVE, lambda m: m == "FlowWorks", None), look_sha=lambda s: {},
                    now="2026-11-24T00:00:00Z")
    check("the door files it and prints a note", dd.go and "could not read" in dd.err and "mod" in dd.err, dd)
    dd = FG.at_door("file", "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "t", "bug", unit=UNIT, owner=False, program="",
                    not_now="other-mod: FlowWorks, the pit cover scene", did_it=None, not_worth_it=None, state_dir=st,
                    facts_fn=lambda: (LIVE, lambda m: m in ("FlowWorks", "ExplosiveKnockback"), "FlowWorks"),
                    look_sha=lambda s: {}, now="2026-11-24T00:00:00Z")
    check("the door refuses its own mod, read through facts", not dd.go and dd.rc == 6, dd)


def t_could_not_look_is_not_a_refusal():
    d = gate(not_now="files-held: rm-detached-bench-other-run-2 edits cli.py", live=None)
    check("filed", d.ok, d)
    check("the record says could not look", "could not look" in (d.record or {}).get("checked", ""), d.record)


def t_the_owner_and_the_conductor_are_never_refused():
    check("the owner's authority", gate(owner=True).ok)
    check("a window (no unit)", gate(unit="").ok and gate(unit=None).ok)
    check("neither records a class", gate(owner=True).record is None and gate(unit="").record is None)


def t_only_a_reminder_kind_passes_with_no_flag():
    for kind in FG.REMINDER_KINDS + ("Owed", " notice "):
        check("kind %r passes" % kind, gate(kind=kind).ok)
    for kind in ("bug", "task", None, "", "fix", "defect", "build", "problem", "Bug", "polish"):   # kinds of the ledger
        check("kind %r is work: refused" % kind, not gate(kind=kind).ok)
    check("the list is what passes", FG.REMINDER_KINDS == ("owed", "design", "notice", "alarm"), FG.REMINDER_KINDS)


def t_a_program_is_never_refused():
    d = gate(program="detached_helper.file_remainder")
    check("filed, and the name recorded", d.ok and d.record == {"program": "detached_helper.file_remainder"}, d)


def t_each_promise_of_the_page_has_its_test():
    page = open(os.path.join(REPO, "design/specs/2026-11-24-filing-gate/boundary.md"), encoding="utf-8").read()
    names = re.findall(r"^- \*\*([a-z0-9-]+)\.\*\*", page.split("## PROMISES")[1].split("## LIMITS")[0], re.M)
    check("the page has promises", len(names) >= 9, names)
    for n in names:
        check("test of %s" % n, ("t_" + n.replace("-", "_")) in globals())
    tests = [k for k in globals() if k.startswith("t_") and k != "t_each_promise_of_the_page_has_its_test"]
    run = set(re.findall(r"^        (t_\w+),$", open(__file__, encoding="utf-8").read(), re.M))
    check("main runs each test (%d of %d)" % (len(run & set(tests)), len(tests)), set(tests) <= run, set(tests) - run)
    orphans = [k for k in tests if k[2:].replace("_", "-") not in names]
    check("each test is of a promise of the page (%d tests, %d promises)" % (len(tests), len(names)), not orphans, orphans)


def _body(src, head):
    body = src[src.index(head) + (1 if head.startswith("\n") else 0):]
    return body[:body.index("\ndef ", 10)]


def t_the_door_calls_the_gate_before_it_writes():
    src = open(CLI, encoding="utf-8").read()
    for head in ("def _file(args, seat, w, pf, evs=()):", "def cmd_spawn(args, seat):", "def cmd_file_set(args, seat):"):
        body = _body(src, head)
        # the event is written by `_emit(ev` (file, spawn) or by `_write_one(ev` (file-set writes its whole set after the check)
        at, emit = body.find("_filing_door("), min([i for i in (body.find("_emit(ev"), body.find("_write_one(ev")) if i >= 0] or [-1])
        check("%s calls the gate before the event is written (%d < %d)" % (head[4:].split("(")[0], at, emit),
              0 <= at < emit, None)
        check("%s resolves a refusal after it writes" % head[4:].split("(")[0],
              emit < body.rfind("_filed_through_door(") , None)   # the last call; an existing id resolves earlier
    flags = _body(src, "def _filing_flags(s):")
    check("the three ways are on the parser", all(f in flags for f in ('"--not-now"', '"--did-it"', '"--not-worth-it"')))
    check("both doors take them", src.count("    _filing_flags(s)") == 2, src.count("    _filing_flags(s)"))


# ---- the record, the three ways ------------------------------------------------------------------------------------

def door(state, iid="RIMMANDRAKE_SOME_WORK_LEFT_HERE", kind="bug", unit=UNIT, owner=False, program="", not_now=None,
         did_it=None, not_worth_it=None, look=None, door_="file"):
    return FG.at_door(door_, iid, "some work left here", kind, unit=unit, owner=owner, program=program,
                      not_now=not_now, did_it=did_it, not_worth_it=not_worth_it, state_dir=state,
                      facts_fn=lambda: (LIVE, lambda m: m == "FlowWorks"),
                      look_sha=lambda sha: look or {"looked": True, "exists": True, "published": True,
                                                    "ledger_only": False, "sha": sha + "0" * (40 - len(sha))},
                      now="2026-11-24T00:00:00Z")


def scratch(name):
    d = os.path.join(TMP, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    return d


def lines_of(state, unit=UNIT):
    try:
        with open(FG.refusals_path(unit, state), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except OSError:
        return []


def t_every_refusal_is_recorded():
    st = scratch("rec")
    d = door(st)
    rows = lines_of(st)
    check("refused, exit 6", not d.go and d.rc == 6, d)
    check("one line in <state>/filing_refusals/<unit>.jsonl", len(rows) == 1 and
          FG.refusals_path(UNIT, st) == os.path.join(st, "filing_refusals", UNIT + ".jsonl"), rows)
    want = {"at", "unit", "id", "title", "kind", "why"}
    check("the line holds at, unit, id, title, kind, why", rows and want <= set(rows[0]) and rows[0]["id"] ==
          "RIMMANDRAKE_SOME_WORK_LEFT_HERE" and rows[0]["unit"] == UNIT and rows[0]["why"], rows)
    check("the refusal text says it is recorded and the three ways", "recorded" in d.text and "--did-it" in d.text
          and "--not-worth-it" in d.text, d.text)
    check("a pass is not recorded", door(scratch("rec2"), kind="owed").go and lines_of(os.path.join(TMP, "rec2")) == [])


def t_a_record_that_cannot_be_written_never_changes_the_refusal():
    st = os.path.join(scratch("norec"), "a_file")
    open(st, "w").close()                      # the state folder is a file: no record can be written under it
    d = door(st)
    check("still refused, exit 6", not d.go and d.rc == 6, d)
    check("one stderr line says the record failed", d.err.startswith("filing_gate: the record could not be written")
          and "\n" not in d.err, d.err)
    ok = door(st, not_now="no-tool: the bridge DLL cannot be replaced while a game runs")
    check("a filing that passes still passes", ok.go, ok)


def t_filing_with_evidence_resolves_a_refusal():
    st = scratch("filed")
    door(st)
    check("one unresolved", [r["id"] for r in FG.unresolved(UNIT, st)] == ["RIMMANDRAKE_SOME_WORK_LEFT_HERE"])
    d = door(st, not_now="no-tool: the bridge DLL cannot be replaced while a game runs")
    check("filed", d.go, d)
    FG.after_filed(UNIT, st, "RIMMANDRAKE_SOME_WORK_LEFT_HERE", d.record)
    check("resolved: none left", FG.unresolved(UNIT, st) == [], FG.unresolved(UNIT, st))
    check("the resolution line says filed", lines_of(st)[-1].get("resolved") == "filed", lines_of(st))
    check("a filing with no refusal writes no line", FG.after_filed(UNIT, st, "RIMMANDRAKE_OTHER", None) == ""
          and len(lines_of(st)) == 2, lines_of(st))


def t_did_it_files_nothing_and_records_the_sha():
    st = scratch("did")
    door(st)
    d = door(st, did_it="abc1234")
    check("nothing filed, exit 0", not d.go and d.rc == 0, d)
    check("says it", d.text.startswith("nothing filed: RIMMANDRAKE_SOME_WORK_LEFT_HERE was done in this run at abc1234"),
          d.text)
    row = lines_of(st)[-1]
    check("records did with the sha", row.get("resolved") == "did" and row.get("sha", "").startswith("abc1234"), row)
    check("resolved", FG.unresolved(UNIT, st) == [])
    for look, word in (({"looked": True, "exists": False}, "does not exist"),
                       ({"looked": True, "exists": True, "published": False}, "not on origin/main"),
                       ({"looked": True, "exists": True, "published": True, "ledger_only": True}, "ledger")):
        r = door(scratch("did2"), did_it="abc1234", look=look)
        check("a sha that %s is refused, exit 6, nothing recorded" % word, not r.go and r.rc == 6 and word in r.text
              and lines_of(os.path.join(TMP, "did2")) == [], r)


def t_a_sha_git_cannot_read_is_accepted_and_says_so():
    st = scratch("blind")
    d = door(st, did_it="abc1234", look={"looked": False, "why": "no git repository at /x"})
    check("accepted, exit 0", not d.go and d.rc == 0 and "could not look" in d.text, d)
    check("the record says could not look", "could not look" in lines_of(st)[-1].get("checked", ""), lines_of(st))


def t_not_worth_it_files_nothing_and_records_why():
    st = scratch("drop")
    door(st)
    short = door(st, not_worth_it="meh, no")
    check("a why under 12 characters is refused, exit 6", not short.go and short.rc == 6, short)
    d = door(st, not_worth_it="a cosmetic typo in a log line nobody reads")
    check("nothing filed, exit 0, one line", not d.go and d.rc == 0 and "\n" not in d.text and "nothing filed" in d.text, d)
    row = lines_of(st)[-1]
    check("records dropped with the why", row.get("resolved") == "dropped" and "typo" in row.get("why", ""), row)
    check("resolved", FG.unresolved(UNIT, st) == [])


def t_one_way_at_a_time():
    from itertools import combinations
    ways = dict(not_now="no-tool: the bridge DLL cannot be replaced while a game runs", did_it="abc1234",
                not_worth_it="a cosmetic typo in a log line nobody reads")
    for a, b in combinations(ways, 2):
        st = scratch(a + "_" + b)
        d = door(st, **{a: ways[a], b: ways[b]})
        check("%s and %s: exit 2, nothing filed or recorded" % (a, b),
              not d.go and d.rc == 2 and lines_of(st) == [], d)


def t_unresolved_says_could_not_look():
    st = scratch("look")
    check("no file: no refusal", FG.unresolved(UNIT, st) == [])
    door(st)
    with open(FG.refusals_path(UNIT, st), "a") as f:
        f.write("{not json\n")
    check("a bad line: None, never empty", FG.unresolved(UNIT, st) is None)
    check("the run-end line says could not look", FG.run_end_lines(UNIT, st)[0].startswith(
        "filing refusals: could not look ("), FG.run_end_lines(UNIT, st))
    st2 = scratch("look2")
    os.makedirs(FG.refusals_path(UNIT, st2))          # a folder where the file should be: cannot be read
    check("an unreadable file: None", FG.unresolved(UNIT, st2) is None)


def t_the_run_end_names_each_unresolved_refusal():
    st = scratch("end")
    door(st)
    door(st, iid="RIMMANDRAKE_SECOND_WORK_LEFT_HERE")
    door(st, iid="RIMMANDRAKE_SECOND_WORK_LEFT_HERE", not_worth_it="a cosmetic typo in a log line nobody reads")
    check("one line per refusal not resolved", FG.run_end_lines(UNIT, st) ==
          ["REFUSED FILING NOT RESOLVED: RIMMANDRAKE_SOME_WORK_LEFT_HERE: some work left here"],
          FG.run_end_lines(UNIT, st))
    os.environ["RM_DISPATCHER_STATE"] = st
    try:
        import detached_helper as DH
        check("detached_helper reads the same lines", DH.filing_refusal_lines(UNIT) == FG.run_end_lines(UNIT, st))
    finally:
        os.environ.pop("RM_DISPATCHER_STATE", None)
    src = open(os.path.join(HERE, "detached_helper.py"), encoding="utf-8").read()
    fin = _body(src, "\ndef finish(unit,")
    check("finish takes the lines into its steps and its wake", "filing_refusal_lines(unit)" in fin and
          "steps.extend(refused)" in fin and "wake_conductor(unit, st, rec[\"out\"], item, seat, waker, said)" in fin
          and "wake_skip(rec, said)" in fin, None)


def t_the_stop_hook_keeps_the_run_until_each_refusal_is_resolved():
    st, blocks = scratch("hook"), scratch("hookblocks")
    door(st)
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith("RM_"))
    env.update(RM_ROLE_UNIT=UNIT, RM_DISPATCHER_STATE=st, RM_STOP_BLOCKS_DIR=blocks)
    r = subprocess.run([sys.executable, HOOK], input="{}", capture_output=True, text=True, env=env, timeout=time_budget.CALL_S)
    out = json.loads(r.stdout or "{}")
    check("blocks, exit 0, names the id and the three ways", r.returncode == 0 and out.get("decision") == "block" and
          "RIMMANDRAKE_SOME_WORK_LEFT_HERE" in out.get("reason", "") and all(
              w in out.get("reason", "") for w in ("--did-it", "--not-now", "--not-worth-it")), (r.returncode, r.stdout))
    door(st, did_it="abc1234")
    r = subprocess.run([sys.executable, HOOK], input="{}", capture_output=True, text=True, env=env, timeout=time_budget.CALL_S)
    check("resolved: silent", r.returncode == 0 and not r.stdout.strip(), r.stdout)


# ---- the doors, driven through cli.py ------------------------------------------------------------------------------

def cli_env(name, unit=UNIT, **over):
    d = os.path.join(TMP, "cli-" + name)
    e = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID",
         "RM_ROLE_UNIT", "RM_FILING_PROGRAM", "RM_DETACHED_UNIT", "RM_DISPATCHER_STATE") and not k.startswith("GIT_")}
    e.update(RIMFLOW_LEDGER=os.path.join(d, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(d, "items"),
             RIMFLOW_PROBE="no-reading", RIMFLOW_SCHEDULE=os.path.join(TMP, "no_schedule.json"), RIMFLOW_DRIVER_LOCK="",
             RIMFLOW_BRIDGE_LOCK=os.path.join(TMP, "bridge.lock"), RM_DISPATCHER_STATE=os.path.join(d, "state"),
             RIMFLOW_SEAT="BENCH")
    if unit:
        e["RM_ROLE_UNIT"] = unit
    e.update(over)
    return e, d


def fresh_cli(name):
    d = os.path.join(TMP, "cli-" + name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "items"))


def cli(env, *args):
    assert env["RIMFLOW_LEDGER"].startswith(TMP + os.sep) and env["RM_DISPATCHER_STATE"].startswith(TMP + os.sep)
    r = subprocess.run([sys.executable, CLI] + list(args), capture_output=True, text=True, env=env, cwd=REPO,
                       timeout=time_budget.RIMFLOW_S, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def events(env, iid):
    out = []
    led = env["RIMFLOW_LEDGER"]
    for path in [led] + [os.path.join(os.path.dirname(led), "events", n) for n in
                         (os.listdir(os.path.join(os.path.dirname(led), "events"))
                          if os.path.isdir(os.path.join(os.path.dirname(led), "events")) else ())]:
        if os.path.isfile(path):
            out += [e for e in (json.loads(x) for x in open(path, encoding="utf-8") if x.strip())
                    if iid in (e.get("id"), e.get("name"))]
    return out


ID = "RIMMANDRAKE_PROBE_FILING_GATE_DOOR_LEAVES_NO_EVENT"


def t_the_file_door_refuses_records_and_writes_nothing():
    fresh_cli("file")
    env, d = cli_env("file")
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe")
    check("cli file: refused, exit 6", rc == 6 and "REFUSED" in out, (rc, out[-600:]))
    check("no ledger event", events(env, ID) == [], events(env, ID))
    check("the refusal is recorded", [r["id"] for r in FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"])] == [ID])
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe", "--not-now",
                  "no-tool: the bridge DLL cannot be replaced while a game runs")
    ev = events(env, ID)
    check("with evidence: filed, the class on the event", rc == 0 and len(ev) == 1 and
          ev[0].get("not_now", {}).get("class") == "no-tool", (rc, out[-600:], ev))
    check("and the refusal is resolved as filed", FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]) == [])
    rc, out = cli(env, "file", ID + "_TWO", "--for", "CONDUCTOR", "--title", "probe", "--not-worth-it",
                  "a cosmetic typo in a log line nobody reads")
    check("cli file --not-worth-it: exit 0, nothing filed", rc == 0 and "nothing filed" in out and
          events(env, ID + "_TWO") == [], (rc, out[-400:]))


def t_a_refusal_on_an_id_already_filed_resolves_with_evidence():
    # 2026-11-28 (run of RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS): the item was filed with evidence,
    # then a second try of the same id was refused and recorded; every later `file` of that id died at the name gate
    # ("already exists") before the door's resolution was written, so the Stop hook held the run on a refusal no act
    # could resolve
    fresh_cli("refiled")
    env, d = cli_env("refiled")
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe", "--not-now",
                  "no-tool: the bridge DLL cannot be replaced while a game runs")
    check("filed with evidence", rc == 0 and len(events(env, ID)) == 1, (rc, out[-400:]))
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe")
    check("a second try with no evidence: refused and recorded", rc == 6 and
          [r["id"] for r in FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"])] == [ID], (rc, out[-400:]))
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe", "--not-now",
                  "no-tool: the bridge DLL cannot be replaced while a game runs")
    check("again with evidence: the id exists, so nothing new is filed", rc != 0 and "already exists" in out and
          len(events(env, ID)) == 1, (rc, out[-400:], events(env, ID)))
    check("and the refusal of the filed id is resolved", FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]) == [],
          FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]))
    rc, out = cli(env, "file", ID + "_NEW", "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe")
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe", "--not-now",
                  "no-tool: the bridge DLL cannot be replaced while a game runs")
    check("an existing id never resolves the refusal of another id",
          [r["id"] for r in FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"])] == [ID + "_NEW"],
          FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]))


def t_per_ruling_alone_is_not_the_owner():
    fresh_cli("ruling")
    win, _ = cli_env("ruling", unit="")
    rc, out = cli(win, "file", "RIMMANDRAKE_SOME_RULING_TO_CITE_HERE", "--for", "CONDUCTOR", "--title", "a ruling")
    check("a window files with no flag", rc == 0, (rc, out[-400:]))
    env, _ = cli_env("ruling")
    rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--title", "probe", "--per-ruling",
                  "RIMMANDRAKE_SOME_RULING_TO_CITE_HERE")
    check("a helper with --per-ruling alone: refused, exit 6", rc == 6 and "REFUSED" in out and events(env, ID) == [],
          (rc, out[-600:]))
    src = _body(open(CLI, encoding="utf-8").read(), "def _filing_owner():")
    check("the owner is his words or his card", "OWNER_SAID" in src and "BY_CARD" in src and
          "PER_RULING" not in src.split('"""')[-1], src)


def t_the_spawn_door_has_the_same_gate():
    fresh_cli("spawn")
    win, _ = cli_env("spawn", unit="")
    cli(win, "file", "RIMMANDRAKE_SOME_CAUSE_TO_SPAWN_FROM", "--for", "CONDUCTOR", "--title", "a cause")
    env, _ = cli_env("spawn")
    rc, out = cli(env, "spawn", "--from", "RIMMANDRAKE_SOME_CAUSE_TO_SPAWN_FROM", "--for", "CONDUCTOR", "--name", ID)
    rows = FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]) or []
    check("cli spawn: refused, exit 6, no event", rc == 6 and events(env, ID) == [], (rc, out[-600:]))
    check("recorded, door spawn", [(r["id"], r.get("door")) for r in rows] == [(ID, "spawn")], rows)
    rc, out = cli(env, "spawn", "--from", "RIMMANDRAKE_SOME_CAUSE_TO_SPAWN_FROM", "--for", "CONDUCTOR", "--name", ID,
                  "--not-now", THREE_THEORIES)
    check("with evidence: spawned, resolved", rc == 0 and len(events(env, ID)) == 1 and
          FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"]) == [], (rc, out[-600:]))
    rc, out = cli(env, "spawn", "--from", "RIMMANDRAKE_SOME_CAUSE_TO_SPAWN_FROM", "--for", "CONDUCTOR", "--name",
                  ID + "_TWO", "--kind", "alarm")
    check("a reminder kind spawns with no flag", rc == 0, (rc, out[-400:]))


def git(repo, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"] + list(a),
                          cwd=repo, capture_output=True, text=True, timeout=time_budget.CALL_S).stdout.strip()


def t_did_it_reads_git_at_the_door():
    repo = scratch("repo")
    git(repo, "init", "-q")
    for rel in ("src/x.py", "infrastructure/state/ledger/events/X.jsonl"):
        os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
        open(os.path.join(repo, rel), "w").write("x\n")
        git(repo, "add", rel)
        git(repo, "commit", "-q", "-m", rel)
    work, ledger = git(repo, "rev-parse", "HEAD~1"), git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", ledger)
    open(os.path.join(repo, "src/x.py"), "w").write("y\n")
    git(repo, "commit", "-q", "-am", "local")
    local = git(repo, "rev-parse", "HEAD")
    fresh_cli("did")
    env, _ = cli_env("did", RIMFLOW_GIT_CWD=repo)
    for sha, rc_want, word in ((work[:10], 0, "was done in this run at " + work), (ledger[:10], 6, "ledger"),
                               (local[:10], 6, "origin/main"), ("0123456789abcdef", 6, "does not exist")):
        rc, out = cli(env, "file", ID, "--for", "CONDUCTOR", "--title", "probe", "--did-it", sha)
        check("--did-it %s: exit %d, says %r" % (sha, rc_want, word), rc == rc_want and word in out, (rc, out[-500:]))
    check("nothing filed", events(env, ID) == [])
    env2, _ = cli_env("did", RIMFLOW_GIT_CWD=scratch("nogit"))
    rc, out = cli(env2, "file", ID, "--for", "CONDUCTOR", "--title", "probe", "--did-it", work[:10])
    check("no git here: accepted, says could not look", rc == 0 and "could not look" in out, (rc, out[-500:]))


def t_each_program_that_files_names_itself():
    sites = {"src/RimMandrake/rimflow/detached_helper.py": 'RM_FILING_PROGRAM="detached_helper.file_remainder"',
             "src/RimMandrake/Utils/follow_through.py": 'RM_FILING_PROGRAM="follow_through._cli"',
             "src/RimMandrake/Utils/art_eval/auto_judge.py": 'RM_FILING_PROGRAM="auto_judge.file_item"',
             "src/RimMandrake/rimflow/dispatcher.py": 'RM_FILING_PROGRAM="dispatcher.ledger_structural"',
             "src/RimMandrake/Utils/testq/ingest.py": "RM_FILING_PROGRAM=filing_program()"}
    for path, needle in sites.items():
        check("%s names itself" % path, needle in open(os.path.join(REPO, path), encoding="utf-8").read())
    # every program that files through ingest.rimflow (ops_watch, deadman_check, maturation_dispatch, steward,
    # testq ingest) is named by its own module and function in the env of its own cli call
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "testq"))
    import ingest
    seen = {}

    class Run:
        returncode, stdout, stderr = 0, "", ""

    def fake(argv, env=None, **kw):
        seen["env"] = env
        return Run()
    real, ingest.own_cgroup.run = ingest.own_cgroup.run, fake
    try:
        def real_filer():
            return ingest.rimflow("spawn", "--from", "X")
        real_filer()
        check("ingest.rimflow names its caller", (seen.get("env") or {}).get("RM_FILING_PROGRAM") ==
              "selftest_filing_gate.real_filer", (seen.get("env") or {}).get("RM_FILING_PROGRAM"))
        check("the agent's own shell is not touched", "RM_FILING_PROGRAM" not in os.environ or
              os.environ.get("RM_FILING_PROGRAM") == seen["env"]["RM_FILING_PROGRAM"] is None)
    finally:
        ingest.own_cgroup.run = real


def t_a_test_with_the_real_state_files_as_no_run():
    real = "/mnt/d/ClaudeWork/rimmandrake/dispatcher"
    check("a test on the real state: no unit", FG.filing_unit(UNIT, real, True, real) == "")
    check("a test with its own state: its unit", FG.filing_unit(UNIT, os.path.join(TMP, "s"), True, real) == UNIT)
    check("a run that is no test: its unit", FG.filing_unit(UNIT, real, False, real) == UNIT)


PROBE_TEST = r'''import os, subprocess, sys
env = dict(os.environ)
if len(sys.argv) > 2:
    env["RM_ROLE_UNIT"] = sys.argv[2]          # the test names a unit of its own for the filing
r = subprocess.run([sys.executable, %(cli)r, "file", sys.argv[1], "--for", "CONDUCTOR", "--kind", "task",
                    "--title", "probe"], env=env, capture_output=True, text=True, timeout=%(budget)d, stdin=subprocess.DEVNULL)
sys.stdout.write(r.stdout + r.stderr)
sys.exit(r.returncode)
'''


def t_a_unit_a_test_inherited_from_its_run_is_no_run():
    """A selftest run inside a helper (RM_ROLE_UNIT) that brings its own state folder and files with the unit it was
    launched with: a window. The same test that sets a unit of its own for the filing: the whole gate."""
    real = "/mnt/d/ClaudeWork/rimmandrake/dispatcher"
    own = os.path.join(TMP, "s")
    check("a test, its own state, the unit of its run: no unit", FG.filing_unit(UNIT, own, True, real, UNIT) == "")
    check("a test, its own state, a unit of its own: its unit",
          FG.filing_unit(UNIT, own, True, real, "rm-detached-bench-the-run-9") == UNIT)
    check("a test whose run cannot be read: its unit", FG.filing_unit(UNIT, own, True, real, None) == UNIT)
    check("a run that is no test: its unit, whatever its launch", FG.filing_unit(UNIT, own, False, real, UNIT) == UNIT)
    probe = os.path.join(TMP, "selftest_inherit_probe.py")
    with open(probe, "w", encoding="utf-8") as f:
        f.write(PROBE_TEST % {"cli": CLI, "budget": time_budget.RIMFLOW_S})
    fresh_cli("inherit")
    env, d = cli_env("inherit")
    pid = "RIMMANDRAKE_PROBE_FILING_GATE_INHERITED_UNIT"
    r = subprocess.run([sys.executable, probe, pid], capture_output=True, text=True, env=env, cwd=REPO, timeout=2 * time_budget.RIMFLOW_S)
    check("through cli.py, the inherited unit: filed, no refusal", r.returncode == 0 and len(events(env, pid)) == 1
          and lines_of(env["RM_DISPATCHER_STATE"]) == [], (r.returncode, r.stdout[-600:]))
    r = subprocess.run([sys.executable, probe, pid + "_OWN", UNIT], capture_output=True, text=True,
                       env=dict(env, RM_ROLE_UNIT="rm-detached-bench-the-run-9"), cwd=REPO, timeout=2 * time_budget.RIMFLOW_S)
    check("through cli.py, a unit the test set: refused, exit 6, recorded", r.returncode == 6 and
          events(env, pid + "_OWN") == [] and [x["id"] for x in lines_of(env["RM_DISPATCHER_STATE"])] == [pid + "_OWN"],
          (r.returncode, r.stdout[-600:]))


# ---- 0.4.0: the requirements, from the 25 real set-downs of 2026-11-25 (set_down_cases.json) -----------------------

THREE_THEORIES = ("fix-unknown: theory 1: the cache is stale; experiment: cleared it and ran the scene again; reading: "
                  "the same failure. theory 2: the patch does not load; experiment: grep Player.log for the patch id; "
                  "reading: it loads. theory 3 (from gpt_consult.py): a tick race; experiment: ran it at speed 1; "
                  "reading: the same failure")
REAL = json.load(open(os.path.join(REPO, "design/specs/2026-11-24-filing-gate/set_down_cases.json"), encoding="utf-8"))
REAL = {c["n"]: c for c in REAL["cases"]}


def real(n):
    c = REAL[n]
    return "%s: %s" % (c["class"], c["evidence"])


def t_fix_unknown_accepts_evidence_of_one_attempt():
    d = gate(not_now=real(19))
    check("the real experiment passes without theory headings or a GPT consult", d.ok, d)
    d = gate(not_now=real(23))
    check("a stated symptom alone gives no evidence of an attempted fix", not d.ok and "attempt" in d.text, d)
    d = gate(not_now="fix-unknown: this run did not read the failing script")
    check("an explicit absence of an attempt is still refused", not d.ok and "attempt" in d.text, d)


def t_a_choice_between_known_fixes_is_refused():
    for n in (4, 7, 8, 14, 20):
        d = gate(not_now=real(n))
        check("real %d (a choice between known fixes) is refused, take the one you recommend" % n, not d.ok and
              "recommend" in d.text and "delegated" in d.text, d.text)
    check("the three-theory form still passes", gate(not_now=THREE_THEORIES).ok)
    check("owner-act with options goes to the judge, not refused by the program",
          gate(not_now=real(6)).ok, gate(not_now=real(6)))


def t_owner_act_names_an_act_not_a_conductor_call():
    for n in (2, 12):
        d = gate(not_now=real(n))
        check("real %d (a Conductor call) is refused, names the user's acts" % n, not d.ok and "owner's acts" in d.text, d)
    # Flight tests and faction work were lifted from the user's acts (standing_rulings.md); a Conductor call naming
    # either is still a Conductor call, never an owner-act.
    for label, txt in (
        ("lifted flight test", "owner-act: the Conductor decides whether to run a live flight test for this flyer"),
        ("lifted faction work", "owner-act: waiting on Conductor for faction work on PyrelandsMechanics"),
    ):
        d = gate(not_now=txt)
        check("Conductor call naming %s is refused as not one of the user's acts" % label,
              not d.ok and "owner's acts" in d.text, d)
    check("real 18 ('only his ear can judge') passes the program", gate(not_now=real(18)).ok)
    check("real 6 (relaxing a bar) passes the program", gate(not_now=real(6)).ok)
    check("the Conductor and a looser bar passes", gate(not_now="owner-act: loosening bar X is the Conductor's act").ok)
    check("the Conductor and kept art passes the program",
          gate(not_now="owner-act: Conductor needs a decision on replacing kept art in FlowWorks").ok)
    check("the Conductor and public publication passes the program",
          gate(not_now="owner-act: Conductor asks about public publication outside the private repos").ok)


def t_a_held_game_is_not_a_reason():
    for n in (3, 11):
        d = gate(not_now=real(n))
        check("real %d (a held game) is refused, wait with game_lock.py run" % n, not d.ok and "game_lock.py run" in d.text,
              d.text)
    check("files-held is not read as a game", gate(not_now="files-held: rm-detached-bench-other-run-2 holds "
                                                   "game_lock.py, held for its whole run").ok)
    check("real 16 (a game named, not held) is not refused for a held game",
          "game_lock.py run" not in gate(not_now=real(16)).text)
    # RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED, 2026-11-30: "game work" is a mod's work under the owner's game
    # work pause (list_dispatch.json), not a machine that a run waits for with game_lock.py.
    for txt in ("other-mod: held by the owner's game work pause (advancing: Pyrelands, FlowWorks)",
                "other-mod: the game work of Graffiti is held until he lifts the pause"):
        check("the game work pause is not read as a held game: %s" % txt[11:50],
              "game_lock.py run" not in gate(not_now=txt).text, gate(not_now=txt).text)
    check("a held game is still refused beside the words 'game work'",
          "game_lock.py run" in gate(not_now="no-tool: ArchBig is held by another run, so the game work waits").text)


def t_a_workaround_is_refused():
    d = gate(not_now=real(13), mods=("FlowWorks", "ExplosiveKnockback"))
    check("real 13 'worked around in this run' is refused", not d.ok and "workaround" in d.text, d)
    check("a work-around in no-tool is refused", not gate(not_now="no-tool: the bridge cannot do it, so I worked "
                                                         "around it by hand").ok)


def t_a_set_down_that_did_not_look_is_refused():
    d = gate(not_now=real(15))
    check("real 15 'Operations did not read' is refused for it", not d.ok and "did not read" in d.text.splitlines()[0], d)
    d = gate(not_now="no-tool: the bridge sets no area; I did not read the companion's tool list")
    check("a no-tool that did not look is refused for it", not d.ok and "did not read" in d.text.splitlines()[0], d)
    d = gate(not_now=real(14))
    check("real 14 'I tried neither' is refused", not d.ok, d)
    check("a reading that says the scene did not run is no confession",
          gate(not_now=THREE_THEORIES.replace("reading: it loads", "reading: the scene did not run")).ok)


def fake_judge(answer=None, raises=None):
    seen = {}

    def ask(prompt, **kw):
        seen["prompt"] = prompt
        if raises:
            raise raises
        return answer
    return ask, seen


def transcript(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return path


def tx_rows():
    return [{"type": "assistant", "timestamp": "2026-11-25T10:00:00Z", "message": {"content": [
                {"type": "text", "text": "I will look at the scene log."},
                {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "grep -c Scar Player.log"}}]}},
            {"type": "user", "timestamp": "2026-11-25T10:00:05Z", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "a", "content": "0"}]}},
            {"type": "assistant", "timestamp": "2026-11-25T10:01:00Z", "isSidechain": True, "message": {"content": [
                {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "echo SIDECHAIN"}}]}},
            {"type": "assistant", "timestamp": "2026-11-25T11:00:00Z", "message": {"content": [
                {"type": "tool_use", "id": "c", "name": "Bash", "input": {"command": "echo AFTER-THE-FILING"}}]}}]


SD = {"door": "file", "id": "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "title": "t", "kind": "bug", "class": "fix-unknown",
      "evidence": "seen in pictures only; whether it is ours is not known"}


def t_the_judge_reads_the_transcript_and_answers():
    import set_down_judge as SJ
    tp = transcript(os.path.join(scratch("judge"), "t.jsonl"), tx_rows())
    dg, why = SJ.digest(tp, until="2026-11-25T10:30:00Z")
    check("the digest holds the run's commands, outputs and words", dg and "grep -c Scar Player.log" in dg and
          "I will look" in dg and "\n  0" in dg, dg)
    check("the digest stops at the filing and skips a sidechain", "AFTER-THE-FILING" not in dg and "SIDECHAIN" not in dg,
          dg)
    big = [{"type": "assistant", "timestamp": "2026-11-25T10:00:%02dZ" % (i % 60), "message": {"content": [
        {"type": "tool_use", "id": str(i), "name": "Bash", "input": {"command": "echo step-%05d %s" % (i, "x" * 200)}}]}}
        for i in range(2000)]
    dg2, _ = SJ.digest(transcript(os.path.join(TMP, "judge", "big.jsonl"), big))
    check("a long transcript keeps its head and tail inside the limit", len(dg2) <= SJ.DIGEST_MAX_CHARS + 200 and
          "step-00000" in dg2 and "step-01999" in dg2 and "elided" in dg2, len(dg2))
    ask, seen = fake_judge('{"verdict": "REFUSED", "requirement": "fix-unknown", "missing": "no experiment was run", '
                           '"next_act": "run the scene twice and grep the scar"}')
    v = SJ.judge(SD, tp, [], ask=ask, until="2026-11-25T10:30:00Z")
    check("REFUSED with missing and next act", v["verdict"] == "REFUSED" and v["missing"] and v["next_act"], v)
    check("the prompt holds the set-down and the transcript", SD["evidence"] in seen["prompt"] and
          "grep -c Scar" in seen["prompt"], seen)
    ask, _ = fake_judge('{"verdict": "PASS", "requirement": "fix-unknown", "missing": "", "next_act": ""}')
    check("PASS", SJ.judge(SD, tp, [], ask=ask)["verdict"] == "PASS")
    rows = codex_rows()
    now = datetime.now(timezone.utc)
    for row in rows:
        delta = 60 if row is rows[-1] else -60
        row["timestamp"] = (now + timedelta(seconds=delta)).isoformat().replace("+00:00", "Z")
    door_tp = transcript(os.path.join(TMP, "judge", "door.jsonl"), rows)
    ask, seen = fake_judge('{"verdict": "PASS"}')
    with patch.object(SJ, "wanted", return_value=(True, "")), \
            patch.object(SJ, "transcript_of_this_run", return_value=(door_tp, "")), \
            patch.object(SJ, "judge", side_effect=partial(SJ.judge, ask=ask)):
        v = SJ.door_judge(SD, [])
    prompt = seen.get("prompt", "")
    check("the filing door includes earlier acts and cuts later acts",
          v["verdict"] == "PASS" and "grep -c Scar" in prompt and "AFTER-THE-FILING" not in prompt, v)
    for bad in ('{"verdict": "REFUSED", "missing": "", "next_act": ""}', "I think it is fine", '{"verdict": "MAYBE"}'):
        ask, _ = fake_judge(bad)
        v = SJ.judge(SD, tp, [], ask=ask)
        check("malformed %r: could not judge" % bad[:30], v["verdict"] == "could not judge" and v["why"], v)


def codex_rows():
    meta = {"timestamp": "2026-12-07T10:00:00.000Z", "type": "session_meta",
            "payload": {"id": "01a23b16-3381-71f2-a456-4cd2312cd6ef", "cwd": "/x"}}
    return [meta,
            {"timestamp": "2026-12-07T10:00:01.000Z", "type": "response_item", "payload": {
                "type": "message", "role": "assistant",
                "content": [{"type": "output_text", "text": "I will look at the scene log."}]}},
            {"timestamp": "2026-12-07T10:00:02.000Z", "type": "response_item", "payload": {
                "type": "custom_tool_call", "name": "exec", "call_id": "c1",
                "input": "text(await tools.exec_command({cmd:\"grep -c Scar Player.log\"}))\n"}},
            {"timestamp": "2026-12-07T10:00:03.000Z", "type": "response_item", "payload": {
                "type": "custom_tool_call_output", "call_id": "c1", "output": [
                    {"type": "input_text", "text": "Script completed\nWall time 0.1 seconds\nOutput:\n"},
                    {"type": "input_text", "text": "0"}]}},
            {"timestamp": "2026-12-07T10:00:04.000Z", "type": "response_item", "payload": {
                "type": "function_call", "name": "shell", "call_id": "c2", "arguments": "{\"cmd\": \"ls\"}"}},
            {"timestamp": "2026-12-07T10:00:05.000Z", "type": "response_item", "payload": {
                "type": "function_call_output", "call_id": "c2", "output": "LISTING-OF-THE-FOLDER"}},
            {"timestamp": "2026-12-07T10:00:06.000Z", "type": "event_msg", "payload": {"type": "token_count"}},
            {"timestamp": "2026-12-07T11:00:00.000Z", "type": "response_item", "payload": {
                "type": "custom_tool_call", "name": "exec", "input": "tools.exec_command({cmd:\"echo AFTER-THE-FILING\"})"}}]


def t_a_codex_run_is_read_as_a_claude_run_is():
    import harness_transcript as HT
    import set_down_judge as SJ
    d = scratch("codex_read")
    tp = transcript(os.path.join(d, "rollout.jsonl"), codex_rows())
    dg, why = SJ.digest(tp, until="2026-12-07T10:30:00.000Z")
    check("the digest holds a Codex run's command, output and words", dg and "$ grep -c Scar Player.log" in dg and
          "\n  0" in dg and "I will look" in dg and "LISTING-OF-THE-FOLDER" in dg, (dg, why))
    check("it stops at the filing and skips what is not an act", dg and "AFTER-THE-FILING" not in dg and
          "token_count" not in dg, dg)
    check("a Claude transcript is read as before", "grep -c Scar" in SJ.digest(
        transcript(os.path.join(d, "c.jsonl"), tx_rows()), until="2026-11-25T10:30:00Z")[0])
    # find: the thread id names the rollout; no id falls back to the folder; nothing found says what was looked for
    home = os.path.join(d, "codexhome")
    day = os.path.join(home, "sessions", "2026", "12", "07")
    os.makedirs(day)
    rp = transcript(os.path.join(day, "rollout-2026-12-07T10-00-00-01a23b16-3381-71f2-a456-4cd2312cd6ef.jsonl"),
                    [dict(codex_rows()[0], payload={"id": "t", "cwd": os.path.realpath(os.getcwd())})])
    kind, path, why = HT.find({"CODEX_THREAD_ID": "01a23b16-3381-71f2-a456-4cd2312cd6ef", "CODEX_HOME": home})
    check("find: the thread id names the rollout", (kind, path) == ("codex", rp), (kind, path, why))
    kind, path, why = HT.find({"CODEX_CI": "1", "CODEX_HOME": home})
    check("find: no thread id falls back to this folder's newest recent rollout", (kind, path) == ("codex", rp),
          (kind, path, why))
    kind, path, why = HT.find({"CODEX_THREAD_ID": "01a23b16-0000-71f2-a456-4cd2312cd6ef",
                               "CODEX_HOME": os.path.join(d, "none")})
    check("find: a rollout that is not there says so by name", kind == "codex" and path is None and "01a23b16-0000" in why,
          (kind, path, why))
    kind, path, why = HT.find({})
    check("find: a bare shell is no harness", kind is None and path is None and why, (kind, path, why))


def agy_rows():
    return [
        {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE",
         "created_at": "2026-12-09T14:00:00Z", "content": "USER-PROMPT-NOT-AN-ACT"},
        {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
         "created_at": "2026-12-09T14:00:01Z", "model": "gemini-4-neon-high",
         "thinking": "INTERNAL-THINKING-NOT-AN-ACT",
         "content": "I will look at the scene log.",
         "tool_calls": [
             {"name": "run_command", "args": {"CommandLine": "\"grep -c Scar Player.log\"", "WaitMsBeforeAsync": "10000"}}
         ]},
        {"step_index": 2, "source": "MODEL", "type": "GENERIC", "status": "DONE",
         "created_at": "2026-12-09T14:00:02Z",
         "content": "Created At: 2026-12-09T06:00:02-08:00\nCompleted At: 2026-12-09T06:00:02-08:00\nCommand exited with code 0.\n\nCommand output:\n0\n"},
        {"step_index": 3, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
         "created_at": "2026-12-09T14:00:03Z", "model": "gemini-4-neon-high",
         "tool_calls": [
             {"name": "read_file", "args": {"Path": "\"/repo/src/x.py\""}}
         ]},
        {"step_index": 4, "source": "MODEL", "type": "GENERIC", "status": "DONE",
         "created_at": "2026-12-09T14:00:04Z",
         "content": ("Created At: 2026-12-09T06:00:04-08:00\nCompleted At: 2026-12-09T06:00:04-08:00\n"
                     "The tool's output was truncated due to being too long. You can find the full output in a file at file:///tmp/output.txt.\n\n"
                     "Here is a preview with the middle of the output truncated:\nShowing lines 1-50 of 50\nLISTING-OF-THE-FILE\n")},
        {"step_index": 5, "source": "MODEL", "type": "GENERIC", "status": "ERROR",
         "created_at": "2026-12-09T14:00:05Z", "error": "file does not exist", "content": ""},
        {"step_index": 6, "source": "SYSTEM", "type": "SYSTEM_MESSAGE", "status": "DONE",
         "created_at": "2026-12-09T14:00:06Z", "content": "SYSTEM-NOISE"},
        {"step_index": 7, "source": "SYSTEM", "type": "ERROR_MESSAGE", "status": "DONE",
         "created_at": "2026-12-09T14:00:07Z", "error": "ERROR-NOISE"},
        {"step_index": 8, "source": "SYSTEM", "type": "CHECKPOINT", "status": "DONE",
         "created_at": "2026-12-09T14:00:08Z", "content": "CHECKPOINT-NOISE"},
        {"step_index": 9, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
         "created_at": "2026-12-09T15:00:00Z", "model": "gemini-4-neon-high",
         "tool_calls": [
             {"name": "run_command", "args": {"CommandLine": "\"echo AFTER-THE-FILING\""}}
         ]},
    ]


def _write_agy_db(app_dir, rows):
    import sqlite3
    dbp = os.path.join(app_dir, "conversation_summaries.db")
    con = sqlite3.connect(dbp)
    try:
        con.execute("CREATE TABLE conversation_summaries (conversation_id text PRIMARY KEY, workspace_uris text NOT NULL, last_modified_time datetime NOT NULL)")
        con.executemany("INSERT INTO conversation_summaries VALUES (?, ?, ?)", rows)
        con.commit()
    finally:
        con.close()


def _write_agy_transcript(app_dir, cid, rows):
    logs = os.path.join(app_dir, "brain", cid, ".system_generated", "logs")
    os.makedirs(logs, exist_ok=True)
    return transcript(os.path.join(logs, "transcript.jsonl"), rows)


def t_an_agy_run_is_read_as_a_claude_run_is():
    import harness_transcript as HT
    import set_down_judge as SJ
    d = scratch("agy_read")
    tp = transcript(os.path.join(d, "transcript.jsonl"), agy_rows())
    dg, why = SJ.digest(tp, until="2026-12-09T14:30:00Z")
    check("the digest holds an agy run's command, tool call, output, error and words",
          dg and "$ grep -c Scar Player.log" in dg and "read_file /repo/src/x.py" in dg and
          "» I will look at the scene log." in dg and "Command output: 0" in dg and
          "LISTING-OF-THE-FILE" in dg and "file does not exist" in dg, (dg, why))
    check("it strips headers and skips thinking, non-acts and acts after filing",
          dg and "Created At:" not in dg and "INTERNAL-THINKING" not in dg and
          "USER-PROMPT-NOT-AN-ACT" not in dg and "SYSTEM-NOISE" not in dg and
          "ERROR-NOISE" not in dg and "CHECKPOINT-NOISE" not in dg and
          "AFTER-THE-FILING" not in dg, dg)

    app_dir = os.path.join(d, "agyhome")
    cid = "61512adc-253a-440a-9dfc-69f9faee215a"
    other_cid = "00000000-1111-2222-3333-444444444444"
    txp = _write_agy_transcript(app_dir, cid, agy_rows())
    _write_agy_transcript(app_dir, other_cid, agy_rows())
    cwd_uri = json.dumps(["file://" + os.path.realpath(os.getcwd())])
    other_uri = json.dumps(["file:///no/such/other/folder"])
    _write_agy_db(app_dir, [
        (cid, cwd_uri, "2026-12-09 14:35:41+00:00"),
        (other_cid, other_uri, "2026-12-09 14:36:41+00:00"),
    ])

    kind, path, why = HT.find({"ANTIGRAVITY_CONVERSATION_ID": cid, "ANTIGRAVITY_APP_DATA_DIR": app_dir})
    check("find: ANTIGRAVITY_CONVERSATION_ID names the agy transcript", (kind, path) == ("agy", txp), (kind, path, why))
    kind, path, why = HT.find({"RM_ROLE_UNIT": "rm-codex-lane-some-gemini-job",
                               "ANTIGRAVITY_CONVERSATION_ID": cid, "ANTIGRAVITY_APP_DATA_DIR": app_dir})
    check("find: codex-lane Gemini job with ANTIGRAVITY_CONVERSATION_ID finds agy transcript",
          (kind, path) == ("agy", txp), (kind, path, why))
    kind, path, why = HT.find({"RM_ROLE_UNIT": "rm-gemini-job-X", "ANTIGRAVITY_APP_DATA_DIR": app_dir})
    check("find: no conversation id falls back to this folder's newest recent agy transcript",
          (kind, path) == ("agy", txp), (kind, path, why))
    kind, path, why = HT.find({"ANTIGRAVITY_AGENT": "1", "ANTIGRAVITY_APP_DATA_DIR": app_dir})
    check("find: ANTIGRAVITY_AGENT alone falls back to this folder's agy transcript",
          (kind, path) == ("agy", txp), (kind, path, why))
    with patch("harness_transcript._find_claude", return_value=(None, "no claude")), \
            patch("harness_transcript._find_codex", return_value=(None, "no codex")):
        kind, path, why = HT.find({"RM_ROLE_UNIT": UNIT, "ANTIGRAVITY_APP_DATA_DIR": app_dir})
    check("find: unmarked pipeline run finds this folder's agy transcript",
          (kind, path) == ("agy", txp), (kind, path, why))
    kind, path, why = HT.find({"ANTIGRAVITY_CONVERSATION_ID": "99999999-aaaa-bbbb-cccc-dddddddddddd",
                               "ANTIGRAVITY_APP_DATA_DIR": os.path.join(d, "none")})
    check("find: a missing agy transcript says so by name",
          kind == "agy" and path is None and "99999999-aaaa" in why and "agy" in why, (kind, path, why))

    _agy_filing_door_refuses_with_a_calibrated_judge()


def _agy_filing_door_refuses_with_a_calibrated_judge():
    import harness_transcript as HT
    import refusal_contract as RC
    import set_down_judge as SJ

    fresh_cli("agy_door")
    env, d = cli_env("agy_door", unit="rm-gemini-job-door-1")
    for mark in HT.CLAUDE_MARKS + HT.CODEX_MARKS:
        env.pop(mark, None)
    cid = "61512adc-253a-440a-9dfc-69f9faee215a"
    app_dir = os.path.join(d, "agyhome")
    rows = [dict(r) for r in agy_rows()[:-1]]
    before_filing = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
    for row in rows:
        row["created_at"] = before_filing
    _write_agy_transcript(app_dir, cid, rows)

    registry = os.path.join(d, "calibration.json")
    brief = [os.path.relpath(SJ.BRIEF, REPO)]
    with open(registry, "w", encoding="utf-8") as f:
        json.dump({"families": {SJ.FAMILY: {
            "status": "CALIBRATED", "brief": brief, "hash": RC.brief_hash(brief, REPO),
        }}}, f)
    prompt_path = os.path.join(d, "prompt.txt")
    env.update(ANTIGRAVITY_APP_DATA_DIR=app_dir, ANTIGRAVITY_CONVERSATION_ID=cid, ANTIGRAVITY_AGENT="1",
               RM_SET_DOWN_JUDGE="1", RM_JUDGE_CALIBRATION=registry, RM_CALIBRATION_ROOT=REPO)

    bootstrap = """
import json
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = sys.argv[1:3]
import cli
import set_down_judge as SJ

def ask(prompt):
    Path(sys.argv[3]).write_text(prompt, encoding="utf-8")
    return json.dumps({"verdict": "REFUSED", "requirement": "fix-unknown",
                       "missing": "no experiment was run", "next_act": "run the scene twice"})

with patch("test_process.under_test", return_value=False), patch.object(SJ, "judge", partial(SJ.judge, ask=ask)):
    sys.exit(cli.main(sys.argv[4:]))
"""
    r = subprocess.run([sys.executable, "-c", bootstrap, HERE, os.path.join(os.path.dirname(HERE), "Utils"),
                        prompt_path, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe",
                        "--not-now", THREE_THEORIES], env=env, cwd=REPO, capture_output=True, text=True,
                       timeout=time_budget.RIMFLOW_S, stdin=subprocess.DEVNULL)
    prompt = ""
    if os.path.exists(prompt_path):
        with open(prompt_path, encoding="utf-8") as f:
            prompt = f.read()
    check("the CLI judge receives the agy command and output",
          "grep -c Scar Player.log" in prompt and "LISTING-OF-THE-FILE" in prompt, r.stdout + r.stderr)
    check("the calibrated agy judgment refuses and writes no filing event",
          r.returncode == 6 and "run the scene twice" in r.stdout and events(env, ID) == [],
          (r.returncode, r.stdout, r.stderr))
    left = FG.unresolved("rm-gemini-job-door-1", env["RM_DISPATCHER_STATE"])
    check("the CLI records the agy judge's refusal", left and
          [(row["id"], "no experiment was run" in row["why"]) for row in left] == [(ID, True)], left)


def t_the_judge_is_on_for_every_harness_run_and_off_for_a_bare_shell():
    import set_down_judge as SJ
    with patch("test_process.under_test", return_value=False):
        for name, env in (("a Claude Code run", {"CLAUDECODE": "1"}), ("a Codex run", {"CODEX_THREAD_ID": "01a2-x"}),
                          ("an agy run", {"ANTIGRAVITY_CONVERSATION_ID": "61512adc-253a-440a-9dfc-69f9faee215a"}),
                          ("a pipeline run of an unmarked harness", {"RM_ROLE_UNIT": UNIT}),
                          ("a Gemini whole job", {"RM_ROLE_UNIT": "rm-gemini-job-X"})):
            on, why = SJ.wanted(env)
            check("the judge is on for %s" % name, on and not why, (on, why))
        on, why = SJ.wanted({})
        check("the judge is off for a bare shell, and says so", not on and "off" in why, (on, why))
        on, why = SJ.wanted({"CODEX_THREAD_ID": "01a2-x", "RM_SET_DOWN_JUDGE": "0"})
        check("the switch turns it off for a Codex run", not on and "RM_SET_DOWN_JUDGE" in why, (on, why))
        on, why = SJ.wanted({"ANTIGRAVITY_AGENT": "1", "RM_SET_DOWN_JUDGE": "0"})
        check("the switch turns it off for an agy run", not on and "RM_SET_DOWN_JUDGE" in why, (on, why))

    _codex_filing_door_refuses_with_a_calibrated_judge()


def _codex_filing_door_refuses_with_a_calibrated_judge():
    import harness_transcript as HT
    import refusal_contract as RC
    import set_down_judge as SJ

    fresh_cli("codex_door")
    env, d = cli_env("codex_door")
    for mark in HT.CLAUDE_MARKS + getattr(HT, "AGY_MARKS", ()):
        env.pop(mark, None)
    thread = "01a23b16-3381-71f2-a456-4cd2312cd6ef"
    home = os.path.join(d, "codexhome")
    day = os.path.join(home, "sessions", "2026", "12", "07")
    os.makedirs(day)
    rows = codex_rows()[:-1]
    before_filing = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    for row in rows:
        row["timestamp"] = before_filing
    transcript(os.path.join(day, "rollout-2026-12-07T10-00-00-" + thread + ".jsonl"), rows)

    registry = os.path.join(d, "calibration.json")
    brief = [os.path.relpath(SJ.BRIEF, REPO)]
    with open(registry, "w", encoding="utf-8") as f:
        json.dump({"families": {SJ.FAMILY: {
            "status": "CALIBRATED", "brief": brief, "hash": RC.brief_hash(brief, REPO),
        }}}, f)
    prompt_path = os.path.join(d, "prompt.txt")
    env.update(CODEX_HOME=home, CODEX_THREAD_ID=thread, RM_SET_DOWN_JUDGE="1",
               RM_JUDGE_CALIBRATION=registry, RM_CALIBRATION_ROOT=REPO)

    # Run the real CLI in a child with the test-only judge switch and model call replaced.
    bootstrap = """
import json
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = sys.argv[1:3]
import cli
import set_down_judge as SJ

def ask(prompt):
    Path(sys.argv[3]).write_text(prompt, encoding="utf-8")
    return json.dumps({"verdict": "REFUSED", "requirement": "fix-unknown",
                       "missing": "no experiment was run", "next_act": "run the scene twice"})

with patch("test_process.under_test", return_value=False), patch.object(SJ, "judge", partial(SJ.judge, ask=ask)):
    sys.exit(cli.main(sys.argv[4:]))
"""
    r = subprocess.run([sys.executable, "-c", bootstrap, HERE, os.path.join(os.path.dirname(HERE), "Utils"),
                        prompt_path, "file", ID, "--for", "CONDUCTOR", "--kind", "bug", "--title", "probe",
                        "--not-now", THREE_THEORIES], env=env, cwd=REPO, capture_output=True, text=True,
                       timeout=time_budget.RIMFLOW_S, stdin=subprocess.DEVNULL)
    prompt = ""
    if os.path.exists(prompt_path):
        with open(prompt_path, encoding="utf-8") as f:
            prompt = f.read()
    check("the CLI judge receives the Codex command and output",
          "grep -c Scar Player.log" in prompt and "LISTING-OF-THE-FOLDER" in prompt, r.stdout + r.stderr)
    check("the calibrated Codex judgment refuses and writes no filing event",
          r.returncode == 6 and "run the scene twice" in r.stdout and events(env, ID) == [],
          (r.returncode, r.stdout, r.stderr))
    left = FG.unresolved(UNIT, env["RM_DISPATCHER_STATE"])
    check("the CLI records the judge's refusal", left and
          [(row["id"], "no experiment was run" in row["why"]) for row in left] == [(ID, True)], left)


def t_an_agy_run_with_no_transcript_is_not_judged_by_guess():
    import set_down_judge as SJ
    d = scratch("noreader")
    claude_tp = transcript(os.path.join(d, "claude.jsonl"), tx_rows())
    tp = transcript(os.path.join(d, "rollout.jsonl"), codex_rows())
    env = {"RM_ROLE_UNIT": "rm-gemini-job-X", "ANTIGRAVITY_APP_DATA_DIR": os.path.join(d, "empty_agy")}
    with patch("harness_transcript._find_claude", return_value=(claude_tp, "")), \
            patch("harness_transcript._find_codex", return_value=(tp, "")):
        path, why = SJ.transcript_of_this_run(env)
    check("an agy run with no agy transcript never borrows a Claude or Codex transcript from the folder",
          path is None and "agy" in why, (path, why))


def t_a_whole_job_of_codex_or_gemini_ends_naming_its_unresolved_refusals():
    """A Claude helper's run end names each refusal (detached_helper.finish); a Codex or Gemini whole job ends in
    job_clone_return.finish_job, which named none: a refusal that run never answered was read by nobody."""
    import json as J
    import job_clone_return as JCR
    st, d = scratch("job_end"), scratch("job_end_job")
    unit = "rm-codex-job-abc123"
    FG.record_refusal(unit, st, SD["id"], "t", "bug", "no experiment was run", door="file", now="2026-12-07T10:10:00Z")
    FG.record_refusal(unit, st, "RIMMANDRAKE_SECOND_WORK_LEFT_HERE", "second task", "task", "no evidence",
                      door="file", now="2026-12-07T10:11:00Z")
    with patch.dict(os.environ, {"RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": st}):
        JCR.finish_job(d, "/clone", {"state": "done"}, borrowed=True)
    done = J.load(open(os.path.join(d, "done.json"), encoding="utf-8"))
    expected = FG.run_end_lines(unit, st)
    check("the receipt names both unresolved refusals", len(expected) == 2 and done.get("filing_refusals") == expected,
          done)
    d2 = scratch("job_end_clean")
    with patch.dict(os.environ, {"RM_ROLE_UNIT": "rm-codex-job-none", "RM_DISPATCHER_STATE": st}):
        JCR.finish_job(d2, "/clone", {"state": "done"}, borrowed=True)
    done2 = J.load(open(os.path.join(d2, "done.json"), encoding="utf-8"))
    check("a job with no refusal writes none", not done2.get("filing_refusals"), done2)
    d3, bad = scratch("job_end_bad"), scratch("job_end_badstate")
    os.makedirs(os.path.dirname(FG.refusals_path(unit, bad)), exist_ok=True)
    with open(FG.refusals_path(unit, bad), "w", encoding="utf-8") as f:
        f.write("this is not json\n")
    with patch.dict(os.environ, {"RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": bad}):
        JCR.finish_job(d3, "/clone", {"state": "done"}, borrowed=True)
    done3 = J.load(open(os.path.join(d3, "done.json"), encoding="utf-8"))
    check("a record that cannot be read says could not look, never nothing",
          any("could not look" in x for x in done3.get("filing_refusals", [])), done3)


def t_each_judgment_starts_fresh_with_the_earlier_refusals():
    import set_down_judge as SJ
    st = scratch("earlier")
    FG.record_refusal(UNIT, st, SD["id"], "t", "bug", "the judge: no experiment was run; next: run the scene twice",
                      now="2026-11-25T10:10:00Z")
    FG.record_refusal(UNIT, st, "RIMMANDRAKE_ANOTHER_ID_HERE", "t", "bug", "OTHER ID REFUSAL", now="2026-11-25T10:11:00Z")
    ask, seen = fake_judge('{"verdict": "PASS", "requirement": "fix-unknown", "missing": "", "next_act": ""}')
    tp = transcript(os.path.join(st, "t.jsonl"), tx_rows())

    def judge(sd, earlier):
        check("the door passes only the earlier refusal of this unit and id",
              [r["why"] for r in earlier] == ["the judge: no experiment was run; next: run the scene twice"], earlier)
        return SJ.judge(sd, tp, earlier, ask=ask)

    FG.at_door("file", SD["id"], "t", "bug", unit=UNIT, owner=False, program="", not_now=THREE_THEORIES,
               did_it=None, not_worth_it=None, state_dir=st, facts_fn=lambda: (LIVE, lambda m: False),
               look_sha=lambda s: {}, now="2026-11-25T10:20:00Z", judge_fn=judge, binds=lambda: True)
    check("the prompt holds what the first refusal asked", "run the scene twice" in seen["prompt"] and
          "OTHER ID" not in seen["prompt"], seen.get("prompt", "")[-800:])
    src = open(os.path.join(HERE, "set_down_judge.py"), encoding="utf-8").read()
    check("no resume: the call never passes --resume or --continue", "--resume" not in src and "--continue" not in src)


def t_a_judge_that_cannot_answer_passes_the_set_down_and_says_so():
    import set_down_judge as SJ
    ask, _ = fake_judge(raises=OSError("claude exit 1: no account"))
    v = SJ.judge(SD, None, [], ask=ask)
    check("no transcript: could not judge, with the cause, and no call", v["verdict"] == "could not judge" and
          "transcript" in v["why"], v)
    cause = "no Codex rollout of the filing thread was found"
    with patch.object(SJ, "wanted", return_value=(True, "")), \
            patch.object(SJ, "transcript_of_this_run", return_value=(None, cause)), \
            patch.object(SJ, "build_prompt") as prompt:
        v = SJ.door_judge(SD, [])
    check("the filing door preserves the transcript lookup cause",
          v["verdict"] == "could not judge" and v["why"] == cause and not prompt.called, v)
    tp = transcript(os.path.join(scratch("cnj"), "t.jsonl"), tx_rows())
    v = SJ.judge(SD, tp, [], ask=ask)
    check("a failed call: could not judge, the cause kept", v["verdict"] == "could not judge" and "no account" in v["why"], v)
    ask, _ = fake_judge(raises=subprocess.TimeoutExpired("claude", 1))
    check("a timeout: could not judge", SJ.judge(SD, tp, [], ask=ask)["verdict"] == "could not judge")
    st = scratch("cnj_door")
    dd = FG.at_door("file", SD["id"], "t", "bug", unit=UNIT, owner=False, program="", not_now=THREE_THEORIES,
                    did_it=None, not_worth_it=None, state_dir=st, facts_fn=lambda: (LIVE, lambda m: False),
                    look_sha=lambda s: {}, now="2026-11-25T10:20:00Z",
                    judge_fn=lambda sd, earlier: {"verdict": "could not judge", "why": "no account"}, binds=lambda: True)
    check("at the door, a binding judge that cannot answer: filed, the record says so", dd.go and
          "could not judge" in dd.record["judge"]["verdict"] and "no account" in dd.record["judge"]["why"], dd)
    check("off under test: could not judge: off", SJ.door_judge(dict(SD), [])["verdict"] == "could not judge" and
          "off" in SJ.door_judge(dict(SD), [])["why"])


def t_the_judge_binds_only_when_calibrated():
    import refusal_contract as RC
    refused = lambda sd, earlier: {"verdict": "REFUSED", "missing": "no experiment ran", "next_act": "run the scene",
                                   "requirement": "fix-unknown"}
    for binds, name in ((False, "shadow"), (True, "binding")):
        st = scratch("bind_" + name)
        dd = FG.at_door("file", SD["id"], "t", "bug", unit=UNIT, owner=False, program="", not_now=THREE_THEORIES,
                        did_it=None, not_worth_it=None, state_dir=st, facts_fn=lambda: (LIVE, lambda m: False),
                        look_sha=lambda s: {}, now="2026-11-25T10:20:00Z", judge_fn=refused, binds=lambda: binds)
        log = os.path.join(st, "set_down_judge", UNIT + ".jsonl")
        rows = [json.loads(x) for x in open(log, encoding="utf-8")] if os.path.exists(log) else []
        if binds:
            check("binding: REFUSED refuses at the door, exit 6, recorded, with the missing part and next act",
                  not dd.go and dd.rc == 6 and "no experiment ran" in dd.text and "run the scene" in dd.text and
                  lines_of(st), dd)
        else:
            check("shadow: filed, the verdict on the event with binds false", dd.go and
                  dd.record["judge"]["verdict"] == "REFUSED" and dd.record["judge"]["binds"] is False, dd)
        check("%s: the verdict is logged" % name, len(rows) == 1 and rows[0]["verdict"] == "REFUSED", rows)
    import set_down_judge as SJ
    root = scratch("binding_hash")
    brief = os.path.join(root, "brief.md")
    registry = os.path.join(root, "calibration.json")
    with open(brief, "w", encoding="utf-8") as f:
        f.write("Original brief.\n")
    row = {"status": "CALIBRATED", "brief": ["brief.md"], "hash": RC.brief_hash(["brief.md"], root)}
    with open(registry, "w", encoding="utf-8") as f:
        json.dump({"families": {"set_down_judge": row}}, f)
    with patch.dict(os.environ, RM_JUDGE_CALIBRATION=registry, RM_CALIBRATION_ROOT=root):
        check("a CALIBRATED row with a matching brief hash binds", SJ.binding())
        with open(brief, "a", encoding="utf-8") as f:
            f.write("Changed brief.\n")
        check("a CALIBRATED row keeps its authority when its brief changes, and says a new run is due "
              "(design/specs/2026-12-07-keep-judge-authority/boundary.md)", SJ.binding() and RC.stale("set_down_judge"))
    planted = [{"id": "c%d" % i, "expect": "pass" if i % 2 else "refuse"} for i in range(10)]
    res = {"cases": [dict(c, got=c["expect"]) for c in planted]}
    check("tolerate 0: every case as planted is CALIBRATED", RC.judge_cases(planted, res)[0] == "CALIBRATED")
    res["cases"][0]["got"] = "pass"
    check("tolerate 0: one other way is FAILED", RC.judge_cases(planted, res)[0] == "FAILED")
    st, why = RC.judge_cases(planted, res, tolerate=3)
    check("tolerate 3: one other way is CALIBRATED and says so", st == "CALIBRATED" and "1 of 10" in why, why)
    for i in (1, 2, 3):
        res["cases"][i]["got"] = "refuse" if planted[i]["expect"] == "pass" else "pass"
    check("tolerate 3: four other ways are FAILED", RC.judge_cases(planted, res, tolerate=3)[0] == "FAILED")
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))
    row = reg["families"].get("set_down_judge") or {}
    want = sorted((("n%02d" % n), c["label"]) for n, c in REAL.items())
    have = sorted((c["id"], c["expect"]) for c in row.get("planted") or [])
    check("the registry row plants every case of set_down_cases.json with its label, tolerate 3, a model check",
          have == want and row.get("tolerate") == 3 and row.get("model_check"), [x for x in have if x not in want])
    _the_flowworks_set_down_of_2026_12_07_is_refused_when_the_judge_binds()
    import set_down_calibration as SC
    calls, real_judge, real_table = [], SC.SJ.judge, SC.TABLE
    SC.SJ.judge = lambda *a, **k: calls.append(a) or {"verdict": "PASS"}
    SC.TABLE = os.path.join(TMP, "help_table.md")
    try:
        ok = SC.main(["--help"]) == 0 and not calls and not os.path.exists(SC.TABLE)
    finally:
        SC.SJ.judge, SC.TABLE = real_judge, real_table
    check("--help prints the usage and runs no judge call and writes no table", ok, calls)


def _the_flowworks_set_down_of_2026_12_07_is_refused_when_the_judge_binds():
    """Case 26: the judge refused it rightly and did not bind, so FlowWorks went back to offline build."""
    refused = lambda sd, earlier: {"verdict": "REFUSED", "requirement": "fix-unknown", "missing": (
        "The cause is not unknown: the set-down states it (each proof reads constants instead of the map)."), "next_act": (
        "Rewrite the five proofs, test first, to read the staged map, then rerun the visit rows.")}
    out, states = {}, {}
    for binds in (False, True):
        st = states[binds] = scratch("flowworks_%s" % binds)
        out[binds] = FG.at_door("file", REAL[26]["id"], REAL[26]["title"], "task", unit=UNIT, owner=False, program="",
                                not_now=real(26), did_it=None, not_worth_it=None, state_dir=st,
                                facts_fn=lambda: (LIVE, lambda m: m == "FlowWorks"), look_sha=lambda s: {},
                                now="2026-12-07T11:51:11Z", judge_fn=refused, binds=lambda b=binds: b)
    check("shadow: the FlowWorks set-down is filed", out[False].go and out[False].record["judge"]["binds"] is False, out[False])
    d = out[True]
    check("calibrated: refused at the door, exit 6", not d.go and d.rc == 6, d)
    check("calibrated: the refusal tells the run to fix it, names what is missing and the next act, and the way out",
          FG.FIXER in d.text and "each proof reads constants" in d.text and "Next: Rewrite the five proofs" in d.text
          and "--did-it" in d.text, d.text)
    check("calibrated: the refusal is recorded, so the run must resolve it before it ends",
          [r["id"] for r in lines_of(states[True])] == [REAL[26]["id"]], lines_of(states[True]))
    src = open(os.path.join(HERE, "cli.py"), encoding="utf-8").read()
    check("the real door passes the judge and its calibration to the gate",
          "judge_fn=_set_down_judge(), binds=_set_down_binds" in src)


def t_the_judge_is_told_no_spend():
    import set_down_judge as SJ
    ask, seen = fake_judge('{"verdict": "PASS", "missing": "", "next_act": ""}')
    SJ.judge(SD, transcript(os.path.join(scratch("spend"), "t.jsonl"), tx_rows()), [{"why": "x", "at": "t"}], ask=ask)
    p = seen["prompt"].lower()
    figure = r"\$\s?\d|\d[\d,.]*\s*(k |m )?(usd|dollars|weighted|tokens)|budget|spent|cost of|tokens? (left|used)"
    check("no spend figure in the prompt (a money spend, one of his acts, is no figure)", not re.search(figure, p),
          re.findall(r".{0,20}(?:%s).{0,20}" % figure, p))
    check("no --max-budget-usd in the call", "--max-budget-usd" not in " ".join(SJ.judge_argv()))


def t_the_judge_call_is_one_bare_model_call():
    import set_down_judge as SJ
    a = SJ.judge_argv()
    check("claude -p, no tools, no settings, strict MCP, no session kept", a[1] == "-p" and
          a[a.index("--tools") + 1] == "" and a[a.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in a
          and "--no-session-persistence" in a, a)
    check("the model from the environment", SJ.judge_argv(env={"RM_SET_DOWN_JUDGE_MODEL": "sonnet"})[
        SJ.judge_argv(env={"RM_SET_DOWN_JUDGE_MODEL": "sonnet"}).index("--model") + 1] == "sonnet" and
          a[a.index("--model") + 1] == "opus", a)
    src = open(os.path.join(HERE, "set_down_judge.py"), encoding="utf-8").read()
    check("names no account or host", not re.search(r"ANTHROPIC_BASE_URL\s*=|us\.anthropic|us-gov\.|claude-account use",
                                                     src))
    check("an empty folder", "TemporaryDirectory" in src and "cwd=" in src)


def t_waits_and_notes_bypass_the_filing_gate():
    fresh_cli("defer")
    win, _ = cli_env("defer", unit="")
    cli(win, "file", ID, "--for", "CONDUCTOR", "--title", "probe")
    env, _ = cli_env("defer")
    state = env["RM_DISPATCHER_STATE"]
    for verb, flags in (
        ("note", ("--text", "LEFT OPEN: the Conductor rules on the scope")),
        ("wait", ("--until", "2099-01-01", "--reason", "the Conductor picks the route")),
        ("block", ("--kind", "external", "--reason", "the Conductor picks the route")),
    ):
        rc, out = cli(env, verb, ID, *flags)
        check("%s writes its event" % verb, rc == 0 and any(
            e.get("event") == verb for e in events(env, ID)), (rc, out[-500:]))
    check("these acts record no filing refusals", not lines_of(state), lines_of(state))


def t_old_defers_do_not_leave_filing_refusals():
    state = scratch("old-defer")
    FG.record_refusal(UNIT, state, ID, "work", "task", "no evidence", door="file")
    FG.record_refusal(UNIT, state, ID, "note", None, "old defer", door="note")
    FG.record_refusal(UNIT, state, "OTHER", "wait", None, "old defer", door="wait")
    FG.record_resolution(UNIT, state, "filed", ID, door="note")
    FG.record_resolution(UNIT, state, "filed", ID, not_now={"door": "note", "reason": "old defer"})
    left = FG.unresolved(UNIT, state)
    check("old defer records neither add nor clear a filing refusal",
          len(left) == 1 and left[0]["door"] == "file", left)


def t_the_door_reads_the_run_facts_only_for_a_class_that_needs_them():
    calls = []

    def facts():
        calls.append(1)
        return LIVE, lambda m: m == "FlowWorks", None
    st = scratch("facts_need")
    for nn in (None, "no-tool: the bridge has no tool to read the pit cover's hit points", "maybe: something"):
        FG.at_door("file", "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "t", "bug", unit=UNIT, owner=False, program="",
                   not_now=nn, did_it=None, not_worth_it=None, state_dir=st, facts_fn=facts, look_sha=lambda s: {},
                   now="2026-11-24T00:00:00Z")
    check("no facts read for a set-down whose class reads none (%d reads)" % len(calls), not calls, len(calls))
    for nn in ("files-held: rm-detached-bench-other-run-2 edits cli.py", "other-mod: FlowWorks, the pit cover scene"):
        before = len(calls)
        d = FG.at_door("file", "RIMMANDRAKE_SOME_WORK_LEFT_HERE", "t", "bug", unit=UNIT, owner=False, program="",
                       not_now=nn, did_it=None, not_worth_it=None, state_dir=st, facts_fn=facts, look_sha=lambda s: {},
                       now="2026-11-24T00:00:00Z")
        check("facts read once for %s, and it files" % nn.split(":")[0], len(calls) == before + 1 and d.go, (calls, d))


def main():
    tests = (
        t_a_helper_work_ticket_with_no_evidence_is_refused,
        t_the_refusal_is_a_path_to_pass,
        t_evidence_of_a_known_class_files_the_ticket,
        t_an_unknown_class_is_refused,
        t_files_held_names_a_live_run,
        t_a_live_role_run_is_a_live_run,
        t_other_mod_names_a_mod_folder,
        t_other_mod_refuses_the_mod_of_the_run,
        t_a_run_mod_that_cannot_be_read_is_not_a_refusal,
        t_could_not_look_is_not_a_refusal,
        t_the_owner_and_the_conductor_are_never_refused,
        t_only_a_reminder_kind_passes_with_no_flag,
        t_a_program_is_never_refused,
        t_each_promise_of_the_page_has_its_test,
        t_the_door_calls_the_gate_before_it_writes,
        t_every_refusal_is_recorded,
        t_a_record_that_cannot_be_written_never_changes_the_refusal,
        t_filing_with_evidence_resolves_a_refusal,
        t_did_it_files_nothing_and_records_the_sha,
        t_a_sha_git_cannot_read_is_accepted_and_says_so,
        t_not_worth_it_files_nothing_and_records_why,
        t_one_way_at_a_time,
        t_unresolved_says_could_not_look,
        t_the_run_end_names_each_unresolved_refusal,
        t_the_stop_hook_keeps_the_run_until_each_refusal_is_resolved,
        t_the_file_door_refuses_records_and_writes_nothing,
        t_a_refusal_on_an_id_already_filed_resolves_with_evidence,
        t_per_ruling_alone_is_not_the_owner,
        t_the_spawn_door_has_the_same_gate,
        t_did_it_reads_git_at_the_door,
        t_each_program_that_files_names_itself,
        t_a_test_with_the_real_state_files_as_no_run,
        t_a_unit_a_test_inherited_from_its_run_is_no_run,
        t_fix_unknown_accepts_evidence_of_one_attempt,
        t_a_choice_between_known_fixes_is_refused,
        t_owner_act_names_an_act_not_a_conductor_call,
        t_a_held_game_is_not_a_reason,
        t_a_workaround_is_refused,
        t_a_set_down_that_did_not_look_is_refused,
        t_the_judge_reads_the_transcript_and_answers,
        t_each_judgment_starts_fresh_with_the_earlier_refusals,
        t_a_judge_that_cannot_answer_passes_the_set_down_and_says_so,
        t_a_codex_run_is_read_as_a_claude_run_is,
        t_an_agy_run_is_read_as_a_claude_run_is,
        t_the_judge_is_on_for_every_harness_run_and_off_for_a_bare_shell,
        t_an_agy_run_with_no_transcript_is_not_judged_by_guess,
        t_a_whole_job_of_codex_or_gemini_ends_naming_its_unresolved_refusals,
        t_the_judge_binds_only_when_calibrated,
        t_the_judge_is_told_no_spend,
        t_the_judge_call_is_one_bare_model_call,
        t_waits_and_notes_bypass_the_filing_gate,
        t_old_defers_do_not_leave_filing_refusals,
        t_the_door_reads_the_run_facts_only_for_a_class_that_needs_them,
    )
    for fn in tests:
        print(fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check("%s (raised %s: %s)" % (fn.__name__, type(e).__name__, str(e)[:300]), False)
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
