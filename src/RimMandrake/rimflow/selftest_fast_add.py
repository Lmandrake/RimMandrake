#!/usr/bin/env python3
"""selftest_fast_add.py - the fast add lane's promises (design/specs/2026-11-28-fast-add-lane/boundary.md).

The real fast_add.py runs against a fake mod record in a temporary root, a fake hold list and fake runners for the
ledger filing, ./publish and the launcher. Nothing here reads or writes the live ledger, the live hold list or a game.
"""
import atexit
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest_fast_add_")
atexit.register(shutil.rmtree, TMP, True)
SAID = "Fast add mode. Let's develop this capability for simple tickets like this to not clog the whole pipeline up."
DESIGN = ("Name: RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK\n"
          "Idea: a crate breaks under a pawn who is too heavy\n"
          "Bar: A crate breaks under a pawn who is too heavy for the crate, with a creak and a letter.\n"
          "Test: offline cases red on the present code; one kind A live scene PASS on the build, FAIL with the switch off\n"
          "Said-at: 9:05 AM PST 2026-11-28\n"
          "\n"
          "A crate holds a pawn up to a limit, one Mod Setting with a plain on/off switch. Over the limit, the crate "
          "breaks when the pawn sits, with a creak and a letter that names the pawn.\n")
# The rule sections of the pilot brief, D:\ClaudeWork\rimmandrake\conductor\briefs\ladder_weight_limit_20261128.md
# (read 2026-11-28): each needs its section in a lane brief. The key is a word that the lane's heading must hold.
PILOT_SECTIONS = {"The owner's words": ("owner's words", "user's words"),
                  "The design (the Conductor's, for you to build)": ("design",),
                  "The job": ("job",), "Acceptance test": ("acceptance test",),
                  "Another run works FlowWorks at this time": ("another run",),
                  "Rules that bind this job": ("rules that bind",), "How the run ends": ("how the run ends",)}


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL: " + msg)


def load():
    import importlib
    try:
        return importlib.import_module("fast_add")
    except ImportError as e:
        check(False, "fast_add.py cannot be imported: %s" % e)
        return None


FA = load()


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)


