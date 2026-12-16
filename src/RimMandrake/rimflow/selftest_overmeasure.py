#!/usr/bin/env python3
"""selftest_overmeasure.py: the promises of design/specs/2026-11-30-overmeasure/boundary.md, each a test of the same
name. Item RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND. Offline: a throwaway git repository with one
mod (TMod) whose check A exercises a def file that a commit changes and whose check B exercises one that no commit
changes; B's only PASS is in version/previous/0.1.0. Exit 0 all pass, 1 a promise is broken."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import overmeasure as OM      # noqa: E402

MOD = "TMod"
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else ": %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def git(root, *a):
    r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (a, r.stderr))
    return r.stdout.strip()


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def rows(root, rel, rs):
    write(root, rel, "".join(json.dumps(r) + "\n" for r in rs))


def row(t, sha, verdict="PASS", outcome="SUCCESS", **kw):
    return dict({"test": t, "verdict": verdict, "outcome": outcome, "site_checked": True, "mod_sha": sha}, **kw)


def fixture():
    """-> (root, c1, c2): 0.1.0 ran A and B at c1 (PASS); c2 changes A's def only; the current version is 0.2.0."""
    root = tempfile.mkdtemp(prefix="overmeasure_")
    git(root, "init", "-q")
    git(root, "config", "user.email", "selftest@example.invalid")
    git(root, "config", "user.name", "selftest")
    v = "design/concepts/%s/version" % MOD
    tests = {"A": {"kind": "live", "stage": "6", "exercises": ["src/RimMandrake/TMod/Defs/a.xml"]},
             "B": {"kind": "live", "stage": "6", "exercises": ["src/RimMandrake/TMod/Defs/b.xml"]}}
    # the bars sit in the committed table: a look's scope and overmeasure read the table at the look's commit
    bars = [{"id": "BAR_A", "decides": ["A"]}, {"id": "BAR_B", "decides": ["B"]},
            {"id": "BAR_WALK", "decides": ["B"]}, {"id": "BAR_PASS_REC", "decides": ["B"]}]
    write(root, v + "/test_table.json", json.dumps({"tests": tests, "bars": bars}))
    write(root, v + "/VERSION.json", json.dumps({"mod": MOD, "version": "0.2.0"}))
    write(root, "src/RimMandrake/TMod/Defs/a.xml", "<a>1</a>\n")
    write(root, "src/RimMandrake/TMod/Defs/b.xml", "<b>1</b>\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "c1")
    c1 = git(root, "rev-parse", "HEAD")
    write(root, "src/RimMandrake/TMod/Defs/a.xml", "<a>2</a>\n")
    git(root, "commit", "-q", "-am", "c2: A's def changes")
    c2 = git(root, "rev-parse", "HEAD")
    rows(root, v + "/previous/0.1.0/in_game/visit_1/rows.jsonl", [row("A", c1[:10]), row("B", c1[:10])])
    return root, c1, c2


def bump(root, n):
    """A commit that changes A's def again: -> its short sha. Each visit runs on its own bump, so A is touched."""
    write(root, "src/RimMandrake/TMod/Defs/a.xml", "<a>%d</a>\n" % (n + 10))
    git(root, "commit", "-q", "-am", "A's def changes before visit %d" % n)
    return git(root, "rev-parse", "HEAD")[:10]


def visit(root, n, rs):
    rows(root, "design/concepts/%s/version/in_game/visit_%d/rows.jsonl" % (MOD, n), rs)


def tick(root, st, facts=None, raise_=None, real_brief=False):
    """real_brief False: the brief builder is stood in by the facts' planted to_run (a builder that lists what the test
    plants); True: observe builds the brief itself (maturation.ingame_to_run) at the commit it judges on."""
    got, needs = [], []
    fx = {"raise": raise_ or (lambda kind, text: (got.append((kind, text)) or (True, "filed (fake)"))),
          "need": lambda text, now: needs.append(text)}
    if not real_brief:
        fx["to_run"] = lambda root_, mod, n, tt: list(((facts or {}).get(mod) or {}).get("to_run") or [])
    rd = OM.observe(root, st, facts if facts is not None else {MOD: {"stage": "offline_build"}}, 1000.0, {}, fx)
    return rd, got, needs


class Repo:
    """A throwaway fixture repository, removed on exit."""
    def __enter__(self):
        self.root, self.c1, self.c2 = fixture()
        return self

    def __exit__(self, *a):
        shutil.rmtree(self.root, ignore_errors=True)


def _baselined(r):
    """-> st after a first pass that saw one run (visit 1, A and B at c2) and baselined it."""
    visit(r.root, 1, [row("A", r.c2[:10]), row("B", r.c2[:10])])
    st = {}
    tick(r.root, st)
    return st


def t_baseline_files_nothing():
    with Repo() as r:
        visit(r.root, 1, [row("A", r.c2[:10]), row("B", r.c2[:10])])
        st = {}
        rd, got, _ = tick(r.root, st)
        check("baseline-files-nothing", not got and rd["overmeasure"]["baseline"] == 1, (got, rd["overmeasure"]))


def t_planted_untouched_raises():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        visit(r.root, 2, [row("A", c), row("B", c)])
        rd, got, needs = tick(r.root, st)
        ok = (len(got) == 1 and got[0][0] == "run" and "1 OVER" in got[0][1] and ": B;" in got[0][1]
              and "touched 1" in got[0][1] and needs and rd.get("needs_conductor"))
        check("planted-untouched-raises", ok, (got, needs, rd["overmeasure"]))


def t_one_key_raises_once():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        first_row = row("A", c)
        visit(r.root, 2, [first_row])
        initial, got_initial, _ = tick(r.root, st)
        visit(r.root, 2, [first_row, row("B", c)])
        changed, got_changed, _ = tick(r.root, st)
        check("one-key-raises-once-changed-rows",
              initial["overmeasure"]["judged"] == 1 and not got_initial
              and changed["overmeasure"]["judged"] == 1 and len(got_changed) == 1
              and got_changed[0][0] == "run" and ": B;" in got_changed[0][1],
              (initial["overmeasure"], got_initial, changed["overmeasure"], got_changed))
        rd, got, _ = tick(r.root, st)
        # Changing the list of the same brief re-judges it, but a check already raised for that brief is not raised twice.
        bump(r.root, 3)
        _, got_b1, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 3, "to_run": ["A", "B"], "live_units": []}})
        rd_b2, got_b2, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 3, "to_run": ["B"], "live_units": []}})
        ok = (not got and rd["overmeasure"]["judged"] == 0
              and len(got_b1) == 1 and rd_b2["overmeasure"]["judged"] == 1 and not got_b2)
        check("one-key-raises-once", ok, (got, rd["overmeasure"], got_b1, got_b2, rd_b2["overmeasure"]))


