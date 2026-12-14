#!/usr/bin/env python3
"""selftest_weekly_reds.py -- acceptance test for RIMMANDRAKE_ROUTE_WEEKLY_REMAINDER_REDS_TO_BUILD_COP.

Checks all three acceptance clauses:
  1. A planted RED in the weekly remainder pass (Transient/selftests_weekly.{log,last}) becomes a build-cop group
     (testing.red_<x>) with an item and a deadline, respects MAX_WEEKLY_AGE_H without blinding the nightly,
     honours known-red parking, newer nightly PASS superseding, deleted tests, unread .last hold, RerunGate
     persistence across nightly transitions (no false overdue or false reopen), and red_dispatch.night_details.
  2. rm-selftests-weekly.service runs via nightly_scope.py run --remainder on the clean origin/main clone.
  3. rm-selftests-weekly.service logs the runner's exit code to Transient/selftests_weekly.log and exits 0 itself.
"""
import atexit
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
FIXTURE_ROOT = HERE.parent / "rimflow/fixtures/settings"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))

TMP = Path(tempfile.mkdtemp(prefix="selftest_weekly_reds_"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
(TMP / "ops").mkdir()
os.environ["RM_STREAMS_BENCH"] = str(TMP)
os.environ["RM_KNOWN_REDS"] = str(TMP / "known.json")
os.environ["RM_NIGHTLY_HELD"] = "0"
os.environ.pop("METRONOME_DEADLINE", None)
os.environ.pop("RM_OPS_WATCH_RULES", None)
(TMP / "Transient").mkdir()

import known_reds as K  # noqa: E402
import nightly_scope as NS  # noqa: E402
import ops_watch as OW  # noqa: E402
import red_dispatch as RD  # noqa: E402
import testing_policy as TP  # noqa: E402

K.new_items_per_pass = lambda: 8
REAL_PARAM = TP.param
PINNED_POLICY = {"selftest.known_red_after_nights": 3, "selftest.red_fix_deadline_h": 72}
TP.param = lambda name, policy=None, path=None: (
    PINNED_POLICY[name] if name in PINNED_POLICY and policy is None and path is None else REAL_PARAM(name, policy, path)
)

FAILS = []
A, B, C = "src/x/selftest_a.py", "src/x/selftest_b.py", "src/x/selftest_c.py"
OPEN = {"OPEN_ITEM"}


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def night_sec(at, fails=(), crashes=(), result=True):
    s = "\n=== %s nightly\n" % at
    if crashes:
        s += "CRASH (%d/9) — reached no verdict: %s\n" % (len(crashes), ", ".join("%s [uncaught X (rc 1), died]" % c for c in crashes))
    if fails:
        s += "FAIL (%d/9): %s\n" % (len(fails), ", ".join(fails))
    return s + ("RESULT: %s (green = FAIL 0 and CRASH 0)\nexit %d\n" % (("RED", 1) if (fails or crashes) else ("GREEN", 0)) if result else "")


def weekly_sec(at, fails=(), crashes=(), result=True):
    s = "\n=== %s weekly remainder\n" % at
    if crashes:
        s += "CRASH (%d/9) — reached no verdict: %s\n" % (len(crashes), ", ".join("%s [uncaught X (rc 1), died]" % c for c in crashes))
    if fails:
        s += "FAIL (%d/9): %s\n" % (len(fails), ", ".join(fails))
    return s + ("RESULT: %s (green = FAIL 0 and CRASH 0)\nexit %d\n" % (("RED", 1) if (fails or crashes) else ("GREEN", 0)) if result else "")


def write_nightly(log_text, at, rows, result=True, mtime=None):
    K.log_path().write_text(log_text, encoding="utf-8")
    s = "[1/9] PASS          0.1s  src/x/selftest_ok.py\n"
    for t, status, lines in rows:
        s += "%-5s        1.0s  %s\n" % (status, t) + "".join("             %s\n" % ln for ln in lines)
    s += "PASS          0.1s  src/x/selftest_ok.py\n" + ("RESULT: %s (green = FAIL 0 and CRASH 0)\n" % ("RED" if any(st in ("FAIL", "CRASH") for _, st, _ in rows) else "GREEN") if result else "")
    K.last_path().write_text(s, encoding="utf-8")
    t = K.epoch(at) + 60 if mtime is None else mtime
    os.utime(K.last_path(), (t, t))


def write_weekly(log_text, at, rows, result=True, mtime=None):
    (TMP / "Transient" / "selftests_weekly.log").write_text(log_text, encoding="utf-8")
    s = "[1/9] PASS          0.1s  src/x/selftest_ok.py\n"
    for t, status, lines in rows:
        s += "%-5s        1.0s  %s\n" % (status, t) + "".join("             %s\n" % ln for ln in lines)
    s += "PASS          0.1s  src/x/selftest_ok.py\n" + ("RESULT: %s (green = FAIL 0 and CRASH 0)\n" % ("RED" if any(st in ("FAIL", "CRASH") for _, st, _ in rows) else "GREEN") if result else "")
    p = TMP / "Transient" / "selftests_weekly.last"
    p.write_text(s, encoding="utf-8")
    t = K.epoch(at) + 60 if mtime is None else mtime
    os.utime(p, (t, t))


def entry(test, item="OPEN_ITEM", added="2026-11-01T00:00:00Z", expires="2026-11-15T00:00:00Z"):
    return {"test": test, "item": item, "added": added, "expires": expires, "why": "w"}


RULES = OW.load_rules(FIXTURE_ROOT / "Utils/ops_watch_rules.json")
CLOG = TMP / "conductor_log.md"
for _t in RULES["targets"]:
    if _t.get("conductor_log"):
        _t["conductor_log"] = str(CLOG)
calls = []


def filer(todo, conf):
    calls.extend(todo)
    return {a["name"]: None for a in todo}


def filed():
    return [a for a in calls if not a.get("note_only")]


W_SUN = "2026-11-01T13:00:00Z"
W_NIGHT_SUN = "2026-11-01T11:00:00Z"
W_NOW = K.epoch("2026-11-01T14:00:00Z")
W_ERR = ["rc 1", "FAIL PitLabel canal in RM_LiquidLogistics.xml"]
W_ERR2 = ["rc 1", "FAIL narrow_exercises check exited non-zero"]

# ---- 1. Planted weekly remainder RED routes to build cop (testing.red_<x>) and files an item with a deadline
K.save([])
write_nightly(night_sec(W_NIGHT_SUN, []), W_NIGHT_SUN, [])
write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR), (C, "FAIL", W_ERR)])
_saved_rr = OW.RERUN_REDS
OW.RERUN_REDS = lambda tests, timeout, **kw: ("red", "RESULT: RED", "a" * 40)
try:
    pts = OW.nightly_news(W_NOW, {"open_ids": OPEN})
    groups = {k: p for k, p in pts.items() if k.startswith("testing.red_")}
    check("1a: a planted weekly remainder RED yields a testing.red_<x> group beside a green nightly",
          len(groups) == 1 and pts["testing.nightly_unparked_reds"]["v"] == 2
          and next(iter(groups.values()))["v"] == 2
          and next(iter(groups.values()))["x"].get("tests") == [B, C]
          and next(iter(groups.values()))["x"].get("night") == W_SUN,
          (pts.get("testing.nightly_unparked_reds"), groups))
    calls.clear()
    OW.run_alarms(pts, RULES, W_NOW, set(OPEN), filer, OPEN)
    f = filed()
    check("1b: the weekly group files one build-cop item with its cause, tests and 72h deadline",
          len(f) == 1 and f[0]["name"].startswith("SELFTEST_FIX_B_")
          and "PitLabel canal" in f[0]["title"] and "due 2026-11-04" in f[0]["title"]
          and "selftest_b.py" in f[0]["title"] and "selftest_c.py" in f[0]["title"]
          and B in f[0].get("spec", "") and C in f[0].get("spec", ""), f)

    # Known-red parking silences a weekly red and does not mark it cured while still red
    K.save([entry(B)])
    v = K.measure(OPEN, W_NOW, with_cop=True)
    check("1c: a known-red entry parks a weekly red and does not report it cured",
          v["listed"] == [B] and v["unlisted"] == [C] and B not in v["cured"], v)
    K.save([])

    # Unread selftests_weekly.last holds all groups via detail_read=False
    write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR)], result=False)
    unread = OW.nightly_news(W_NOW, {"open_ids": OPEN})
    check("1d: an unread selftests_weekly.last emits no testing.red_* groups (absent holds) while unparked count stands",
          not any(k.startswith("testing.red_") for k in unread) and unread["testing.nightly_unparked_reds"]["v"] == 2, unread)

    # Newer nightly PASS supersedes that test's older weekly red; an untested weekly red still stands
    write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR), (C, "FAIL", W_ERR2)])
    W_NIGHT_MON = "2026-11-02T11:00:00Z"
    W_NOW_MON = K.epoch("2026-11-02T14:00:00Z")
    (TMP / "ops" / "alarms.json").unlink(missing_ok=True)
    OW.rerun_path().unlink(missing_ok=True)
    write_nightly(night_sec(W_NIGHT_SUN, []) + night_sec(W_NIGHT_MON, []), W_NIGHT_MON, [(B, "PASS", [])])
    mon = OW.nightly_news(W_NOW_MON, {"open_ids": OPEN})
    mon_groups = {k: p for k, p in mon.items() if k.startswith("testing.red_")}
    check("1e: a newer nightly PASS cures that test's older weekly red while an untested weekly red stands",
          mon["testing.nightly_unparked_reds"]["v"] == 1 and len(mon_groups) == 1
          and next(iter(mon_groups.values()))["x"].get("tests") == [C]
          and next(iter(mon_groups.values()))["x"].get("night") == W_SUN,
          (mon.get("testing.nightly_unparked_reds"), mon_groups))
    # stale_for_close compares against the weekly pass timestamp (W_SUN), not Monday's nightly (W_NIGHT_MON)
    check("1e2: stale_for_close treats a Monday close as newer than Sunday's weekly red even after Monday's nightly",
          OW.stale_for_close(next(iter(mon_groups.values())), [K.epoch("2026-11-02T10:00:00Z")]),
          next(iter(mon_groups.values())))

    write_nightly(night_sec(W_NIGHT_MON, []), W_NIGHT_MON,
                  [(B, "PASS", []), (C, "UNMEASURED", ["nightly deadline ended the check"])])
    deferred = K.measure(OPEN, W_NOW_MON, with_cop=True)
    deferred_groups = deferred["cop"]["groups"]
    check("1e3: a newer nightly UNMEASURED preserves the active weekly red's failure signature",
          len(deferred_groups) == 1 and deferred_groups[0]["tests"] == [C]
          and deferred_groups[0]["sig"] == W_ERR2[1] and deferred_groups[0]["seen_at"] == W_SUN,
          deferred_groups)

    # Age rule: day +5 (<= MAX_WEEKLY_AGE_H) still routes and goes overdue; day +9 (> MAX_WEEKLY_AGE_H) ages out without blinding nightly
    W_NIGHT_D5 = "2026-11-06T11:00:00Z"
    W_NOW_D5 = K.epoch("2026-11-06T14:00:00Z")
    write_nightly(night_sec(W_NIGHT_D5, []), W_NIGHT_D5, [(B, "PASS", [])])
    d5 = OW.nightly_news(W_NOW_D5, {"open_ids": OPEN})
    check("1f: within MAX_WEEKLY_AGE_H (day +5), an unfixed weekly red routes and reads overdue past its deadline",
          d5["testing.nightly_unparked_reds"]["v"] == 1 and d5["testing.nightly_reds_overdue"]["v"] == 1
          and any(k.startswith("testing.red_") and p["v"] == 1 for k, p in d5.items()), d5)

    W_NIGHT_D9 = "2026-11-10T11:00:00Z"
    W_NOW_D9 = K.epoch("2026-11-10T14:00:00Z")
    write_nightly(night_sec(W_NIGHT_D9, []), W_NIGHT_D9, [])
    d9 = OW.nightly_news(W_NOW_D9, {"open_ids": OPEN})
    check("1g: past MAX_WEEKLY_AGE_H (day +9), stale weekly reds age out without making the nightly UNMEASURED",
          d9["testing.nightly_news"]["m"] == "MEASURED" and d9["testing.nightly_unparked_reds"]["v"] == 0
          and d9["testing.nightly_reds_overdue"]["v"] == 0
          and not any(k.startswith("testing.red_") and p["v"] > 0 for k, p in d9.items()), d9)

    # RIMMANDRAKE_FIX_NIGHTLY_SWEEP_RESURRECTS_PASSED_WEEKLY_REDS: tonight's sweep rewrites .last while the newest
    # COMPLETE night is still last night, so which weekly reds that night passed cannot be read: blind, never red again
    write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR), (C, "FAIL", W_ERR2)])
    sweeping = night_sec(W_NIGHT_SUN, []) + night_sec(W_NIGHT_MON, []) + night_sec("2026-11-03T11:00:00Z", [], result=False)
    write_nightly(sweeping, "2026-11-03T11:00:00Z", [], result=False)
    mid = OW.nightly_news(K.epoch("2026-11-03T11:05:00Z"), {"open_ids": OPEN})
    check("1l: while a sweep is rewriting the nightly .last, weekly reds read UNMEASURED, never back as overdue",
          all(mid[k]["m"] == "UNMEASURED" for k in ("testing.nightly_unparked_reds", "testing.nightly_reds_overdue"))
          and not any(k.startswith("testing.red_") for k in mid), mid)
    # with no weekly red left to judge, a running sweep blinds nothing
    write_weekly(weekly_sec(W_SUN, []), W_SUN, [])
    calm = OW.nightly_news(K.epoch("2026-11-03T11:05:00Z"), {"open_ids": OPEN})
    check("1m: a running sweep with no weekly red blinds nothing",
          calm["testing.nightly_reds_overdue"]["m"] == "MEASURED" and calm["testing.nightly_reds_overdue"]["v"] == 0, calm)

    # Deleted test in weekly pass is cured (no group, no overdue)
    (TMP / "src/RimMandrake/Utils").mkdir(parents=True, exist_ok=True)
    (TMP / "src/RimMandrake/Utils/known_reds.py").write_text("", encoding="utf-8")
    (TMP / "src/x").mkdir(parents=True, exist_ok=True)
    (TMP / C).write_text("", encoding="utf-8")
    write_nightly(night_sec(W_NIGHT_SUN, []), W_NIGHT_SUN, [])
    write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR), (C, "FAIL", W_ERR2)])
    vd = K.measure(OPEN, W_NOW, with_cop=True)
    check("1h: a deleted test in the weekly pass is no red and owes no build-cop group",
          vd["deleted"] == [B] and vd["reds"] == [C]
          and all(B not in g["tests"] for g in vd["cop"]["groups"]), vd)
    (TMP / "src/RimMandrake/Utils/known_reds.py").unlink()

    # RerunGate persists weekly green proof across nightlies, suppresses false overdue, and invalidates on next Sunday
    (TMP / "ops" / "alarms.json").unlink(missing_ok=True)
    OW.rerun_path().unlink(missing_ok=True)
    write_nightly(night_sec(W_NIGHT_SUN, []), W_NIGHT_SUN, [])
    write_weekly(weekly_sec(W_SUN, [C]), W_SUN, [(C, "FAIL", W_ERR2)])
    rr_calls = []

    def fake_green(tests, timeout, **kw):
        rr_calls.append((tuple(tests), kw))
        return "green", "RESULT: GREEN", "1" * 40

    OW.RERUN_REDS = fake_green
    p_sun = OW.nightly_news(W_NOW, {"open_ids": OPEN})
    write_nightly(night_sec(W_NIGHT_D5, []), W_NIGHT_D5, [])
    p_d5 = OW.nightly_news(W_NOW_D5, {"open_ids": OPEN})
    check("1i: a weekly red proven green at origin/main stays suppressed and non-overdue across the week's nightlies",
          len(rr_calls) == 1 and not any(k.startswith("testing.red_") for k in p_sun)
          and not any(k.startswith("testing.red_") for k in p_d5)
          and p_d5["testing.nightly_reds_overdue"]["v"] == 0, (rr_calls, p_d5))

    W_SUN2 = "2026-11-08T13:00:00Z"
    W_NIGHT_SUN2 = "2026-11-08T11:00:00Z"
    W_NOW_SUN2 = K.epoch("2026-11-08T14:00:00Z")
    write_nightly(night_sec(W_NIGHT_SUN2, []), W_NIGHT_SUN2, [])
    write_weekly(weekly_sec(W_SUN, [C]) + weekly_sec(W_SUN2, [C]), W_SUN2, [(C, "FAIL", W_ERR2)])
    OW.nightly_news(W_NOW_SUN2, {"open_ids": OPEN})
    check("1j: a newer weekly pass invalidates the previous week's cached rerun", len(rr_calls) == 2, rr_calls)

    # red_dispatch.night_details merges weekly detail lines behind nightly (newer mtime wins per test)
    write_nightly(night_sec(W_NIGHT_MON, []), W_NIGHT_MON, [(B, "PASS", [])], mtime=K.epoch(W_NIGHT_MON) + 60)
    write_weekly(weekly_sec(W_SUN, [B, C]), W_SUN, [(B, "FAIL", W_ERR), (C, "FAIL", W_ERR2)], mtime=K.epoch(W_SUN) + 60)
    rd_det = RD.night_details()
    check("1k: red_dispatch.night_details merges weekly error lines and lets newer nightly PASS win",
          rd_det is not None and (rd_det.get(B) or ("?",))[0] == "PASS"
          and (rd_det.get(C) or ("?",))[0] == "FAIL"
          and any("narrow_exercises" in ln for ln in (rd_det.get(C) or ("", []))[1]), rd_det)