def wtext(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fake_root(name, stage="in_game", state="locked", version="0.1.0"):
    """-> a temporary repo root that holds one fake mod record, Crate."""
    root = os.path.join(TMP, name)
    shutil.rmtree(root, ignore_errors=True)
    v = os.path.join(root, "design", "concepts", "Crate", "version")
    wjson(os.path.join(v, "VERSION.json"), {"mod": "Crate", "version": version, "state": state})
    wjson(os.path.join(v, "stage_record.json"), {"mod": "Crate", "version": version, "stage": stage})
    wjson(os.path.join(v, "locked_bars.json"), {"mod": "Crate", "version": version, "ids": ["bar_old"]})
    wjson(os.path.join(v, "test_table.json"), {"mod": "Crate", "version": version, "tests": {}, "bars": []})
    wtext(os.path.join(v, "in_game", "early_rows.jsonl"), "")
    wtext(os.path.join(v, "in_game", "unrun.jsonl"), "")
    wtext(os.path.join(root, "src", "RimMandrake", "Crate", "walk_map.py"), "STATIONS = ['one', 'two']\n")
    wtext(os.path.join(root, "design_crate.md"), DESIGN)
    return root


class Runner:
    """A fake for every outside call: the ledger filing, ./publish, a ledger note and the launcher."""

    def __init__(self, launch_rc=0):
        self.calls = []
        self.launch_rc = launch_rc

    def __call__(self, argv, cwd=None):
        self.calls.append(list(argv))
        s = " ".join(argv)
        if "detached_helper.py" in s:
            return self.launch_rc, "DETACHED rm-detached-bench-crate-1 started"
        if "publish" in os.path.basename(argv[0]) or s.startswith("./publish"):
            return 0, "PUBLISHED abc1234"
        return 0, "PUBLISHED def5678"

    def of(self, word):
        return [c for c in self.calls if any(word in str(x) for x in c)]


def opened(root, holds=None, dry=False, runner=None, said=SAID, design=None, mod="Crate", advancing=None, **kw):
    """-> (result or None, refusal text or None, runner, stdout)."""
    runner = runner or Runner()
    out = io.StringIO()
    res = ref = None
    with contextlib.redirect_stdout(out):
        try:
            res = FA.open_fast_add(root, mod, said=said, design_path=design or os.path.join(root, "design_crate.md"),
                                   dry=dry, runner=runner, holds={} if holds is None else holds,
                                   advancing=[mod] if advancing is None else advancing,
                                   briefs_dir=os.path.join(root, "briefs"), runs=[], **kw)
        except FA.Refused as e:
            ref = str(e)
    return res, ref, runner, out.getvalue()


def ticket_of(runner):
    files = [c for c in runner.calls if len(c) > 2 and c[2] == "file"]
    return files


# ---- the promises -----------------------------------------------------------------------------------------------

def t_open_files_one_ticket_with_his_words():
    root = fake_root("files")
    res, ref, r, _ = opened(root)
    check(ref is None, "open refused a fake mod in the pipeline: %s" % ref)
    files = ticket_of(r)
    check(len(files) == 1, "open files one ticket (filed %d)" % len(files))
    if files:
        c = files[0]
        check(c[3] == "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK", "the ticket is the design's Name")
        check("--owner-said" in c and c[c.index("--owner-said") + 1] == SAID, "the filing carries his words verbatim")
        title = c[c.index("--title") + 1] if "--title" in c else ""
        check("too heavy for the crate" in title and "kind A live scene" in title,
              "the title holds the bar and the test: %r" % title[:160])
        eff = c[c.index("--effect") + 1] if "--effect" in c else ""
        check(eff == "cmd:python3 src/RimMandrake/rimflow/fast_add.py status %s" % c[3],
              "the outcome check is fast_add.py status <ID>: %r" % eff)


def t_open_writes_one_brief_with_words_design_and_bar():
    root = fake_root("brief")
    res, ref, r, _ = opened(root)
    briefs = os.listdir(os.path.join(root, "briefs")) if os.path.isdir(os.path.join(root, "briefs")) else []
    check(ref is None and len(briefs) == 1, "open writes one brief (%d; %s)" % (len(briefs), ref))
    if not briefs:
        return
    with open(os.path.join(root, "briefs", briefs[0]), encoding="utf-8") as f:
        text = f.read()
    check(res and res.get("brief") == os.path.join(root, "briefs", briefs[0]), "open returns the brief path")
    for want, what in ((SAID, "his words"), ("the crate breaks when the pawn sits", "the design paragraph"),
                       ("A crate breaks under a pawn who is too heavy for the crate", "the bar"),
                       ("FAIL with the switch off", "the test"), ("Crate 0.1.0", "the mod and its version"),
                       ("9:05 AM PST 2026-11-28", "when he said it")):
        check(want in text, "the brief holds %s" % what)
    left = re.findall(r"\{[A-Z_]+\}", text)
    check(not left, "the brief has no unfilled slot: %s" % left)


def t_open_asks_the_launcher_for_one_worker():
    root = fake_root("launch")
    res, ref, r, _ = opened(root)
    launches = r.of("detached_helper.py")
    check(len(launches) == 1, "open asks the launcher once (%d)" % len(launches))
    if launches:
        c = launches[0]
        check("launch" in c and c[c.index("--item") + 1] == "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK",
              "the launch is for the ticket")
        check(c[c.index("--brief-file") + 1] == (res or {}).get("brief"), "the launch is for the brief")
        check(r.calls.index(c) > r.calls.index(ticket_of(r)[0]), "the launch comes after the filing")
        check("--max-budget-usd" not in c, "the launch never passes --max-budget-usd")
    check((res or {}).get("unit") == "rm-detached-bench-crate-1", "open returns the run's unit: %r" % (res or {}).get("unit"))


def t_open_refuses_a_held_mod_and_names_the_lift():
    root = fake_root("held")
    hold = {"Crate": {"mod": "Crate", "date": "2026-11-16", "said": "stop the crate work"}}
    res, ref, r, _ = opened(root, holds=hold)
    check(ref is not None, "open refuses a held mod")
    check(ref is not None and "stop the crate work" in ref and "mod_owner_hold.py lift Crate" in ref,
          "the refusal quotes the hold and names the lift: %r" % (ref or "")[:200])
    check(not r.calls, "a refused open files, publishes and launches nothing (%d calls)" % len(r.calls))
    check(not os.path.isdir(os.path.join(root, "briefs")), "a refused open writes no brief")
    off = {"Crate": {"mod": "Crate", "control": True, "act": 7, "at_pacific": "9 AM", "said": "pipe off", "date": ""}}
    res, ref, r, _ = opened(root, holds=off)
    check(ref is not None and "pipe on Crate" in ref, "a pipe off row is refused with its way back: %r" % (ref or "")[:160])


def t_open_refuses_a_passed_version_and_writes_the_next_version_line():
    root = fake_root("passed", stage="passed")
    res, ref, r, _ = opened(root)
    check(ref is not None and "next version" in ref.lower(), "a passed version is refused toward the next version")
    p = os.path.join(root, "design", "concepts", "Crate", "version", "next_version", "README.md")
    body = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    check(SAID in body and "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK" in body,
          "the refusal writes the idea with his words on the next-version list")
    check(ref is not None and "next_version/README.md" in ref, "the refusal names the line it wrote")
    check(not ticket_of(r) and not r.of("detached_helper.py"), "a passed version files and launches nothing")
    res, ref2, r2, _ = opened(root, dry=True)
    body2 = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    check(ref2 is not None and body2 == body, "a dry run on a passed version writes no line")


def t_open_refuses_a_bar_with_a_number():
    root = fake_root("number")
    bad = DESIGN.replace("too heavy for the crate, with a creak", "over 110 kg, with a creak")
    wtext(os.path.join(root, "bad.md"), bad)
    res, ref, r, _ = opened(root, design=os.path.join(root, "bad.md"))
    check(ref is not None and "number" in ref and "Mod Setting" in ref, "a bar with a digit is refused: %r" % ref)
    tun = DESIGN.replace("A crate breaks under a pawn who is too heavy for the crate, with a creak and a letter.",
                         "The crate's market value and spawn rate are right.")
    wtext(os.path.join(root, "tun.md"), tun)
    res, ref, r2, _ = opened(root, design=os.path.join(root, "tun.md"))
    check(ref is not None and "tuning_number" in ref, "a bar that bar_rule reads as tuning is refused: %r" % ref)
    check(not r.calls and not r2.calls, "a refused bar files nothing")


def t_open_refuses_a_mod_not_in_the_pipeline():
    root = fake_root("designer", stage="designer", state="open: admitted; no locked design yet")
    res, ref, r, _ = opened(root)
    check(ref is not None and "Designer" in ref, "a mod at the Designer is refused toward the Designer: %r" % ref)
    root2 = fake_root("nomod")
    res, ref, r, _ = opened(root2, mod="Nowhere")
    check(ref is not None and "Nowhere" in ref and "not in the Maturation Pipeline" in ref,
          "a mod with no record is refused by name: %r" % ref)
    check(not r.calls, "a mod not in the pipeline files nothing")


def t_a_design_file_fault_of_form_is_repaired_or_handed_back():
    root = fake_root("form")
    no_idea = "\n".join(ln for ln in DESIGN.splitlines() if not ln.startswith(("Idea:", "Said-at:"))) + "\n"
    wtext(os.path.join(root, "noidea.md"), no_idea)
    res, ref, r, out = opened(root, design=os.path.join(root, "noidea.md"))
    check(ref is None, "a missing Idea: and Said-at: are repaired, not refused: %s" % ref)
    check("repaired" in out.lower(), "the repair is written as a note")
    rec = FA.read_record(root, "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK") if ref is None else {}
    check(bool((rec or {}).get("idea")), "the repaired idea is on the record")
    no_test = "\n".join(ln for ln in DESIGN.splitlines() if not ln.startswith("Test:")) + "\n"
    wtext(os.path.join(root, "notest.md"), no_test)
    res, ref, r, _ = opened(fake_root("form2"), design=os.path.join(root, "notest.md"))
    check(ref is not None and "Test:" in ref and "Name:" in ref, "a missing Test: is handed back with the form: %r" % ref)
    check(not r.calls, "a handed-back design file files nothing")


def t_a_dry_run_writes_and_launches_nothing():
    root = fake_root("dry")
    res, ref, r, out = opened(root, dry=True)
    check(ref is None, "a dry run is not refused: %s" % ref)
    check(not r.calls, "a dry run calls nothing outside (%s)" % r.calls)
    check(not os.path.isdir(os.path.join(root, "briefs")), "a dry run writes no brief file")
    check(not os.path.isdir(os.path.join(root, "infrastructure", "state", "fast_adds")), "a dry run writes no record")
    check(SAID in out and "detached_helper.py launch" in out and "cli.py file" in out,
          "a dry run prints the brief, the filing and the launch")


def t_a_second_fast_add_on_the_same_mod_is_accepted():
    root = fake_root("second")
    res, ref, r, _ = opened(root)
    second = DESIGN.replace("RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK",
                            "RIMMANDRAKE_PAINT_CRATE_LID_WITH_OWNER_MARK_SIGN")
    wtext(os.path.join(root, "second.md"), second)
    res2, ref2, r2, _ = opened(root, design=os.path.join(root, "second.md"))
    check(ref is None and ref2 is None, "a second fast add on the same mod is accepted (%s)" % ref2)
    text = open(res2["brief"], encoding="utf-8").read() if res2 else ""
    check("RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK" in text,
          "the second brief names the first fast add among the other runs on the mod")
    check(len(r2.of("detached_helper.py")) == 1, "the second fast add launches its own worker")


def five_parts(root, iid, skip=None):
    """Write all five parts for fast add `iid` on Crate, except `skip`."""
    import judge_certificate as JC
    v = os.path.join(root, "design", "concepts", "Crate", "version")
    tt = json.load(open(os.path.join(v, "test_table.json"), encoding="utf-8"))
    wtext(os.path.join(root, "src", "RimMandrake", "Crate", "CrateChecks.cs"), "// cases\n")
    off = {"id": "T_CRATE", "kind": "offline", "stage": "4-5", "file": "src/RimMandrake/Crate/CrateChecks.cs",
           "reads": ["src/RimMandrake/Crate/CrateChecks.cs"], "command": "true", "fast_add": iid}
    off["runs_today"] = {"ran": True, "rc": 0, "result": "PASS", "command": "true",
                         "build": JC.test_build(root, off) if skip != "offline" else "stale"}
    live = {"id": "sc_crate", "kind": "live_minimal", "stage": "6", "command": "python.exe crate.py", "fast_add": iid}
    tt["tests"] = {"T_CRATE": off, "sc_crate": live}
    wjson(os.path.join(v, "test_table.json"), tt)
    if skip != "live":
        with open(os.path.join(v, "in_game", "early_rows.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"item": iid, "test": "sc_crate", "verdict": "PASS", "outcome": "SUCCESS"}) + "\n")
    if skip != "bar":
        wjson(os.path.join(v, "locked_bars.json"), {"mod": "Crate", "version": "0.1.0", "ids": ["bar_old", "bar_crate"]})
    if skip != "station":
        wtext(os.path.join(root, "src", "RimMandrake", "Crate", "walk_map.py"),
              "STATIONS = ['one', 'two', 'crate']  # %s\n" % iid)
    FA.record(root, iid, bar_id="bar_crate", station="3", station_file="src/RimMandrake/Crate/walk_map.py",
              fix_sha="abcdef1234")


def tickets_with(sha):
    return lambda: {"RIMMANDRAKE_READ_FIX_%s_WITH_FRESH_EYES" % sha.upper()[:10]: ["src/x.py"]}


def status_of(root, iid, tickets):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc, lines, word = FA.status(root, iid, tickets=tickets, look_fn=lambda *args: False)
    return rc, lines, word


def t_status_is_not_done_while_a_part_is_missing():
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    for part, word in (("offline", "offline"), ("live", "live"), ("bar", "bar"), ("station", "station"),
                       ("reader", "fresh reader")):
        root = fake_root("part_" + part)
        opened(root)
        five_parts(root, iid, skip=part)
        rc, lines, _ = status_of(root, iid, (lambda: {}) if part == "reader" else tickets_with("abcdef1234"))
        miss = [ln for ln in lines if ln.startswith("MISSING")]
        check(rc == 1, "status is not done with the %s part missing (rc %s)" % (part, rc))
        check(len(miss) == 1 and word in miss[0].lower(), "status names the one missing part %s: %s" % (part, miss))
    root = fake_root("part_unrun")
    opened(root)
    five_parts(root, iid, skip="live")
    with open(os.path.join(root, "design", "concepts", "Crate", "version", "in_game", "unrun.jsonl"), "a") as f:
        f.write(json.dumps({"item": iid, "check": "sc_crate", "command": ""}) + "\n")
    rc, lines, _ = status_of(root, iid, tickets_with("abcdef1234"))
    check(rc == 1, "an UNRUN row without its command does not count")

    # A recorded FAIL or UNMEASURED live row in early_rows.jsonl must NOT count as done
    for tag, bad_row in (
        ("fail", {"item": iid, "test": "sc_crate", "verdict": "FAIL", "outcome": "MOD FAILURE"}),
        ("unmeasured", {"item": iid, "test": "sc_crate", "verdict": "UNMEASURED", "outcome": "COULD NOT LOOK"}),
    ):
        root_bad = fake_root("part_live_" + tag)
        opened(root_bad)
        five_parts(root_bad, iid, skip="live")
        FA.record(root_bad, iid, bar_id="bar_crate")
        # Clear station so word_of reflects live_pass vs offline_green directly
        rec_p = os.path.join(root_bad, FA.rec_rel(iid))
        rec_doc = json.load(open(rec_p, encoding="utf-8"))
        rec_doc["parts"].pop("station", None)
        rec_doc["parts"].pop("station_file", None)
        wjson(rec_p, rec_doc)
        with open(os.path.join(root_bad, "design", "concepts", "Crate", "version", "in_game", "early_rows.jsonl"), "a") as f:
            f.write(json.dumps(bad_row) + "\n")
        miss_bad, facts_bad = FA.parts(root_bad, FA.read_record(root_bad, iid))
        check(any(m.startswith("MISSING live:") for m in miss_bad),
              "a %s early_rows entry is still MISSING live: %s" % (tag, miss_bad))
        check(facts_bad["live_pass"] is False,
              "a %s early_rows entry never sets live_pass True: %s" % (tag, facts_bad))

    # A PASS followed by a newer FAIL in append-only early_rows.jsonl is NOT done (nor rescued by stale UNRUN)
    root_reg = fake_root("part_live_regressed")
    opened(root_reg)
    five_parts(root_reg, iid)
    with open(os.path.join(root_reg, "design", "concepts", "Crate", "version", "in_game", "early_rows.jsonl"), "a") as f:
        f.write(json.dumps({"item": iid, "test": "sc_crate", "verdict": "FAIL", "outcome": "MOD FAILURE"}) + "\n")
    with open(os.path.join(root_reg, "design", "concepts", "Crate", "version", "in_game", "unrun.jsonl"), "a") as f:
        f.write(json.dumps({"item": iid, "check": "sc_crate", "command": "python.exe crate.py"}) + "\n")
    rc, lines, _ = status_of(root_reg, iid, tickets_with("abcdef1234"))
    check(rc == 1 and any(ln.startswith("MISSING live:") for ln in lines),
          "a newer FAIL after an earlier PASS is NOT done (rc %s: %s)" % (rc, lines))

    # A FAIL followed by a newer PASS in early_rows.jsonl IS done and sets live_pass True
    root_fixed = fake_root("part_live_repaired")
    opened(root_fixed)
    five_parts(root_fixed, iid, skip="live")
    early_p = os.path.join(root_fixed, "design", "concepts", "Crate", "version", "in_game", "early_rows.jsonl")
    with open(early_p, "a") as f:
        f.write(json.dumps({"item": iid, "test": "sc_crate", "verdict": "FAIL", "outcome": "MOD FAILURE"}) + "\n")
        f.write(json.dumps({"item": iid, "test": "sc_crate", "verdict": "PASS", "outcome": "SUCCESS"}) + "\n")
    rc, lines, _ = status_of(root_fixed, iid, tickets_with("abcdef1234"))
    _, facts_fixed = FA.parts(root_fixed, FA.read_record(root_fixed, iid))
    check(rc == 0 and facts_fixed["live_pass"] is True,
          "a newer PASS after an earlier FAIL counts as done and live_pass (rc %s: %s)" % (rc, lines))

    # When two live rows belong to the fast add and only one passed, live_pass stays False
    root_two = fake_root("part_two_live")
    opened(root_two)
    five_parts(root_two, iid)
    tt_p = os.path.join(root_two, "design", "concepts", "Crate", "version", "test_table.json")
    tt_doc = json.load(open(tt_p, encoding="utf-8"))
    tt_doc["tests"]["sc_crate_2"] = {"id": "sc_crate_2", "kind": "live_minimal", "stage": "6",
                                     "command": "python.exe crate2.py", "fast_add": iid}
    wjson(tt_p, tt_doc)
    miss_two, facts_two = FA.parts(root_two, FA.read_record(root_two, iid))
    check(any(m.startswith("MISSING live:") for m in miss_two) and facts_two["live_pass"] is False,
          "partial live pass across multiple rows leaves live_pass False and MISSING live: %s %s" % (miss_two, facts_two))

    # An offline row with a blank command never counts as green
    root_blank = fake_root("part_blank_cmd")
    opened(root_blank)
    five_parts(root_blank, iid)
    tt_b = os.path.join(root_blank, "design", "concepts", "Crate", "version", "test_table.json")
    tt_b_doc = json.load(open(tt_b, encoding="utf-8"))
    tt_b_doc["tests"]["T_CRATE"]["command"] = "   "
    tt_b_doc["tests"]["T_CRATE"]["runs_today"]["command"] = "   "
    wjson(tt_b, tt_b_doc)
    rc_b, lines_b, _ = status_of(root_blank, iid, tickets_with("abcdef1234"))
    check(rc_b == 1 and any(ln.startswith("MISSING offline:") for ln in lines_b),
          "an offline row with a blank command is MISSING offline (rc %s: %s)" % (rc_b, lines_b))


def t_status_is_done_when_all_five_parts_hold():
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    root = fake_root("done")
    opened(root)
    five_parts(root, iid)
    rc, lines, word = status_of(root, iid, tickets_with("abcdef1234"))
    check(rc == 0, "status is done when all five parts hold (rc %s: %s)" % (rc, lines))
    check(word.startswith("at your walk as station 3"), "the state word names the station: %r" % word)
    rc, lines, _ = FA.status(root, iid, tickets=lambda: {})
    check(rc == 2 and "sealed fresh read" in lines[0], "an unreadable fix is UNMEASURED (rc %s: %s)" % (rc, lines))
    rc, lines, _ = FA.status(root, iid, tickets=tickets_with("abcdef1234"))
    check(rc == 0, "the legacy ticket still counts when its sealed record is unavailable (rc %s: %s)" % (rc, lines))
    root = fake_root("done_unrun")
    opened(root)
    five_parts(root, iid, skip="live")
    with open(os.path.join(root, "design", "concepts", "Crate", "version", "in_game", "unrun.jsonl"), "a") as f:
        f.write(json.dumps({"item": iid, "check": "sc_crate", "command": "python.exe crate.py --scene crate"}) + "\n")
    rc, lines, word = status_of(root, iid, tickets_with("abcdef1234"))
    check(rc == 0, "a live row UNRUN with its command counts (rc %s: %s)" % (rc, lines))


def t_status_of_an_unknown_fast_add_could_not_look():
    root = fake_root("unknown")
    rc, lines, _ = status_of(root, "RIMMANDRAKE_NEVER_OPENED_ANY_FAST_ADD", lambda: {})
    check(rc == 2 and any("no record" in ln for ln in lines), "an unknown fast add could not look (rc %s)" % rc)
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    opened(root)
    with open(os.path.join(root, "design", "concepts", "Crate", "version", "test_table.json"), "w") as f:
        f.write("{ not json")
    rc, lines, _ = status_of(root, iid, lambda: {})
    check(rc == 2, "an unreadable test table could not look, never not done (rc %s)" % rc)

    def boom():
        raise OSError("the ledger is gone")
    root2 = fake_root("unknown2")
    opened(root2)
    five_parts(root2, iid)
    rc, lines, _ = status_of(root2, iid, boom)
    check(rc == 2, "an unreadable ledger could not look (rc %s)" % rc)
    import judge_certificate as JC
    v = os.path.join(root2, "design", "concepts", "Crate", "version", "test_table.json")
    tt = json.load(open(v, encoding="utf-8"))
    tt["tests"]["T_CRATE"]["command"] = "sleep 5"
    wjson(v, tt)
    old, JC.RUN_TIMEOUT_S = JC.RUN_TIMEOUT_S, 0.3
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc, lines, _ = FA.status(root2, iid, run=True, tickets=tickets_with("abcdef1234"))
    finally:
        JC.RUN_TIMEOUT_S = old
    check(rc == 2 and any("hang guard" in ln for ln in lines),
          "an offline row that passes its hang guard under --run could not look, never red (rc %s: %s)" % (rc, lines))


def t_status_run_could_not_start_offline_runner():
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    root = fake_root("missing_runner")
    opened(root)
    five_parts(root, iid)
    path = os.path.join(FA.vdir(root, "Crate"), "test_table.json")
    with open(path, encoding="utf-8") as f:
        table = json.load(f)
    runner = "selftest-fast-add-missing-offline-runner"
    table["tests"]["T_CRATE"]["command"] = runner
    wjson(path, table)
    rc, lines, _ = FA.status(root, iid, run=True, tickets=tickets_with("abcdef1234"),
                             look_fn=lambda *args: False)
    check(rc == 2 and "T_CRATE" in lines[0] and runner in lines[0],
          "a missing offline runner could not look and names the row and runner (rc %s: %s)" % (rc, lines))


def t_adopt_takes_a_live_ticket_without_a_launch():
    root = fake_root("adopt")
    r = Runner()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        FA.adopt(root, "RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH", "Crate",
                 idea="a ladder breaks under a creature that is too heavy", bar="A ladder breaks.", said=SAID,
                 runner=r)
    rec = FA.read_record(root, "RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH")
    check(rec is not None and rec.get("mod") == "Crate" and rec.get("adopted"), "adopt writes the lane's record")
    check(not ticket_of(r) and not r.of("detached_helper.py"), "adopt files nothing and launches nothing")
    rc, lines, word = status_of(root, "RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH", lambda: {})
    check(rc == 1 and word == "building", "an adopted fast add with no parts reads building (%s, %r)" % (rc, word))


def t_stop_records_why_and_sends_the_idea_on():
    root = fake_root("stop")
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    opened(root)
    r = Runner()
    with contextlib.redirect_stdout(io.StringIO()):
        FA.stop(root, iid, "it needs new art for a broken crate", runner=r)
    rec = FA.read_record(root, iid)
    check(rec and rec.get("stopped", {}).get("why") == "it needs new art for a broken crate", "stop records why")
    notes = [c for c in r.calls if len(c) > 2 and c[2] == "note"]
    check(len(notes) == 1 and "it needs new art" in " ".join(notes[0]), "stop writes the reason on the ticket")
    p = os.path.join(root, "design", "concepts", "Crate", "version", "next_version", "README.md")
    body = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    check(iid in body and SAID in body and "it needs new art" in body, "stop writes the idea on the next-version list")
    rc, lines, word = status_of(root, iid, lambda: {})
    check(word.startswith("stopped"), "a stopped fast add reads stopped: %r" % word)


def t_the_page_shows_each_open_fast_add_in_one_line():
    root = fake_root("page")
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    opened(root)
    lines = FA.page_lines(root, "Crate")
    check(len(lines) == 1 and "a crate breaks under a pawn who is too heavy" in lines[0] and "building" in lines[0],
          "the page line holds the idea and its state: %s" % lines)
    five_parts(root, iid, skip="reader")
    lines = FA.page_lines(root, "Crate")
    check(len(lines) == 1 and "at your walk as station 3" in lines[0], "the page line follows the state: %s" % lines)
    check(not re.search(r"token|spend|\$|usd", " ".join(lines), re.I), "the page line holds no spend figure")
    import maturation_now as MN
    d = MN.gather(root, live=False)
    md = "\n".join(MN.one_line_md(d))
    check("Fast add: a crate breaks under a pawn who is too heavy" in md,
          "MATURATION_NOW shows the fast add under its mod: %s" % md[:400])
    import datetime as DT
    html = MN.build(d, DT.datetime.fromtimestamp(d["now"], DT.timezone.utc))[1]
    check("a crate breaks under a pawn who is too heavy" in html, "the HTML page shows the fast add too")


def t_the_brief_holds_every_rule_section_of_the_pilot():
    root = fake_root("sections")
    res, ref, r, _ = opened(root)
    text = open(res["brief"], encoding="utf-8").read() if res else ""
    heads = [h.lower() for h in re.findall(r"^## (.+)$", text, re.M)]
    for pilot, keys in PILOT_SECTIONS.items():
        check(any(k in h for k in keys for h in heads), "the lane brief has the pilot section %r (heads %s)" % (pilot, heads))
    check(any("not small" in h for h in heads), "the lane brief has the section on an idea that is not small")


def t_the_template_holds_no_spend_figure():
    with open(os.path.join(HERE, "roles", "fast_add.md"), encoding="utf-8") as f:
        tpl = f.read()
    rx = re.compile(r"\$\s?\d|\busd\b|budget|spend cap|\bcap\b|remaining|tokens? (left|spent)", re.I)
    check(not rx.search(tpl), "the template states no spend: %r" % (rx.search(tpl).group(0) if rx.search(tpl) else ""))
    root = fake_root("spend")
    res, ref, r, _ = opened(root)
    text = open(res["brief"], encoding="utf-8").read() if res else "x"
    check(res and not rx.search(text), "the brief states no spend")


def check_limits_match_store():
    """The boundary page's LIMITS section names the live control store setting ticket_lane.opus_cap_usd (not the
    migrated list_dispatch.json key), matching fast_add.opus_cap()."""
    import control_settings as S
    page = open(os.path.join(REPO, "design", "specs", "2026-11-28-fast-add-lane", "boundary.md"), encoding="utf-8").read()
    limits = page.split("## LIMITS", 1)[1].split("## ", 1)[0]
    check("ticket_lane.opus_cap_usd" in limits and "list_dispatch.json" not in limits,
          "boundary.md LIMITS names ticket_lane.opus_cap_usd in the control store, not list_dispatch.json")
    check(FA.opus_cap() == S.setting("ticket_lane.opus_cap_usd"),
          "fast_add.opus_cap() reads control_settings.setting('ticket_lane.opus_cap_usd')")


def t_a_flagged_fixed_path_owes_no_read():
    """RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND (2026-12-12): the fix d75bc392228 changed four FlowWorks files that
    earlier reads had FLAGGED; `fresh_reader.py read` reads a flagged file no more ("No paths need a fresh read"), while the
    fast add's seal check asked only for completed reads, so the fast add could never read done. The seal check asks the
    reader's own decider (fresh_reader.read_owed)."""
    import fresh_reader as FR
    saved = (FR.beside.published_sha, FR.beside.git, FR.read_owed)
    try:
        FR.beside.published_sha = lambda root, sha: "f" * 40
        FR.beside.git = lambda root, *a: "src/M/Source/A.cs\0src/M/Source/B.cs\0"
        FR.read_owed = lambda root, sha, paths: []
        check(FA._sealed_look(TMP, "abc", "M") is True, "no changed code path owes a read: the fix reads sealed")
        FR.read_owed = lambda root, sha, paths: [paths[0]]
        check(FA._sealed_look(TMP, "abc", "M") is False, "a changed code path that owes a read: not sealed")
    finally:
        FR.beside.published_sha, FR.beside.git, FR.read_owed = saved



def t_open_carries_routed_effort_to_whole_worker():
    from unittest.mock import patch
    import whole_jobs as WJ
    import codex_lane as CL
    iid = "RIMMANDRAKE_BREAK_CRATE_UNDER_HEAVY_SITTER_WITH_CREAK"
    omitted = object()
    for provider in ("Codex", "Gemini"):
        for host in (WJ.ARCH, WJ.STEVE):
            for effort in (omitted, None, "high"):
                tag = "omitted" if effort is omitted else str(effort)
                root = fake_root("route_%s_%s_%s" % (provider, host, tag))
                route = {"bound": True, "provider": provider, "model": "model-fixture", "machine": WJ.ARCH}
                if effort is not omitted:
                    route["effort"] = effort
                expected_effort = None if effort is omitted else effort
                reply = {"decision": "queued", "unit": "rm-whole-fixture"}
                runner = Runner()
                filed_at_send = []

                def record_send(*args, **kwargs):
                    filed_at_send.append(len(ticket_of(runner)))
                    return reply

                with patch.object(FA, "route_fast_add", return_value=route), \
                        patch.object(FA, "opus_cap", return_value=1), \
                        patch.object(FA, "fresh_judge", return_value="isolated judge instructions"), \
                        patch.object(WJ, "local_host", return_value=host), \
                        patch.object(CL, "send", side_effect=record_send) as send, \
                        patch.object(WJ, "request", side_effect=record_send) as request:
                    # No whole_send fake: exercise the real default sender and its actual signature.
                    result, refusal, runner, _ = opened(root, runner=runner, model="model-fixture")
                    check(refusal is None and result["unit"] == reply["unit"], "whole route returns one worker")
                    check(len(ticket_of(runner)) == 1 and not runner.of("detached_helper.py"),
                          "whole route files once and reaches no detached launcher")
                    check(send.call_count + request.call_count == 1, "whole route sends once")
                    check(filed_at_send == [1], "whole route sends after the ticket is filed")
                    if host == WJ.ARCH:
                        sent = send.call_args.kwargs
                        check(iid in send.call_args.args or iid in sent.values(),
                              "local route sends the filed ticket")
                        check(sent["provider"] == provider.lower() and sent["model"] == route["model"],
                              "local route preserves provider and model")
                    else:
                        check(request.call_args.args[:2] == (WJ.ARCH, "send"), "remote asks the coordinator")
                        sent = request.call_args.args[2]
                        check(iid in sent.values(), "remote route sends the filed ticket")
                        check(sent["provider"] == provider.lower() and sent["model"] == route["model"],
                              "remote route preserves provider and model")
                    check(sent.get("effort") == expected_effort and (expected_effort is not None or "effort" not in sent),
                          "routed explicit effort preserved; unspecified effort leaves downstream default")
    # Existing callers omit the argument entirely: retain the same downstream shape for each host.
    for host in (WJ.ARCH, WJ.STEVE):
        with patch.object(WJ, "local_host", return_value=host), \
                patch.object(CL, "send", return_value={}) as send, \
                patch.object(WJ, "request", return_value={}) as request:
            WJ.send("RIMMANDRAKE_EXISTING_WHOLE_CALL", "codex")
            sent = send.call_args.kwargs if host == WJ.ARCH else request.call_args.args[2]
            check("effort" not in sent, "omitted effort preserves downstream defaults")


def main():
    try:
        if FA is None:
            print("FAIL %d" % len(FAILS))
            return 1
        t_open_carries_routed_effort_to_whole_worker()
        t_open_files_one_ticket_with_his_words()
        t_open_writes_one_brief_with_words_design_and_bar()
        t_open_asks_the_launcher_for_one_worker()
        t_open_refuses_a_held_mod_and_names_the_lift()
        t_open_refuses_a_passed_version_and_writes_the_next_version_line()
        t_open_refuses_a_bar_with_a_number()
        t_open_refuses_a_mod_not_in_the_pipeline()
        t_a_design_file_fault_of_form_is_repaired_or_handed_back()
        t_a_dry_run_writes_and_launches_nothing()
        t_a_second_fast_add_on_the_same_mod_is_accepted()
        t_status_is_not_done_while_a_part_is_missing()
        t_status_is_done_when_all_five_parts_hold()
        t_status_of_an_unknown_fast_add_could_not_look()
        t_a_flagged_fixed_path_owes_no_read()
        t_status_run_could_not_start_offline_runner()
        t_adopt_takes_a_live_ticket_without_a_launch()
        t_stop_records_why_and_sends_the_idea_on()
        t_the_page_shows_each_open_fast_add_in_one_line()
        t_the_brief_holds_every_rule_section_of_the_pilot()
        t_the_template_holds_no_spend_figure()
        check_limits_match_store()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