def t_touched_only_raises_nothing():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        visit(r.root, 2, [row("A", c)])
        rd, got, _ = tick(r.root, st)
        check("touched-only-raises-nothing", not got and rd["overmeasure"]["judged"] == 1, (got, rd["overmeasure"]))


def t_live_run_waits():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        visit(r.root, 2, [row("B", c)])
        rd, got, _ = tick(r.root, st, {MOD: {"stage": "offline_build", "live_units": ["rm-x"]}})
        rd2, got2, _ = tick(r.root, st, {MOD: {"stage": "offline_build", "live_units": []}})
        check("live-run-waits", not got and len(got2) == 1, (got, got2))


def t_brief_over_raises():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        visit(r.root, 2, [row("B", c)])
        tick(r.root, st)        # visit 2: B ran on HEAD; A's last pass is older than A's change
        rd, got, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 3, "to_run": ["A", "B"], "live_units": []}})
        ok1 = len(got) == 1 and got[0][0] == "brief" and "the brief of visit 3" in got[0][1] and ": B;" in got[0][1]
        rd, got, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 4, "to_run": ["A"], "live_units": []}})
        check("brief-over-raises", ok1 and not got, got)


def t_brief_judged_at_its_own_commit():
    """The tick gathers a brief's to_run, then lands commits, then judges (maturation_dispatch._tick). A brief gathered
    while B was touched, judged after a landing that leaves B untouched since its last PASS, is no over-measure: observe
    judges the brief as it stands at the commit its judgment reads. Real maturation.ingame_to_run. The case: Pyrelands,
    gathered at b32e303add, judged at 0297a83444 after d55d28785b untouched P_mapgen_log
    (RIMMANDRAKE_FIX_STAGE_SIX_BRIEF_LISTING_UNTOUCHED_CHECKS)."""
    import maturation as M
    with Repo() as r:
        st = _baselined(r)
        write(r.root, "src/RimMandrake/TMod/Defs/b.xml", "<b>2</b>\n")
        git(r.root, "commit", "-q", "-am", "B's def changes: the brief gathered now lists B")
        with open(os.path.join(r.root, "design/concepts/%s/version/test_table.json" % MOD), encoding="utf-8") as f:
            tt = {"tests": json.load(f)["tests"]}
        gathered = M.ingame_to_run(r.root, MOD, 2, tt)[0]
        write(r.root, "src/RimMandrake/TMod/Defs/b.xml", "<b>1</b>\n")
        git(r.root, "commit", "-q", "-am", "B's change is undone before the judgment: B is untouched again")
        facts = {MOD: {"stage": "in_game", "visit": 2, "to_run": gathered, "live_units": []}}
        with patch.object(M, "ingame_to_run", side_effect=OSError("brief inputs unreadable")):
            rd_failed, got_failed, _ = tick(r.root, st, facts, real_brief=True)
        failed = rd_failed["overmeasure"]
        check("brief-unbuildable-at-head-is-unmeasured",
              not got_failed and failed["judged"] == 0
              and any("could not be built at HEAD" in reason for reason in failed["unmeasured"]),
              (got_failed, failed))
        rd, got, _ = tick(r.root, st, facts, real_brief=True)
        om = rd["overmeasure"]
        check("brief-judged-at-its-own-commit",
              "B" in gathered and not got and om["judged"] == 1 and not om["unmeasured"], (gathered, got, om))


