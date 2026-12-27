#!/usr/bin/env python3
"""selftest_own_cgroup.py: the promises of design/specs/2026-11-24-tick-children-own-cgroup/boundary.md, one test of each
promise's name, and the outcome check's parser. The service tests run real transient user services for a few seconds.
OWN_CGROUP_BASE_DIR=<dir holding a parent's modules> runs the caller tests on that copy (watch it fail)."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "acceptance"))
sys.path.insert(0, HERE)
import own_cgroup as OC           # noqa: E402
import tick_peak_accept as TPA    # noqa: E402

TMP = tempfile.mkdtemp(prefix="own_cgroup_")
FAILS, SEEN = [], []


def ok(name, cond, why=""):
    SEEN.append(name)
    print("%s  %s%s" % ("ok   " if cond else "FAIL ", name, "" if cond else ": %s" % (why,)))
    if not cond:
        FAILS.append(name)


CHILD = r'''
import os, sys
sys.path.insert(0, %r)
import own_cgroup as OC
me = open("/proc/self/cgroup").read().strip()
r = OC.run(["sh", "-c", "cat /proc/self/cgroup; pwd; echo $OC_PROBE ${1#}; echo to-stderr >&2; exit 7", "sh", "a $OC_PROBE $$ b"], cwd="/usr", text=True,
           capture_output=True, env=dict(os.environ, OC_PROBE="kept"))
open(sys.argv[1], "w").write(repr({"me": me, "rc": r.returncode, "out": r.stdout, "err": r.stderr}))
''' % HERE
DIES = r'''
import os, sys
sys.path.insert(0, %r)
import own_cgroup as OC
OC.run(["sh", "-c", "echo $$ > " + sys.argv[1] + "; exec sleep 300"])
''' % HERE


def service(name, code, *args, wait=True):
    path = os.path.join(TMP, name + ".py")      # a file: systemd-run would expand a $ in a service's own arguments
    with open(path, "w", encoding="utf-8") as f:
        f.write(code)
    return subprocess.run(["systemd-run", "--user", "--quiet", "--collect"] + (["--wait"] if wait else ["-p", "Type=exec"]) + [
        "--unit", name, sys.executable, path] + list(args), capture_output=True, text=True, timeout=120,
        stdin=subprocess.DEVNULL)


def t_child_leaves_the_service_cgroup():
    out = os.path.join(TMP, "r")
    r = service("selftest-own-cgroup-%d.service" % os.getpid(), CHILD, out)
    got = eval(open(out).read()) if os.path.exists(out) else {}
    lines = (got.get("out") or "").splitlines()
    ok("child-leaves-the-service-cgroup: the command is in a scope of its own, not the service's",
       len(lines) == 3 and lines[0].endswith(".scope") and lines[0] != got["me"] and got["me"].endswith(".service"),
       (r.stderr, got))
    ok("child-leaves-the-service-cgroup: exit code, output, cwd and environment come back",
       got.get("rc") == 7 and lines[1:] == ["/usr", "kept a $OC_PROBE $$ b"] and got.get("err") == "to-stderr\n", got)


def alive(pid):
    try:
        return open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def t_child_dies_with_its_service():
    pidf, unit = os.path.join(TMP, "pid"), "selftest-own-cgroup-dies-%d.service" % os.getpid()
    service(unit, DIES, pidf, wait=False)
    end = time.time() + 60      # a hang guard: the start is immediate on an idle machine
    while time.time() < end and not (os.path.exists(pidf) and open(pidf).read().strip()):
        time.sleep(.1)
    pid = int(open(pidf).read()) if os.path.exists(pidf) else 0
    was = bool(pid) and alive(pid)
    where = open("/proc/%d/cgroup" % pid).read() if was else ""
    subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, timeout=120)
    end = time.time() + 60
    while time.time() < end and pid and alive(pid):
        time.sleep(.1)
    ok("child-dies-with-its-service: a stopped service takes the scope with it",
       was and ".scope" in where and not alive(pid), (pid, was, where))


class Fake:
    def __init__(self, *results):
        self.calls, self.results = [], list(results)

    def __call__(self, argv, **kw):
        self.calls.append(list(argv))
        rc, err = self.results.pop(0)
        result = subprocess.CompletedProcess(argv, rc, "", err)
        if kw.get("check"):
            result.check_returncode()
        return result


def with_fake(service_name, fake, argv=("true",), which="/usr/bin/systemd-run", check=False):
    keep = OC.my_service, OC.subprocess.run, OC.shutil.which
    OC.my_service, OC.subprocess.run, OC.shutil.which = (lambda: service_name), fake, (lambda n: which)
    try:
        return OC.run(list(argv), capture_output=True, text=True, check=check)
    finally:
        OC.my_service, OC.subprocess.run, OC.shutil.which = keep


def t_outside_a_service_runs_plain():
    for nm, svc, which in (("no service", None, "/usr/bin/systemd-run"), ("no systemd-run", "x.service", None)):
        f = Fake((3, ""))
        r = with_fake(svc, f, which=which)
        ok("outside-a-service-runs-plain: %s" % nm, f.calls == [["true"]] and r.returncode == 3, f.calls)
    for nm, text, want in (("a service", "0::/user.slice/user@1000.service/app.slice/a.service", "a.service"),
                           ("a scope", "0::/user.slice/user@1000.service/app.slice/a.scope", None),
                           ("the manager itself", "0::/user.slice/user-1000.slice/user@1000.service", None),
                           ("an empty file", "", None)):
        p = os.path.join(TMP, "cg")
        open(p, "w").write(text)
        ok("outside-a-service-runs-plain: my_service reads %s" % nm, OC.my_service(p) == want, OC.my_service(p))
    try:
        got = OC.my_service(os.path.join(TMP, "none"))
    except OSError:
        got = "raised"
    ok("outside-a-service-runs-plain: an unreadable cgroup file raises, it is not 'no service'", got == "raised", got)


def t_scope_refused_runs_plain():
    f = Fake((1, "Failed to start transient scope unit: Connection refused\n"), (0, ""))
    r = with_fake("x.service", f)
    ok("scope-refused-runs-plain: the command still runs once, in place",
       len(f.calls) == 2 and f.calls[0][0] == "systemd-run" and f.calls[1] == ["true"] and r.returncode == 0, f.calls)
    f = Fake((1, "error: cannot lock ref\n"))
    r = with_fake("x.service", f)
    ok("scope-refused-runs-plain: a command that failed is not run twice", len(f.calls) == 1 and r.returncode == 1, f.calls)

    f = Fake((1, "Failed to start transient scope unit: Connection refused\n"), (0, ""))
    try:
        r = with_fake("x.service", f, check=True)
        passed = r.returncode == 0 and len(f.calls) == 2 and f.calls[1] == ["true"]
    except subprocess.CalledProcessError:
        passed = False
    ok("scope-refused-runs-plain: check=True still allows the fallback", passed, f.calls)
    f = Fake((7, "child failed"))
    try:
        with_fake("x.service", f, check=True)
    except subprocess.CalledProcessError as e:
        ok("scope-refused-runs-plain: check=True raises for a failed child",
           e.returncode == 7 and e.stderr == "child failed" and len(f.calls) == 1, f.calls)
    else:
        ok("scope-refused-runs-plain: check=True raises for a failed child", False, f.calls)


def t_clone_and_landing_children_use_it():
    base = os.environ.get("OWN_CGROUP_BASE_DIR")
    if base:
        sys.path.insert(0, base)
    os.environ["RM_DETACHED_POOL"] = os.path.join(TMP, "pool")
    import detached_helper as DH
    import maturation_dispatch as MD
    dest = os.path.join(TMP, "pool", "clones", "IT.det")
    os.makedirs(os.path.join(dest, ".git"))
    open(os.path.join(dest, "sync"), "w").close()
    seen = []
    keep = OC.run
    OC.run = lambda argv, **kw: seen.append(list(argv)) or subprocess.CompletedProcess(argv, 0, "", "")
    try:
        try:
            DH.take_clone("IT")
        except Exception as e:  # noqa: BLE001  the parent runs the real ./sync of an empty file
            print("      take_clone: %s" % str(e)[:100])
        ok("clone-and-landing-children-use-it: a reused clone's ./sync", seen == [["./sync"]], seen)
        del seen[:]
        try:
            DH.take_clone("NEW") if not base else None      # the parent would make a real clone
        except RuntimeError:        # the stand-in made no clone
            pass
        ok("clone-and-landing-children-use-it: a new clone's scratch_clone.py",
           len(seen) == 1 and any("scratch_clone.py" in a for a in seen[0]), seen)
        del seen[:]
        root = os.path.join(TMP, "root")
        subprocess.run(["git", "init", "-q", root], check=True)
        if not base:
            MD.land_spend(root, ["a.md"])
        ok("clone-and-landing-children-use-it: land_spend's land.sh",
           len(seen) == 1 and seen[0][0].endswith("land.sh") and seen[0][-1] == "a.md", seen)
        del seen[:]
        said = MD.seat_sync(root)       # each applying tick's clone sync: 240-314 MB private (Archmagi, 2026-11-29)
        ok("clone-and-landing-children-use-it: the tick's seat_sync.py",
           len(seen) == 1 and any(a.endswith("seat_sync.py") for a in seen[0]) and seen[0][-2:] == ["--repo", root],
           (seen, said))
        del seen[:]
        mine = []
        DH.take_clone("IT", runner=lambda argv, **kw: mine.append(list(argv)) or subprocess.CompletedProcess(argv, 0, "", ""))
        ok("clone-and-landing-children-use-it: a test's own runner is used as given", mine[:1] == [["./sync"]] and not seen,
           (mine, seen))
    finally:
        OC.run = keep


def t_history_reads_and_the_filing_use_it():
    base = os.environ.get("OWN_CGROUP_BASE_DIR")
    if base:
        sys.path.insert(0, base)
    import importlib.util
    import build_match as BM
    import maturation as M
    import maturation_rescue as MR
    ing_py = os.path.join(base or HERE, "ingest.py") if base else os.path.join(HERE, "..", "Utils", "testq", "ingest.py")
    sys.path.insert(0, os.path.join(HERE, "..", "Utils", "testq"))
    spec = importlib.util.spec_from_file_location("own_cgroup_ingest", ing_py)
    ing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ing)
    root = os.path.join(TMP, "hist")
    os.makedirs(os.path.join(root, "src", "RimMandrake", "M"))
    subprocess.run(["git", "init", "-q", "-b", "main", root], check=True)
    DAY, T0 = 86400, 1790000000
    stream, marks = [], os.path.join(TMP, "hist.marks")

    def commit(n, t):
        """Queues commit n of a.xml at committer and author time t; the history is written by one git fast-import."""
        body, msg, k = "<a>%d</a>\n" % n, str(n), len(stream) + 1
        stream.append("commit refs/heads/main\nmark :%d\nauthor t <t@t> %d +0000\ncommitter t <t@t> %d +0000\n"
                      "data %d\n%s\n%sM 100644 inline src/RimMandrake/M/a.xml\ndata %d\n%s\n"
                      % (k, t, t, len(msg), msg, "from :%d\n" % (k - 1) if k > 1 else "", len(body), body))
        return k
    starts, real_run = [], subprocess.run
    subprocess.run = lambda *x, **k: starts.append(1) or real_run(*x, **k)
    try:
        for i in range(30):         # an old history: what the read must not walk
            commit(i, T0 - (60 - i) * DAY)
        at_line = commit(100, T0)
        a, skew, b = commit(101, T0 + 60), commit(102, T0 - 3600), commit(103, T0 + 120)      # skew: a clock an hour back
        late = commit(104, T0 + 999)
        subprocess.run(["git", "-C", root, "fast-import", "--quiet", "--export-marks=" + marks], input="".join(stream),
                       text=True, check=True)
        sha = dict(ln.split() for ln in open(marks).read().split("\n") if ln)
        at_line, a, skew, b, late = (sha[":%d" % k] for k in (at_line, a, skew, b, late))
    finally:
        subprocess.run = real_run
    ok("history-reads-and-the-filing-use-it: the 35-commit fixture is built in one git start, not 3 per commit "
       "(105 starts took 8-12 s of each ./publish run on the Work Desktop, 2026-12-16)", len(starts) == 1, len(starts))
    seen, keep = [], OC.run

    def spy(argv, **kw):
        r = subprocess.run(argv, **kw)
        seen.append((list(argv), r.stdout))
        return r
    OC.run = spy
    try:
        got = M._git_log(root, T0, T0 + 120, "src/RimMandrake/M/")
        ok("history-reads-and-the-filing-use-it: the window is the same as a whole walk's",
           got == [(c, ["src/RimMandrake/M/a.xml"]) for c in (a, b)], (got, at_line, skew, late))
        ok("history-reads-and-the-filing-use-it: _git_log goes through run", len(seen) == 1, seen)
        ok("history-reads-and-the-filing-use-it: git does not walk the old history",
           len(seen) == 1 and 2 <= seen[0][1].count("\0") <= 5, [x[1].count("\0") for x in seen])
        del seen[:]
        n = MR.read_nudges(root, "M", T0)
        ok("history-reads-and-the-filing-use-it: read_nudges goes through run", len(seen) == 1 and len(n) >= 1, (seen, n))
        del seen[:]
        s = BM.source_sha(root, "M")
        ok("history-reads-and-the-filing-use-it: source_sha goes through run", len(seen) == 1 and s and late.startswith(s), (seen, s))
        del seen[:]
        rc, out = ing.rimflow("--help")
        ok("history-reads-and-the-filing-use-it: the ledger write goes through run, and answers",
           len(seen) == 1 and rc == 0 and "usage" in out, (len(seen), rc, out[:80]))
        del seen[:]
        MR.read_nudges(root, "M", T0, runner=lambda *x, **k: subprocess.CompletedProcess(x, 0, "", ""))
        ok("history-reads-and-the-filing-use-it: a test's own runner is used as given", not seen, seen)
    finally:
        OC.run = keep


def t_check_children_use_it():
    """check-children-use-it (RIMMANDRAKE_SLIM_LIST_TICK_TWO_GIG_EVERY_RUN_SWAPS)."""
    base = os.environ.get("OWN_CGROUP_BASE_DIR")
    if base:
        sys.path.insert(0, base)
    import list_effect as LE
    import list_dispatch as LD
    seen = []
    keep = OC.run
    OC.run = lambda argv, **kw: seen.append(list(argv)) or subprocess.CompletedProcess(argv, 1, "said", "")
    try:
        v = LE.run("cmd:echo probe", TMP)
        ok("check-children-use-it: a cmd: check runs through run, and its exit is read as before",
           seen == [["bash", "-c", LE.own_ssh() + "echo probe"]] and v == ("fails", "said"), (seen, v))
        del seen[:]
        r = LD.time_script("a/b_accept.py", 60)
        ok("check-children-use-it: an adoption script that the tick times runs through run",
           seen == [["python3", "a/b_accept.py"]] and r.ok, (seen, r))
        del seen[:]
        st = {}
        LD.timed_accept("IT", "a/c_accept.py", 3, st, 60)
        ok("check-children-use-it: gather's timed_accept runs through run", seen == [["python3", "a/c_accept.py"]], seen)
        del seen[:]
        mine = []
        LD.time_script("a/b_accept.py", 60, runner=lambda argv, **kw: mine.append(list(argv)))
        ok("check-children-use-it: a test's own runner is used as given", mine == [["python3", "a/b_accept.py"]] and not seen,
           (mine, seen))
    finally:
        OC.run = keep


def t_launch_and_lint_children_use_it():
    """launch-and-lint-children-use-it (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). Archmagi, 3:00 AM PST
    2026-12-05: a launching tick at 1024 MB held its own 357 MB beside two children in its cgroup, `ledger_lint.py --rev`
    (333-382 MB, from ingest.lint_refusal) and `detached_helper.py launch` (382 MB, from launch_mod / launch_brief)."""
    base = os.environ.get("OWN_CGROUP_BASE_DIR")
    if base:
        sys.path.insert(0, base)
    import importlib.util
    import maturation as M
    import maturation_autonomy as AUT
    ing_py = os.path.join(base, "ingest.py") if base else os.path.join(HERE, "..", "Utils", "testq", "ingest.py")
    sys.path.insert(0, os.path.join(HERE, "..", "Utils", "testq"))
    spec = importlib.util.spec_from_file_location("own_cgroup_ingest_lint", ing_py)
    ing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ing)
    root = os.path.join(TMP, "launch")
    os.makedirs(os.path.join(root, "briefs"))
    stub = os.path.join(root, "detached_helper.py")     # old code runs it plainly: a red run launches nothing
    with open(stub, "w") as f:
        f.write("print('DETACHED rm-stub-1')\n")
    seen = []
    keep = OC.run, M.brief_text, AUT.card_brief, os.environ.get("MATURATION_BRIEF_DIR"), M.detached_helper_path

    def spy(argv, **kw):
        seen.append(list(argv))
        out = "ledger_lint: 0 findings over 1 commits\n" if any(a.endswith("ledger_lint.py") for a in argv) else \
            "DETACHED rm-detached-bench-own-cgroup-1\n"
        return subprocess.CompletedProcess(argv, 0, out, "")

    def fake_brief(root, mod, cap, bars=None):
        return ("# brief\n\nbody\n\n---\n\n%s\n\nselftest decisions\n" % M.SEAL_MARK,
                {"stage": "blind_challenge", "owed": "cycle", "cycle": 6})
    OC.run, M.brief_text, AUT.card_brief = spy, fake_brief, (lambda item, text, events_dir=None: text)
    M.detached_helper_path = lambda: stub
    os.environ["MATURATION_BRIEF_DIR"] = os.path.join(root, "briefs")
    try:
        got = ing.lint_refusal("HEAD")
        ok("launch-and-lint-children-use-it: ingest's ledger lint goes through run, and its verdict is read as before",
           got is None and len(seen) == 1 and seen[0][1].endswith("ledger_lint.py"), (got, seen))
        del seen[:]
        rc, text, unit = M.launch_mod(root, "FlowWorks", 5, "ITEM_OWN_CGROUP", twins=lambda *a: ([], None))
        ok("launch-and-lint-children-use-it: launch_mod's detached_helper launch goes through run",
           rc == 0 and unit == "rm-detached-bench-own-cgroup-1" and len(seen) == 1
           and seen[0][1].endswith("detached_helper.py") and seen[0][2] == "launch", (rc, text[:200], seen))
        del seen[:]
        rc, text, unit = AUT.launch_brief("ITEM_OWN_CGROUP", "# brief\n", "opus", 1000)
        ok("launch-and-lint-children-use-it: launch_brief's detached_helper launch goes through run",
           rc == 0 and unit == "rm-detached-bench-own-cgroup-1" and len(seen) == 1
           and seen[0][1].endswith("detached_helper.py"), (rc, text[:200], seen))
        del seen[:]
        mine = []

        def own(argv, **kw):
            mine.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "DETACHED rm-mine-1\n", "")
        M.launch_mod(root, "FlowWorks", 5, "ITEM_OWN_CGROUP", runner=own, twins=lambda *a: ([], None))
        AUT.launch_brief("ITEM_OWN_CGROUP", "# brief\n", "opus", 1000, runner=own)
        ok("launch-and-lint-children-use-it: a test's own runner is used as given", len(mine) == 2 and not seen,
           (mine, seen))
    finally:
        OC.run, M.brief_text, AUT.card_brief = keep[:3]
        M.detached_helper_path = keep[4]
        if keep[3] is None:
            os.environ.pop("MATURATION_BRIEF_DIR", None)
        else:
            os.environ["MATURATION_BRIEF_DIR"] = keep[3]


def tick_lines(peak, wall, launched=None, n=0):
    u, t = TPA.UNIT, "2026-11-24T04:%02d:%02d-08:00 A" % (n // 60, n % 60)
    out = ["%s systemd[1]: Starting %s - x..." % (t, u)]
    if launched:
        out.append("%s python3[2]: Pyrelands   launch  launched      moving: run %s" % (t, launched))
    return out + ["%s systemd[1]: %s: Consumed 1min 2.5s CPU time over %s wall clock time, %s memory peak, 12M memory swap "
                  "peak." % (t, u, wall, peak)]


def t_outcome_check():
    def v(ticks):
        return TPA.verdict(TPA.ticks("\n".join(sum((tick_lines(*t, n=i) for i, t in enumerate(ticks)), []))))[0]
    quiet = [("500M", "50.2s")] * 20
    det, cert = "rm-detached-bench-x-1", "rm-cert-rerun-x-1"
    good = [("600M", "1min 2s", det)] * 3
    ok("outcome check: three launching ticks under the line holds", v(good + quiet) == 0)
    ok("outcome check: one launching tick at 1G fails", v(good[:2] + [("1G", "50s", det)] + quiet) == 1)
    ok("outcome check: an older launching tick at 1G is past", v([("1G", "50s", det)] + good + quiet) == 0)
    ok("outcome check: a certificate rerun is no helper launch", v(good[:2] + [("600M", "50s", cert)] + quiet) == 2)
    ok("outcome check: a quiet tick at the limit fails", v(good + quiet[:-1] + [("1G", "50s")]) == 1)
    ok("outcome check: a slow median wall fails", v(good + [("500M", "2min 30.5s")] * 20) == 1)
    ok("outcome check: too few launches is could-not-look", v(quiet) == 2)
    ok("outcome check: an empty journal is could-not-look", TPA.verdict(TPA.ticks("-- No entries --\n"))[0] == 2)
    ok("outcome check: spans and sizes", abs(TPA.secs("1h 2min 993ms") - 3720.993) < 1e-6 and TPA.mb("1.5G") == 1536
       and TPA.mb("512K") == .5, (TPA.secs("1h 2min 993ms"), TPA.mb("1.5G")))



def t_launch_preflight_runs_apart():
    """The launch door's ticket preflight folds the whole ledger: on a 480 MB heap +243 MB peak and +121 MB kept, in the
    tick's own process and cgroup (Archmagi, 2026-11-30; launching ticks peaked 918 and 952 MB). At the helper_launch
    door it runs as a process of its own through run, and its report is the one an in-process run gives."""
    import ticket_preflight as TP
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    item = "RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG"
    seen, folds = [], []
    keep_run, keep_model = OC.run, TP._model

    def recorder(argv, **kw):
        seen.append(list(argv))
        return subprocess.run(argv, **kw)

    def model():
        folds.append(1)
        return keep_model()
    inline = TP.run_item(item, root=root, record=False)
    del folds[:]
    OC.run, TP._model = recorder, model
    try:
        pf = TP.Shadow("helper_launch", item, "BENCH", runs_path=os.devnull).run(root=root)
    finally:
        OC.run, TP._model = keep_run, keep_model
    ok("launch-preflight-runs-apart: the helper_launch door runs the preflight through run, and folds no ledger in "
       "the caller", len(seen) == 1 and any(a.endswith("ticket_preflight.py") for a in seen[0]) and not folds,
       (seen, len(folds), pf.crash))
    key = lambda cs: sorted((c["id"], str(c.get("ref")), c["status"]) for c in cs)   # noqa: E731
    ok("launch-preflight-runs-apart: its report is the in-process report", not pf.crash and key(pf.checks) == key(
        inline["checks"]) and pf.cut == inline["cut_off"], (pf.crash, key(pf.checks), key(inline["checks"])))


def t_outcome_check_reads_a_week_of_launches():
    """A quiet pipeline launches rarely (Archmagi, 2026-11-30: no launch in 29 h, 81 in 7 days), and the check read a
    day: it could not look on three lane runs in a row. It reads a week of the journal, filtered to the lines it parses."""
    import re
    seen = []
    keep = TPA.subprocess.run
    TPA.subprocess.run = lambda argv, **kw: seen.append(list(argv)) or subprocess.CompletedProcess(argv, 0, "", "")
    try:
        TPA.journal()
    finally:
        TPA.subprocess.run = keep
    argv = seen[0] if seen else []
    since = argv[argv.index("--since") + 1] if "--since" in argv else ""
    ok("outcome check: the journal read reaches back a week", TPA.secs(since) >= 7 * 86400, argv)
    pat = argv[argv.index("-g") + 1] if "-g" in argv else None
    lines = tick_lines("600M", "50s", "rm-detached-bench-x-1")
    msgs = [ln.split(": ", 1)[1] for ln in lines]
    ok("outcome check: the journal filter keeps every line the check parses, and drops a quiet tick's word line",
       pat is not None and all(re.search(pat, m) for m in msgs)
       and not re.search(pat, "idle owed max 0 min; launched 0; page built by rm-maturation-page.timer"), (pat, msgs))


def t_tick_peak_reading_rewrites_its_holds_file_only_while_it_holds():
    """ops_watch's maturation.tick_peak_mb reads the newest ticks' peaks through this check, and rewrites its holds file
    only on a HOLDS verdict: a live promise on that file's age reopens the item when the peak comes back."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import ops_watch as OW
    d = os.path.join(TMP, "ops")
    os.makedirs(d)
    keep = os.environ.get("RM_OPS_WATCH_DIR")
    os.environ["RM_OPS_WATCH_DIR"] = d
    holds = os.path.join(d, OW.TICK_PEAK_HOLDS)

    def journal(ticks):
        return "\n".join(sum((tick_lines(*t, n=i) for i, t in enumerate(ticks)), []))
    det = "rm-detached-bench-x-1"
    good = [("600M", "1min 2s", det)] * 3 + [("500M", "50.2s")] * 19 + [("520M", "50s")]
    try:
        p = OW.tick_peak_reading(1000.0, read=lambda: journal(good))
        ok("tick-peak-reading-rewrites-its-holds-file-only-while-it-holds: a holding journal reads the newest peak "
           "and writes the file", p["m"] == "MEASURED" and p["v"] == 520 and p["x"]["launch_peaks_mb"] == [600] * 3 and p["x"]["verdict"] == "holds"
           and os.path.exists(holds), (p, os.listdir(d)))
        os.utime(holds, (5, 5))
        p = OW.tick_peak_reading(2000.0, read=lambda: journal(good[:-1] + [("1G", "50s")]))
        ok("tick-peak-reading-rewrites-its-holds-file-only-while-it-holds: a tick at the limit reads 1024 MB, fails, "
           "and leaves the file as it was", p["m"] == "MEASURED" and p["v"] == 1024 and p["x"]["verdict"] == "fails"
           and os.path.getmtime(holds) == 5, (p, os.path.getmtime(holds)))

        def blind():
            raise OSError("journalctl: no such file")
        p = OW.tick_peak_reading(3000.0, read=blind)
        p2 = OW.tick_peak_reading(3000.0, read=lambda: journal(good[4:]))
        ok("tick-peak-reading-rewrites-its-holds-file-only-while-it-holds: a journal it cannot read, or one with too "
           "few ticks, is UNMEASURED and writes nothing", p["m"] == "UNMEASURED" and p2["m"] == "UNMEASURED"
           and os.path.getmtime(holds) == 5, (p, p2))
        p = OW.tick_peak_reading(4000.0, read=lambda: journal(good[3:]))
        ok("tick-peak-reading-rewrites-its-holds-file-only-while-it-holds: a day with no launching tick judges the ticks "
           "there are: under the limit it holds and writes the file", p["m"] == "MEASURED" and p["x"]["verdict"] == "holds"
           and p["x"]["launch_peaks_mb"] == [] and os.path.getmtime(holds) > 5, (p, os.path.getmtime(holds)))
        os.utime(holds, (5, 5))
        p = OW.tick_peak_reading(5000.0, read=lambda: journal([("1G", "1min", det)] + good[3:]))
        ok("tick-peak-reading-rewrites-its-holds-file-only-while-it-holds: one launching tick at the limit fails",
           p["x"]["verdict"] == "fails" and os.path.getmtime(holds) == 5, p)
    finally:
        if keep is None:
            os.environ.pop("RM_OPS_WATCH_DIR", None)
        else:
            os.environ["RM_OPS_WATCH_DIR"] = keep

def t_darwin_without_cgroups_runs_plain():
    with patch.object(sys, "platform", "darwin"), patch("builtins.open", side_effect=FileNotFoundError):
        ok("darwin-without-cgroups-runs-plain", OC.my_service() is None)
    with patch.object(sys, "platform", "linux"), patch("builtins.open", side_effect=FileNotFoundError):
        try:
            OC.my_service()
        except FileNotFoundError:
            refused = True
        else:
            refused = False
        ok("darwin-without-cgroups-runs-plain: missing Linux proc still raises", refused)


def main():
    if sys.platform != "darwin":
        t_child_leaves_the_service_cgroup()
        t_child_dies_with_its_service()
    t_outside_a_service_runs_plain()
    t_darwin_without_cgroups_runs_plain()
    t_scope_refused_runs_plain()
    t_clone_and_landing_children_use_it()
    t_history_reads_and_the_filing_use_it()
    t_check_children_use_it()
    t_launch_and_lint_children_use_it()
    t_launch_preflight_runs_apart()
    t_outcome_check()
    t_outcome_check_reads_a_week_of_launches()
    t_tick_peak_reading_rewrites_its_holds_file_only_while_it_holds()
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d checks failed" % (len(FAILS), len(SEEN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
