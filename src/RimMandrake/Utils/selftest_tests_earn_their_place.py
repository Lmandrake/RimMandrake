#!/usr/bin/env python3
"""selftest_tests_earn_their_place.py -- the promises of design/specs/2026-12-11-tests-earn-their-place/boundary.md.

Part 1, style lints first at the door: the style door (style_door.py, publish.style_gate) judges the change's own files
before any other check and with no deadline; a fault refuses as a fault of form with a REPAIR line; a lint row read
green on the change is not run again at that door; a lint whose own code or list the change edits is owed its whole-tree
row, never deferred. The danger: 30 of the 38 form-lint breaks of 2026-12-04..11 whose culprit was bisected landed with
the lint deferred by the door's budget fit, and each held the last-verified pointer (the page's evidence).

Part 2, one fault, one red: a style fault in the tree is a red of its lint's whole-tree run alone; each lint's selftest
reads fixtures and planted faults and stays green with the fault in the tree.

Offline: a shared sparse clone of this repo's HEAD, with this working tree's style door and lints laid over it, stands in
for a candidate. Exit 0 = every case passes, 1 = a case failed.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
_OWN_RM_ROOT = tempfile.mkdtemp(prefix="tests-earn-root-")
os.environ["PUBLISH_RM_ROOT"] = _OWN_RM_ROOT
atexit.register(shutil.rmtree, _OWN_RM_ROOT, True)
import publish as P  # noqa: E402
import style_door as SD  # noqa: E402

P.RM_ROOT = os.environ["PUBLISH_RM_ROOT"]
BAD = []
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]


def check(ok, what, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  -- %s" % (str(got)[-900:],)))
    if not ok:
        BAD.append(what)


def git(cwd, *a):
    return subprocess.run(GIT + list(a), cwd=cwd, capture_output=True, text=True, check=True, timeout=600).stdout.strip()


# the working tree's own style door and lints (and what they read), laid over the fixture: the test judges this code
LAID = ["src/RimMandrake/Utils/style_door.py", "src/RimMandrake/Utils/launch_permissions.py",
        "src/RimMandrake/rimflow/effort.py", "src/RimMandrake/rimflow/job_title.py", "src/RimMandrake/rimflow/selftest_no_bare_cuts.py",
        "src/RimMandrake/Utils/time_budget_lint.py", "src/RimMandrake/Utils/time_budget.py",
        "src/RimMandrake/Utils/time_budgets.json", "src/RimMandrake/Utils/call_deadline_lint.py",
        "src/RimMandrake/Utils/call_deadline_allowlist.json", "src/RimMandrake/Utils/failure_counter_lint.py",
        "src/RimMandrake/Utils/failure_counter_list.json", "src/RimMandrake/Utils/boundary_check.py",
        "src/RimMandrake/Utils/shared_lists.py", "src/RimMandrake/Utils/selftest_tests_earn_their_place.py",
        "src/RimMandrake/Utils/boundary_pages.d/2026-12-11-tests-earn-their-place.boundary.md.json",
        "src/RimMandrake/rimflow/bare_cuts_lint.py", "src/RimMandrake/Utils/selftest_call_deadline_lint.py",
        "src/RimMandrake/Utils/selftest_time_budget_lint.py", "src/RimMandrake/Utils/selftest_failure_counter_lint.py",
        "src/RimMandrake/Utils/selftest_boundary_check.py", "src/RimMandrake/Utils/publish_tree_checks.json",
        "src/RimMandrake/Utils/lint_def_existence.py", "src/RimMandrake/Utils/lint_def_existence.baseline.json",
        "src/RimMandrake/Utils/trap_lint.py", "src/RimMandrake/Utils/trap_lint_baseline.json",
        "src/RimMandrake/Utils/proof_restore_check.py", "src/RimMandrake/Utils/selftest_tests_read_no_live_settings.py",
        "src/RimMandrake/rimflow/selftest_retired_era_gone.py", "src/RimMandrake/rimflow/selftest_retired_word_gone.py",
        "src/RimMandrake/rimflow/era_text.py", "src/RimMandrake/Utils/selftest_one_path_seam.py",
        "src/RimMandrake/Utils/selftest_source_escapes.py", "src/RimMandrake/rimflow/work_starters.py"]
# each lint: its fixture selftest and its whole-tree run (the lint's own row)
ONE_RED = [("bare cuts", "src/RimMandrake/rimflow/selftest_no_bare_cuts.py", ["src/RimMandrake/rimflow/bare_cuts_lint.py"]),
           ("time budget", "src/RimMandrake/Utils/selftest_time_budget_lint.py",
            ["src/RimMandrake/Utils/time_budget_lint.py"]),
           ("call deadline", "src/RimMandrake/Utils/selftest_call_deadline_lint.py",
            ["src/RimMandrake/Utils/call_deadline_lint.py"]),
           ("failure counter", "src/RimMandrake/Utils/selftest_failure_counter_lint.py",
            ["src/RimMandrake/Utils/failure_counter_lint.py"]),
           ("boundary check", "src/RimMandrake/Utils/selftest_boundary_check.py",
            ["src/RimMandrake/Utils/boundary_check.py"])]
PAGE = "design/specs/2026-12-11-tests-earn-their-place/boundary.md"
# the plants go into a pipeline file each lint scans (a new file is outside the time budget lint's scope until it is
# registered as a pipeline file: its own rule)
PLANT = "src/RimMandrake/Utils/publish.py"
PLANTED = ('\n\ndef planted_style(s, fails):\n'
           '    note = s[:600]\n'                                       # bare cut
           '    subprocess.run(["git", "status"], timeout=37)\n'        # a time budget with no danger
           '    subprocess.run(["git", "log"])\n'                       # a call with no deadline
           '    if fails >= MAX_TRIES:\n'                               # an unclassed failure counter
           '        return note\n')
CLEAN = ('\n\ndef planted_style(s, fails):\n'
         '    note = s[:600]  # cut-ok: a display line\n'
         '    subprocess.run(["git", "status"], timeout=time_budget.CALL_S)\n'
         '    return note\n')


@contextlib.contextmanager
def fixture():
    """-> a git repo: a sparse shared clone of HEAD with the working tree's style door laid over it, committed."""
    room = tempfile.mkdtemp(prefix="tests-earn-")
    try:
        fx = os.path.join(room, "fx")
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", REPO, fx], check=True, timeout=600)
        git(fx, "sparse-checkout", "set", "--no-cone", *P.STYLE_TREE)
        git(fx, "checkout", "-q", "-B", "work", "HEAD")
        for rel in LAID + [PAGE]:
            src = os.path.join(REPO, rel)
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(os.path.join(fx, rel)), exist_ok=True)
                shutil.copy(src, os.path.join(fx, rel))
        git(fx, "add", "-f", "--sparse", *[p for p in LAID + [PAGE] if os.path.isfile(os.path.join(fx, p))])
        git(fx, "commit", "-q", "--allow-empty", "-m", "base: the working tree's style door")
        yield fx
    finally:
        shutil.rmtree(room, ignore_errors=True)


def commit(fx, files):
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(fx, rel)), exist_ok=True)
        with open(os.path.join(fx, rel), "w", encoding="utf-8") as f:
            f.write(text)
    git(fx, "add", "-f", "--sparse", *files)
    git(fx, "commit", "-q", "-m", "change")
    return git(fx, "rev-parse", "HEAD")