def t_unlanded_raise_retries():
    with Repo() as r:
        st = _baselined(r)
        c = bump(r.root, 2)
        visit(r.root, 2, [row("B", c)])
        rd, got, _ = tick(r.root, st, raise_=lambda kind, text: (False, "ingest.lock stayed busy"))
        rd2, got2, _ = tick(r.root, st)
        check("unlanded-raise-retries", rd["overmeasure"]["unmeasured"] and len(got2) == 1, (rd["overmeasure"], got2))


def t_earlier_versions_are_prior():
    """B's only PASS is in version/previous/0.1.0, and the first run of 0.2.0 runs B again with no change to it (the
    case of RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN)."""
    with Repo() as r:
        st = {}
        tick(r.root, st)                      # the first pass: nothing of 0.2.0 on disk yet
        visit(r.root, 1, [row("A", r.c2[:10]), row("B", r.c2[:10])])
        rd, got, _ = tick(r.root, st)
        check("earlier-versions-are-prior", len(got) == 1 and ": B;" in got[0][1] and "touched 1" in got[0][1],
              (got, rd["overmeasure"]))


def _pure():
    tests = {k: {"kind": "live", "stage": "6"} for k in "ABCDE"}
    prior = {"B": [(0, row("B", "x"))], "C": [(0, row("C", "x", verdict="FAIL", outcome="MOD FAILURE"))],
             "D": [(0, row("D", "x"))], "E": [(0, row("E", "x"))]}
    res = OM.judge(["A", "B", "C", "D", "E", "Z"], tests, prior, lambda p: {t: "untouched" for t in p},
                   lambda p: {"D": "the mod list changed", "E": "the new mod list cannot be read: tier refused"})
    return tests, prior, res


def t_never_run_and_failed_are_owed():
    tests, prior, res = _pure()
    check("never-run-and-failed-are-owed",
          res["why"].get("A") == "never run" and res["why"].get("C") == "no clean pass" and res["over"] == ["B"],
          res)


def t_unreadable_owed_is_not_over():
    tests, prior, res = _pure()
    check("unreadable-owed-is-not-over", "E" in res["blind"] and "E" not in res["over"]
          and res["why"].get("D", "").startswith("owed"), res)



def t_unmeasured_raises_nothing():
    tests, prior, _ = _pure()

    def blind(p):
        raise OSError("git gone")
    try:
        OM.judge(["B"], tests, prior, blind, lambda p: {})
        check("unmeasured-raises-nothing", False, "no Unmeasured")
    except OM.Unmeasured:
        check("unmeasured-raises-nothing", True)


