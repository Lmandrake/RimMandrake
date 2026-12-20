#!/usr/bin/env python3
"""selftest_pinned_py.py - the pinned interpreter exists on every host that runs units, and a launch never starts a unit
whose interpreter is absent (RIMMANDRAKE_PROVISION_PINNED_PY_ON_EVERY_HOST_AND_REFUSE_ABSENT).

The harm: commit 5b660aa9a5 pinned /home/mandrake/ClaudeWork/python/py when only Archmagi had it. On SteveDesktop every
unit that named it failed at EXEC (status 203) from 2026-12-19 18:59 PST, 434 journal lines in 4.5 h; the unit's start
check (ExecCondition) never ran, so the launch read as started, and the end watcher reported the one detached run among
them 6904 s later as "killed: unknown" with no result.

  (the page: design/specs/2026-12-19-pinned-py-every-host/boundary.md)
  ensure     an absent or dangling path is linked to the first candidate at PINNED_MINOR or newer; a lower candidate is
             passed over; with none, exit 1 naming each candidate and nothing made; a present path is never re-pointed
  precheck   control.launch_unit: an Exec line's or the payload's absolute interpreter that is absent here fails the launch
             before admission, naming the path and the provisioning command; the runner is never called and no run is
             admitted; the pin itself is repaired first when a candidate fits, and the launch goes on
  postcheck  a real probe unit whose start check's interpreter exists but fails at EXEC (a bad #! line): systemd-run returns
             0, and the launch reads it as a launch failure naming the path (run fail_launch), its payload never run
  outcome    a run with no result whose unit the journal says failed at EXEC ends "launch failed: ... <path>", never
             "killed: unknown"
  bootstrap  SteveDesktop's bootstrap provisions the path in every pass and in the daily self-upgrade, after the pull
  ops        ops_clocks.install provisions the path before it writes a unit that names it, and refuses when it cannot
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
FAILS, UNRUN = [], []
TMP = tempfile.mkdtemp(prefix="selftest-pinned-py-")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "c.db")
os.environ["RM_CONTROL_UNSEEDED"] = "1"
os.environ["RM_CONTROL_MODS"] = "Graffiti"
os.environ["RM_CONTROL_TICK_UNIT"] = ""
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "md")
os.environ["RM_CONTROL_CONCEPTS"] = os.path.join(TMP, "concepts")
os.environ["RM_PIPE_ROOT"] = TMP
os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"])
os.makedirs(os.environ["RM_CONTROL_CONCEPTS"])
import pinned_py as PP  # noqa: E402
import control as C  # noqa: E402
import detached_helper as DH  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def fake_py(name, version):
    """An executable that prints `version` as a python -c version probe would."""
    p = os.path.join(TMP, name)
    with open(p, "w") as f:
        f.write("#!/bin/sh\necho %s\n" % version)
    os.chmod(p, 0o755)
    return p


def t_ensure_links_an_absent_pin_to_a_fitting_candidate():
    low, ok = fake_py("py312", "3.12.9"), fake_py("py314", "3.14.4")
    gone = os.path.join(TMP, "nope", "python3")
    pin = os.path.join(TMP, "a", "python", "py")
    rc, line = PP.ensure(pin, candidates=[gone, low, ok])
    check(rc == 0 and os.path.realpath(pin) == ok, "ensure links an absent pin to the first candidate at 3.14+", (rc, line))
    check(PP.check(pin)[0] == 0, "check reads the made pin as ok", PP.check(pin))
    rc, line = PP.ensure(pin, candidates=[low])
    check(rc == 0 and os.path.realpath(pin) == ok, "ensure never re-points a present pin", (rc, line))
    os.unlink(ok)
    check(PP.absent_why(pin) and "dangling" in PP.absent_why(pin) and pin in PP.absent_why(pin)
          and "pinned_py.py ensure" in PP.absent_why(pin), "a dangling pin is absent, named, with its command",
          PP.absent_why(pin))
    ok2 = fake_py("py314b", "3.14.7")
    rc, line = PP.ensure(pin, candidates=[low, ok2])
    check(rc == 0 and os.path.realpath(pin) == ok2, "ensure replaces a dangling pin", (rc, line))
    winner = fake_py("operator", "3.14.8")
    for dangling in (False, True):
        race = os.path.join(TMP, "race-%s" % dangling)
        if dangling:
            os.symlink(gone, race)

        def publish_during_probe(argv, **kw):
            if argv[0] == ok2:
                os.symlink(winner, race + ".new")
                os.replace(race + ".new", race)
            return subprocess.run(argv, **kw)

        rc, line = PP.ensure(race, candidates=[ok2], runner=publish_during_probe)
        check(rc == 0 and os.path.realpath(race) == winner and "3.14.8" in line,
              "ensure checks the pin installed during the probe (dangling=%s)" % dangling, line)
    pin2 = os.path.join(TMP, "b", "py")
    rc, line = PP.ensure(pin2, candidates=[gone, low])
    check(rc == 1 and not os.path.lexists(pin2) and gone in line and "3.12.9" in line,
          "with no candidate at 3.14+, exit 1 names each candidate and makes nothing", (rc, line))


def t_launch_fails_before_admission_on_an_absent_executable():
    C.init(os.environ["RM_CONTROL_DB"])
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    def admitted():
        return C._q("SELECT COUNT(*) AS n FROM runs")[0]["n"]

    absent = os.path.join(TMP, "absent", "python", "py")
    before = admitted()
    with patch.object(PP, "PINNED_PY", absent), patch.object(DH, "PINNED_PY", absent), \
            patch.object(PP, "CANDIDATES", ()):
        r = C.launch_unit(["--user", "--", "/bin/true"], {"family": "probe", "unit": "rm-probe-pin-absent"},
                          runner=runner)
    check(not calls and r.returncode not in (0, C.LAUNCH_REFUSED_RC) and not getattr(r, "refused", False)
          and absent in (r.why or "") and "pinned_py.py ensure" in (r.why or "") and admitted() == before,
          "an absent pinned interpreter fails the launch before admission, named, the runner never called",
          (calls, r.returncode, getattr(r, "refused", None), r.why, admitted() - before))
    r = C.launch_unit(["--user", "--", "/nonexistent/bin/tool", "x"], {"family": "probe", "unit": "rm-probe-pay-absent"},
                      runner=runner)
    check(not calls and r.returncode not in (0, C.LAUNCH_REFUSED_RC) and "/nonexistent/bin/tool" in (r.why or ""),
          "an absent payload executable fails the launch before admission, named", (calls, r.returncode, r.why))
    r = C.launch_unit(["--user", "-p", "ExecStopPost=-/nonexistent/stop/step --x", "--", "/bin/true"],
                      {"family": "probe", "unit": "rm-probe-stop-absent"}, runner=runner)
    check(not calls and "/nonexistent/stop/step" in (r.why or ""),
          "an absent ExecStopPost executable (its - prefix stripped) fails the launch, named", (calls, r.why))
    fit = fake_py("py314c", "3.14.4")
    with patch.object(PP, "PINNED_PY", absent), patch.object(DH, "PINNED_PY", absent), \
            patch.object(PP, "CANDIDATES", (fit,)):
        r = C.launch_unit(["--user", "--", "/bin/true"], {"family": "probe", "unit": "rm-probe-pin-repaired"},
                          runner=runner)
    check(len(calls) == 1 and r.returncode == 0 and os.path.realpath(absent) == fit,
          "an absent pin with a fitting candidate is provisioned and the launch goes on", (len(calls), r.returncode))


def systemd_ok():
    try:
        r = subprocess.run(["systemctl", "--user", "is-system-running"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() in ("running", "degraded")
    except (OSError, subprocess.SubprocessError):
        return False


def t_a_start_check_failed_at_exec_is_a_launch_failure():
    if not systemd_ok():
        UNRUN.append("postcheck: no user systemd here")
        return
    C.init(os.environ["RM_CONTROL_DB"])
    bad = os.path.join(TMP, "badpy")
    with open(bad, "w") as f:
        f.write("#!/nonexistent/interpreter/for/selftest\n")
    os.chmod(bad, 0o755)
    marker = os.path.join(TMP, "post.ran")
    u = "rm-probe-pin-exec-%d" % os.getpid()
    with patch.object(PP, "PINNED_PY", bad), patch.object(DH, "PINNED_PY", bad):
        r = C.launch_unit(["--user", "--quiet", "--collect", "--", "/usr/bin/touch", marker],
                          {"family": "probe", "unit": u}, capture_output=True, text=True, timeout=30)
    row = C.run_state(u)
    check(r.returncode not in (0, C.LAUNCH_REFUSED_RC) and not getattr(r, "refused", False)
          and bad in (r.why or "") and "EXEC" in (r.why or "") and row and row["state"] == "fail_launch"
          and not os.path.exists(marker),
          "a unit whose start check fails at EXEC is a launch failure at once, naming the path; its payload never ran",
          (r.returncode, getattr(r, "refused", None), r.why, dict(row) if row else None, os.path.exists(marker)))


def t_finish_reads_an_exec_failure_as_launch_failed():
    out, err = os.path.join(TMP, "o.json"), os.path.join(TMP, "o.err")
    open(out, "w").close()
    open(err, "w").close()
    rec = {"unit": "rm-detached-x", "out": out, "err": err, "model": "claude-opus-5-5"}
    line = ("rm-detached-x.service: Failed at step EXEC spawning /home/mandrake/ClaudeWork/python/py: "
            "No such file or directory")
    st, _tok, _tail = DH.outcome(rec, {}, exec_reader=lambda unit: line if unit == "rm-detached-x" else "")
    check(st.startswith("launch failed") and "/home/mandrake/ClaudeWork/python/py" in st and "killed" not in st,
          "a dead run whose unit failed at EXEC ends 'launch failed', naming the path", st)
    st, _tok, _tail = DH.outcome(rec, {}, exec_reader=lambda unit: "")
    check(st.startswith("killed: unknown"), "with no EXEC line the old reading stands", st)


def t_bootstrap_provisions_the_pin_every_pass_and_daily():
    src = open(os.path.join(REPO, "infrastructure", "stevedesktop", "bootstrap_wsl.sh")).read()
    main = src[src.index("\nmain() {"):]
    up = src[src.index("cat > /opt/stevedesktop/selfupgrade.sh"):src.index("chmod 755 /opt/stevedesktop/selfupgrade.sh")]
    function = src[src.index("pinned_py() {"):src.index("\n}", src.index("pinned_py() {")) + 2]
    runner = os.path.join(TMP, "runner")
    for cloned in (False, True):
        if cloned:
            os.makedirs(os.path.join(runner, ".git"))
        result = subprocess.run(["bash", "-c", function + "\npinned_py"], env=dict(os.environ, RUNNER=runner),
                                capture_output=True, text=True, timeout=5)
        if cloned:
            check(result.returncode != 0 and runner in result.stdout and "update" in result.stdout,
                  "an existing runner missing the helper requires an update", result)
        else:
            check(result.returncode == 0 and "PENDING" in result.stdout, "a missing clone is pending", result)
    pull = up.find("pull --ff-only")
    m = re.search(r'pinned_py\.py"? ensure', up)
    ens = m.start() if m else -1
    check("step pinned_py" in main.split('if [ "$PASS" = clone ]; then')[1].split("else")[0]
          and "step pinned_py" in main.split("else", 1)[1],
          "the bootstrap provisions the pin in the clone pass and in pass1/pass2", None)
    check(0 <= pull < ens, "the daily self-upgrade provisions the pin after it pulls the runner", (pull, ens))
    check(PP.PINNED_PY.replace("/home/mandrake", "$H") in src or PP.PINNED_PY in src or "pinned_py.py ensure" in src,
          "the bootstrap names the pin's provisioning command", None)


def t_ops_clocks_install_provisions_the_pin_first():
    import ops_clocks as OC
    folder, dest = os.path.join(TMP, "folder"), os.path.join(TMP, "dest")
    os.makedirs(folder)
    with open(os.path.join(folder, "rm-x.service"), "w") as f:
        f.write("[Service]\nExecStart=%s /x.py\n" % PP.PINNED_PY)
    said = []
    service = os.path.join(dest, "rm-x.service")
    visible = []

    def provision(*args, **kwargs):
        visible.append(os.path.lexists(service))
        return outcome

    outcome = (1, "FAILED: no candidate")
    with patch.object(OC, "host_folder_units", lambda d=None: {"rm-x.service": open(os.path.join(folder, "rm-x.service")).read()}), \
            patch.object(PP, "ensure", provision), \
            patch.object(PP, "present", lambda *a, **k: False):
        rc = OC.install(["rm-x"], apply=True, dest=dest, sc=lambda *a: subprocess.CompletedProcess(a, 0, "", ""),
                        out=said.append)
    check(rc == 2 and visible == [False] and not os.path.exists(service) and any("FAILED" in s for s in said),
          "ops_clocks.install refuses to write a unit naming an absent pin it cannot provision", (rc, visible, said))
    visible.clear()
    outcome = (0, "made")
    with patch.object(OC, "host_folder_units", lambda d=None: {"rm-x.service": open(os.path.join(folder, "rm-x.service")).read()}), \
            patch.object(PP, "ensure", provision), \
            patch.object(PP, "present", lambda *a, **k: False):
        rc = OC.install(["rm-x"], apply=True, dest=dest, sc=lambda *a: subprocess.CompletedProcess(a, 0, "", ""),
                        out=said.append)
    check(rc == 0 and visible == [False] and os.path.exists(service),
          "ops_clocks.install provisions the pin, then writes the unit", (rc, visible))


def main():
    for t in (t_ensure_links_an_absent_pin_to_a_fitting_candidate, t_launch_fails_before_admission_on_an_absent_executable,
              t_a_start_check_failed_at_exec_is_a_launch_failure, t_finish_reads_an_exec_failure_as_launch_failed,
              t_bootstrap_provisions_the_pin_every_pass_and_daily, t_ops_clocks_install_provisions_the_pin_first):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a crash is a red line naming the test
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    for u in UNRUN:
        print("UNMEASURED " + u)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