def gate(fx, rev, changed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            return P.style_gate(fx, rev, changed, True), None, buf.getvalue()
        except P.Refuse as e:
            return None, e, buf.getvalue()


def t_style_lints_judge_the_changes_own_files():
    with fixture() as fx:
        base = open(os.path.join(fx, PLANT), encoding="utf-8").read()
        rev = commit(fx, {PLANT: base + PLANTED})
        got, err, out = gate(fx, rev, [PLANT])
        text = str(err)
        for lint in ("bare cuts", "time budget", "call deadline", "failure counter"):
            check(err is not None and ("REPAIR: %s: %s" % (lint, PLANT)) in text,
                  "style-lints-judge-the-changes-own-files: a planted %s in the changed file is a REPAIR line naming it"
                  % lint, text or out)
        check(err is not None and ":%d:" % (len(base.splitlines()) + 4) in text and ":%d " % (len(base.splitlines()) + 6) in text,
              "style-lints-judge-the-changes-own-files: the REPAIR lines name the planted lines", text)
        # the same faults in a file this change does not edit are not this change's
        rev2 = commit(fx, {"design/specs/2026-12-11-tests-earn-their-place/note.md": "a note\n"})
        got, err, out = gate(fx, rev2, ["design/specs/2026-12-11-tests-earn-their-place/note.md"])
        check(err is None and got is not None, "style-lints-judge-the-changes-own-files: a fault in an unchanged file is "
              "not read; a change to a page only is green", (err, out))
        rev3 = commit(fx, {PLANT: base + CLEAN})
        got, err, out = gate(fx, rev3, [PLANT])
        check(err is None and got and "src/RimMandrake/Utils/time_budget_lint.py" in got["judged"],
              "style-lints-judge-the-changes-own-files: a marked cut, a named budget and a bounded call stay green, and "
              "each lint read green is judged", (err, got, out))
        page = open(os.path.join(fx, PAGE), encoding="utf-8").read()
        rev4 = commit(fx, {PAGE: page.replace("## Promises\n", "## Promises\n\n- **a-promise-nobody-tested.** x.\n", 1)})
        got, err, out = gate(fx, rev4, [PAGE])
        check(err is not None and "REPAIR: boundary check: %s" % PAGE in str(err) and "a_promise_nobody_tested" in str(err),
              "style-lints-judge-the-changes-own-files: a promise added to a page with no test is refused", (err, out))
        git(fx, "reset", "-q", "--hard", rev3)
        tests = "src/RimMandrake/Utils/selftest_tests_earn_their_place.py"
        body = open(os.path.join(fx, tests), encoding="utf-8").read()
        cut = "".join(body.rsplit(" t_a_style_red_touches_no_mod_stage,", 1))     # the run of it in main()
        rev5 = commit(fx, {tests: cut}) if cut != body else None
        got, err, out = gate(fx, rev5, [tests]) if rev5 else (None, None, "the plant did not apply")
        check(err is not None and "a-style-red-touches-no-mod-stage" in str(err),
              "style-lints-judge-the-changes-own-files: an edit of a page's tests file alone reads that page", (err, out))
        import json as _json
        listed = _json.load(open(os.path.join(fx, "src/RimMandrake/Utils/failure_counter_list.json")))["counters"]
        gone = sorted({k.split("::", 1)[0] for k in listed if os.path.isfile(os.path.join(fx, k.split("::", 1)[0]))})[0]
        git(fx, "rm", "-q", "--sparse", gone)
        git(fx, "commit", "-q", "-m", "remove a listed file")
        got, err, out = gate(fx, git(fx, "rev-parse", "HEAD"), [gone])
        check(err is not None and "stale entry of failure_counter_list.json" in str(err) and gone in str(err),
              "style-lints-judge-the-changes-own-files: removing a file leaves its counter list entries stale: refused",
              (err, out))
        # a call the change bounds leaves its allowlist entry: slack of the change's own file is refused at the door
        allow_rel = "src/RimMandrake/Utils/call_deadline_allowlist.json"
        allow = _json.load(open(os.path.join(fx, allow_rel)))
        allow["calls"][PLANT + "::planted_style::run"] = 1
        git(fx, "reset", "-q", "--hard", rev3)
        commit(fx, {allow_rel: _json.dumps(allow, indent=1) + "\n",
                    PLANT: base + PLANTED.replace("    if fails >= MAX_TRIES:\n        return note\n", "    return note\n")})
        rev6 = commit(fx, {PLANT: base + CLEAN})
        got, err, out = gate(fx, rev6, [PLANT])
        check(err is not None and "allowlist slack %s::planted_style::run" % PLANT in str(err),
              "style-lints-judge-the-changes-own-files: a call the change bounds leaves allowlist slack: refused", (err, out))
        # a page whose registered tests file lies outside the lint tree (bridgetools/) is read whole: the 2026-12-13 door
        # refused a page edit as UNREADABLE because the sparse tree held the page and not its tests file
        far = "design/specs/2026-11-23-bridge-v2/boundary.md"
        git(fx, "reset", "-q", "--hard", rev3)
        rev7 = commit(fx, {far: open(os.path.join(fx, far), encoding="utf-8").read() + "\nA note.\n"})
        got, err, out = gate(fx, rev7, [far])
        check(err is None and got is not None,
              "style-lints-judge-the-changes-own-files: a page whose tests file lies outside the lint tree is read, "
              "not refused as unreadable", (err, out))


def t_a_census_lint_judges_the_changed_files():
    """style-lints-judge-the-changes-own-files, the def dump lint (lint_def_existence.py; its row reads src/*.py, so a
    whole-tree run was one more check for the budget to defer): the door of 86338f6e63 deferred that row with 57 others,
    and its WreckedMachines art script that read the def dump went red on main. The style door reads the changed .py
    files with the lint's own rules, before every other check and with no deadline."""
    script = "src/RimMandrake/WreckedMachines/art_source/Redraw_x/stage_probe.py"
    with fixture() as fx:
        rev = commit(fx, {script: 'import os\nDUMP = os.path.join("D:/RimTest", "DefDump", "ThingDef.xml")\n'})
        got, err, out = gate(fx, rev, [script])
        check(err is not None and "REPAIR: def dump: %s" % script in str(err),
              "a changed file outside the lint tree that reads the def dump is a REPAIR line naming it", (err, out))
        rev2 = commit(fx, {script: "import game_defs\nprint(game_defs.in_game('ThingDef', 'Steel'))\n"})
        got, err, out = gate(fx, rev2, [script])
        check(err is None and got and "src/RimMandrake/Utils/lint_def_existence.py" in got["judged"],
              "a changed file that asks game_defs is green, and the whole-tree row is judged on the change",
              (err, got, out))
        rev3 = commit(fx, {"src/RimMandrake/Utils/lint_def_existence.baseline.json":
                           open(os.path.join(fx, "src/RimMandrake/Utils/lint_def_existence.baseline.json")).read() + "\n"})
        got, err, out = gate(fx, rev3, ["src/RimMandrake/Utils/lint_def_existence.baseline.json"])
        check(err is None and got and "src/RimMandrake/Utils/lint_def_existence.py" in got["whole"],
              "a change to the lint's own list owes its whole-tree row", (err, got, out))


def t_the_trap_lint_judges_the_changed_files():
    """style-lints-judge-the-changes-own-files, the trap lint: a whole-tree parse of every tracked script took 27 s at each
    Python-touching door (796b998b42). The style door reads the changed scripts and the case twins they take part in; the
    whole-tree row is nightly_only, and a change to the lint's baseline owes it at the door."""
    script = "src/RimMandrake/WreckedMachines/art_source/Redraw_x/wait_probe.py"
    T = "src/RimMandrake/Utils/trap_lint.py"
    with fixture() as fx:
        rev = commit(fx, {script: 'import subprocess\nsubprocess.run(["pgrep", "-f", "wait_probe.py"])\n'})
        got, err, out = gate(fx, rev, [script])
        check(err is not None and "REPAIR: trap: %s:2: pgrep-f-self" % script in str(err),
              "a changed script with a planted trap is a REPAIR line naming its rule and line", (err, out))
        rev2 = commit(fx, {script: 'import subprocess\nsubprocess.run(["pgrep", "-A", "-f", "wait_probe.py"])\n'})
        got, err, out = gate(fx, rev2, [script])
        check(err is None and got and T in got["judged"], "its clean twin is green, and the row is judged on the change",
              (err, got, out))
        twin = "src/RimMandrake/utils/twin_probe.py"
        rev3 = commit(fx, {twin: "x = 1\n"})
        got, err, out = gate(fx, rev3, [twin])
        check(err is not None and "REPAIR: trap: src/RimMandrake/Utils: case-twin-paths" in str(err),
              "an added path that differs from a tracked one only by case is a REPAIR line", (err, out))
        base = "src/RimMandrake/Utils/trap_lint_baseline.json"
        rev4 = commit(fx, {base: open(os.path.join(fx, base)).read() + "\n"})
        got, err, out = gate(fx, rev4, [base])
        check(err is None and got and T in got["whole"], "a change to the lint's baseline owes its whole-tree row",
              (err, got, out))
    rows = {c["test"]: c for c in json.load(open(os.path.join(REPO, P.TREE_CHECKS)))["checks"]}
    check(rows[T].get("nightly_only") and T not in [c["test"] for c in P.tree_selection(REPO, [script], {"checks": [rows[T]]})],
          "the whole-tree trap row is nightly_only: no door or tip check selects it", rows[T])


def t_whole_tree_audits_judge_the_changed_files():
    """style-lints-judge-the-changes-own-files, the two whole-tree audits that cost the most door seconds (2026-12-14..20:
    proof_restore 28 s at 482 doors, live settings 17 s at 646): the style door reads the changed proof or test with the
    audit's own scanner, and the audit's row is selected only by its own files (and runs whole in the nightly)."""
    proof = "src/RimMandrake/WreckedMachines/proof/restore_probe.py"
    test = "src/RimMandrake/WreckedMachines/selftest_settings_probe.py"
    leak = 'def run(b):\n    b.call("jawa/mod_settings_field", action="set", field="enabled", value="false")\n'
    kept = ('def run(b):\n    prior = b.call("jawa/mod_settings_field", action="get", field="enabled")\n    try:\n'
            '        b.call("jawa/mod_settings_field", action="set", field="enabled", value="false")\n    finally:\n'
            '        b.call("jawa/mod_settings_field", action="set", field="enabled", value=prior)\n')
    live = 'from pathlib import Path\nHERE = Path(__file__).parent\nopen(HERE / "list_dispatch.json")\n'
    fixture_read = 'from pathlib import Path\nHERE = Path(__file__).parent\nopen(HERE / "fixtures" / "list_dispatch.json")\n'
    with fixture() as fx:
        rev = commit(fx, {proof: leak, test: live})
        got, err, out = gate(fx, rev, [proof, test])
        check(err is not None and "REPAIR: restore: %s:2: unrestored-on-throw raw" % proof in str(err),
              "a changed proof that writes a setting with no restore on a throw is a REPAIR line", (err, out))
        check(err is not None and "REPAIR: live settings: %s:3: list_dispatch.json read live" % test in str(err),
              "a changed test that reads a live settings file is a REPAIR line", (err, out))
        rev2 = commit(fx, {proof: kept, test: fixture_read})
        got, err, out = gate(fx, rev2, [proof, test])
        check(err is None and got is not None, "their clean twins are green", (err, got, out))
    rows = {c["test"]: c for c in json.load(open(os.path.join(REPO, P.TREE_CHECKS)))["checks"]}
    audits = ["src/RimMandrake/Utils/selftest_proof_restore_check.py",
              "src/RimMandrake/Utils/selftest_tests_read_no_live_settings.py"]
    picked = {c["test"] for c in P.tree_selection(REPO, [proof, test, "src/RimMandrake/rimflow/list_dispatch.py"],
                                                  {"checks": [rows[a] for a in audits]})}
    check(not picked, "a change to a proof or a test selects neither whole-tree audit row", picked)
    own = {c["test"] for c in P.tree_selection(REPO, ["src/RimMandrake/Utils/proof_restore_check.py"],
                                               {"checks": [rows[a] for a in audits]})}
    check(audits[0] in own, "a change to the scanner selects its whole-tree row", own)


def t_name_rules_judge_the_changed_files():
    """style-lints-judge-the-changes-own-files, the three name rules whose rows read every tracked file (2026-12-14..20:
    retired era 8.1 s at 941 doors, one path seam 5.9 s at 705, retired word 36 s at 73): the style door reads the
    changed paths with each rule's own scanner; each row is selected only by its own files, and reads whole (an allow
    row that matches nothing, an installed unit) in the nightly."""
    seam = "src/RimMandrake/WreckedMachines/art_source/Redraw_x/seam_probe.py"
    word = "src/RimMandrake/rimflow/zz_probe_tool.py"
    page = "src/RimMandrake/rimflow/roles/zz_probe.md"
    with fixture() as fx:
        rev = commit(fx, {seam: 'P = r"C:\\Users\\x\\AppData\\' + "Local" + 'Low\\Ludeon"\n', word: 'X = "relentless loop"\n',
                          page: "Run the Ralph loop each night.\nThe Innovator files ideas.\n"})
        got, err, out = gate(fx, rev, [seam, word, page])
        e = str(err)
        check(err is not None and "REPAIR: one path seam: %s:1: a LocalLow path literal" % seam in e,
              "a changed script with a LocalLow literal is a REPAIR line", (err, out))
        check("REPAIR: retired word: STR %s:1:" % word in e, "a changed tool that says relentless is a REPAIR line", e)
        check("REPAIR: retired era: %s:1: Run the Ralph loop" % page in e and "role Innovator: %s:2" % page in e,
              "a changed page with an era line or a retired role is a REPAIR line", e)
        rev2 = commit(fx, {seam: "from game_paths import LOCALLOW\n", word: 'X = "maturation loop"\n',
                           page: "Run the Maturation Pipeline each night.\n"})
        got, err, out = gate(fx, rev2, [seam, word, page])
        check(err is None and got is not None, "their clean twins are green", (err, got, out))
    rows = {c["test"]: c for c in json.load(open(os.path.join(REPO, P.TREE_CHECKS)))["checks"]}
    names = ["src/RimMandrake/rimflow/selftest_retired_era_gone.py", "src/RimMandrake/rimflow/selftest_retired_word_gone.py",
             "src/RimMandrake/Utils/selftest_one_path_seam.py"]
    picked = {c["test"] for c in P.tree_selection(REPO, [seam, word, page, "CLAUDE.md"], {"checks": [rows[n] for n in names]})}
    check(not picked, "a change to a script, a tool or a page selects none of the three whole-tree rows", picked)


def t_a_change_reader_that_cannot_look_owes_its_row():
    """style-lints-judge-the-changes-own-files: a reader whose whole-tree row is selected only by its own files (restore,
    live settings, retired era, retired word, one path seam, biome twins, launches, source escapes, call sites, work starters) that cannot look leaves its row OWED at this
    door (WHOLE), so the change is read by the whole row instead of by nothing."""
    picked = [x for x in SD.LINTS if not x.rows]
    check(len(picked) == 10 and all(x.whole and x.scope for x in picked),
          "each change reader names the row it stands in for and the paths it reads", [(x.name, x.whole) for x in picked])
    saved = [(x, x.judge) for x in picked]

    def boom(_repo, _changed):
        raise OSError("planted: cannot look")
    try:
        for x in picked:
            x.judge = boom
        res = SD.judge(REPO, ["CLAUDE.md"])
    finally:
        for x, j in saved:
            x.judge = j
    owed = {row for _n, row in res["whole"]}
    check(owed == {r for x in picked for r in x.whole} and len(res["unread"]) == 10,
          "a reader that cannot look owes its whole-tree row, and says it could not look", res)


def t_biome_twins_read_on_the_change():
    """style-lints-judge-the-changes-own-files, biome twins (6.4 s at 665 doors 2026-12-14..20; its catch of 11-26 was a
    twin name in a C# SelfTest file): the style door reads the changed src files for a twin name; a changed BiomeDef
    can move every biome's ShortHash, so it owes the whole row (OweWhole)."""
    cs = "src/RimMandrake/CreatureBehaviors/Source/SelfTest/ZzProbe.cs"
    with fixture() as fx:
        twin = "RUT_" + "Sump"            # spelled apart: this file is a tool the biome twins scan reads
        rev = commit(fx, {cs: 'class Z { string b = "%s"; }\n' % twin})
        got, err, out = gate(fx, rev, [cs])
        check(err is not None and "REPAIR: biome twins: %s: a retired twin biome name in C# code" % cs in str(err),
              "a changed C# file that names a twin biome is a REPAIR line", (err, out))
        rev2 = commit(fx, {cs: 'class Z { string b = "RUT_Umbra"; } // %s was retired\n' % twin})
        got, err, out = gate(fx, rev2, [cs])
        check(err is None and got is not None, "a kept biome and a comment are green", (err, got, out))
    res = SD.judge(REPO, ["src/RimMandrake/Abyss/Defs/BiomeDefs/RM_Abyss.xml"])
    check(("biome twins", "src/RimMandrake/Utils/selftest_biome_twins_retired.py") in res["whole"] and not res["unread"],
          "a changed BiomeDef owes the biome twins row", res)


def t_launches_read_on_the_change():
    """style-lints-judge-the-changes-own-files, launches (the effort and title tree scans: 12 s and 9 s on each Python
    publish, 0 reds in 692 doors 2026-12-14..20): the style door reads the changed launch files for --effort and a
    job_title title; a change to a module the launches call into (launch_permissions.FOLLOWED) owes the whole row."""
    LP = SD._imp("launch_permissions")
    bare = "src/RimMandrake/rimflow/planted_launch.py"
    with fixture() as fx:
        rev = commit(fx, {bare: 'import subprocess\nsubprocess.run(["claude", "-p", "q", "%s"], timeout=60)\n' % LP.FLAG})
        got, err, out = gate(fx, rev, [bare])
        reds = [x for x in str(err).splitlines() if x.strip().startswith("REPAIR: launches: %s:2: " % bare)]
        check(err is not None and any(LP.E_NO in x for x in reds) and any(LP.T_NO in x for x in reds),
              "a changed launch with no --effort and no job_title title is two REPAIR lines", (err, out))
        rev2 = commit(fx, {bare: "import subprocess\nimport effort as EF\nimport job_title as JT\n"
                                 'subprocess.run(["claude", "-p", "q", "%s"] + EF.effort_args("opus") + '
                                 'JT.title_args("Plant", "x"), timeout=60)\n' % LP.FLAG})
        got, err, out = gate(fx, rev2, [bare])
        check(err is None and got is not None, "the same launch through the two doors is green", (err, got, out))
    res = SD.judge(REPO, ["src/RimMandrake/rimflow/effort.py"])
    check(("launches", "src/RimMandrake/Utils/launch_permissions.py") in res["whole"] and not res["unread"],
          "a change to a module the launches call into owes the launches row", res)


def t_source_escapes_read_on_the_change():
    """style-lints-judge-the-changes-own-files, source escapes (every tracked .py compiled at 661 doors 2026-12-14..20,
    5.3 s each, never red): the style door compiles the changed .py files with selftest_source_escapes' own reader; a
    change to anything but the check selects none of its whole-tree row."""
    py = "src/RimMandrake/rimflow/zz_escape_probe.py"
    with fixture() as fx:
        rev = commit(fx, {py: 'P = "C:\\Program Files\\."\n'})
        got, err, out = gate(fx, rev, [py])
        check(err is not None and "REPAIR: source escapes: %s:1: SyntaxWarning" % py in str(err),
              "a changed .py with an invalid escape is a REPAIR line", (err, out))
        rev2 = commit(fx, {py: 'P = r"C:\\Program Files\\."\nQ = "a\\\\.b"\n'})
        got, err, out = gate(fx, rev2, [py])
        check(err is None and got is not None, "a raw string and a doubled backslash are green", (err, got, out))
    rows = {c["test"]: c for c in json.load(open(os.path.join(REPO, P.TREE_CHECKS)))["checks"]}
    row = rows["src/RimMandrake/Utils/selftest_source_escapes.py"]
    check(not P.tree_selection(REPO, [py, "src/RimMandrake/Utils/publish.py"], {"checks": [row]}),
          "a change to other .py files selects no whole-tree source escapes row", row)
    check(P.tree_selection(REPO, [row["test"]], {"checks": [row]}), "a change to the check selects its row", row)


def t_an_inputs_only_row_is_not_picked_by_the_import_graph():
    """style-lints-judge-the-changes-own-files: a row marked inputs_only is selected by its inputs and its own file only.
    The import graph follows every file a check names as text and that file's imports (steering_numbers reads
    maturation.py as text; its closure was 689 files), so without the mark the row ran at nearly every landing."""
    row = {"test": "src/RimMandrake/rimflow/steering_numbers.py", "inputs": ["src/RimMandrake/rimflow/roles/*.md"]}
    near = ["src/RimMandrake/rimflow/list_dispatch.py"]
    plain = P.tree_selection(REPO, near, {"checks": [row]})
    marked = P.tree_selection(REPO, near, {"checks": [dict(row, inputs_only=True)]})
    own = P.tree_selection(REPO, [row["test"]], {"checks": [dict(row, inputs_only=True)]})
    listed = P.tree_selection(REPO, ["src/RimMandrake/rimflow/roles/conductor.md"], {"checks": [dict(row, inputs_only=True)]})
    check(plain and not marked, "a change in the import graph picks the plain row and not the inputs_only one", (plain, marked))
    check(own and listed, "its own file and its inputs still pick the inputs_only row", (own, listed))


def t_a_style_red_touches_no_mod_stage():
    with fixture() as fx:
        rev = commit(fx, {PLANT: open(os.path.join(fx, PLANT), encoding="utf-8").read() + PLANTED})
        before = git(fx, "status", "--porcelain", "--ignored")
        got, err, out = gate(fx, rev, [PLANT])
        check(err is not None and err.form_only and err.reds == [P.STYLE_DOOR],
              "a-style-red-touches-no-mod-stage: the refusal is a fault of form of this publish alone", err)
        check(git(fx, "status", "--porcelain", "--ignored") == before,
              "a-style-red-touches-no-mod-stage: the style door wrote nothing in the clone")
    src = open(os.path.join(HERE, "style_door.py"), encoding="utf-8").read()
    gate_src = __import__("inspect").getsource(P.style_gate)
    names = ("maturation", "report_cards", "judge_certificate", "test_table", "rimflow/cli", "ledger")
    check(not [n for n in names if ("import " + n) in src or n in gate_src],
          "a-style-red-touches-no-mod-stage: neither the style door nor the gate reads or writes a mod's stage, card, "
          "row or the ledger", [n for n in names if ("import " + n) in src or n in gate_src])


def t_style_lints_first_at_the_door():
    """door_checks calls the style gate before its selection, any wait, the budget and every check; a red stops it."""
    calls = []
    room = tempfile.mkdtemp(prefix="tests-earn-door-")
    try:
        os.makedirs(os.path.join(room, os.path.dirname(P.TREE_CHECKS)))
        with open(os.path.join(room, P.TREE_CHECKS), "w") as f:
            f.write('{"checks": [{"test": "marker.py", "fix": "x"}]}')
        with open(os.path.join(room, "marker.py"), "w") as f:
            f.write("open(__file__ + '.ran', 'w').write('1')\n")

        def style(top, rev, changed, clone):
            calls.append(("style", tuple(changed)))
            raise P.Refuse("style door: 1 fault(s) of form", reds=[P.STYLE_DOOR], form_only=True)

        def noted(name):
            def f(*a, **k):
                calls.append((name,))
                raise AssertionError("%s ran after a style red" % name)
            return f
        with patch.object(P, "style_gate", style), patch.object(P, "is_clone_top", lambda top: False), \
                patch.object(P, "_tree_selected", noted("selection")), patch.object(P, "door_budget", noted("budget")), \
                patch.object(P, "selected_pipeline", noted("pipeline")), patch.object(P, "_run_tree_checks", noted("run")):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    P.door_checks(room, [PLANT, "infrastructure/state/ledger/events/BENCH.jsonl"])
                err = None
            except Exception as e:      # a Refuse, or the AssertionError of a step that ran after a style red
                err = e
        check(isinstance(err, P.Refuse) and err.form_only and calls == [("style", (PLANT,))]
              and not os.path.exists(os.path.join(room, "marker.py.ran")),
              "style-lints-first-at-the-door: the style gate runs first, on the change's paths less the ledger, and its "
              "red stops the door before any selection, budget or check", (err, calls))
    finally:
        shutil.rmtree(room, ignore_errors=True)


def t_style_lints_are_never_deferred():
    import inspect
    import progress_guard
    seen = []
    real = progress_guard.run
    signature = inspect.signature(real)

    def spy(argv, *a, **k):
        if len(argv) > 1 and os.path.basename(argv[1]) == "style_door.py":
            seen.append(signature.bind(argv, *a, **k).arguments.get("cap_s"))
        return real(argv, *a, **k)
    check("deadline" not in inspect.signature(P.style_gate).parameters,
          "style-lints-are-never-deferred: the style gate takes no deadline")
    with fixture() as fx:
        rev = commit(fx, {PLANT: open(os.path.join(fx, PLANT), encoding="utf-8").read() + CLEAN})
        with patch.object(progress_guard, "run", spy):
            got, err, out = gate(fx, rev, [PLANT])
        check(err is None and seen == [None], "style-lints-are-never-deferred: the style door runs with no wall "
              "cap (only progress_guard's silence guard)", (seen, err))
        rev2 = commit(fx, {"src/RimMandrake/Utils/call_deadline_allowlist.json":
                           open(os.path.join(fx, "src/RimMandrake/Utils/call_deadline_allowlist.json")).read() + "\n"})
        got, err, out = gate(fx, rev2, ["src/RimMandrake/Utils/call_deadline_allowlist.json"])
        whole = got["whole"] if got else set()
        check(err is None and "src/RimMandrake/Utils/call_deadline_lint.py" in whole
              and "src/RimMandrake/Utils/call_deadline_lint.py" not in got["judged"],
              "style-lints-are-never-deferred: an edit of a lint's list owes its whole-tree row, not judged", (got, out))
    # the door marks an owed row as an edited check: never deferred, run even when red on main
    row = "src/RimMandrake/Utils/call_deadline_lint.py"
    ran = {}

    class Rec:
        reds = set()

        def median_s(self, t, d=None):
            return 9999.0

        def typical_s(self):
            return 9999.0

    def fit(rest, rec, left_s, first=(), workers=1, by=None, near=()):
        return [], list(rest)       # nothing fits the budget
    TB = P._test_budget()
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset([row])), \
            patch.object(P, "_committed", lambda *a: {"checks": [{"test": row}, {"test": "other.py"}]}), \
            patch.object(P, "_tree_selected", lambda *a, **k: [{"test": row}, {"test": "other.py"}]), \
            patch.object(TB, "fit", fit), patch.object(TB, "workers_now", lambda: (1, "test")), \
            patch.object(P, "_run_selected_tree", lambda *a, **k: ran.update(sel=k.get("selected"))), \
            patch.object(P, "_door_timing", lambda: type("D", (), {"note": staticmethod(lambda **k: None)})):
        with contextlib.redirect_stdout(io.StringIO()):
            P._budgeted_checks("/nonexistent", ["x.json"], (None, ""), [], {}, {
                "deadline": 0.0, "rec": Rec(), "red": {row}, "t0": 0.0}, committed=False)
    sel = ran.get("sel") or []
    check([c["test"] for c in sel] == [row] and sel[0].get(P.NEVER_DEFERRED),
          "style-lints-are-never-deferred: an owed lint row runs past the budget and red on main, never deferred; the "
          "other check is deferred", sel)
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset([row])):
        check(P.lane_deadline({"deadline": 1.0}, [], ["x.json"]) is None,
              "style-lints-are-never-deferred: an owed lint row waits for its tree with no deadline")


