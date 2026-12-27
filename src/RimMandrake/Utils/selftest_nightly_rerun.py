#!/usr/bin/env python3
"""selftest_nightly_rerun.py -- NIGHTLY_REDS_FIX_RERUN_BEFORE_PAYING: before ops_watch files a nightly-red group, its
tests rerun once at origin/main with no LLM; a group green on that rerun files nothing and is counted as a flake.
Covers the gate in red_groups (green / red / unmeasured / budget spent / once per night / held groups), its
wiring through nightly_news, and rerun_at_main against a real throwaway git origin (green, red, behind origin/main,
missing test, a test deleted at origin/main, a green that did not run its check, a rerun past its budget)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="nightly_rerun_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_NIGHTLY_HELD"] = "0"
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402
import known_reds as K  # noqa: E402
K.new_items_per_pass = lambda: 8  # the test's own cap: the live policy may be paused at 0 (owner 2026-11-04)

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def grp(key, *tests):
    return {"key": "testing.red_" + key, "tests": list(tests), "said": "%d red: %s" % (len(tests), key), "due": "2026-11-07T11:00:00Z"}


class Fake:
    def __init__(self, verdicts):
        self.verdicts, self.calls = verdicts, []

    def __call__(self, tests, timeout):
        self.calls.append((tuple(tests), timeout))
        return self.verdicts[tests[0]], "fake", "abc1234567890"


NIGHT = "2026-11-04T11:00:00Z"
COP = {"detail_read": True, "groups": [grp("green", "src/x/selftest_flaky.py"), grp("red", "src/x/selftest_broken.py"),
                                       grp("unm", "src/x/selftest_cannot.py")]}
V = {"src/x/selftest_flaky.py": "green", "src/x/selftest_broken.py": "red", "src/x/selftest_cannot.py": "unmeasured"}

# ---- the gate in red_groups
f = Fake(V)
out = OW.red_groups(COP, NIGHT, state={}, rerun=f)
check("a group green on the rerun files nothing", "testing.red_green" not in out, sorted(out))
check("a group red on the rerun files as before", out.get("testing.red_red", {}).get("v") == 1, out.get("testing.red_red"))
check("a group the rerun could not measure files as before", out.get("testing.red_unm", {}).get("v") == 1, out.get("testing.red_unm"))
g = out.get("testing.nightly_reds_rerun_green", {})
check("the flake is counted, named and its sha said", g.get("m") == "MEASURED" and g.get("v") == 1
      and "selftest_flaky.py" in (g.get("x", {}).get("said") or "") and "abc1234567" in g["x"]["said"], g)
check("each group reran once, with the budget as its timeout", len(f.calls) == 3
      and all(0 < t <= OW.rerun_budget_s() for _, t in f.calls), f.calls)
check("the verdicts are kept for the night", OW.read_json(OW.rerun_path()).get("night") == NIGHT
      and len(OW.read_json(OW.rerun_path())["groups"]) == 3, OW.read_json(OW.rerun_path()))

f2 = Fake(V)
out2 = OW.red_groups(COP, NIGHT, state={}, rerun=f2)
check("the next pass of the same night reruns nothing and decides the same", not f2.calls
      and "testing.red_green" not in out2 and out2.get("testing.red_red", {}).get("v") == 1, (f2.calls, sorted(out2)))

f3 = Fake(V)
OW.red_groups(COP, "2026-11-05T11:00:00Z", state={}, rerun=f3)
check("a new night reruns its groups again", len(f3.calls) == 3, f3.calls)

f4 = Fake(V)
held = {"NIGHTLY_RED:testing.red_red": {}}
out4 = OW.red_groups({"detail_read": True, "groups": [grp("red", "src/x/selftest_broken.py")]}, "2026-11-06T11:00:00Z",
                     state=held, rerun=f4)
check("a group already filed (held) is never rerun", not f4.calls and out4.get("testing.red_red", {}).get("v") == 1, (f4.calls, out4))

f5 = Fake(V)
out5 = OW.red_groups(COP, "2026-11-07T11:00:00Z", state={}, rerun=None)
check("rerun=None turns the gate off: every group files, no flake reading", not f5.calls
      and all(k in out5 for k in ("testing.red_green", "testing.red_red", "testing.red_unm"))
      and "testing.nightly_reds_rerun_green" not in out5, sorted(out5))

# budget spent: a group the budget cannot reach waits (absent, not filed) and comes next pass
OW.rerun_path().unlink()
ticks = iter([0.0, 0.0, 200.0, 200.0, 200.0, 200.0])
gate = OW.RerunGate("2026-11-08T11:00:00Z", Fake(V), 100, clock=lambda: next(ticks))
check("within budget the group reruns", gate.verdict(COP["groups"][1]) == "red")
check("past the budget the group waits for the next pass", gate.verdict(COP["groups"][0]) == "later")
_saved = OW.rerun_budget_s
OW.rerun_budget_s = lambda: 0
f6 = Fake(V)
out6 = OW.red_groups(COP, "2026-11-09T11:00:00Z", state={}, rerun=f6)
check("no budget left: nothing reruns, nothing files, every group comes next pass", not f6.calls
      and not [k for k in out6 if k.startswith("testing.red_")], sorted(out6))
OW.rerun_budget_s = _saved

def boom(tests, timeout):
    raise RuntimeError("rerunner died")
out7 = OW.red_groups({"detail_read": True, "groups": [grp("dead", "src/x/selftest_flaky.py")]}, "2026-11-10T11:00:00Z",
                     state={}, rerun=boom)
check("a rerunner that dies files the group as before", out7.get("testing.red_dead", {}).get("v") == 1, out7)

# ---- wiring: the pass's own path (nightly_news -> red_groups) uses RERUN_REDS
_saved_measure, _saved_rr = K.measure, OW.RERUN_REDS
K.measure = lambda open_ids, now, with_cop=False: {"night": "2026-11-11T11:00:00Z", "news": [], "listed": [], "cured": [],
                                                    "reds": ["src/x/selftest_flaky.py"], "unlisted": ["src/x/selftest_flaky.py"],
                                                    "expired": [], "cop": {"detail_read": True, "overdue": [], "overdue_said": "",
                                                                           "groups": [grp("wire", "src/x/selftest_flaky.py")]}}
fw = Fake(V)
OW.RERUN_REDS = fw
try:
    pts = OW.nightly_news(0, {"open_ids": set()})
finally:
    K.measure, OW.RERUN_REDS = _saved_measure, _saved_rr
check("WIRE: the pass reruns a new group before filing it, and a green one files nothing", fw.calls
      and "testing.red_wire" not in pts and pts.get("testing.nightly_reds_rerun_green", {}).get("v") == 1, (fw.calls, sorted(pts)))
check("WIRE: the default rerunner is rerun_at_main", OW.RERUN_REDS is OW.rerun_at_main)

# ---- a filed group gets a fresh, exact rerun after its fix closes, outside sense
def test_held_rerun(verdict, *, retry=False):
    import ops_ledger
    item, fix = "SELFTEST_FIX_HELD_ABCD", "a" * 12
    tests = ["src/x/selftest_a.py", "src/x/selftest_b.py"]
    group = grp("held", *tests)
    key = group["key"]
    aid = "NIGHTLY_RED:" + key
    night = {"night": NIGHT, "news": [], "listed": [], "cured": [], "reds": tests, "unlisted": tests, "expired": [],
             "cop": {"detail_read": True, "overdue": [], "overdue_said": "", "groups": [group]}}
    events = [dict(event="file", id=item, seat="BENCH", title="Red group", kind="task", ts=NIGHT, **{"for": "BENCH"}),
              dict(event="close", id=item, seat="BENCH", sha=fix, noCode="retry fix landed", ts="2026-11-04T12:00:00Z")]
    alarms = OW.ops_dir() / "alarms.json"
    OW.atomic_json(alarms, {aid: {"state": "OPEN", "item": item}})
    OW.atomic_json(OW.rerun_path(), {"night": NIGHT, "groups": {key: {"tests": tests, "verdict": "green", "sha": "b" * 40}}})
    with patch.object(ops_ledger, "read_ledger", return_value=events), patch.object(K, "measure", return_value=night), \
            patch.object(OW, "qhome", return_value=TMP), patch.object(OW, "ghost_runs_reading", return_value=OW.M(0)), \
            patch.object(OW, "RERUN_REDS", return_value=(verdict, "fake", fix + "c" * 28)) as rerun:
        ctx = {"no_reruns": True}
        OW.c_flow(OW.epoch(NIGHT), {}, ctx)
        before = OW.nightly_news(OW.epoch(NIGHT), ctx)[key]["v"]
        OW.rerun_reds(now=OW.epoch(NIGHT), rules={"fixture": True})
        points = OW.nightly_news(OW.epoch(NIGHT), ctx)
        after = points[key]["v"]
        calls = rerun.call_args_list
        check("held rerun %s leaves reading %d" % (verdict, 0 if verdict == "green" else 2),
              before == 2 and after == (0 if verdict == "green" else 2) and len(calls) == 1
              and calls[0].args[0] == tests and calls[0].args[1] >= 540 and calls[0].kwargs.get("fix") == fix,
              (before, after, calls))
        if retry:
            age_proof(key)
            rerun.return_value = ("green", "RESULT: GREEN", fix + "c" * 28)
            OW.rerun_reds(now=OW.epoch(NIGHT), rules={"fixture": True})
            reading = OW.nightly_news(OW.epoch(NIGHT), ctx)[key]["v"]
            calls = rerun.call_args_list
            check("held rerun retries an aged unmeasured proof and clears the reading",
                  reading == 0 and len(calls) == 2 and calls[1] == calls[0], (reading, calls))
        if verdict == "green":
            group["tests"] = tests[:1]
            check("a green proof for a different test set leaves the held group red",
                  OW.nightly_news(OW.epoch(NIGHT), ctx)[key]["v"] == 1)
            group["tests"] = tests
            rules = {"alarm": {"clear_passes": 1}, "targets": [{"key": "testing.red_*", "tag": "NIGHTLY_RED",
                      "op": ">", "value": 0, "alarm": True, "marks": ["MEASURED"]}]}
            state = OW.run_alarms(points, rules, OW.epoch(NIGHT), {item}, None, open_ids=set(), closed_at=ctx["closes"])
            check("a measured green proof clears the held alarm", aid not in state, state)
            check("verifying a closed fix does not count as avoiding a new filing", points["testing.nightly_reds_rerun_green"]["v"] == 0)
            check("the old group does not refile after its alarm clears", key not in OW.nightly_news(OW.epoch(NIGHT), ctx))
    alarms.unlink(missing_ok=True)


for verdict in ("green", "red", "unmeasured", "gone"):
    test_held_rerun(verdict)

# ---- an unmeasured proof of a closed fix is a system failure, not a verdict: a later pass retries it
# (2026-12-11 testing.red_wiaezy: the dispatch checkout moved during the one proof rerun, and the cached "unmeasured"
# held a fixed red group at 2 until the next night)
OW.rerun_path().unlink(missing_ok=True)
hg, hfix = grp("retry", "src/x/selftest_a.py"), "f" * 12
seq, rcalls = [("unmeasured", "checkout moved during the rerun: a -> b", "c" * 40), ("green", "RESULT: GREEN", "d" * 40)], []


def seq_run(tests, timeout, fix=None):
    rcalls.append(fix)
    return seq[min(len(rcalls), len(seq)) - 1]


def age_proof(key, at="2026-11-04T11:00:00Z"):
    st = OW.read_json(OW.rerun_path())
    st["groups"][key]["at"] = at
    OW.atomic_json(OW.rerun_path(), st)


test_held_rerun("unmeasured", retry=True)

check("held retry: the first proof rerun is unmeasured",
      OW.RerunGate(NIGHT, seq_run, 100, verify_held=True).verdict(hg, hfix) == "unmeasured" and len(rcalls) == 1, rcalls)
check("held retry: a proof unmeasured just now is not rerun at once",
      OW.RerunGate(NIGHT, seq_run, 100, verify_held=True).verdict(hg, hfix) == "unmeasured" and len(rcalls) == 1, rcalls)
age_proof(hg["key"])
check("held retry: an unmeasured proof past the retry gap is rerun, and its green stands",
      OW.RerunGate(NIGHT, seq_run, 100, verify_held=True).verdict(hg, hfix) == "green" and len(rcalls) == 2, rcalls)
age_proof(hg["key"])
check("held retry: a green proof is kept, never rerun",
      OW.RerunGate(NIGHT, seq_run, 100, verify_held=True).verdict(hg, hfix) == "green" and len(rcalls) == 2, rcalls)
OW.rerun_path().unlink(missing_ok=True)
seq[:] = [("unmeasured", "test past its budget", "c" * 40)]
rcalls.clear()
for _ in range(OW.HELD_UNMEASURED_TRIES + 2):
    OW.RerunGate(NIGHT, seq_run, 100, verify_held=True).verdict(hg, hfix)
    age_proof(hg["key"])
check("held retry: a proof that never measures stops after HELD_UNMEASURED_TRIES, so it cannot hold the one proof "
      "slot of every pass", len(rcalls) == OW.HELD_UNMEASURED_TRIES, rcalls)
check("held retry: a new group's unmeasured verdict is still kept for the night (it files as before)",
      OW.RerunGate(NIGHT, seq_run, 100).verdict(grp("unm", "src/x/selftest_cannot.py")) == "unmeasured"
      and OW.RerunGate(NIGHT, seq_run, 100).verdict(grp("unm", "src/x/selftest_cannot.py")) == "unmeasured"
      and len(rcalls) == OW.HELD_UNMEASURED_TRIES + 1, rcalls)
OW.rerun_path().unlink(missing_ok=True)

# ---- rerun_at_main against a real throwaway origin
STUB = '''import sys
args = sys.argv[1:]
names = args[args.index("--only") + 1:]
bad = [n for n in names if "red" in n]
if any("slow" in n for n in names):
    import time; time.sleep(30)
if any("blind" in n for n in names):
    print("UNMEASURED (1/1) -- did NOT run their check")
if "--no-cache" in args and "--because" in args:
    for name in names:
        if not any(word in name for word in ("red", "blind", "skip")):
            print(f"PASS          0.1s  {name}")
print("RESULT: " + ("RED" if bad else "GREEN") + " (green = FAIL 0 and CRASH 0)")
sys.exit(1 if bad else 0)
'''


def sh(*a, cwd=None):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True)


org, wc = TMP / "origin.git", TMP / "wc"
sh("git", "init", "-q", "--bare", "-b", "main", str(org))
sh("git", "clone", "-q", str(org), str(wc))
(wc / "src/RimMandrake/Utils").mkdir(parents=True)
(wc / "src/RimMandrake/Utils/run_selftests.py").write_text(STUB)
for n in ("selftest_ok.py", "selftest_red.py", "selftest_blind.py", "selftest_slow.py", "selftest_skip.py"):
    (wc / "src/RimMandrake/Utils" / n).write_text("")
for a in (("add", "."), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"), ("push", "-q", "origin", "main")):
    sh("git", *a, cwd=wc)
U_ = "src/RimMandrake/Utils/"
v, said, sha = OW.rerun_at_main([U_ + "selftest_ok.py"], 20, root=wc)
check("rerun_at_main: green at origin/main is green, with the sha", v == "green" and sha and len(sha) == 40, (v, said, sha))
fix_sha = sha[:12]
v, said, _ = OW.rerun_at_main([U_ + "selftest_ok.py", U_ + "selftest_red.py"], 20, root=wc)
check("rerun_at_main: a failing test is red", v == "red", (v, said))
v, said, _ = OW.rerun_at_main([U_ + "selftest_blind.py"], 20, root=wc)
check("rerun_at_main: a green whose test did not run its check is unmeasured, not green", v == "unmeasured", (v, said))
v, said, _ = OW.rerun_at_main([U_ + "selftest_slow.py"], 2, root=wc)
check("rerun_at_main: a rerun past its budget is unmeasured", v == "unmeasured" and "budget" in said, (v, said))
v, said, _ = OW.rerun_at_main([U_ + "selftest_gone.py"], 20, root=wc)
check("rerun_at_main: a test origin/main never held (a parse bug) is unmeasured, not gone", v == "unmeasured"
      and "never deleted" in said, (v, said))
# NIGHTLY_COP_FIX_RED_WARIWE_XVFM_WYEK: a test deleted on origin/main AFTER the night ran, while this checkout still
# holds it (the dispatch clone trails main): existence must be judged after the pull, and the deletion reads "gone"
dl = TMP / "deleter"
sh("git", "clone", "-q", str(org), str(dl))
for a in (("rm", "-q", U_ + "selftest_red.py"), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "drop"),
          ("push", "-q", "origin", "main")):
    sh("git", *a, cwd=dl)
check("setup: the stale checkout still holds the deleted test", (wc / U_ / "selftest_red.py").is_file())
v, said, _ = OW.rerun_at_main([U_ + "selftest_red.py"], 20, root=wc)
check("rerun_at_main: a test deleted at origin/main is gone", v == "gone" and "selftest_red.py" in said, (v, said))
v, said, _ = OW.rerun_at_main([U_ + "selftest_red.py", U_ + "selftest_ok.py"], 20, root=wc)
check("rerun_at_main: a group partly deleted reruns what is left", v == "green", (v, said))
other_sha = OW._git(wc, "-c", "user.name=t", "-c", "user.email=t@t", "commit-tree", "HEAD^{tree}", "-m", "unrelated fix")
for names, fix, expected, why in (
        (("ok",), fix_sha, "green", "RESULT"),
        (("ok",), other_sha, "unmeasured", "is-ancestor"),
        (("ok", "red"), fix_sha, "unmeasured", "missing group tests"),
        (("ok", "skip"), fix_sha, "unmeasured", "did not run"),
        (("slow",), fix_sha, "unmeasured", "budget"),
        ((), fix_sha, "unmeasured", "empty test group")):
    v, said, _ = OW.rerun_at_main([U_ + "selftest_%s.py" % n for n in names], 1, root=wc, fix=fix)
    check("held rerun at main: %s (%s)" % (expected, why), v == expected and why in said, (v, said))
fg = Fake({"src/x/selftest_deleted.py": "gone"})
outg = OW.red_groups({"detail_read": True, "groups": [grp("gone", "src/x/selftest_deleted.py")]}, "2026-11-12T11:00:00Z",
                     state={}, rerun=fg)
check("a group whose tests origin/main deleted files nothing, and is counted", "testing.red_gone" not in outg
      and outg.get("testing.nightly_reds_rerun_green", {}).get("v") == 1, outg)
other = TMP / "other"
sh("git", "clone", "-q", str(org), str(other))
(other / "f.txt").write_text("x")
for a in (("add", "f.txt"), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "y"), ("push", "-q", "origin", "main")):
    sh("git", *a, cwd=other)
v, said, sha = OW.rerun_at_main([U_ + "selftest_ok.py"], 20, root=wc)
_main = subprocess.run(["git", "-C", str(other), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
check("rerun_at_main: a checkout behind origin/main is fast-forwarded to it, then reruns there",
      v == "green" and sha == _main, (v, said, sha, _main))
(wc / "local.txt").write_text("x")
for a in (("add", "local.txt"), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "z")):
    sh("git", *a, cwd=wc)
(other / "f2.txt").write_text("x")
for a in (("add", "f2.txt"), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "w"), ("push", "-q", "origin", "main")):
    sh("git", *a, cwd=other)
v, said, _ = OW.rerun_at_main([U_ + "selftest_ok.py"], 20, root=wc)
check("rerun_at_main: a checkout that cannot reach origin/main (diverged) does not rerun: unmeasured, files as before",
      v == "unmeasured" and "git" in said, (v, said))

# ---- the proof clone: reruns run in a clone no other program commits in (2026-12-11 testing.red_wiaezy: the dispatch
# clone took a ledger commit every 2-4 min, so a 6-min proof always read "checkout moved")
seedc = TMP / "seed"
sh("git", "clone", "-q", str(org), str(seedc))
proof = TMP / "proof"
with patch.dict(os.environ, {"RM_OPS_PROOF_ROOT": str(proof), "RM_OPS_RERUN_ROOT": str(seedc)}):
    check("proof root: not the dispatch clone the ledger is read from", OW.proof_root() != OW.rerun_root()
          and OW.proof_root() == proof, (OW.proof_root(), OW.rerun_root()))
    seed_head = OW._git(seedc, "rev-parse", "HEAD")
    v, said, sha = OW.rerun_at_main([U_ + "selftest_ok.py"], 20)
    _org_main = subprocess.run(["git", "--git-dir", str(org), "rev-parse", "main"], capture_output=True, text=True).stdout.strip()
    check("proof root: an absent proof clone is made from the dispatch clone, tracks its origin, and reruns there",
          (proof / ".git").is_dir() and v == "green" and sha == _org_main
          and OW._git(proof, "remote", "get-url", "origin") == OW._git(seedc, "remote", "get-url", "origin"),
          (v, said, sha, _org_main))
    check("proof root: the dispatch clone is not moved by a rerun", OW._git(seedc, "rev-parse", "HEAD") == seed_head)
    # 2026-12-25 10:18 PM: a pull killed at its limit left origin/main's files in the tree with HEAD two days behind, and every
    # rerun until 2026-12-27 was unmeasured, so four fixed reds stayed open
    (other / "f3.txt").write_text("new")
    (other / "f.txt").write_text("changed")
    # The verdict must come from the new runner even if a stale checkout reports the new SHA.
    recovery_result = "recovered at origin/main"
    runner = U_ + "run_selftests.py"
    (other / runner).write_text(STUB.replace("(green = FAIL 0 and CRASH 0)", recovery_result))
    for a in (("add", "f3.txt", "f.txt", runner), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "v"), ("push", "-q", "origin", "main")):
        sh("git", *a, cwd=other)
    (proof / "f3.txt").write_text("new")
    (proof / "f.txt").write_text("changed")
    (proof / "src" / "left_over.py").write_text("x = 1\n")
    v, said, sha = OW.rerun_at_main([U_ + "selftest_ok.py"], 20)
    check("proof root: the half-written tree of a killed pull is set back, then brought to origin/main, and the rerun counts",
          v == "green" and recovery_result in said and sha == OW._git(other, "rev-parse", "HEAD")
          and not (proof / "src" / "left_over.py").exists(), (v, said, sha))

print("RESULT: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
