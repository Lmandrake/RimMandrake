#!/usr/bin/env python3
"""selftest for home_path.py (page design/specs/2026-12-31-home-path/boundary.md). Two fake ssh servers on localhost, a fake
tailscale.exe and a config of its own; no Tailscale, no Windows, no real ~/.ssh.

    python3 src/RimMandrake/Utils/selftest_home_path.py
"""
import json
import os
import re
import select
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
TMP = Path(tempfile.mkdtemp(prefix="selftest_home_path_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["HOME"] = str(TMP / "home")
os.environ.pop("RM_HOME_PATH", None)
os.environ.pop("RM_HOME_PATH_SAY", None)
(TMP / "home/.ssh").mkdir(parents=True)
(TMP / "home/.local/bin").mkdir(parents=True)
import home_path as H  # noqa: E402

FAILS = []
# danger: a broken race hangs the test; every awaited act here takes under 2 s
SLOW_S = 30


def check(ok, name, msg):
    print("%s %s: %s" % ("ok   " if ok else "FAIL ", name, msg))
    if not ok:
        FAILS.append(name)


def server(greeting):
    s = socket.create_server(("127.0.0.1", 0))

    def serve():
        while True:
            c, _ = s.accept()
            c.sendall(greeting)
            KEEP.append(c)
    threading.Thread(target=serve, daemon=True).start()
    return s.getsockname()[1]


KEEP = []
HOME_PORT, RELAY_PORT = server(b"SSH-2.0-HOME\r\n"), server(b"SSH-2.0-RELAY\r\n")
with socket.create_server(("127.0.0.1", 0)) as _dead:
    DEAD_PORT = _dead.getsockname()[1]       # closed again: nothing listens there
MARK = TMP / "exe_started"


def fake_exe(body):
    p = TMP / "tailscale.exe"
    p.write_text("#!%s\nimport os, socket, sys, threading, time\nopen(%r, 'a').write(str(os.getpid()) + '\\n')\n%s" % (
        sys.executable, str(MARK), body))
    p.chmod(0o755)
    MARK.unlink(missing_ok=True)
    return str(p)


WORKS = """
if sys.argv[1] == "status":
    if os.environ.get("FAKE_STATUS_SLEEP"):
        time.sleep(float(os.environ["FAKE_STATUS_SLEEP"]))
    print('{"Peer": {"k": {"DNSName": "127.x.", "TailscaleIPs": ["127.0.0.1"], "CurAddr": "%s"}}}' % os.environ.get("FAKE_CUR", "lan:1"))
    sys.exit()
c = socket.create_connection(("127.0.0.1", HOME_PORT))
while True:
    d = c.recv(99)
    os.write(1, d)
""".replace("HOME_PORT", str(HOME_PORT))
SILENT = "time.sleep(600)\n"
DRIVER = ("import sys; sys.path.insert(0, %r); import home_path as H; H.TAILSCALE_EXE = %r\n"
          "rc = H.main(['connect', '127.0.0.1', sys.argv[1]]); sys.stderr.flush(); H.os._exit(rc)")


def dial(exe, port, env=None, extra=()):
    """The helper as ssh runs it: stdout is a socket, and the connection comes back over it. -> (greeting, rc, stderr, seconds)."""
    ours, theirs = socket.socketpair()
    t = time.monotonic()
    p = subprocess.Popen([sys.executable, "-c", DRIVER % (str(HERE), exe), str(port), *extra], stdout=theirs, stderr=subprocess.PIPE,
                         text=True, env=dict(os.environ, **(env or {})))
    theirs.close()
    ours.settimeout(SLOW_S * 2)
    _, fds, _, _ = socket.recv_fds(ours, 1, 1)
    err = p.communicate(timeout=SLOW_S * 2)[1]
    took, greeting = time.monotonic() - t, None
    if fds:
        with socket.socket(fileno=fds[0]) as s:
            s.settimeout(SLOW_S)
            greeting = s.recv(99)
    return greeting, p.returncode, err, took


def gone(pid):
    end = time.monotonic() + SLOW_S
    while time.monotonic() < end:
        try:
            if Path("/proc/%s/stat" % pid).read_text().rsplit(")", 1)[1].split()[0] == "Z":
                return True
        except OSError:
            return True
        time.sleep(0.05)
    return False


def t_home_answers_first():
    got, rc, err, _ = dial(fake_exe(WORKS), RELAY_PORT, {"RM_HOME_PATH_SAY": "path"})
    check(got == b"SSH-2.0-HOME\r\n" and rc == 0 and "by home direct" in err, "home-answers-first", repr((got, rc, err)))
    _, _, err, _ = dial(fake_exe(WORKS), RELAY_PORT, {"RM_HOME_PATH_SAY": "path", "FAKE_CUR": ""})
    check("by home relayed" in err, "home-answers-first", "a Windows that is relayed itself is said: " + err.strip())
    ours, theirs = socket.socketpair()
    p = subprocess.Popen([sys.executable, "-c", DRIVER % (str(HERE), fake_exe(WORKS)), str(RELAY_PORT)],
                         stdout=theirs, stderr=subprocess.PIPE, text=True,
                         env=dict(os.environ, RM_HOME_PATH_SAY="path", FAKE_STATUS_SLEEP="0.5"))
    theirs.close()
    ours.settimeout(SLOW_S * 2)
    _, fds, _, _ = socket.recv_fds(ours, 1, 1)
    ready = bool(select.select([p.stderr], [], [], 0)[0])
    line = p.stderr.readline() if ready else ""
    if fds:
        os.close(fds[0])
    ours.close()
    p.communicate(timeout=SLOW_S * 2)
    check(ready and "by home direct" in line, "home-answers-first",
          "RM_HOME_PATH_SAY=path reaches stderr before send_fds hands the socket to ssh: " + repr((ready, line)))


def t_a_killed_ssh_leaves_no_process():
    """The fake ignores its closed socket, as WSL does with unread data, so only the watcher can end it."""
    deaf = WORKS.split("while True:")[0] + "os.write(1, c.recv(99))\ntime.sleep(600)\n"
    got, _, err, took = dial(fake_exe(deaf), DEAD_PORT)
    pid = MARK.read_text().split()[0]
    check(got == b"SSH-2.0-HOME\r\n" and gone(pid), "a-killed-ssh-leaves-no-process", "process %s ended after the socket closed" % pid)
    check(took < SLOW_S, "a-killed-ssh-leaves-no-process", "the caller reads stderr to its end in %.1f s" % took)
    ours, theirs = socket.socketpair()
    ours.close()
    p = subprocess.Popen([sys.executable, "-c", DRIVER % (str(HERE), fake_exe(deaf)), str(DEAD_PORT)], stdout=theirs)
    theirs.close()
    check(p.wait(SLOW_S * 2) == 1 and gone(MARK.read_text().split()[0]), "a-killed-ssh-leaves-no-process",
          "an ssh that was killed while the ways raced leaves none")
    quits = WORKS.split("while True:")[0] + "os.write(1, c.recv(99))\ntime.sleep(0.3)\n"
    reaper = (
        "import ctypes, os, subprocess, sys\n"
        "assert ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0\n"
        "child = subprocess.Popen(sys.argv[1:])\n"
        "os.close(1)\n"
        "while True:\n"
        "    try:\n"
        "        os.waitpid(-1, 0)\n"
        "    except ChildProcessError:\n"
        "        break\n"
    )
    ours, theirs = socket.socketpair()
    p = subprocess.Popen(
        [sys.executable, "-c", reaper, sys.executable, "-c", DRIVER % (str(HERE), fake_exe(quits)), str(DEAD_PORT)],
        stdout=theirs)
    theirs.close()
    ours.settimeout(SLOW_S * 2)
    _, fds, _, _ = socket.recv_fds(ours, 1, 1)
    ours.close()
    with socket.socket(fileno=fds[0]) as s:
        s.settimeout(SLOW_S)
        s.recv(99)
        check(s.recv(99) == b"", "a-killed-ssh-leaves-no-process", "the far end closes: ssh reads the end, the watcher holds nothing open")
        try:
            watcher_gone = p.wait(timeout=SLOW_S) == 0
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=SLOW_S)
            watcher_gone = False
        check(watcher_gone, "a-killed-ssh-leaves-no-process", "the watcher ends itself when the Windows process ends")


def t_a_lost_start_is_tried_again():
    lost_once = "if len(open(%r).read().split()) == 1:\n    time.sleep(600)\n" % str(MARK)
    got, rc, err, _ = dial(fake_exe(lost_once + WORKS), RELAY_PORT, {"PYTHONWARNINGS": "always::DeprecationWarning"})
    pids = MARK.read_text().split()
    check(got == b"SSH-2.0-HOME\r\n" and rc == 0 and len(pids) == 2 and gone(pids[0]), "a-lost-start-is-tried-again", repr((got, rc, pids)))
    check(err == "", "a-lost-start-is-tried-again", "nothing is added to the caller's stderr: " + repr(err))


def t_a_silent_home_falls_back():
    got, rc, err, _ = dial(fake_exe(SILENT), RELAY_PORT, {"RM_HOME_PATH_SAY": "1"})
    check(got == b"SSH-2.0-RELAY\r\n" and rc == 0 and "by relay" in err, "a-silent-home-falls-back", repr((got, rc, err)))
    pids = MARK.read_text().split()
    check(all(map(gone, pids)), "a-silent-home-falls-back", "the losing processes %s are ended" % pids)


def t_a_broken_home_falls_back_at_once():
    for what, exe in (("absent", str(TMP / "no.exe")), ("exits", fake_exe("sys.exit(1)\n"))):
        H.TAILSCALE_EXE = exe
        t = time.monotonic()
        way, s, _ = H.race("127.0.0.1", RELAY_PORT, SLOW_S * 4, [("home", H.by_home, SLOW_S * 2), ("relay", H.by_relay, 0.0)])
        took = time.monotonic() - t
        check(way == "relay" and took < SLOW_S, "a-broken-home-falls-back-at-once", "%s: %s in %.2f s" % (what, way, took))
        s.close()


def t_off_is_for_one_connection():
    got, _, _, _ = dial(fake_exe(WORKS), RELAY_PORT, {"RM_HOME_PATH": "off"})
    check(got == b"SSH-2.0-RELAY\r\n" and not MARK.exists(), "off-is-for-one-connection", repr((got, MARK.exists())))


def t_neither_way_says_so():
    import machine_route
    got, rc, err, _ = dial(str(TMP / "no.exe"), DEAD_PORT)
    check(got is None and rc == 1 and machine_route._UNREACHABLE_RX.search(err), "neither-way-says-so", repr((got, rc, err)))
    try:
        H.TAILSCALE_EXE = fake_exe(SILENT)
        H.race("127.0.0.1", DEAD_PORT, 2, [("home", H.by_home, 0.2), ("relay", H.by_relay, 0.0)])
        check(False, "neither-way-says-so", "a race with no winner returned")
    except OSError as e:
        check("home" in str(e) and "relay" in str(e), "neither-way-says-so", "both ways are named: %s" % e)
    for args, want in ((["-o", "ConnectTimeout=7"], 7), (["-oConnectTimeout=9"], 9), ([], H.LIMIT_S), (["ConnectTimeout=0"], H.LIMIT_S)):
        p = subprocess.Popen([sys.executable, "-c", "import sys; print(1, flush=True); sys.stdin.read()", *args],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        p.stdout.readline()
        check(H.ssh_limit(p.pid) == want, "neither-way-says-so", "%s -> %s s" % (args, H.ssh_limit(p.pid)))
        p.communicate()
    caller = "import subprocess, sys\nsys.exit(subprocess.run(sys.argv[3:], timeout=%d).returncode)\n" % (SLOW_S * 2)
    ours, theirs = socket.socketpair()
    t = time.monotonic()
    p = subprocess.Popen(
        [sys.executable, "-c", caller, "-o", "ConnectTimeout=2",
         sys.executable, "-c", DRIVER % (str(HERE), fake_exe(SILENT)), str(DEAD_PORT)],
        stdout=theirs, stderr=subprocess.PIPE, text=True, start_new_session=True)
    theirs.close()
    try:
        _, err = p.communicate(timeout=SLOW_S)
        rc, took = p.returncode, time.monotonic() - t
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        for pid in (MARK.read_text().split() if MARK.exists() else ()):
            try:
                os.kill(int(pid), signal.SIGKILL)
            except OSError:
                pass
        _, err = p.communicate(timeout=SLOW_S)
        rc, took = None, time.monotonic() - t
    ours.close()
    pids = MARK.read_text().split() if MARK.exists() else []
    check(rc == 1 and took < SLOW_S and machine_route._UNREACHABLE_RX.search(err) and pids and all(map(gone, pids)),
          "neither-way-says-so", "ConnectTimeout=2 ended in %.1f s (rc=%s, pids=%s)" % (took, rc, pids))


OLD = "# his note\nHost far-linux\n    HostName 127.0.0.1\n    User someone\n\nHost other\n    User else\n"


def ssh_reads(name):
    out = subprocess.run(["ssh", "-G", "-F", H.config_path(), name], capture_output=True, text=True).stdout
    return dict(line.split(" ", 1) for line in out.splitlines() if " " in line)


def t_the_config_keeps_every_other_line():
    name, copy = "the-config-keeps-every-other-line", H.copy_path()
    new = H.with_block(OLD, ["far-linux"], copy)
    check(new.startswith(OLD) and H.with_block(new, ["far-linux"], copy) == new and H.without_block(new) == OLD, name,
          "written once, last, and taken out again")
    Path(H.config_path()).write_text(new)
    Path(copy).unlink(missing_ok=True)
    check("proxycommand" not in ssh_reads("far-linux"), name, "no copy: ssh reads the old settings")
    Path(copy).write_text("#!/bin/sh\n")
    Path(copy).chmod(0o755)
    got = ssh_reads("far-linux")
    check("rm-home-path connect" in got.get("proxycommand", "") and got.get("user") == "someone" and got.get("proxyusefdpass") == "yes",
          name, "with the copy: %s" % got.get("proxycommand"))
    check("proxycommand" not in ssh_reads("other"), name, "another host is untouched")


def t_a_failed_trial_changes_no_config():
    name = "a-failed-trial-changes-no-config"
    said = []

    def runner(rc, err):
        def run(argv, **k):
            said.append(Path(argv[argv.index("-F") + 1]).read_text())
            return SimpleNamespace(returncode=rc, stderr=err, stdout="")
        return run
    H._names = lambda peer: [peer]
    Path(H.config_path()).write_text(OLD)
    Path(H.copy_path()).write_text("the old copy")
    rc = H.install(True, "far-linux", runner(255, "refused"))
    check(rc == 1 and Path(H.copy_path()).read_text() == "the old copy" and Path(H.config_path()).read_text() == OLD and H.BEGIN in said[0], name, "tried with the new text; the old text and the old copy stand")
    rc = H.install(True, "far-linux", runner(0, "rm-home-path: far-linux by home direct copy=0\n"))
    check(rc == 0 and H.copy_mark(H.copy_path()) == H.copy_mark() and Path(H.config_path()).read_text() == H.with_block(OLD, ["far-linux"], H.copy_path()), name, "a good trial installs")
    check(Path(H.config_path() + ".before-rm-home-path").read_text() == OLD and not Path(H.config_path() + ".rm-home-path-trial").exists(),
          name, "the old text is kept beside it, the trial is gone")


ALL = "THERE-OK\nREADY=active\nBACK-OK\n"


def far(there, back, out=ALL, rc=0):
    line = "rm-home-path: x by %s copy=%s\n"
    mark = H.copy_mark()
    err = (line % (there, mark) if there else "") + "THERE-OK\n" + (line % (back, mark) if back else "")
    return lambda argv, **k: SimpleNamespace(returncode=rc, stdout=out, stderr=err)


def t_an_hour_by_the_relay_is_red():
    name, hour = "an-hour-by-the-relay-is-red", H.RELAY_MAX_S
    good, relay = far("home direct", "home direct"), far("home direct", "relay")
    check(H.arm(good, "archmagi", 1000) == {"home_path": None}, name, "both by home: kept")
    check(H.arm(relay, "archmagi", 2000) == {}, name, "the first relay reading is no fault yet")
    check(H.arm(far("home direct", "", "THERE-OK\nREADY=active\n"), "archmagi", 3000) == {}, name, "an unread pass is no fault")
    got = H.arm(relay, "archmagi", 2001 + hour).get("home_path") or ""
    check("stevedesktop to archmagi" in got and "archmagi to stevedesktop" not in got, name, "past the hour: " + got)
    reading = json.loads(H.reading_path().read_text())
    check(reading["status"] == "alarm" and reading["subjects"]["stevedesktop to archmagi"]["relay_since"] == 2000, name, "the reading says since when")
    check(H.arm(good, "archmagi", 9000) == {"home_path": None} and H.arm(relay, "archmagi", 9000 + 2 * hour) == {}, name, "home ends the span")
    for lost in (far("", "home direct"), far("home relayed", "home direct")):
        check(H.read_ways(lost, "archmagi")["archmagi to stevedesktop"].startswith("relay"), name, "no block, or a relayed Windows, reads relay")


def t_an_unread_way_is_neither():
    def dead(argv, **k):
        raise subprocess.TimeoutExpired(argv, 1)
    for what, runner in (("hung", dead), ("refused", far("", "", "", 255)), ("half", far("home direct", "home unread"))):
        ways = H.read_ways(runner, "archmagi")
        H.reading_path().unlink(missing_ok=True)
        check(any(w.startswith("UNREAD") for w in ways.values()) and H.arm(runner, "archmagi", 1000) == {}, "an-unread-way-is-neither", "%s: %s" % (what, ways))
    check(H.arm(dead, "nomad", 1000) == {}, "an-unread-way-is-neither", "a machine with no far Linux asks nothing")


def t_an_old_copy_is_named():
    stale = lambda argv, **k: SimpleNamespace(returncode=0, stdout=ALL, stderr=far("home direct", "")(argv).stderr  # noqa: E731
                                              + "rm-home-path: x by home direct copy=0000\n")
    got = H.arm(stale, "archmagi", 1000).get("home_path") or ""
    check("stevedesktop to archmagi: the installed copy differs" in got, "an-old-copy-is-named", got)


def t_no_address_in_the_repo():
    for p in (HERE / "home_path.py", HERE.parents[2] / "design/specs/2026-12-31-home-path/boundary.md"):
        check(not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", p.read_text()), "no-address-in-the-repo", p.name)


def t_login_files_stay_held():
    import ctypes
    name = "login-files-stay-held"
    sys.path.insert(0, str(HERE.parents[2] / "infrastructure/stevedesktop/ssh_ready"))
    import hold_files as F
    libc, held, a, b = F.the_libc(), {}, TMP / "a", TMP / "b"
    a.write_bytes(b"x" * 9000)
    b.write_bytes(b"")
    paths = [str(a), str(b), str(TMP / "absent")]

    def locked():
        return int(re.search(r"VmLck:\s+(\d+)", Path("/proc/self/status").read_text()).group(1))
    before = locked()
    check(F.refresh(held, libc, paths) == 2 and locked() - before == 12 and F.refresh(held, libc, paths) == 0, name, "a file is held, whole, once")
    new = TMP / "new"
    new.write_bytes(b"y" * 5000)
    os.replace(new, a)
    check(F.refresh(held, libc, paths) == 2 and locked() - before == 8 and ctypes.string_at(held[str(a)][1][0], 1) == b"y", name,
          "an upgraded file: the new one is held, the old one is let go")
    a.unlink()
    F.refresh(held, libc, paths)
    check(locked() == before and str(a) not in held, name, "a vanished file is let go")
    got = F.files()
    check(any(p.endswith("/bash") for p in got) and any("/libc.so" in p for p in got) and any("subprocess" in p for p in got), name,
          "the list holds the shell, its library and what rm-home-path imports (%d files)" % len(got))
    down = H.arm(far("home direct", "home direct", ALL.replace("active", "failed")), "archmagi", 1000).get("home_path") or ""
    check("login files of stevedesktop: rm-ssh-ready.service is failed" in down and "archmagi to" not in down, name, down)


def main():
    t_home_answers_first()
    t_a_killed_ssh_leaves_no_process()
    t_a_lost_start_is_tried_again()
    t_a_silent_home_falls_back()
    t_a_broken_home_falls_back_at_once()
    t_off_is_for_one_connection()
    t_neither_way_says_so()
    t_the_config_keeps_every_other_line()
    t_a_failed_trial_changes_no_config()
    t_an_hour_by_the_relay_is_red()
    t_an_unread_way_is_neither()
    t_an_old_copy_is_named()
    t_no_address_in_the_repo()
    t_login_files_stay_held()
    print("%d FAILED: %s" % (len(FAILS), ", ".join(sorted(set(FAILS)))) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    rc = main()
    sys.stdout.flush()
    os._exit(rc)     # the fake servers' threads still wait