def t_the_door_does_not_run_a_lint_row_twice():
    rows = [{"test": "src/RimMandrake/Utils/time_budget_lint.py"}, {"test": "src/RimMandrake/Utils/selftest_x.py"}]
    with patch.dict(P._STYLE, judged=frozenset(["src/RimMandrake/Utils/time_budget_lint.py"]), whole=frozenset()):
        with contextlib.redirect_stdout(io.StringIO()):
            kept = P.style_judged_out(list(rows))
    check([c["test"] for c in kept] == ["src/RimMandrake/Utils/selftest_x.py"],
          "the-door-does-not-run-a-lint-row-twice: a lint row read green on the change leaves the door's selection", kept)
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset()):
        check(P.style_judged_out(list(rows)) == rows,
              "the-door-does-not-run-a-lint-row-twice: outside a door (a tip check, a nightly) every row stays")
    with fixture() as fx:
        rev = commit(fx, {"src/RimMandrake/Utils/time_budget_lint.py":
                          open(os.path.join(fx, "src/RimMandrake/Utils/time_budget_lint.py")).read() + "\n"})
        got, err, out = gate(fx, rev, ["src/RimMandrake/Utils/time_budget_lint.py"])
        check(err is None and "src/RimMandrake/Utils/time_budget_lint.py" not in got["judged"]
              and "src/RimMandrake/Utils/time_budget_lint.py" in got["whole"],
              "the-door-does-not-run-a-lint-row-twice: a change that edits a lint row's own file keeps that row", got)