def t_no_site_check_is_owed():
    tests = {"B": {"kind": "live", "stage": "6"}}
    check("no-site-check-is-owed", OM.clean_pass(tests["B"], [(0, row("B", "x", site_checked=False))]) is None)


class FakeIng:
    def __init__(self):
        self.calls = []

    def rimflow(self, *a):
        self.calls.append(a)
        return 0, "ok"

    def publish(self, n, message=None):
        self.calls.append(("publish", message))
        return "published"


def _raises():
    out = {}
    for s in (None, "done", "doing", "dropped"):
        ing = FakeIng()
        ok, did = OM.raise_item("run", "TMod 0.2.0 visit 2: ran 2, 1 OVER", state=lambda i, s=s: s, ing=ing, lock=object())
        out[s] = (ok, [c[0] for c in ing.calls], ing.calls)
    return out


def t_fixed_id_per_cause():
    out, iid = _raises(), OM.FIXED["run"][0]
    check("fixed-id-per-cause", out[None][0] and out[None][1] == ["spawn", "note", "publish"]
          and iid in out[None][2][0] and OM.FIXED["brief"][0] != iid, out[None])


def t_repeat_reopens():
    out = _raises()
    check("repeat-reopens", out["done"][1] == ["live", "note", "publish"] and "broken" in out["done"][2][0]
          and out["doing"][1] == ["note", "publish"], (out["done"], out["doing"]))


def t_retired_item_not_refiled():
    out = _raises()
    check("retired-item-not-refiled", out["dropped"][0] is True and out["dropped"][1] == []
          and "nothing was filed" in OM.raise_item("run", "x", state=lambda i: "dropped", ing=FakeIng(), lock=object())[1],
          out["dropped"])


def t_planted_rows_ignored_in_prior():
    """Planted-fault rows in an earlier run are not measurements of the mod: a planted FAIL does not erase a prior clean
    PASS, and a planted PASS does not count as a prior clean PASS."""
    with Repo() as r:
        st = _baselined(r)
        # 1) B already has a clean PASS from 0.1.0 + visit 1; an early planted-fault FAIL before visit 2 must not
        #    erase B's clean PASS (so visit 2 running untouched B still raises OVER).
        rows(r.root, "design/concepts/%s/version/in_game/early_rows.jsonl" % MOD, [
            row("B", r.c2[:10], verdict="FAIL", outcome="MOD FAILURE", before_visit=2, item="IT_PLANT", planted=True),
        ])
        c = bump(r.root, 2)
        visit(r.root, 2, [row("A", c), row("B", c)])
        rd, got, _ = tick(r.root, st)
        ok_fail_ignored = len(got) == 1 and got[0][0] == "run" and ": B;" in got[0][1]
        # 2) A planted-fault PASS in prior_of must not count as a real prior row for a never-run check.
        runs = [(("0.2.0", "early", 1, "IT_PLANT"), [row("C", r.c2[:10], stamps=["PLANTED miss"])]),
                (("0.2.0", "visit", 1, None), [row("C", r.c2[:10])])]
        ok_pass_ignored = "C" not in OM.prior_of(runs, ("0.2.0", "visit", 1, None))
        check("planted-rows-ignored-in-prior", ok_fail_ignored and ok_pass_ignored, (got, ok_fail_ignored, ok_pass_ignored))


