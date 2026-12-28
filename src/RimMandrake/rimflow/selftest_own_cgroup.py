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
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d checks failed" % (len(FAILS), len(SEEN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