def t_the_could_not_look_lint_reports_and_does_not_block():
    """Part 3: the could-not-look lint's row is nightly-only with --report; the door's and the tip check's selection
    never takes it (a change that edits it included, and an unknown change set); the nightly's list keeps it."""
    import json
    cfg = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    rows = [c for c in cfg["checks"] if c["test"].endswith("could_not_look_lint.py")]
    check(len(rows) == 1 and str(rows[0].get("nightly_only") or "").strip() and "--report" in rows[0].get("args", ()),
          "the-could-not-look-lint-reports-and-does-not-block: its row is nightly-only, with --report, and names why", rows)
    lint = "src/RimMandrake/Utils/could_not_look_lint.py"
    for changed in ([lint], None, [P.TREE_CHECKS], ["src/RimMandrake/rimflow/maturation.py"]):
        got = [c["test"] for c in P.tree_selection(REPO, changed, cfg)]
        check(lint not in got, "the-could-not-look-lint-reports-and-does-not-block: the door's and the tip check's "
              "selection never takes it (changed=%s)" % (changed if changed is None else changed[0]), got[:5])
    check(any(c["test"] == lint and "--report" in (c.get("args") or ()) for c in P.nightly_door_list(REPO).values()),
          "the-could-not-look-lint-reports-and-does-not-block: the nightly runs it, as a report")
    import tip_check as TC
    # Read the actual alarm selector. Its equivalent refactoring must not fail
    # this check, while a real widening of nightly-only tree checks must fail.
    with tempfile.TemporaryDirectory(prefix="tests-earn-alarm-") as alarm_root:
        for state_field in ("alarmed", "ejected"):
            with patch.object(TC, "_selected", return_value=({}, {"checks": rows}, None)), \
                    patch.object(TC.TB, "setting", return_value=(False, "fixture")):
                selected, _, _ = TC._range_selected(REPO, [], "base", "tip",
                                                {state_field: {lint: "fixture alarm"}}, None, alarm_root)
            check(lint not in selected,
                  "the-could-not-look-lint-reports-and-does-not-block: %s does not select the nightly report" % state_field,
                  selected)
        ordinary = {"test": "fixture_pipeline.py"}
        with patch.object(TC, "_selected", return_value=({}, None, {"tests": [ordinary]})), \
                patch.object(TC.TB, "setting", return_value=(False, "fixture")):
            selected, _, _ = TC._range_selected(REPO, [], "base", "tip",
                                            {"alarmed": {ordinary["test"]: "fixture alarm"}}, None, alarm_root)
        check(ordinary["test"] in selected,
              "the-could-not-look-lint-reports-and-does-not-block: a real alarm still selects its pipeline check", selected)
    with tempfile.TemporaryDirectory(prefix="tests-earn-report-") as rdir:
        plant = os.path.join(rdir, "planted.py")
        _put(rdir, "planted.py", "def probe():\n    return read_file() or []\n")
        r = subprocess.run([sys.executable, os.path.join(HERE, "could_not_look_lint.py"), "--files",
                            plant, "--report"], env=dict(os.environ, PUBLISH_RM_ROOT=rdir),
                           capture_output=True, text=True, timeout=600)
        report = os.path.join(rdir, "could-not-look", "new_places.json")
        try:
            with open(report, encoding="utf-8") as f:
                new = json.load(f)["new"]
        except (OSError, ValueError, KeyError) as e:
            new = str(e)
        check(r.returncode == 0 and "REPORT:" in r.stdout and new == ["NEW %s:2 or-empty in probe" % plant],
              "the-could-not-look-lint-reports-and-does-not-block: --report exits 0 and writes the planted finding "
              "to the default report", (new, r.stdout[-300:]))