def t_disk_sealed_looks_judged_on_tick():
    """observe() reads sealed looks from version/judge_looks/verdicts.jsonl and prior walk passes from
    version/previous/<v>/stage_record.json even when facts carries no injected 'looks' list."""
    with Repo() as r:
        v = "design/concepts/%s/version" % MOD
        # Add bars mapping BAR_A -> A, BAR_B -> B, BAR_WALK -> B into test_table.json
        tt = {
            "tests": {
                "A": {"kind": "live", "stage": "6", "exercises": ["src/RimMandrake/TMod/Defs/a.xml"]},
                "B": {"kind": "live", "stage": "6", "exercises": ["src/RimMandrake/TMod/Defs/b.xml"]},
            },
            "bars": [
                {"id": "BAR_A", "decides": ["A"]},
                {"id": "BAR_B", "decides": ["B"]},
                {"id": "BAR_WALK", "decides": ["B"]},
                {"id": "BAR_PASS_REC", "decides": ["B"]},
            ],
        }
        write(r.root, v + "/test_table.json", json.dumps(tt))
        # Record a passed previous version 0.1.0 at c1 covering BAR_WALK
        write(r.root, v + "/previous/0.1.0/stage_record.json", json.dumps({
            "mod": MOD, "version": "0.1.0", "stage": "passed", "commit": r.c1, "bars": ["BAR_WALK"],
        }))
        verdicts_rel = v + "/judge_looks/verdicts.jsonl"
        # 1) Pre-existing sealed look LOOK-1 at c1 passing BAR_A and BAR_B is baselined on the first tick
        l1 = {"look_id": "LOOK-1", "mod": MOD, "kind": "blind_round", "commit": r.c1,
              "scope": ["BAR_A", "BAR_B"], "verdict": "PASS", "passed": ["BAR_A", "BAR_B"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1])
        st = {}
        rd0, got0, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_base = (not got0 and rd0["overmeasure"]["baseline"] >= 1)

        # 2) New sealed look LOOK-2 at c2 (only a.xml changed) scopes BAR_A and untouched BAR_B -> OVER on BAR_B
        l2 = {"look_id": "LOOK-2", "mod": MOD, "kind": "blind_round", "commit": r.c2,
              "scope": ["BAR_A", "BAR_B"], "verdict": "PASS", "passed": ["BAR_A", "BAR_B"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2])
        rd1, got1, needs1 = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_over = (len(got1) == 1 and got1[0][0] == "look" and "BAR_B" in got1[0][1]
                   and "BAR_A" not in got1[0][1] and bool(needs1))

        # 3) New sealed look LOOK-3 after bumping a.xml scopes ONLY touched BAR_A -> nothing raised
        c3 = bump(r.root, 3)
        l3 = {"look_id": "LOOK-3", "mod": MOD, "kind": "blind_round", "commit": c3,
              "scope": ["BAR_A"], "verdict": "PASS", "passed": ["BAR_A"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2, l3])
        _, got2, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_touched = not got2

        # 4) New sealed look LOOK-4 scopes untouched BAR_WALK (passed by 0.1.0 his walk) -> OVER on BAR_WALK
        l4 = {"look_id": "LOOK-4", "mod": MOD, "kind": "blind_round", "commit": c3,
              "scope": ["BAR_WALK"], "verdict": "PASS", "passed": ["BAR_WALK"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2, l3, l4])
        _, got3, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_walk = (len(got3) == 1 and got3[0][0] == "look" and "BAR_WALK" in got3[0][1])

        # 5) A REFUSE on BAR_B clears its prior PASS so a follow-up look on BAR_B is owed, not OVER
        l5 = {"look_id": "LOOK-5", "mod": MOD, "kind": "blind_round", "commit": c3,
              "scope": ["BAR_B"], "verdict": "REFUSE", "passed": [],
              "refusals": [{"key": {"line_item": "BAR_B", "target_id": "x", "fault_class": "wrong"}}],
              "void": False, "sealed": True}
        l6 = {"look_id": "LOOK-6", "mod": MOD, "kind": "blind_round", "commit": c3,
              "scope": ["BAR_B"], "verdict": "PASS", "passed": ["BAR_B"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2, l3, l4, l5, l6])
        _, got_ref, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        # LOOK-5 itself scoped untouched BAR_B (1 OVER), while LOOK-6 after REFUSE is owed (0 OVER)
        ok_refuse = (len(got_ref) == 1 and "LOOK-5" in got_ref[0][1] and "LOOK-6" not in got_ref[0][1])

        # 6) Real maturation pass record in version/passes/0.1.0.json (bars.locked + build.mod_sha)
        #    counts as prior walk pass even without previous/<v>/stage_record.json (on a bar never looked before).
        os.remove(os.path.join(r.root, v, "previous/0.1.0/stage_record.json"))
        write(r.root, v + "/passes/0.1.0.json", json.dumps({
            "mod": MOD, "version": "0.1.0", "commit": r.c1,
            "build": {"mod_sha": r.c1[:10]},
            "bars": {"locked": ["BAR_PASS_REC"], "read": None},
        }))
        l7 = {"look_id": "LOOK-7", "mod": MOD, "kind": "blind_round", "commit": c3,
              "scope": ["BAR_PASS_REC"], "verdict": "PASS", "passed": ["BAR_PASS_REC"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2, l3, l4, l5, l6, l7])
        _, got_pass_rec, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_pass_rec = (len(got_pass_rec) == 1 and got_pass_rec[0][0] == "look" and "BAR_PASS_REC" in got_pass_rec[0][1])

        # 7) Look of a DIFFERENT kind (live_game after blind_round on same commit) is NOT OVER, and a picture look
        #    whose loaded_build changed without applicability evidence is OVER.
        l8 = {"look_id": "LOOK-8", "mod": MOD, "kind": "live_game", "commit": c3, "loaded_build": "buildA",
              "scope": ["BAR_A"], "verdict": "PASS", "passed": ["BAR_A"],
              "refusals": [], "void": False, "sealed": True}
        l9 = {"look_id": "LOOK-9", "mod": MOD, "kind": "live_game", "commit": c3, "loaded_build": "buildB",
              "scope": ["BAR_A"], "verdict": "PASS", "passed": ["BAR_A"],
              "refusals": [], "void": False, "sealed": True}
        rows(r.root, verdicts_rel, [l1, l2, l3, l4, l5, l6, l7, l8, l9])
        _, got_kinds, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_kinds = (len(got_kinds) == 1 and "LOOK-9" in got_kinds[0][1])

        # 8) Corrupt verdicts.jsonl -> UNMEASURED, raises nothing and never crashes tick
        write(r.root, verdicts_rel, "{not valid json\n")
        rd4, got4, _ = tick(r.root, st, {MOD: {"stage": "in_game", "live_units": []}})
        ok_corrupt = (not got4 and any("verdicts.jsonl" in u for u in rd4["overmeasure"]["unmeasured"]))

        check("disk-sealed-looks-judged-on-tick",
              ok_base and ok_over and ok_touched and ok_walk and ok_refuse and ok_pass_rec and ok_kinds and ok_corrupt,
              {"base": (ok_base, rd0["overmeasure"], got0), "over": (ok_over, got1),
               "touched": (ok_touched, got2), "walk": (ok_walk, got3),
               "refuse": (ok_refuse, got_ref), "pass_rec": (ok_pass_rec, got_pass_rec),
               "kinds": (ok_kinds, got_kinds), "corrupt": (ok_corrupt, rd4["overmeasure"], got4)})