finally:
    OW.RERUN_REDS = _saved_rr

# ---- 2 & 3. Weekly unit runs on the clean origin/main clone via nightly_scope.py run --remainder and exits 0
unit_text = (HERE / "systemd" / "rm-selftests-weekly.service").read_text(encoding="utf-8")

origin = TMP / "origin"
origin.mkdir()
G = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
subprocess.run(G + ["init", "-q", "-b", "main", str(origin)], check=True)
(origin / "f.txt").write_text("ok\n", encoding="utf-8")
subprocess.run(G + ["-C", str(origin), "add", "f.txt"], check=True)
subprocess.run(G + ["-C", str(origin), "commit", "-q", "-m", "init"], check=True)
clean_clone = TMP / "nightly_clone"
seen = {}


def capture_runner(argv, **kwargs):
    seen.update(argv=argv, **kwargs)
    return subprocess.CompletedProcess(argv, 0)


run_with_fixture = partial(NS.run, str(TMP), clone=str(clean_clone), origin=str(origin), runner=capture_runner)
with mock.patch.object(NS, "run", run_with_fixture):
    rc = NS.main(["run", "--remainder"])
check("2b: nightly_scope.py run --remainder runs run_selftests --nightly --remainder inside the clean clone",
      rc == 0 and seen.get("cwd") == str(clean_clone)
      and seen.get("argv", [])[1:] == [str(clean_clone / "src/RimMandrake/Utils/run_selftests.py"), "--nightly", "--remainder"],
      (rc, seen))