def _py(fx, rel, *args):
    r = subprocess.run([sys.executable, os.path.join(fx, rel)] + list(args), cwd=fx, capture_output=True, text=True,
                       timeout=600, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return r.returncode, r.stdout + r.stderr


def t_one_fault_one_red():
    """one-fault-one-red: a style fault planted in the tree is a red of the lint's whole-tree run alone; each lint's
    selftest reads fixtures and planted faults and stays green."""
    with fixture() as fx:
        base = open(os.path.join(fx, PLANT), encoding="utf-8").read()
        page = open(os.path.join(fx, PAGE), encoding="utf-8").read()
        commit(fx, {PLANT: base + PLANTED,
                    PAGE: page.replace("## Promises\n", "## Promises\n\n- **a-promise-nobody-tested.** x.\n", 1)})
        line = len(base.splitlines())
        for lint, selftest, whole in ONE_RED:
            rc, out = _py(fx, selftest)
            check(rc == 0, "one-fault-one-red: the %s selftest stays green with a %s fault in the tree" % (lint, lint),
                  out)
            rc, out = _py(fx, *whole)
            if lint == "boundary check":
                # the sparse fixture lacks some pages' tests outside its tree (UNREADABLE, exit 3): the planted page is
                # named either way, and exit 0 never comes
                hit, red = "t_a_promise_nobody_tested" in out, rc in (1, 3)
            else:
                rel = PLANT.split("src/RimMandrake/", 1)[1] if lint == "bare cuts" else PLANT
                hit, red = any("%s:%d" % (rel, n) in out for n in range(line + 1, line + 8)), rc == 1
            check(red and hit, "one-fault-one-red: the %s lint's whole-tree run is red and names the planted fault"
                  % lint, (rc, [ln for ln in out.splitlines() if "planted" in ln or "nobody" in ln or PLANT in ln][:5]))


# ---- part 5: EVER RED OR CHEAP --------------------------------------------------------------------------------------

def _rec(rows, reds=()):
    """rows: {test: seconds or None} -> a Record (one run each; None: no record)."""
    TB = P._test_budget()
    r = TB.Record()
    for t, sec in rows.items():
        if sec is not None:
            r.add_run(t, sec)
    r.reds |= set(reds)
    return r


def t_record_holds_every_red():
    """record-holds-every-red: a tip check run with a red rc, a red of a REFUSED publish and a nightly FAIL each enter
    Record.reds; a red of a publish that landed and a green run do not."""
    TB = P._test_budget()
    d = tempfile.mkdtemp(prefix="tests-earn-rec-")
    try:
        def lines(name, docs):
            path = os.path.join(d, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(__import__("json").dumps(x) + "\n" for x in docs))
            return path
        rec = TB.Record()
        TB.read_tip(lines("tip", [{"checks": [{"test": "tip_red.py", "s": 9, "rc": 1}, {"test": "tip_green.py", "s": 9,
                                                                                         "rc": 0}],
                                   "new_reds": ["tip_new_red.py"]}]), rec)
        TB.read_door(lines("door", [{"result": "REFUSED: x", "checks": [{"test": "door_red.py", "s": 9, "rc": 1}]},
                                    {"result": "PUBLISHED abc", "checks": [{"test": "landed_red.py", "s": 9, "rc": 1}]}]),
                     rec)
        TB.read_nightly(lines("night", [{"tests": {"night_fail.py": ["FAIL", 9], "night_pass.py": ["PASS", 9]}}]), rec)
        check(rec.reds == {"tip_red.py", "tip_new_red.py", "door_red.py", "night_fail.py"},
              "record-holds-every-red: tip rc red, new_reds entry, refused door red and nightly FAIL are reds; a landed "
              "red and greens are not", sorted(rec.reds))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_a_landing_runs_the_tests_that_earn_their_place():
    """a-landing-runs-the-tests-that-earn-their-place: of today's selection a test runs when it has a recorded red, a
    median of CHEAP_S or less or no record, an edited file or row, or a door_first row; the rest are left."""
    TB = P._test_budget()
    rec = _rec({"red.py": 60.0, "slow.py": 60.0, "cheap.py": TB.CHEAP_S, "over.py": TB.CHEAP_S + 0.1,
                "edited.py": 60.0, "rowed.py": 60.0, "guard.py": 60.0, "new.py": None, "held.py": 60.0},
               reds={"red.py"})
    pipe = "pipeline check"
    rows = {t: (pipe, {"test": t}) for t in ("red.py", "slow.py", "cheap.py", "over.py", "edited.py", "rowed.py",
                                              "new.py", "held.py")}
    rows["guard.py"] = ("tree check", {"test": "guard.py", "door_first": "a named danger"})
    changed = ["edited.py", TB.row_file("rowed.py", pipe), "other.txt"]
    kept, why, left = TB.landing_selection(rows, rec, changed, keep={"held.py"})
    check(sorted(left) == ["over.py", "slow.py"],
          "a-landing-runs-the-tests-that-earn-their-place: only a slow test with no red is left: %s" % left, why)
    check(why.get("red.py") == "red before" and why.get("cheap.py") == "cheap" and why.get("edited.py") == "edited"
          and why.get("rowed.py") == "edited" and why.get("guard.py") == "door_first" and why.get("new.py") == "no record"
          and why.get("held.py") == "kept", "a-landing-runs-the-tests-that-earn-their-place: each kept test says why",
          why)
    check(kept == [t for t in rows if t not in left], "a-landing-runs-the-tests-that-earn-their-place: the kept tests "
          "keep today's order (a filter, never a widening)", kept)
    k2, _w, l2 = TB.landing_selection(rows, rec, None)
    check(k2 == list(rows) and not l2, "a-landing-runs-the-tests-that-earn-their-place: an unknown change runs every "
          "test", l2)
    check(TB.row_file("t.py", "tree check") is None and TB.row_file(
        "src/RimMandrake/Utils/selftest_x.py", pipe) == "src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_x.py.json",
          "a-landing-runs-the-tests-that-earn-their-place: a pipeline test's row is its own file in pipeline_tests.d")


def t_the_door_runs_the_same_rule():
    """the-door-runs-the-same-rule: under the budget the door runs only the tests that earn their place, prints the
    rest and notes them `to_nightly` in its timing record; the fit never sees them."""
    TB = P._test_budget()
    rec = _rec({"red.py": 60.0, "slow.py": 60.0, "cheap.py": 1.0, "edited.py": 60.0}, reds={"red.py"})
    prows = [{"test": t} for t in ("red.py", "slow.py", "cheap.py", "edited.py")]
    ran, fitted, notes = {}, {}, {}
    budget = {"deadline": __import__("time").monotonic() + 1000, "rec": rec, "red": set()}

    def fit(tests, rec, left_s, first=(), workers=1, by=None, near=()):
        fitted["tests"] = list(tests)
        return list(tests), []
    with patch.object(P, "_committed", return_value={"checks": []}), \
            patch.object(P, "_tree_selected", return_value=[]), \
            patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: None), \
            patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
            patch.object(P, "_door_timing", lambda: type("D", (), {"note": staticmethod(lambda **k: notes.update(k))})), \
            patch.object(TB, "fit", side_effect=fit), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        P._budgeted_checks(REPO, ["edited.py"], (None, None), prows, {}, budget, committed=True)
    names = sorted(c["test"] for c in ran.get("pipe", ()))
    check(names == ["cheap.py", "edited.py", "red.py"] and "slow.py" not in fitted.get("tests", ()),
          "the-door-runs-the-same-rule: the door runs the red, the cheap and the edited test, never fits the slow one",
          (names, fitted))
    check("1 go to the nightly: slow.py" in out.getvalue(), "the-door-runs-the-same-rule: the door says what goes to "
          "the nightly", out.getvalue())
    check(notes.get("to_nightly") == ["slow.py"] and "slow.py" not in (notes.get("deferred") or ()),
          "the-door-runs-the-same-rule: the door notes left tests `to_nightly` (not `deferred`) in its timing record",
          notes)


