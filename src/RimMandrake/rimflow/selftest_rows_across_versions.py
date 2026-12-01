#!/usr/bin/env python3
"""selftest_rows_across_versions.py: the promises of design/specs/2026-11-21-rerun-only-related/boundary.md about the
in-game rows of a mod's earlier Design Versions (item RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN).
selftest_rerun_relation.py runs this file and reports each promise under its own name.

Measured 2026-11-30 10:48 PM PST: `rerun_relation.py --mod GimmeSomeSlack` read "214 check(s), 2 touched, 212 with no
row, 0 untouched", because next-version set 0.2.0's visits aside in version/previous/0.2.0/in_game and no reader of rows
looked there: Stage 6 of 0.3.0 would have run every scene again.

Each test builds a throwaway git repository with one mod whose 0.9.0 and 0.10.0 visits are set aside, and READS what the
real code answers: the relation's command line, the visit brief's plan (maturation.ingame_to_run), the carried rows, the
runs history and the Stage 6 exit of visit 1. Offline: no game, bridge, claude, unit, landing or live store.

  --mutate lexical_versions   plants "the set-aside versions are read in name order" (0.10.0 before 0.9.0); red
  --mutate no_stale_split     plants "an early row made before the version opened is a row of this version"; red
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="rows_across_versions_")
for _k, _v in (("RM_MATURATION_DISPATCH_DIR", "_dispatch"), ("RM_DISPATCHER_STATE", "_dispatcher"),
               ("RM_REFUSAL_DIR", "_refusals"), ("RM_OPS_WATCH_DIR", "_ops")):
    os.environ[_k] = os.path.join(TMP, _v)      # never a live store
os.environ["RM_STAGE_LAND"] = "0"
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_ROLE_UNIT"):
    os.environ.pop(_k, None)
import maturation as M              # noqa: E402
import build_match as BM            # noqa: E402
import rerun_relation as RR         # noqa: E402

MOD, VER, OLD = "Carried", "0.11.0", ("0.9.0", "0.10.0")
CHECKS = ("sc_a", "sc_b", "sc_c", "sc_d")
OPENED = "2026-11-30T22:00:00-08:00"
BEFORE, AFTER = "2026-11-27T08:00:00-08:00", "2026-11-30T23:00:00-08:00"


class Tree(object):
    """c0: the mod at the earlier version's runs; c1 (HEAD): B.cs changed and sc_new added. sc_a and sc_c read A.cs, sc_b
    and sc_d read B.cs."""

    def __init__(self, table_edit=None):
        self.root = tempfile.mkdtemp(prefix="r_", dir=TMP)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "selftest@example.invalid")
        self.git("config", "user.name", "selftest")
        self.tests = {t: {"id": t, "kind": "live_minimal", "stage": "6", "tier": "carried",
                          "file": "src/RimMandrake/%s/validation.py" % MOD, "entry": t,
                          "reads": ["src/RimMandrake/%s/Source/%s.cs" % (MOD, "A" if t in ("sc_a", "sc_c") else "B")]}
                      for t in CHECKS}
        self.put("src/RimMandrake/%s/validation.py" % MOD,
                 "".join("def %s():\n    return 1\n" % t for t in CHECKS + ("sc_new", "sc_c2")))
        for c in "AB":
            self.put("src/RimMandrake/%s/Source/%s.cs" % (MOD, c), "class %s { int v = 0; }\n" % c)
        self.put(self.c("version/test_table.json"), json.dumps({"version": OLD[-1], "tests": self.tests}))
        self.put(self.c("version/VERSION.json"), json.dumps({"version": VER}))
        self.put(self.c("journal.md"), "# j\n\n- **Stage now:** x.\n- **Waiting on:** x.\n- **Next:** x.\n")
        self.put(self.c("version/stage_record.json"), json.dumps({
            "mod": MOD, "version": VER, "stage": "offline_build", "cycles": {"visit": 0, "total": 0}, "moves": [],
            "seeded": {"at": OPENED, "by": "maturation.py next-version", "from_version": OLD[-1],
                       "previous": "version/stage_record_%s.json" % OLD[-1]}}))
        self.put("infrastructure/state/ledger/events/OWNER.jsonl", "")
        self.c0 = self.commit("base")
        self.put("src/RimMandrake/%s/Source/B.cs" % MOD, "class B { int v = 1; }\n")
        tests = dict(self.tests, sc_new=dict(self.tests["sc_a"], id="sc_new", entry="sc_new"))
        if table_edit:
            table_edit(tests)
        self.tests = tests
        self.put(self.c("version/test_table.json"), json.dumps({"version": VER, "tests": tests}))
        self.c1 = self.commit("the new version's change")

    def c(self, p):
        return "design/concepts/%s/%s" % (MOD, p)

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root] + list(a), capture_output=True, text=True, timeout=60,   # budget: danger=a hung git call holds the selftest for ever; evidence=none recorded, a hang guard only; longest=1s (the whole file ran in 1.5 s, run_selftests 2026-11-30)
                              check=True).stdout.strip()

    def put(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def commit(self, msg):
        self.git("add", "-A", ".")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def old_rows(self, version, visit, rows):
        """rows: {check: dict of fields over a PASS on c0}, as next-version left them in version/previous/<v>/."""
        self.put(self.c("version/previous/%s/in_game/visit_%d/rows.jsonl" % (version, visit)), "".join(
            json.dumps(dict({"test": t, "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True,
                             "mod_sha": self.c0}, **kw)) + "\n" for t, kw in rows.items()))

    def early_line(self, check, at, before_visit, **kw):
        p = os.path.join(self.root, self.c("version/in_game/early_rows.jsonl"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a") as f:
            f.write(json.dumps(dict({"test": check, "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True,
                                     "mod_sha": self.c0, "at": at, "before_visit": before_visit}, **kw)) + "\n")


def relation_line(tr):
    buf = io.StringIO()
    with redirect_stdout(buf):
        RR.main(["--mod", MOD, "--root", tr.root])
    return buf.getvalue().strip().splitlines()[-1]


def t_earlier_version_rows_carry_by_the_relation():
    out = {}
    tr = Tree()
    tr.old_rows("0.9.0", 1, {t: {} for t in CHECKS})
    tt = {"tests": tr.tests}
    line = relation_line(tr)
    out["relation"] = "5 check(s), 2 touched, 0 with no readable relation, 1 with no row, 2 untouched" in line, line
    plan = M.ingame_to_run(tr.root, MOD, 1, tt)
    out["visit 1 plan"] = plan == (["sc_b", "sc_d", "sc_new"], ["sc_a", "sc_c"]), plan
    c = BM.carried_rows(tr.root, MOD)
    out["carried as visit 0 of 0.9.0"] = all(c[t].get("_visit") == 0 and c[t].get("_version") == "0.9.0"
                                             for t in CHECKS), {t: (c[t].get("_visit"), c[t].get("_version")) for t in c}
    out["never this visit's row"] = not [t for t, r in BM.carried_rows(tr.root, MOD, 1).items() if r.get("_visit") == 1]
    # the window's red deciders (visit_first.py) read the same rows: a carried PASS is no red decider, a new check is
    import visit_first as VF
    red = VF.red_deciders(os.path.join(tr.root, tr.c("version")), dict(tt, bars=[{"id": "b1", "decides": [
        "sc_a", "sc_new"]}]), {"b1"})
    out["red deciders"] = red == {"sc_new": "never run"}, red
    # the Stage 6 exit of visit 1: its driver ran the touched checks; the untouched ones are carried, not "no row"
    tr.put(tr.c("version/in_game/visit_1/rows.jsonl"), "".join(json.dumps(
        {"test": t, "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True, "mod_sha": tr.c1}) + "\n"
        for t in ("sc_b", "sc_d", "sc_new")))
    tr.put(tr.c("version/in_game/visit_1/SUMMARY.md"), "# s\n\n## Exit\n\ningame_rows: {sc_b: pass, sc_d: pass, "
           "sc_new: pass}\nstrange_open: 0\nsavegame: none.rws\nexit_met: true\n")
    ex = M.read_ingame_exit(tr.root, MOD, 1, tt)
    lines = ex.get("lines") or {}
    out["exit carries"] = ex.get("carried") == ["sc_a", "sc_c"] and all(
        (lines.get(t) or {}).get("count") == "pass" for t in ("sc_a", "sc_c")), (ex.get("carried"), lines)
    out["runs history"] = [v for v, _ in BM.check_runs(tr.root, MOD, 1).get("sc_a", [])] == [0]
    return all(v is True or (isinstance(v, tuple) and v[0]) for v in out.values()), out


def t_newest_row_of_any_version_decides():
    out = {}
    tr = Tree()
    tr.old_rows("0.9.0", 1, {t: {} for t in CHECKS})
    tr.old_rows("0.9.0", 2, {"sc_a": {"verdict": "FAIL", "outcome": "MOD FAILURE", "class": "MOD"}})
    # 0.10.0 is the newer version (a name sort reads it first): its FAIL of sc_c and PASS of sc_a decide
    tr.old_rows("0.10.0", 1, {"sc_a": {}, "sc_c": {"verdict": "FAIL", "outcome": "MOD FAILURE", "class": "MOD"}})
    # 0.10.0 visit 2: sc_a's run was spoiled by an outside fault, which decides nothing: its 0.10.0 visit 1 PASS stands
    tr.old_rows("0.10.0", 2, {"sc_a": {"verdict": "FAIL", "outcome": "ENVIRONMENT FAULT", "spoiled_by": "power cut"},
                              "sc_b": {"verdict": "FAIL", "outcome": "APPARATUS FAULT"}})
    run, counted = M.ingame_to_run(tr.root, MOD, 1, {"tests": tr.tests})
    out["plan"] = (run, counted) == (["sc_b", "sc_c", "sc_d", "sc_new"], ["sc_a"]), (run, counted)
    c = BM.carried_rows(tr.root, MOD)
    out["sc_a decided by 0.10.0's PASS"] = (c["sc_a"].get("_version"), c["sc_a"].get("verdict")) == ("0.10.0", "PASS")
    out["sc_b's spoiled run keeps its PASS"] = (c["sc_b"].get("_version"), c["sc_b"].get("verdict")) == ("0.9.0", "PASS")
    return all(v is True or (isinstance(v, tuple) and v[0]) for v in out.values()), out


def t_new_or_changed_check_in_the_version_runs():
    out = {}

    def edit(tests):
        tests["sc_c"] = dict(tests["sc_c"], entry="sc_c2")      # the check now enters at another scene

    tr = Tree(table_edit=edit)
    tr.old_rows("0.9.0", 1, dict({t: {} for t in CHECKS}, sc_a={"mod_sha": "0" * 40}))
    res = RR.relate(tr.root, MOD, tr.tests, {t: r for t, r in BM.carried_rows(tr.root, MOD).items() if t})
    out["new check has no row"] = res["norow"] == ["sc_new"], res["norow"]
    out["entry change touches"] = "sc_c" in res["touched"], res["touched"]
    out["unreadable alone"] = res["unreadable"] == ["sc_a"], res["unreadable"]
    out["the others keep theirs"] = sorted(res["touched"]) == ["sc_b", "sc_c", "sc_d"] and res["untouched"] == [], (
        res["touched"], res["untouched"])
    run, counted = M.ingame_to_run(tr.root, MOD, 1, {"tests": tr.tests})
    out["plan"] = (run, counted) == (["sc_a", "sc_b", "sc_c", "sc_d", "sc_new"], []), (run, counted)
    return all(v is True or (isinstance(v, tuple) and v[0]) for v in out.values()), out


def t_early_row_before_the_version_opened_is_the_earlier_versions():
    out = {}
    tr = Tree()
    tr.old_rows("0.10.0", 1, {t: {} for t in CHECKS})
    # left in version/in_game by an older next-version: made in 0.10.0 after its visits, numbered for 0.10.0's visit 5
    tr.early_line("sc_a", BEFORE, 5, verdict="FAIL", outcome="MOD FAILURE", **{"class": "MOD"})
    tr.early_line("sc_c", AFTER, 1)
    out["early rows of this version"] = [r["test"] for r in BM.early_rows(tr.root, MOD)] == ["sc_c"]
    c = BM.carried_rows(tr.root, MOD)
    out["stale row is the earlier version's newest"] = (c["sc_a"].get("_visit"), c["sc_a"].get("_version"),
                                                        c["sc_a"].get("verdict")) == (0, "0.10.0", "FAIL"), c["sc_a"]
    tr.put(tr.c("version/in_game/visit_5/rows.jsonl"), "")
    for k in range(1, 5):
        tr.put(tr.c("version/in_game/visit_%d/rows.jsonl" % k), "")
    out["visit 5 of this version does not take it"] = not [
        r for r in BM.rows_before(tr.root, MOD, 5)[1].get("sc_a", []) if r[0] == 5]
    run, counted = M.ingame_to_run(tr.root, MOD, 1, {"tests": tr.tests})
    out["plan"] = (run, counted) == (["sc_a", "sc_b", "sc_d", "sc_new"], ["sc_c"]), (run, counted)
    out["next-version sets the file aside"] = "version/in_game/early_rows.jsonl" in M.numbered_evidence(tr.root, MOD)
    return all(v is True or (isinstance(v, tuple) and v[0]) for v in out.values()), out


TESTS = (t_earlier_version_rows_carry_by_the_relation, t_newest_row_of_any_version_decides,
         t_new_or_changed_check_in_the_version_runs, t_early_row_before_the_version_opened_is_the_earlier_versions)


def name(f):
    return f.__name__[2:].replace("_", "-")


def _mutate(kind):
    if kind == "lexical_versions":
        BM._semver_key = lambda n: n
    elif kind == "no_stale_split":
        BM._before_open = lambda r, opened: False
    else:
        raise SystemExit("unknown mutation %s" % kind)


def main():
    if "--mutate" in sys.argv:
        _mutate(sys.argv[sys.argv.index("--mutate") + 1])
    bad = 0
    try:
        for f in TESTS:
            try:
                good, why = f()
            except Exception:       # noqa: BLE001  a crash is a red test, named
                good, why = False, traceback.format_exc(limit=4)
            print("%s  %s%s" % ("ok   " if good else "FAIL ", name(f), "" if good else ": %s" % (why,)))
            bad += not good
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d checks failed" % (bad, len(TESTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