def t_reloaded_segment_raises():
    with Repo() as r:
        _, tests = OM.table(r.root, MOD)
        reading = row("B", r.c2[:10])
        segment = {
            "segment_id": "after-reload",
            "rows": [reading],
            "prev_rows": [reading.copy()],
            "tests": tests,
            "relate": lambda passed: {check_id: "untouched" for check_id in passed},
        }
        rd, got, _ = tick(r.root, {}, {MOD: {"stage": "offline_build", "reload_segments": [segment]}})
        check("reloaded-segment-raises",
              len(got) == 1 and got[0][0] == "reload" and "1 OVER" in got[0][1] and ": B;" in got[0][1],
              (got, rd["overmeasure"]))


def t_ledger_refused_pass_is_owed():
    """A check whose earlier PASS is refused by scene_verdicts.exit_veto (not Conductor-asserted) is owed, not OVER:
    a brief listing it and a run executing it raise nothing, while a clean ledger PASS or a Conductor-asserted prior
    PASS still raises OVER."""
    import conductor_assert as CA
    v = "design/concepts/%s/version" % MOD
    tainted_marks = {"overlay": "settings abcdef123456", "tainted": True,
                     "stamps": ["EXPLORED", "SAVE_DIRTY", "TUNED"]}
    with Repo() as r:
        tt_path = os.path.join(r.root, v, "test_table.json")
        with open(tt_path, encoding="utf-8") as fh:
            tt = json.load(fh)
        tt["tests"]["B"].update(test_kind="A", tag_evidence="deterministic check on fixed map")
        write(r.root, v + "/test_table.json", json.dumps(tt))
        st = _baselined(r)
        base_run = {"rec": "run", "run": "scn_1:run_1", "scene": "B", "claim": "claim_b", "build": r.c2[:10],
                    "outcome": "SUCCESS", "receipt": "rcpt_1", "arm": "reference", "build_kind": "RELEASE",
                    "map_kind": "settlement"}
        # 1) Tainted/stamped run in scene_runs.jsonl -> ledger reads ZERO -> B is owed, brief & run raise nothing
        rows(r.root, v + "/scene_runs.jsonl", [dict(base_run, **tainted_marks)])
        _, got_brief, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 2, "to_run": ["B"], "live_units": []}})
        c3 = bump(r.root, 3)
        visit(r.root, 2, [row("A", c3), row("B", c3)])
        _, got_run, _ = tick(r.root, st)
        # 2) Clean SUCCESS run in scene_runs.jsonl -> ledger reads PASS -> brief listing untouched B still raises OVER
        rows(r.root, v + "/scene_runs.jsonl", [dict(base_run, run="scn_2:run_2", receipt="rcpt_2", build=c3,
                                                    overlay="none", tainted=False, stamps=[])])
        _, got_clean_over, _ = tick(r.root, st, {MOD: {"stage": "in_game", "visit": 3, "to_run": ["B"], "live_units": []}})
    # 3) Conductor-asserted prior PASS -> not owed by ledger refusal; brief & run executing untouched B still raise OVER
    with Repo() as r2:
        tt_path = os.path.join(r2.root, v, "test_table.json")
        with open(tt_path, encoding="utf-8") as fh:
            tt = json.load(fh)
        tt["tests"]["B"].update(test_kind="A", tag_evidence="deterministic check on fixed map")
        write(r2.root, v + "/test_table.json", json.dumps(tt))
        visit(r2.root, 1, [row("A", r2.c2[:10]),
                           row("B", r2.c2[:10], asserted={"by": CA.BY, "at": "2026-12-13T00:00:00Z", "why": "test"})])
        st2 = {}
        tick(r2.root, st2)
        rows(r2.root, v + "/scene_runs.jsonl", [{
            "rec": "run", "run": "scn_3:run_1", "scene": "B", "claim": "claim_b", "build": r2.c2[:10],
            "outcome": "SUCCESS", "receipt": "rcpt_3", "arm": "reference", "build_kind": "RELEASE",
            "map_kind": "settlement", **tainted_marks,
        }])
        _, got_asserted_brief, _ = tick(r2.root, st2, {MOD: {"stage": "in_game", "visit": 2, "to_run": ["B"], "live_units": []}})
        c3 = bump(r2.root, 3)
        visit(r2.root, 2, [row("A", c3), row("B", c3)])
        _, got_asserted_run, _ = tick(r2.root, st2)
    # 4) Real visit lifecycle: visit 2 runs owed B cleanly and appends its clean run to scene_runs.jsonl BEFORE the
    #    post-run tick judges visit 2 (live-run-waits). Visit 2's own clean ledger line must not hide visit 1's refusal,
    #    so visit 2 raises nothing; a later visit 3 rerunning untouched B then sees visit 2's clean run and raises OVER.
    with Repo() as r3:
        tt_path = os.path.join(r3.root, v, "test_table.json")
        with open(tt_path, encoding="utf-8") as fh:
            tt = json.load(fh)
        tt["tests"]["B"].update(test_kind="A", tag_evidence="deterministic check on fixed map")
        write(r3.root, v + "/test_table.json", json.dumps(tt))
        visit(r3.root, 1, [row("A", r3.c2[:10], at="2026-12-13T01:00:05Z"),
                           row("B", r3.c2[:10], at="2026-12-13T01:00:05Z")])
        st3 = {}
        tick(r3.root, st3)
        run1 = {"rec": "run", "run": "scn_4:run_1", "scene": "B", "claim": "claim_b", "build": r3.c2[:10],
                "outcome": "SUCCESS", "receipt": "rcpt_4_1", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "at": "2026-12-13T01:00:00Z", **tainted_marks}
        c3 = bump(r3.root, 3)
        run2 = {"rec": "run", "run": "scn_4:run_2", "scene": "B", "claim": "claim_b", "build": c3,
                "outcome": "SUCCESS", "receipt": "rcpt_4_2", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "at": "2026-12-13T02:00:00Z",
                "overlay": "none", "tainted": False, "stamps": []}
        rows(r3.root, v + "/scene_runs.jsonl", [run1, run2])
        visit(r3.root, 2, [row("A", c3, at="2026-12-13T02:00:05Z"), row("B", c3, at="2026-12-13T02:00:05Z")])
        _, got_v2_self_clean, _ = tick(r3.root, st3)
        run3 = dict(run2, run="scn_4:run_3", receipt="rcpt_4_3", at="2026-12-13T03:00:00Z")
        rows(r3.root, v + "/scene_runs.jsonl", [run1, run2, run3])
        visit(r3.root, 3, [row("B", c3, at="2026-12-13T03:00:05Z")])
        _, got_v3_over, _ = tick(r3.root, st3)
    # 5) Symmetric case: visit 1 had no ledger line for B, so B was not owed; visit 2's own tainted ledger line must
    #    not retroactively excuse visit 2 from raising OVER.
    with Repo() as r4:
        tt_path = os.path.join(r4.root, v, "test_table.json")
        with open(tt_path, encoding="utf-8") as fh:
            tt = json.load(fh)
        tt["tests"]["B"].update(test_kind="A", tag_evidence="deterministic check on fixed map")
        write(r4.root, v + "/test_table.json", json.dumps(tt))
        visit(r4.root, 1, [row("A", r4.c2[:10], at="2026-12-13T01:00:05Z"),
                           row("B", r4.c2[:10], at="2026-12-13T01:00:05Z")])
        st4 = {}
        tick(r4.root, st4)
        rows(r4.root, v + "/scene_runs.jsonl", [{
            "rec": "run", "run": "scn_5:run_1", "scene": "B", "claim": "claim_b", "build": r4.c2[:10],
            "outcome": "SUCCESS", "receipt": "rcpt_5_1", "arm": "reference", "build_kind": "RELEASE",
            "map_kind": "settlement", "at": "2026-12-13T02:00:00Z", **tainted_marks,
        }])
        visit(r4.root, 2, [row("B", r4.c2[:10], at="2026-12-13T02:00:05Z")])
        _, got_v2_self_tainted, _ = tick(r4.root, st4)
    check("ledger-refused-pass-is-owed",
          not got_brief and not got_run and len(got_clean_over) == 1 and got_clean_over[0][0] == "brief"
          and ": B;" in got_clean_over[0][1]
          and len(got_asserted_brief) == 1 and got_asserted_brief[0][0] == "brief" and ": B;" in got_asserted_brief[0][1]
          and len(got_asserted_run) == 1 and got_asserted_run[0][0] == "run" and ": B;" in got_asserted_run[0][1]
          and not got_v2_self_clean
          and len(got_v3_over) == 1 and got_v3_over[0][0] == "run" and ": B;" in got_v3_over[0][1]
          and len(got_v2_self_tainted) == 1 and got_v2_self_tainted[0][0] == "run" and ": B;" in got_v2_self_tainted[0][1],
          {"brief": got_brief, "run": got_run, "clean_over": got_clean_over,
           "asserted_brief": got_asserted_brief, "asserted_run": got_asserted_run,
           "v2_self_clean": got_v2_self_clean, "v3_over": got_v3_over, "v2_self_tainted": got_v2_self_tainted})


def main():
    for t in (t_never_run_and_failed_are_owed, t_unreadable_owed_is_not_over, t_unmeasured_raises_nothing,
              t_no_site_check_is_owed, t_fixed_id_per_cause, t_repeat_reopens, t_retired_item_not_refiled,
              t_baseline_files_nothing, t_planted_untouched_raises, t_one_key_raises_once,
              t_touched_only_raises_nothing, t_live_run_waits, t_brief_over_raises, t_brief_judged_at_its_own_commit,
              t_unlanded_raise_retries,
              t_earlier_versions_are_prior, t_planted_rows_ignored_in_prior,
              t_disk_sealed_looks_judged_on_tick, t_reloaded_segment_raises, t_ledger_refused_pass_is_owed):
        t()
    print("%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