def t_the_tip_check_leaves_the_rest_to_the_nightly():
    """the-tip-check-leaves-the-rest-to-the-nightly: on a landing the tip check runs the tests that earn their place,
    records today's count and the left tests, logs both counts, moves the pointer on them, and adds the left tests to the
    day's list with the range; with the one setting off it runs today's selection."""
    saved = {k: os.environ.get(k) for k in ("PUBLISH_RM_ROOT", "RM_UNDER_SELFTEST")}
    import selftest_test_budgets as STB
    TB, TC, VP = STB.TB, STB.TC, STB.VP
    try:
        def two_checks():
            STB.fresh_root()
            _origin, clone = STB.tip_fixture()
            STB.write(os.path.join(clone, "check_b.py"), "print('ok')\n")
            STB.write(os.path.join(clone, P.TREE_CHECKS), __import__("json").dumps(
                {"checks": [{"test": t, "inputs": ["a.txt"]} for t in ("check_a.py", "check_b.py")]}))
            STB.git(clone, "add", "-A"), STB.git(clone, "commit", "-qm", "two"), STB.git(clone, "push", "-q", "origin", "main")
            first = STB.git(clone, "rev-parse", "HEAD")
            VP.write(first, STB.ROOT)
            os.makedirs(os.path.join(STB.ROOT, "tip-check"), exist_ok=True)
            with open(os.path.join(STB.ROOT, TB.TIP_RECORD_REL), "w") as f:   # check_a went red once; both are slow
                f.write(__import__("json").dumps({"at": "x", "tip": "y", "new_reds": [], "checks": [
                    {"test": "check_a.py", "s": 60.0, "rc": 1}, {"test": "check_b.py", "s": 60.0, "rc": 0}]}) + "\n")
            return clone, first
        clone, first = two_checks()
        tip = STB.land(clone, "good again", "a green change")
        reading, out = STB.run_tip(clone, [])
        check(reading.get("read_rule_selected") == 2 and reading.get("to_nightly") == ["check_b.py"]
              and reading["selected"] == 1 and reading["ran"] == ["check_a.py"] and reading["moved"],
              "the-tip-check-leaves-the-rest-to-the-nightly: the red check runs, the slow green one is left, the pointer "
              "moves", (reading, out[-600:]))
        check("read rule 2, 1 to the nightly" in out, "the-tip-check-leaves-the-rest-to-the-nightly: the journal line "
              "says both counts", out[-400:])
        doc, _why = TB.read_landing_left(STB.ROOT)
        e = (doc.get("tests") or {}).get("check_b.py") or {}
        check(e.get("base") == first and e.get("tip") == tip, "the-tip-check-leaves-the-rest-to-the-nightly: the day's "
              "list holds the left test with its range", doc)
        # the one setting off: today's selection
        clone, first = two_checks()
        TB.write_setting(False, "selftest", STB.ROOT)
        STB.land(clone, "good again", "a green change")
        reading, out = STB.run_tip(clone, [])
        check(sorted(reading["ran"]) == ["check_a.py", "check_b.py"] and not reading.get("to_nightly"),
              "the-tip-check-leaves-the-rest-to-the-nightly: with the one setting off every selected check runs",
              (reading, out[-400:]))
        # an edit of the slow check's own file: it runs
        clone, first = two_checks()
        STB.write(os.path.join(clone, "check_b.py"), "print('ok again')\n")
        STB.git(clone, "commit", "-qam", "edit b"), STB.git(clone, "push", "-q", "origin", "main")
        STB.land(clone, "good again", "a green change")
        reading, out = STB.run_tip(clone, [])
        check("check_b.py" in reading["ran"], "the-tip-check-leaves-the-rest-to-the-nightly: a test the change edits "
              "runs", (reading, out[-400:]))
        # an alarmed check runs whatever the rule says
        clone, first = two_checks()
        with open(os.path.join(STB.ROOT, TC.STATE_REL, "state.json"), "w") as f:
            f.write(__import__("json").dumps({"alarmed": {"check_b.py": TC.fix_item("check_b.py")}}))
        STB.land(clone, "good again", "a green change")
        reading, out = STB.run_tip(clone, [])
        check("check_b.py" in reading["ran"] and not reading.get("to_nightly"),
              "the-tip-check-leaves-the-rest-to-the-nightly: an alarmed check runs whatever the rule says",
              (reading, out[-400:]))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_the_nightly_runs_what_the_landings_left_first():
    """the-nightly-runs-what-the-landings-left-first: the nightly's plan places the day's left tests before the record
    order; a test the nightly ran leaves the day's list; a red the list held comes back with its range."""
    TB = P._test_budget()
    rec = _rec({"best.py": 1.0, "left.py": 100.0})
    rec.catches["best.py"] = 5.0
    dk, _mk, dl, _ml = TB.nightly_plan(["best.py", "left.py"], [], rec, budget_s=100.0, door_workers=1, mod_workers=1,
                                       first=["left.py"])
    check(dk == ["left.py"] and dl == ["best.py"], "the-nightly-runs-what-the-landings-left-first: a left test goes "
          "before a better score", (dk, dl))
    root = tempfile.mkdtemp(prefix="tests-earn-ll-")
    try:
        TB.note_landing_left(["a.py", "b.py"], "base1", "tip1", root)
        TB.note_landing_left(["a.py"], "base2", "tip2", root)
        doc, _ = TB.read_landing_left(root)
        check(doc["tests"]["a.py"]["base"] == "base1" and doc["tests"]["a.py"]["tip"] == "tip2",
              "the-nightly-runs-what-the-landings-left-first: the day's list keeps the first base and the newest tip",
              doc)
        fired = TB.settle_landing_left({"a.py"}, ["a.py", "z.py"], root)
        doc, _ = TB.read_landing_left(root)
        check(set(fired) == {"a.py"} and fired["a.py"]["base"] == "base1" and set(doc["tests"]) == {"b.py"},
              "the-nightly-runs-what-the-landings-left-first: a ran test leaves the list; its red comes back with the "
              "range", (fired, doc))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _nightly_runner_cases():
    """the runner's side: run_selftests.nightly_plan puts the day's list first; nightly_publish_door settles it."""
    import pathlib
    import run_selftests as RS
    import nightly_scope
    TB = P._test_budget()
    root = os.environ["PUBLISH_RM_ROOT"]
    tree = tempfile.mkdtemp(prefix="tests-earn-rs-")
    try:
        os.makedirs(os.path.join(tree, os.path.dirname(P.TREE_CHECKS)), exist_ok=True)
        open(os.path.join(tree, P.TREE_CHECKS), "w").write('{"checks": []}')
        TB.note_landing_left(["left.py"], "b", "t", root)
        rec = _rec({"best.py": 3000.0, "left.py": 3000.0})
        rec.catches["best.py"] = 9.0
        with patch.object(P, "nightly_door_list", return_value={("best.py", ()): {"test": "best.py"},
                                                                ("left.py", ()): {"test": "left.py"}}), \
                patch.object(nightly_scope, "tests_for", return_value={"tests": []}), \
                patch.object(TB, "record", return_value=rec), \
                patch.object(TB, "workers_now", return_value=(1, "fixture")), \
                patch.object(TB, "setting", return_value=(True, "fixture")), \
                contextlib.redirect_stdout(io.StringIO()):
            plan = RS.nightly_plan(pathlib.Path(tree), __import__("types").SimpleNamespace(remainder=False, workers=1))
        check(plan["door"] == {"left.py"}, "the-nightly-runs-what-the-landings-left-first: the runner's plan runs the "
              "day's left test before a better score", plan["door"])

        def door(top, only=None, deadline=None, results=None, estimate=None):
            results.update({"left.py": ("FAIL", 1.0)})
            return 1, ("s" * 40, ["left.py"])
        RS._NIGHTLY[0] = dict(plan, results={})
        try:
            with patch.object(P, "nightly_door_checks", side_effect=door), contextlib.redirect_stdout(io.StringIO()):
                RS.nightly_publish_door(pathlib.Path(tree))
            fired = RS._NIGHTLY[0].get("fired") or {}
        finally:
            RS._NIGHTLY[0] = None
        doc, _ = TB.read_landing_left(root)
        check(set(fired) == {"left.py"} and fired["left.py"]["base"] == "b" and "left.py" not in (doc.get("tests") or {}),
              "a-nightly-red-files-the-tip-check-alarm: the runner settles the day's list and keeps the red with its "
              "range for the alarm", (fired, doc))
    finally:
        shutil.rmtree(tree, ignore_errors=True)