exec_start = next(line.split("=", 1)[1] for line in unit_text.splitlines() if line.startswith("ExecStart="))
command = shlex.split(exec_start.replace("%%", "%"))
work = TMP / "unit_work"
work.mkdir()
stub_py = work / "python3"
stub_py.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" > runner_args\necho 'RESULT: RED'\nexit 1\n",
                   encoding="utf-8")
stub_py.chmod(0o755)
# The unit refreshes the nightly clone ($RM_NIGHTLY_CLONE) and runs that clone's nightly_scope.py. A stub git stands
# in, so this test never fetches into or checks out the real nightly clone (the danger: the first form of the unit
# named /home/mandrake/rm/nightly outright, and this test ran `git checkout -f -B main` on the real clone).
stub_git = work / "git"
stub_git.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> git_args\nexit ${STUB_GIT_RC:-0}\n", encoding="utf-8")
stub_git.chmod(0o755)
fake_clone = TMP / "unit_nightly_clone"
unit_env = dict(os.environ, PATH=str(work) + os.pathsep + os.environ["PATH"], RM_NIGHTLY_CLONE=str(fake_clone))
res = subprocess.run(command, cwd=str(work), env=unit_env, capture_output=True, text=True)
runner_args_path = work / "runner_args"
runner_args = runner_args_path.read_text(encoding="utf-8").splitlines() if runner_args_path.exists() else []
git_args = (work / "git_args").read_text(encoding="utf-8") if (work / "git_args").exists() else ""
check("2a: rm-selftests-weekly.service refreshes the nightly clone and invokes its nightly_scope.py run --remainder",
      runner_args[-3:] == [str(fake_clone / "src/RimMandrake/Utils/nightly_scope.py"), "run", "--remainder"]
      and git_args.count(str(fake_clone)) == 2 and "/home/mandrake/rm/nightly" not in git_args, (runner_args, git_args))
res2 = subprocess.run(command, cwd=str(work), env=dict(unit_env, STUB_GIT_RC="1"), capture_output=True, text=True)
runner_args2 = runner_args_path.read_text(encoding="utf-8").splitlines()
check("2c: a nightly clone that cannot be refreshed is said in the log, and the seat clone's nightly_scope.py runs",
      runner_args2[-3:] == ["src/RimMandrake/Utils/nightly_scope.py", "run", "--remainder"]
      and "could not be refreshed" in (work / "Transient" / "selftests_weekly.log").read_text(encoding="utf-8"),
      runner_args2)
wlog = (work / "Transient" / "selftests_weekly.log").read_text(encoding="utf-8")
check("3: rm-selftests-weekly.service logs the runner's exit 1 and exits 0 like the nightly",
      "exit 1" in wlog and res.returncode == 0, (res.returncode, wlog))

print("weekly_reds: " + ("FAIL %d" % len(FAILS) if FAILS else "ok"))
sys.exit(1 if FAILS else 0)