def t_a_nightly_red_files_the_tip_check_alarm():
    """a-nightly-red-files-the-tip-check-alarm: a nightly red of a test the landings left files tip_check.alarm with the
    day's range and the revert of the range's commits that touch it; the runner hands the list up to nightly_scope."""
    import json
    import run_selftests as RS
    d = tempfile.mkdtemp(prefix="tests-earn-alarm-")
    try:
        repo = os.path.join(d, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("one\n")
        with open(os.path.join(repo, "check_a.py"), "w") as f:
            f.write("print('ok')\n")
        os.makedirs(os.path.join(repo, os.path.dirname(P.TREE_CHECKS)), exist_ok=True)
        with open(os.path.join(repo, P.TREE_CHECKS), "w") as f:
            json.dump({"checks": [{"test": "check_a.py", "inputs": ["a.txt"]}]}, f)
        git(repo, "add", "-A"), git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD")
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("two\n")
        git(repo, "commit", "-qam", "touch the input")
        tip = git(repo, "rev-parse", "HEAD")
        got = []
        P.landing_left_alarms(repo, {"check_a.py": {"base": base, "tip": tip, "since": "today"}},
                              alarm=lambda top, t, why, revert, tip=None: got.append((t, why, revert, tip)))
        check(len(got) == 1 and got[0][0] == "check_a.py" and "%s..%s" % (base[:12], tip[:12]) in got[0][1]
              and got[0][2] == "git revert --no-edit %s" % tip[:12] and got[0][3] == tip,
              "a-nightly-red-files-the-tip-check-alarm: the alarm names the day's range and offers the revert", got)
        up = os.path.join(d, "up.json")
        RS._NIGHTLY[0] = {"fired": {"check_a.py": {"base": base, "tip": tip}}}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                RS.nightly_publish_alarm(repo, ("sha", ["check_a.py"]), {"RM_NIGHTLY_ALARM_OUT": up})
        finally:
            RS._NIGHTLY[0] = None
        check(json.load(open(up)).get("left", {}).get("check_a.py", {}).get("tip") == tip,
              "a-nightly-red-files-the-tip-check-alarm: the runner hands the left reds up to nightly_scope", open(up).read())
        left = {"check_a.py": {"base": base, "tip": tip}}
        with patch.object(P, "landing_left_alarms") as lla, \
                patch.object(P.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                contextlib.redirect_stdout(io.StringIO()):
            P.nightly_red_alarm(repo, "a" * 40, ["check_a.py"], {}, left=left)
        check(lla.called and lla.call_args.args[1] == left, "a-nightly-red-files-the-tip-check-alarm: the nightly's "
              "alarm files the tip check's alarm of each left red", lla.call_args_list)
        _nightly_runner_cases()
        src = open(os.path.join(HERE, "nightly_scope.py"), encoding="utf-8").read()
        check('left=got.get("left")' in src, "a-nightly-red-files-the-tip-check-alarm: nightly_scope passes them on")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _jc():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import judge_certificate as J
    return J


def _put(root, rel, text):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def t_a_shared_helper_is_no_input_of_a_mod_check():
    """Part 4: a mod check's stamp covers the mod's own files and the shared helpers its row names in `reads_decide` with
    the result each decides; a helper named only in `reads` is no input, so a repair of its form stales no mod check."""
    J = _jc()
    root = tempfile.mkdtemp(prefix="tests-earn-helper-")
    try:
        U, R, M = "src/RimMandrake/Utils/", "src/RimMandrake/rimflow/", "src/RimMandrake/Mod/"
        for rel, text in ((M + "About/About.xml", "<ModMetaData/>"), (M + "Source/K.cs", "class K {}"),
                          (M + "selftest_m.py", "print(1)"), (U + "helper.py", "x = 1"), (R + "harness.py", "y = 1"),
                          (U + "selftest_ds.py", "print(2)"), (U + "lint_rules.py", "RULES = 1")):
            _put(root, rel, text)
        row = {"file": M + "selftest_m.py", "reads": [M + "Source/K.cs", U + "helper.py", R + "harness.py",
                                                      U + "selftest_ds.py", U + "lint_rules.py"]}
        paths = J.test_paths(root, row)
        check(U + "helper.py" not in paths and R + "harness.py" not in paths,
              "part 4: a Utils or rimflow helper named only in reads is no input of the stamp", paths)
        check(M + "Source/K.cs" in paths and M + "selftest_m.py" in paths and U + "selftest_ds.py" in paths,
              "part 4: the mod's own files and a test script kept in Utils stay inputs", paths)
        b0 = J.test_build(root, row)
        _put(root, U + "helper.py", "x = 1  # a repair of form, longer")
        _put(root, R + "harness.py", "y = 1  # a repair of form, longer")
        check(J.test_build(root, row) == b0, "part 4: a change to an unstated helper leaves the mod check's build")
        stated = dict(row, reads_decide={U + "lint_rules.py": "every FAIL line comes from a rule here"})
        b1 = J.test_build(root, stated)
        check(U + "lint_rules.py" in J.test_paths(root, stated) and b1 != b0,
              "part 4: a helper named in reads_decide with the result it decides is an input", J.test_paths(root, stated))
        _put(root, U + "lint_rules.py", "RULES = 2  # a rule changed")
        check(J.test_build(root, stated) != b1, "part 4: a change to a stated helper stales the check")
        check(U + "lint_rules.py" not in J.test_paths(root, dict(row, reads_decide={U + "lint_rules.py": " "})),
              "part 4: a reads_decide entry with no stated result states nothing")
        check("src/RimMandrake/Utils" not in J.test_paths(root, dict(row, reads=row["reads"] + ["src/RimMandrake/Utils/"])),
              "part 4: a read of the whole Utils folder is a helper too")
        own = {"file": U + "helper.py", "reads": []}
        check(U + "helper.py" in J.test_paths(root, own), "part 4: a row's own file is an input wherever it lies")
    finally:
        shutil.rmtree(root, True)


def t_a_move_alone_keeps_a_red_proof():
    """Part 4: a red proof or a grandfather of a test moved out of Utils stands for the moved file when the move alone
    changed it (its paths written back and the one shim line dropped give the proven bytes); any other edit owes it again."""
    J = _jc()
    root = tempfile.mkdtemp(prefix="tests-earn-move-")
    try:
        git(root, "init", "-q")
        old_rel, new_rel = "src/RimMandrake/Utils/selftest_m_fuzz.py", "src/RimMandrake/Mod/selftest_m_fuzz.py"
        body = ('"""run: python3 src/RimMandrake/Utils/selftest_m_fuzz.py"""\nimport sys\nimport winbuild\n'
                'sys.exit(winbuild.run("Utils/selftest_m_fuzz.py"))\n')
        _put(root, old_rel, body)
        _put(root, "src/RimMandrake/Mod/About/About.xml", "<ModMetaData/>")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "base")
        old_blob = git(root, "rev-parse", "HEAD:" + old_rel)
        shim = "import os as _os, sys as _sys; _sys.path.insert(0, 'Utils')  # shim"
        _put(root, J.TEST_MOVES, '{"shim": %s, "moves": [{"from": "%s", "to": "%s"}]}' % (
            __import__("json").dumps(shim), old_rel, new_rel))
        os.remove(os.path.join(root, old_rel))
        moved = body.replace("Utils/selftest_m_fuzz.py", "Mod/selftest_m_fuzz.py").replace("import sys\n", shim + "\nimport sys\n", 1)
        _put(root, new_rel, moved)
        old_cmd = "python3 " + old_rel + " --fuzz-only a"
        seen = {"rc": 1, "command": old_cmd, "test_blob": old_blob, "file": old_rel}
        row = {"file": new_rel, "command": "python3 " + new_rel + " --fuzz-only a"}
        blob = J.test_blob(root, row)
        check(J.moved_only(root, old_blob, new_rel), "part 4: the moved file differs from the proven bytes by the move alone")
        check(J._red_proof_matches(root, row, seen, blob), "part 4: the red proof of the old path and command stands for the move")
        check(not J._red_proof_matches(root, dict(row, command=row["command"] + " --more"), seen, blob),
              "part 4: a command that differs by more than the move owes the proof again")
        check(J.grandfather_stands(root, old_blob, blob, new_rel), "part 4: a grandfather of the old bytes stands for the move")
        _put(root, new_rel, moved.replace("sys.exit(", "sys.exit(0 and "))
        check(not J.moved_only(root, old_blob, new_rel) and not J._red_proof_matches(root, row, seen, J.test_blob(root, row)),
              "part 4: an edit beyond the move owes the proof again")
        check(not J.grandfather_stands(root, old_blob, J.test_blob(root, row), new_rel),
              "part 4: an edit beyond the move ends the grandfather")
        _put(root, new_rel, moved)
        os.remove(os.path.join(root, J.TEST_MOVES))
        check(not J._red_proof_matches(root, row, seen, blob), "part 4: with no move recorded nothing carries")
    finally:
        shutil.rmtree(root, True)


def t_the_selftest_preserves_the_inherited_rm_root():
    TB = P._test_budget()
    with tempfile.TemporaryDirectory(prefix="tests-earn-inherited-") as root:
        TB.note_landing_left(["left.py"], "pending-base", "pending-tip", root)
        before, _ = TB.read_landing_left(root)
        probe = (
            "import runpy, sys\n"
            "test = runpy.run_path(sys.argv[1])\n"
            "test['_nightly_runner_cases']()\n"
            "sys.exit(bool(test['BAD']))\n"
        )
        r = subprocess.run([sys.executable, "-B", "-c", probe, __file__],
                           env=dict(os.environ, PUBLISH_RM_ROOT=root), capture_output=True, text=True, timeout=600)
        after, _ = TB.read_landing_left(root)
        check(r.returncode == 0 and after == before,
              "the nightly runner fixture leaves the inherited root's pending test and range intact",
              (before, after, r.stdout, r.stderr))


def t_unit_starts_read_on_the_change():
    """style-lints-judge-the-changes-own-files, call sites and work starters: a new systemd-run call in a file that neither
    list names went red on main after the door deferred both censuses (door_cgroup.py, tip_check.py, design_triage.py at
    f0a1d22a94a, tip_red-20261224052216). The style door reads the changed files with the two censuses' own rules."""
    plant = "src/RimMandrake/Utils/zz_unit_probe.py"
    path = os.path.join(REPO, plant)
    src = 'import subprocess\n\n\ndef main():\n    subprocess.run(["systemd-run", "--user", "true"], timeout=60)\n'
    real_text, real_exists = SD._text, SD._exists
    CT, WS = SD._imp("control", SD.RIMFLOW), SD._imp("work_starters", SD.RIMFLOW)
    if os.path.exists(path):
        raise RuntimeError("%s exists: the plant would hide it" % path)
    real_files = WS.files
    with tempfile.TemporaryDirectory() as d:
        probe = os.path.join(d, "zz_unit_probe.py")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write(src)
        SD._text = lambda repo, rel: src if rel == plant else real_text(repo, rel)
        SD._exists = lambda repo, rel: rel == plant or real_exists(repo, rel)
        WS.files = lambda root: dict(real_files(root), **{"Utils/zz_unit_probe.py": probe})
        try:
            red = SD.judge(REPO, [plant])["red"]
            check(len([x for x in red if x.startswith("REPAIR: call sites: %s:5: main() UNROUTED" % plant)]) == 1,
                  "a changed file with an unlisted systemd-run call is a call sites REPAIR line", red)
            check(len([x for x in red if x.startswith("REPAIR: work starters: %s:5 main() starts work" % plant)]) == 1,
                  "the same file is a work starters REPAIR line", red)
            CT.NOT_PIPELINE["Utils/zz_unit_probe.py"] = WS.NOT_STARTERS["Utils/zz_unit_probe.py"] = "a planted probe"
            red = SD.judge(REPO, [plant])["red"]
            check(not [x for x in red if "call sites" in x or "work starters" in x],
                  "the file named on both lists is green", red)
        finally:
            SD._text, SD._exists, WS.files = real_text, real_exists, real_files
            CT.NOT_PIPELINE.pop("Utils/zz_unit_probe.py", None)
            WS.NOT_STARTERS.pop("Utils/zz_unit_probe.py", None)
    listed = "src/RimMandrake/Utils/design_triage.py"
    red = SD.judge(REPO, [listed])["red"]
    check(not [x for x in red if "call sites" in x or "work starters" in x], "a listed file of the tree is green", red)
    res = SD.judge(REPO, ["src/RimMandrake/rimflow/work_starters.py"])
    check(("work starters", "src/RimMandrake/rimflow/selftest_work_starters_census.py") in res["whole"],
          "a change to the starters list owes the whole census", res)


def main():
    for t in (t_the_selftest_preserves_the_inherited_rm_root, t_one_fault_one_red, t_style_lints_first_at_the_door, t_style_lints_judge_the_changes_own_files, t_a_census_lint_judges_the_changed_files, t_the_trap_lint_judges_the_changed_files, t_whole_tree_audits_judge_the_changed_files, t_name_rules_judge_the_changed_files, t_a_change_reader_that_cannot_look_owes_its_row, t_biome_twins_read_on_the_change, t_launches_read_on_the_change, t_source_escapes_read_on_the_change, t_unit_starts_read_on_the_change, t_an_inputs_only_row_is_not_picked_by_the_import_graph, t_style_lints_are_never_deferred,
              t_a_style_red_touches_no_mod_stage, t_the_door_does_not_run_a_lint_row_twice,
              t_the_could_not_look_lint_reports_and_does_not_block, t_record_holds_every_red,
              t_a_landing_runs_the_tests_that_earn_their_place, t_the_door_runs_the_same_rule,
              t_the_nightly_runs_what_the_landings_left_first, t_a_nightly_red_files_the_tip_check_alarm,
              t_the_tip_check_leaves_the_rest_to_the_nightly, t_a_shared_helper_is_no_input_of_a_mod_check,
              t_a_move_alone_keeps_a_red_proof):
        t()
    print("RESULT: %s" % ("FAIL %d" % len(BAD) if BAD else "PASS"))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
